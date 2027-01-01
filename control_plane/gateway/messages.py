"""What passes in the one API format the gateway speaks: Anthropic's Messages API.

Read from the provider's reference on 2027-01-01, for API version 2026-10-21. Everything
here is a list of what is allowed. What the provider adds later is refused until someone
has looked at it.
"""

import json
from collections.abc import Callable, Collection, Mapping
from typing import Any, NamedTuple

from control_plane.wire.errors import DoorReason, DoorRefusal
from control_plane.wire.strict_json import load

PATH = "/v1/messages"
VERSIONS = frozenset({"2023-06-01", "2026-10-21"})

_REQUIRED = ("model", "max_tokens", "messages")
_TOOL_SERVERS = "mcp_servers"

# Tools that run where the agent runs. Every other kind is taken out.
_CUSTOM = "custom"
_LOCAL_TOOLS = frozenset(
    {
        _CUSTOM, "bash_20250124", "memory_20250818", "text_editor_20250124",
        "text_editor_20250429", "text_editor_20250728",
    }
)
_TOOL_FIELDS = frozenset(
    {
        "type", "name", "description", "input_schema", "cache_control", "strict",
        "input_examples", "eager_input_streaming", "max_characters", "allowed_callers",
    }
)
_TOOL_CHOICE_FIELDS = frozenset({"type", "name", "disable_parallel_tool_use"})

# What needs a beta header is not here, because that header is refused too.
_THINKING_FIELDS: dict[str, set[str]] = {
    "adaptive": {"display"},
    "enabled": {"display", "budget_tokens"},
    "disabled": set(),
    "between_tools": set(),
}
_DISPLAYS = frozenset({"summarized", "omitted", None})
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max", None})

_CACHE = "cache_control"
_BLOCK_FIELDS = {
    "text": {"text", "citations", _CACHE},
    "image": {"source", _CACHE},
    "document": {"source", "title", "context", "citations", _CACHE},
    "tool_use": {"id", "name", "input", "caller", _CACHE},
    "tool_result": {"tool_use_id", "content", "is_error", _CACHE},
    "thinking": {"thinking", "signature"},
    "redacted_thinking": {"data"},
}
# The provider fetches the other kinds by itself, which is a way out.
_SOURCE_FIELDS = {
    "base64": {"media_type", "data"},
    "text": {"media_type", "data"},
    "content": {"content"},
}

_ANSWER_BLOCKS = frozenset({"text", "thinking", "redacted_thinking", "tool_use"})
_DELTAS = frozenset(
    {"text_delta", "input_json_delta", "thinking_delta", "signature_delta",
     "citations_delta"}
)
_STOP_REASONS = frozenset(
    {"end_turn", "max_tokens", "stop_sequence", "tool_use", "refusal",
     "model_context_window_exceeded", "schema_enforcement_failed"}
)
_ERROR = "error"
STOP_EVENT = "message_stop"


class Checked(NamedTuple):
    """A request that may be sent. The body is written anew from what was checked."""

    body: bytes
    model: str
    stream: bool
    removed: tuple[str, ...]


def check_request(data: bytes, models: frozenset[str]) -> Checked:
    request = _object(load(data), "request")
    removed = [_TOOL_SERVERS] if request.pop(_TOOL_SERVERS, None) else []
    for name in _REQUIRED:
        if name not in request:
            raise DoorRefusal(DoorReason.FIELD_MISSING, name)
    model = request["model"]
    if not isinstance(model, str) or model not in models:
        raise DoorRefusal(DoorReason.MODEL_NOT_ALLOWED)
    for name, value in request.items():
        if name not in _TOP:
            raise DoorRefusal(DoorReason.FIELD_UNKNOWN, ascii(name)[:80])
        _TOP[name](value, name)
    removed += _keep_local_tools(request)
    body = json.dumps(request).encode("ascii")
    return Checked(body, model, request.get("stream", False), tuple(removed))


def check_answer(answer: Any) -> None:
    """A whole answer."""
    if not isinstance(answer, dict) or answer.get("type") != "message":
        raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "no message")
    _check_message(answer)


def check_event(event: Any) -> None:
    """One event of a stream."""
    kind = event.get("type") if isinstance(event, dict) else ""
    if kind == "message_start":
        _check_message(_answer_part(event, "message"))
    elif kind == "content_block_start":
        _check_answer_block(event.get("content_block"))
    elif kind == "content_block_delta":
        if _answer_part(event, "delta").get("type") not in _DELTAS:
            raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "delta")
    elif kind == "message_delta":
        _check_end({**_answer_part(event, "delta"), "usage": event.get("usage")})
    elif kind not in ("content_block_stop", STOP_EVENT, "ping", _ERROR):
        raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "event")


def clean_error(answer: Any) -> dict[str, Any]:
    """An error of the provider, with nothing but its type and message."""
    error = answer.get(_ERROR) if isinstance(answer, dict) else None
    if not isinstance(error, dict):
        raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, _ERROR)
    kept = {name: str(error.get(name, "")) for name in ("type", "message")}
    return {"type": _ERROR, _ERROR: kept}


def error(refusal: DoorRefusal) -> dict[str, Any]:
    """Our refusal in the provider's form, so that the agent understands it."""
    if refusal.reason == DoorReason.TOO_MUCH_AT_ONCE:
        kind = "rate_limit_error"  # agents wait and try again when they see this
    else:
        kind = "api_error" if refusal.status >= 500 else "invalid_request_error"
    return {"type": _ERROR, _ERROR: {"type": kind, "message": str(refusal)}}


def add_usage(usage: dict[str, Any], part: Mapping[str, Any]) -> dict[str, Any]:
    """Later figures of a stream replace earlier ones: they are totals."""
    message = part.get("message")
    for holder in (part, message if isinstance(message, dict) else {}):
        found = holder.get("usage")
        if isinstance(found, dict):
            usage.update({n: v for n, v in found.items() if v is not None})
    return usage


# Requests


def _keep_local_tools(request: dict[str, Any]) -> list[str]:
    removed, kept = [], []
    for tool in request.get("tools", []):
        kind = tool.get("type") or _CUSTOM
        if kind not in _LOCAL_TOOLS:
            removed.append(ascii(kind).strip("'")[:80])
            continue
        _known(tool, _TOOL_FIELDS, "tool")
        _cache(tool.get(_CACHE), f"tool.{_CACHE}")
        if tool.get("allowed_callers", ["direct"]) != ["direct"]:
            raise DoorRefusal(DoorReason.FIELD_INVALID, "tool.allowed_callers")
        kept.append(tool)
    choice = request.get("tool_choice", {})
    if "name" in choice and choice["name"] not in [tool.get("name") for tool in kept]:
        raise DoorRefusal(DoorReason.FIELD_INVALID, "tool_choice.name")
    if "tools" in request:
        request["tools"] = kept
    if not kept:
        request.pop("tools", None)
        request.pop("tool_choice", None)
    return removed


def _messages(value: Any, where: str) -> None:
    for message in _list(value, where):
        _known(_object(message, where), {"role", "content"}, where)
        if message.get("role") not in ("user", "assistant"):
            raise DoorRefusal(DoorReason.FIELD_INVALID, f"{where}.role")
        _content(message.get("content"), f"{where}.content")


def _content(value: Any, where: str) -> None:
    """Text, or a list of blocks."""
    if isinstance(value, str):
        return
    for block in _list(value, where):
        kind = _object(block, where).get("type")
        if not isinstance(kind, str) or kind not in _BLOCK_FIELDS:
            raise DoorRefusal(DoorReason.FIELD_INVALID, f"{where}.type")
        _known(block, _BLOCK_FIELDS[kind] | {"type"}, where)
        _cache(block.get(_CACHE), f"{where}.{_CACHE}")
        if "source" in _BLOCK_FIELDS[kind]:
            _source(block.get("source"), f"{where}.source")
        if kind == "tool_result" and "content" in block:
            _content(block["content"], where)
        if block.get("caller", {"type": "direct"}) != {"type": "direct"}:
            raise DoorRefusal(DoorReason.FIELD_INVALID, f"{where}.caller")


def _source(value: Any, where: str) -> None:
    kind = _object(value, where).get("type")
    if not isinstance(kind, str) or kind not in _SOURCE_FIELDS:
        raise DoorRefusal(DoorReason.SOURCE_NOT_ALLOWED, where)
    _known(value, _SOURCE_FIELDS[kind] | {"type"}, where)
    if kind == "content":
        _content(value.get("content"), where)


def _system(value: Any, where: str) -> None:
    _content(value, where)
    if any(block["type"] != "text" for block in value if isinstance(block, dict)):
        raise DoorRefusal(DoorReason.FIELD_INVALID, where)


def _tools(value: Any, where: str) -> None:
    for tool in _list(value, where):
        kind = _object(tool, where).get("type")
        if kind is not None and not isinstance(kind, str):
            raise DoorRefusal(DoorReason.FIELD_INVALID, f"{where}.type")


def _tool_choice(value: Any, where: str) -> None:
    _known(_object(value, where), _TOOL_CHOICE_FIELDS, where)


def _texts(value: Any, where: str) -> None:
    for item in _list(value, where):
        _typed(item, str, where)


def _thinking(value: Any, where: str) -> None:
    """Each type has its own fields."""
    _one_of(_object(value, where).get("type"), _THINKING_FIELDS, f"{where}.type")
    _known(value, _THINKING_FIELDS[value["type"]] | {"type"}, where)
    _one_of(value.get("display"), _DISPLAYS, f"{where}.display")
    _typed(value.get("budget_tokens", 0), int, f"{where}.budget_tokens")


def _output_config(value: Any, where: str) -> None:
    _known(_object(value, where), {"effort", "format"}, where)
    _one_of(value.get("effort"), _EFFORTS, f"{where}.effort")
    form = value.get("format")
    if form is not None:
        where = f"{where}.format"
        _known(_object(form, where), {"type", "schema"}, where)
        _one_of(form.get("type"), {"json_schema"}, f"{where}.type")
        _object(form.get("schema"), f"{where}.schema")


def _cache(value: Any, where: str) -> None:
    if value is not None:
        _known(_object(value, where), {"type", "ttl"}, where)
        _one_of(value.get("type"), {"ephemeral"}, f"{where}.type")
        _one_of(value.get("ttl", "5m"), {"5m", "1h"}, f"{where}.ttl")


def _one_of(value: Any, allowed: Collection[str | None], where: str) -> None:
    """A value that is not on the list is as unknown as a field that is not."""
    if not isinstance(value, str | None) or value not in allowed:
        raise DoorRefusal(DoorReason.FIELD_UNKNOWN, where)


def _known(value: dict[str, Any], fields: set[str] | frozenset[str], where: str) -> None:
    for name in value:
        if name not in fields:
            raise DoorRefusal(DoorReason.FIELD_UNKNOWN, f"{where}.{ascii(name)[:80]}")


def _object(value: Any, where: str) -> dict[str, Any]:
    return _typed(value, dict, where)


def _list(value: Any, where: str) -> list[Any]:
    return _typed(value, list, where)


def _typed[T](value: Any, kind: type[T], where: str) -> T:
    if type(value) is not kind:
        raise DoorRefusal(DoorReason.FIELD_INVALID, where)
    return value


def _is(kind: type) -> Callable[[Any, str], None]:
    def check(value: Any, where: str) -> None:
        _typed(value, kind, where)

    return check


_TOP: dict[str, Callable[[Any, str], None]] = {
    "model": _is(str),
    "max_tokens": _is(int),
    "messages": _messages,
    "system": _system,
    "stream": _is(bool),
    "stop_sequences": _texts,
    "tools": _tools,
    "tool_choice": _tool_choice,
    "thinking": _thinking,
    "output_config": _output_config,
    _CACHE: _cache,
}


# Answers


def _check_message(message: dict[str, Any]) -> None:
    content = message.get("content")
    if not isinstance(content, list):
        raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "content")
    for block in content:
        _check_answer_block(block)
    _check_end(message)


def _check_answer_block(block: Any) -> None:
    if not isinstance(block, dict) or block.get("type") not in _ANSWER_BLOCKS:
        raise DoorRefusal(DoorReason.PROVIDER_TOOL_USED)


def _check_end(part: dict[str, Any]) -> None:
    """The other two places that show the use of a tool at the provider."""
    reason, usage = part.get("stop_reason"), part.get("usage")
    used = usage.get("server_tool_use") if isinstance(usage, dict) else None
    if (reason is not None and reason not in _STOP_REASONS) or (
        used and (not isinstance(used, dict) or any(used.values()))
    ):
        raise DoorRefusal(DoorReason.PROVIDER_TOOL_USED)


def _answer_part(event: dict[str, Any], name: str) -> dict[str, Any]:
    part = event.get(name)
    if not isinstance(part, dict):
        raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, name)
    return part
