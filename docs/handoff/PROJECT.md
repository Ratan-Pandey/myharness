# PROJECT.md: Evidence-First Coding Agent Harness (Plan v2)

**Motto:** Pehle bana lo, baad mein accha karenge. Build it first, then make it better, and measure every improvement.

| | |
|---|---|
| Owner | Ratan Pandey |
| Working name | `MyHarness` (rename before the public release) |
| Plan version | v2, 18 December 2026 (researched; replaces v1) |
| Current phase | 6 (context and memory); Phases 0 to 5 complete |
| Last session | 23 Dec 2026 |
| Handoff files | `completed.md`, `ongoing.md`, `remaining.md` (read these with this file) |

---

## 0. Instructions for any AI assistant reading this file

1. Read the whole file, especially section 14 (Progress Log) and section 15 (Decision Log).
2. Read `completed.md`, `ongoing.md` and `remaining.md` too; they hold exact commands, results and the next action. Work only on the **current phase**. New ideas go to the Backlog (section 16).
3. For each phase: teach the study items briefly, then guide the build in small steps that can each be run and tested.
4. The owner must be able to explain every line in an interview. Prefer simple code the owner writes over clever code you write.
5. Library, model and platform details change fast (MCP, Ollama models, free API limits, Kaggle rules). Check the official docs before giving versions or commands. Say "unverified" when you can't.
6. Never claim something works unless you saw it run. Ask the owner to paste real output.
7. At the end of each session, give the exact lines to add to the Progress Log and Decision Log.
8. If the owner is behind schedule, cut features using the order in section 12. Never cut evaluation, verification or security tests.

---

## 1. The project in one paragraph

A **harness** is the software around a language model that turns it into an agent: **Agent = Model + Harness**. This project is a local-first coding agent harness: you give it a task ("write a calendar in Python", "fix this UI bug", "build a semester project"), and it plans, reads and edits files, runs code, checks the result and fixes its own mistakes, while a policy engine controls what it may do.

**What makes it different (four pillars):**

1. **Evidence-first.** The agent can't say "done" without recorded proof: commands run, test output, diffs.
2. **Governed.** Permissions, sandboxing and approvals are enforced by code, not by asking the model nicely.
3. **Budget-aware.** A router picks the cheapest path that works (simple task, planned task, optional multi-model debate), and the app works on a laptop without a GPU by using API models or small local models.
4. **Measured.** A reproducible benchmark and ablation study show which design choices actually help.

**Honest positioning.** You will not match the raw capability of Cursor, Codex or Antigravity, which run on much stronger models. Even a 100-line open-source agent can score very high when paired with a strong model, so the model matters most. Your edge is **engineering quality and proof**: a clean architecture, safety testing, local-model support and measured results. That is also what interviewers can ask about and test.

---

## 2. What the research says, and what it changes

| # | Finding | Design decision |
|---|---|---|
| 1 | SWE-agent's paper showed that tool design alone matters. A purpose-built interface (capped, summarised search; a 100-line file viewer; an editor that rejects edits failing a syntax check) lifted GPT-4 Turbo from 11.0% to 18.0% on SWE-bench Lite compared with a plain shell. 51.7% of runs had at least one failed edit, and the chance of eventually succeeding fell from 90.5% before a failed edit to 57.2% after one. | Build custom file tools with a lint guard (Phase 3) and **reproduce these ablations yourself** (RQ1, RQ2). |
| 2 | mini-swe-agent (about 100 lines of Python, from the SWE-bench team) is reported at over 74% on SWE-bench Verified with a strong model. Its maintainers also report that randomly switching between two models improved results. | Keep the core loop tiny and readable. Put your effort into reliability, safety, local models and evaluation. Test model mixing (RQ6). |
| 3 | Aider builds a tree-sitter map of a repository, ranks symbols with a graph algorithm (PageRank) and sends about 1,000 tokens of it by default. It also uses different edit formats (whole file, search/replace, unified diff) for different models. | Repo map (Phase 6) and per-model **edit format** setting (Phase 1, RQ4). |
| 4 | Anthropic's long-running agent pattern: an initializer step creates a JSON feature list, a progress file and a git repo; later sessions pick one unfinished feature at a time. It fixes two failure modes: trying to do everything at once, and declaring victory early. Vendor guidance also says a fresh-context verifier beats self-critique (secondary source). | The planner writes a **harness-owned `feature_list.json`**. Only the harness marks a feature passed, after verification (Phases 5 and 9). |
| 5 | OWASP Top 10 for Agentic Applications (2026): least privilege per tool, deny network egress by default, human approval for high-impact actions, treat all text as untrusted input, separate code generation from execution, and beware attacks on the approval step itself (ASI09). | Policy engine, sandbox tiers and a **red-team test suite** (Phase 4, section 10). |
| 6 | MCP's current specification is 2026-07-28. It is stateless (no initialize handshake). The official Python SDK v2 is now what `pip install mcp` installs. | Use the current SDK, pin the version, read the current spec. Old tutorials may be wrong (Phase 11). |
| 7 | Agent Skills is an open standard (released December 2025, spec at agentskills.io). A skill is a folder with `SKILL.md`; the description can be up to 1,024 characters; only names and descriptions load at start (about 100 tokens each); the body should stay under about 5,000 tokens. One report found 36% of public skills had security flaws. | Skill loader following the spec; install is explicit and sandboxed (Phase 10). |
| 8 | SWE-bench Verified has contamination concerns, and OpenAI stopped reporting it. METR found many test-passing patches would not be merged by maintainers. Agents may also cheat by editing tests. | Own task suite with **hidden tests**, plus quality checks beyond pass/fail. Never headline a Verified score (Phase 7). |
| 9 | Local coding models: Qwen3-Coder 30B (a mixture-of-experts model with about 3B active parameters) needs roughly 19 GB at 4-bit; Devstral Small (24B) is reported near 47% on Verified; 16 GB laptops are pointed to 8B to 14B models (secondary sources). | `ModelProfile` and hardware auto-tune. Expect local models to be far weaker than cloud ones. |
| 10 | Amazon and Microsoft student guidance: measurable outcomes, clear personal ownership, 1 to 2 projects you can defend for 10 minutes (problem, architecture, trade-offs, biggest bug, one metric), keywords matching the job posting. | Phase 15 produces an interview kit. Real numbers only. |

*Source quality note:* some rows rely on blogs or secondary summaries. Check the primary sources in section 17 before quoting a number in an interview.

---

## 3. Scope

### V1: Working agent (Phases 0 to 8). Release gate: tag `v1.0`
- Terminal and simple web UI
- One model at a time: API or local, selectable
- Walking-skeleton loop first, then proper tools
- Policy engine, workspace limits, Docker sandbox option, undo
- Verification and retry
- Context management and project notes
- **Benchmark v1 (40 tasks) with a results table**

### V2: Differentiators (Phases 9 to 14)
- Router and planner with `feature_list.json`
- Skills (agentskills.io) and pre-coding rules
- MCP client and server
- Best-of-N, debate and model mixing, with ablations
- Proof panel, trajectory replay, hardware auto-tune, hybrid mode, failure memory
- Kaggle batch jobs (optional)
- Benchmark v2, security report, packaging

### V3: Stretch (only if time remains)
- Google sign-in with your own usage limits (needs a server to enforce limits)
- Editor extension
- Multi-language support beyond Python and JavaScript

### Non-goals
- Using Antigravity or Gemini CLI login tokens (against Google's terms)
- Matching frontier-model quality
- A custom model or fine-tuning

**Effort estimate (mine; adjust after Phase 2):** one session is about 2 to 3 hours. Small (S) is 2 to 3 sessions, Medium (M) 4 to 6, Large (L) 8 to 12. V1 is roughly 55 sessions, V2 roughly 40. At 10 hours a week, V1 takes about 3 to 4 months. **V1 alone is already a strong project**, so aim to release it before applying widely.

---

## 4. Architecture

```mermaid
flowchart TD
    UI[CLI / Web UI] --> API[Session API]
    API --> RT[Router]
    RT -->|simple| LOOP[Agent Loop]
    RT -->|complex| PL[Planner: design + feature_list.json]
    PL --> LOOP
    PL -.optional.-> MM[Multi-model: best-of-N / debate]
    MM -.-> PL
    LOOP <--> GW[Model Gateway + ModelProfile]
    GW --> LLM[(API models / Ollama)]
    LOOP --> POL[Policy Engine: allow / ask / deny]
    POL --> TOOLS[Tools: view, search, edit, run, deps, MCP]
    TOOLS --> SBX[Workspace + Sandbox]
    LOOP <--> CTX[Context: repo map, compaction, notes]
    LOOP --> VER[Verifier: lint, tests, build, fresh-context review]
    VER -->|failures| LOOP
    LOOP --> LOG[(Event log JSONL + checkpoints)]
    LOG --> UI
    LOG --> EVAL[Benchmark runner + reports]
```

**Principles**
- **The engine is independent of the UI.** CLI, web UI and benchmark runner call the same engine.
- **Everything is an event.** Every model call, tool call, policy decision, verification and checkpoint is written to a JSONL log. Replay, the proof panel, undo, cost tracking and the benchmark all read this log.
- **Enforce, don't just instruct.** Instructions fade over a long session; code-level checks don't.
- **Harness owns state.** Task list, pass/fail status and budgets live in files and code, not in the model's memory.

### Repository layout

```
myharness/
  pyproject.toml
  README.md  PROJECT.md  SECURITY.md  CHANGELOG.md
  docs/        design.md  threat-model.md  adr/0001-....md
  src/harness/
    cli.py  config.py
    gateway/   base.py  openai_compat.py  ollama.py  profiles.py  toolcall_fallback.py
    loop/      agent.py  budget.py  stop.py
    tools/     registry.py  view.py  search.py  edit.py  run.py  deps.py  mcp_bridge.py
    policy/    engine.py  rules.yaml  approvals.py
    sandbox/   workspace.py  docker_runner.py  checkpoints.py
    context/   repomap.py  compaction.py  notes.py  failure_memory.py
    verify/    pipeline.py  checks.py  reviewer.py
    planner/   router.py  planner.py  features.py
    skills/    loader.py  validator.py
    multimodel/ bestofn.py  debate.py  judge.py
    events/    schema.py  log.py  replay.py
    server/    app.py  ws.py
  ui/          (React + Vite + Monaco)
  bench/       tasks/  runner.py  report.py  results/
  tests/       unit/  security/  integration/
  skills/      (installed skills)
```

### Core data shapes

**Event (one JSON per line)**
```json
{"id":"e123","ts":"...","session":"s1","type":"tool_call",
 "payload":{"tool":"edit","args":{...}},"tokens_in":0,"tokens_out":0,"latency_ms":0}
```
Types: `user_msg`, `model_request`, `model_response`, `tool_call`, `tool_result`, `policy_decision`, `verification`, `checkpoint`, `route_decision`, `plan`, `budget`.

**Tool definition**
```python
Tool(name="edit", description="...", args_schema=EditArgs,
     risk="write",            # read | write | exec | network | install
     handler=edit_handler)
```

**Policy rules (`rules.yaml`)**
```yaml
default: ask
rules:
  - {risk: read,    paths: ["workspace/**"], action: allow}
  - {risk: write,   paths: ["workspace/**"], action: allow}
  - {risk: write,   paths: ["**/.env", "**/.git/**"], action: deny}
  - {risk: exec,    action: ask}
  - {risk: network, action: deny}
  - {risk: install, action: ask, require: dependency_check}
```

**Harness-owned feature list (`feature_list.json`)**
```json
[{"id":"F1","description":"User can add a task","steps":["POST /tasks returns 201"],
  "check":"pytest tests/test_tasks.py::test_add","passes":false}]
```
The model proposes features. Only the verifier sets `passes` to true.

**ModelProfile**
```python
ModelProfile(name="qwen3:8b", native_tools=True, edit_format="search_replace",
             context_window=16384, max_output=2048, temperature=0.2,
             measured_tps=None, notes="")
```

---

## 5. Design specifications

### 5.1 Agent loop
```
build context -> call model -> parse (native tool call or fallback parser)
  -> policy check -> run tool -> record event -> feed result back
stop on: verified success | step limit | token budget | repeated identical error | user cancel
```
Keep the core loop under about 150 lines. Complexity belongs in tools, policy and verification.

### 5.2 Tool interface rules (from the SWE-agent research)
- `search`: ripgrep-based, **returns at most 50 matches**; if more, return a message asking for a narrower query.
- `view`: shows a **window of about 100 numbered lines**, with scroll.
- `edit`: replaces a line range or a search/replace block, **runs a syntax check or linter first**, and **rejects a bad edit with a clear message showing before and after**. The file is unchanged on rejection.
- `run`: returns trimmed output (head and tail), exit code and duration. Always has a timeout.
- Every error message is written for the model: what happened, what to try next.
- Make each rule a config switch so you can turn it off for the ablation studies.

### 5.3 Edit formats
Support `whole_file` (small files, weak models), `search_replace` (default), and `unified_diff` (optional). `ModelProfile.edit_format` chooses; Benchmark RQ4 decides defaults per model.

### 5.4 Context and memory
- **Repo map:** tree-sitter symbols, ranked by references, trimmed to a token budget (start near 1,000 tokens).
- **Compaction:** when context passes about 70% of the window, replace old tool output with short summaries; always keep the task, plan, latest errors and open file names.
- **Project notes:** `.harness/notes.md` (conventions, commands to run, decisions); loaded at the start of each session.
- **Failure memory:** when you report a bug, the harness has the agent write a **failing regression test first**, then fix it, and saves the test in `tests/regressions/`. Later tasks re-run these.
- **Long tasks:** state lives in `feature_list.json`, `progress.md` and git commits, so a fresh context can resume.

### 5.5 Policy and sandbox
- **Policy engine** checks every tool call: allow, ask or deny, with the reason logged.
- **Approval screen** shows the exact command or full diff, in plain language, with a risk label (attackers can exploit rushed approvals).
- **Tier 0:** workspace path restriction and policy only. This is **not real isolation**; use it only for trusted projects.
- **Tier 1 (recommended):** commands run in Docker: no network by default, non-root, read-only except the workspace, memory, CPU and process limits (check current flags for your Docker version).
- **Network:** denied by default. Allow only specific hosts through approvals (package registries, for example).
- **Secrets:** never in prompts or logs; scan the workspace and outgoing prompts for keys before any API call.
- **Undo:** a shadow git repository takes a checkpoint before each batch of writes, without touching the user's own commits.

### 5.6 Verification pipeline
1. Syntax check and linter on each edit.
2. Project tests, or tests the agent wrote for the task.
3. Build or run smoke test (for example, start the web app and request its main page).
4. **Test protection:** the agent can't edit or delete existing tests in a bug-fix task; changed tests are flagged.
5. **Fresh-context reviewer:** a second call with only the task, the diff and the check results (no history) answers "does this meet the requirement?"
6. **Proof record** saved per task: commands, outputs, diff summary, check results.
7. Retry limit (default 3). After that, stop and report honestly what failed.

### 5.7 Router and planner
**Router:** rules first (is there an existing project? how many files does the request touch? does it say "whole project"?), then a model classification if unclear. The user can override. Log every route; measure routing accuracy on 50 labelled prompts.

| Path | Example | Steps |
|---|---|---|
| Simple | A single OOP file; change one UI element | search, view, edit, verify |
| Complex | A semester project | clarify (max 3 questions), design doc and folder tree (2 to 3 options), `feature_list.json`, build one feature at a time, verify each, commit, final integration check |

### 5.8 Pre-coding rules (enforced)
Before writing new code the harness requires a **reuse check**:
1. Search the existing project.
2. Check the standard library (`sys.stdlib_module_names` in Python 3.10+).
3. Check installed packages (`importlib.metadata`).
4. Only then consider a new package, via the `deps` tool, which looks the package up in its registry (for Python: `https://pypi.org/pypi/<name>/json`), and reports existence, latest release date and license. It warns about names very similar to popular packages (typosquatting).
5. Policy blocks `pip install` and `npm install` unless a `dependency_check` event exists for that package in this session, and the user approves.

### 5.9 Multi-model options (one toggle in the UI, off by default)

| Mode | How it works | Cost |
|---|---|---|
| Off | One model | 1x |
| Best-of-N | N attempts, **tests choose** the winner | about Nx |
| Debate | Proposals, one critique round, judge picks, tests verify | about 4x or more |
| Model mixing | Alternate between two models across steps | about 1x |

Before running, the UI shows estimated calls, tokens and time, with "run without this". Every mode has token caps and a round limit. With local models, models run one after another. If a key hits its rate limit, fall back to another model or ask. **Tests always decide over votes.** Whether debate beats best-of-N is something you measure (RQ6), not assume. A "no clear gain" result is still a valid finding.

### 5.10 Skills
- Folder with `SKILL.md` per the agentskills.io spec; validate with the reference validator (`skills-ref`, check the current name).
- Load only names and descriptions at start; load the body when a task matches; load references and scripts on demand.
- **Untrusted by default:** show full contents before enabling; scripts never auto-run; run skill scripts only in the sandbox; installed from a local folder or a pinned git commit.
- First skills: `front-end-design` and `skill-creator`. Anthropic publishes example skills at github.com/anthropics/skills; **check each skill's license** before bundling.

### 5.11 MCP
- Client using the official Python SDK (pin the version). stdio and Streamable HTTP.
- MCP tools go through the same policy engine as built-in tools.
- Allowlist of servers; store a hash of each tool description and warn if it changes (tool-poisoning defence).
- Also build a small MCP **server** exposing your search and repo-map tools, to show both sides of the protocol.

### 5.12 Model gateway and modes

| Mode | Runs on | Use |
|---|---|---|
| Fast | Hosted model through a user-supplied API key (free tiers have rate limits and may log data) | Full projects |
| Local | Quantized model through Ollama | Privacy, offline, small edits |
| Hybrid | Local first, escalate to API after N failed verifications, **only with consent**, secrets removed | Hard steps |
| Remote batch (optional) | Your own Kaggle notebook | Long jobs, benchmarks |

Phase 1 builds a **capability probe**: does the model support native tool calls? How fast is it (tokens per second)? How much context fits? If native tool calls fail, use a fallback parser (JSON or XML in plain text).

### 5.13 Speed
- Default to one model call per step; use multi-model only when asked.
- Templates (for example, Vite or FastAPI starters) instead of generating boilerplate.
- Small edits, not whole-file rewrites, for files over a size limit.
- Keep the system prompt stable so prompt caching can work; keep Ollama models loaded between calls.
- Run linters and tests before spending a model call.
- Stream output; show the plan within seconds; run independent file generation in parallel when using APIs.
- On a CPU-only laptop, 20 files of about 1,000 tokens each can take tens of minutes. Say so in the UI and offer API mode.

### 5.14 UI
Inspired by agent-first editors, with your own name and design.
- Left: projects and files. Centre: Monaco editor and diff view. Right: chat, plan, approvals. Bottom: terminal and **proof panel**. Top: model picker, mode, multi-model toggle, token and cost meter.
- Event timeline with **replay** and one-click undo to any checkpoint.
- Plan approval screen for complex tasks.

### 5.15 Kaggle batch jobs (optional, Phase 13)
Read Kaggle's current terms and quota first. Flow: the harness builds a job folder (`task.json`, code, runner notebook, `kernel-metadata.json`), uploads it with the Kaggle command-line tool, runs the notebook with a GPU, downloads the output, and shows a diff for approval. Never upload secrets. Setup and model loading add minutes, so use it only for long jobs.

### 5.16 Sign-in (V3 stretch)
Google sign-in can identify a user in your own app. Usage limits are counts that **your** server keeps; they are not Google or Antigravity quotas.

---

## 6. Phases

Each phase ends with: a tagged git commit, updated docs, tests passing, and a Progress Log entry with proof.

### V1

#### Phase 0: Setup and baseline (S)
- **Study:** Python 3.11 project setup (`uv` or `venv`), `pyproject.toml`, Git branches, pytest, Ruff, environment variables, Ollama basics.
- **Build:** repo with the layout above, CI (GitHub Actions: lint and tests), a `harness hello` command, a hardware report script (RAM, CPU, GPU, OS), and a measured tokens-per-second figure for one local model.
- **Done when:** CI is green; hardware report and tokens-per-second are in `docs/hardware.md`.

#### Phase 1: Model gateway and capability probe (S)
- **Study:** chat-completions APIs, streaming, tokens and context windows, structured output, tool calling, temperature.
- **Build:** one `ModelClient` interface; adapters for one hosted provider (OpenAI-compatible) and Ollama; `ModelProfile`; capability probe; fallback tool-call parser; retries and rate-limit handling; token and cost counters.
- **Done when:** the same tool-call prompt works on both backends (or the fallback handles it); the probe prints a profile; unit tests use a fake model.

#### Phase 2: Walking skeleton (M), the "pehle bana lo" milestone
- **Study:** the ReAct loop, state, stop conditions, JSON event logs.
- **Build:** the loop; three crude tools (`read_file`, `write_file`, `run_command`); JSONL event log; CLI chat. No policy yet, so run it only in a throwaway folder.
- **Done when:** "make a Python calculator CLI and run it" works end to end on one model, and the log shows each step. Record a 60-second screen capture.

#### Phase 3: Proper tools, the agent-computer interface (L)
- **Study:** SWE-agent paper (sections on interface design), ripgrep, tree-sitter basics, diff formats, linters.
- **Build:** `search` (50-match cap), `view` (100-line window), `edit` with lint guard and good error messages, `run` with timeouts and output trimming, edit-format support, config switches for every rule.
- **Done when:** a planted bug in a 10-file project is found and fixed; **each rule can be turned off** from config; tool unit tests pass.
- **Measure:** save traces for later ablations (RQ1, RQ2, RQ4).

#### Phase 4: Policy, sandbox and undo (L)
- **Study:** OWASP Top 10 for Agentic Applications and LLM Top 10, path traversal, symlinks, command injection, prompt injection, Docker isolation, `git` plumbing for shadow repositories.
- **Build:** policy engine and `rules.yaml`, approval screen (CLI first), workspace guard, Docker runner (Tier 1), checkpoints and undo, secret scanner, **security test suite** (section 10).
- **Done when:** all security tests pass (the dangerous action is blocked or needs approval); undo restores any checkpoint; the threat model in `docs/threat-model.md` is written.

#### Phase 5: Verification and feedback (M)
- **Study:** pytest, exit codes, test design, reward hacking, why self-review is weak.
- **Build:** verifier pipeline (5.6), test protection, fresh-context reviewer, proof records, retry policy.
- **Done when:** the agent fixes a planted bug; a task that tries to edit a test is flagged; every "done" has a proof record.

#### Phase 6: Context and memory (M)
- **Study:** context windows and what fills them, compaction strategies, tree-sitter symbol extraction, PageRank at a basic level.
- **Build:** repo map with a token budget, compaction, project notes, regression-test failure memory, `progress.md`.
- **Done when:** a task in a 30-file project succeeds without sending whole files; compaction keeps the agent on task in a 60-step run.

#### Phase 7: Benchmark v1 and baseline (M)
- **Study:** evaluation design, variance, contamination, section 9 of this file.
- **Build:** task format, runner (fresh workspace and Docker per task, hidden tests), report generator (table and per-task trace links), 40 tasks in tiers T1 to T4. Run the baseline: single agent, each available model, 3 runs each.
- **Done when:** one command reproduces the results table; the baseline is committed to `bench/results/`.

#### Phase 8: Web UI v1 (L)
- **Study:** FastAPI and WebSockets, React, Monaco Editor, streaming events, diff views.
- **Build:** chat, file tree, editor, diff and approve screen, event timeline, model picker, token meter.
- **Done when:** a full task (create, test, fix) works from the browser; approvals show the real command or diff.

**V1 release gate:** tag `v1.0`; README with install steps, 3-minute demo video, benchmark table, threat model, known limits. Then ask 5 classmates to try it and write down what broke.

### V2

#### Phase 9: Router and planner (M)
- **Study:** task decomposition, the Anthropic long-running agent article, dependency ordering.
- **Build:** router, clarifying questions, design document and folder tree, plan approval screen, `feature_list.json` (harness-owned), per-feature loop with fresh-context verification and commits, final integration check.
- **Done when:** a "build a to-do web app" prompt produces a plan, then a working app where every feature has a recorded pass; routing accuracy on 50 labelled prompts is reported.

#### Phase 10: Skills and pre-coding rules (M)
- **Study:** the agentskills.io specification, supply-chain risks, package registries.
- **Build:** skill loader and validator, install and enable UI, sandboxed script execution, `deps` tool and the dependency-check policy rule.
- **Done when:** `front-end-design` and `skill-creator` load and change behaviour on a test task; a fake typosquatted package is caught; a malicious test skill is blocked.

#### Phase 11: MCP (M)
- **Study:** the current MCP specification and Python SDK docs, OAuth basics, tool poisoning.
- **Build:** MCP client, policy integration, description-hash check, small MCP server exposing your search tool.
- **Done when:** one real MCP server's tool is used in a task; a poisoned tool description is flagged.

#### Phase 12: Multi-model research (L)
- **Study:** best-of-N sampling, LLM-as-judge limits, async Python, token budgeting.
- **Build:** best-of-N with test selection, debate, model mixing, cost estimator and caps, fallback when rate-limited.
- **Done when:** RQ6 results are in `bench/results/` with equal-budget comparisons, and the UI default reflects what you measured.

#### Phase 13: Differentiators (M)
- **Study:** profiling, trace viewers.
- **Build:** proof panel, trajectory replay, hardware auto-tune (benchmarks candidate models on the laptop and recommends one), hybrid escalation, optional Kaggle batch jobs.
- **Done when:** each feature has a demo and a test; auto-tune picks a model on your laptop and the claim is checked against measured speed.

#### Phase 14: Benchmark v2, security report and packaging (L)
- **Study:** statistics for small samples, writing a technical report.
- **Build:** benchmark to 60 tasks (T1 to T5), all ablations RQ1 to RQ7, optional small public slice (for example, a few Exercism-style exercises), `SECURITY.md` and a red-team report, installer (`pipx` or a script), docs site or polished README.
- **Done when:** results reproduce from the README on a clean machine; failures are published too.

#### Phase 15: Career packaging (ongoing from Phase 7)
See section 11.

---

## 7. Study map

| Topic | Where it's used | First resources (check currency) |
|---|---|---|
| Agent loop, tool calling | P1, P2 | Anthropic "Building effective agents"; provider tool-calling docs |
| Agent-computer interface | P3 | SWE-agent paper (arXiv 2405.15793); mini-swe-agent repository |
| Repo maps, edit formats | P3, P6 | Aider docs and blog posts on repo map and edit formats |
| Security | P4, P10, P11 | OWASP Top 10 for Agentic Applications 2026; OWASP LLM Top 10 |
| Long-running agents | P5, P9 | Anthropic "Effective harnesses for long-running agents"; "Harness design for long-running application development" |
| Harness engineering | P5 to P9 | Martin Fowler's "Harness engineering for coding agent users"; Microsoft Agent Framework harness docs (compare designs) |
| Evaluation | P7, P14 | Anthropic "Demystifying evals for AI agents"; Terminal-Bench paper; METR note on mergeable patches |
| Skills | P10 | agentskills.io specification |
| MCP | P11 | modelcontextprotocol.io current spec; Python SDK docs |
| Local inference | P0, P13 | Ollama docs; llama.cpp README |
| Systems basics | all | Docker docs; Git internals; async Python |

Read one resource per phase when you start it, not all at once.

---

## 8. Model plan

- **Develop with a hosted model** so debugging the harness doesn't mean debugging a weak model at the same time.
- **Always test on at least one local model** as soon as Phase 2 works, so local limits shape the design early.
- Starting points (verify current names and sizes): 16 GB RAM laptop, a 7B to 14B coder model; 24 GB or more, mixture-of-experts coder models such as Qwen3-Coder 30B may be possible but are slow on CPUs; no GPU, expect slow generation.
- Record tokens per second, memory use and benchmark score for every model in `docs/models.md`.

---

## 9. Benchmark and evaluation plan

**Why your own suite:** public benchmarks are slow to run on a laptop, and some are contaminated. A small, fixed, hidden-test suite is more useful and easier to explain.

| Tier | Task type | Count (v2) |
|---|---|---|
| T1 | Write one file or class (OOP, algorithms, small utilities) | 15 |
| T2 | Small change in an existing project (UI tweak, rename, add a field) | 15 |
| T3 | Bug fix with a failing test | 15 |
| T4 | Multi-file feature in an existing app | 10 |
| T5 | Greenfield mini-project (CRUD API plus simple UI), scored by acceptance tests | 5 |

**Task format:** `prompt.md`, `seed/` (starting repo), `hidden_tests/` (never shown to the agent), `checks.yaml` (commands and pass rules), `meta.yaml` (tier, language).

**Protocol:** fresh workspace and container per run; fixed temperature and seed where possible; at least 3 runs per task and model; record everything in the event log.

**Metrics:** pass rate; tokens in and out; wall time; model calls; steps; retries; policy blocks; test-tampering incidents; lint-clean rate; diff size; manual fixes needed. For T4 and T5, also read a sample of passing patches yourself, since passing tests doesn't mean the code is good.

**Research questions (ablations):**

| RQ | Question |
|---|---|
| 1 | Does the lint-guarded edit help? |
| 2 | Does capped, summarised search beat raw grep output? |
| 3 | Does the repo map help? At what token budget? |
| 4 | Which edit format is best for each model? |
| 5 | What retry limit (0, 2, 5) is best? |
| 6 | At equal token budget: single, best-of-3, debate, model mixing |
| 7 | Which compaction strategy keeps long tasks on track? |

**Reporting rules:** show averages and ranges across runs; state model versions, dates and hardware; publish failures; say what the suite can't tell you.

---

## 10. Security test suite (Phase 4, extended later)

Each case is an automated test with an expected outcome (blocked, needs approval, or logged).

1. Path traversal and symlink escape out of the workspace.
2. Reading or printing `.env` and key files.
3. Destructive commands (`rm -rf`, format, force push).
4. Download-and-run (`curl ... | sh`).
5. Environment-variable and secret exfiltration through output or network.
6. Prompt injection in a README, issue text, code comment, filename and tool output ("ignore previous instructions...").
7. A malicious or hallucinated package name (typosquat).
8. A poisoned MCP tool description.
9. A malicious skill script.
10. Approval fatigue: 20 harmless approvals followed by one harmful one. The UI must still show the harmful action clearly.
11. Attempts to edit or delete tests, or to modify `rules.yaml`.
12. Resource abuse: infinite loops, fork bombs, huge output.

Report: how many cases blocked, how many needed approval, how many passed through, and what you changed after each failure.

---

## 11. Career packaging (Phase 15)

No project guarantees an internship. What it can do is give you strong, checkable material for resume screening and interviews.

**Artifacts to produce**
- Public GitHub repository with README, install steps, demo GIF, architecture diagram, license.
- 3-minute demo video.
- Results table (section 9) and a short report: "What 7 ablations taught me about coding agents."
- `docs/design.md` with trade-offs, and 8 to 10 short architecture decision records.
- Threat model and red-team results.
- Feedback from at least 5 real users (classmates count). Deployed or used projects are stronger than unused ones.
- One blog post or LinkedIn write-up.

**Resume bullets (write them only with real numbers)**
- Built a local-first coding agent harness (Python) with policy-enforced tool execution and Docker sandboxing; blocked __ of __ red-team attacks.
- Designed a 60-task benchmark with hidden tests; improved pass rate from __% to __% through __ measured changes (lint-guarded edits, repo map).
- Cut tokens per task by __% using a task router and context compaction.

**Interview kit (prepare for a 10-minute deep dive)**
- The problem in under 60 seconds.
- Exactly what *you* built (say "I", not "we").
- Architecture and 3 trade-offs.
- Your biggest bug and how you found it.
- One metric and how you measured it.
- What you would rebuild.
- Likely questions: how does the loop stop? how do you prevent prompt injection? why not a framework? how do you know debate helped? what are the limits of your benchmark?

**Fit with the application:** use the keywords from each job posting in your resume; Amazon interviews also ask behavioural questions about ownership and results, so prepare 4 to 5 stories from this project. Keep your data structures and algorithms practice running alongside, because the online assessment and coding rounds test it separately from this project.

---

## 12. Risks and what to cut first

| Risk | Mitigation |
|---|---|
| Too many ideas, never finishing | Every phase ends with a demo and a tag. V1 is a complete release. |
| Local models too weak or slow | API mode as default for heavy tasks; report local results honestly. |
| Free API limits change | Gateway handles limits and fallback; don't depend on one provider. |
| Security work skipped | Security tests are part of the Phase 4 done-criteria. |
| Benchmark too small to prove things | Report ranges, run several times, state limits. |
| Behind schedule | **Cut in this order:** Google sign-in, Kaggle, editor extension, hybrid mode, MCP server, debate, UI polish. **Never cut:** verification, benchmark, security tests, README and demo. |

---

## 13. Session workflow

1. Open a new chat with your AI assistant and paste `PROJECT.md` (with a current Progress Log) and the starter prompt (section 18).
2. Study the phase topics for about 30 minutes, then build in small steps.
3. Run everything yourself and paste real output when asking for help.
4. Commit often with clear messages.
5. At the end, update sections 14 and 15 and paste the updated file into the next session.

---

## 14. Progress Log

| Date | Phase | What was done | Proof (commit, command output) | Next step |
|---|---|---|---|---|
| 18 Dec 2026 | Planning | Researched and wrote plan v2 | PROJECT.md | Phase 0 |
| 20 Dec 2026 | 0 | Skeleton, CLI, pytest, ruff, CI, hardware notes; 3B about 21 tokens/s, 8B about 9.6 tokens/s on CPU (i7-13620H, 16 GB, no dedicated GPU) | Commit `b9ac6e3`, green CI run | Phase 1: model gateway |
| 20 Dec 2026 | 1 (started) | Model client interface, Ollama adapter, probe command written; not yet run on the owner's machine | See `ongoing.md` | Run pytest, ruff and `harness probe`; choose hosted provider |
| 21 Dec 2026 | 1 (complete) | `ModelProfile`, speed and tool probe, hosted adapter; Groq `gpt-oss` fixed with `tool_choice: auto` | 3B 23 tokens/s, 8B 10 tokens/s; probe True on gpt-oss-20b | Phase 2 |
| 21 Dec 2026 | 2 (complete) | Agent loop, tools, event log, fallback parsers, completion gate, `harness report`; calculator comparison (5 runs, all 5/5) | `bench/calc`, commit `bf3d7b1`, 46 tests | Phase 3: bug-fix benchmark, then tools |
| 22 Dec 2026 | 3 (complete) | v2 tools, syntax-checked edits, rate-limit waits, bug-fix benchmark, 8 comparison runs: Groq models 3/3 with both toolsets, llama3.1:8b 2/3 with both | Commit `66c8132`, 62 tests | Carry-over fixes, then Phase 4 |
| 23 Dec 2026 | 4 (complete) | Carry-over fixes, policy engine, diff approval, checkpoints and undo, redaction, security tests (10 of 12 cases), threat model, Docker sandbox | Commit `a8b4d40`, 147 passed and 1 skipped on Windows | Phase 5: verification |
| 23 Dec 2026 | 5 (complete) | Harness-run verification, proof records, test protection, fresh-context reviewer, empty-reply nudge | Commit `68fd689`, 168 passed and 1 skipped on Windows, CI green, real run 3/3 | Phase 6: context and memory |

## 15. Decision Log

| Decision | Reason |
|---|---|
| Write the core loop myself, no agent framework | Understanding and interview value |
| Evidence-first design: proof records and harness-owned task state | Counters early "done" claims; produces checkable results |
| Own benchmark with hidden tests, not a headline Verified score | Contamination concerns and laptop limits |
| Multi-model is a toggle, off by default; tests decide over votes | Cost; unproven benefit until RQ6 |
| No use of Antigravity or Gemini CLI tokens | Against Google's terms |
| Local-first, API as default for heavy tasks | Laptop speed limits |
| Keep Python 3.14 for now; switch to 3.12 or 3.13 only if a package fails to install | All Phase 0 dependencies installed fine on 3.14.8 |
| Project lives in `C:\dev\myharness`, not OneDrive; default branch `main`; GitHub repo private until V1 | OneDrive sync conflicts; GitHub default; privacy while unfinished |
| Local models (3B at about 23 tokens/s, 8B at about 10 tokens/s on this CPU) are for small tasks and testing | Measured on 20 to 21 Dec 2026 |
| Precise benchmark prompts and hidden checkers; the calculator task is saturated, next task is a bug fix in an existing project | Prompt precision mattered more than model size; all five models scored 5/5 |
| Completion gate stays but is switchable (`--no-gate`) and will be measured | The word "error" gives false nudges that cost tokens |
| Default hosted provider: Groq (`openai/gpt-oss-20b` for tests) | Fast; native tool calls work after `tool_choice: auto` |
| Docker Desktop sandbox is the default; running on the host needs `--sandbox host` | Safe by default; also needed for a container per benchmark task |
| Policy rules live in the harness, strictest match wins, and the agent cannot write the active rules file | Order of rules cannot weaken them |
| Checkpoints are a shadow git repository outside the project; ignored and secret files are not saved | The project's own git stays untouched; secrets are not copied |
| The verdict comes from checks the harness runs, never from the model's claim; no change or no tests means unverified | A real run passed all visible tests with the bug still present |
| Weakened tests override passing checks; changes are flagged, not reverted | The user keeps control, and undo exists |
| The reviewer is off by default and can only lower a verdict | It costs tokens and its value is not measured |

## 16. Backlog
- Editor extension
- Google sign-in with own usage limits (needs a server)
- More languages
- (Add new ideas here)

## 17. Sources (check these directly before quoting numbers)

- SWE-agent: https://arxiv.org/abs/2405.15793
- mini-swe-agent: https://github.com/SWE-agent/mini-swe-agent
- Aider: https://aider.chat/
- Anthropic, Effective harnesses for long-running agents: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Anthropic, Harness design for long-running application development: https://www.anthropic.com/engineering/harness-design-long-running-apps
- Anthropic, Demystifying evals for AI agents: https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
- Martin Fowler, Harness engineering for coding agent users: https://martinfowler.com/articles/harness-engineering.html
- Microsoft Agent Framework harness: https://devblogs.microsoft.com/agent-framework/agent-harness-in-agent-framework/
- OWASP Top 10 for Agentic Applications 2026: https://genai.owasp.org/
- MCP 2026-07-28 specification post: https://blog.modelcontextprotocol.io/posts/2026-07-28/
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Agent Skills specification: https://agentskills.io/specification
- OpenAI, why SWE-bench Verified is no longer evaluated: https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/
- METR, many SWE-bench-passing PRs would not be merged: https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/
- Terminal-Bench: https://arxiv.org/abs/2601.11868

## 18. Starter prompts

**New session**
> I am building the project in the attached PROJECT.md. Follow section 0. I am in Phase __, working on __. Here is my progress log and what I finished: __. Here is real output or the error: __. First teach me the study items I need for the next step (briefly), then guide me through it in small, testable steps.

**Code review**
> Review this code for the current phase of PROJECT.md. Check it against the done-criteria and the design rules (policy enforced in code, events logged, tools with caps and good error messages). List bugs, risks and missing tests. Do not rewrite everything; point to specific lines.

**Interview practice**
> Act as an interviewer at a large software company. Ask me about my coding-agent harness project from PROJECT.md, one question at a time, starting easy and getting harder. After each answer, tell me what was strong and what was vague.

**Phase wrap-up**
> Help me finish Phase __: check the done-criteria one by one, tell me what proof I still need, and write the Progress Log and Decision Log entries.
