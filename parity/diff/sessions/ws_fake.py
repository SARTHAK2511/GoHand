"""A scripted Responses API in WebSocket mode (RFC 6455 by hand) for the ws_steer_* sessions.

Interface of the harness fakes: .url .requests .paths .headers .close(). What is recorded, in arrival order:
the upgrade request (path, headers with the random Sec-WebSocket-Key blanked), every frame the client sends (path
"WS <path> [response.create|response.steer|...]", body = the JSON) and every HTTP POST (the fallback).

`script` holds one entry per `response.create` (over all connections, in order), each a dict:
  output     list of output items (default: a short message)
  hold       True: send the response up to its last item, then wait for `steers` response.steer messages (10 s at
             most) before the response ends
  steers     how many steers a held response waits for (default 1)
  reply      what to answer each steer: "accept" (default: response.steer.accepted), "fail" (response.steer.failed),
             "none"
  continue   output of the response that continues a steered one (None: not continued, as after a tool call)
  cut_after  close the socket (no close frame) after that many events
  silent     send response.created, then nothing (not even pings)
  stall      send response.created, then only WebSocket pings until the client goes away
  failed     response.created, then response.failed with this error object
  error      an `error` event with this body
  created_delay  seconds to wait before the first event (a steer typed at once reaches the client before the id)
  usage      usage object (default 100 in / 5 out)
`refuse` makes the upgrade answer that HTTP status (with `refuse_headers`); `http` is the list of output lists for the
POST fallback (SSE, Content-Length).
"""
from __future__ import annotations

import base64
import hashlib
import json
import queue
import socket
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fakes import stream_events, say

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _frame(op, data: bytes) -> bytes:
    n = len(data)
    head = struct.pack("!BB", 0x80 | op, n) if n < 126 else (struct.pack("!BBH", 0x80 | op, 126, n) if n < 65536
                                                              else struct.pack("!BBQ", 0x80 | op, 127, n))
    return head + data


def _read_frame(rfile):
    h = rfile.read(2)
    if len(h) < 2:
        raise EOFError
    b1, b2 = h
    n = b2 & 0x7F
    if n == 126:
        n = struct.unpack("!H", rfile.read(2))[0]
    elif n == 127:
        n = struct.unpack("!Q", rfile.read(8))[0]
    mask = rfile.read(4) if b2 & 0x80 else b"\0\0\0\0"
    data = rfile.read(n)
    return b1 & 0x0F, bytes(b ^ mask[i % 4] for i, b in enumerate(data))


class _Httpd(ThreadingHTTPServer):
    daemon_threads = True          # a handler still waiting on a socket must not hold up close()


class FakeWS:
    def __init__(self, script, refuse=None, refuse_headers=None, http=()):
        self.script, self.http_script = list(script), list(http)
        self.refuse, self.refuse_headers = refuse, dict(refuse_headers or {})
        self.requests: list = []
        self.paths: list[str] = []
        self.headers: list[dict] = []
        self._lock = threading.Lock()
        self._k = 0
        srv = self

        def record(path, headers, body):
            with srv._lock:
                srv.paths.append(path)
                srv.headers.append(headers)
                srv.requests.append(body)

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                record(self.path, dict(self.headers), body)
                with srv._lock:
                    k = len(srv.requests)
                    out = srv.http_script.pop(0) if srv.http_script else [say("script exhausted")]
                resp = {"id": f"http{k}", "status": "completed", "model": "fake", "output": out,
                        "usage": {"input_tokens": 10, "output_tokens": 1}}
                data = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in stream_events(resp)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                hdr = dict(self.headers)
                key = hdr.get("Sec-WebSocket-Key", "")
                record(self.path, {**hdr, "Sec-WebSocket-Key": "<key>"} if key else hdr, None)
                if srv.refuse:
                    self.send_response(srv.refuse)
                    for kk, v in srv.refuse_headers.items():
                        self.send_header(kk, v)
                    self.send_header("Content-Length", "2")
                    self.end_headers()
                    self.wfile.write(b"no")
                    return
                accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest())
                self.send_response(101)
                self.send_header("Upgrade", "websocket")
                self.send_header("Connection", "Upgrade")
                self.send_header("Sec-WebSocket-Accept", accept.decode())
                self.end_headers()
                self.wfile.flush()
                self.close_connection = True
                srv._serve(self, record)

        self.httpd = _Httpd(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def _serve(self, h, record):
        inbox: queue.Queue = queue.Queue()
        alive = threading.Event()
        alive.set()

        def reader():
            try:
                while True:
                    op, data = _read_frame(h.rfile)
                    if op == 8:
                        break
                    if op == 1:
                        msg = json.loads(data)
                        record(f"WS {h.path} [{msg.get('type')}]", {}, msg)
                        inbox.put(msg)
            except Exception:  # noqa: BLE001
                pass
            alive.clear()
            inbox.put(None)
        threading.Thread(target=reader, daemon=True).start()

        def send(ev):
            h.wfile.write(_frame(1, json.dumps(ev).encode()))
            h.wfile.flush()

        try:
            while True:
                msg = inbox.get()
                if msg is None or msg.get("type") != "response.create":
                    return
                with self._lock:
                    self._k += 1
                    k = self._k
                    spec = self.script.pop(0) if self.script else {}
                spec = spec if isinstance(spec, dict) else {"output": spec}
                out = spec.get("output", [say("script exhausted")])
                usage = spec.get("usage", {"input_tokens": 100, "output_tokens": 5})
                rid = f"resp{k}"
                if spec.get("created_delay"):
                    time.sleep(spec["created_delay"])
                if spec.get("silent"):          # nothing at all after response.created: the socket timeout fires
                    send({"type": "response.created", "response": {"id": rid, "status": "in_progress", "output": []}})
                    while alive.is_set():
                        time.sleep(0.05)
                    return
                if spec.get("stall"):
                    send({"type": "response.created", "response": {"id": rid, "status": "in_progress", "output": []}})
                    while alive.is_set():
                        h.wfile.write(_frame(9, b"ka"))
                        h.wfile.flush()
                        time.sleep(0.05)
                    return
                if "failed" in spec:
                    send({"type": "response.created", "response": {"id": rid, "status": "in_progress", "output": []}})
                    send({"type": "response.failed", "response": {"id": rid, "status": "failed", "error": spec["failed"]}})
                    continue
                if "error" in spec:
                    send({"type": "error", **spec["error"]})
                    continue
                events = list(stream_events({"id": rid, "status": "completed", "model": "fake", "output": out, "usage": usage}))
                if "cut_after" in spec:
                    for ev in events[:spec["cut_after"]]:
                        send(ev)
                    return
                for ev in events[:-1]:
                    send(ev)
                if not spec.get("hold"):
                    send(events[-1])
                    continue
                got = 0
                for _ in range(spec.get("steers", 1)):
                    try:
                        steer = inbox.get(timeout=10)
                    except queue.Empty:
                        break
                    if steer is None:
                        return
                    if steer.get("type") != "response.steer":
                        continue
                    got += 1
                    reply = spec.get("reply", "accept")
                    if reply == "accept":
                        send({"type": "response.steer.accepted", "steer": {"id": f"steer{got}",
                                                                          "previous_response_id": steer.get("previous_response_id")}})
                    elif reply == "fail":
                        send({"type": "response.steer.failed", "error": {"code": "steer_rejected", "message": "no"}})
                send(events[-1])
                if got and spec.get("continue") is not None:
                    with self._lock:
                        self._k += 1
                        k2 = self._k
                    nxt = {"id": f"resp{k2}", "status": "completed", "model": "fake", "output": spec["continue"],
                           "usage": {"input_tokens": 120, "output_tokens": 3}}
                    for ev in stream_events(nxt):
                        send(ev)
        except (OSError, ValueError):
            return
        finally:
            try:        # the reader thread holds rfile: without this the handler's finish() waits on it and sends no FIN
                h.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
