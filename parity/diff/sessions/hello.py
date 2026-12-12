"""Trivial session: one bash call, then a final answer (mirrors test_runtime.test_loop_runs_bash_then_finishes)."""
from diffkit import Session, fakes

SESSION = Session(
    name="hello",
    doc="bash echo then finish; Responses API streaming",
    make_server=lambda: fakes.FakeResponses([
        [fakes.say("Let me create the file."), fakes.call("bash", 1, command="echo hello > hello.txt && cat hello.txt && ls")],
        [fakes.say("hello.txt written")],
    ]),
    url_suffix="/v1",
    expect_rc=0,
)
