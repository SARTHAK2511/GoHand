"""Helpers for the interactive (drive) sessions: user hooks under $FREEHAND_HOME and a server for two APIs."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from fake_providers import _Server
from fakes import send_json, send_sse, stream_events


def user_hooks(hooks_cfg, scripts=None, raw_config=None):
    """setup(h, work) that writes $FREEHAND_HOME/config.json with {"hooks": hooks_cfg} (or raw_config text verbatim)
    and the hook scripts (name -> body) under <side root>/hooks/. In hooks_cfg, "{name}" becomes the script's path."""
    def setup(h: Path, work: Path) -> None:
        home = h.parent / "freehand-home"
        home.mkdir(parents=True, exist_ok=True)
        hd = h.parent / "hooks"
        hd.mkdir(exist_ok=True)
        for name, body in (scripts or {}).items():
            p = hd / name
            p.write_text(body)
            p.chmod(p.stat().st_mode | stat.S_IXUSR)

        def sub(v):
            if isinstance(v, str):
                for name in (scripts or {}):
                    v = v.replace("{" + name + "}", str(hd / name))
                return v
            if isinstance(v, list):
                return [sub(x) for x in v]
            if isinstance(v, dict):
                return {k: sub(x) for k, x in v.items()}
            return v
        if raw_config is not None:
            (home / "config.json").write_text(raw_config)
        else:
            (home / "config.json").write_text(json.dumps({"hooks": sub(hooks_cfg)}))
    return setup


def dual_server(resp_script, chat_script=(), anth_script=()):
    """One fake service for the Responses API (<base>/responses), Chat Completions (<base>/chat/completions) and the
    Anthropic Messages API (<base>/messages). Responses entries: a list of output items; chat entries: a string (the
    reply); Messages entries: a string (the reply) or a tool command (("bash", "echo hi"))."""
    from sessions.anth_edge import end, sse, start, text_block, tool_block
    counts = {"resp": 0, "chat": 0, "anth": 0}

    def respond(handler, k, body):
        if "/messages" in handler.path:
            i = counts["anth"]
            counts["anth"] += 1
            r = anth_script[i] if i < len(anth_script) else "script exhausted"
            if isinstance(r, tuple):
                blocks = tool_block(0, json.dumps({"command": r[1]}), tid=f"toolu_{i}")
                stop = "tool_use"
            else:
                blocks, stop = text_block(0, r), "end_turn"
            data = sse([start(), *blocks, *end(stop)])
            handler.protocol_version = "HTTP/1.1"
            handler.send_response(200)
            handler.send_header("Content-Type", "text/event-stream")
            handler.send_header("Content-Length", str(len(data)))
            handler.end_headers()
            handler.wfile.write(data)
            handler.wfile.flush()
            handler.close_connection = True
            return
        if handler.path.endswith("/chat/completions"):
            i = counts["chat"]
            counts["chat"] += 1
            text = chat_script[i] if i < len(chat_script) else "script exhausted"
            u = {"prompt_tokens": 1000 + i, "completion_tokens": 30}
            chunks = [{"choices": [{"index": 0, "delta": {"role": "assistant", "content": text}}]},
                      {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                      {"choices": [], "usage": u, "model": body["model"]}]
            handler.send_response(200)
            handler.send_header("Content-Type", "text/event-stream")
            handler.end_headers()
            for c in chunks:
                handler.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
            handler.wfile.write(b"data: [DONE]\n\n")
            handler.wfile.flush()
            return
        i = counts["resp"]
        counts["resp"] += 1
        output = list(resp_script[i]) if i < len(resp_script) else [{"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": "script exhausted"}]}]
        resp = {"id": f"resp{i}", "status": "completed", "model": "fake", "output": output,
                "usage": {"input_tokens": 1000 + i, "input_tokens_details": {"cached_tokens": 900},
                          "output_tokens": 50, "output_tokens_details": {"reasoning_tokens": 20}}}
        if body.get("stream"):
            send_sse(handler, stream_events(resp))
        else:
            send_json(handler, 200, resp)
    return _Server(respond)
