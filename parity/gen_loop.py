"""Golden vectors for internal/loop: the pure parts of freehand/runtime/agent.py (the pinned Python is the oracle).

Case format (see gen_golden.py): {"fn", "name", "args", "want"}. Functions:

  default_config []                 -> DEFAULT_CONFIG (ordered)
  pricing []                        -> PRICING (ordered rows)
  tool_specs [user]                 -> tool_specs(user)
  base_model [model]                -> base_model(model)
  account [cfg, usage, status]      -> meta after Agent.account(resp) {meta, cost_usd_journal}
  cached_pricing [models_json, model] -> account's cost_known/cost_usd with a models.json in FREEHAND_HOME
  invalid_arguments [name, args]    -> str | null
  text_size [value]                 -> [chars, images]
  estimate_tokens [t0, before, after] -> [est|null, bi, ai]
  viewed_images [before, after]     -> list | null
  image_size [payload]              -> {"kb","w"?,"h"?}
  image_payload [part]              -> str
  image_part [hex]                  -> part | null
  strip_image_parts [items]         -> [items, removed]
  strip_reasoning_items [items]     -> [items, removed]
  error_detail [body]               -> str
  model_error [status, body]        -> {"str","code","rejects","overflow","image_input"}
  retry_delay [attempt, r]          -> float (random.uniform patched to a + (b-a)*r)
  failure_text [cfg, meta_auth, status, body, retried_s] -> str
  status_line [meta, cfg, elapsed_min_seconds] -> str
  net [kind, msg]                   -> {"problem","connection_failure","network_error"} (exception descriptors)
  refused_here [kind, msg, api_base] -> bool
  plan_signs [cfg]                  -> bool
  key_env [cfg, provider]           -> str | null
  to_responses [items]              -> providers.to_responses(items)
  to_anthropic [items]              -> providers.to_anthropic(items)
  anthropic_id [raws]               -> [providers._anthropic_id(raw, shared mapping) ...] + the mapping
  convert [items, src, dst]         -> providers.convert(items, src, dst)
"""
from __future__ import annotations

import base64
import copy
import errno
import http.client
import json
import os
import random
import socket
import ssl
import sys
import tempfile
import urllib.error
from pathlib import Path

import common

common.setup_paths()
common.check_pin()


def _g():
    import importlib
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


def _agent(A, cfg=None, meta=None):
    d = tempfile.mkdtemp(prefix="gl_")
    a = A.Agent(Path(d))
    a.log_to_stderr = False
    a.cfg = {**A.DEFAULT_CONFIG, **(cfg or {})}
    if meta:
        a.meta.update(meta)
    return a


PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (640).to_bytes(4, "big") + (480).to_bytes(4, "big")
                       + b"\x08\x02\x00\x00\x00" + b"x" * 40).decode()
GIF = base64.b64encode(b"GIF89a" + (320).to_bytes(2, "little") + (200).to_bytes(2, "little") + b"\x00" * 30).decode()
JPG = base64.b64encode(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
                       b"\xff\xc0\x00\x11\x08\x01\xe0\x02\x80\x03" + b"\x00" * 30).decode()


def _rand_items(r: random.Random, n=None):
    items = []
    pool = [
        lambda: {"type": "message", "role": "user", "content": [{"type": "input_text", "text": r.choice(["hi", "x" * 40, "é中😀"])}]},
        lambda: {"type": "message", "role": "user", "content": [{"type": "input_image", "image_url": "data:image/png;base64," + PNG}]},
        lambda: {"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/gif", "data": GIF}}]},
        lambda: {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + JPG}}]},
        lambda: {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "ok " * r.randint(1, 20)}]},
        lambda: {"type": "function_call", "call_id": f"c{r.randint(1, 4)}", "name": "bash", "arguments": "{}"},
        lambda: {"type": "function_call_output", "call_id": f"c{r.randint(1, 4)}", "output": "out" * r.randint(0, 9)},
        lambda: {"type": "reasoning", "id": "r", "summary": [], "encrypted_content": "e" * r.randint(1, 50)},
        lambda: {"role": "user", "content": "plain text"},
        lambda: {"role": "assistant", "content": [{"type": "text", "text": "t"}, {"type": "tool_use", "id": "u1", "name": "bash", "input": {"command": "ls"}}]},
    ]
    for _ in range(n if n is not None else r.randint(0, 8)):
        items.append(r.choice(pool)())
    return items


def gen():
    A = _g().runtime_module()
    P = A._providers
    r = random.Random(11)
    cases = []

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    add("default_config", "default", [], A.DEFAULT_CONFIG)
    add("pricing", "table", [], [[k, v] for k, v in A.PRICING.items()])
    for u in ("root", "alice", "the current user", "é中"):
        add("tool_specs", u, [u], A.tool_specs(u))

    # ---- base_model -------------------------------------------------------------------------------------------- #
    models = ["gpt-6-astra", "GPT-6-ASTRA", "gw-gpt-6-astra", "deepseek/deepseek-reasoner", "my-gateway-claude-opus-5-5",
              "zai.glm-5", "glm-5", "z-ai/glm-5.3", "openai/gpt-oss-120b:free", "claude-sonnet-5-5@acct", "x/qwen3.8-max",
              "qwen3.8-flash", "unknown-model", "", None, 0, "a/b/c:d@e", "foo-grok-4", "bar-grok-4.7", "KIMI-K3",
              "moonshot/kimi-k3.1-pro", "mistral-large-4", "vendor-mistral-large-4", "claude-haiku-5-5", "gemini-2.5-pro",
              "models/gemini-2.5-flash-lite", "deepseek-v4.1-flash", "gw-deepseek-v4-flash", "gpt-5.6-luna", "pre-gpt-6-luna",
              "minimax-m3.1-flash", "MiniMax-M3", "a-gpt-6-sol", "x:y", "@only", "/", "é-gpt-6-sol"]
    for m in models:
        add("base_model", repr(m), [m], A.base_model(m))

    # ---- account ----------------------------------------------------------------------------------------------- #
    def acct(cfg, usage, name, extra_resp=None):
        a = _agent(A, cfg)
        a.meta["turn"] = 3
        resp = {"usage": usage, "status": "completed", "model": "m", "_latency_s": r.choice([0.0, 0.1234, 1.55, 12.3456])}
        resp.update(extra_resp or {})
        a._req = 7
        a.account(resp)
        j = [json.loads(l) for l in (a.log_dir / "journal.jsonl").read_text().splitlines()][-1]
        meta = {k: v for k, v in a.meta.items() if k not in ("t0", "session_id", "src_hash")}
        add("account", name, [{k: cfg[k] for k in cfg}, usage, resp["_latency_s"]],
            {"meta": meta, "cost_usd_journal": j["cost_usd"], "journal": {k: v for k, v in j.items() if k != "ts"}})

    for model in ("gpt-6-astra", "gw-gpt-6-astra", "claude-haiku-5-5", "gemini-2.5-pro", "grok-4.7", "minimax-m3", "glm-5",
                  "claude-opus-5-5", "unknown-model", "deepseek/deepseek-reasoner"):
        for inp in (0, 100, 1000, 99_999, 100_001, 200_001, 272_000, 272_001, 600_000):
            for cached, written in ((0, 0), (inp // 2, 0), (inp // 3, inp // 5), (inp, 10), (7, 9)):
                usage = {"input_tokens": inp, "input_tokens_details": {"cached_tokens": cached, "cache_write_tokens": written},
                         "output_tokens": r.choice([0, 50, 12345]), "output_tokens_details": {"reasoning_tokens": 20}}
                acct({"model": model}, usage, f"{model}/{inp}/{cached}/{written}")
    for i in range(200):
        pp = {"input": r.uniform(0, 1e-4), "cached_input": r.uniform(0, 1e-5), "output": r.uniform(0, 1e-3)}
        if r.random() < 0.5:
            pp["cache_write"] = r.uniform(0, 1e-4)
        if r.random() < 0.3:
            pp["long"] = {"input": r.uniform(0, 1e-4), "output": r.uniform(0, 1e-3)}
            pp["long_above"] = r.choice([1000, 50_000, None, 0])
        usage = {"input_tokens": r.randint(0, 300_000), "output_tokens": r.randint(0, 100_000),
                 "input_tokens_details": {"cached_tokens": r.randint(0, 1000), "cache_write_tokens": r.randint(0, 100)}}
        acct({"model": "x", "pricing_per_token": pp}, usage, f"rand{i}")
    for t in (1e-5, 0.1, 3.3e-7):
        pp = {"input": t, "cached_input": t / 10, "output": t * 5}
        for k in range(30):
            usage = {"input_tokens": r.randint(1, 5000), "input_tokens_details": {"cached_tokens": r.randint(0, 999)},
                     "output_tokens": r.randint(0, 999)}
            acct({"model": "fake", "pricing_per_token": pp}, usage, f"accum{t}/{k}")
    acct({"model": "nopricing"}, {"input_tokens": 5, "output_tokens": 6, "cost_usd": 0.0125}, "reported_cost")
    acct({"model": "nopricing"}, {"input_tokens": 5, "output_tokens": 6, "cost_usd": 3}, "reported_cost_int")
    acct({"model": "nopricing"}, {"input_tokens": 5, "output_tokens": 6}, "unknown_cost")
    acct({"model": "nopricing"}, {}, "empty_usage")
    acct({"model": "gpt-6-astra"}, None, "no_usage")
    acct({"model": "gpt-6-astra", "pricing_per_token": {}}, {"input_tokens": 1000}, "empty_pricing")

    # cached pricing from models.json
    for model, models_json in (
            ("acme/cool-1", {"models": {"acme/cool-1": {"pricing": {"input": 1e-6, "output": 2e-6}}}}),
            ("gw-cool-2", {"models": {"cool-2": {"pricing": {"input": 3e-6, "cached_input": 1e-7, "output": 4e-6}}}}),
            ("Cool-3", {"models": {"cool-3": {"pricing": {"input": 5e-7, "output": 1e-6}}}}),
            ("cool-4", {"models": {"cool-4": {"pricing": "bad"}}}),
            ("cool-5", {"models": []}),
            ("cool-6", [1])):
        d = tempfile.mkdtemp(prefix="gh_")
        (Path(d) / "models.json").write_text(json.dumps(models_json))
        os.environ["FREEHAND_HOME"] = d
        try:
            a = _agent(A, {"model": model})
            a.account({"usage": {"input_tokens": 1000, "output_tokens": 100}, "status": "completed"})
            add("cached_pricing", model, [models_json, model],
                {"cost_known": a.meta["cost_known"], "cost_usd": a.meta["cost_usd"]})
        finally:
            del os.environ["FREEHAND_HOME"]

    # ---- invalid_arguments --------------------------------------------------------------------------------------- #
    argsets = [{"command": "ls"}, {"command": "ls", "timeout_s": 5}, {"command": "ls", "timeout_s": 5.5},
               {"command": "ls", "timeout_s": "7"}, {"command": "ls", "timeout_s": " 7 "}, {"command": "ls", "timeout_s": "x"},
               {"command": "ls", "timeout_s": ""}, {"command": "ls", "timeout_s": None}, {"command": "ls", "timeout_s": True},
               {"command": "ls", "timeout_s": [1]}, {"command": "ls", "timeout_s": "٣"}, {"command": "ls", "timeout_s": "²"},
               {"command": 5}, {}, {"timeout_s": 3}, {"command": None}, [], "str", None, 5, {"command": "é" * 600},
               {"command": "ls", "timeout_s": 10 ** 30}, {"command": ["a"]}]
    for nm in ("bash", "other", None, "é"):
        for args in argsets:
            add("invalid_arguments", f"{nm}/{json.dumps(args)[:40]}", [nm, args], A.invalid_arguments(nm, args))

    # ---- transcript sizes / images ------------------------------------------------------------------------------- #
    for i in range(150):
        before, after = _rand_items(r), _rand_items(r)
        if r.random() < 0.5:
            after = copy.deepcopy(before) + _rand_items(r, r.randint(0, 3))
        add("text_size", f"s{i}", [before], list(A.text_size(before)))
        t0 = r.choice([0, 1000, 12345, 100000])
        est, bi, ai = A.estimate_tokens(t0, before, after)
        add("estimate_tokens", f"e{i}", [t0, before, after], [est, bi, ai])
        add("viewed_images", f"v{i}", [before, after], A.viewed_images(before, after))
        add("strip_image_parts", f"p{i}", [before], (lambda c: [c, A.strip_image_parts(c)])(copy.deepcopy(before)))
        add("strip_reasoning_items", f"q{i}", [before], (lambda c: [c, A.strip_reasoning_items(c)])(copy.deepcopy(before)))
    base = [{"role": "user", "content": [{"type": "text", "text": "look"}]}]
    img = {"role": "user", "content": [{"type": "text", "text": "[screenshot]"},
                                       {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PNG}}]}
    add("viewed_images", "view1", [base, base + [img]], A.viewed_images(base, base + [img]))
    add("viewed_images", "view2", [base, base + [{"role": "user", "content": [{"type": "text", "text": "x" * 500}, img["content"][1]]}]],
        A.viewed_images(base, base + [{"role": "user", "content": [{"type": "text", "text": "x" * 500}, img["content"][1]]}]))
    for name, payload in (("png", PNG), ("png_url", "data:image/png;base64," + PNG), ("gif", GIF), ("jpg", JPG), ("short", "QUJD"),
                          ("empty", ""), ("bad", "!!!!"), ("one", "A"), ("big", "A" * 90000), ("jpgnomarker", base64.b64encode(b"\xff\xd8\xff\x00").decode()),
                          ("pngshort", base64.b64encode(b"\x89PNG\r\n\x1a\n12").decode()), ("giftiny", base64.b64encode(b"GIF89a\x01").decode()),
                          ("nopad", PNG.rstrip("=")), ("junk", PNG[:20] + "$$" + PNG[20:])):
        add("image_size", name, [payload], A.image_size(payload))
    for part in ({"type": "image", "source": {"data": "D"}}, {"type": "image", "source": {"url": "U"}}, {"type": "image"},
                 {"type": "image", "source": {"data": ""}}, {"type": "image_url", "image_url": {"url": "x"}},
                 {"type": "input_image", "image_url": "y"}, {"type": "input_image"}, {"type": "image_url", "image_url": None}):
        add("image_payload", json.dumps(part), [part], A.image_payload(part))
    for name, raw in (("png", b"\x89PNG\r\n\x1a\nabc"), ("jpg", b"\xff\xd8\xffabc"), ("gif87", b"GIF87aabc"), ("gif89", b"GIF89aabc"),
                      ("webp", b"RIFF1234WEBPabc"), ("riff", b"RIFF1234WAVEabc"), ("txt", b"hello"), ("empty", b""), ("short", b"\x89PNG")):
        add("image_part", name, [raw.hex()], A.image_part(raw))

    # ---- errors --------------------------------------------------------------------------------------------------- #
    bodies = [
        "", "   ", "plain text", "x" * 500, json.dumps({"error": {"message": "bad thing", "code": "invalid_request_error"}}),
        json.dumps({"error": {"message": "  ", "detail": "d1"}}), json.dumps({"error": "just a string"}),
        json.dumps({"error": None}), json.dumps({"detail": "top detail"}), json.dumps({"message": "m"}),
        json.dumps([{"error": {"message": "listed"}}]), json.dumps([]), json.dumps([1, 2]), json.dumps(5), json.dumps("s"),
        json.dumps({"error": {"error_description": "oauth text"}}), json.dumps({"error": {"message": 5, "detail": "dd"}}),
        json.dumps({"error": {"message": 'litellm.APIError: x {"error": {"message": "You have exceeded your monthly quota"}} model group failed'}}),
        json.dumps({"error": {"message": 'oops {"a": 1} tail'}}), json.dumps({"error": {"message": "pre {bad json"}}),
        json.dumps({"error": {"message": 'nested {"error": {"message": "{\\"error\\": {\\"message\\": \\"deep one\\"}}"}}'}}),
        "<html><head><title> Bad Gateway </title></head><body>x</body></html>", "<p>Hello   <b>world</b>\n\tnow</p>",
        "<title></title>", "{not json", '{"error": {"message": "ünï" , "code": "x"}}', json.dumps({"error": {"message": "é" * 600}}),
        json.dumps({"error": {"type": "invalid_request_error", "message": "messages.3.content: missing field `type`"}}),
        json.dumps({"detail": "input[2]: invalid type: map, expected a string"}),
        json.dumps({"error": {"message": "messages[0].content.0 unknown variant `x`"}}),
        json.dumps({"error": {"message": "messages.1.content.0.text: Field required: missing field"}}),
        json.dumps({"error": {"message": "input.0 unknown field `zz` here"}}),
        json.dumps({"error": {"message": "xmessages.1 missing field"}}), json.dumps({"error": {"message": "émessages.1 missing field"}}),
        json.dumps({"error": {"message": "messages[3]: missing field"}}), json.dumps({"error": {"message": "messages[3]x missing field"}}),
        json.dumps({"error": {"message": "messages.1.contentx missing field"}}), json.dumps({"error": {"message": "INPUT[1].CONTENT\nunknown field"}}),
        json.dumps({"error": {"code": "validation_error", "message": "No tool call found for function call output with call_id c1."}}),
        json.dumps({"error": {"code": "invalid_request_error", "message": "`tool_use` ids were found without `tool_result` blocks immediately after"}}),
        json.dumps({"error": {"code": "other", "message": "No tool output found for function call c"}}),
        json.dumps({"error": {"message": "This model's maximum context length is 8192 tokens"}}),
        json.dumps({"error": {"message": "rate limit: context window exceeded limit"}}),
        json.dumps({"error": {"code": "context_length_exceeded", "message": "too long"}}),
        "prompt is too long: 300000 tokens > 200000 maximum", "Input token count 9000 exceeds the limit",
        "invalid_image_url: bad", "Invalid image data", "image data is not a valid image", "input_image image_url normalization error",
        "the IMAGE DATA could not DECODE", "invalid_image_format here", "throttled: exceeded model token limit",
    ]
    statuses = [0, 200, 400, 401, 402, 403, 404, 413, 422, 429, 500, 503]
    for i, b in enumerate(bodies):
        add("error_detail", f"d{i}", [b], A.error_detail(b))
        for st in statuses:
            e = A.ModelError(st, b)
            from freehand.runtime import compaction as C
            add("model_error", f"{st}/{i}", [st, b], {
                "str": str(e), "code": e.code, "rejects": e.rejects_transcript_edit(), "overflow": C.overflow(e),
                "image_input": A.image_input_error(b)})
    for attempt in list(range(0, 40)):
        for rr in (0.0, 0.25, 0.5, 0.987654321, 1.0):
            orig = A.random.uniform
            A.random.uniform = lambda a, b, rr=rr: a + (b - a) * rr
            try:
                add("retry_delay", f"{attempt}/{rr}", [attempt, rr], A.retry_delay(attempt))
            finally:
                A.random.uniform = orig

    cfgs = [
        {"api_base": "https://api.openai.com/v1", "model": "gpt-6", "provider": "openai-responses", "api_key_env": "OPENAI_API_KEY"},
        {"api_base": "http://127.0.0.1:8080/v1", "model": "m", "provider": "openai-chat", "api_key_env": None},
        {"api_base": "https://gw.example.com/v1", "model": "zai.glm-5", "provider": "openai-chat", "api_key_env": "PORTKEY_API_KEY"},
        {"api_base": "", "model": "m", "provider": "anthropic", "api_key_env": None},
        {"api_base": None, "model": "m", "provider": "anthropic", "api_key_env": None},
        {"api_base": "https://api.anthropic.com", "model": "claude-x", "provider": "anthropic", "api_key_env": None},
        {"api_base": "https://api.anthropic.com/", "model": "claude-x", "provider": "anthropic", "api_key_env": ""},
    ]
    for ci, cfg in enumerate(cfgs):
        for auth_kind in (None, "chatgpt"):
            for st in statuses + [418]:
                for body in (bodies[4], "plain", "see https://example.com/x", "ends!"):
                    for retried in (0.0, 12.4, 2.5):
                        a = _agent(A, cfg, {"auth": auth_kind})
                        e = A.ModelError(st, body)
                        e.retried_s = retried
                        add("failure_text", f"{ci}/{auth_kind}/{st}/{body[:12]}/{retried}", [cfg, auth_kind, st, body, retried],
                            a.failure_text(e))
    for n in range(10):
        a = _agent(A, cfgs[1], {"auth": None})
        e = A.ModelError(0, "nothing here")
        e.retried_s = 3.0
        add("failure_text", f"zero{n}", [cfgs[n % 3], None, 0, "nothing here", 3.0], _agent(A, cfgs[n % 3]).failure_text(e))
    qe = A.ModelError(429, json.dumps({"error": {"code": "insufficient_quota", "message": "q"}}))
    add("failure_text", "quota", [cfgs[0], None, 429, json.dumps({"error": {"code": "insufficient_quota", "message": "q"}}), 0.0],
        _agent(A, cfgs[0]).failure_text(qe))

    # ---- status_line -------------------------------------------------------------------------------------------- #
    for i in range(80):
        meta = {"turn": r.randint(0, 3000), "t0": 1000.0, "last_context_tokens": r.choice([0, 999, 1000, 123456, 12345678]),
                "input_tokens": r.randint(0, 10 ** 9), "cached_tokens": r.randint(0, 10 ** 6), "output_tokens": r.randint(0, 10 ** 5),
                "cost_usd": r.choice([0.0, 0.004, 0.005, 0.015, 0.025, 1.005, 12.3456, 100.0, 0.125, 0.375]),
                "cost_known": r.choice([True, False])}
        cfg = {"context_window": r.choice([None, 0, 128000, 1000000, 200000.0])}
        elapsed = r.choice([0, 3, 6, 59.9, 3600, 123456.7, 0.05, 0.15, 0.25])
        a = _agent(A, cfg, meta)
        old = A.now
        A.now = lambda e=elapsed: 1000.0 + e
        try:
            add("status_line", f"s{i}", [meta, cfg, elapsed], a.status_line())
        finally:
            A.now = old

    # ---- exceptions --------------------------------------------------------------------------------------------- #
    def mk(kind, msg):
        if kind == "StreamInterrupted":
            return P.StreamInterrupted(msg)
        if kind == "StreamStalled":
            return P.StreamStalled(msg)
        if kind == "TimeoutError":
            return TimeoutError(msg)
        if kind == "URLError(refused)":
            return urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, msg))
        if kind == "URLError(gai)":
            return urllib.error.URLError(socket.gaierror(8, msg))
        if kind == "URLError(timeout)":
            return urllib.error.URLError(TimeoutError(msg))
        if kind == "URLError(other)":
            return urllib.error.URLError(msg)
        if kind == "URLError(netunreach)":
            return urllib.error.URLError(OSError(errno.ENETUNREACH, msg))
        if kind == "URLError(reset)":
            return urllib.error.URLError(ConnectionResetError(msg))
        if kind == "ConnectionResetError":
            return ConnectionResetError(msg)
        if kind == "ConnectionRefusedError":
            return ConnectionRefusedError(errno.ECONNREFUSED, msg)
        if kind == "HTTPException":
            return http.client.HTTPException(msg)
        if kind == "IncompleteRead":
            return http.client.IncompleteRead(b"ab")
        if kind == "SSLError":
            return ssl.SSLError(msg)
        if kind == "SSLCertVerificationError":
            return ssl.SSLCertVerificationError(msg)
        if kind == "OSError":
            return OSError(msg)
        if kind == "OSError(enetdown)":
            return OSError(errno.ENETDOWN, msg)
        if kind == "ValueError":
            return ValueError(msg)
        raise AssertionError(kind)

    def norm(text):
        for name in ("ENETUNREACH", "ENETDOWN", "ECONNREFUSED"):
            text = text.replace(f"[Errno {getattr(errno, name)}]", f"[Errno {name}]")
        return text

    kinds = ["StreamInterrupted", "StreamStalled", "TimeoutError", "URLError(refused)", "URLError(gai)", "URLError(timeout)",
             "URLError(other)", "URLError(netunreach)", "URLError(reset)", "ConnectionResetError", "ConnectionRefusedError",
             "HTTPException", "IncompleteRead", "SSLError", "SSLCertVerificationError", "OSError", "OSError(enetdown)"]
    for kind in kinds:
        for msg in ("", "boom", "no route"):
            e = mk(kind, msg)
            add("net", f"{kind}/{msg}", [kind, msg], {
                "problem": norm(A._connection_problem(e)), "connection_failure": A.connection_failure(e),
                "network_error": A.network_error(e), "str": norm(str(e))})
            for base in ("http://localhost:9/v1", "http://127.0.0.1:1", "https://example.com", "http://[::1]:5/x", "http://0.0.0.0", "",
                         None, "http://LOCALHOST", "http://127.evil.com"):
                add("refused_here", f"{kind}/{msg}/{base}", [kind, msg, base], A.refused_here(e, base))
    add("net", "none", [None, ""], {"problem": A._connection_problem(None), "connection_failure": False,
                                    "network_error": False, "str": ""})

    # ---- providers --------------------------------------------------------------------------------------------------- #
    os.environ.pop("FH_TEST_KEY_UNSET", None)
    home = tempfile.mkdtemp(prefix="gh_")
    os.environ["FREEHAND_HOME"] = home
    try:
        for prov in (None, "openai-responses", "openai-chat", "anthropic", "", "bogus", 5):
            for auth_mode in (None, "auto", "chatgpt", "api_key", "google", "none", ""):
                for base in (None, "https://api.openai.com/v1", "https://api.openai.com/v1/", "https://gw/v1"):
                    for env in (None, "FH_TEST_KEY_UNSET", "OPENAI_API_KEY_X"):
                        cfg = {"provider": prov, "auth": auth_mode, "api_base": base, "api_key_env": env}
                        add("plan_signs", json.dumps(cfg), [cfg], A.plan_signs({**A.DEFAULT_CONFIG, **cfg}))
        for pname in ("openai-responses", "openai-chat", "anthropic"):
            prov = P.get(pname)
            for cfg in cfgs + [{}, {"api_key_env": "X"}, {"api_base": "https://api.openai.com/v1"},
                               {"api_base": "https://api.openai.com/v1/", "api_key_env": None}]:
                add("key_env", f"{pname}/{json.dumps(cfg)}", [cfg, pname], P.key_env(cfg, prov))
    finally:
        del os.environ["FREEHAND_HOME"]

    # ---- to_responses (anthropic -> responses) ---------------------------------------------------------------------- #
    msgs = [
        {"role": "user", "content": "hello"},
        {"role": "system", "content": "sys"},
        {"role": "system", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]},
        {"role": "assistant", "content": [{"type": "thinking", "thinking": "hm", "signature": "s"}, {"type": "text", "text": "ans"},
                                          {"type": "tool_use", "id": "t1", "name": "bash", "input": {"command": "ls é"}},
                                          {"type": "text", "text": "after"}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t2", "name": "bash", "input": {}}]},
        {"role": "assistant", "content": "plain"},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "out"},
                                     {"type": "text", "text": "note"}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t2", "content": [
            {"type": "text", "text": "x"}, {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QQ=="}}]}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t3", "content": None}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t4"}]},
        {"role": "user", "content": [{"type": "image", "source": {"type": "url", "url": "http://x"}},
                                     {"type": "image", "source": {"type": "base64", "media_type": "image/gif", "data": "QQ=="}}]},
        {"role": "user", "content": [{"type": "text", "text": ""}, {"type": "text", "text": "z"}, "junk", 5]},
        {"role": "other", "content": "x"}, {"role": "user", "content": None}, {"role": "user", "content": []},
        {"role": "assistant", "content": None},
    ]
    add("to_responses", "all", [msgs], P.to_responses(msgs))
    for i, m in enumerate(msgs):
        add("to_responses", f"one{i}", [[m]], P.to_responses([m]))
    for i in range(60):
        pick = [copy.deepcopy(r.choice(msgs)) for _ in range(r.randint(0, 6))]
        add("to_responses", f"rand{i}", [pick], P.to_responses(pick))

    # ---- to_anthropic / _anthropic_id / convert --------------------------------------------------------------------- #
    img = "data:image/png;base64,QUJD"
    ritems = [
        {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "dev"}]},
        {"type": "message", "role": "system", "content": "sys"},
        {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "hi"},
                                                         {"type": "input_image", "image_url": img},
                                                         {"type": "input_image", "image_url": "http://x/y.png"},
                                                         {"type": "image_url", "image_url": {"url": img}},
                                                         {"type": "image_url", "image_url": {"url": "https://x"}},
                                                         {"type": "input_text", "text": ""}, "junk"]},
        {"type": "message", "role": "user", "content": "plain user"},
        {"type": "reasoning", "id": "rs", "encrypted_content": "zzz"},
        {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "a1"},
                                                              {"type": "refusal", "refusal": "no"}]},
        {"type": "function_call", "call_id": "call|1", "name": "bash", "arguments": '{"command": "ls"}'},
        {"type": "function_call", "call_id": "call_2", "name": "bash", "arguments": "{bad"},
        {"type": "function_call", "call_id": "x" * 80, "name": "bash", "arguments": "[1]"},
        {"type": "function_call", "call_id": "", "name": "bash", "arguments": ""},
        {"type": "function_call", "call_id": None, "name": "bash"},
        {"type": "function_call", "call_id": "call_2", "name": "bash", "arguments": '{"a": "é"}'},
        {"type": "function_call", "call_id": "ok\n", "name": "n", "arguments": "{}"},
        {"type": "function_call", "call_id": "ok", "name": "n", "arguments": "{}"},
        {"type": "function_call", "call_id": "___", "name": "n", "arguments": "{}"},
        {"type": "function_call", "call_id": "é|é", "name": "n", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "call|1", "output": "out"},
        {"type": "function_call_output", "call_id": "call_2", "output": None},
        {"type": "function_call_output", "call_id": "z", "output": [{"type": "output_text", "text": "t"},
                                                                    {"type": "input_image", "image_url": img}]},
        {"type": "function_call_output", "call_id": "w", "output": ""},
        {"type": "message", "role": "assistant", "content": ""},
        {"type": "message", "role": "assistant", "content": None},
        {"type": "message", "role": "other", "content": "x"},
        {"type": "message", "role": "user", "content": []},
    ]
    add("to_anthropic", "all", [ritems], P.to_anthropic(copy.deepcopy(ritems)))
    for i, m in enumerate(ritems):
        add("to_anthropic", f"one{i}", [[m]], P.to_anthropic(copy.deepcopy([m])))
    for i in range(80):
        pick = [copy.deepcopy(r.choice(ritems)) for _ in range(r.randint(0, 8))]
        add("to_anthropic", f"rand{i}", [pick], P.to_anthropic(copy.deepcopy(pick)))
    raws = ["a", "a", "call|1", "call|1", "x" * 80, "x" * 70, "", None, 0, 7, "é", "a\n", "a", "___", "a b", "a_" + "b" * 100]
    mp: dict = {}
    got = [P._anthropic_id(x, mp) for x in raws]
    add("anthropic_id", "shared", [raws], {"ids": got, "map": dict(sorted(mp.items()))})
    blobs = {"openai-responses": ritems, "anthropic": msgs,
             "openai-chat": P.responses_to_chat(copy.deepcopy(ritems)), "copilot": P.responses_to_chat(copy.deepcopy(ritems))}
    for src, its in blobs.items():
        for dst in ("openai-responses", "anthropic", "openai-chat", "copilot", "bogus"):
            add("convert", f"{src}->{dst}", [its, src, dst], P.convert(copy.deepcopy(its), src, dst))
            add("convert", f"{src}->{dst}/empty", [[], src, dst], P.convert([], src, dst))
    add("convert", "bogus->anthropic", [[], "bogus", "anthropic"], P.convert([], "bogus", "anthropic"))
    return cases
