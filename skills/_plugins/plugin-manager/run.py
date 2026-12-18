"""Start a plugin script with a single injected context."""

import json
import runpy
import sys
from importlib.machinery import ModuleSpec
from importlib.util import module_from_spec
from pathlib import Path

SYNTAX = "run.py [--help] [--language TAG] [--json] (script PATH [ARG ...] | messages {text,question,failure,validate} [KEY] [NAME=VALUE ...] | checksum | compare)"
MESSAGES = object()
PROVISIONING = object()


def bootstrap():
    entry = Path(__file__).absolute()
    for folder in entry.parents:
        if folder.is_symlink():
            raise ValueError("foreign_bundle", folder)
        if folder.name == "skills":
            break
    bundle = entry.parent.resolve(strict=True)
    package = bundle / "plugin_manager"
    for filename in ("__init__.py", "paths.py", "context.py"):
        path = package / filename
        if not path.is_file() or path.resolve() != path:
            raise ValueError("invalid_package", path)
    for path in (
        package / "commands.py",
        package / "catalog.py",
        package / "engine.py",
        bundle / "messages/base.py",
    ):
        if path.resolve() != path:
            raise ValueError("invalid_package", path)
    sys.path.insert(0, str(bundle))
    # The legacy module is a namespace package. A regular messages package
    # later on sys.path would otherwise win even with the bundle first.
    legacy = bundle / "messages"
    if legacy.is_dir() and legacy.resolve() == legacy:
        spec = ModuleSpec("messages", loader=None, is_package=True)
        spec.submodule_search_locations = [str(legacy)]
        sys.modules["messages"] = module_from_spec(spec)
    from plugin_manager import Context

    return Context


def options(args):
    language = None
    machine = False
    while args:
        token = args.pop(0)
        if token in ("-h", "--help"):
            return language, machine, None
        if token == "--json":
            machine = True
        elif token == "--language" and args and not args[0].startswith("-"):
            language = args.pop(0)
        elif token == "messages":
            return language, machine, MESSAGES
        elif token in ("checksum", "compare"):
            args.insert(0, token)
            return language, machine, PROVISIONING
        elif token == "script" and args:
            return language, machine, args.pop(0)
        else:
            break
    return language, machine, ""


def report(machine, status, code, **facts):
    stream = sys.stderr if status else sys.stdout
    if machine:
        print(json.dumps({"code": code, **facts}), file=stream)
    else:
        print(*([code] if status else []), *facts.values(), file=stream)
    return status


def help_text(ctx):
    if "messages" in sys.modules and (ctx.paths.bundle_root / "messages/base.py").is_file():
        from messages.base import Texts, TextsError

        try:
            return (
                Texts.of(ctx.paths.skills)
                .section("launcher", ctx.language)["help"]
                .format(syntax=SYNTAX)
            )
        except (TextsError, KeyError, TypeError, AttributeError, ValueError):
            pass
    return SYNTAX


def main(args):
    language, machine, relative = options(args)
    if relative == "" or (isinstance(relative, str) and Path(relative).is_absolute()):
        return report(machine, 2, "invalid_invocation", syntax=SYNTAX)
    try:
        context_type = bootstrap()
        ctx = context_type.resolve(language=language)
        if relative is None:
            return report(machine, 0, "help", usage=help_text(ctx))
        if relative is MESSAGES:
            from plugin_manager.commands import command

            return command(ctx, args, machine)
        if relative is PROVISIONING:
            folder = ctx.paths.bundle_root / "plugin_manager/provisioning"
            for filename in ("__init__.py", "source.py", "cli.py"):
                path = folder / filename
                if not path.is_file() or path.resolve() != path:
                    return report(machine, 1, "invalid_package")
            from plugin_manager.provisioning.cli import command

            return command(ctx, args.pop(0), args, machine)
        root = ctx.paths.plugin_root
        script = (root / relative).resolve()
        if not script.is_relative_to(root):
            return report(machine, 2, "outside_plugin", path=relative)
        if not script.is_file():
            return report(machine, 1, "missing_script", path=relative)
    except (OSError, ImportError, RuntimeError, ValueError) as exc:
        code = exc.args[0] if isinstance(exc, ValueError) and len(exc.args) == 2 else "load_error"
        return report(machine, 1, code)

    sys.argv = [str(script), *args]
    sys.path.insert(1, str(script.parent))
    try:
        runpy.run_path(str(script), init_globals={"context": ctx}, run_name="__main__")
    except SystemExit as exc:
        if exc.code in (None, 0):
            return 0
        return report(machine, 2 if exc.code == 2 else 1, "script_exit", path=relative)
    except Exception as exc:
        base = sys.modules.get("messages.base")
        if base and isinstance(exc, base.Failure):
            from plugin_manager.commands import script_failure

            return script_failure(ctx, exc, machine)
        return report(machine, 1, "script_error", path=relative, error=type(exc).__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
