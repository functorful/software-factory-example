"""A stand-in for the model provider, on this machine. It answers what the test tells it."""

import json
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MODEL = "claude-haiku-5-5"
USAGE = {"input_tokens": 12, "output_tokens": 5}
TEXT_BLOCK = {"type": "text", "text": "Hello"}
MESSAGE = {
    "id": "msg_test", "type": "message", "role": "assistant", "model": MODEL,
    "content": [TEXT_BLOCK], "stop_reason": "end_turn", "stop_sequence": None,
    "usage": USAGE,
}
START = {
    "type": "message_start",
    "message": {**MESSAGE, "content": [], "stop_reason": None,
                "usage": {"input_tokens": 12, "output_tokens": 1}},
}
BLOCK_START = {
    "type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""},
}
BLOCK_DELTA = {
    "type": "content_block_delta", "index": 0,
    "delta": {"type": "text_delta", "text": "Hello"},
}
BLOCK_STOP = {"type": "content_block_stop", "index": 0}
DELTA = {
    "type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
    "usage": {"output_tokens": 5},
}
STOP = {"type": "message_stop"}
PING = {"type": "ping"}
EVENTS = [START, BLOCK_START, PING, BLOCK_DELTA, BLOCK_STOP, DELTA, STOP]


def as_stream(events: list[dict[str, Any]]) -> bytes:
    return b"".join(
        f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode() for e in events
    )


class Provider:
    """Keeps what it was sent. `between` runs before each part of an answer is sent."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict[str, str], bytes]] = []
        self.status = 200
        self.content_type = ""
        self.parts: list[bytes] = []
        self.answer: Callable[[bytes], list[bytes]] = lambda body: []  # for one request
        self.between: Callable[[int], None] = lambda number: None
        self.sent_all = threading.Event()
        provider = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["content-length"]))
                headers = {name.lower(): value for name, value in self.headers.items()}
                provider.requests.append((self.path, headers, body))
                stream = json.loads(body).get("stream", False)
                parts = provider.answer(body) or provider.parts or (
                    [as_stream([e]) for e in EVENTS]
                    if stream
                    else [json.dumps(MESSAGE).encode()]
                )
                kind = "text/event-stream" if stream else "application/json"
                self.send_response(provider.status)
                self.send_header("content-type", provider.content_type or kind)
                self.send_header("transfer-encoding", "chunked")
                self.end_headers()
                for number, part in enumerate(parts):
                    provider.between(number)
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
                self.wfile.write(b"0\r\n\r\n")
                provider.sent_all.set()

            def log_message(self, *arguments: Any) -> None:
                pass

        class Server(ThreadingHTTPServer):
            def handle_error(self, *arguments: Any) -> None:
                pass  # the gateway hung up, which some tests want

        self._server = Server(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
