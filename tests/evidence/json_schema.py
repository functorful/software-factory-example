"""The small part of JSON Schema that our schemas use. An unknown keyword is an error."""

import re
from datetime import datetime
from typing import Any

from control_plane.evidence.fields import TIME_FORMAT

IGNORED = {"$schema", "title", "description", "$defs"}
TYPES = {"object": dict, "array": list, "string": str, "integer": int}


def _is_time(value: str) -> bool:
    try:
        return bool(datetime.strptime(value, TIME_FORMAT))
    except ValueError:
        return False


FORMATS = {"date-time": _is_time}


def is_valid(value: Any, schema: dict[str, Any], root: dict[str, Any] = {}) -> bool:
    root = root or schema
    checks = {
        "$ref": lambda s: is_valid(value, _find(root, s), root),
        "const": lambda s: value == s,
        "enum": lambda s: value in s,
        "type": lambda s: isinstance(value, bool)
        if s == "boolean"
        else isinstance(value, TYPES[s]) and not isinstance(value, bool),
        "pattern": lambda s: not isinstance(value, str) or bool(re.search(s, value)),
        "format": lambda s: not isinstance(value, str) or FORMATS[s](value),
        "minLength": lambda s: not isinstance(value, str) or len(value) >= s,
        "minimum": lambda s: not isinstance(value, int) or value >= s,
        "minItems": lambda s: not isinstance(value, list) or len(value) >= s,
        "items": lambda s: not isinstance(value, list)
        or all(is_valid(item, s, root) for item in value),
        "required": lambda s: not isinstance(value, dict) or set(s) <= set(value),
        "properties": lambda s: not isinstance(value, dict)
        or all(is_valid(value[n], p, root) for n, p in s.items() if n in value),
        "additionalProperties": lambda s: s is False
        and (not isinstance(value, dict) or set(value) <= set(schema["properties"])),
        "oneOf": lambda s: sum(is_valid(value, o, root) for o in s) == 1,
        "allOf": lambda s: all(is_valid(value, o, root) for o in s),
        "if": lambda s: not is_valid(value, s, root)
        or is_valid(value, schema["then"], root),
        "then": lambda s: True,
    }
    return all(checks[word](s) for word, s in schema.items() if word not in IGNORED)


def _find(root: dict[str, Any], reference: str) -> dict[str, Any]:
    found = root
    for name in reference.removeprefix("#/").split("/"):
        found = found[name]
    return found
