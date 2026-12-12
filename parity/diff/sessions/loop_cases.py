"""Loop sessions: the agent.py paths the hello session does not reach (retry ladder, error classification, tool
argument errors, limits, config/transcript edits, resume, crash, Chat and Anthropic providers, compaction).
Mirrors scenarios of tests/test_runtime.py, test_compaction.py and test_providers.py."""
from __future__ import annotations

import json

from diffkit import Session, fakes
from fake_providers import FakeAnthropic, FakeChat, _Server, text as atext, tool_use
from fakes import call, say, send_json, send_sse, stream_events

SESSIONS = []


def add(name, make_server, **kw):
    SESSIONS.append(Session(name=name, make_server=make_server, **kw))


def resp_server(script, usage=None):
    """Responses API with per-entry control: a list of output items, ("status", code, payload[, headers]), or a callable."""
    def respond(handler, k, body):
        entry = script[k] if k < len(script) else [say("script exhausted")]
        if callable(entry):
            entry = entry(body)
        if isinstance(entry, tuple) and entry[0] == "status":
            send_json(handler, entry[1], entry[2], entry[3] if len(entry) > 3 else None)
            return
        if isinstance(entry, tuple) and entry[0] == "raw":       # ("raw", status, text): sent verbatim, not JSON-escaped
            data = entry[2].encode("utf-8")
            handler.send_response(entry[1])
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Content-Length", str(len(data)))
            handler.end_headers()
            handler.wfile.write(data)
            return
        if isinstance(entry, tuple) and entry[0] == "sse":
            send_sse(handler, entry[1])
            return
        status = "completed"
        extra = {}
        if isinstance(entry, tuple) and entry[0] == "incomplete":
            status, extra, entry = "incomplete", {"incomplete_details": {"reason": "max_output_tokens"}}, entry[1]
        output = list(entry)
        if not (isinstance(entry, tuple) or any(o.get("type") == "reasoning" for o in output)) and not extra:
            output = [{"type": "reasoning", "id": f"rs{k}", "summary": [], "encrypted_content": f"enc{k}"}] + output
        resp = {"id": f"resp{k}", "status": status, "model": "fake", "output": output,
                "usage": usage or {"input_tokens": 1000 + k, "input_tokens_details": {"cached_tokens": 900},
                                   "output_tokens": 50, "output_tokens_details": {"reasoning_tokens": 20}}, **extra}
        if body.get("stream"):
            send_sse(handler, stream_events(resp))
        else:
            send_json(handler, 200, resp)
    return _Server(respond)


FAST = {"request_max_retries": 2, "stream_max_retries": 2}

# ---- Responses: errors and retries ------------------------------------------------------------------------------- #
add("resp_retry_500", lambda: resp_server([("status", 500, {"error": {"message": "boom"}}), [say("ok")]]),
    config=FAST, url_suffix="/v1", expect_rc=0)
add("resp_retry_500_exhausted", lambda: resp_server([("status", 502, "<html><title>Bad Gateway</title></html>")] * 3),
    config=FAST, url_suffix="/v1", expect_rc=1)
add("resp_429_retry_after", lambda: resp_server([("status", 429, {"error": {"code": "rate_limit_exceeded", "message": "slow"}},
                                                  {"Retry-After": "0"}), [say("ok")]]),
    config=FAST, url_suffix="/v1", expect_rc=0)
add("resp_429_no_advice", lambda: resp_server([("status", 429, {"error": {"message": "limited"}})]),
    config=FAST, url_suffix="/v1", expect_rc=1)
add("resp_401", lambda: resp_server([("status", 401, {"error": {"message": "bad key"}})]),
    config={"api_key_env": "FH_NOPE"}, url_suffix="/v1", expect_rc=1)
add("resp_404", lambda: resp_server([("status", 404, {"error": {"message": "no such model"}})]), url_suffix="/v1", expect_rc=1)
add("resp_403", lambda: resp_server([("status", 403, {"error": {"message": "forbidden"}})]), url_suffix="/v1", expect_rc=1)
add("resp_quota", lambda: resp_server([("status", 429, {"error": {"code": "insufficient_quota", "message": "no credit"}})]),
    url_suffix="/v1", expect_rc=1)
add("resp_usage_limit", lambda: resp_server([("status", 429, {"error": {"code": "subscription_sharing_usage_limit_exceeded",
                                                                       "message": "limit"}})]), url_suffix="/v1", expect_rc=1)
add("resp_context_full", lambda: resp_server([("status", 400, {"error": {"message": "maximum context length is 1000 tokens"}})]),
    config={"context_window": 128000}, url_suffix="/v1", expect_rc=0)
add("resp_413", lambda: resp_server([("status", 413, {"error": {"message": "too large"}})]), url_suffix="/v1", expect_rc=0)
add("resp_effort_400", lambda: resp_server([("status", 400, {"error": {"message": "invalid reasoning_effort value"}})]),
    url_suffix="/v1", expect_rc=1)
add("resp_400_plain", lambda: resp_server([("status", 400, {"error": {"message": "bad request body"}})]), url_suffix="/v1", expect_rc=1)
add("resp_unreadable_json", lambda: resp_server([lambda b: ("status", 200, {"x": 1}), [say("ok")]]), config=FAST,
    url_suffix="/v1", expect_rc=0)
add("resp_stream_failed", lambda: resp_server([
    ("sse", [{"type": "response.failed", "response": {"error": {"code": "server_error", "message": "oops"}}}]), [say("ok")]]),
    config=FAST, url_suffix="/v1", expect_rc=0)
add("resp_stream_overloaded", lambda: resp_server([
    ("sse", [{"type": "response.failed", "response": {"error": {"code": "server_overloaded", "message": "busy"}}}])]),
    config=FAST, url_suffix="/v1", expect_rc=1)
add("resp_stream_cut", lambda: resp_server([("sse", [{"type": "response.created", "response": {"id": "r", "status": "in_progress", "output": []}}]),
                                            [say("ok")]]), config=FAST, url_suffix="/v1", expect_rc=0)
add("resp_connection_refused", lambda: resp_server([]), config={"api_base": "http://127.0.0.1:1/v1"}, expect_rc=1)
add("resp_non_stream", lambda: resp_server([[call("bash", 1, command="echo hi")], [say("done")]]),
    config={"stream": False}, url_suffix="/v1", expect_rc=0)
add("resp_empty_replies", lambda: resp_server([[], [], []]), url_suffix="/v1", expect_rc=1)
add("resp_empty_then_ok", lambda: resp_server([[], [say("fine")]]), url_suffix="/v1", expect_rc=0)
add("resp_incomplete", lambda: resp_server([("incomplete", [say("part one")]), [say("part two")]]), url_suffix="/v1", expect_rc=0)
add("resp_refusal", lambda: resp_server([[{"type": "message", "id": "m", "role": "assistant", "status": "completed",
                                         "content": [{"type": "refusal", "refusal": "no"}]}]]), url_suffix="/v1", expect_rc=0)

# ---- Responses: tools -------------------------------------------------------------------------------------------- #
add("tool_bad_json_args", lambda: resp_server([[{"type": "function_call", "id": "f", "call_id": "c1", "name": "bash",
                                                "arguments": "{not json"}], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_missing_command", lambda: resp_server([[call("bash", 1, timeout_s=3)], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_args_not_object", lambda: resp_server([[{"type": "function_call", "id": "f", "call_id": "c1", "name": "bash",
                                                  "arguments": "[1]"}], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_unknown", lambda: resp_server([[call("python", 1, code="1")], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_bad_timeout", lambda: resp_server([[call("bash", 1, command="echo x", timeout_s="soon")], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("tool_timeout_range", lambda: resp_server([[call("bash", 1, command="echo x", timeout_s=0)],
                                              [call("bash", 2, command="echo x", timeout_s=100000)], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("tool_timeout_kill", lambda: resp_server([[call("bash", 1, command="echo start; sleep 30", timeout_s=1)], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("tool_exit_codes", lambda: resp_server([[call("bash", 1, command="exit 3"), call("bash", 2, command="kill -9 $$"),
                                            call("bash", 3, command="printf 'é\\xff\\n'; echo err >&2")], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("tool_big_output", lambda: resp_server([[call("bash", 1, command="head -c 90000 /dev/zero | tr '\\0' 'x'")], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("tool_background_job", lambda: resp_server([[call("bash", 1, command="nohup sleep 3 > /dev/null 2>&1 & echo started")],
                                               [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_multi_calls", lambda: resp_server([[call("bash", 1, command="echo a"), call("bash", 2, command="echo b"),
                                             call("bash", 3, command="cat nothing")], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("tool_env_policy", lambda: resp_server([[call("bash", 1, command="echo $FH_SECRET_KEY-$FH_PLAIN-$FREEHAND_SESSION | sed s:/.*::")],
                                           [say("ok")]]),
    config={"shell_environment_policy": {"inherit": "core", "set": {"FH_PLAIN": "p"}}},
    env={"FH_SECRET_KEY": "s"}, url_suffix="/v1", expect_rc=0)

# ---- limits, config, state ---------------------------------------------------------------------------------------- #
add("max_turns", lambda: resp_server([[call("bash", n, command=f"echo {n}")] for n in range(1, 6)]),
    config={"max_turns": 3}, url_suffix="/v1", expect_rc=0)
add("max_cost", lambda: resp_server([[call("bash", n, command=f"echo {n}")] for n in range(1, 6)]),
    config={"max_cost_usd": 0.1}, url_suffix="/v1", expect_rc=0)
add("max_cost_float_cfg", lambda: resp_server([[call("bash", n, command=f"echo {n}")] for n in range(1, 6)]),
    config={"max_cost_usd": 0.05, "pricing_per_token": {"input": 1e-4, "cached_input": 1e-5, "output": 1e-3, "cache_write": 2e-4}},
    url_suffix="/v1", expect_rc=0)
add("status_line_off", lambda: resp_server([[call("bash", 1, command="echo a")], [say("ok")]]),
    config={"status_line": False, "context_window": 128000}, url_suffix="/v1", expect_rc=0)
add("unknown_model_cost", lambda: resp_server([[call("bash", 1, command="echo a")], [say("ok")]]),
    config={"model": "mystery-model", "pricing_per_token": None}, url_suffix="/v1", expect_rc=0)
add("builtin_price_gateway", lambda: resp_server([[call("bash", 1, command="echo a")], [say("ok")]]),
    config={"model": "gw-gpt-6-astra", "pricing_per_token": None}, url_suffix="/v1", expect_rc=0)
add("accounts_deployment", lambda: resp_server([[say("ok")]]),
    config={"model": "gw-gpt-6-astra", "accounts": {"gw-": "team-a"}}, url_suffix="/v1", expect_rc=0)
add("progress_updates", lambda: resp_server([[say(" "), call("bash", 1, command="echo 1")], [call("bash", 2, command="echo 2")],
                                            [call("bash", 3, command="echo 3")], [call("bash", 4, command="echo 4")], [say("ok")]]),
    config={"progress_updates": True}, url_suffix="/v1", expect_rc=0)


def bad_config(h, work):
    (h / "config.json").write_text("{not json")


add("invalid_config", lambda: resp_server([[say("ok")]]), setup=bad_config, url_suffix="/v1", expect_rc=0)


def bad_compaction_config(h, work):
    cfg = json.loads((h / "config.json").read_text())
    cfg["compaction"] = {"enabled": "yes"}
    (h / "config.json").write_text(json.dumps(cfg))


add("invalid_compaction_config", lambda: resp_server([[say("ok")]]), setup=bad_compaction_config, url_suffix="/v1", expect_rc=0)


def no_config(h, work):
    (h / "config.json").unlink()


add("missing_config", lambda: resp_server([[say("ok")]]), setup=no_config, url_suffix="/v1", expect_rc=0)


def no_task_prompt(h, work):
    (h / "task.md").unlink()
    (h / "prompt.md").unlink()


add("missing_task_prompt", lambda: resp_server([[say("ok")]]), setup=no_task_prompt, url_suffix="/v1", expect_rc=0)
add("crash_bad_config_type", lambda: resp_server([]), config={"max_turns": {"invalid": "type"}}, expect_rc=1)
add("crash_bad_retry_config", lambda: resp_server([]), config={"request_max_retries": "abc"}, url_suffix="/v1", expect_rc=1)
add("crash_unknown_provider", lambda: resp_server([]), config={"provider": "bogus"}, expect_rc=1)


def resume_unpaired(h, work):
    meta = {"turn": 1, "t0": 1.0, "status": "running", "finish_summary": None, "model_calls": 1, "input_tokens": 10,
            "cached_tokens": 0, "cache_write_tokens": 0, "output_tokens": 5, "reasoning_tokens": 0, "cost_usd": 0.001,
            "last_context_tokens": 10, "model_latency_s": 0.5, "throttle_waits": 0, "throttle_wait_s": 0.0, "tool_calls": 1,
            "bash_calls": 0, "patches": 0, "images": 0, "restarts": 0, "crashes": 0, "transcript_edits": 0,
            "config_reloads": 0, "prompt_reloads": 0, "src_hash": "x", "transcript_sha": "", "version": "0.1.5",
            "cost_known": True, "session_id": "0123456789abcdef0123456789abcdef", "auth": "none"}
    items = [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "do it"}]},
             {"type": "function_call", "id": "fc", "call_id": "c_orphan", "name": "bash", "arguments": "{\"command\": \"ls\"}"}]
    (h / ".state").mkdir(exist_ok=True)
    (h / ".state" / "meta.json").write_text(json.dumps(meta))
    (h / "transcript.json").write_text(json.dumps({"items": items}))


add("resume_unpaired", lambda: resp_server([[say("recovered")]]), setup=resume_unpaired, url_suffix="/v1", expect_rc=0)


def resume_bad_transcript(h, work):
    resume_unpaired(h, work)
    (h / "transcript.json").write_text("{broken")
    good = {"items": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "from last good"}]}]}
    (h / ".state" / "transcript.last_good.json").write_text(json.dumps(good))


add("resume_last_good", lambda: resp_server([[say("recovered")]]), setup=resume_bad_transcript, url_suffix="/v1", expect_rc=0)

# ---- transcript edits ---------------------------------------------------------------------------------------------- #
INVALID_EDIT = "echo 'not json' > \"$FREEHAND_SESSION/transcript.json\""
add("edit_invalid_json", lambda: resp_server([[call("bash", 1, command=INVALID_EDIT)], [say("ok")]]), url_suffix="/v1", expect_rc=0)
SUFFIX_EDIT = "\n".join([
    "python3 - <<'PY'", "import json, os", "from pathlib import Path",
    "p = Path(os.environ['FREEHAND_SESSION']) / 'transcript.json'", "t = json.loads(p.read_text())",
    "t['items'] = t['items'][:1] + [{'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'summary é'}]}]",
    "p.write_text(json.dumps(t))", "PY"])
add("edit_summary", lambda: resp_server([[call("bash", 1, command="echo a")], [call("bash", 2, command=SUFFIX_EDIT)], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
ORPHAN_EDIT = SUFFIX_EDIT.replace("[{'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'summary é'}]}]",
                                  "[{'type': 'function_call_output', 'call_id': 'orphan', 'output': 'invalid edit'}]")


def reject_edit(body):
    ids = {i.get("call_id") for i in body["input"] if i.get("type") == "function_call_output"}
    if "orphan" in ids:
        return ("status", 400, {"error": {"message": "No tool call found for function call output with call_id orphan."}})
    return [say("ok")]


add("edit_rejected_400", lambda: resp_server([[call("bash", 1, command=ORPHAN_EDIT)], reject_edit, [say("ok")]]),
    url_suffix="/v1", expect_rc=0)


def reject_edit_stream(body):
    ids = {i.get("call_id") for i in body["input"] if i.get("type") == "function_call_output"}
    if "orphan" in ids:
        return ("sse", [{"type": "response.failed", "response": {"error": {
            "code": "validation_error", "message": "No tool call found for function call output with call_id orphan."}}}])
    return [say("ok")]


add("edit_rejected_stream", lambda: resp_server([[call("bash", 1, command=ORPHAN_EDIT)], reject_edit_stream, [say("ok")]]),
    config=FAST, url_suffix="/v1", expect_rc=0)
IMAGE_EDIT = "\n".join([
    "python3 - <<'PY'", "import base64, json, os", "from pathlib import Path",
    "p = Path(os.environ['FREEHAND_SESSION']) / 'transcript.json'", "t = json.loads(p.read_text())",
    "data = base64.b64encode(Path('img.png').read_bytes()).decode()",
    "t['items'].append({'type': 'message', 'role': 'user', 'content': [{'type': 'input_image', 'image_url': 'data:image/png;base64,' + data}]})",
    "p.write_text(json.dumps(t))", "PY"])


def img_setup(h, work):
    (work / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR\x00\x00\x02\x80\x00\x00\x01\xe0" + b"\x00" * 16)


add("edit_view_image", lambda: resp_server([[call("bash", 1, command=IMAGE_EDIT)], [say("seen")]]), setup=img_setup,
    url_suffix="/v1", expect_rc=0)


def reject_image(body):
    has = any(c.get("type") == "input_image" for i in body["input"] if isinstance(i.get("content"), list) for c in i["content"])
    if has:
        return ("status", 400, {"error": {"message": "The image data you provided does not represent a valid image.",
                                          "code": "invalid_value"}})
    return [say("recovered")]


add("edit_image_rejected", lambda: resp_server([[call("bash", 1, command=IMAGE_EDIT)], reject_image]), setup=img_setup,
    url_suffix="/v1", expect_rc=0)

# ---- compaction ------------------------------------------------------------------------------------------------------ #
BIG = "x" * 9000
add("compaction_threshold", lambda: resp_server([
    [call("bash", 1, command="head -c 8000 /dev/zero | tr '\\0' 'y'")],
    [say("## Goal\ncheckpoint summary")], [say("finished")]]),
    config={"compaction": {"enabled": True, "threshold_tokens": 1500, "keep_recent_tokens": 100}}, task="Do the thing.\n" + BIG,
    url_suffix="/v1", expect_rc=0)
add("compaction_fallback_overflow", lambda: resp_server([
    [call("bash", 1, command="head -c 8000 /dev/zero | tr '\\0' 'y'")],
    ("status", 400, {"error": {"message": "maximum context length is 100 tokens"}}), [say("## Goal\nsummary")], [say("finished")]]),
    task="Do the thing.\n" + BIG, url_suffix="/v1", expect_rc=0)
add("compaction_summary_empty", lambda: resp_server([
    [call("bash", 1, command="head -c 8000 /dev/zero | tr '\\0' 'y'")],
    [say(" ")], [say("finished")]]),
    config={"compaction": {"enabled": True, "threshold_tokens": 1500, "keep_recent_tokens": 100}}, task="Do the thing.\n" + BIG,
    url_suffix="/v1", expect_rc=0)

# ---- Chat Completions ------------------------------------------------------------------------------------------------ #
CHATCFG = {"provider": "openai-chat", "api_key_env": None}
add("chat_basic", lambda: FakeChat([{"content": "let me", "tool_calls": [("bash", {"command": "echo hi > hi.txt"})]}, {"content": "done"}]),
    config=CHATCFG, url_suffix="/v1", expect_rc=0)
add("chat_reasoning_tools", lambda: FakeChat([
    {"content": "", "reasoning": "thinking hard", "tool_calls": [("bash", {"command": "echo 1"}), ("bash", {"command": "echo 2"})]},
    {"content": "done"}]), config={**CHATCFG, "model": "deepseek-v4-pro", "api_base_note": "x"}, url_suffix="/v1", expect_rc=0)
add("chat_error_500_retry", lambda: FakeChat([("error", 500, {"error": {"message": "boom"}}), {"content": "ok"}]),
    config={**CHATCFG, **FAST}, url_suffix="/v1", expect_rc=0)
add("chat_error_401", lambda: FakeChat([("error", 401, {"error": {"message": "nope"}})]), config=CHATCFG, url_suffix="/v1", expect_rc=1)
add("chat_context_overflow", lambda: FakeChat([("error", 400, {"error": {"message": "This model's maximum context length is 10 tokens"}})]),
    config=CHATCFG, url_suffix="/v1", expect_rc=0)
add("chat_empty_reply", lambda: FakeChat([{"content": ""}, {"content": "ok"}]), config=CHATCFG, url_suffix="/v1", expect_rc=0)
add("chat_bad_tool_args", lambda: FakeChat([{"content": "", "tool_calls": [("bash", "not an object")]}, {"content": "ok"}]),
    config=CHATCFG, url_suffix="/v1", expect_rc=0)
add("chat_compaction", lambda: FakeChat([
    {"content": "", "tool_calls": [("bash", {"command": "head -c 8000 /dev/zero | tr '\\0' 'y'"})]},
    {"content": "## Goal\nsummary"}, {"content": "finished"}]),
    config={**CHATCFG, "compaction": {"enabled": True, "threshold_tokens": 1500, "keep_recent_tokens": 100}},
    task="Do the thing.\n" + BIG, url_suffix="/v1", expect_rc=0)

# ---- Anthropic ---------------------------------------------------------------------------------------------------------- #
ANTH = {"provider": "anthropic", "api_key_env": "FH_ANTHROPIC_KEY", "model": "claude-opus-5-5"}
AENV = {"FH_ANTHROPIC_KEY": "sk-ant-test"}
add("anth_basic", lambda: FakeAnthropic([[atext("starting"), tool_use("bash", 1, command="echo hi > hi.txt")], [atext("done")]]),
    config=ANTH, env=AENV, expect_rc=0)
add("anth_thinking_tools", lambda: FakeAnthropic([
    [{"type": "thinking", "thinking": "hmm", "signature": "sig1"}, tool_use("bash", 1, command="echo 1"), tool_use("bash", 2, command="echo 2")],
    [atext("done")]]), config=ANTH, env=AENV, expect_rc=0)
add("anth_old_model", lambda: FakeAnthropic([[tool_use("bash", 1, command="echo 1")], [atext("done")]]),
    config={**ANTH, "model": "claude-haiku-4-5"}, env=AENV, expect_rc=0)
add("anth_error_529_retry", lambda: FakeAnthropic([("error", 529, {"type": "error", "error": {"type": "overloaded_error", "message": "busy"}}),
                                                   [atext("ok")]]), config={**ANTH, **FAST}, env=AENV, expect_rc=0)
add("anth_error_401", lambda: FakeAnthropic([("error", 401, {"type": "error", "error": {"type": "authentication_error", "message": "bad"}})]),
    config=ANTH, env=AENV, expect_rc=1)
add("anth_no_key", lambda: FakeAnthropic([]), config={**ANTH, "api_key_env": "FH_NOT_SET"}, expect_rc=1)
add("anth_cut_stream", lambda: FakeAnthropic([("cut", [atext("half")]), [atext("ok")]]), config={**ANTH, **FAST}, env=AENV, expect_rc=0)
add("anth_max_tokens", lambda: FakeAnthropic([([atext("cut off")], "max_tokens"), [atext("rest")]]), config=ANTH, env=AENV, expect_rc=0)
add("anth_refusal", lambda: FakeAnthropic([([atext("no")], "refusal", {"category": "cyber"})]), config=ANTH, env=AENV, expect_rc=0)
add("anth_context_overflow", lambda: FakeAnthropic([("error", 400, {"type": "error", "error": {
    "type": "invalid_request_error", "message": "prompt is too long: 300000 tokens > 200000 maximum"}})]),
    config=ANTH, env=AENV, expect_rc=0)
add("anth_compaction", lambda: FakeAnthropic([
    [tool_use("bash", 1, command="head -c 8000 /dev/zero | tr '\\0' 'y'")],
    [atext("## Goal\nsummary")], [atext("finished")]]),
    config={**ANTH, "compaction": {"enabled": True, "threshold_tokens": 1500, "keep_recent_tokens": 100}},
    env=AENV, task="Do the thing.\n" + BIG, expect_rc=0)
