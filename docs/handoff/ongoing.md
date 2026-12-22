# ongoing.md: What is in progress right now

**State as of:** 22 December 2026
**Current phase:** Phase 4, policy, sandbox and undo. Not started. Phases 0 to 3 are complete.

---

## 1. How to start the next phase in a new chat

1. Save the latest `PROJECT.md`, `completed.md`, `ongoing.md`, `remaining.md` into `C:\dev\myharness\docs\handoff\` and commit them.
2. Make the code zip from the project folder: `git archive --format=zip -o ..\myharness-handoff.zip HEAD` (only committed files; no `.venv`, no `.harness`, no keys).
3. Start a new chat and attach the four `.md` files and the zip.
4. Paste this prompt and fill in the blanks:

> I am building the project described in the attached PROJECT.md. Read PROJECT.md section 0 first, then completed.md, ongoing.md and remaining.md, then look at the code in the zip. Phases 0 to 3 are complete. Start with the carry-over fixes in ongoing.md, then begin Phase 4 (policy, sandbox and undo). Test code in your sandbox before giving it to me, label every manual step clearly with the exact file and command, give complete file contents for files I must replace, and do not send me zips. My `docker --version` output is: __. My weekly hours and deadline are: __. At the end of the session give me updated versions of completed.md, ongoing.md, remaining.md and PROJECT.md.

5. Before the new chat, run `docker --version` and put the result in the prompt. If Docker is not installed, say so; Docker Desktop with WSL2 is needed for the real sandbox.

---

## 2. Carry-over fixes to do first (found in Phase 3 runs)
1. Paths starting with `workspace/`: reword the system prompt and/or strip the prefix in `resolve_in_workspace`.
2. Accept the natural extra arguments: optional `path` for `list_files` and `search`.
3. Stop or redirect when the same failing call repeats (stop condition "repeated identical error").
4. Possibly offer fewer tools to weak models, and measure it.
5. Save the Phase 3 comparison as `bench/results/bugfix-phase3.md` if not done yet.

## 3. Phase 4 goal and done-criteria
Build: policy engine with `rules.yaml` (allow, ask, deny); approval that shows the exact command or diff; workspace guard; Docker runner (no network, non-root, resource limits); undo with shadow-git checkpoints; secret scanner; security test suite (12 cases in `PROJECT.md` section 10); `docs/threat-model.md`.
Done when: all security tests pass and undo restores any checkpoint.
Until then there is NO real sandbox: run the agent only in throwaway folders and read every command before approving.

## 4. Open items
| Item | Status |
|---|---|
| Weekly hours and deadline | Not answered yet |
| Harder benchmark tasks (the current two are too easy for Groq models) | Needed before claiming tool improvements |
| Gate heuristic (word "error" gives false nudges) | Still to be measured with `--no-gate` |
| Public repository | At the V1 release |

## 5. Notes for the assistant helping next
- Owner: Windows, PowerShell, Python 3.14.8, 16 GB RAM, CPU only (i7-13620H), Ollama with `llama3.1:8b` and `llama3.2:3b`.
- Groq and Gemini keys are in environment variables `GROQ_API_KEY` and `GEMINI_API_KEY`; never ask for them.
- Groq free tier limits tokens per minute (about 7,000 to 8,000), so runs pause; this is normal.
- Do not type file contents or tables into PowerShell; say "create this file in VS Code".
