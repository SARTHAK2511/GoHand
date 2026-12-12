"""Golden vectors for internal/providers/common and internal/providers/responses (providers.py 1-880).

Registered in gen_golden.GENERATORS as "providers_responses". Case fns (args -> want):
  decode_replace [b64] -> str          iter_sse [[b64 line...]] -> [[event, data]...]
  read_stream [[b64 line...]] -> {"ok": resp, "events": [[kind, d]...]} | {"error": {...}}
  check_json_reply [data] -> {"ok": data} | {"error": {...}}        stream_failure [code, body, retry_after] -> {...}
  retry_after [headers] -> float|null   timeouts [cfg] -> [response, stall] | {"error": true}
  image_mime [b64] -> str   data_url [url] -> [media, data]|null   text [parts] -> str   deployment [model, accounts] -> str
  user/note/tool_result/pair_calls/digest/open_calls/strip_images/strip_reasoning/sendable/body/steerable (see code)
"""
from __future__ import annotations

import base64
import json
import random
from types import SimpleNamespace


def _b(s):
    return base64.b64encode(s if isinstance(s, bytes) else s.encode("utf-8")).decode("ascii")


def _exc(e):
    out = {"type": type(e).__name__, "msg": str(e)}
    for k in ("code", "body", "retry_after", "status"):
        if hasattr(e, k):
            out[k] = getattr(e, k)
    return out


def gen():
    import gen_golden as g
    P = g.runtime_submodule("providers")
    R = P.Responses()
    cases = []

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    # --- decode with errors="replace" ------------------------------------------------------------------------------
    rnd = random.Random(7)
    raws = [b"", b"abc", "é中😀".encode(), b"\xff", b"\xe2\x82", b"\xe2\x82x", b"\xf0\x9f\x98", b"\xf0\x9f\x98x", b"\xed\xa0\x80",
            b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xf4\x90\x80\x80", b"\xf5", b"\x80\x80", b"a\xe2\x82\xacb\xe2",
            b"\xf0\x80\x80\x80", b"\xf8\x88\x80\x80\x80", b"\xe2\x28\xa1", b"\xf0\x28\x8c\xbc", b"\xf0\x90\x28\xbc"]
    for _ in range(300):
        raws.append(bytes(rnd.choice([0x41, 0xc3, 0xa9, 0xe2, 0x82, 0xac, 0xf0, 0x9f, 0x98, 0x80, 0xed, 0xa0, 0xff, 0x0a, 0xc0])
                          for _ in range(rnd.randint(0, 8))))
    for i, r in enumerate(raws):
        add("decode_replace", f"dec{i}", [_b(r)], r.decode("utf-8", "replace"))

    # --- SSE ---------------------------------------------------------------------------------------------------------
    def sse(*lines):
        return [(l if isinstance(l, bytes) else l.encode()) for l in lines]

    streams = {
        "basic": sse("event: a\n", "data: 1\n", "\n", "data: 2\n", "data: 3\n", "\n"),
        "comments": sse(": hi\n", "event: x\n", "data:no-space\n", "\n"),
        "crlf": sse("event: e\r\n", "data: v\r\n", "\r\n"),
        "no_final_blank": sse("event: e\n", "data: last\n"),
        "event_only": sse("event: e\n", "\n", "data: d\n", "\n"),
        "empty_data": sse("data:\n", "\n", "data: \n", "\n"),
        "colon_in_value": sse("data: a:b:c\n", "\n"),
        "unknown_field": sse("id: 5\n", "retry: 10\n", "data: z\n", "\n"),
        "double_space": sse("data:  two\n", "\n"),
        "bad_utf8": sse(b"data: \xff\xe2\x82\n", "\n"),
        "event_reset": sse("event: a\n", "\n", "data: b\n", "\n"),
        "empty": [],
        "cr_only_lines": sse("data: a\r", "\n", "\n"),
        "bare_line": sse("hello\n", "data: x\n", "\n"),
    }
    for n, ls in streams.items():
        add("iter_sse", n, [[_b(l) for l in ls]], [[e, d] for e, d in P.iter_sse(iter(ls))])

    def ev(obj, event=None):
        out = []
        if event:
            out.append(f"event: {event}\n")
        out.append("data: " + json.dumps(obj) + "\n")
        out.append("\n")
        return out

    def item(i, **kw):
        return {"type": "response.output_item.done", "output_index": i, "item": {"type": "message", "id": f"m{i}", **kw}}

    done = {"type": "response.completed", "response": {"id": "r1", "status": "completed", "output": [], "usage": {"input_tokens": 5}}}
    rs = {
        "ok_sorted": sum([ev(item(1)), ev(item(0)), ev(done)], []),
        "ok_no_items": ev(done),
        "ok_incomplete": ev({"type": "response.incomplete", "response": {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}}),
        "ok_event_name_only": ev({"response": {"status": "completed"}}, "response.completed"),
        "ok_no_index": sum([ev({"type": "response.output_item.done", "item": {"k": 1}}), ev({"type": "response.output_item.done", "item": {"k": 2}}), ev(done)], []),
        "ok_str_index": sum([ev({"type": "response.output_item.done", "output_index": "3", "item": {"k": 1}}), ev({"type": "response.output_item.done", "output_index": 2.9, "item": {"k": 2}}), ev(done)], []),
        "ok_item_not_dict": sum([ev({"type": "response.output_item.done", "item": "x"}), ev(done)], []),
        "ok_done_marker": sse("data: [DONE]\n", "\n"),
        "ok_after_done_ignored": sum([ev(done), ev({"type": "error", "code": "x"})], []),
        "bad_json_skipped": sse("data: {not json\n", "\n") + ev(done),
        "failed": ev({"type": "response.failed", "response": {"error": {"code": "rate_limit_exceeded", "message": "slow", "retry_after_ms": 1500}}}),
        "failed_no_error": ev({"type": "response.failed", "response": {}}),
        "error_event": ev({"type": "error", "code": "server_error", "message": "boom"}),
        "error_nested": ev({"type": "error", "error": {"code": "inner", "retry_after_ms": "250"}}),
        "error_no_code": ev({"type": "error", "message": "x é"}),
        "error_event_name": ev({"code": "c1"}, "error"),
        "interrupted": ev(item(0)),
        "interrupted_empty": [],
        "listener_nonstring_type": ev({"type": 5}) + ev(done),
        "retry_after_float": ev({"type": "error", "code": "x", "retry_after_ms": 2500.5}),
        "retry_after_bad": ev({"type": "error", "code": "x", "retry_after_ms": "soon"}),
        "retry_after_neg": ev({"type": "error", "code": "x", "retry_after_ms": -5}),
        "long_body": ev({"type": "error", "code": "x", "message": "é" * 3000}),
    }
    for n, ls in rs.items():
        ls = [l if isinstance(l, bytes) else l.encode() for l in ls]
        events = []
        try:
            want = {"ok": P.read_stream(iter(ls), lambda k, d: events.append([k, d]))}
        except Exception as e:  # noqa: BLE001
            want = {"error": _exc(e)}
        want["events"] = events
        add("read_stream", n, [[_b(l) for l in ls]], want)

    # --- check_json_reply -----------------------------------------------------------------------------------------
    def complete(d):
        return d.get("status") in ("completed", "incomplete") and isinstance(d.get("output", []), list)

    for i, d in enumerate([{"status": "completed", "output": []}, {"status": "incomplete"}, {"status": "failed"}, {"output": []},
                           {"status": "completed", "output": "x"}, [], "s", 5, None, 1.5, True,
                           {"error": {"code": "c", "message": "m"}}, {"error": "plain"}, {"error": {"type": "t", "retry_after_ms": 100}},
                           {"error": 5}, {"error": {}}, {"error": {}, "status": "completed", "output": []},
                           {"status": "x", "output": ["é"] * 400}]):
        try:
            want = {"ok": P.check_json_reply(d, complete)}
        except Exception as e:  # noqa: BLE001
            want = {"error": _exc(e)}
        add("check_json_reply", f"cj{i}", [d], want)

    for i, (code, body, ra) in enumerate([(None, "{}", None), ("c", "not json", None), ("c", '{"retry_after_ms": 1000}', None),
                                          ("c", '{"error": {"retry_after_ms": 1000}}', None), ("c", '{"error": "x"}', None),
                                          ("c", "[1]", None), ("c", '{"retry_after_ms": 5}', 9.5), ("", "é" * 2500, None),
                                          (5, '{"retry_after_ms": true}', None), (0, '{"retry_after_ms": 1e999}', None),
                                          ("c", '{"retry_after_ms": " 40 "}', None), ("c", '{"retry_after_ms": "1_0"}', None),
                                          ("c", '{"retry_after_ms": "nan"}', None), ("c", '{"error": {}, "retry_after_ms": 7}', None)]):
        try:
            e = P.StreamFailure(code, body, ra)
            want = {"msg": str(e), "retry_after": e.retry_after}
        except Exception as x:  # noqa: BLE001
            want = {"error": _exc(x)}
        add("stream_failure", f"sf{i}", [code, body, ra], want)

    # --- Retry-After --------------------------------------------------------------------------------------------------
    for i, h in enumerate([{}, {"Retry-After": "5"}, {"retry-after": "2.5"}, {"Retry-After": " 7 "}, {"Retry-After": "-3"},
                           {"Retry-After": "abc"}, {"Retry-After": "inf"}, {"Retry-After": "nan"}, {"Retry-After": "1e2"},
                           {"Retry-After": "1_0"}, {"Retry-After": "0x10"}, {"Retry-After": ""}, {"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"},
                           {"Retry-After": "garbage date"}, {"Retry-After": "+4"}, {"Retry-After": "Infinity"}, {"Retry-After": "5."}]):
        add("retry_after", f"ra{i}", [h], P._retry_after(h))

    for i, cfg in enumerate([{}, {"stream_idle_timeout_ms": 1000}, {"stream_idle_timeout_ms": 0}, {"stream_idle_timeout_ms": None},
                             {"stream_idle_timeout_ms": "2500"}, {"stream_idle_timeout_ms": -5}, {"stream_idle_timeout_ms": "x"},
                             {"stream_idle_timeout_ms": True}, {"stream_idle_timeout_ms": 1.5}]):
        ag = SimpleNamespace(cfg=cfg)
        try:
            want = [P.response_timeout(ag), P.stall_timeout(ag)]
        except Exception:  # noqa: BLE001
            want = {"error": True}
        add("timeouts", f"to{i}", [cfg], want)

    # --- small helpers ----------------------------------------------------------------------------------------------
    for i, d in enumerate([b"", b"\x89PNG\r\n\x1a\n....", b"\x89PNG", b"\xff\xd8\xff\xe0", b"GIF87a..", b"GIF89a", b"GIF88a",
                           b"RIFF\0\0\0\0WEBPVP8", b"RIFF\0\0\0\0WEBQ", b"RIFF", b"<html>"]):
        add("image_mime", f"im{i}", [_b(d)], P.image_mime(d))
    for i, u in enumerate(["data:image/png;base64,AAAA", "data:;base64,", "data:image/png,AAAA", "http://x", "data:a;base64,b;base64,c", ""]):
        r = P._data_url(u)
        add("data_url", f"du{i}", [u], list(r) if r else None)
    for i, p in enumerate(["plain", None, [], [{"type": "text", "text": "a"}, {"type": "output_text", "text": "b"}, {"type": "input_text", "text": "c"}, "x", {"type": "text"}],
                           [{"type": "text", "text": 5}]]):
        try:
            want = P._text(p)
        except Exception:  # noqa: BLE001
            continue
        add("text", f"tx{i}", [p], want)
    for i, (m, a) in enumerate([("gw-gpt-6", {"gw-": "team-a"}), ("gw-", {"gw-": "t"}), ("other", {"gw-": "t"}), (None, None), ("m", {}),
                                ("gw-m", {"gw-": ""}), ("a-b-m", {"a-": "x", "a-b-": "y"}), ("m", "notdict"), ("gw-m", {"": "z", "gw-": "q"}), (5, None)]):
        add("deployment", f"dep{i}", [m, a], P.deployment(m, a))

    # --- Responses methods ---------------------------------------------------------------------------------------------
    parts = [{"type": "input_text", "text": "hi"}, {"type": "input_image", "image_url": "data:image/png;base64,AA"}]
    add("user", "u0", [parts], R.user(parts))
    add("note", "n0", ["a note é"], R.note("a note é"))
    add("tool_result", "tr0", ["call_1", "out"], R.tool_result("call_1", "out"))

    def fc(i, **kw):
        return {"type": "function_call", "id": f"fc{i}", "call_id": f"c{i}", "name": "bash", "arguments": "{}", **kw}

    def fo(i):
        return {"type": "function_call_output", "call_id": f"c{i}", "output": "ok"}

    msg = {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "t"}]}
    pair_in = [[], [fc(1)], [fc(1), fo(1)], [fc(1), fc(2), fo(1)], [fc(1), fc(2), msg, fc(3)], [msg, fc(1), msg, fc(2), fo(2)],
               [fo(9), fc(1)], [fc(1), {"type": "reasoning", "encrypted_content": "e"}, fo(1)], [{"type": "function_call", "name": "x"}, msg]]
    for i, items in enumerate(pair_in):
        import copy
        it = copy.deepcopy(items)
        n = R.pair_calls(it, "[lost]")
        add("pair_calls", f"pc{i}", [items, "[lost]"], {"items": it, "n": n})
        add("open_calls", f"oc{i}", [items], R.open_calls(items))

    reasoning = {"type": "reasoning", "id": "rs", "summary": [], "encrypted_content": "enc", "extra": 1, "content": None}
    resps = [
        {"output": [reasoning, msg, fc(1)]},
        {"output": [{"type": "reasoning", "id": "x"}, {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "steer"}]}]},
        {"output": [{"type": "message", "id": "m", "content": "plain"}, {"type": "web_search_call", "id": "w"}]},
        {"output": [{"type": "message"}, {"type": "function_call", "call_id": "c", "name": "n", "arguments": ""}, {"type": "function_call", "id": "q", "extra": 1}]},
        {"output": None}, {},
        {"output": [{"type": "message", "role": "assistant", "id": "i", "content": [{"type": "output_text", "text": "a"}, {"type": "refusal", "text": "r"}, {"type": "output_text", "text": "b"}]}]},
    ]
    import copy
    for i, r in enumerate(resps):
        for kr in (True, False):
            kept, calls, text = R.digest(copy.deepcopy(r), kr)
            add("digest", f"dg{i}_{kr}", [r, kr], {"kept": kept, "calls": calls, "text": text})

    si = [[{"role": "user", "content": parts}, {"content": "str"}, {"type": "x"}, {"content": [parts[1], "s", parts[1]]}], []]
    for i, items in enumerate(si):
        it = copy.deepcopy(items)
        n = R.strip_images(it)
        add("strip_images", f"si{i}", [items], {"items": it, "n": n})
    for i, items in enumerate([[reasoning, msg, {"type": "reasoning"}], [msg], []]):
        it = copy.deepcopy(items)
        n = R.strip_reasoning(it)
        add("strip_reasoning", f"sr{i}", [items], {"items": it, "n": n})
        add("sendable", f"sd{i}", [items], R.sendable(items))

    def agent(cfg, items=None, steerable=True, ws_off=False):
        return SimpleNamespace(cfg=cfg, items=items if items is not None else [], prompt="PROMPT é", tools=[{"type": "function", "name": "bash"}],
                               meta={"session_id": "11111111-2222-3333-4444-555555555555"}, steerable=steerable, _ws_off=ws_off)

    sample = [{"type": "message", "role": "user", "content": parts}, {"type": "reasoning", "id": "r1", "encrypted_content": "e"},
              {"type": "reasoning", "id": "r2"}, {"type": "message", "role": "assistant", "id": "m1", "content": []},
              fc(1), fo(1), {"type": "other", "id": "keep"}]
    base_cfg = {"model": "gpt-5", "api_base": "http://x"}
    bodies = [{}, {"reasoning_effort": "high"}, {"reasoning_effort": ""}, {"service_tier": "priority"}, {"service_tier": ""},
              {"reasoning_summary": "auto"}, {"reasoning_summary": ""}, {"prompt_cache_key": False}, {"prompt_cache_key": 0},
              {"max_output_tokens": 1000}, {"max_output_tokens": "77"}, {"max_output_tokens": 0}, {"stream": False}, {"stream": 0},
              {"parallel_tool_calls": False}, {"parallel_tool_calls": None}, {"accounts": {"gw-": "t"}, "model": "gw-gpt-6"},
              {"service_tier": None}, {"max_output_tokens": 12.9}]
    for i, extra in enumerate(bodies):
        for plan in (False, True):
            cfg = {**base_cfg, **extra}
            b = R.body(agent(cfg, copy.deepcopy(sample)), plan)
            add("body", f"body{i}_{plan}", [cfg, sample, plan], {"text": json.dumps(b), "body": b})

    steer_cfgs = [({"api_base": "https://api.openai.com/v1", "model": "gpt-6"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6-astra"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6.1"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "openai/gpt-12"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "GPT-7"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-5"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6x"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6\n"}, True, False),
                  ({"api_base": "https://x.com/v1", "model": "gpt-6"}, True, False),
                  ({"api_base": "https://API.OPENAI.COM/v1", "model": "gpt-6"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6"}, False, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6"}, True, True),
                  ({"api_base": "https://x.com", "model": "m", "mid_turn_steering": True}, True, False),
                  ({"api_base": "https://x.com", "model": "m", "mid_turn_steering": "on"}, True, False),
                  ({"api_base": "https://x.com", "model": "m", "mid_turn_steering": 1}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6", "mid_turn_steering": False}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6", "mid_turn_steering": "off"}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6", "mid_turn_steering": 0}, True, False),
                  ({"api_base": "https://x.com", "model": "m", "mid_turn_steering": True}, False, False),
                  ({"api_base": "https://x.com", "model": "m", "mid_turn_steering": True}, True, True),
                  ({"api_base": None, "model": None}, True, False), ({}, True, False),
                  ({"api_base": "https://api.openai.com/v1", "model": "gpt-6", "mid_turn_steering": "auto"}, True, False)]
    for i, (cfg, st, off) in enumerate(steer_cfgs):
        add("steerable", f"st{i}", [cfg, st, off], R.steerable(agent(cfg, steerable=st, ws_off=off)))
    return cases
