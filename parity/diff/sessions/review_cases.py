"""Independent-review sessions: behaviours the first loop sessions did not cover (Unicode-aware \\b in Python regexes)."""
from __future__ import annotations

from diffkit import Session
from fakes import call, say
from sessions.loop_cases import resp_server

SESSIONS = []


def add(name, make_server, **kw):
    SESSIONS.append(Session(name=name, make_server=make_server, **kw))


# Python's \b treats CJK/accented letters as word characters; RE2's \b does not. "参数reasoning_effort错误" is not an
# effort error for Python (no boundary), so it falls through to the reasoning-strip repair and the run recovers.
add("rev_effort_cjk_glued", lambda: resp_server([[call("bash", 1, command="echo a")],
                                                 ("raw", 400, '{"error": {"message": "参数reasoning_effort错误"}}'), [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("rev_effort_cjk_spaced", lambda: resp_server([[call("bash", 1, command="echo a")],
                                                  ("raw", 400, '{"error": {"message": "参数 reasoning_effort 错误"}}'), [say("ok")]]),
    url_suffix="/v1", expect_rc=1)

# Path.read_text() translates \r\n and \r in task.md to \n.
add("rev_task_crlf", lambda: resp_server([[say("ok")]]), task="line1\r\nline2\rline3\r\n\r\nend", url_suffix="/v1", expect_rc=0)
# Output above 4 MB is read as head 2,000,000 bytes + marker + tail 2,000,000 bytes; cuts fall inside 3-byte characters.
add("rev_big_output_multibyte", lambda: resp_server([[call("bash", 1, command="yes '€€' | head -c 4500003")], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)

# bash tool argument corner cases: Python's float()/int()/isdigit() accept things strconv does not.
add("rev_timeout_exotic", lambda: resp_server([[
    call("bash", 1, command="echo a", timeout_s="１２"),            # fullwidth digits: isdigit and float() accept them
    call("bash", 2, command="echo b", timeout_s="²"),                 # isdigit() true, float() raises ValueError
    call("bash", 3, command="echo c", timeout_s=float("nan")),       # json accepts NaN
    call("bash", 4, command="echo d", timeout_s=float("inf")),       # int(inf) raises OverflowError (not caught inline)
    call("bash", 5, command="echo e", timeout_s=True),               # bool is an int
    call("bash", 6, command="echo f", timeout_s="  7  "),
    call("bash", 7, command="echo g", timeout_s=2.9),
    call("bash", 8, command="echo h", timeout_s="٣"),
], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("rev_dup_keys_args", lambda: resp_server([[{"type": "function_call", "id": "f", "call_id": "c1", "name": "bash",
                                               "arguments": '{"command": "echo first", "command": "echo second"}'}], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
add("rev_workdir_is_file", lambda: resp_server([[call("bash", 1, command="echo a")], [say("ok")]]),
    config={"workdir": "/dev/null"}, url_suffix="/v1", expect_rc=0)
add("rev_workdir_under_file", lambda: resp_server([[call("bash", 1, command="echo a")], [say("ok")]]),
    config={"workdir": "/dev/null/sub"}, url_suffix="/v1", expect_rc=0)

# Output decoding (bytes.decode("utf-8", "replace")) and re-encoding corner cases.
add("rev_output_bytes", lambda: resp_server([[
    call("bash", 1, command=r"printf 'a\xe2\x82 b\xed\xa0\x80 c\xf4\x90\x80\x80 d\x80\x80 e\xf0\x9f\x98 f\xc0\xaf g\xe2\x80\xa8 h\xc2\x85 i\x00 j\r\n k\x1b[0m\xf8\x88\x80\x80\x80 end'"),
    call("bash", 2, command=r"printf '\xf0\x9f\x98\x80 \xef\xbf\xbe \xef\xbb\xbf bom\n\n\n'"),
    call("bash", 3, command="printf '   \n\t\n'"),
], [say("ok")]]), url_suffix="/v1", expect_rc=0)
add("rev_truncate_middle_unicode", lambda: resp_server([[
    call("bash", 1, command="yes '😀é€x' | head -c 200000"),
], [say("ok")]]), config={"tool_output_max_chars": 1001}, url_suffix="/v1", expect_rc=0)

# A NUL in the command: Popen raises ValueError("embedded null byte"), reported as a tool error.
add("rev_nul_in_command", lambda: resp_server([[call("bash", 1, command="echo a\x00b")], [say("ok")]]),
    url_suffix="/v1", expect_rc=0)
# Environment order of the child follows os.environ (visible to `env` / `printenv`).
add("rev_env_order", lambda: resp_server([[call("bash", 1, command="env | sed 's/=.*//' | grep -v '^_$' | grep -v '^GOHAND_BIN$' | tr '\\n' ' '")], [say("ok")]]),
    env={"ZZ_LAST": "1", "AA_FIRST": "2", "MM_MID": "3"}, url_suffix="/v1", expect_rc=0)

# Config values as the Harbor CLI passes them (--ak key=value arrive as strings): coercions in the loop.
def loop_calls(n):
    return [[call("bash", i, command=f"echo {i}")] for i in range(1, n + 1)] + [[say("done")]]


add("rev_cfg_max_cost_str", lambda: resp_server(loop_calls(6)), config={"max_cost_usd": "0.0045", "pricing_per_token": {
    "input": 1e-6, "cached_input": 1e-7, "output": 1e-5}}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_max_cost_float", lambda: resp_server(loop_calls(6)), config={"max_cost_usd": 0.0089}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_max_turns_str", lambda: resp_server(loop_calls(6)), config={"max_turns": "3"}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_max_turns_float", lambda: resp_server(loop_calls(6)), config={"max_turns": 2.9}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_max_turns_zero", lambda: resp_server(loop_calls(3)), config={"max_turns": 0}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_max_turns_bad", lambda: resp_server(loop_calls(3)), config={"max_turns": "many"}, url_suffix="/v1", expect_rc=1)
add("rev_cfg_timeout_str", lambda: resp_server(loop_calls(1)), config={"bash_timeout_s": "30"}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_timeout_float", lambda: resp_server([[call("bash", 1, command="sleep 3")], [say("ok")]]),
    config={"bash_timeout_s": 1.5}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_output_max_str", lambda: resp_server([[call("bash", 1, command="seq 1 2000")], [say("ok")]]),
    config={"tool_output_max_chars": "300"}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_window_str", lambda: resp_server(loop_calls(2)), config={"context_window": "128000"}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_retries_str", lambda: resp_server([("status", 500, {"error": {"message": "boom"}})] * 4 + [[say("ok")]]),
    config={"request_max_retries": "1", "stream_max_retries": 1}, url_suffix="/v1", expect_rc=1)
add("rev_cfg_retries_big", lambda: resp_server([("status", 500, {"error": {"message": "boom"}}), [say("ok")]]),
    config={"request_max_retries": 1000}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_workdir_rel", lambda: resp_server([[call("bash", 1, command="pwd | sed 's:.*/session:S:'")], [say("ok")]]),
    config={"workdir": "rel//dir/./sub/"}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_status_off", lambda: resp_server(loop_calls(2)), config={"status_line": False}, url_suffix="/v1", expect_rc=0)
add("rev_cfg_status_str", lambda: resp_server(loop_calls(2)), config={"status_line": "no", "context_window": 1000}, url_suffix="/v1", expect_rc=0)

# Malformed tool-call arguments: the JSONDecodeError text is shown to the model ("arguments are not valid JSON (...)").
def _bad_args():
    docs = ['{"command": "echo é 😀\\n", "timeout_s": 5.5e1,\n "x": [1, true, null, {"a": "b\\u00e9"}]}',
            '{"command":\r\n"a\tb"}']
    out = []
    for d in docs:
        for i in range(0, len(d)):
            out.append(d[:i])
        for i in range(0, len(d), 3):
            for g in ('}', ',', '"', '\\', 'x', '\x00', '\n', 'é', '1.', '-', '01', 'nul', 'NaN', '[', "'", '\\u12'):
                out.append(d[:i] + g + d[i:])
    out += ['', ' ', '{} {}', '{"a":1}}', '[1,]', '{"a":1,}', '{,}', '{"a" 1}', '{"a":}', '"\\x"', '"\\u00zz"', '1e', '-', '--1', '.5',
            '+1', '0x10', 'Infinity', '-Infinity', 'tru', '{"a":1}\n\n x', '﻿{}', ' {}', '{"a":1} ', '123456789012345678901234567890',
            '[' * 3000 + ']' * 3000, '"' + 'a' * 50 + '\n"', '{"a":"\\ud83d\\ude00"}',
            '"\\ud83d\\ude00', '"\\ud83d\\ude00"', '"\\u0041', '"\\u004', '"\\ud83d\\u', '"\\ud83d\\ude0', '["\\ud83d\\ude00"]']
    import json as _json

    def runs(a):        # valid JSON that would run bash: skip (timing digits differ between runs)
        try:
            v = _json.loads(a)
        except ValueError:
            return False
        return isinstance(v, dict) and isinstance(v.get("command"), str)
    seen, res = set(), []
    for a in out:
        if a not in seen and not runs(a):
            seen.add(a)
            res.append(a)
    return res


def _bad_args_script():
    calls = [{"type": "function_call", "id": f"f{i}", "call_id": f"c{i}", "name": "bash", "arguments": a}
             for i, a in enumerate(_bad_args(), 1)]
    return [calls, [say("ok")]]


add("rev_bad_json_args", lambda: resp_server(_bad_args_script()), url_suffix="/v1", expect_rc=0)
