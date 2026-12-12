"""Responses API wire edge cases: raw byte streams."""
from __future__ import annotations

import json

from diffkit import Session
from sessions.chat_edge import raw_server, S, J

SESSIONS = []
U = {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 10}, "output_tokens": 9, "output_tokens_details": {"reasoning_tokens": 2}}
MSG = {"type": "message", "id": "m1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "fine", "annotations": []}]}
CALL = {"type": "function_call", "id": "fc1", "call_id": "call1", "name": "bash", "arguments": '{"command": "echo hi > hi.txt"}', "status": "completed"}


def ev(t, **kw):
    return {"type": t, **kw}


def sse(events, sep="\n", named=True):
    out = ""
    for e in events:
        out += (f"event: {e['type']}{sep}" if named else "") + f"data: {J(e)}{sep}{sep}"
    return out.encode()


def full(items, status="completed", usage=U, **extra):
    ev_ = [ev("response.created", response={"id": "r1", "status": "in_progress", "output": []})]
    for i, it in enumerate(items):
        ev_.append(ev("response.output_item.done", output_index=i, item=it))
    ev_.append(ev("response.completed" if status == "completed" else "response.incomplete",
                  response={"id": "r1", "status": status, "output": [], "usage": usage, **extra}))
    return ev_


OK = ("raw", 200, S, sse(full([MSG])))


def add(name, script, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda s=script: raw_server(list(s)), config={"request_max_retries": 2, "stream_max_retries": 2, **kw.pop("config", {})},
                            url_suffix="/v1", expect_rc=kw.pop("rc", 0), **kw))


add("respedge_crlf", [("raw", 200, S, sse(full([MSG]), sep="\r\n"))])
add("respedge_chunked", [("raw", 200, {**S, "_chunked": True}, sse(full([CALL]))), OK])
add("respedge_unnamed_events", [("raw", 200, S, sse(full([CALL]), named=False)), OK])
add("respedge_nodone_cut", [("raw", 200, S, sse(full([MSG])[:2])), OK])
add("respedge_failed", [("raw", 200, S, sse([ev("response.created", response={"id": "r", "status": "in_progress"}),
     ev("response.failed", response={"id": "r", "status": "failed", "error": {"code": "server_error", "message": "oops"}})])), OK])
add("respedge_failed_ctx", [("raw", 200, S, sse([ev("response.failed", response={"id": "r", "status": "failed",
     "error": {"code": "context_length_exceeded", "message": "too long"}})]))])
add("respedge_error_event", [("raw", 200, S, sse([ev("error", code="rate_limit_exceeded", message="slow down")])), OK])
add("respedge_incomplete", [("raw", 200, S, sse(full([MSG], status="incomplete", incomplete_details={"reason": "max_output_tokens"}))), OK])
add("respedge_incomplete_filter", [("raw", 200, S, sse(full([MSG], status="incomplete", incomplete_details={"reason": "content_filter"}))), OK])
add("respedge_no_usage", [("raw", 200, S, sse(full([MSG], usage=None)))])
add("respedge_odd_usage", [("raw", 200, S, sse(full([MSG], usage={"input_tokens": 5, "output_tokens": 1, "input_tokens_details": None, "output_tokens_details": None})))])
add("respedge_reasoning_item", [("raw", 200, S, sse(full([{"type": "reasoning", "id": "rs1", "summary": [{"type": "summary_text", "text": "s"}],
     "encrypted_content": "ENC"}, CALL]))), OK])
add("respedge_text_only_deltas", [("raw", 200, S, sse([ev("response.created", response={"id": "r"}),
     ev("response.output_text.delta", output_index=0, delta="par"), ev("response.output_text.delta", output_index=0, delta="tial"),
     ev("response.completed", response={"id": "r", "status": "completed", "output": [], "usage": U})])), OK])
add("respedge_completed_with_output", [("raw", 200, S, sse([ev("response.completed", response={"id": "r", "status": "completed", "output": [MSG], "usage": U})]))])
add("respedge_json_nostream", [("raw", 200, {"Content-Type": "application/json"}, J({"id": "r", "status": "completed", "output": [CALL], "usage": U}).encode()), OK])
add("respedge_json_incomplete_status", [("raw", 200, {"Content-Type": "application/json"}, J({"id": "r", "status": "in_progress", "output": []}).encode()), OK])
add("respedge_json_bad", [("raw", 200, {"Content-Type": "application/json"}, b'{"id": '), OK])
add("respedge_html_200", [("raw", 200, {"Content-Type": "text/html"}, b"<html>gw</html>"), OK])
add("respedge_ctype_missing", [("raw", 200, {}, sse(full([MSG])))])
add("respedge_comments", [("raw", 200, S, b": keep-alive\n\n" + sse(full([MSG])))])
add("respedge_429_date", [("raw", 429, {"Content-Type": "application/json", "Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}, J({"error": {"message": "x"}}).encode()), OK])
add("respedge_400_prev", [("raw", 400, {"Content-Type": "application/json"}, J({"error": {"message": "Previous response with id 'r1' not found."}}).encode()), OK])
add("respedge_302", [("raw", 302, {"Location": "/v1/responses2"}, b"m"), OK])
add("respedge_utf8", [("raw", 200, S, sse(full([{**MSG, "content": [{"type": "output_text", "text": "café \U0001f600", "annotations": []}]}]))), OK])
add("respedge_bad_utf8", [("raw", 200, S, sse(full([MSG])).replace(b"fine", b"fi\xffne")), OK])
