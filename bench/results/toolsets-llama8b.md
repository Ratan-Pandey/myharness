# Fewer tools on llama3.1:8b, 22 Dec 2026 (commit ea2f454)

Task: bench/bugfix, 3 runs each. Fewer means search and write_file dropped.

| Toolset | Hidden tests passed | Runs that hit the step limit | Runs that stopped as done |
|---|---|---|---|
| all v2 tools | 0 of 3 | 2 | 1 |
| fewer | 0 of 3 | 1 | 2 |

- No difference in success was seen. Three runs each is a small sample.
- Every run first tried src/inventory.py. The system prompt gave src/app.py as an example path, which is the likely cause.
- All three done runs claimed a fix although every edit had failed. The existing tests pass with the bug, so pytest looked fine.
- One run with all tools tried to edit the tests.
