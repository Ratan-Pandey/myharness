# completed.md: Everything finished so far

**Project:** MyHarness, an evidence-first coding agent harness (see `PROJECT.md`)
**Owner:** Ratan Pandey
**State as of:** 23 December 2026
**Finished phases:** Planning and research, Phases 0 to 5 (sections B to H).
**GitHub:** github.com/Ratan-Pandey/myharness (private), branch `main`, CI green at `68fd689`
**Local path:** `C:\dev\myharness` (Windows, PowerShell, virtual environment in `.venv`)

---

## A. Planning and research (done)

### Ideas the owner wants in the project
- A coding agent harness (Agent = Model + Harness) at the level of a small Cursor or Codex: execution loop, tools, context and memory, sandbox and guardrails, feedback and verification.
- UI similar to Antigravity, with a model picker; hosted API models and local LLMs.
- Prompt to multi-file project (for example 20 files), then a bug-report loop where the agent fixes its own code.
- Installable skills (for example `front-end-design`, `skill-creator`).
- Strict rules before writing code, including checking for an existing library first.
- Multiple agents that compete and agree on the best plan (made a toggle, off by default).
- A task router: simple tasks (one file, small change) versus complex tasks (whole project) with a plan; slow parts can be offered as Kaggle batch jobs.
- Speed on a laptop without a dedicated GPU.
- Stand-out features approved: proof panel, hardware auto-tuning, failure memory, hybrid mode, undo timeline, benchmark page.
- Goal: a major project that helps with internship applications to large companies.

### Decisions made
| Decision | Reason |
|---|---|
| Google sign-in cannot use Antigravity tokens. Google sign-in is only for identifying users of the owner's own app; usage limits are counted by the owner's own server. | Google's terms bar using Antigravity credentials in third-party software. |
| Debate/multi-agent is an on/off toggle, off by default. Tests decide over votes. | Time and token cost; benefit unproven until measured (RQ6). |
| Local models are for small tasks and testing. Hosted API is the default for whole projects. | Measured CPU speed (section D). |
| Kaggle only as an optional batch-job route, after reading Kaggle's current terms. | Terms and quota uncertainty; session limits. |
| Write the agent loop by hand; no agent framework. | Learning and interview value. |
| Own benchmark with hidden tests; do not headline SWE-bench Verified. | Contamination concerns; laptop limits. |
| Motto: "Pehle bana lo, baad mein accha karenge" (build first, improve later). | V1 is a complete release before V2. |

### Research summary (full list of sources is in `PROJECT.md` section 17)
- SWE-agent: a purpose-built tool interface (capped search, 100-line viewer, lint-checked edits) improved results over a plain shell; failed edits are common and hurt later success.
- mini-swe-agent: a roughly 100-line agent is reported at over 74% on SWE-bench Verified with a strong model; the model matters most.
- Aider: tree-sitter repo map ranked by references; per-model edit formats.
- Anthropic long-running agent pattern: initializer, JSON feature list, progress file, git, one feature at a time.
- OWASP Top 10 for Agentic Applications 2026: least privilege, deny network by default, human approval, untrusted text.
- MCP specification 2026-07-28 is stateless; Python SDK v2 is current.
- Agent Skills open standard (agentskills.io): `SKILL.md`, progressive disclosure.
- SWE-bench Verified has contamination concerns; METR found many passing patches would not be merged.
- Output of this stage: `PROJECT.md` plan v2.

---

## B. Phase 0 (done): setup and baseline

### B1. Tool versions
```
PS C:\Users\ratan\OneDrive\Documents\Projects\AI Harness> git --version
git version 2.56.0.windows.2
PS C:\Users\ratan\OneDrive\Documents\Projects\AI Harness> python --version
Python 3.14.8
```
Result: Git 2.56.0 and Python 3.14.8. Python 3.14 is new; it installed all dependencies fine, so it stays.

### B2. RAM
```
Get-CimInstance Win32_ComputerSystem | Select TotalPhysicalMemory
TotalPhysicalMemory
        16806916096
```
Result: about 15.6 GB, so 16 GB class.

### B3. Installed Ollama models
```
ollama list
NAME           ID              SIZE
llama3.2:3b    a80c4f17acd5    2.0 GB
llama3.1:8b    46e0c10c039e    4.9 GB
```

### B4. First Ollama attempt (failed, fixed)
```
ollama run <a small model> --verbose
The '<' operator is reserved for future use.
```
Cause: the placeholder `<a small model>` was typed literally. Fix: use a real model name.

### B5. Speed: llama3.2:3b
Command: `ollama run llama3.2:3b --verbose`, prompt "Write a Python function that checks if a number is prime."
```
total duration:       4.7875705s
prompt eval count:    37 token(s)
prompt eval rate:     108.23 tokens/s
eval count:           93 token(s)
eval rate:            21.15 tokens/s
```

### B6. Speed: llama3.1:8b
Same prompt.
```
total duration:       28.7777633s
prompt eval count:    22 token(s)
prompt eval rate:     40.77 tokens/s   (only 22 tokens: unreliable)
eval count:           271 token(s)
eval rate:            9.62 tokens/s
```

### B7. CPU and graphics
```
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
13th Gen Intel(R) Core(TM) i7-13620H    10 cores    16 logical processors

Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM
Intel(R) UHD Graphics    2147479552
```
Result: no dedicated GPU. The AdapterRAM figure is not real graphics memory. Ollama runs on the CPU.

### B8. Interpretation
| Model | Generation | Time for about 20,000 tokens (20 files) |
|---|---|---|
| llama3.2:3b | about 21 tokens/s | about 16 min |
| llama3.1:8b | about 9.6 tokens/s | about 35 min |

- Local mode suits small tasks and testing; whole projects should use an API model.
- Prompt reading is also slow on a CPU, so context size is a cost. This is why the plan has a repo map, compaction and a stable prompt.
- Prompt-eval speed for the 8B model still needs a proper measurement with a long prompt (Phase 1).
- Both models are small; tool-calling reliability is unknown until `harness probe` is run.

### B9. Project skeleton and install
Files created in `C:\dev\myharness` (moved out of OneDrive to avoid sync problems with `.git` and `.venv`): `pyproject.toml`, `src/harness/__init__.py`, `src/harness/cli.py`, `tests/test_cli.py`. Virtual environment: `python -m venv .venv`, then `.venv\Scripts\Activate.ps1`.

```
pip install -e ".[dev]"
...
Successfully installed ... myharness-0.0.1 ... pytest-9.2.0 ... ruff-0.17.8 ... typer-0.29.5 ...
harness hello
MyHarness is alive.
pytest
platform win32 -- Python 3.14.8, pytest-9.2.0
collected 1 item
tests\test_cli.py .                                [100%]
1 passed in 0.16s
ruff check .
All checks passed!
```

### B10. Git and GitHub
```
git add .
git commit -m "Phase 0: project skeleton, CLI, tests, CI, hardware notes"
[master (root-commit) becd79b] ... 7 files changed
```
Problem found: the CI file was committed as `docs/.github/workflows/ci.yml`. GitHub only reads `.github` at the repository root. Fix:
```
New-Item -ItemType Directory -Force .github\workflows
git mv docs/.github/workflows/ci.yml .github/workflows/ci.yml
Remove-Item docs\.github -Recurse -Force
git branch -M main
git add .
git commit -m "Move CI workflow to repository root"
[main b9ac6e3] Move CI workflow to repository root
git status
nothing to commit, working tree clean
```
Then, on GitHub: a new empty private repository named `myharness` (no README, `.gitignore` or license added).
```
git remote add origin https://github.com/Ratan-Pandey/myharness.git
git push -u origin main
 * [new branch]      main -> main
branch 'main' set up to track 'origin/main'.
git log --oneline
b9ac6e3 (HEAD -> main, origin/main) Move CI workflow to repository root
becd79b Phase 0: project skeleton, CLI, tests, CI, hardware notes
```
Result: GitHub Actions CI showed a **green tick** (Python 3.12 and 3.14 matrix: `pip install -e ".[dev]"`, `ruff check .`, `pytest`).

### B11. Repository contents at commit `b9ac6e3`
```
.gitignore  .github/workflows/ci.yml  docs/hardware.md  pyproject.toml
src/harness/__init__.py  src/harness/cli.py  tests/test_cli.py
```

### B12. Phase 0 done-criteria check
| Criterion | Status |
|---|---|
| CI green | Done |
| Hardware report and tokens per second in `docs/hardware.md` | Done |
| `harness hello` works | Done |
| Code on GitHub | Done |

### B13. Progress Log entry
| Date | Phase | What was done | Proof | Next |
|---|---|---|---|---|
| 20 Dec 2026 | 0 | Skeleton, CLI, pytest, ruff, CI, hardware notes; 3B about 21 tokens/s, 8B about 9.6 tokens/s on CPU | Commit `b9ac6e3`, green CI run | Phase 1: model gateway |

### B14. Lessons
- Do not type placeholders such as `<model>` into PowerShell.
- `.github` must be at the repository root.
- Keep projects out of OneDrive.
- Check that `git status` is clean before moving on.

---

## C. Phase 1, part 1 (done): Ollama adapter and probe verified

Files added: `src/harness/gateway/base.py`, `ollama.py`, `__init__.py`, `tests/test_ollama.py`, `probe` command in `cli.py`, `httpx` dependency.

```
pip install -e ".[dev]"     -> Successfully installed anyio-4.16.0 ... httpx-0.29.0 ... myharness-0.0.1
pytest                      -> collected 2 items ... 2 passed in 0.33s
ruff check .                -> All checks passed!
harness probe --model llama3.2:3b
  tool call made: True
  call: add {'a': 17, 'b': 25}
  seconds: 7.9, tokens out: 22
harness probe --model llama3.1:8b
  tool call made: True
  call: add {'a': 17, 'b': 25}
  seconds: 15.2, tokens out: 22
```
Result: both local models make a correct tool call, so no fallback parser is needed for these two models (it is still needed for other models). The seconds figure includes model loading and prompt reading, so it is not a pure speed measure.

### Progress Log entry
| Date | Phase | What was done | Proof | Next |
|---|---|---|---|---|
| 20 Dec 2026 | 1 (part 1) | `ModelClient` interface, `FakeClient`, Ollama adapter, `probe`; both local models make correct tool calls | pytest 2 passed, ruff clean, probe output above | Hosted-API adapter (code given), `ModelProfile`, fallback parser |

---

## D. Phase 1 finished (20 to 21 Dec 2026)

Added: `ModelProfile` (`profiles.py`, saved to `.harness/profiles.json`), upgraded `probe` (warm-up, tool-call test, 1,200-token prompt for prompt-reading speed, generation speed), `factory.py`, `max_tokens`, hosted adapter `openai_compat.py` (retries on 429/5xx, key from an environment variable), readable API errors (`ModelAPIError`).

Measured on the owner's laptop (CPU only):
| Model | Tool calling | Generation | Prompt reading |
|---|---|---|---|
| llama3.2:3b (Ollama) | works | 23.2 tokens/s | 113 tokens/s (1,232-token prompt) |
| llama3.1:8b (Ollama) | works | 10.3 tokens/s | 45.1 tokens/s (1,217-token prompt) |
| Groq openai/gpt-oss-20b | works after the fixes below | about 184 tokens/s | not reported by the API |
| Groq qwen/qwen3.8-27b | fails the probe (writes calls as XML-like text) | about 373 tokens/s | not reported |
| Gemini gemini-3.8-flash | works but slow (46.5 s for a tiny prompt) | n/a | n/a |

Provider facts learned: Groq model names need the prefix (`qwen/qwen3.8-27b`, `openai/gpt-oss-20b`); Gemini model ids from the list must drop the `models/` prefix; `gemini-2.5-*` gave 404 for this key; the Gemini TTS model gives 400 (not a chat model). Endpoints that worked: Groq `https://api.groq.com/openai/v1`, Gemini `https://generativelanguage.googleapis.com/v1beta/openai/`.

Problems found and fixed:
- Groq `gpt-oss` returned `400 tool_use_failed: "Tool choice is none, but model called a tool"`. Fixes: send `tool_choice: "auto"` explicitly (this alone fixed it; the probe showed no "recovered" note) and, as a safety net, recover a valid tool call from the error's `failed_generation` text.
- Errors from model servers now print as one `ERROR:` line instead of a traceback.

## E. Phase 2 finished (21 Dec 2026)

Added: `events/log.py` (JSONL event log), `tools/registry.py` (tools, argument validation with helpful errors), `tools/basic.py` (`read_file`, `write_file`, `run_command` with workspace path guard, timeout, trimmed output, exact `\n` newlines), `loop/agent.py` (agent loop with step and token limits, approval for commands, text tool-call fallback, completion gate), `gateway/toolcall_fallback.py` (parses tool calls written as JSON or as Qwen XML-style text), CLI commands `harness agent` and `harness report`.

Problems found and fixed during Phase 2:
- Run 1 on llama3.1:8b: wrong argument name (`cmd` for `command`), then wrote the tool call as text, so the run ended early. Fixes: argument validation with a message listing the expected names; text tool-call parser; stronger system prompt; malformed calls never ask the user for approval.
- A calculator task with no stated interface produced a broken `calc.py` on the 8B model (required 3 arguments but read a 4th) and the agent still said "done". Fix: completion gate (see finding 2 below).
- `write_file` wrote Windows line endings; now exact `\n`.
- Template placeholders (`MODEL_ID`, `KEY_NAME`) were run literally twice. Always replace them.

### Calculator comparison v1 (task in `bench/calc/prompt.txt`, checker `bench/calc/check.py`)
All five runs scored 5/5 on the checker.
| Run | Model | Score | Steps | Tokens in | Tokens out | Model s | Nudges |
|---|---|---|---|---|---|---|---|
| gptoss20b-1 | openai/gpt-oss-20b | 5/5 | 6 | 4866 | 1371 | 5.3 | 2 |
| gptoss20b-2 | openai/gpt-oss-20b | 5/5 | 3 | 1951 | 604 | 2.3 | 0 |
| gptoss120b | openai/gpt-oss-120b | 5/5 | 3 | 2005 | 547 | 2.3 | 0 |
| qwen27b | qwen/qwen3.8-27b | 5/5 | 6 | 6548 | 715 | 6.0 | 1 |
| llama8b | llama3.1:8b (local) | 5/5 | 2 | 1046 | 239 | 54.4 | 0 |

Findings:
1. The task is too easy to tell models apart. A precise prompt (usage and operators stated) let even the local 8B model pass; the earlier failure came from an ambiguous prompt. Prompt precision mattered more than model size.
2. The completion gate had false positives: when a program correctly prints "Error: division by zero" (exit code 0), the word "error" triggered a nudge. This cost about 2,500 to 4,500 extra tokens per run (gptoss20b-1 used 2.5 times the tokens of gptoss20b-2) but did not change the outcome. The gate now has a `--no-gate` switch so it can be measured as an ablation.
3. Local 8B model time was 54.4 s versus 2 to 6 s on Groq (about 10 to 20 times slower), with about 3 to 6 times fewer tokens.
4. Same model, same task, different runs (20b-1 versus 20b-2): 6 steps versus 3 steps. Results vary from run to run, so benchmarks need repeats.

### Commits so far (main)
`b9ac6e3` Phase 0 done; `171ac55` Phase 1 profile and probe; `5b07158`, `2364be9`, `4accca9` Phase 2; `cccb59a` tool_choice fix and clean errors; `bf3d7b1` calculator benchmark and report.

---

## F. Phase 3 finished (21 to 22 Dec 2026)

Added: `bench/bugfix/` (8-file seed project with a planted discount bug, hidden tests, `prepare.py`, `check.py`, `run_all.ps1`), `src/harness/tools/files.py` (`list_files`, `search` capped at 50, `view_file` with a 100-line window, `edit_file` with exact single match, syntax check on Python writes and edits), switches `--tools basic|v2`, `--no-lint`, `--no-gate`, rate-limit waiting that follows the server's hint, retry after a malformed tool call, a reminder when a model shows code but changes no file. 62 tests pass. Commit `66c8132`.

Problem met and fixed: PowerShell split a prompt containing double quotes (`"python -m pytest"`), so no run started. Prompt files must not contain double quotes.

### First baseline (basic tools, before the reliability fixes; not a fair comparison)
gpt-oss-20b 2/3 (malformed tool call crashed the run); gpt-oss-20b no-gate 1/3 (broke pricing.py, rate limit); gpt-oss-120b 1/3 (wrote diff markers into pricing.py, rate limit); qwen3.8-27b 3/3; llama3.1:8b 2/3 (described the fix, never applied it).

### Comparison after the fixes (one run per cell, so not conclusive)
| Model | Basic tools: score, steps, tokens (in+out) | v2 tools: score, steps, tokens (in+out) |
|---|---|---|
| openai/gpt-oss-20b | 3/3, 9, 8,802 | 3/3, 7, 5,993 |
| openai/gpt-oss-120b | 3/3, 10, 11,858 | 3/3, 9, 9,908 |
| qwen/qwen3.8-27b | 3/3, 6, 10,225 | 3/3, 7, 16,739 |
| llama3.1:8b | 2/3, step limit, 10,901 | 2/3, step limit, 19,228 |

Findings:
1. All three Groq models fixed the bug with both toolsets, so this task is also too easy to show whether v2 tools are better. Tokens went down for both gpt-oss models and up for qwen (it read every file).
2. Rate-limit waiting worked (waits of 12 to 22 s, runs completed).
3. llama3.1:8b fails with both toolsets. With v2 it prefixed paths with `workspace/` (copied from the wording of the system prompt), sent wrong argument names, made several invalid calls at once and repeated the same failing edit until the step limit. It never opened `inventory/pricing.py` in the v2 run. 19 tool errors in the v2 run against 6 with basic tools.
4. gpt-oss models send extra arguments that feel natural (`path`, `depth`, `line_start`) and recover after the error.
5. `edit_file` was used correctly by all Groq models.

---

## G. Phase 3 carry-overs and Phase 4 (22 to 23 Dec 2026)

### Carry-overs (commits `ea2f454`, `cb3c419`)
- Invented `workspace/` path prefix is stripped; `list_files` and `search` take an optional `path`; the same failing call stops the run at the third time (`--max-repeats`); `--drop` removes tools.
- Missing-path errors suggest real files (`--no-hints`); the agent is reminded if it finishes after only failed edits.
- llama3.1:8b fewer-tools test: 0 of 3 hidden-test passes with all tools and with fewer (`bench/results/toolsets-llama8b.md`). All six runs first tried a `src/` path, copied from an example in the system prompt, since removed. The effect of the fix on the 8B model is not measured.
- `myharness.zip` is in two old commits; no API keys were found in the copy checked, so history was left as is.

### Phase 4
| Milestone | Commit | What it added |
|---|---|---|
| 4.1 Policy | `8ed5b6e` | `rules.yaml` (deny beats ask beats allow), workspace guard, test protection, API keys removed from command environment |
| 4.2 Approval | `0cfb2eb` | Exact diff before approval, `--ask-writes`, refusal if the file changed while waiting, CRLF kept |
| 4.3 Undo | `af23676` | Shadow git outside the project, checkpoint before every write and command, `harness checkpoints`, `harness undo` |
| 4.4 Secrets and tests | `d10824e` | Output redaction, process-tree kill, output limit, security tests, `docs/threat-model.md` |
| 4.5 Sandbox | `a8b4d40` | Docker sandbox on by default (`--sandbox host` to opt out), `docker/Dockerfile` |

Proof on the owner's laptop at `a8b4d40`: 147 passed, 1 skipped (symlink test, Windows does not allow creating one); ruff clean; the five real-container tests passed.

Setup: Windows 26H2, WSL 3.0.5 (memory capped at 4 GB in `.wslconfig`), Docker 29.10.2. Image: `docker build -t myharness-sandbox docker`.

### Lessons
- An example path in a system prompt was copied by the 8B model as if it were real.
- `on` is read as a boolean by YAML, so the rule key is `risks`.
- A passing test run is not proof of a fix: three 8B runs claimed success with no file changed. This is the case for Phase 5.

### Limits (details in `docs/threat-model.md`)
- Security cases 1 to 7 and 10 to 12 have tests, several of them partial defences. Cases 8 (MCP) and 9 (skills) wait for those features.
- Checkpoints do not save ignored files or secret files.
- Inside the container a command can still change anything in the project folder.

---

## H. Phase 5: verification and feedback (23 Dec 2026)

Phase 4 was closed with a real sandbox run (gpt-oss-20b, 3/3, 9 steps) and the tag `phase-4`.

| Milestone | Commit | What it added |
|---|---|---|
| 5.1 Verification | `c01de52` | The harness runs lint and tests itself, up to 3 retries (`--max-fixes`), proof records in `.harness/proofs`, `--check` smoke command, extra read-tool arguments ignored, no bytecode from commands |
| 5.2 Test protection | `a7c2dd8` | Baseline test run, edited or deleted or skipped tests flagged, verdict `tests_changed`, `--allow-test-changes` |
| 5.3 Reviewer | `6ad754b` | `--review`: second call sees only task, diff and check results; it can fail a change, never pass failed checks |
| Fix | `68fd689` | An empty reply is no longer accepted as done without asking once |

Verdicts: `checks_passed`, `checks_failed`, `review_failed`, `tests_changed`, `unverified` (no tests or no change).

Proof at `68fd689`: 168 passed, 1 skipped on Windows; ruff clean; CI green. Real run with `--review` (gpt-oss-20b): 8 steps, reviewer pass, `checks_passed`, hidden checker 3/3.

### What real runs showed
- One run made no edit and ended with an empty reply. All visible tests passed, and the verdict was correctly `unverified`.
- The reviewer has not yet rejected a change from a real model, so its value is not measured.

### Limits
- `checks_passed` does not prove the task is done: the tests may not cover it.
- Test protection flags changes, it does not revert them. Source code that detects pytest would not be caught.
- The reviewer reads the diff, so text in it could try to steer the review.
