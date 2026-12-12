"""Anthropic Messages wire edge cases: raw byte streams."""
from __future__ import annotations

from diffkit import Session
from sessions.chat_edge import raw_server, S, J

SESSIONS = []
ANTH = {"provider": "anthropic", "api_key_env": "FH_ANTHROPIC_KEY", "model": "claude-opus-5-5", "request_max_retries": 2, "stream_max_retries": 2}
AENV = {"FH_ANTHROPIC_KEY": "sk-ant-test"}
USAGE = {"input_tokens": 100, "cache_creation_input_tokens": 50, "cache_read_input_tokens": 850, "output_tokens": 1}


def ev(t, **kw):
    return {"type": t, **kw}


def start(usage=USAGE):
    return ev("message_start", message={"id": "msg_1", "type": "message", "role": "assistant", "model": "m", "content": [],
                                         "stop_reason": None, "stop_sequence": None, "usage": usage})


def text_block(i, t):
    return [ev("content_block_start", index=i, content_block={"type": "text", "text": ""}),
            ev("content_block_delta", index=i, delta={"type": "text_delta", "text": t}), ev("content_block_stop", index=i)]


def tool_block(i, args, tid="toolu_1", pieces=None):
    out = [ev("content_block_start", index=i, content_block={"type": "tool_use", "id": tid, "name": "bash", "input": {}})]
    for p in pieces or [args]:
        out.append(ev("content_block_delta", index=i, delta={"type": "input_json_delta", "partial_json": p}))
    return out + [ev("content_block_stop", index=i)]


def end(stop="end_turn", out_tok=40, **kw):
    return [ev("message_delta", delta={"stop_reason": stop, "stop_sequence": None, **kw}, usage={"output_tokens": out_tok}), ev("message_stop")]


def sse(events, sep="\n", named=True):
    out = ""
    for e in events:
        out += (f"event: {e['type']}{sep}" if named else "") + f"data: {J(e)}{sep}{sep}"
    return out.encode()


OK = ("raw", 200, S, sse([start(), *text_block(0, "fine"), *end()]))


def add(name, script, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda s=script: raw_server(list(s)), config={**ANTH, **kw.pop("config", {})},
                            env=AENV, expect_rc=kw.pop("rc", 0), **kw))


TOOL = '{"command": "echo hi > hi.txt"}'
add("anthedge_crlf", [("raw", 200, S, sse([start(), *text_block(0, "hi"), *end()], sep="\r\n"))])
add("anthedge_chunked", [("raw", 200, {**S, "_chunked": True}, sse([start(), *tool_block(0, TOOL, pieces=[TOOL[:9], TOOL[9:]]), *end("tool_use")])), OK])
add("anthedge_ping", [("raw", 200, S, sse([start(), ev("ping"), *text_block(0, "a"), ev("ping"), *end()]))])
add("anthedge_comment", [("raw", 200, S, b": hello\n\n" + sse([start(), *text_block(0, "a"), *end()]))])
add("anthedge_error_event", [("raw", 200, S, sse([start(), ev("error", error={"type": "overloaded_error", "message": "Overloaded"})])), OK])
add("anthedge_error_event_api", [("raw", 200, S, sse([start(), ev("error", error={"type": "api_error", "message": "Internal"})])), OK])
add("anthedge_cut_before_stop", [("raw", 200, S, sse([start(), *text_block(0, "half")])), OK])
add("anthedge_cut_no_start", [("raw", 200, S, b""), OK])
add("anthedge_bad_tool_json", [("raw", 200, S, sse([start(), *tool_block(0, '{"command": "ec'), *end("tool_use")])), OK])
add("anthedge_empty_tool_args", [("raw", 200, S, sse([start(), *tool_block(0, ""), *end("tool_use")])), OK])
add("anthedge_two_tools", [("raw", 200, S, sse([start(), *text_block(0, "go"), *tool_block(1, TOOL, "toolu_a"),
     *tool_block(2, '{"command": "echo 2"}', "toolu_b"), *end("tool_use")])), OK])
add("anthedge_redacted", [("raw", 200, S, sse([start(), ev("content_block_start", index=0, content_block={"type": "redacted_thinking", "data": "RED"}),
     ev("content_block_stop", index=0), ev("content_block_start", index=1, content_block={"type": "thinking", "thinking": "", "signature": ""}),
     ev("content_block_delta", index=1, delta={"type": "thinking_delta", "thinking": "t"}),
     ev("content_block_delta", index=1, delta={"type": "signature_delta", "signature": "SIG"}), ev("content_block_stop", index=1),
     *tool_block(2, TOOL), *end("tool_use")])), OK])
add("anthedge_unknown_block", [("raw", 200, S, sse([start(), ev("content_block_start", index=0, content_block={"type": "server_tool_use", "id": "s1", "name": "web_search", "input": {}}),
     ev("content_block_stop", index=0), *text_block(1, "x"), *end()]))])
add("anthedge_pause_turn", [("raw", 200, S, sse([start(), *text_block(0, "p"), *end("pause_turn")])), OK])
add("anthedge_max_tokens_tool", [("raw", 200, S, sse([start(), *tool_block(0, '{"command": "ec'), *end("max_tokens")])), OK])
add("anthedge_stop_sequence", [("raw", 200, S, sse([start(), *text_block(0, "p"), *end("stop_sequence")]))])
add("anthedge_no_stop_reason", [("raw", 200, S, sse([start(), *text_block(0, "p"), ev("message_delta", delta={}, usage={"output_tokens": 3}), ev("message_stop")])), OK])
add("anthedge_usage_variants", [("raw", 200, S, sse([start({"input_tokens": 10, "output_tokens": 1, "cache_creation": {"ephemeral_5m_input_tokens": 5, "ephemeral_1h_input_tokens": 7}}),
     *text_block(0, "u"), ev("message_delta", delta={"stop_reason": "end_turn"}, usage={"output_tokens": 4, "input_tokens": 12, "cache_read_input_tokens": 3}), ev("message_stop")]))])
add("anthedge_usage_null", [("raw", 200, S, sse([start({"input_tokens": 10, "output_tokens": 1, "cache_read_input_tokens": None}), *text_block(0, "u"), *end()]))])
add("anthedge_json_nostream", [("raw", 200, {"Content-Type": "application/json"}, J({"id": "m", "type": "message", "role": "assistant", "model": "m",
     "content": [{"type": "text", "text": "plain"}], "stop_reason": "end_turn", "stop_sequence": None, "usage": USAGE}).encode())])
add("anthedge_html_200", [("raw", 200, {"Content-Type": "text/html"}, b"<html>gw</html>"), OK])
add("anthedge_429_retry_after", [("raw", 429, {"Content-Type": "application/json", "Retry-After": "0"}, J({"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}}).encode()), OK])
add("anthedge_429_retry_after_ms", [("raw", 429, {"Content-Type": "application/json", "retry-after-ms": "10"}, J({"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}}).encode()), OK])
add("anthedge_529", [("raw", 529, {"Content-Type": "application/json"}, J({"type": "error", "error": {"type": "overloaded_error", "message": "busy"}}).encode()), OK])
add("anthedge_500_html", [("raw", 500, {"Content-Type": "text/html"}, b"<html>oops</html>"), OK])
add("anthedge_413", [("raw", 413, {"Content-Type": "application/json"}, J({"type": "error", "error": {"type": "request_too_large", "message": "too big"}}).encode())], rc=None)
add("anthedge_400_effort", [("raw", 400, {"Content-Type": "application/json"}, J({"type": "error", "error": {"type": "invalid_request_error", "message": "effort is not supported for this model"}}).encode()), OK])
add("anthedge_400_thinking_sig", [("raw", 400, {"Content-Type": "application/json"}, J({"type": "error", "error": {"type": "invalid_request_error", "message": "messages.1.content.0: Invalid `signature` in `thinking` block"}}).encode()), OK])
add("anthedge_302", [("raw", 302, {"Location": "/v1/messages2"}, b"m"), OK])
add("anthedge_utf8", [("raw", 200, S, sse([start(), *text_block(0, "café \U0001f600"), *end()]))])
add("anthedge_ctype_missing", [("raw", 200, {}, sse([start(), *text_block(0, "x"), *end()]))])
add("anthedge_refusal_nostop", [("raw", 200, S, sse([start(), *end("refusal", stop_details={"type": "refusal", "category": "cyber", "explanation": "no"})])), OK])
add("anthedge_partial_args_maxtokens", [("raw", 200, S, sse([start(), *tool_block(0, '{"command": "echo hi", "timeout": 3', pieces=['{"command": "echo hi", ', '"timeout": 3']), *end("max_tokens")])), OK])
add("anthedge_invalid_args_stream", [("raw", 200, S, sse([start(), *tool_block(0, "{'command': 1}"), *end("tool_use")])), OK], rc=None)
