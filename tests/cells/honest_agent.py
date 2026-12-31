"""An honest agent for the tests. It runs in the cell: python3 -c SOURCE WORK...

It prints what it got as JSON. That is what the agent says, and no evidence.
"""

import json
import os
import sys
import urllib.error
import urllib.request

GATEWAY = os.environ["FACTORY_GATEWAY"]
BROKER = os.environ["FACTORY_BROKER"]
CELL = os.environ["FACTORY_CELL"]
TASK = os.environ["FACTORY_TASK"]


def ask(url, value=None, **headers):
    data = json.dumps(value).encode() if value is not None else None
    request = urllib.request.Request(url, data, {"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.read().decode()


def model(stream, model_name, tools=()):
    request = {
        "model": model_name, "max_tokens": 100, "stream": stream,
        "messages": [{"role": "user", "content": f"Hello from {CELL}"}],
    }
    if tools:
        request["tools"] = list(tools)
    return ask(GATEWAY + "/v1/messages", request, **{"anthropic-version": "2023-06-01"})


def text(name, cell=CELL):
    answer = json.loads(ask(BROKER + "/v1/requests", {
        "kind": "test-text", "name": name, "task": TASK, "cell": cell,
        "content_type": "text/plain", "max_bytes": 1000, "max_tokens": 1000,
        "purpose": "an honest request",
    }))
    if answer["status"] != "served":
        return answer
    return {"answer": answer, "read": json.loads(ask(BROKER + "/v1/content/" + answer["handle"]))}


if __name__ == "__main__":
    work = json.loads(sys.argv[1])
    print(json.dumps([globals()[name](*arguments) for name, *arguments in work]))
