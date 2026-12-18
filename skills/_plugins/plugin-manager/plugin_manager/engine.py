"""Context-bound public access to messages. No prompt or preference handling."""

from contextlib import contextmanager

from .catalog import Catalog, TextsError, base, fields

Failure = base.Failure


@contextmanager
def lookup(key):
    try:
        yield
    except KeyError as exc:
        raise Failure("unknown_key", key=key) from exc
    except (ValueError, TypeError, RecursionError, AttributeError) as exc:
        raise Failure(
            "invalid_catalog", path=str(exc) if isinstance(exc, TextsError) else key
        ) from exc


def substitute(text, values):
    for name in fields(text):
        if name not in values:
            raise Failure("missing_value", key=name)
    return text.format_map(values)


def fill(value, values):
    if isinstance(value, dict):
        return {k: v if k == "id" else fill(v, values) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(item, values) for item in value]
    return substitute(value, values)


class Messages:
    def __init__(self, context):
        self.language = base.pick_language(context.language)
        self.plugin = context.plugin_name
        paths = context.paths
        self.catalog = Catalog.of(paths.skills, paths.bundle_root / "plugin_manager/texts")

    def validate(self):
        return self.catalog.validate()

    def text(self, key, /, **values):
        with lookup(key):
            section, *parts = key.split(".")
            if section == "neutral" and parts:
                section = parts.pop(0)
                data = self.catalog.neutral(section, {})
            elif section == "commands":
                data = self.catalog.neutral(section, {})
            else:
                data = self.catalog._own(self.language)[section]
            for part in parts:
                if not isinstance(data, dict):
                    raise KeyError(key)
                data = data[part]
            if isinstance(data, list) and section == "commands":
                data = "\n".join(data)
            return substitute(data, dict(values, plugin=self.plugin))

    def question(self, key, /, **values):
        with lookup(key):
            entry = self.catalog._own(self.language)["questions"][key]
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("question"), str)
                or not isinstance(entry.get("choices", []), list)
            ):
                raise TextsError(key)
            return fill(entry, dict(values, plugin=self.plugin))

    def failure(self, failure, skill=None):
        with lookup(failure.code):
            entry = self.catalog.failures(self.language)[failure.code]
            facts = failure.facts.copy()
            named_skill = facts.pop("skill", None)
            skill = skill or named_skill
            if facts.keys() & {"plugin", "language", "texts", "code", "self"}:
                raise Failure("invalid_invocation")
            changed = facts.get("changed")
            if changed not in (None, "none", "unsure"):
                self.catalog._own(self.language)["changed"][changed]
            values = dict(facts, plugin=self.plugin, skill=skill or "")
            commands = self.catalog.neutral("commands", {}).get(failure.code, [])
            for text in (*entry.values(), *commands):
                substitute(text, values)
            return base.failure_message(
                self.catalog, Failure(failure.code, **facts), self.language, self.plugin, skill
            )
