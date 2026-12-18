"""Read local resources and compare corresponding templates before substitution."""

from string import Formatter

from .paths import renderer

base = renderer()
TextsError = base.TextsError


class Catalog(base.Texts):
    default_action = "messages"

    def _read(self, path, required=True):
        try:
            if path.resolve() != path:
                raise TextsError(str(path))
            return super()._read(path, required)
        except (RuntimeError, OSError) as exc:
            raise TextsError(str(path)) from exc

    def validate(self):
        errors = []
        for folder in (self.shipped, *self.modules, self.own, self.verify):
            if folder is None:
                continue
            signatures = []
            for language in base.LANGUAGES:
                path = folder / (language + ".json")
                try:
                    data = self._read(path)
                    check_shape(data, folder == self.shipped)
                    signatures.append(dict(signature(data)))
                except (ValueError, RecursionError):
                    code = "invalid_catalog" if path.is_file() else "missing_language"
                    errors.append({"code": code, "path": str(path)})
            if len(signatures) == 2:
                left, right = signatures
                for key in sorted(left.keys() | right.keys()):
                    if key not in left or key not in right or left[key][0] != right[key][0]:
                        code = "key_mismatch"
                    elif left[key] != right[key]:
                        code = "placeholder_mismatch"
                    else:
                        continue
                    errors.append({"code": code, "path": str(folder), "key": ".".join(key)})
            path = folder / "neutral.json"
            try:
                neutral = self._read(path, required=False)
                for lines in mapping(neutral, "commands").values():
                    if not isinstance(lines, list):
                        raise TextsError(str(path))
                    for line in lines:
                        fields(line)
            except (ValueError, RecursionError):
                errors.append({"code": "invalid_catalog", "path": str(path)})
        return errors


def fields(text):
    if not isinstance(text, str):
        raise TextsError("text")
    names = []
    for _, name, spec, conversion in Formatter().parse(text):
        if name is not None:
            if not name.isidentifier() or spec or conversion:
                raise TextsError("placeholder")
            names.append(name)
    return sorted(names)


def mapping(data, key):
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise TextsError(key)
    return value


def check_shape(data, shipped):
    if ("layout" in data) != shipped:
        raise TextsError("layout")
    if shipped:
        layout = mapping(data, "layout")
        for key in base.LAYOUT_KEYS:
            fields(layout.get(key))
    for item in mapping(data, "failures").values():
        if not isinstance(item, dict):
            raise TextsError("failures")
        for key in ("cause", "fix"):
            fields(item.get(key))
    for item in mapping(data, "questions").values():
        if not isinstance(item, dict) or not isinstance(item.get("choices", []), list):
            raise TextsError("questions")
        fields(item.get("question"))


def signature(value, path=()):
    if isinstance(value, dict):
        yield path, ("object",)
        for key, child in value.items():
            yield from signature(child, (*path, key))
    elif isinstance(value, list):
        yield path, ("list",)
        for index, child in enumerate(value):
            yield from signature(child, (*path, str(index)))
    else:
        yield path, ("text", fields(value))
