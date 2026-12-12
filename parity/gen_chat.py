"""Golden vectors for internal/providers/chat: the pinned Python providers.Chat is the oracle.

Case format (see gen_golden.py): {"fn", "name", "args", "want"}. Functions:

  effort [effort, host, slug]                   -> _chat_effort
  target [api_base, model]                      -> [host, raw, slug]
  sends_reasoning [setting, host, slug, items]  -> [send, fill]
  mistral_ids [raw ids]                         -> ids (one shared mapping)
  merge_stream_list [acc, incoming]             -> acc
  mark_cache [messages]                         -> messages
  deployment [model, accounts]                  -> str
  body [{cfg,prompt,tools,items,no_stream_options}] -> request body | {"error": true}
  normalize_parts / strip_images / strip_reasoning / pair_calls / open_calls / digest / tools / user / note /
  tool_result / usage / from_json / json_reply / responses_parts / responses_to_chat / chat_to_responses
  read_stream [{"text"|"hex"}]                  -> {"out","events"} | {"error": cls, "msg", "code", "retry_after"}
  iter_sse [{"text"|"hex"}]                     -> [[event, data], ...]
  stream_failure [code, body, retry_after]      -> {"msg","code","retry_after"}
  retry_after [value]                           -> float | null
"""
from __future__ import annotations

import copy
import json
import random

import common

common.setup_paths()
common.check_pin()

from freehand.runtime import providers  # noqa: E402

CHAT = providers.Chat()
IMG = "data:image/png;base64,QUJD"


def _bad(exc) -> dict:
    kind = type(exc).__name__
    if kind not in ("StreamFailure", "StreamInterrupted"):
        return {"error": "Exception"}
    out = {"error": kind, "msg": str(exc)}
    if kind == "StreamFailure":
        out["code"] = exc.code
        out["retry_after"] = exc.retry_after
    return out


def _lines(b: bytes):
    out, cur = [], b""
    for ch in b:
        cur += bytes([ch])
        if ch == 10:
            out.append(cur)
            cur = b""
    if cur:
        out.append(cur)
    return out


def _bytes(arg: dict) -> bytes:
    return bytes.fromhex(arg["hex"]) if "hex" in arg else arg["text"].encode("utf-8")


class Stub:
    def __init__(self, a: dict):
        self.cfg = copy.deepcopy(a.get("cfg", {}))
        self.prompt = a.get("prompt", "sys")
        self.tools = copy.deepcopy(a.get("tools", []))
        self.items = copy.deepcopy(a.get("items", []))
        if a.get("no_stream_options"):
            self._no_stream_options = True
        self.events = []

    def _on_stream(self, kind, data):
        self.events.append([kind, copy.deepcopy(data)])


# ---- effort / quirk tables ------------------------------------------------------------------------------------------ #
HOSTS = ["", "api.openai.com", "openrouter.ai", "api.deepseek.com", "api.moonshot.ai", "api.moonshot.cn", "api.kimi.com",
         "open.bigmodel.cn", "api.z.ai", "api.minimax.io", "api.minimax.cn", "api.minimaxi.com", "x.minimax.io",
         "dashscope.aliyuncs.com", "dashscope-intl.aliyuncs.com", "x.qwencloud.com", "api.mistral.ai", "eu.mistral.ai",
         "mistral.ai", "api.groq.com", "generativelanguage.googleapis.com", "api.portkey.ai", "127.0.0.1", "localhost",
         "gateway.example"]
SLUGS = ["", "gpt-5", "gpt-5.4", "gpt-6.1-sol", "gpt-4o", "o1", "o3-mini", "o4-mini", "gemini-2.5-pro", "gemini-3-flash",
         "gemini-4-neon", "gemini-1.5-pro", "grok-3-mini", "grok-4", "grok-2", "qwen3-coder", "qwen3.8-max", "qwen4",
         "qwen2.5", "qwq-32b", "deepseek-reasoner", "deepseek-v3.2", "deepseek-v4-pro", "deepseek-v4-flash",
         "deepseek-flash", "deepseek-chat", "deepseek-r1", "kimi-k2", "kimi-k2.5", "kimi-k2.6", "kimi-k2.7-code",
         "kimi-k3", "kimi-k3.1-pro", "kimi-latest", "glm-4.5", "glm-4.6", "glm-4.7", "glm-4", "glm-5", "glm-5.1",
         "glm-5.2", "glm-5.3", "glm-5.3-flash", "glm-5.4", "glm-6", "glm-9", "glm-10", "minimax-m2", "minimax-m2.5",
         "minimax-m3", "minimax-m3.1-flash", "minimax-m4", "minimax-01", "mistral-large-4", "mistral-medium-3",
         "mistral-medium-26", "mistral-small", "devstral-2512", "gpt-oss-120b", "claude-sonnet-4-5", "llama-3.3-70b",
         "zai.glm-5", "glm-5@acct", "Qwen3-Coder", "GLM-5"]
EFFORTS = [None, "", "none", "off", "minimal", "low", "medium", "high", "xhigh", "max", 0, 3, True]


def gen_effort(r):
    cases = []
    for e in (None, "", "none", "off", "low", "medium", "high", "xhigh", "max", "minimal", 7, True):
        for h in HOSTS:
            for s in SLUGS:
                if e in (None, "", "off", 7, True, "minimal", "xhigh") and r.random() > 0.15:
                    continue
                if e == "low" and r.random() > 0.35:
                    continue
                cases.append({"fn": "effort", "name": f"{e!r}|{h}|{s}", "args": [e, h, s],
                              "want": providers._chat_effort(e, h, s)})
    return cases


def gen_target():
    cases = []
    bases = [None, "", "https://api.deepseek.com/v1", "http://127.0.0.1:4000/v1", "HTTPS://API.Z.AI/api/paas/v4",
             "https://user:pw@gw.example:8443/v1", "https://[::1]:4000/v1", "http://[2001:db8::1", "api.deepseek.com/v1",
             "//api.moonshot.ai/v1", "localhost:4000/v1", "http://", "https://openrouter.ai/api/v1?x=1#f",
             "https://a.b/@c", "  https://api.mistral.ai/v1", "https://api.portkey.ai/v1\n", "ht tp://x/y",
             "1http://x.com", "x+y-z.1://host/path", "mailto:a@b.c", 5, "https://API.Z.AI:/v1", "https://h@x@y.z/", "https://[bad]/", "https://[::1/", "https://::1]/", "https://[v1.x]/", "https://[fe80::1%25eth0]/"]
    models = [None, "", "zai.glm-5", "z-ai/GLM-5", "anthropic/claude-sonnet-4.5", "a/b/c@d", "MiniMax-M3@x/y", "gpt-5.4",
              "my-gw-gpt-6", "deepseek/deepseek-v4-pro", 7, "model@", "@model"]
    for b in bases:
        for m in models:
            try:
                want = list(providers._chat_target(b, m))
            except ValueError:
                want = {"error": True}
            cases.append({"fn": "target", "name": f"{b!r}|{m!r}", "args": [b, m], "want": want})
    return cases


def gen_sends_reasoning(r):
    cases = []
    plain = [{"role": "user", "content": "x"}]
    details = [{"role": "assistant", "content": "", "reasoning_details": [{"type": "x"}]}]
    settings = ["auto", None, True, False, "on", "off", "true", "false", "always", "never", 1, 0, 1.0, 0.0, 2, "", "x"]
    for st in settings:
        for h in ["", "api.deepseek.com", "openrouter.ai", "api.z.ai", "api.minimax.io", "gateway.example",
                  "dashscope.aliyuncs.com", "api.openai.com", "api.portkey.ai"]:
            for s in ["", "glm-5", "deepseek-reasoner", "deepseek-r1", "deepseek-v4-pro", "deepseek-chat", "kimi-k2.5",
                      "minimax-m3", "qwen3-coder", "qwq-32b", "gpt-5", "glm-4.5", "glm-4", "DeepSeek-V4", "flash"]:
                for items in (plain, details):
                    if r.random() > 0.25:
                        continue
                    cases.append({"fn": "sends_reasoning", "name": f"{st!r}|{h}|{s}", "args": [st, h, s, items],
                                  "want": list(providers._chat_sends_reasoning(st, h, s, items))})
    return cases


def gen_mistral():
    cases = []
    groups = [["call_abc123def", "call_zzz"], ["a", "b", "a"], ["", None, 5], ["call_1", "call_2", "call_3"],
              ["é中文字一二三四五六", "toolu_01ABCDEF", "toolu_01ABCDEF"], ["!!!", "???", "@@@"], ["abcdefghi", "abcdefghi"],
              ["x" * 40, "x" * 41, "y"], ["call-1|2", "call-1|3"], ["ÀÉ", "١٢٣"]]
    for g in groups:
        m: dict = {}
        want = [providers._mistral_id(x, m) for x in g]
        cases.append({"fn": "mistral_ids", "name": repr(g)[:40], "args": [g], "want": want})
    r = random.Random(11)
    pool = ["call_a", "call_b", "", "id with space", "call_0_0", "call_0_1", "tool-1", "é", "0", "1", "00000000000"]
    for i in range(80):
        g = [r.choice(pool) + (str(r.randint(0, 3)) if r.random() < .5 else "") for _ in range(r.randint(1, 6))]
        m = {}
        cases.append({"fn": "mistral_ids", "name": f"rand{i}", "args": [g], "want": [providers._mistral_id(x, m) for x in g]})
    return cases


def gen_merge():
    cases = []
    scripts = [
        ([], [{"type": "reasoning.text", "text": "a", "index": 0}]),
        ([{"type": "reasoning.text", "text": "a", "index": 0}], [{"type": "reasoning.text", "text": "b", "index": 0}]),
        ([{"type": "reasoning.text", "text": "a", "index": 0}], [{"type": "reasoning.encrypted", "data": "z", "index": 0}]),
        ([{"type": "reasoning.encrypted", "data": "x", "index": 0, "signature": "s"}],
         [{"type": "reasoning.encrypted", "data": "y", "index": 0, "signature": "t", "id": None, "format": "f"}]),
        ([{"type": "t", "index": 0}], [{"type": "t", "index": 5, "text": "n"}]),
        ([{"type": "t", "index": 0}], [{"type": "t", "index": -1, "text": "n"}]),
        ([{"type": "t", "index": 0}], [{"type": "t", "text": "n"}, "junk", None, 3, {"type": "t", "index": 0, "text": 5}]),
        ([{"type": "t", "summary": "s"}], [{"type": "t", "index": 0, "summary": "u", "text": None}]),
        ([], "notalist"), ([], None), ([], [[]]),
        ([{"type": "t", "index": 0, "text": ""}], [{"type": "t", "index": 0, "text": "x", "extra": {"a": 1}}]),
        ([{"index": 0}], [{"index": 0, "text": "q"}]),
        ([{"type": "a", "index": 0}], [{"type": "b", "index": 0, "text": "q"}]),
    ]
    for i, (acc, inc) in enumerate(scripts):
        a = copy.deepcopy(acc)
        providers._merge_stream_list(a, copy.deepcopy(inc))
        cases.append({"fn": "merge_stream_list", "name": f"m{i}", "args": [acc, inc], "want": a})
    return cases


def gen_mark_cache():
    cases = []
    sets = [
        [{"role": "system", "content": "s"}],
        [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
        [{"role": "system", "content": ""}, {"role": "user", "content": ""}],
        [{"role": "system", "content": "s"}, {"role": "user", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}],
        [{"role": "system", "content": "s"}, {"role": "user", "content": [{"type": "text", "text": "a", "cache_control": {"type": "ephemeral"}}]}],
        [{"role": "system", "content": "s"}, {"role": "assistant", "content": None, "tool_calls": [{"id": "x"}]}, {"role": "tool", "content": "t"}],
        [{"role": "system", "content": [{"type": "text", "text": "s"}]}, {"role": "user", "content": []}],
        [{"role": "system", "content": "s"}, {"role": "user", "content": ["str"]}],
    ]
    for i, m in enumerate(sets):
        cases.append({"fn": "mark_cache", "name": f"c{i}", "args": [m], "want": providers._chat_mark_anthropic_cache(copy.deepcopy(m))})
    return cases


def gen_deployment():
    cases = []
    accs = [None, {}, {"gw-": "team-a"}, {"gw-": "team-a", "gw2-": "b"}, {"": "x"}, {"gw-": ""}, {"gw-": None},
            {"gw-": 5}, {"gw": "a"}, {"gw--": "a"}, "str", [], {"é-": "ü"}]
    models = [None, "", "gw-gpt-6-astra", "gw-", "gw", "gw2-m", "é-中文", "plain", "gw-é", 7]
    for a in accs:
        for m in models:
            cases.append({"fn": "deployment", "name": f"{a!r}|{m!r}", "args": [m, a], "want": providers.deployment(m, a)})
    return cases


# ---- request bodies -------------------------------------------------------------------------------------------------- #
TOOLS = [{"name": "bash", "description": "run it", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}}}]


def tc(i, name="bash", args="{}", **extra):
    return {"id": i, "type": "function", "function": {"name": name, "arguments": args}, **extra}


RICH = [
    {"role": "user", "content": [{"type": "input_text", "text": "look"}, {"type": "input_image", "image_url": IMG}]},
    {"role": "assistant", "content": None, "reasoning_content": "thinking", "tool_calls": [tc("call_0_0", args='{"command": "ls"}')]},
    {"role": "tool", "tool_call_id": "call_0_0", "content": [{"type": "input_text", "text": "a.txt"}, {"type": "output_text", "text": " b"}]},
    {"role": "user", "content": "[harness] note"},
    {"role": "assistant", "content": "ok", "reasoning": "r", "reasoning_details": [{"type": "reasoning.encrypted", "data": "e", "index": 0}]},
    {"role": "assistant", "content": ""},
    {"role": "assistant", "content": None, "reasoning_content": "only thoughts"},
    {"role": "assistant", "content": None, "tool_calls": [tc("c9", extra_content={"google": {"thought_signature": "s"}})]},
    {"role": "tool", "tool_call_id": "c9", "content": "done"},
    {"role": "user", "content": [{"type": "text", "text": "x", "cache_control": {"type": "ephemeral"}}]},
]
CFG_BASES = [
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "reasoning_effort": "medium"},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "reasoning_effort": "none"},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "reasoning_effort": None},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "reasoning_effort": "high", "max_output_tokens": 4096},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "stream": False},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "request_extra": {"temperature": 0.2, "thinking": {"type": "disabled"}}},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "send_reasoning": "never"},
    {"api_base": "https://api.portkey.ai/v1", "model": "zai.glm-5", "send_reasoning": "always"},
    {"api_base": "https://api.z.ai/api/paas/v4", "model": "glm-5.3", "reasoning_effort": "low"},
    {"api_base": "https://api.deepseek.com/v1", "model": "deepseek-v4-pro", "reasoning_effort": "medium"},
    {"api_base": "https://api.deepseek.com/v1", "model": "deepseek-reasoner", "reasoning_effort": "high"},
    {"api_base": "https://api.moonshot.cn/v1", "model": "kimi-k3.1-pro", "reasoning_effort": "max"},
    {"api_base": "https://api.mistral.ai/v1", "model": "mistralai/devstral-2512"},
    {"api_base": "https://gw.example/v1", "model": "devstral-small", "max_output_tokens": 100},
    {"api_base": "https://openrouter.ai/api/v1", "model": "anthropic/claude-sonnet-4.5", "reasoning_effort": "high"},
    {"api_base": "https://openrouter.ai/api/v1", "model": "deepseek/deepseek-v4", "reasoning_effort": "none"},
    {"api_base": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-2.5-pro", "reasoning_effort": "high"},
    {"api_base": "https://api.openai.com/v1", "model": "gpt-5.4", "max_output_tokens": 8192.0, "reasoning_effort": "low"},
    {"api_base": "https://api.openai.com/v1", "model": "o3-mini", "max_output_tokens": "512"},
    {"api_base": "http://127.0.0.1:4000/v1", "model": "gw-gpt-6-astra", "accounts": {"gw-": "team-a"}},
    {"api_base": "http://127.0.0.1:11434/v1", "model": "llama3", "stream": 0},
    {"api_base": "", "model": "m"},
    {"api_base": "http://x/v1", "model": 5},
    {"api_base": "http://x/v1", "model": "m", "request_extra": None},
    {"model": "m"},
]


def gen_body():
    cases = []

    def add(name, a):
        orig = copy.deepcopy(a)
        st = Stub(a)
        try:
            want = CHAT.body(st)
        except Exception:  # noqa: BLE001
            want = {"error": True}
        assert st.items == orig.get("items", []), "body() mutated the transcript"
        cases.append({"fn": "body", "name": name, "args": [orig], "want": want})

    for i, cfg in enumerate(CFG_BASES):
        for j, items in enumerate((RICH, RICH[:4], RICH[4:], [], [{"role": "user", "content": "hi"}])):
            for nso in (False, True) if j == 0 else (False,):
                add(f"cfg{i}-items{j}-{nso}", {"cfg": cfg, "prompt": "You are\nfreehand é", "tools": TOOLS, "items": items,
                                               "no_stream_options": nso})
    # Mistral ordering: user right after tool needs "Done."; ids remapped
    add("mistral-done", {"cfg": {"api_base": "https://api.mistral.ai/v1", "model": "devstral-2512"}, "items": [
        {"role": "user", "content": "go"}, {"role": "assistant", "content": None, "tool_calls": [tc("call_a_b"), tc("call_a_c")]},
        {"role": "tool", "tool_call_id": "call_a_b", "content": "1"}, {"role": "tool", "tool_call_id": "call_a_c", "content": "2"},
        {"role": "user", "content": "next"}, {"role": "assistant", "content": "x", "tool_calls": [tc("call_a_b")]}]})
    # image shapes (tests/test_chat_images.py)
    nat = {"type": "image_url", "image_url": {"url": IMG}}
    forms = [nat, {"type": "image_url", "image_url": nat}, {"type": "image_url", "image_url": {"image_url": nat}},
             {"type": "image_url", "image_url": IMG}, {"type": "input_image", "image_url": IMG},
             {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}},
             {"type": "image", "source": {"type": "url", "url": IMG}},
             {"type": "image", "source": {"type": "url", "url": ""}}, {"type": "image", "source": {"type": "base64", "media_type": "image/bmp", "data": "x"}},
             {"type": "image", "source": "x"}, {"type": "image"}, {"type": "image_url"}, {"type": "image_url", "image_url": None},
             {"type": "image_url", "image_url": {"url": "https://e.x/a.png", "detail": "low"}},
             {"type": "image_url", "image_url": {"url": IMG, "detail": "high"}, "cache_control": {"type": "ephemeral"}},
             {"type": "input_image", "image_url": {"url": IMG, "detail": "auto"}, "cache_control": {"type": "ephemeral"}},
             {"type": "input_image", "image_url": {"url": IMG}, "detail": "bogus"}, {"type": "input_image", "image_url": {"url": ""}},
             {"type": "input_image", "image_url": {"image_url": {"image_url": {"url": IMG, "detail": "low"}}}},
             {"type": "input_image", "image_url": {"url": 5}}, {"type": "input_image", "image_url": 5, "detail": "low"},
             {"type": "image", "source": {"type": "url", "url": "https://e.x/a.png"}, "detail": "high", "cache_control": {"x": 1}},
             {"type": "input_text", "text": "渲染检查"}, {"type": "output_text", "text": "o", "cache_control": {"type": "ephemeral"}},
             {"type": "input_text", "text": 5}, {"type": "refusal", "refusal": "no"}, "bare", 5, None]
    for i, f in enumerate(forms):
        add(f"image{i}", {"cfg": {"api_base": "https://api.deepseek.com/v1", "model": "deepseek-v4-pro"},
                          "items": [{"role": "user", "content": [{"type": "text", "text": "Keep."}, f]}]})
        cases.append({"fn": "normalize_parts", "name": f"image{i}", "args": [[{"role": "user", "content": [f]}]],
                      "want": CHAT.normalize_parts([{"role": "user", "content": [copy.deepcopy(f)]}])})
    return cases


def gen_helpers():
    cases = []
    parts_sets = [
        [], [{"type": "input_text", "text": "hi"}], [{"type": "input_text", "text": "a"}, {"type": "input_text", "text": "b"}],
        [{"type": "input_text", "text": "see"}, {"type": "input_image", "image_url": IMG}],
        [{"type": "input_image", "image_url": IMG}], [{"type": "input_text"}], [{"type": "other", "text": "t"}],
        [{"type": "input_image"}], [{"type": "input_text", "text": "é中"}],
    ]
    for i, p in enumerate(parts_sets):
        cases.append({"fn": "user", "name": f"u{i}", "args": [p], "want": CHAT.user(copy.deepcopy(p))})
    cases.append({"fn": "note", "name": "n", "args": ["[harness] x"], "want": CHAT.note("[harness] x")})
    cases.append({"fn": "tool_result", "name": "t", "args": ["c1", "out"], "want": CHAT.tool_result("c1", "out")})
    item_sets = [
        [{"role": "assistant", "content": None, "tool_calls": [{"id": "a"}, {"id": "b"}]},
         {"role": "tool", "tool_call_id": "a", "content": "ok"}, {"role": "user", "content": "next"}],
        [{"role": "assistant", "content": None, "reasoning_content": "r", "tool_calls": [{"id": "a", "function": {}}, {"id": "b", "function": {}}]},
         CHAT.tool_result("a", "ok"), {"role": "user", "content": [{"type": "input_text", "text": "see"}, {"type": "image_url", "image_url": {"url": "u"}}, {"type": "image", "source": {}}]}],
        [], [{"role": "user", "content": "x"}],
        [{"role": "assistant", "content": "x", "tool_calls": [{"id": "a"}, {"id": "a"}, {"id": None}]},
         {"role": "assistant", "content": "y", "tool_calls": [{"id": "z"}], "reasoning": "r", "reasoning_details": []}],
        [{"role": "assistant", "tool_calls": [{"id": "a"}]}, {"role": "assistant", "tool_calls": [{"id": "b"}]},
         {"role": "tool", "tool_call_id": "b", "content": ""}],
        RICH,
    ]
    for i, items in enumerate(item_sets):
        a = copy.deepcopy(items)
        cases.append({"fn": "open_calls", "name": f"o{i}", "args": [items], "want": CHAT.open_calls(a)})
        a = copy.deepcopy(items)
        n = CHAT.pair_calls(a, "none")
        cases.append({"fn": "pair_calls", "name": f"p{i}", "args": [items, "none"], "want": {"items": a, "added": n}})
        a = copy.deepcopy(items)
        n = CHAT.strip_images(a)
        cases.append({"fn": "strip_images", "name": f"si{i}", "args": [items], "want": {"items": a, "removed": n}})
        a = copy.deepcopy(items)
        n = CHAT.strip_reasoning(a)
        cases.append({"fn": "strip_reasoning", "name": f"sr{i}", "args": [items], "want": {"items": a, "removed": n}})
    cases.append({"fn": "tools", "name": "tools", "args": [TOOLS + [{"name": "n2", "description": "d", "parameters": {}}]],
                  "want": CHAT.tools(TOOLS + [{"name": "n2", "description": "d", "parameters": {}}])})
    resps = [
        {"output": {"role": "assistant", "content": "hi"}},
        {"output": {"role": "assistant", "content": None, "reasoning_content": "r", "reasoning": "x", "reasoning_details": [1],
                    "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "bash", "arguments": '{"a":1}'}},
                                   {"id": "c2", "function": {"name": "n"}}, {"id": None, "function": None}]}},
        {"output": {"role": "assistant", "content": [{"type": "text", "text": "a"}, {"type": "output_text", "text": "b"}, {"type": "x", "text": "c"}, "s"]}},
        {"output": None}, {}, {"output": {}}, {"output": {"content": ""}},
        {"output": {"role": "assistant", "content": "z", "tool_calls": []}},
    ]
    for i, resp in enumerate(resps):
        for keep in (True, False):
            items, calls, text = CHAT.digest(copy.deepcopy(resp), keep)
            cases.append({"fn": "digest", "name": f"d{i}-{keep}", "args": [resp, keep], "want": [items, calls, text]})
    usages = [{}, {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.00125},
              {"prompt_tokens": 1000, "completion_tokens": 30, "prompt_tokens_details": {"cached_tokens": 800, "cache_write_tokens": 7},
               "completion_tokens_details": {"reasoning_tokens": 5}},
              {"prompt_tokens": "12", "completion_tokens": 3.9, "prompt_cache_hit_tokens": 4},
              {"prompt_tokens": None, "prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 9},
              {"cost": 1}, {"cost": True}, {"cost": "0.5"}, {"cost": None}, {"cost": 1e-7}, {"cost": 2.50},
              {"prompt_tokens_details": None, "completion_tokens_details": None}]
    for i, u in enumerate(usages):
        cases.append({"fn": "usage", "name": f"u{i}", "args": [u], "want": CHAT.usage(copy.deepcopy(u))})
    return cases


def _from_json_sample(r):
    out = []
    msgs = [{"content": "hi"}, {"content": None}, {"content": "", "tool_calls": [tc("c1")]}, {"content": "x", "refusal": "no"},
            {"content": "x", "reasoning_content": "r"}, {"content": "x", "reasoning": "r2"},
            {"content": "x", "reasoning_content": "", "reasoning": "r3"}, {"content": "x", "reasoning_details": [{"a": 1}]},
            {"content": [{"type": "text", "text": "p"}]}, {}, {"content": "z", "tool_calls": []}]
    for m in msgs:
        for fr in ("stop", "length", "tool_calls", "content_filter", None):
            for usage in ({"prompt_tokens": 5, "completion_tokens": 2}, None):
                d = {"model": "m1", "choices": [{"index": 0, "message": {"role": "assistant", **m}, "finish_reason": fr}]}
                if usage:
                    d["usage"] = usage
                out.append(d)
    out += [{"choices": []}, {"choices": [{}]}, {"choices": [None]}, {"choices": [{"message": None, "finish_reason": "stop"}]},
            {"choices": [{"message": {"content": "a"}}]}, {"error": {"code": "rate_limit", "message": "slow"}},
            {"error": "plain failure"}, {"error": {"type": "overloaded", "retry_after_ms": 1500}},
            {"error": {"message": "x", "code": 429}}, {"error": 5}, {"error": [1]}, [], [1], "s", 5, None, 1.5, True,
            {"model": "m", "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "extra": 1}]
    return out


def gen_json_reply():
    cases = []
    for i, d in enumerate(_from_json_sample(None)):
        try:
            checked = providers.check_json_reply(copy.deepcopy(d), lambda x: bool(x.get("choices")) and isinstance(
                (x["choices"][0] or {}).get("message"), dict) and (x["choices"][0] or {}).get("finish_reason") is not None)
            want = {"ok": CHAT.from_json(checked)}
        except Exception as exc:  # noqa: BLE001
            want = _bad(exc)
        cases.append({"fn": "json_reply", "name": f"j{i}", "args": [d], "want": want})
        if isinstance(d, dict) and d.get("choices") and isinstance(d["choices"], list) and isinstance(d["choices"][0], dict):
            cases.append({"fn": "from_json", "name": f"f{i}", "args": [d], "want": CHAT.from_json(copy.deepcopy(d))})
    return cases


# ---- streams ---------------------------------------------------------------------------------------------------------- #
def sse(chunks, done=True, comments=False):
    s = ""
    for c in chunks:
        if comments:
            s += ": keep-alive\n"
        s += "data: " + (c if isinstance(c, str) else json.dumps(c)) + "\n\n"
    return s + ("data: [DONE]\n\n" if done else "")


def D(delta, finish=None, **extra):
    c = {"index": 0, "delta": delta}
    if finish is not None:
        c["finish_reason"] = finish
    c.update(extra)
    return {"choices": [c]}


def run_stream(arg):
    st = Stub({})
    try:
        out = CHAT.read_stream(_lines(_bytes(arg)), st)
        return {"out": out, "events": st.events}
    except Exception as exc:  # noqa: BLE001
        w = _bad(exc)
        w["events"] = st.events
        return w


def stream_texts():
    usage = {"choices": [], "usage": {"prompt_tokens": 1000, "completion_tokens": 30,
                                      "prompt_tokens_details": {"cached_tokens": 800}, "completion_tokens_details": {"reasoning_tokens": 5}},
             "model": "glm-5"}
    t = {}
    t["text"] = sse([D({"role": "assistant", "content": "Hel"}), D({"content": "lo"}), D({}, "stop"), usage])
    t["empty"] = sse([D({}, "stop"), usage])
    t["tool"] = sse([D({"role": "assistant", "content": "Checking."}),
                     D({"tool_calls": [{"index": 0, "id": "call_0_0", "type": "function", "function": {"name": "bash", "arguments": '{"co'}}]}),
                     D({"tool_calls": [{"index": 0, "function": {"arguments": 'mmand": "ls"}'}}]}),
                     D({}, "tool_calls"), usage])
    t["reasoning"] = sse([D({"reasoning_content": "let "}), D({"reasoning_content": "me look"}), D({"content": "ok"}), D({}, "stop"), usage])
    t["reasoning2"] = sse([D({"reasoning": "alt field"}), D({"reasoning_content": "", "reasoning": "x"}), D({"reasoning": 5}), D({}, "stop")])
    t["details"] = sse([D({"reasoning_details": [{"type": "reasoning.text", "text": "a", "index": 0}]}),
                        D({"reasoning_details": [{"type": "reasoning.text", "text": "b", "index": 0}, {"type": "reasoning.encrypted", "data": "e", "index": 1}]}),
                        D({}, "stop")])
    t["gemini"] = sse([D({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "bash", "arguments": "{}"},
                                          "extra_content": {"google": {"thought_signature": "sig"}}}]}),
                       D({"tool_calls": [{"index": 0, "function": {"arguments": ""}, "extra_content": {"google": {"more": 1}, "other": 2}}]}),
                       D({"tool_calls": [{"index": 0, "extra_content": "replace", "none": None}]}), D({}, "tool_calls")])
    t["noid"] = sse([D({"tool_calls": [{"index": 1, "function": {"name": "b", "arguments": "{}"}}, {"index": 0, "function": {"name": "a", "arguments": "{}"}}]}), D({}, "tool_calls")])
    t["noindex"] = sse([D({"tool_calls": [{"id": "x", "function": {"name": "a", "arguments": "{}"}}]}),
                        D({"tool_calls": [{"id": "y", "function": {"name": "b", "arguments": "{}"}}]}), D({}, "tool_calls")])
    t["length"] = sse([D({"content": "cut"}, "length"), usage])
    t["filter"] = sse([D({"content": ""}, "content_filter")])
    t["refusal"] = sse([D({"refusal": "I can't"}), D({}, "stop")])
    t["usage_cost"] = sse([D({"content": "x"}, "stop"), {"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.00125}, "model": "m"}])
    t["nodone"] = sse([D({"content": "x"}, "stop"), usage], done=False)
    t["interrupted"] = sse([D({"content": "x"})], done=False)
    t["interrupted_empty"] = ""
    t["done_only"] = "data: [DONE]\n\n"
    t["done_nofinish"] = sse([D({"content": "x"})])
    t["comments"] = sse([D({"content": "a"}), D({"content": "b"}, "stop")], comments=True)
    t["events"] = "event: message\ndata: " + json.dumps(D({"content": "e"}, "stop")) + "\n\n"
    t["badjson"] = sse(["{not json", D({"content": "ok"}, "stop"), "", "[1,2]x"], done=True) if False else sse(["{not json", D({"content": "ok"}, "stop")])
    t["multiline"] = 'data: {"choices": [{"index": 0,\ndata: "delta": {"content": "m"}, "finish_reason": "stop"}]}\n\n'
    t["crlf"] = ("data: " + json.dumps(D({"content": "c"}, "stop")) + "\r\n\r\n")
    t["nospace"] = "data:" + json.dumps(D({"content": "n"}, "stop")) + "\n\n"
    t["trailing_no_blank"] = "data: " + json.dumps(D({"content": "t"}, "stop"))
    t["err_chunk"] = sse([D({"content": "a"}), {"error": {"code": "rate_limit", "message": "slow down", "retry_after_ms": 2500}}])
    t["err_str"] = sse([{"error": "boom"}])
    t["err_type"] = sse([{"error": {"type": "server_error", "message": "x"}}])
    t["err_after_text"] = sse([{"error": {"message": "no code"}}])
    t["err_int"] = sse([{"error": 7}])
    t["multi_choice"] = sse([{"choices": [{"index": 0, "delta": {"content": "a"}}, {"index": 1, "delta": {"content": "b"}, "finish_reason": "stop"}]}])
    t["nulls"] = sse([{"choices": [{"index": 0, "delta": None, "finish_reason": None}]}, {"choices": None, "usage": None}, {"model": "m2"},
                      D({"content": None, "tool_calls": None}, "stop")])
    t["tool_empty_args"] = sse([D({"tool_calls": [{"index": 0, "id": "c", "function": {"name": "n"}}]}), D({}, "tool_calls")])
    t["content_and_empty_calls"] = sse([D({"content": "", "tool_calls": [{"index": 0, "id": "z", "function": {"name": "n", "arguments": "{}"}}]}), D({}, "tool_calls")])
    t["unicode"] = sse([D({"content": "é中😀"}), D({"content": " "}, "stop")])
    t["model_switch"] = sse([{"model": "a", "choices": []}, {"model": None, "choices": []}, D({"content": "x"}, "stop")])
    t["nonobject_chunk"] = sse(["[1]"])
    t["string_chunk"] = sse(['"s"'])
    t["after_done"] = sse([D({"content": "a"}, "stop")]) + sse([D({"content": "late"})])
    t["done_padded"] = "data:  [DONE] \n\n"
    return t


def gen_streams():
    cases = []
    for name, text in stream_texts().items():
        arg = {"text": text}
        cases.append({"fn": "read_stream", "name": name, "args": [arg], "want": run_stream(arg)})
        events = list(providers.iter_sse(_lines(text.encode())))
        cases.append({"fn": "iter_sse", "name": name, "args": [arg], "want": [[e, d] for e, d in events]})
    # invalid UTF-8 inside a stream and truncated multibyte sequences, replace semantics
    raws = [b'data: {"choices":[{"index":0,"delta":{"content":"a\xe2\x82"},"finish_reason":"stop"}]}\n\n',
            b'data: {"choices":[{"index":0,"delta":{"content":"\xff\xfe\xc0\xaf\xed\xa0\x80\xf0\x9f\x98"},"finish_reason":"stop"}]}\n\n',
            b'data: x\xe0\x80\x80y\xf4\x90\x80\x80z\xc3\n\n', b'event: \xe2\ndata: \xf0\x90\x80\n\n', b"data: a\rb\r\n\n",
            b"\n\n\ndata: 1\n\n\n", b"event: e1\nevent: e2\ndata: d\n\n", b"id: 5\nretry: 1\ndata\n\n", b"data: \n\n", b"data:\n\n",
            b": only comment\n\n", b"data: a\ndata: b\n\ndata: c", b"\r\ndata: z\r\n\r\n"]
    for i, b in enumerate(raws):
        arg = {"hex": b.hex()}
        cases.append({"fn": "read_stream", "name": f"raw{i}", "args": [arg], "want": run_stream(arg)})
        cases.append({"fn": "iter_sse", "name": f"raw{i}", "args": [arg], "want": [[e, d] for e, d in providers.iter_sse(_lines(b))]})
    # random streams
    r = random.Random(20261213)
    for i in range(300):
        chunks = []
        for _ in range(r.randint(1, 8)):
            k = r.random()
            if k < 0.35:
                chunks.append(D({"content": r.choice(["a", "b c", "", "é", "x\n"])}))
            elif k < 0.5:
                chunks.append(D({r.choice(["reasoning_content", "reasoning"]): r.choice(["t", "hm", "", "ü"])}))
            elif k < 0.8:
                n = r.randint(0, 2)
                d = {}
                if r.random() < .8:
                    d["index"] = n
                if r.random() < .6:
                    d["id"] = r.choice(["call_x", "call_y", None, ""])
                fn = {}
                if r.random() < .7:
                    fn["name"] = r.choice(["bash", "", "ba", "sh"])
                if r.random() < .8:
                    fn["arguments"] = r.choice(['{"a":', "1}", "", "{}"])
                if fn or r.random() < .5:
                    d["function"] = fn
                if r.random() < .15:
                    d["extra_content"] = {"k": r.choice([1, {"a": r.randint(0, 3)}])}
                chunks.append(D({"tool_calls": [d]}))
            elif k < 0.9:
                chunks.append(D({"reasoning_details": [{"type": r.choice(["a", "b"]), "index": r.randint(0, 2), "text": r.choice(["x", "y"])}]}))
            else:
                chunks.append({"model": r.choice(["m1", "m2", None]), "choices": [],
                               "usage": r.choice([{"prompt_tokens": r.randint(0, 99), "completion_tokens": r.randint(0, 9)}, None, {}])})
        if r.random() < .8:
            chunks.append(D({}, r.choice(["stop", "tool_calls", "length", "content_filter"])))
        text = sse(chunks, done=r.random() < .7, comments=r.random() < .2)
        arg = {"text": text}
        cases.append({"fn": "read_stream", "name": f"rand{i}", "args": [arg], "want": run_stream(arg)})
    return cases


def gen_failures():
    cases = []
    bodies = ['{"error": {"code": "x", "retry_after_ms": 1500}}', '{"retry_after_ms": 250}', '{"retry_after_ms": "100"}',
              '{"error": {"retry_after_ms": -5}}', '{"error": {"retry_after_ms": null}}', '{"error": "s"}', "[1]", "plain text",
              '{"error": {"retry_after_ms": 1e999}}', '{"error": {"retry_after_ms": true}}', "x" * 2500, "é" * 2100, "", "{}",
              '{"error": {"retry_after_ms": "nan"}}', '{"error": {"retry_after_ms": " 5 "}}', '{"error": {"retry_after_ms": "1_0"}}']
    for code in (None, "", "rate_limit", 429, 0, "é"):
        for b in bodies:
            for ra in (None, 2.5):
                e = providers.StreamFailure(code, b, ra)
                cases.append({"fn": "stream_failure", "name": f"{code!r}|{b[:12]!r}|{ra}", "args": [code, b, ra],
                              "want": {"msg": str(e), "code": e.code, "retry_after": e.retry_after}})
    vals = ["5", "0", "-3", "1.5", " 7 ", "inf", "-inf", "nan", "1e3", "1_0", "1__0", "_1", "0x10", "", "abc", "Wed, 21 Oct 2015 07:28:00 GMT",
            "Thu, 01 Jan 1970 00:00:00 GMT", "garbage date", "1e999", "+4", "5.", ".5", "١٢"]
    for v in vals:
        try:
            want = providers._retry_after({"Retry-After": v})
        except Exception:  # noqa: BLE001
            want = "raises"
        cases.append({"fn": "retry_after", "name": repr(v), "args": [v], "want": want})
    return cases


# ---- conversions ------------------------------------------------------------------------------------------------------ #
RESP_ITEMS = [
    {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "look"}, {"type": "input_image", "image_url": IMG}]},
    {"type": "reasoning", "id": "rs_1", "encrypted_content": "enc", "summary": []},
    {"type": "message", "role": "assistant", "id": "msg_1", "content": [{"type": "output_text", "text": "Checking."}]},
    {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "bash", "arguments": '{"command": "ls"}'},
    {"type": "function_call", "call_id": "call_2", "name": None, "arguments": None},
    {"type": "function_call_output", "call_id": "call_1", "output": "a.txt\n[exit 0, 0.0s]"},
    {"type": "function_call_output", "call_id": "call_2", "output": [{"type": "input_text", "text": "x"}, {"type": "output_text", "text": "y"}]},
    {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "[harness] turn 1"}]},
    {"type": "message", "role": "system", "content": "sys"},
    {"type": "message", "role": "user", "content": "plain user"},
    {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "one"}]},
    {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "two"}, {"type": "refusal", "refusal": "r"}]},
    {"type": "message", "role": "assistant", "content": []},
    {"type": "message", "role": "user", "content": [{"type": "input_image", "image_url": ""}, {"type": "text", "text": "t"}]},
    {"type": "message", "role": "user", "content": []},
    {"type": "something_else"},
]
CHAT_ITEMS = [
    {"role": "system", "content": "sys"}, {"role": "developer", "content": [{"type": "text", "text": "dev"}]},
    {"role": "user", "content": "hi"}, {"role": "user", "content": [{"type": "text", "text": "a"}, {"type": "image_url", "image_url": {"url": IMG}},
                                                                    {"type": "image_url", "image_url": IMG}, {"type": "image_url", "image_url": {}},
                                                                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QQ=="}},
                                                                    {"type": "image", "source": {"type": "url", "url": "http://x"}},
                                                                    {"type": "input_image", "image_url": IMG}, {"type": "input_image"}]},
    {"role": "user", "content": []}, {"role": "user", "content": None},
    {"role": "assistant", "content": "ok", "reasoning_content": "r", "tool_calls": [tc("c1", args='{"a":1}'), {"id": "c2"}, {"id": "c3", "function": None}]},
    {"role": "assistant", "content": None, "tool_calls": [tc("c4")]}, {"role": "assistant", "content": ""},
    {"role": "assistant", "content": [{"type": "text", "text": "p"}, {"type": "output_text", "text": "q"}]},
    {"role": "tool", "tool_call_id": "c1", "content": "out"}, {"role": "tool", "tool_call_id": "c2", "content": [{"type": "text", "text": "x"}]},
    {"role": "tool", "tool_call_id": "c3", "content": None}, {"role": "weird", "content": "x"},
]


def gen_convert():
    cases = []
    for name, items, fn, pyfn in (("responses_to_chat", RESP_ITEMS, "responses_to_chat", providers.responses_to_chat),
                                  ("chat_to_responses", CHAT_ITEMS, "chat_to_responses", providers.chat_to_responses)):
        cases.append({"fn": fn, "name": "all", "args": [items], "want": pyfn(copy.deepcopy(items))})
        for i, it in enumerate(items):
            for j in range(max(0, i - 2), i + 1):
                sub = items[j:i + 1]
                cases.append({"fn": fn, "name": f"{j}-{i}", "args": [sub], "want": pyfn(copy.deepcopy(sub))})
    blocks = [[], [{"type": "text", "text": "a"}], [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "Q"}}],
              [{"type": "image", "source": {"type": "url", "url": "u"}}], [{"type": "image", "source": {"type": "base64"}}],
              [{"type": "image"}], [{"type": "image_url", "image_url": {"url": "u"}}, {"type": "image_url", "image_url": "v"},
                                    {"type": "image_url", "image_url": None}, {"type": "image_url", "image_url": 5}],
              [{"type": "input_image", "image_url": "z"}, {"type": "input_image"}, {"type": "input_image", "image_url": 7}],
              ["str", None, 5, {"type": "text", "text": ""}]]
    for i, b in enumerate(blocks):
        cases.append({"fn": "responses_parts", "name": f"b{i}", "args": [b], "want": providers._responses_parts(copy.deepcopy(b))})
    return cases


def gen():
    r = random.Random(20261212)
    cases = []
    cases += gen_effort(r)
    cases += gen_target()
    cases += gen_sends_reasoning(r)
    cases += gen_mistral()
    cases += gen_merge()
    cases += gen_mark_cache()
    cases += gen_deployment()
    cases += gen_body()
    cases += gen_helpers()
    cases += gen_json_reply()
    cases += gen_streams()
    cases += gen_failures()
    cases += gen_convert()
    return cases
