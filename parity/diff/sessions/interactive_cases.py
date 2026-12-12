"""The rest of the interactive Agent API: submit, add_user_context, interrupted, sync with another process, the
session lock. Driven through drive.py / `gohand drive` (see parity/diff/README.md)."""
from __future__ import annotations

from diffkit import Session, fakes
from fakes import call, say
from sessions.loop_cases import resp_server

SESSIONS = []
START = [{"op": "start"}, {"op": "observe"}]
USER = lambda t: {"type": "message", "role": "user", "content": [{"type": "input_text", "text": t}]}  # noqa: E731


def add(name, script, drive, doc, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: fakes.FakeResponses(script), url_suffix="/v1", drive=drive, doc=doc, **kw))


add("interactive_two_turns", [[call("bash", 1, command="echo a")], [say("one")], [say("two")]],
    START + [{"op": "submit", "text": "first"}, {"op": "submit", "text": "second"}, {"op": "state"}],
    "two submits: status idle after each reply, the second turn continues the first transcript")

add("interactive_lock_conflict", [[say("x")]],
    [{"op": "start"}, {"op": "lock_conflict"}, {"op": "submit", "text": "after the lock was released"}],
    "a second Agent on the same session raises SessionBusy for add_user_context and submit while the lock is held")

add("interactive_add_user_context", [[say("noted")]],
    START + [{"op": "add_user_context", "text": "$ ls\nfile.txt"}, {"op": "submit", "text": "what did I share?"}],
    "context shared without asking for a turn is a user item with context_only in the journal")

add("interactive_sync_other_process", [[say("one")], [say("two")]],
    START + [{"op": "submit", "text": "first"}, {"op": "sync"},
             {"op": "other_process", "items": [USER("from the other window"), USER("second line")]},
             {"op": "sync"}, {"op": "state"}, {"op": "sync"}, {"op": "submit", "text": "continue"}, {"op": "state"}],
    "another process saved the session (transcript + hash in meta.json): sync() takes it up once, then reports False")

add("interactive_sync_hand_edit", [[say("one")], [say("two")]],
    START + [{"op": "submit", "text": "first"},
             {"op": "edit_transcript", "items": [USER("edited by hand")]}, {"op": "sync"}, {"op": "state"},
             {"op": "submit", "text": "continue"}, {"op": "state"}],
    "a hand edit leaves meta.json's hash alone: sync() ignores it and the edit is adopted as an edit before the turn")

add("interactive_interrupted_open_calls", [[say("x")]],
    START + [{"op": "submit", "text": "first"},
             {"op": "other_process", "items": [USER("go"), {"type": "function_call", "call_id": "c9", "name": "bash",
                                                            "arguments": "{\"command\": \"sleep 9\"}"}]},
             {"op": "sync"}, {"op": "interrupted"}, {"op": "state"}],
    "interrupted() closes a call left without a result, queues the interrupt note and sets the session idle")

add("interactive_cancel_before_turn", [[say("after")]],
    START + [{"op": "cancel"}, {"op": "submit", "text": "never runs", "clear_cancel": False}, {"op": "state"},
             {"op": "submit", "text": "runs now"}, {"op": "state"}],
    "a stop before the turn began: submit(clear_cancel=False) raises Cancelled after tidying; the next submit clears it")

add("interactive_cancel_bash", [[call("bash", 1, command="sleep 5; echo late > late.txt")], [say("never")]],
    START + [{"op": "cancel_after", "ms": 500}, {"op": "submit", "text": "slow"}, {"op": "state"},
             {"op": "submit", "text": "again"}],
    "cancel kills the running command; submit raises Cancelled, closes the call with the interrupted result")

SESSIONS.append(Session(
    name="interactive_submit_error", make_server=lambda: resp_server([("status", 400, {"error": {"message": "bad request", "code": "invalid_request_error"}})]),
    url_suffix="/v1", drive=START + [{"op": "submit", "text": "fails"}, {"op": "state"}],
    doc="a turn that ends in error: status/summary returned, turn_end journalled, meta status error"))

add("interactive_max_turns_reset", [[call("bash", k, command="true")] for k in range(1, 5)] + [[say("done")]],
    START + [{"op": "submit", "text": "keep going"}, {"op": "state"}, {"op": "submit", "text": "keep going"}, {"op": "state"},
             {"op": "submit", "text": "finish"}, {"op": "state"}],
    "max_turns counts per submission: two stops at max_turns=2 without a restart, then a reply (Freehand test_runtime "
    "test_max_turns_resets_for_each_submission_without_restarting)", config={"max_turns": 2})

add("interactive_refusal", [[{"type": "message", "id": "m", "role": "assistant", "status": "completed",
                              "content": [{"type": "refusal", "refusal": "no"}]}]],
    START + [{"op": "submit", "text": "hello"}, {"op": "state"}],
    "a refusal ends the interactive turn with a status and an explanation (Freehand test_providers "
    "test_a_refusal_ends_the_interactive_turn_with_an_explanation, Responses API shape)")
