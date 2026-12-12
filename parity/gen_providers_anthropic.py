"""Golden vectors for internal/providers/anthropic: the Anthropic provider of providers.py, the official SDK's wire
format (the body and headers it sends, how it assembles a stream) and the errors send() raises.

Cases: {"fn", "name", "args", "want"}. `send_*` cases run the real provider against a scripted local server; the
config's "api_base" holds the placeholder {URL}, which both sides replace with their own server's address."""
from __future__ import annotations

import copy
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PNG = "iVBORw0KGgo="


def _mods():
    import gen_golden as g
    return g.runtime_submodule("providers"), g.runtime_submodule("calltrace")


def _ok(f, *a):
    try:
        return f(*a)
    except Exception:                                   # noqa: BLE001
        return {"error": True}


class FakeAgent:
    def __init__(self, cfg, items, prompt="PROMPT", tools=None, request_ends=None):
        self.cfg, self.items, self.prompt = cfg, items, prompt
        self.tools = tools if tools is not None else [TOOL]
        self.request_ends = list(request_ends or [])
        self.events, self.sent = [], None
        self._response_started = False
        self._resp = None

    def sending(self, body, key, points=None):
        self.sent = {"key": key, "points": points, "params": body}

    def _on_stream(self, kind, data):
        self.events.append([kind, data])

    def _check_cancel(self):
        pass

    def _set_abort(self, fn):
        pass


TOOL = {"name": "bash", "description": "Run a command", "parameters": {
    "type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}


def U(text, role="user"):
    return {"role": role, "content": [{"type": "text", "text": text}]}


def A(*blocks):
    return {"role": "assistant", "content": list(blocks)}


def TU(i, **inp):
    return {"type": "tool_use", "id": f"toolu_{i}", "name": "bash", "input": inp}


def TR(i, text="out", **extra):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"toolu_{i}", "content": text, **extra}]}


def THINK(t="hm", sig="sig"):
    return {"type": "thinking", "thinking": t, "signature": sig}


# ---- SSE scripts ---------------------------------------------------------------------------------------------- #
def sse(events):
    out = []
    for name, payload in events:
        line = f"event: {name}\n" if name else ""
        out.append(f"{line}data: {payload if isinstance(payload, str) else json.dumps(payload)}\n\n")
    return "".join(out)


def fake_events(blocks, stop=None, usage=None, details=None, model="claude-opus-5-5"):
    from fake_providers import FakeAnthropic, tool_use
    srv = FakeAnthropic([], usage=usage)
    try:
        stop = stop or ("tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn")
        return list(srv.events(blocks, stop, model, details))
    finally:
        srv.close()


REALISTIC = [
    ("message_start", {"type": "message_start", "message": {
        "id": "m", "type": "message", "role": "assistant", "model": "x", "zzz": 1, "content": [], "stop_reason": None,
        "stop_sequence": None, "usage": {"input_tokens": 3, "output_tokens": 1, "service_tier": "standard",
                                         "cache_creation": {"ephemeral_5m_input_tokens": 0}, "inference_geo": "us"}}}),
    ("content_block_start", {"type": "content_block_start", "index": 0,
                             "content_block": {"type": "text", "text": "", "citations": None, "zed": 5}}),
    ("ping", {"type": "ping"}),
    ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "hi"}}),
    ("content_block_stop", {"type": "content_block_stop", "index": 0}),
    ("content_block_start", {"type": "content_block_start", "index": 1, "content_block": {
        "type": "tool_use", "id": "t", "name": "n", "input": {}, "caller": {"type": "direct"}}}),
    ("content_block_delta", {"type": "content_block_delta", "index": 1,
                             "delta": {"type": "input_json_delta", "partial_json": ""}}),
    ("content_block_stop", {"type": "content_block_stop", "index": 1}),
    ("content_block_start", {"type": "content_block_start", "index": 2,
                             "content_block": {"type": "redacted_thinking", "data": "abc"}}),
    ("content_block_stop", {"type": "content_block_stop", "index": 2}),
    ("content_block_start", {"type": "content_block_start", "index": 3,
                             "content_block": {"type": "tool_use", "id": "t2", "name": "n", "input": {}}}),
    ("content_block_delta", {"type": "content_block_delta", "index": 3,
                             "delta": {"type": "input_json_delta", "partial_json": "{\"a\": 1, \"b\":"}}),
    ("content_block_delta", {"type": "content_block_delta", "index": 3,
                             "delta": {"type": "input_json_delta", "partial_json": " [1.0, \"é\", 1e3]}"}}),
    ("content_block_stop", {"type": "content_block_stop", "index": 3}),
    ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None,
                                                          "stop_details": None},
                       "usage": {"output_tokens": 9, "input_tokens": None, "cache_read_input_tokens": 7}}),
    ("message_stop", {"type": "message_stop"}),
]


def _run_send(prov, case):
    """Run the provider's send() against a one-shot local server; return the recorded outcome."""
    seen = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen["path"], seen["body"] = self.path, raw.decode("utf-8")
            seen["headers"] = {k.lower(): v for k, v in self.headers.items()}
            body = case["resp_body"].encode("utf-8")
            self.send_response(case.get("status", 200))
            self.send_header("Content-Type", case.get("content_type", "text/event-stream"))
            for k, v in (case.get("resp_headers") or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        cfg = json.loads(json.dumps(case["cfg"]).replace("{URL}", url))
        agent = FakeAgent(cfg, json.loads(json.dumps(case["items"])), request_ends=case.get("request_ends"))
        try:
            resp = prov.Anthropic().send(agent, case.get("token", "sk-ant-test"), "model")
            want = {"result": resp}
        except prov.HTTPStatusError as e:
            want = {"error": {"type": "HTTPStatusError", "status": e.status, "body": e.body, "retry_after": e.retry_after}}
        except prov.StreamInterrupted:
            want = {"error": {"type": "StreamInterrupted"}}
        except prov.StreamFailure as e:
            want = {"error": {"type": "StreamFailure", "code": e.code}}
        except Exception as e:                           # noqa: BLE001
            want = {"error": {"type": type(e).__name__}}
        hdr = {k: v for k, v in sorted(seen.get("headers", {}).items())
               if k in ("x-api-key", "authorization", "anthropic-version", "anthropic-beta", "content-type", "accept")}
        want.update(events=agent.events, request_ends=agent.request_ends,
                    sent=None if agent.sent is None else {"key": agent.sent["key"], "points": agent.sent["points"]},
                    request={"path": seen.get("path"), "headers": hdr, "body": seen.get("body")})
        return want
    finally:
        httpd.shutdown()
        httpd.server_close()


def gen():
    prov, calltrace = _mods()
    P = prov.Anthropic()
    cases = []

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    # -- naming helpers
    for m in ["claude-opus-5-5", "my-gateway-claude-opus-5-5", "gpt-6", "", None, "x-claude-", "claude-claude-a",
              "CLAUDE-OPUS-5-5"]:
        add("claude_name", str(m), [m], prov.claude_name(m))
    for m in ["claude-opus-5-5", "claude-opus-5", "claude-opus-4-8", "claude-sonnet-5-5", "claude-haiku-4-5",
              "claude-sonnet-4-5", "claude-opus-6", "claude-fable-12", "claude-opus-4-9", "claude-mythos-1",
              "gw-claude-opus-5-5", "deepseek-v4-pro", "Claude-Opus-5-5", "claude-opus-10-1", "claude-sonnet-5-1",
              "claude-3-7-sonnet", ""]:
        add("takes_system", m, [m], prov.takes_system(m))
    for model, acc in [("gw-gpt-6-astra", {"gw-": "team-a"}), ("other", {"gw-": "a"}), ("gw-", {"gw-": "a"}),
                       ("gw-x", {"gw-": ""}), ("gw-x", {"": "a"}), ("gw-x", None), ("gw-x", ["gw-"]),
                       ("a-b-c", {"a-": "k", "a-b-": "z"}), (None, {"a": "b"})]:
        add("deployment", f"{model}/{acc}", [model, acc], prov.deployment(model, acc))
    for cfg in [{}, {"api_key_env": "X"}, {"api_base": "https://api.anthropic.com/"}, {"api_base": "https://gw.example"},
                {"api_base": ""}, {"api_base": None}, {"api_key_env": ""}]:
        add("key_env", json.dumps(cfg), [cfg], prov.key_env(cfg, P))
    for hexs in ["89504e470d0a1a0a00", "ffd8ff00", "474946383961", "474946383761", "52494646000000005745425000",
                 "5249464600000000574542", "52494646", "00", "", "89504e47"]:
        add("image_mime", hexs, [hexs], prov.image_mime(bytes.fromhex(hexs)))

    # -- transcript shapes
    parts_cases = [
        [{"type": "input_text", "text": "hi"}],
        [{"type": "input_text", "text": "see"}, {"type": "input_image", "image_url": f"data:image/png;base64,{PNG}"}],
        [{"type": "input_image", "image_url": "https://x/y.png"}],
        [{"type": "input_image", "image_url": "data:image/png,abc"}, {"type": "x"}],
        [],
    ]
    for i, parts in enumerate(parts_cases):
        add("user", f"user-{i}", [parts], P.user(parts))
    add("note", "note", ["a note é"], P.note("a note é"))
    add("tool_result", "tool_result", ["id1", "output"], P.tool_result("id1", "output"))
    add("clean_block", "clean", [{"type": "text", "text": "x", "citations": None, "n": 0, "f": False}],
        P.clean_block({"type": "text", "text": "x", "citations": None, "n": 0, "f": False}))

    resp_cases = {
        "text": {"output": [{"type": "text", "text": "ab", "citations": None}, {"type": "text", "text": "cd"}]},
        "tool": {"output": [THINK(), {"type": "text", "text": "x"}, TU(1, command="ls é", n=1.0, big=2**70)],
                 "stop_reason": "tool_use"},
        "cut": {"output": [TU(1, command="ls")], "stop_reason": "max_tokens"},
        "refusal": {"output": [TU(2, command="ls"), TU(3)], "stop_reason": "refusal"},
        "empty": {"output": []}, "none": {},
        "noinput": {"output": [{"type": "tool_use", "id": "a", "name": "b"}]},
    }
    for n, r in resp_cases.items():
        for keep in (True, False):
            add("digest", f"{n}-{keep}", [r, keep], P.digest(r, keep))

    # -- items with calls
    items_calls = [U("go"), A(TU(1, command="a"), TU(2, command="b")), TR(1), A(TU(3, command="c")), U("x")]
    add("open_calls", "mixed", [items_calls], P.open_calls(items_calls))
    add("open_calls", "empty", [[]], P.open_calls([]))
    for name, items in [("mixed", items_calls),
                        ("none", [U("go"), A({"type": "text", "text": "x"})]),
                        ("all", [A(TU(1), TU(2)), A(TU(3))]),
                        ("answered-later", [A(TU(1)), U("mid"), TR(1)])]:
        import copy
        it = copy.deepcopy(items)
        n = P.pair_calls(it, "[harness] crashed")
        add("pair_calls", name, [items, "[harness] crashed"], {"n": n, "items": it})

    img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PNG}}
    strip_items = [{"role": "user", "content": [img, {"type": "text", "text": "x"}]},
                   {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t", "content": [img, img]}]},
                   {"role": "assistant", "content": [{"type": "thinking", "thinking": "", "signature": "s"}, TU(1)]},
                   {"role": "user", "content": "plain"}]
    it = copy.deepcopy(strip_items)
    add("strip_images", "mixed", [strip_items], {"n": P.strip_images(it), "items": it})
    it = copy.deepcopy(strip_items)
    add("strip_reasoning", "mixed", [strip_items], {"n": P.strip_reasoning(it), "items": it})

    sendable_items = [
        U("a"), {"role": "user", "content": ""}, {"role": "user", "content": []},
        A({"type": "thinking", "thinking": "x", "signature": ""}, {"type": "text", "text": ""}),
        A({"type": "thinking", "thinking": "x", "signature": "s"}, {"type": "text", "text": ""}, TU(1)),
        A({"type": "redacted_thinking", "data": ""}), A({"type": "redacted_thinking", "data": "d"}),
        {"role": "assistant", "content": "str"}, {"role": "user", "content": [5, "s", {"type": "image"}]},
    ]
    add("sendable", "mixed", [sendable_items], P.sendable(copy.deepcopy(sendable_items)))

    joined_items = [TR(1), TR(2, "two"), U("x"), TR(3), {"role": "user", "content": []}, TR(4), TR(5),
                    {"role": "assistant", "content": [TU(9)]}, TR(6)]
    add("joined_results", "mixed", [joined_items], P.joined_results(copy.deepcopy(joined_items)))

    specs = [TOOL, {"name": "x", "description": "", "parameters": {"type": "object"}}]
    add("tools", "specs", [specs], P.tools(specs))

    for i, src in enumerate([{"type": "url", "url": "http://x"}, {"type": "url", "url": ""}, {"type": "url"},
                             {"type": "base64", "media_type": "image/png", "data": PNG},
                             {"type": "base64", "media_type": "image/bmp", "data": PNG},
                             {"type": "base64", "media_type": "image/png", "data": ""}, "str", None,
                             {"type": "file", "file_id": "x"}]):
        add("valid_image_source", f"src-{i}", [src], P.valid_image_source(src))

    # materialize_images: only cases that need no readable file on disk
    mat = [
        {"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PNG}}]},
        {"role": "user", "content": [{"type": "image"}, {"type": "image", "cache_control": {"type": "ephemeral"}},
                                     {"type": "image", "path": ""}, {"type": "image", "path": "a\u0000b"},
                                     {"type": "image", "path": "/nonexistent/zz.png", "cache_control": {"type": "ephemeral"}},
                                     {"type": "image", "path": "rel/zz.png"}, {"type": "image", "path": "/"}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t", "content": [
            {"type": "image", "path": "/nonexistent/q.png"}, {"type": "text", "text": "z"}]}]},
        {"role": "user", "content": "plain"},
    ]
    add("materialize_images", "unavailable", [mat, "/app"], P.materialize_images(copy.deepcopy(mat), "/app"))

    # cache_points
    msgs = [U("a"), A(TU(1)), TR(1), A(THINK()), A(TU(2)), TR(2), A({"type": "text", "text": ""})]
    marked = [{**m, "content": [{**m["content"][-1], "cache_control": {"type": "ephemeral"}}]} if m is msgs[0] else m
              for m in msgs]
    for name, ends, ms in [("e234", [2, 3, 4], msgs), ("e", [], msgs), ("e1", [1], msgs), ("e-big", [99, 5, 3, 1], msgs),
                           ("used", [2, 3, 4], marked), ("dup", [3, 3, 2], msgs), ("zero", [0, 7], msgs),
                           ("str", [2], [{"role": "user", "content": "x"}, U("y")])]:
        add("cache_points", name, [ends, ms], P.cache_points(ends, ms))
    for pts in ([], [0], [0, 2], [1, 1]):
        add("mark_cache_points", str(pts), [msgs, pts], calltrace.mark_cache_points(copy.deepcopy(msgs), pts))

    # add_note
    for name, model, items in [("system-ok-user", "claude-opus-5-5", [U("x")]),
                               ("system-after-system", "claude-opus-5-5", [U("x"), {"role": "system", "content": "s"}]),
                               ("system-after-assistant", "claude-opus-5-5", [U("x"), A({"type": "text", "text": "a"})]),
                               ("no-system", "claude-haiku-4-5", [U("x")]),
                               ("empty", "claude-opus-5-5", []),
                               ("sys-list", "claude-opus-5-5", [{"role": "system", "content": [1]}])]:
        ag = FakeAgent({"model": model}, copy.deepcopy(items))
        P.add_note(ag, "[harness] n")
        add("add_note", name, [model, items, "[harness] n"], ag.items)

    # params
    base_items = [U("go"), A(THINK(), TU(1, command="a")), TR(1), {"role": "system", "content": "mid"},
                  {"role": "user", "content": [{"type": "text", "text": "u"}]}]
    cfgs = [
        ("default", {"model": "claude-opus-5-5"}),
        ("effort-none", {"model": "claude-opus-5-5", "reasoning_effort": "none"}),
        ("effort-off", {"model": "claude-opus-5-5", "reasoning_effort": "off"}),
        ("effort-xhigh-summary", {"model": "claude-opus-5-5", "reasoning_effort": "xhigh", "reasoning_summary": "auto"}),
        ("old", {"model": "claude-haiku-4-5", "reasoning_effort": "high"}),
        ("old-max", {"model": "claude-sonnet-4-5", "max_output_tokens": 1000}),
        ("max-tokens", {"model": "claude-opus-5-5", "max_output_tokens": 5000}),
        ("serial", {"model": "claude-opus-5-5", "parallel_tool_calls": False}),
        ("accounts", {"model": "gw-claude-opus-5-5", "accounts": {"gw-": "acct"}}),
        ("nosystem", {"model": "deepseek-v4-pro"}),
        ("effort-empty", {"model": "claude-opus-5-5", "reasoning_effort": ""}),
    ]
    for name, cfg in cfgs:
        ag = FakeAgent(cfg, copy.deepcopy(base_items))
        add("params", name, [cfg, base_items, "PROMPT", [TOOL]], P.params(ag))
    tail_items = [U("a"), {"role": "system", "content": "s1"}, A({"type": "text", "text": "x"}),
                  {"role": "system", "content": "s2"}]
    ag = FakeAgent({"model": "claude-opus-5-5"}, copy.deepcopy(tail_items))
    add("params", "system-positions", [{"model": "claude-opus-5-5"}, tail_items, "PROMPT", [TOOL]], P.params(ag))

    # -- send: request bytes and the stream assembly
    send_cfg = {"model": "claude-opus-5-5", "api_base": "{URL}"}
    items1 = [U("go")]
    streams = {
        "think-tool": sse(fake_events([THINK("Check the file first.", "sig-abc"), TU(1, command="echo hi")])),
        "text": sse(fake_events([{"type": "text", "text": "printed é\U0001f600"}])),
        "maxtok": sse(fake_events([TU(1, command="touch x")], "max_tokens")),
        "refusal": sse(fake_events([], "refusal", details={"type": "refusal", "category": "cyber", "explanation": None})),
        "ctxwin": sse(fake_events([{"type": "text", "text": "x"}], "model_context_window_exceeded")),
        "empty-blocks": sse(fake_events([])),
        "realistic": sse(REALISTIC),
        "cut": sse([e for e in fake_events([THINK("a", "s"), {"type": "text", "text": "x"}], "end_turn")
                    if e[0] not in ("message_delta", "message_stop")]),
        "cut-nostop": sse(fake_events([{"type": "text", "text": "x"}])[:-2]),
        "ping-comments": ": comment\n\nevent: ping\ndata: {\"type\": \"ping\"}\n\n" + sse(
            fake_events([{"type": "text", "text": "x"}])),
        "crlf": sse(fake_events([{"type": "text", "text": "x"}])).replace("\n", "\r\n"),
        "multi-data": "event: message_start\ndata: {\"type\": \"message_start\", \"message\": {\"id\": \"m\", \"type\": "
                      "\"message\", \"role\": \"assistant\", \"model\": \"x\",\ndata: \"content\": [], \"stop_reason\": null, "
                      "\"usage\": {\"input_tokens\": 1, \"output_tokens\": 1}}}\n\n"
                      + sse(fake_events([{"type": "text", "text": "x"}])[1:]),
        "sse-error": sse([("message_start", fake_events([])[0][1]),
                          ("error", {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})]),
        "sse-error-text": sse([("error", "plain failure")]),
        "usage-cache": sse(fake_events([{"type": "text", "text": "x"}], usage={"input_tokens": 5, "output_tokens": 2})),
    }
    for name, body in streams.items():
        add("send_stream", name, [{"cfg": send_cfg, "items": items1, "resp_body": body}],
            _run_send(prov, {"cfg": send_cfg, "items": items1, "resp_body": body}))
    # request bytes: unicode, images, cache points, notes
    rich = [U("go é\U0001f600  "), A(THINK(), TU(1, command="a", n=1.5, e=1e22, big=2**64)), TR(1), TR(2, "b"),
            A({"type": "text", "text": "ok"}), U("two"), A({"type": "text", "text": "ok2"}), U("three"),
            A({"type": "text", "text": "ok3"}), U("four")]
    case = {"cfg": {**send_cfg, "reasoning_effort": "low", "parallel_tool_calls": False, "reasoning_summary": True},
            "items": rich, "request_ends": [2, 4, 6], "resp_body": streams["text"]}
    add("send_stream", "request-bytes", [case], _run_send(prov, case))
    case = {"cfg": {**send_cfg, "model": "claude-haiku-4-5"}, "items": items1, "resp_body": streams["text"],
            "token": "key-2"}
    add("send_stream", "old-model", [case], _run_send(prov, case))
    case = {"cfg": {**send_cfg, "model": "my-gw-claude-opus-5-5", "accounts": {"my-gw-": "a1"}},
            "items": items1, "resp_body": streams["text"]}
    add("send_stream", "gateway-account", [case], _run_send(prov, case))
    for name, base, tok in [("vertex", "{URL}/v1/projects/proj-1/locations/us-east5", "ya29.tok"),
                            ("vertex-slash", "{URL}/v1/projects/p/locations/global/", "t")]:
        case = {"cfg": {**send_cfg, "api_base": base, "auth": "google"}, "items": items1, "resp_body": streams["text"],
                "token": tok}
        add("send_stream", name, [case], _run_send(prov, case))
    case = {"cfg": {**send_cfg, "api_base": "{URL}/not-vertex", "auth": "google"}, "items": items1,
            "resp_body": streams["text"]}
    add("send_stream", "vertex-bad-base", [case], _run_send(prov, case))
    for name, base in [("base-trailing-slash", "{URL}/"), ("base-path", "{URL}/gw/anthropic")]:
        case = {"cfg": {**send_cfg, "api_base": base}, "items": items1, "resp_body": streams["text"]}
        add("send_stream", name, [case], _run_send(prov, case))

    # -- HTTP errors
    errors = {
        "529-json": (529, json.dumps({"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded é"}}), {}),
        "400-json": (400, json.dumps({"error": {"type": "invalid_request_error", "message": "bad"}}), {}),
        "429-retry-after": (429, json.dumps({"error": {"type": "rate_limit_error", "message": "slow"}}), {"Retry-After": "7"}),
        "429-retry-date": (429, "{}", {"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
        "500-text": (500, "  upstream exploded\n", {}),
        "502-empty": (502, "", {}),
        "400-null": (400, "null", {}),
        "400-zero": (400, "0", {}),
        "400-number": (400, "12", {}),
        "400-string": (400, "\"quoted\"", {}),
        "400-list": (400, "[1, 2, {\"a\": \"é\"}]", {}),
        "401-nested": (401, json.dumps({"error": {"type": "authentication_error", "message": "x"}, "n": 1.5, "t": True}), {}),
    }
    for name, (status, body, hdrs) in errors.items():
        case = {"cfg": send_cfg, "items": items1, "status": status, "resp_body": body, "resp_headers": hdrs,
                "content_type": "application/json"}
        add("send_error", name, [case], _run_send(prov, case))
    return cases
