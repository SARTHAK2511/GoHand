"""The Python runtime with an "interface" that someone types into (see cmd/gohand-drive for the Go twin).

The headless runtime never sets Agent.steerable, so mid-turn steering can only be exercised by something that does,
as Freehand's terminal and web interfaces do. Runs exactly what `python3 src/agent.py` runs (cwd = the session dir),
with `steerable` set and messages sent from a thread as $FH_DRIVE says:

    {"steerable": true, "messages": [{"text": "...", "delay": 0.3}, ...]}

For each message in order: wait until a steerable call is running (`agent._steer`), sleep `delay` seconds, then
agent.queue_message(text).
"""
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.environ["FREEHAND_SESSION"], "src"))
import agent as runtime  # noqa: E402  (the session's own copy of the runtime, as `python3 src/agent.py` loads it)

drive = json.loads(os.environ.get("FH_DRIVE") or "{}")
_init = runtime.Agent.__init__


def _typing(ag) -> None:
    for m in drive.get("messages", []):
        while ag._steer is None:
            time.sleep(0.002)
        time.sleep(float(m.get("delay", 0)))
        ag.queue_message(m["text"])


def init(self, *args, **kwargs):
    _init(self, *args, **kwargs)
    self.steerable = bool(drive.get("steerable"))
    threading.Thread(target=_typing, args=(self,), daemon=True).start()


runtime.Agent.__init__ = init
sys.exit(runtime.main())
