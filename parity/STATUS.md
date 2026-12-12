# parity status

Written by `make parity` (parity/status.py). Do not edit.

| layer | pass | fail | skip |
|---|---|---|---|
| go test (golden vectors + unit) | 542 | 0 | 0 |
| differential sessions | 374 | 1 | 0 |
| Freehand runtime tests on Go | 68 | 0 | 47 |

## differential sessions

- FAIL ws_steer_connect_refused -> parity/logs/diff/ws_steer_connect_refused/diff.txt

## Freehand runtime tests on Go

47 skipped (in-process tests, see parity/runtime_tests/runtime_target.py)


**RESULT: FAIL**
