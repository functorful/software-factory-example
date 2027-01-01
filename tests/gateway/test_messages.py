import copy
import json
import unittest
from typing import Any

from control_plane.gateway import messages
from control_plane.wire.errors import DoorReason, DoorRefusal
from control_plane.wire.strict_json import MOST_DEEP, MOST_VALUES
from tests.gateway.provider import (
    BLOCK_DELTA, BLOCK_START, DELTA, EVENTS, MESSAGE, MODEL, START, TEXT_BLOCK, USAGE,
)

MODELS = frozenset({MODEL})
CUSTOM_TOOL = {
    "name": "run_tests",
    "description": "Runs the tests",
    "input_schema": {"type": "object", "properties": {"n": {"minimum": 0.5}}},
}
BASH_TOOL = {"type": "bash_20250124", "name": "bash"}
SEARCH_TOOL = {"type": "web_search_20250305", "name": "web_search"}
PROVIDER_TOOLS = [
    SEARCH_TOOL,
    {"type": "web_fetch_20260318", "name": "web_fetch"},
    {"type": "code_execution_20260521", "name": "code_execution"},
    {"type": "tool_search_tool_regex", "name": "tool_search_tool_regex"},
    {"type": "mcp_toolset", "mcp_server_name": "x"},
    {"type": "made_up_next_year", "name": "new"},
]
REQUEST = {
    "model": MODEL,
    "max_tokens": 10,
    "messages": [{"role": "user", "content": "Hi"}],
}
SCHEMA = {"type": "json_schema", "schema": {"type": "object"}}
CACHES = [{"type": "ephemeral"}, {"type": "ephemeral", "ttl": "1h"}, None]
WRONG_CACHES = [
    {"type": "ephemeral", "made_up": 1}, {"type": "made_up"}, {"type": "ephemeral", "ttl": "9h"},
    {"type": ["ephemeral"]},
]
ADDRESS = "https://factory-test.invalid/x"
SERVER_BLOCKS = [
    {"type": "server_tool_use", "id": "a", "name": "web_search", "input": {}},
    {"type": "web_search_tool_result", "tool_use_id": "a", "content": []},
    {"type": "mcp_tool_use", "id": "a", "name": "x", "server_name": "y", "input": {}},
    {"type": "code_execution_tool_result", "tool_use_id": "a", "content": {}},
    {"type": "made_up_next_year"},
]


def check(**changes: Any) -> messages.Checked:
    request = {k: v for k, v in {**REQUEST, **changes}.items() if v != "leave out"}
    return messages.check_request(json.dumps(request).encode(), MODELS)


class RequestTest(unittest.TestCase):
    def assert_refused(self, reason: DoorReason, call, *arguments, **named) -> None:
        with self.assertRaises(DoorRefusal) as caught:
            call(*arguments, **named)
        self.assertEqual(reason, caught.exception.reason, str(caught.exception))

    def sent(self, checked: messages.Checked) -> dict[str, Any]:
        return json.loads(checked.body)

    def test_plain_request_passes_unchanged(self):
        checked = check()
        self.assertEqual(REQUEST, self.sent(checked))
        self.assertEqual((MODEL, False, ()), (checked.model, checked.stream, checked.removed))

    def test_everything_an_agent_needs_passes_unchanged(self):
        source = {"type": "base64", "media_type": "image/png", "data": "AA=="}
        request = {
            "stream": True,
            "stop_sequences": ["x"],
            "system": [{"type": "text", "text": "a", "cache_control": {"type": "ephemeral"}}],
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": "medium"},
            "tools": [CUSTOM_TOOL, BASH_TOOL],
            "tool_choice": {"type": "auto"},
            "messages": [
                {"role": "user", "content": [TEXT_BLOCK, {"type": "image", "source": source}]},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "thinking", "thinking": "", "signature": "s"},
                        {"type": "tool_use", "id": "t", "name": "bash", "input": {"a": 1.5}},
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": "t", "content": [TEXT_BLOCK]},
                        {"type": "tool_result", "tool_use_id": "t", "content": "ok",
                         "is_error": True},
                    ],
                },
            ],
        }
        checked = check(**request)
        self.assertEqual({**REQUEST, **request}, self.sent(checked))
        self.assertTrue(checked.stream)

    def test_tools_of_the_provider_are_taken_out(self):
        for tool in PROVIDER_TOOLS:
            checked = check(tools=[CUSTOM_TOOL, tool])
            self.assertEqual([CUSTOM_TOOL], self.sent(checked)["tools"])
            self.assertEqual((tool["type"],), checked.removed)

    def test_no_empty_list_of_tools_is_sent(self):
        checked = check(tools=[SEARCH_TOOL], tool_choice={"type": "any"})
        self.assertEqual(REQUEST, self.sent(checked))

    def test_tool_servers_are_taken_out(self):
        servers = [{"type": "url", "url": ADDRESS, "name": "x"}]
        checked = check(mcp_servers=servers)
        self.assertEqual(REQUEST, self.sent(checked))
        self.assertEqual(("mcp_servers",), checked.removed)

    def test_a_provider_tool_cannot_be_demanded(self):
        self.assert_refused(
            DoorReason.FIELD_INVALID, check, tools=[CUSTOM_TOOL, SEARCH_TOOL],
            tool_choice={"type": "tool", "name": "web_search"},
        )

    def test_a_tool_in_the_cell_cannot_be_called_from_the_provider(self):
        tool = {**CUSTOM_TOOL, "allowed_callers": ["code_execution_20260521"]}
        self.assert_refused(DoorReason.FIELD_INVALID, check, tools=[tool])
        use = {"type": "tool_use", "id": "t", "name": "run_tests", "input": {}}
        for caller, allowed in (("direct", True), ("code_execution_20260521", False)):
            block = {**use, "caller": {"type": caller}}
            said = {"messages": [{"role": "assistant", "content": [block]}]}
            if allowed:
                check(**said)
            else:
                self.assert_refused(DoorReason.FIELD_INVALID, check, **said)

    def test_refuses_other_models(self):
        for model in ("claude-opus-5-6", MODEL.upper(), MODEL + " ", "", 1, None, [MODEL]):
            self.assert_refused(DoorReason.MODEL_NOT_ALLOWED, check, model=model)

    def test_refuses_unknown_fields_everywhere(self):
        for changes in (
            {"container": "c"},
            {"inference_geo": "x"},
            {"metadata": {"user_id": "someone"}},
            {"messages": [{"role": "user", "content": "a", "more": 1}]},
            {"messages": [{"role": "user", "content": [{**TEXT_BLOCK, "more": 1}]}]},
            {"system": [{**TEXT_BLOCK, "more": 1}]},
            {"tools": [{**CUSTOM_TOOL, "more": 1}]},
            {"tool_choice": {"type": "auto", "more": 1}},
        ):
            self.assert_refused(DoorReason.FIELD_UNKNOWN, check, **changes)

    def test_every_known_value_of_the_loose_fields_passes(self):
        for changes in (
            *({"thinking": {"type": kind}} for kind in ("adaptive", "disabled", "between_tools")),
            {"thinking": {"type": "adaptive", "display": "summarized"}},
            {"thinking": {"type": "enabled", "budget_tokens": 1024, "display": "omitted"}},
            *({"output_config": {"effort": effort}}
              for effort in ("low", "medium", "high", "xhigh", "max", None)),
            {"output_config": {"effort": "low", "format": SCHEMA}},
            {"output_config": {}},
            {"stop_sequences": ["a", "b"]},
            *({"cache_control": cache} for cache in CACHES),
            *({"tools": [{**CUSTOM_TOOL, "cache_control": cache}]} for cache in CACHES),
            *({"system": [{**TEXT_BLOCK, "cache_control": cache}]} for cache in CACHES),
        ):
            self.assertEqual({**REQUEST, **changes}, self.sent(check(**changes)))

    def test_refuses_unknown_fields_and_values_in_the_loose_fields(self):
        for changes in (
            {"thinking": {"type": "made_up"}},
            {"thinking": {"type": "adaptive", "made_up": 1}},
            {"thinking": {"type": "adaptive", "budget_tokens": 1024}},
            {"thinking": {"type": "adaptive", "display": "updates"}},
            {"thinking": {"type": "disabled", "display": "omitted"}},
            {"output_config": {"made_up": 1}},
            {"output_config": {"effort": "made_up"}},
            {"output_config": {"task_budget": {"type": "tokens", "total": 1}}},
            {"output_config": {"format": {"type": "made_up", "schema": {}}}},
            {"output_config": {"format": {**SCHEMA, "made_up": 1}}},
            *({"cache_control": cache} for cache in WRONG_CACHES),
        ):
            with self.subTest(changes):
                self.assert_refused(DoorReason.FIELD_UNKNOWN, check, **changes)

    def test_refuses_unknown_cache_control_in_blocks_and_tools(self):
        for cache in WRONG_CACHES:
            marked = {**TEXT_BLOCK, "cache_control": cache}
            result = {"type": "tool_result", "tool_use_id": "t", "content": [marked]}
            for changes in (
                {"system": [marked]},
                {"messages": [{"role": "user", "content": [marked]}]},
                {"messages": [{"role": "user", "content": [result]}]},
                {"tools": [{**CUSTOM_TOOL, "cache_control": cache}]},
            ):
                with self.subTest(changes):
                    self.assert_refused(DoorReason.FIELD_UNKNOWN, check, **changes)

    def test_refuses_wrong_types_in_the_loose_fields(self):
        for changes in (
            {"stop_sequences": [[]]}, {"stop_sequences": ["a", 1]}, {"stop_sequences": "a"},
            {"thinking": {"type": "enabled", "budget_tokens": "1024"}},
            {"thinking": "adaptive"}, {"output_config": []}, {"cache_control": "ephemeral"},
            {"output_config": {"format": {"type": "json_schema", "schema": "x"}}},
        ):
            with self.subTest(changes):
                self.assert_refused(DoorReason.FIELD_INVALID, check, **changes)

    def test_refuses_too_much_nesting_wherever_it_is(self):
        results: list[Any] = []
        for _ in range(MOST_DEEP):
            results = [{"type": "tool_result", "tool_use_id": "t", "content": results}]
        deep: dict[str, Any] = {}
        for _ in range(MOST_DEEP):
            deep = {"a": deep}
        for changes in (
            {"messages": [{"role": "user", "content": results}]},
            {"tools": [{**CUSTOM_TOOL, "input_schema": deep}]},
            {"made_up": deep},
        ):
            self.assert_refused(DoorReason.TOO_DEEP, check, **changes)
        for levels in (MOST_DEEP + 1, MOST_VALUES):
            self.assert_refused(
                DoorReason.TOO_DEEP, messages.check_request, b"[" * levels + b"]" * levels, MODELS
            )

    def test_refuses_too_many_values_before_it_reads_them(self):
        """They take far more memory than the text they come in."""
        many = b'{"stop_sequences":[' + b"[]," * (MOST_VALUES // 2) + b"[]]}"
        self.assert_refused(DoorReason.TOO_LARGE, messages.check_request, many, MODELS)

    def test_refuses_what_the_provider_would_fetch(self):
        """An address in a request would make the provider visit it, with data in it."""
        for kind in ("image", "document"):
            for source in ({"type": "url", "url": ADDRESS}, {"type": "file", "file_id": "f"}):
                block = {"type": kind, "source": source}
                inside = {"type": "tool_result", "tool_use_id": "t", "content": [block]}
                wrapped = {
                    "type": "document", "source": {"type": "content", "content": [block]},
                }
                for content in (block, inside, wrapped):
                    self.assert_refused(
                        DoorReason.SOURCE_NOT_ALLOWED, check,
                        messages=[{"role": "user", "content": [content]}],
                    )

    def test_refuses_blocks_of_provider_tools(self):
        for block in SERVER_BLOCKS:
            self.assert_refused(
                DoorReason.FIELD_INVALID, check,
                messages=[{"role": "assistant", "content": [block]}],
            )

    def test_refuses_missing_fields(self):
        for name in ("model", "max_tokens", "messages"):
            self.assert_refused(DoorReason.FIELD_MISSING, check, **{name: "leave out"})

    def test_refuses_wrong_types(self):
        for changes in (
            {"stream": "yes"}, {"messages": {}}, {"messages": [1]}, {"tools": {}},
            {"tools": ["a"]}, {"max_tokens": True}, {"max_tokens": 1.5}, {"system": 1},
            {"messages": [{"role": "system", "content": "a"}]},
            {"messages": [{"role": "user", "content": 1}]}, {"tool_choice": "auto"},
        ):
            self.assert_refused(DoorReason.FIELD_INVALID, check, **changes)

    def test_refuses_what_two_programs_could_read_differently(self):
        good = json.dumps(REQUEST)
        twice = good[:-1] + f', "model": "{MODEL}"' + "}"
        for text in (twice, good + "x", "[]x", "", "[" * 100_000, good[:-1] + ',"a":NaN}'):
            self.assert_refused(
                DoorReason.NOT_JSON, messages.check_request, text.encode(), MODELS
            )
        self.assert_refused(DoorReason.NOT_JSON, messages.check_request, b"\xff", MODELS)
        self.assert_refused(DoorReason.FIELD_INVALID, messages.check_request, b"[]", MODELS)


class AnswerTest(unittest.TestCase):
    def assert_ended(self, reason: DoorReason, check_, value: dict[str, Any]) -> None:
        with self.assertRaises(DoorRefusal) as caught:
            check_(value)
        self.assertEqual(reason, caught.exception.reason)

    def test_plain_answers_pass(self):
        messages.check_answer(MESSAGE)
        for event in EVENTS:
            messages.check_event(event)

    def test_an_answer_that_used_a_tool_of_the_provider(self):
        used = DoorReason.PROVIDER_TOOL_USED
        for block in SERVER_BLOCKS:
            self.assert_ended(
                used, messages.check_answer, {**MESSAGE, "content": [TEXT_BLOCK, block]}
            )
            self.assert_ended(
                used, messages.check_event, {**BLOCK_START, "content_block": block}
            )
        usage = {**USAGE, "server_tool_use": {"web_search_requests": 1}}
        self.assert_ended(used, messages.check_answer, {**MESSAGE, "usage": usage})
        self.assert_ended(used, messages.check_event, {**DELTA, "usage": usage})
        self.assert_ended(
            used, messages.check_answer, {**MESSAGE, "stop_reason": "pause_turn"}
        )

    def test_none_of_it_used_is_fine(self):
        usage = {**USAGE, "server_tool_use": {"web_search_requests": 0}}
        messages.check_answer({**MESSAGE, "usage": usage})
        messages.check_answer({**MESSAGE, "usage": {**USAGE, "server_tool_use": None}})

    def test_unknown_answers(self):
        unknown = DoorReason.ANSWER_NOT_UNDERSTOOD
        self.assert_ended(unknown, messages.check_answer, {"type": "other"})
        self.assert_ended(unknown, messages.check_answer, {**MESSAGE, "content": "x"})
        self.assert_ended(unknown, messages.check_event, {"type": "made_up"})
        changed = copy.deepcopy(BLOCK_DELTA)
        changed["delta"]["type"] = "made_up"
        self.assert_ended(unknown, messages.check_event, changed)

    def test_usage_adds_up_over_a_stream(self):
        usage: dict[str, Any] = {}
        for event in EVENTS:
            messages.add_usage(usage, event)
        self.assertEqual(USAGE, usage)
        self.assertEqual({}, messages.add_usage({}, {**START, "message": 1}))
