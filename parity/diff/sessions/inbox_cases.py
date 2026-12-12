"""Inbox (queue_message / unqueue / take_pending / take_inbox / steered): messages typed while a turn runs are kept
whole, with their images, for the next call; live steering takes text-only ones."""
from __future__ import annotations

from diffkit import Session, fakes
from fakes import call, say

SESSIONS = []
START = [{"op": "start"}, {"op": "observe"}]
IMG = {"type": "input_image", "image_url": "data:image/png;base64,AAAA"}
IMG2 = {"type": "input_image", "image_url": "data:image/png;base64,BBBB"}


def add(name, script, drive, doc, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: fakes.FakeResponses(script), url_suffix="/v1", drive=drive, doc=doc, **kw))


add("inbox_deliver", [[call("bash", 1, command="echo a")], [say("done")]],
    START + [{"op": "queue", "text": "first extra"}, {"op": "queue", "text": "second extra", "images": [IMG]},
             {"op": "state"}, {"op": "submit", "text": "go"}, {"op": "state"}],
    "queued messages join the transcript at the start of the next call, in order, with their image parts")

add("inbox_mid_turn", [[call("bash", 1, command="sleep 1; echo slow")], [say("saw it")]],
    START + [{"op": "queue_after", "ms": 300, "text": "typed while the command ran"}, {"op": "submit", "text": "go"}, {"op": "state"}],
    "a message typed during a tool call is delivered before the next model call, not before the first")

add("inbox_take_inbox", [[say("done")]],
    START + [{"op": "queue", "text": "a"}, {"op": "queue", "text": "b", "images": [IMG]}, {"op": "queue", "text": "c"},
             {"op": "take_inbox"}, {"op": "take_inbox"}, {"op": "submit", "text": "go"}, {"op": "state"}],
    "take_inbox returns the texts (image messages included) and empties the inbox; nothing is left to deliver")

add("inbox_take_pending_limit", [[say("done")]],
    START + [{"op": "queue", "text": "a", "images": [IMG]}, {"op": "queue", "text": "b"}, {"op": "queue", "text": "c", "images": [IMG, IMG2]},
             {"op": "take_pending", "limit": 0}, {"op": "take_pending", "limit": 1}, {"op": "state"},
             {"op": "take_pending", "limit": 5}, {"op": "take_pending"}, {"op": "submit", "text": "go"}],
    "take_pending(limit) takes from the front, keeping images paired; limit 0 takes nothing")

add("inbox_unqueue", [[say("done")]],
    START + [{"op": "queue", "text": "dup"}, {"op": "queue", "text": "keep"}, {"op": "queue", "text": "dup", "images": [IMG]},
             {"op": "unqueue", "text": "dup"}, {"op": "unqueue", "text": "missing"}, {"op": "state"},
             {"op": "unqueue", "text": "dup"}, {"op": "unqueue", "text": "dup"}, {"op": "state"}, {"op": "submit", "text": "go"}],
    "unqueue removes the latest matching message; a missing one returns False")

add("inbox_unqueue_steerable", [[say("done")]],
    START + [{"op": "steer"}, {"op": "queue", "text": "live"}, {"op": "queue", "text": "pic", "images": [IMG]},
             {"op": "unqueue", "text": "live"}, {"op": "unqueue", "text": "pic"}, {"op": "state"},
             {"op": "steer", "on": False}, {"op": "unqueue", "text": "live"}, {"op": "state"}],
    "while a live steering transport runs, a text-only message may already be sent and is not taken back; one with images can be")

add("inbox_steer_live", [[say("done")]],
    START + [{"op": "steer"}, {"op": "queue", "text": "now"}, {"op": "queue", "text": "image first", "images": [IMG]},
             {"op": "queue", "text": "held back"}, {"op": "state"}],
    "queue_message sends text through the live transport, but not once an image message is waiting (no overtaking)")

add("inbox_steered", [[say("done")]],
    START + [{"op": "queue", "text": "x"}, {"op": "queue", "text": "y", "images": [IMG]}, {"op": "queue", "text": "x"},
             {"op": "steered", "texts": ["x", "y", "never queued"]}, {"op": "state"}, {"op": "submit", "text": "go"}],
    "steered(): the messages a running response took in leave the inbox (first text-only match) and are journalled as steered")

add("inbox_cancel_keeps_queue", [[call("bash", 1, command="sleep 5")], [say("done")]],
    START + [{"op": "queue", "text": "later"}, {"op": "cancel_after", "ms": 400}, {"op": "submit", "text": "go"}, {"op": "state"}],
    "a cancelled turn leaves the interrupted note and tool result; the queued message was delivered at its start")
