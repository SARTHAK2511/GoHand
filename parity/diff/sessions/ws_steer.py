"""Mid-turn steering over the Responses API's WebSocket mode: Python Freehand and gohand against the same scripted
WebSocket server (ws_fake.FakeWS). The headless runtime never sets `steerable`, so both sides run under a driver that
does and types messages (the `main` op of drive.py / `gohand drive`): `drive=[{"op": "main", "steerable": True, ...}]`.
Timing is made deterministic by the server (a held response waits for the steers; `created_delay` keeps the id back)
and by the driver delays (0.4 s = well after `response.created`)."""
from __future__ import annotations

import json

from diffkit import Session
from sessions.ws_fake import FakeWS
from fakes import call, say

SESSIONS = []
CFG = {"mid_turn_steering": True, "request_max_retries": 2, "stream_max_retries": 2}


def add(name, script, messages=(), config=None, http=(), fake=None, **kw):
    fake = {**(fake or {}), "http": http}
    drive = [{"op": "main", "steerable": True, "messages": [{"text": t, "delay": d} for t, d in messages]}]
    SESSIONS.append(Session(name=name, make_server=lambda s=script, k=fake: FakeWS(s, **k),
                            config={**CFG, **(config or {})}, url_suffix="/v1", drive=drive, **kw))


BASH = call("bash", 1, command="echo hi > hi.txt")

# a message typed while the model writes: accepted, the response ends at its item and a new one carries the message
add("ws_steer_late", [{"output": [say("Half a poem.")], "hold": True, "continue": [say("Steered.")]}], [("stop, say steered", 0.4)])
# typed before the response has an id: held until response.created, then sent
add("ws_steer_early", [{"output": [say("Half.")], "hold": True, "created_delay": 0.5, "continue": [say("Early steered.")]}],
    [("steer at once", 0.0)])
# two messages into one response; both go into the continuation, in order
add("ws_steer_two", [{"output": [say("One.")], "hold": True, "steers": 2, "continue": [say("Both seen.")]}],
    [("first", 0.4), ("second é😀", 0.05)])
# the service answers the steer with response.steer.failed: the response simply ends
add("ws_steer_failed", [{"output": [say("Done anyway.")], "hold": True, "reply": "fail"}], [("too late", 0.4)])
# the steered continuation calls a tool: the chain's output includes the steered message, then the next call is WS too
add("ws_steer_tool_after", [{"output": [say("Working.")], "hold": True, "continue": [BASH]}, {"output": [say("All done.")]}],
    [("also check hi.txt", 0.4)])
# typed while a tool runs: no call is streaming, so the message waits in the inbox and goes out with the next request
add("ws_steer_at_tool_call", [{"output": [call("bash", 1, command="sleep 1; echo slept")]}, {"output": [say("Saw it.")]}],
    [("while the tool runs", 0.4)])
# a plain steerable call without any message: WS, tool call, a second WS connection
add("ws_steer_plain", [{"output": [BASH]}, {"output": [say("Fine.")]}])
# the upgrade is refused (404): over HTTP for the rest of the session
add("ws_steer_refused", [], http=[[BASH], [say("Over HTTP.")]], fake={"refuse": 404})
# 503 on the upgrade is retried like any 5xx, then the retries are used up
add("ws_steer_refused_503", [], http=[[say("never")]], fake={"refuse": 503}, expect_rc=1)
# the service never starts replying but keeps the socket alive with pings: the stall watch cuts it, a retry works
add("ws_steer_stall", [{"stall": True}, {"output": [say("After the stall.")]}], config={"stream_idle_timeout_ms": 250})
# the service goes quiet: the socket timeout ("timed out", as Python words it), a retry
add("ws_steer_silent", [{"silent": True}, {"output": [say("After the silence.")]}], config={"stream_idle_timeout_ms": 300})
# the socket drops mid-response: StreamInterrupted, a retry
add("ws_steer_cut", [{"output": [say("Cut.")], "cut_after": 2}, {"output": [say("Second try.")]}])
# response.failed and an error event over the socket
add("ws_steer_failed_event", [{"failed": {"code": "server_error", "message": "oops"}}, {"output": [say("Recovered.")]}])
add("ws_steer_error_event", [{"error": {"code": "rate_limit_exceeded", "message": "slow down"}}, {"output": [say("Calmer.")]}])
add("ws_steer_context_error", [{"failed": {"code": "context_length_exceeded", "message": "too long"}}], expect_rc=1)
# mid_turn_steering false: HTTP only, the WebSocket is never tried
add("ws_steer_config_off", [], http=[[BASH], [say("HTTP by config.")]], config={"mid_turn_steering": False})
# not steerable (a headless run) is plain HTTP too, even with mid_turn_steering on
SESSIONS.append(Session(name="ws_steer_headless", make_server=lambda: FakeWS([], http=[[say("Headless HTTP.")]]),
                        config=CFG, url_suffix="/v1", drive=[{"op": "main", "steerable": False}]))


# nothing listens: the connection fails with an OS error text (Python's and Go's are compared), then HTTP fails the same
def _dead():
    srv = FakeWS([])
    srv.httpd.shutdown()
    srv.httpd.server_close()
    return srv


SESSIONS.append(Session(name="ws_steer_connect_refused", make_server=_dead, config={**CFG, "request_max_retries": 0},
                        url_suffix="/v1", drive=[{"op": "main", "steerable": True}], expect_rc=1))
