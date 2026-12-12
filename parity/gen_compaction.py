"""Golden vectors for internal/compaction: every pure function of compaction.py, called on the real module."""
from __future__ import annotations

import copy
import importlib
import random
import sys
import types


def _g():
    m = sys.modules["__main__"]
    return m if hasattr(m, "runtime_module") else importlib.import_module("gen_golden")


def attempt(f, *a):
    try:
        return {"ok": f(*a)}
    except Exception as e:           # message text is recorded and compared for validate()
        return {"error": True, "message": str(e)}


WORDS = ["alpha", "beta", "/etc/passwd", "def f():", "é中😀", "error: boom", "ls -la", "[harness] x", "x" * 40, "\n",
         "", " ", "tab\t", "Résumé", "😀" * 5]


def txt(r, big=False):
    n = r.randint(0, 6 if not big else 60)
    return " ".join(r.choice(WORDS) for _ in range(n))


def rand_items(r, fmt):
    """A plausible conversation in one provider's native format, with the odd orphan/odd item."""
    items = []
    if r.random() < 0.3:
        C = _g().runtime_submodule("compaction")
        summary = C.PREFIX + txt(r) + C.SUFFIX
        items.append({"role": "user", "content": summary} if fmt != "responses" else
                     {"role": "user", "content": [{"type": "input_text", "text": summary}]})
    cid = 0
    for _ in range(r.randint(0, 9)):
        k = r.random()
        big = r.random() < 0.15
        if fmt == "responses":
            if k < 0.3:
                items.append({"role": "user", "content": [{"type": "input_text", "text": txt(r, big)}]})
            elif k < 0.5:
                items.append({"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "e" * 50})
                items.append({"role": "assistant", "content": [{"type": "output_text", "text": txt(r, big)}]})
            elif k < 0.9:
                cid += 1
                items.append({"type": "function_call", "call_id": f"c{cid}", "name": r.choice(["bash", "view"]),
                              "arguments": r.choice(['{"cmd":"ls"}', "", '{"é":1}'])})
                if r.random() < 0.9:
                    out = r.choice([txt(r, big), "o" * r.choice([1999, 2000, 2001, 2500]),
                                    [{"type": "input_text", "text": txt(r)}], None, "é" * 2100])
                    items.append({"type": "function_call_output", "call_id": f"c{cid}", "output": out})
            else:
                items.append({"role": r.choice(["user", "assistant", "developer"]), "content": txt(r, big)})
        elif fmt == "openai-chat":
            if k < 0.35:
                items.append({"role": "user", "content": txt(r, big)})
            elif k < 0.55:
                items.append({"role": "assistant", "content": txt(r, big)})
            else:
                cid += 1
                items.append({"role": "assistant", "content": r.choice([None, txt(r)]),
                              "tool_calls": [{"id": f"t{cid}", "type": "function",
                                              "function": {"name": "bash", "arguments": '{"cmd":"ls"}'}}]})
                if r.random() < 0.9:
                    items.append({"role": "tool", "tool_call_id": f"t{cid}", "content": txt(r, big)})
        else:
            if k < 0.35:
                items.append({"role": "user", "content": [{"type": "text", "text": txt(r, big)}]})
            elif k < 0.55:
                items.append({"role": "assistant", "content": [{"type": "text", "text": txt(r, big)}]})
            elif k < 0.6:
                items.append({"role": "user", "content": [{"type": "image", "source": {"data": "A" * 100}}]})
            else:
                cid += 1
                items.append({"role": "assistant", "content": [
                    {"type": "text", "text": txt(r)},
                    {"type": "tool_use", "id": f"u{cid}", "name": "bash", "input": {"cmd": "ls"}}]})
                if r.random() < 0.9:
                    items.append({"role": "user", "content": [
                        {"type": "tool_result", "tool_use_id": f"u{cid}", "content": [{"type": "text", "text": txt(r, big)}]}]})
    return items


def cfg_variants(r):
    comp = r.choice([None, {}, {"enabled": True}, {"enabled": False, "threshold_tokens": 100},
                     {"enabled": True, "threshold_tokens": None, "reserve_tokens": 0, "keep_recent_tokens": 5},
                     {"enabled": True, "model_overrides": {"openai-chat/m": {"threshold_tokens": 7, "reserve_tokens": 3},
                                                           "anthropic/x": {"keep_recent_tokens": 1}}},
                     {"model_overrides": {"openai-responses/": {"threshold_tokens": None, "keep_recent_tokens": 9}}},
                     {"threshold_tokens": 2**53 - 1}, {"reserve_tokens": 2**53}, {"threshold_tokens": 0},
                     {"threshold_tokens": True}, {"reserve_tokens": 1.0}, {"reserve_tokens": None}, {"keep_recent_tokens": -1},
                     {"enabled": 1}, {"enabled": "yes"}, {"bogus": 1}, {"model_overrides": []},
                     {"model_overrides": None}, {"model_overrides": {"nomodel": {}}},
                     {"model_overrides": {"a/b": []}}, {"model_overrides": {"a/b": {"enabled": True}}},
                     {"model_overrides": {"a/b": {"reserve_tokens": -2}}}, [], "x", 5, True, 2**70,
                     {"reserve_tokens": 2**70}, {"threshold_tokens": -2**70}])
    cfg = {}
    if comp is not None or r.random() < 0.5:
        cfg["compaction"] = comp
    if r.random() < 0.8:
        cfg["provider"] = r.choice(["openai-chat", "anthropic", "openai-responses", None, 5])
    if r.random() < 0.8:
        cfg["model"] = r.choice(["m", "x", "", None])
    if r.random() < 0.6:
        cfg["context_window"] = r.choice([0, -5, 100, 20000, 16385, 16384, True, False, None, "big", 1.5, 1000000])
    return cfg


def gen():
    C = _g().runtime_submodule("compaction")
    r = random.Random(31337)
    cases = [{"fn": "constants", "name": "constants", "args": [],
              "want": {"defaults": C.DEFAULTS, "prefix": C.PREFIX, "suffix": C.SUFFIX, "system": C.SYSTEM,
                       "format": C.FORMAT, "split_format": C.SPLIT_FORMAT}}]

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    # validate / settings / threshold
    for i in range(700):
        cfg = cfg_variants(r)
        add("validate", f"validate{i}", [cfg.get("compaction", None)], attempt(C.validate, copy.deepcopy(cfg.get("compaction"))))
        add("settings", f"settings{i}", [cfg], attempt(C.settings, cfg))
        try:
            res = C.settings(cfg)
            on = r.random() < 0.5
            add("threshold", f"threshold{i}", [cfg, on],
                attempt(C.threshold, cfg, res if on else {**res, "threshold_tokens": None}))
        except Exception:
            pass
    # text / estimate / fingerprint
    values = [None, "", "abc", "é中😀", 5, True, [], {}, {"type": "image"}, {"type": "input_image", "x": "y" * 9},
              {"type": "image_url", "image_url": {"url": "u"}}, {"id": "abcdef", "signature": "s" * 9, "encrypted_content": "e" * 30,
                                                                 "thought_signature": "t" * 7, "text": "abcd"},
              [{"type": "text", "text": "a"}, {"type": "input_text", "text": "b"}, {"type": "output_text", "text": "c"},
               {"type": "other", "text": "d"}, {"type": "text"}, {"type": "text", "text": None}, {"type": "text", "text": 0},
               {"type": "text", "text": 12}, {"type": "text", "text": 1.5}, {"type": "text", "text": ["x"]},
               {"type": "text", "text": True}, "str", 5, None],
              {"nested": {"id": "x" * 100, "k": ["aaaa", {"type": "image"}]}}, "\ud800ab", ["x" * 7, ["y" * 5]],
              {"b": 1, "a": [1, 2.5, None, True], "": ""}, [1, 2, 3], 1.5, " "]
    for i, v in enumerate(values):
        add("text", f"text{i}", [v], C.text(v))
        add("estimate", f"estimate{i}", [v], C.estimate(v))
        if i != values.index("\ud800ab"):      # Python raises on a lone surrogate; the Go port does not
            add("fingerprint", f"fp{i}", [v], attempt(C.fingerprint, v))
    for i in range(150):
        fmt = r.choice(["responses", "openai-chat", "anthropic"])
        v = rand_items(r, fmt)
        add("estimate", f"estimate_items{i}", [v], C.estimate(v))
        add("fingerprint", f"fp_items{i}", [v], attempt(C.fingerprint, v))
    # item level
    for i in range(300):
        fmt = r.choice(["responses", "openai-chat", "anthropic"])
        for j, it in enumerate(rand_items(r, fmt)):
            add("calls_and_results", f"car{i}.{j}", [it], C.calls_and_results(it))
            add("user_start", f"us{i}.{j}", [it], C.user_start(it))
    odd = [{}, {"role": "user"}, {"role": "user", "content": None}, {"role": "tool"}, {"type": "function_call"},
           {"type": "function_call_output"}, {"tool_calls": None}, {"tool_calls": [{}]}, {"tool_calls": [{"id": 3}]},
           {"content": "text"}, {"content": [{"type": "tool_use"}, "x", None, {"type": "tool_result"}]},
           {"role": "user", "content": "[harness] hi"}, {"role": "user", "content": [{"type": "text", "text": "[harness]"}]},
           {"role": "user", "content": C.PREFIX + "s" + C.SUFFIX}, {"role": "user", "content": "x[harness]"}]
    for j, it in enumerate(odd):
        add("calls_and_results", f"car_odd{j}", [it], C.calls_and_results(it))
        add("user_start", f"us_odd{j}", [it], C.user_start(it))
    # prepare
    for i in range(450):
        fmt = r.choice(["responses", "openai-chat", "anthropic"])
        items = rand_items(r, fmt)
        keep = r.choice([0, 1, 5, 20, 50, 200, 1000, 20000])
        add("prepare", f"prepare{i}", [items, keep], attempt(C.prepare, items, keep))
    edge = [[], [{"role": "user", "content": C.PREFIX + C.SUFFIX}],
            [{"role": "user", "content": C.PREFIX[:-1] + "\n</summary>"}],
            [{"role": "user", "content": C.PREFIX + "s" + C.SUFFIX}, {"role": "user", "content": "q"}],
            [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}]]
    for j, items in enumerate(edge):
        for keep in (0, 1, 100):
            add("prepare", f"prepare_edge{j}.{keep}", [items, keep], attempt(C.prepare, items, keep))
    # serialize / prompt
    for i in range(250):
        fmt = r.choice(["responses", "openai-chat", "anthropic"])
        items = rand_items(r, fmt)
        P = _g().runtime_submodule("providers")
        converted = None
        try:
            if fmt == "openai-chat":
                converted = P.chat_to_responses(items)
            elif fmt == "anthropic":
                converted = P.to_responses(items)
        except Exception:
            continue
        prov = types.SimpleNamespace(name=fmt)
        previous = r.choice(["", "", "old summary\nline"])
        split = r.random() < 0.3
        add("serialize", f"serialize{i}", [items, fmt, converted], C.serialize(items, prov))
        add("prompt", f"prompt{i}", [items, fmt, converted, previous, split], C.prompt(items, prov, previous, split))
    # odd serialize
    for j, items in enumerate([[{"type": "function_call"}, {"type": "function_call", "name": "n", "arguments": 5},
                                {"type": "function_call_output"}, {"type": "function_call_output", "output": 7},
                                {"type": "reasoning"}, {"role": None, "content": "x"}, {"content": "no role"},
                                {"role": "tool result", "content": "x"}, {"role": "ASSISTANT", "content": "y"},
                                {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "z"}]}]]):
        add("serialize", f"serialize_odd{j}", [items, "openai-responses", None],
            C.serialize(items, types.SimpleNamespace(name="openai-responses")))
    # overflow
    bodies = ["", "Rate limit exceeded", "context_length_exceeded", "Context length exceeded", "context window limit",
              "maximum context length is 8192", "prompt is too long: 300000 tokens", "prompt too long",
              "THROTTLED: prompt is too long", "too many requests; context window exceeds", "input token count 9 exceeds the limit",
              "reduce the length of the messages.", "line1\ncontext length\nexceeded", "context_window exceeded limit",
              "exceeds the context window", "exceeds\ncontext length", "Exceeded the model's context size",
              "exceeded model token limit", "unrelated 400 error", "maximum prompt length", "Maximum Context", "ſ", "ſcontext length limit",
              "the request exceeds the available context size", "contextlength exceed", "context length..exceed"]
    for i, b in enumerate(bodies):
        for status in (None, 400, 413, 500):
            for code in (None, "context_length_exceeded", "other"):
                exc = types.SimpleNamespace(body=b, status=status, code=code)
                add("overflow", f"overflow{i}.{status}.{code}", [status, code, b], C.overflow(exc))
    # usage_checkpoint / context_tokens
    for i in range(400):
        fmt = r.choice(["responses", "openai-chat", "anthropic"])
        items = rand_items(r, fmt)
        model = r.choice(["m", None, "é"])
        prompt = r.choice(["sys prompt", "", "é" * 30])
        tools = r.choice([[], [{"name": "bash", "parameters": {"type": "object", "properties": {"cmd": {"type": "string"}}}}]])
        agent = types.SimpleNamespace(items=items, cfg={"model": model}, provider=types.SimpleNamespace(name=fmt),
                                      prompt=prompt, tools=tools, meta={})
        add("usage_checkpoint", f"ucp{i}", [items, model, fmt, prompt, tools], C.usage_checkpoint(agent))
        k = r.randint(0, len(items))
        sub = types.SimpleNamespace(**{**agent.__dict__, "items": items[:k]})
        usage = {**C.usage_checkpoint(sub), "tokens": r.choice([0, 1, 500, 12345, -3])}
        mode = r.random()
        if mode < 0.15:
            usage["prefix"] = "bad"
        elif mode < 0.3:
            usage["request"] = "bad"
        elif mode < 0.4:
            usage["count"] = len(items) + 1
        elif mode < 0.45:
            usage = {}
        elif mode < 0.5:
            usage = None
        agent.meta = {} if usage is None and r.random() < 0.5 else {"compaction_usage": usage}
        if usage is not None and mode >= 0.4 and mode < 0.45:
            agent.meta = {"compaction_usage": {}}
        add("context_tokens", f"ctx{i}", [items, model, fmt, prompt, tools, agent.meta.get("compaction_usage")],
            C.context_tokens(agent))
    return cases
