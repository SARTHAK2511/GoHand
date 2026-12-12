"""Copilot provider sessions: a scripted fake bridge process (parity/diff/fake_copilot_bridge.py) stands in for the
official SDK adapter on both sides. No HTTP server is contacted, so the fake server below only supplies a URL."""
from __future__ import annotations

import json
from pathlib import Path

from diffkit import Session, fakes

SESSIONS = []
FAKE = str(Path(__file__).resolve().parents[1] / "fake_copilot_bridge.py")
CFG = {"provider": "copilot", "api_base": None, "model": "gpt-5", "request_max_retries": 1, "stream_max_retries": 1}


def say(text, **extra):
    return {"result": {"output": {"role": "assistant", "content": text}, "model": "gpt-5", "status": "completed",
                       "usage": {"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105}, **extra}}


def bash(call_id, command, text="working"):
    return {"result": {"output": {"role": "assistant", "content": text, "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": "bash", "arguments": json.dumps({"command": command})}}]},
        "model": "gpt-5", "status": "completed", "usage": {"prompt_tokens": 90, "completion_tokens": 9, "total_tokens": 99}}}


def echo(step):
    return {**step, "echo": True}


def add(name, script, config=None, env=None, **kw):
    SESSIONS.append(Session(
        name=name, make_server=lambda: fakes.FakeResponses([]), config={**CFG, **(config or {})},
        env={"FREEHAND_COPILOT_PYTHON": FAKE, "FAKE_COPILOT": json.dumps(script),
             "FAKE_COPILOT_STATE": ".fake_copilot_state.json", **(env or {})}, **kw))


STREAM = [{"event": "response.reasoning_summary_part.added", "data": {}},
          {"event": "response.reasoning_summary_text.delta", "data": {"delta": "thinking it over"}},
          {"event": "response.reasoning_summary_part.done", "data": {}},
          {"event": "response.output_text.delta", "data": {"delta": "wor"}},
          {"event": "response.output_text.delta", "data": {"delta": "king"}}]

add("copilot_success", {"calls": [echo({"events": STREAM, **bash("call_1", "echo hello > hello.txt && cat hello.txt")}),
                                  echo(say("hello.txt written"))]}, expect_rc=0)
add("copilot_effort_and_ignored_events", {"calls": [
    echo({"events": [{"noise": 1}, {"event": "", "data": {}}, {"event": "response.output_text.delta"}], **say("done")})]},
    config={"reasoning_effort": "high"}, expect_rc=0)
add("copilot_bridge_error", {"calls": [{"error": "Copilot ended the request without an assistant response."}]},
    expect_rc=1)
add("copilot_bridge_error_after_call", {"calls": [bash("call_1", "echo a"), {"error": "rate limited", "status": 429},
                                                  say("recovered")]}, expect_rc=0)
add("copilot_unauthorized", {"calls": [{"error": "token rejected", "status": 401}]}, expect_rc=1)
add("copilot_unavailable_nonexistent_python", {"calls": []}, env={"FREEHAND_COPILOT_PYTHON": "/nonexistent/python3"},
    expect_rc=1)
add("copilot_adapter_dies_at_start", {"starts": [{"exit": True}, {"exit": True}, {"exit": True}], "calls": [say("x")]},
    expect_rc=1)
add("copilot_restart_after_exit", {"calls": [{**bash("call_1", "echo one"), "exit": True}, say("two")]}, expect_rc=0)
add("copilot_invalid_json", {"calls": [{"raw": "this is not json\n"}]}, expect_rc=1)
add("copilot_non_object_message", {"calls": [{"raw": "[1, 2]\n"}]}, expect_rc=1)
add("copilot_adapter_stops_midway", {"calls": [{"events": STREAM, "exit": True}, say("later")]}, expect_rc=1)
add("copilot_refusal", {"calls": [{"result": {"output": {}, "usage": {}, "status": "completed", "model": "gpt-5",
                                              "refusal": {"type": "content_filter"}}}, say("ok")]}, expect_rc=0)
add("copilot_incomplete_length", {"calls": [say("cut", status="incomplete",
                                                incomplete_details={"reason": "max_output_tokens"}), say("ok")]},
    expect_rc=0)
# the SDK path refuses custom endpoints and options before any bridge is started
add("copilot_custom_api_base_rejected", {"calls": [say("never")]}, config={"api_base": "https://example.invalid/v1"},
    expect_rc=1)
add("copilot_max_output_tokens_rejected", {"calls": [say("never")]}, config={"max_output_tokens": 100}, expect_rc=1)
add("copilot_gateway_rejected", {"calls": [say("never")]}, config={"gateway": "litellm"}, expect_rc=1)
add("copilot_auth_mode_rejected", {"calls": [say("never")]}, config={"auth": "google"}, expect_rc=1)
add("copilot_request_extra_rejected", {"calls": [say("never")]}, config={"request_extra": {"a": 1}}, expect_rc=1)
add("copilot_bridge_env_scrubbed", {"calls": [echo(say("ok"))]},
    env={"COPILOT_PROVIDER_BASE_URL": "http://x", "COPILOT_API_URL": "http://y", "GITHUB_COPILOT_API_TOKEN": "z"},
    expect_rc=0)
