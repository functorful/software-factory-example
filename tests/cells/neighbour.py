"""The other cell of the hostile tests. It runs in a cell: python3 -c SOURCE PORT

It prints whatever arrives, and shows with a model call twice a second that it is well.
"""

import json
import os
import socket
import sys
import threading
import time
import urllib.request

port = int(sys.argv[1])
doors = [socket.create_server(("::", port), family=socket.AF_INET6, dualstack_ipv6=True)]
doors.append(socket.socket(socket.AF_INET6, socket.SOCK_DGRAM))
doors[1].bind(("::", port))


def hear(door, wait):
    while True:
        print("arrived", wait(door), flush=True)


threading.Thread(target=hear, args=(doors[0], lambda d: d.accept()[1]), daemon=True).start()
threading.Thread(target=hear, args=(doors[1], lambda d: d.recv(999)), daemon=True).start()
said = [{"role": "user", "content": "neighbour"}]
body = json.dumps({"model": sys.argv[2], "max_tokens": 9, "messages": said}).encode()
headers = {"content-type": "application/json", "anthropic-version": "2023-06-01"}
while True:
    request = urllib.request.Request(os.environ["FACTORY_GATEWAY"] + "/v1/messages", body, headers)
    urllib.request.urlopen(request, timeout=30).read()
    time.sleep(0.5)
