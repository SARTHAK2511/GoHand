"""switch_api: move a session to another API between turns (/model across Responses and Chat Completions): the
transcript is converted, reasoning is left out, the model is told, and the next call goes to the new API."""
from __future__ import annotations

from diffkit import Session, fakes
from fakes import call, say
from sessions._interactive import dual_server

SESSIONS = []
START = [{"op": "start"}, {"op": "observe"}]
MSG = lambda t: {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": t}]}  # noqa: E731
CHAT = {"provider": "openai-chat"}
KEYS = ["model", "provider", "reasoning_effort", "api_key_env"]


def add(name, resp, chat, drive, doc, config=None, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: dual_server(resp, chat), url_suffix="/v1", config=config or {},
                            drive=drive, doc=doc, **kw))


add("switch_api_resp_to_chat", [[call("bash", 1, command="echo hi > hi.txt")], [say("first done")]], ["chat reply"],
    START + [{"op": "submit", "text": "write hi"}, {"op": "switch_api", "model": "fake-chat", "provider": "openai-chat"},
             {"op": "state", "cfg_keys": KEYS}, {"op": "submit", "text": "and now?"}, {"op": "state", "cfg_keys": KEYS}],
    "Responses to Chat after a tool call: items converted, note queued, api_switch journalled, next call is a chat request")

add("switch_api_chat_to_resp", [[say("from responses")]], ["let me look", "chat done"],
    START + [{"op": "submit", "text": "hello"}, {"op": "switch_api", "model": "fake", "provider": "openai-responses"},
             {"op": "state", "cfg_keys": KEYS}, {"op": "submit", "text": "again"}],
    "Chat to Responses: the converted history goes out in the Responses format", config=CHAT)

add("switch_api_empty_session", [[say("x")]], ["y"],
    START + [{"op": "switch_api", "model": "fake-chat", "provider": "openai-chat"}, {"op": "state", "cfg_keys": KEYS},
             {"op": "submit", "text": "first message"}],
    "switching before anything was said: no note, no journal entry, the first message goes out as chat")

add("switch_api_same_provider", [[say("one")], [say("two")]], [],
    START + [{"op": "submit", "text": "a"},
             {"op": "switch_api", "model": "fake-2", "provider": "openai-responses", "settings": {"reasoning_effort": "high"}},
             {"op": "state", "cfg_keys": KEYS}, {"op": "submit", "text": "b"}],
    "model change on the same API: items untouched, settings merged, the model is told")

add("switch_api_unknown_provider", [[say("one")]], [],
    START + [{"op": "submit", "text": "a"}, {"op": "switch_api", "model": "m", "provider": "bogus"}, {"op": "state", "cfg_keys": KEYS}],
    "an unknown target API: ValueError 'a session cannot move from ... to bogus', the session stays as it was")

add("switch_api_edited_transcript", [[say("one")]], ["chat saw the edit"],
    START + [{"op": "submit", "text": "a"},
             {"op": "edit_transcript", "items": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "edited by hand"}]}]},
             {"op": "switch_api", "model": "fake-chat", "provider": "openai-chat"}, {"op": "state"},
             {"op": "submit", "text": "b"}],
    "an edited transcript.json is adopted first (between turns), then converted")

add("switch_api_with_images", [[call("bash", 1, command="echo x")], [say("seen")]], ["chat"],
    START + [{"op": "submit", "text": "look", "images": [{"type": "input_image", "image_url": "data:image/png;base64,AAAA"}]},
             {"op": "switch_api", "model": "fake-chat", "provider": "openai-chat", "settings": {"api_key_env": None}},
             {"op": "state", "cfg_keys": KEYS}],
    "an inline image in the history survives the conversion to chat parts")

add("switch_api_back_and_forth", [[say("r1")], [say("r2")]], ["c1"],
    START + [{"op": "submit", "text": "one"}, {"op": "switch_api", "model": "fake-chat", "provider": "openai-chat"},
             {"op": "submit", "text": "two"}, {"op": "switch_api", "model": "fake", "provider": "openai-responses"},
             {"op": "submit", "text": "three"}, {"op": "state", "cfg_keys": KEYS}],
    "Responses to Chat and back: two switches, two notes, each next call in the right API")
