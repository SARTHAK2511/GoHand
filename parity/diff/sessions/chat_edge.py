"""Chat Completions wire edge cases (GLM-5 via a gateway): raw byte streams a clean fake never sends."""
from __future__ import annotations

import json

from diffkit import Session
from fake_providers import _Server

SESSIONS = []
CFG = {"provider": "openai-chat", "api_key_env": None, "model": "glm-5", "request_max_retries": 2, "stream_max_retries": 2}
J = lambda o: json.dumps(o)


def chunk(delta=None, finish=None, **kw):
    c = {"choices": [{"index": 0, "delta": delta or {}, **({"finish_reason": finish} if finish else {})}]}
    c.update(kw)
    return c


USAGE = {"prompt_tokens": 120, "completion_tokens": 7, "total_tokens": 127}
OK = ("raw", 200, {"Content-Type": "text/event-stream"}, "".join(
    f"data: {J(c)}\n\n" for c in [chunk({"content": "ok"}, "stop"), {"choices": [], "usage": USAGE}]).encode() + b"data: [DONE]\n\n")


def raw_server(script):
    def respond(h, k, body):
        e = script[k] if k < len(script) else OK
        if e[0] == "tool":      # run a bash call
            e = ("raw", 200, {"Content-Type": "text/event-stream"}, e[1])
        _, status, headers, data = e
        chunked = headers.pop("_chunked", False)
        h.protocol_version = "HTTP/1.1"
        h.send_response(status)
        for kk, v in headers.items():
            h.send_header(kk, v)
        if chunked:
            h.send_header("Transfer-Encoding", "chunked")
        else:
            h.send_header("Content-Length", str(len(data)))
        h.end_headers()
        if chunked:
            for i in range(0, len(data), 7):
                p = data[i:i + 7]
                h.wfile.write(b"%x\r\n" % len(p) + p + b"\r\n")
            h.wfile.write(b"0\r\n\r\n")
        else:
            h.wfile.write(data)
        h.wfile.flush()
        h.close_connection = True
    return _Server(respond)


def sse(*events, sep="\n", tail=True, done=True):
    out = b""
    for e in events:
        out += (e if isinstance(e, bytes) else ("data: " + J(e)).encode()) + (sep + sep).encode()
    if done:
        out += b"data: [DONE]" + (sep + sep).encode()
    return out


def add(name, script, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda s=script: raw_server(list(s)), config={**CFG, **kw.pop("config", {})},
                            url_suffix="/v1", expect_rc=kw.pop("rc", 0), **kw))


S = {"Content-Type": "text/event-stream"}
TC = [chunk({"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": "c1", "type": "function",
      "function": {"name": "bash", "arguments": ""}}]}),
      chunk({"tool_calls": [{"index": 0, "function": {"arguments": '{"command": "echo hi > hi.txt"}'}}]}),
      chunk({}, "tool_calls"), {"choices": [], "usage": USAGE}]

add("chatedge_crlf_nospace", [("raw", 200, S, sse(*[chunk({"content": "he"}), chunk({"content": "llo"}, "stop"), {"choices": [], "usage": USAGE}],
     sep="\r\n").replace(b"data: ", b"data:"))])
add("chatedge_chunked", [("raw", 200, {**S, "_chunked": True}, sse(*TC)), OK])
add("chatedge_comments_ping", [("raw", 200, S, b": PING\n\n" + sse(chunk({"content": "a"}), {"type": "ping"}, chunk({"content": "b"}, "stop"),
     {"choices": [], "usage": USAGE}))])
add("chatedge_reasoning_fields", [("raw", 200, S, sse(
     chunk({"reasoning": "think1 "}), chunk({"reasoning_content": "think2"}), chunk({"reasoning_details": [{"type": "reasoning.text", "text": "t3"}]}),
     chunk({"content": "answer"}), chunk({}, "stop", usage={"prompt_tokens": 50, "completion_tokens": 9,
     "completion_tokens_details": None, "prompt_tokens_details": {"cached_tokens": None}}))), OK])
add("chatedge_tools_noindex", [("raw", 200, S, sse(
     chunk({"tool_calls": [{"id": "c1", "type": "function", "function": {"name": "bash", "arguments": '{"command": "echo '}}]}),
     chunk({"tool_calls": [{"id": "c1", "function": {"arguments": 'hi > hi.txt"}'}}]}),
     chunk({}, "tool_calls"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_tools_null_args", [("raw", 200, S, sse(
     chunk({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "bash", "arguments": None}}]}),
     chunk({"tool_calls": [{"index": 0, "function": {"arguments": '{"command": "echo 1"}'}}]}),
     chunk({"tool_calls": [{"index": 1, "id": "c2", "type": "function", "function": {"name": "bash", "arguments": '{"command": "echo 2"}'}}]}),
     chunk({"content": ""}, "tool_calls"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_no_done_no_finish", [("raw", 200, S, sse(chunk({"content": "half"}), done=False)), OK])
add("chatedge_no_usage", [("raw", 200, S, sse(chunk({"content": "fine"}, "stop")))])
add("chatedge_cut_midline", [("raw", 200, S, b'data: {"choices": [{"index": 0, "delta": {"content": "x"}}]}\n\ndata: {"choi'), OK])
add("chatedge_error_event", [("raw", 200, S, sse({"error": {"message": "upstream overloaded", "code": 529}}, done=False)), OK])
add("chatedge_error_event_ctx", [("raw", 200, S, sse({"error": {"message": "maximum context length is 10 tokens", "code": "context_length_exceeded"}}, done=False))])
add("chatedge_html_200", [("raw", 200, {"Content-Type": "text/html"}, b"<html>gateway</html>"), OK])
add("chatedge_json_nostream", [("raw", 200, {"Content-Type": "application/json"}, J({"model": "glm-5", "usage": USAGE, "choices": [
     {"index": 0, "message": {"role": "assistant", "content": "plain", "reasoning_content": "r"}, "finish_reason": "stop"}]}).encode())])
add("chatedge_json_toolcall", [("raw", 200, {"Content-Type": "application/json"}, J({"usage": USAGE, "choices": [
     {"index": 0, "message": {"role": "assistant", "content": None, "tool_calls": [{"id": "c9", "type": "function",
      "function": {"name": "bash", "arguments": '{"command": "echo z > z.txt"}'}}]}, "finish_reason": "tool_calls"}]}).encode()), OK])
add("chatedge_json_incomplete", [("raw", 200, {"Content-Type": "application/json"}, b'{"choices": []}'), OK])
add("chatedge_json_bad", [("raw", 200, {"Content-Type": "application/json"}, b'{"choices": [{'), OK])
add("chatedge_utf8", [("raw", 200, S, sse(chunk({"content": "café \U0001f600  "}), chunk({"content": "ok"}, "stop"), {"choices": [], "usage": USAGE}).replace(b"ok", b"o\xffk")), OK])
add("chatedge_finish_length", [("raw", 200, S, sse(chunk({"content": "cut"}, "length"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_finish_content_filter", [("raw", 200, S, sse(chunk({"content": "cut"}, "content_filter"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_usage_in_finish", [("raw", 200, S, sse(chunk({"content": "u"}, "stop", usage={"prompt_tokens": 77, "completion_tokens": 3,
     "prompt_tokens_details": {"cached_tokens": 60}, "cost": 0.01})))])
add("chatedge_multi_choice", [("raw", 200, S, sse({"choices": [{"index": 0, "delta": {"content": "a"}}, {"index": 1, "delta": {"content": "b"}}]},
     chunk({}, "stop"), {"choices": [], "usage": USAGE}))])
add("chatedge_429_retry_after_date", [("raw", 429, {"Content-Type": "application/json", "Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"},
     J({"error": {"message": "slow down"}}).encode()), OK])
add("chatedge_429_retry_after_num", [("raw", 429, {"Content-Type": "application/json", "Retry-After": "0.5"}, J({"error": {"message": "x"}}).encode()), OK])
add("chatedge_503_plain", [("raw", 503, {"Content-Type": "text/plain"}, b"Service Unavailable"), OK])
add("chatedge_400_streamopts", [("raw", 400, {"Content-Type": "application/json"}, J({"error": {"message": "unknown field stream_options"}}).encode()), OK])
add("chatedge_302", [("raw", 302, {"Location": "/v1/chat/completions2", "Content-Type": "text/plain"}, b"moved"), OK])
add("chatedge_307", [("raw", 307, {"Location": "/v1/chat/completions2", "Content-Type": "text/plain"}, b"moved"), OK])
add("chatedge_empty_200", [("raw", 200, S, b""), OK])
add("chatedge_ctype_missing", [("raw", 200, {}, sse(chunk({"content": "nc"}, "stop"), {"choices": [], "usage": USAGE}))])
add("chatedge_big_reasoning_only", [("raw", 200, S, sse(chunk({"reasoning_content": "only thinking"}, "stop"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_json_bad_utf8", [("raw", 200, {"Content-Type": "application/json"}, b'{"choices": [{"message": {"content": "\xff"}}]}'), OK], rc=1)
add("chatedge_json_bad_ctrl", [("raw", 200, {"Content-Type": "application/json"}, b'{"choices": [\n{"message": "a\x01"}]}'), OK])
add("chatedge_tools_bad_escape", [("raw", 200, S, sse(
     chunk({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "bash", "arguments": '{"command": "a\\qb"}'}}]}),
     chunk({}, "tool_calls"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_tools_bad_u", [("raw", 200, S, sse(
     chunk({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "bash", "arguments": '{"command": "\\u12g4"}'}}]}),
     chunk({}, "tool_calls"), {"choices": [], "usage": USAGE})), OK])
add("chatedge_tools_ctrl", [("raw", 200, S, sse(
     chunk({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "bash", "arguments": '{"command": "a\nb"}'}}]}),
     chunk({}, "tool_calls"), {"choices": [], "usage": USAGE})), OK])

# ---- request-body variations over models / efforts / hosts (the body is compared byte for byte) ------------------- #
def _bodycase(name, **cfg):
    add(name, [("raw", 200, S, sse(chunk({"reasoning_content": "r"}), chunk({"tool_calls": [{"index": 0, "id": "c1", "type": "function",
         "function": {"name": "bash", "arguments": '{"command": "echo 1"}'}}]}), chunk({}, "tool_calls"), {"choices": [], "usage": USAGE})), OK],
        config=cfg)


for _i, _m in enumerate(["glm-5", "glm-4.6", "zai.glm-5", "z-ai/glm-5", "deepseek-v4-pro", "kimi-k2.5", "qwen3-max", "gpt-oss-120b",
                         "mistral-large", "gemini-3-pro", "minimax-m2", "claude-opus-5-5", "o3", "gpt-5", "grok-4", "llama-4"]):
    for _e in ("low", "medium", "high", "xhigh", "max", "none"):
        if _e in ("low", "xhigh", "none") and _i % 2:
            continue
        _bodycase(f"chatbody_{_i}_{_e}", model=_m, reasoning_effort=_e)
_bodycase("chatbody_extra", model="glm-5", request_extra={"thinking": {"type": "disabled"}, "temperature": 0.2})
_bodycase("chatbody_tokens", model="glm-5", max_output_tokens=1234, parallel_tool_calls=False, stream=False)
_bodycase("chatbody_sendreasoning", model="glm-5", send_reasoning=False)
_bodycase("chatbody_sendreasoning2", model="deepseek-v4-pro", send_reasoning=True, prompt_cache_key="k1", service_tier="flex")
