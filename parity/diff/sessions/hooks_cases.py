"""User hooks (hooks.py): pre_bash blocks a command with the hook's stderr/stdout as the reason, post_bash and
on_session_start/post_turn observe, timeouts and config forms. Attached through the interactive entry point (the
`hooks` op = hooks.attach(agent, session_dir, cwd) in ui.py / control.py)."""
from __future__ import annotations

from diffkit import Session, fakes
from fakes import call, say
from sessions._interactive import user_hooks

SESSIONS = []
START = [{"op": "start"}, {"op": "hooks"}]
LOG = 'cat >> hooks.log; echo ---- >> hooks.log\n'


def add(name, script, drive, doc, hooks_cfg=None, scripts=None, raw_config=None, config=None, **kw):
    SESSIONS.append(Session(name=name, make_server=lambda: fakes.FakeResponses(script), url_suffix="/v1", config=config or {},
                            drive=drive, doc=doc, setup=user_hooks(hooks_cfg, scripts, raw_config), **kw))


add("hooks_pre_block", [[call("bash", 1, command="rm -rf data"), call("bash", 2, command="echo kept > ok.txt")], [say("done")]],
    START + [{"op": "submit", "text": "clean up"}],
    "pre_bash exits non-zero: the command is not run and its stderr is the reason; the next command runs",
    {"pre_bash": [{"command": "sh {pre.sh}"}]},
    {"pre.sh": 'read -r line\ncase "$line" in *"rm -rf"*) echo "rm is not allowed here" >&2; exit 1;; esac\n' + LOG.replace("cat >>", "echo \"$line\" >>").replace("; echo ---- >> hooks.log", "")})

add("hooks_pre_stdout_reason", [[call("bash", 1, command="echo one"), call("bash", 2, command="echo two"), call("bash", 3, command="echo three")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "pre_bash reason from stdout when stderr is empty; no output at all: 'hook exited with status N'; success runs it",
    {"pre_bash": ["sh {pre.sh}"]},
    {"pre.sh": 'read -r line\ncase "$line" in *one*) echo "stdout reason"; exit 2;; *two*) exit 3;; esac\nexit 0\n'})

add("hooks_post_bash", [[call("bash", 1, command="echo first; exit 3"), call("bash", 2, command="echo second")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "post_bash gets command, exit_code and duration; on_session_start fired once from attach",
    {"on_session_start": ["sh {log.sh}"], "post_bash": ["sh {log.sh}"], "pre_bash": ["sh {log.sh}"]},
    {"log.sh": LOG})

add("hooks_timeout", [[call("bash", 1, command="echo never > ran.txt")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "a pre_bash hook that outlives its timeout_s blocks the command: 'hook timed out after 1s'",
    {"pre_bash": [{"command": "sleep 5", "timeout_s": 0.2}]}, {})

add("hooks_config_forms", [[call("bash", 1, command="echo a"), call("bash", 2, command="echo b")], [say("done")]],
    START + [{"op": "post_turn", "payload": {"status": "done", "turns": 2}}, {"op": "submit", "text": "go"}],
    "string, dict, list and bad entries; a failing first hook stops the rest; post_turn event; bad timeout_s falls back",
    {"pre_bash": [{"command": "  sh {first.sh}  ", "timeout_s": "x"}, {"command": ""}, 7, {"command": 5}, "sh {log.sh}"],
     "post_bash": {"command": "sh {log.sh}", "timeout_s": 500},
     "post_turn": "sh {log.sh}", "on_session_start": [{"command": "sh {log.sh}", "timeout_s": True}]},
    {"first.sh": 'cat > first.json\nread x < first.json\ncase "$x" in *echo\\ b*) echo "second blocked" >&2; exit 9;; esac\nexit 0\n',
     "log.sh": LOG})

add("hooks_invalid_settings", [[call("bash", 1, command="echo free")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "config.json that is not JSON: no hooks configured, the command runs",
    raw_config="{not json")

add("hooks_not_object", [[call("bash", 1, command="echo free")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "hooks setting that is not an object: ignored",
    raw_config='{"hooks": ["sh -c false"]}')

add("hooks_unicode_payload", [[call("bash", 1, command="echo 'héllo ✓' > u.txt")], [say("done")]],
    START + [{"op": "submit", "text": "go"}],
    "payload JSON is written with ensure_ascii=False (non-ASCII command reaches the hook as UTF-8)",
    {"pre_bash": ["sh {log.sh}"], "post_bash": ["sh {log.sh}"]}, {"log.sh": LOG})
