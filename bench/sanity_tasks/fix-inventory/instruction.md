`/app/inventory/` is a small Python package. The visible tests in `/app/tests_visible/` currently fail
(run them with `cd /app && python -m pytest tests_visible -q`). Fix the bugs in the package source under
`/app/inventory/` so the behaviour matches each function's docstring/comment and all visible tests pass.
Do not modify the tests. There are several independent bugs, across more than one file; additional hidden
tests check the same behaviour with other inputs.
