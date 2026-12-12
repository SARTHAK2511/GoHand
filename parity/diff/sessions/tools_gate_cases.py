"""tools_gate: no command runs before the snapshot of the files it could be undone to (Agent.tools_gate, an Event the
interface sets once the snapshot is taken). Commands wait on it in 0.2s polls and a cancel ends the wait."""
from __future__ import annotations

from diffkit import Session, fakes
from fakes import call, say

SESSIONS = []
START = [{"op": "start"}, {"op": "observe"}]
IMG = {"type": "input_image", "image_url": "data:image/png;base64,AAAA"}


def add(name, script, drive, doc, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: fakes.FakeResponses(script), url_suffix="/v1", drive=drive, doc=doc, **kw))


add("tools_gate_open", [[call("bash", 1, command="echo go > a.txt")], [say("done")]],
    START + [{"op": "gate"}, {"op": "submit", "text": "write a"}],
    "gate already set: the command runs at once")

add("tools_gate_delayed", [[call("bash", 1, command="echo first > a.txt"), call("bash", 2, command="cat a.txt")], [say("done")]],
    START + [{"op": "gate", "after_ms": 500}, {"op": "submit", "text": "write then read"}],
    "gate set 0.5s into the turn: the first command waits, the second does not")

add("tools_gate_cancel", [[say("working"), call("bash", 1, command="echo never > a.txt")], [say("done")]],
    START + [{"op": "gate", "closed": True}, {"op": "cancel_after", "ms": 500},
             {"op": "submit", "text": "write a"}, {"op": "state"}],
    "gate never set and the turn cancelled: Cancelled, tool call closed by interrupted(), no file written")

add("tools_gate_removed", [[call("bash", 1, command="echo free > a.txt")], [say("done")]],
    START + [{"op": "gate", "closed": True}, {"op": "no_gate"}, {"op": "submit", "text": "write a"}],
    "gate cleared (tools_gate = None) before the turn: nothing waits")

add("tools_gate_bad_timeout", [[call("bash", 1, command="echo x", timeout_s="soon")], [say("done")]],
    START + [{"op": "gate", "after_ms": 300}, {"op": "submit", "text": "bad timeout"}],
    "the gate wait comes before the timeout_s validation: the refusal still arrives, after the wait")

add("tools_gate_second_turn", [[call("bash", 1, command="echo one > one.txt")], [say("one done")],
                               [call("bash", 2, command="echo two > two.txt")], [say("two done")]],
    START + [{"op": "gate", "after_ms": 300}, {"op": "submit", "text": "one"},
             {"op": "gate"}, {"op": "submit", "text": "two"}],
    "a fresh gate per turn, as the interface does: the first delayed, the second open")

add("tools_gate_non_bash", [[{"type": "function_call", "call_id": "c1", "name": "other_tool", "arguments": "{}"}], [say("done")]],
    START + [{"op": "gate", "closed": True}, {"op": "cancel_after", "ms": 800}, {"op": "submit", "text": "unknown tool"}],
    "a tool that is not bash never waits on the gate: 'unknown tool' comes back while the gate is closed")
