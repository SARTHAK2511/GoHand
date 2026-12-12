"""Observer sessions: the display callback (Agent.observe) sees model calls, tools, edits, retries, deliveries and logs,
and a display that raises never stops the agent. Driven through the interactive entry points (drive.py / `gohand
drive`); the recorded events are compared byte for byte (log/drive.json)."""
from __future__ import annotations

import json

from diffkit import Session, fakes
from fakes import call, say
from sessions.loop_cases import resp_server

SESSIONS = []
FAST = {"request_max_retries": 2, "stream_max_retries": 2}
START = [{"op": "start"}, {"op": "observe"}]


def add(name, script, drive, doc, config=None, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: fakes.FakeResponses(script), url_suffix="/v1", config=config or {},
                            drive=drive, doc=doc, **kw))


add("observer_turn", [[say("looking"), call("bash", 1, command="echo hi")], [say("done")]],
    START + [{"op": "submit", "text": "say hi"}, {"op": "state"}],
    "events of one turn: model_call, log, stream, tool_start/tool_end, with a bash call")

add("observer_no_tools", [[say("just text")]],
    START + [{"op": "submit", "text": "hello"}],
    "a turn without tool calls: model_call, stream events, log lines")

add("observer_raises", [[say("a"), call("bash", 1, command="echo x")], [say("b")]],
    [{"op": "start"}, {"op": "observe_raises"}, {"op": "submit", "text": "go"}, {"op": "state"}],
    "an observer that raises on every event: the turn still completes")

add("observer_bad_args", [[call("bash", 1, command=None, timeout_s="x")], [say("ok")]],
    START + [{"op": "submit", "text": "bad timeout"}],
    "tool_start/tool_end for a bash call refused before it ran (timeout_s not a number)")

SESSIONS.append(Session(
    name="observer_retry", make_server=lambda: resp_server([("status", 500, {"error": {"message": "boom"}}), [say("recovered")]]),
    url_suffix="/v1", config=FAST, drive=START + [{"op": "submit", "text": "retry me"}],
    doc="retry event with reason/status/layer/max_retries after an HTTP 500"))

add("observer_off", [[say("quiet")]],
    START + [{"op": "observe", "on": False}, {"op": "submit", "text": "no observer"}],
    "observer removed again before the turn: no events recorded")

add("observer_delivered", [[say("one"), call("bash", 1, command="echo a")], [say("two")]],
    START + [{"op": "queue", "text": "also this"},
             {"op": "queue", "text": "with image", "images": [{"type": "input_image", "image_url": "data:image/png;base64,AAAA"}]},
             {"op": "submit", "text": "first"}, {"op": "state"}],
    "queued messages delivered at the start of the turn: delivered events with text and images")

add("observer_transcript_edit", [[say("after edit")]],
    START + [{"op": "submit", "text": "first"},
             {"op": "edit_transcript", "items": [
                 {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "edited"}]}]},
             {"op": "submit", "text": "second"}],
    "an edited transcript.json adopted between turns emits transcript_edit")

BIG = "x" * 6000
COMPACT = {"compaction": {"enabled": True, "threshold_tokens": 1500, "keep_recent_tokens": 100}}
SESSIONS.append(Session(
    name="observer_empty_reply", make_server=lambda: resp_server([[], [say("fine")]]), url_suffix="/v1",
    drive=START + [{"op": "submit", "text": "say something"}],
    doc="an empty reply is retried: a retry event with layer 'empty', max_retries 2"))
SESSIONS.append(Session(
    name="observer_compaction", make_server=lambda: resp_server([
        [call("bash", 1, command="head -c 8000 /dev/zero | tr '\\0' 'y'")], [say("## Goal\ncheckpoint summary")], [say("finished")]]),
    url_suffix="/v1", config=COMPACT, drive=START + [{"op": "submit", "text": "Do the thing.\n" + BIG}],
    doc="compaction_start and compaction events around a summarisation, and the stream events of the summary call are not shown"))
