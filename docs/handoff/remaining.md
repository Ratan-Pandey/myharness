# remaining.md: Everything still to do

**State as of:** 23 December 2026
**Done:** planning and research, Phases 0 to 5. **Next:** Phase 6 (see `ongoing.md`).
**Detail for every phase** (study list, design rules, schemas, benchmark, security tests) is in `PROJECT.md`; this file is the checklist.
Effort sizes (my estimates): S about 2 to 3 sessions, M 4 to 6, L 8 to 12; a session is about 2 to 3 hours.

---

## Phase 1: model gateway (DONE 21 Dec 2026)
- [x] Ollama adapter, interface and `harness probe` confirmed on the owner's machine (20 Dec 2026)
- [x] Hosted-provider adapter: **code written and passing 6 tests in the assistant's sandbox (`openai_compat.py`, `ask` command); not yet run on the owner's machine or against a real provider**
- [x] `ModelProfile` (native tools, edit format, context window, max output, temperature, measured speed)
- [x] Capability probe that fills the profile; measure prompt-reading speed with a long prompt
- [x] Fallback tool-call parser (JSON or XML in plain text) for models that fail the probe
- [x] Retries, rate-limit handling, token and cost counters
- [x] Tests with fake or mocked models
- **Done when:** the same tool-call prompt works on both backends (or the fallback handles it); the probe prints a profile; tests pass; CI green

## V1: working agent

### Phase 2: walking skeleton (DONE 21 Dec 2026)
- [x] The agent loop (build context, call model, parse, run tool, record, repeat)
- [x] Three crude tools: `read_file`, `write_file`, `run_command` (throwaway folders only; no policy yet)
- [x] JSONL event log; CLI chat
- **Done when:** "make a Python calculator CLI and run it" works end to end on one model and the log shows each step; record a 60-second screen capture

### Phase 3: proper tools (DONE 22 Dec 2026)
- [x] FIRST: bug-fix benchmark task (`bench/bugfix`) and a baseline with the crude tools (see `ongoing.md`)
- [x] `search` (ripgrep, at most 50 matches), `view` (about 100-line window), `edit` (syntax-checked, rejects bad edits with a clear message), `run` (timeout, trimmed output)
- [x] Edit formats: whole file, search/replace (default), optional unified diff
- [x] Config switch for every rule (needed for ablations)
- **Done when:** a planted bug in a 10-file project is found and fixed; every rule can be switched off; tool tests pass

### Phase 4: policy, sandbox and undo (DONE 23 Dec 2026)
- [x] Policy engine and `rules.yaml` (allow, ask, deny); approval screen (CLI first)
- [x] Workspace guard; Docker runner (no network, non-root, limits); shadow-git checkpoints and undo; secret scanner
- [x] Security test suite (12 cases in `PROJECT.md` section 10); `docs/threat-model.md`
- **Done when:** all security tests pass; undo restores any checkpoint

### Phase 5: verification and feedback (DONE 23 Dec 2026)
- [x] Verifier pipeline (lint, tests, build or smoke run); test protection; fresh-context reviewer; proof records; retry limit
- **Done when:** the agent fixes a planted bug; editing a test is flagged; every "done" has a proof record

### Phase 6: context and memory (M)
- [ ] Repo map (tree-sitter, ranked, token budget); compaction; project notes; regression-test failure memory; `progress.md`
- **Done when:** a task in a 30-file project succeeds without sending whole files; a 60-step run stays on task

### Phase 7: benchmark v1 and baseline (M)
- [ ] Task format (`prompt.md`, `seed/`, `hidden_tests/`, `checks.yaml`, `meta.yaml`); runner (fresh workspace and container per task); report generator
- [ ] 40 tasks (tiers T1 to T4); baseline for each model, 3 runs each
- **Done when:** one command reproduces the results table; baseline committed to `bench/results/`

### Phase 8: web UI v1 (L)
- [ ] FastAPI and WebSocket backend; React and Monaco front end: chat, file tree, editor, diff and approve, event timeline, model picker, token meter
- **Done when:** a full task (create, test, fix) works from the browser; approvals show the real command or diff

### V1 release gate
- [ ] Tag `v1.0`; README with install steps; 3-minute demo video; benchmark table; threat model; known limits
- [ ] Ask 5 classmates to try it; record what broke
- [ ] Make the repository public

## V2: differentiators

### Phase 9: router and planner (M)
- [ ] Router (rules, then model); clarifying questions (max 3); design doc and folder tree (2 to 3 options); plan approval screen
- [ ] Harness-owned `feature_list.json`; per-feature loop with fresh-context verification and commits; final integration check
- **Done when:** "build a to-do web app" gives a plan and a working app with a recorded pass per feature; routing accuracy on 50 labelled prompts reported

### Phase 10: skills and pre-coding rules (M)
- [ ] Skill loader and validator (agentskills.io); install and enable UI; sandboxed scripts
- [ ] `deps` tool (registry lookup, typosquat warning) and the "dependency check before install" policy rule
- [ ] First skills: `front-end-design`, `skill-creator` (check licenses)
- **Done when:** both skills change behaviour on a test task; a fake typosquatted package is caught; a malicious test skill is blocked

### Phase 11: MCP (M)
- [ ] MCP client (current Python SDK, pinned; read the current spec); policy integration; tool-description hash check; small MCP server exposing your search tool
- **Done when:** a real MCP tool is used in a task; a poisoned description is flagged

### Phase 12: multi-model research (L)
- [ ] Best-of-N with test selection; debate; model mixing; cost estimator and caps; rate-limit fallback
- **Done when:** RQ6 results at equal token budget are in `bench/results/`; UI default matches what was measured

### Phase 13: differentiators (M)
- [ ] Proof panel; trajectory replay; hardware auto-tune; hybrid escalation (with consent, secrets removed); optional Kaggle batch jobs (read Kaggle's current terms first)
- **Done when:** each has a demo and a test; auto-tune's pick is checked against measured speed

### Phase 14: benchmark v2, security report, packaging (L)
- [ ] Benchmark to 60 tasks (T1 to T5); ablations RQ1 to RQ7; optional small public slice
- [ ] `SECURITY.md` and red-team report; installer (`pipx` or script); polished README or docs
- **Done when:** results reproduce from the README on a clean machine; failures published

### Phase 15: career packaging (ongoing from Phase 7)
- [ ] Public repo, README with demo GIF, architecture diagram, license
- [ ] 3-minute demo video; short report on the ablations; `docs/design.md`; 8 to 10 decision records
- [ ] Feedback from at least 5 users; one blog or LinkedIn post
- [ ] Resume bullets with real numbers only; interview kit (10-minute deep dive, 4 to 5 ownership stories)
- [ ] Keep data structures and algorithms practice running alongside

## V3: stretch (only if time remains)
- [ ] Google sign-in with own usage limits (needs a server)
- [ ] Editor extension
- [ ] More languages

---

## Cross-cutting tasks (every phase)
- [ ] Tests for new code; `ruff check .` and `pytest` green before each commit; CI green after each push
- [ ] Update Progress Log and Decision Log in `PROJECT.md`; update these three handoff files
- [ ] Tagged commit and a short demo at the end of each phase
- [ ] Record each model's speed and memory in `docs/models.md`

## Open decisions
- Hosted provider (Google AI Studio or Groq)
- Weekly hours and deadline
- Final project name (before going public)

## If time runs short, cut in this order
Google sign-in, Kaggle, editor extension, hybrid mode, MCP server, debate, UI polish.
**Never cut:** verification, benchmark, security tests, README and demo.

## Rough totals (estimate)
V1 about 55 sessions, V2 about 40 sessions. At 10 hours a week, V1 takes about 3 to 4 months.

## Added on 21 Dec 2026 (backlog from the calculator comparison)
- [ ] Make benchmark tasks harder: the calculator task is saturated (every model 5/5). Add the bug-fix task (T3), then multi-file feature tasks.
- [ ] Gate heuristic: false positives on the word "error" with exit code 0; measure gate on versus off (`--no-gate`), consider limiting weak-signal nudges.
- [ ] Run each task more than once per model (the same model took 3 or 6 steps on the same task).
- [ ] Track cost estimates, not only tokens.
- [ ] Interactive chat mode (the `agent` command runs one task per call).
- [ ] Hosted APIs do not report prompt-reading speed; only local numbers exist.

## Added on 22 Dec 2026 (carry-over from Phase 3)
- [x] Handle `workspace/` path prefixes; optional `path` argument for `list_files` and `search`
- [x] Stop or redirect on a repeated identical failing call
- [ ] Individual switches for the search cap and the view window (only `--tools basic`, `--no-lint`, `--no-gate` exist)
- [ ] Ripgrep-based search (current search is plain Python)
- [ ] Harder benchmark tasks and repeated runs before claiming v2 tools are better
- [ ] History compaction (Phase 6): tokens grow with every step because all history is resent

## Added on 23 Dec 2026 (carry-over from Phase 4)
- [ ] Security cases 8 (MCP, Phase 11) and 9 (skill scripts, Phase 10)
- [ ] Registry check for package names (Phase 10)
- [ ] Disk limit for the sandbox
- [ ] Decide what --auto-approve may approve (it currently approves test changes too)
- [ ] Record policy decisions and checkpoints as their own event types (needed for replay, Phase 8)
- [ ] agent.py is above the 150-line target

## Added on 23 Dec 2026 (carry-over from Phase 5)
- [ ] Measure the reviewer: runs with and without `--review` (Phase 7)
- [ ] Reviewer output prints `pass. PASS` when the model sends no reason
- [ ] gpt-oss-20b sometimes writes malformed tool calls; count them in the report
- [ ] Proof records are saved in the folder the command is run from; decide where they belong
