# ongoing.md: What is in progress right now

**State as of:** 23 December 2026
**Current phase:** Phase 5, verification and feedback. Not started. Phases 0 to 4 are complete.

---

## 1. How to start the next phase in a new chat

1. Save the latest `PROJECT.md`, `completed.md`, `ongoing.md`, `remaining.md` into `C:\dev\myharness\docs\handoff\` and commit them.
2. Make the code zip from the project folder: `git archive --format=zip -o ..\myharness-handoff.zip HEAD`
3. Start a new chat and attach the four `.md` files and the zip.
4. Paste this prompt:

> I am building the project described in the attached PROJECT.md. Read PROJECT.md section 0 first, then completed.md, ongoing.md and remaining.md, then the code in the zip. Phases 0 to 4 are complete. Start Phase 5 (verification and feedback) in small milestones. Test code before giving it to me and say what you could not test, label every manual step with the exact file and command, attach complete files (no zips), and after each milestone give a short handoff note. Docker 29.10.2 is installed. I have no weekly time limit; my limit is AI tokens. Update the four .md files at the end of the phase.

---

## 2. Before Phase 5
- [ ] Confirm CI is green for the latest commit.
- [ ] One real agent run with the sandbox on (not yet done; the tests use a scripted model).
- [ ] Tag the commit `phase-4`.

## 3. Phase 5 goal and done-criteria
Build: verifier pipeline (lint, tests, build or smoke run); test protection during bug fixes (commands can still edit tests inside the container); fresh-context reviewer; proof record per task; retry limit (default 3).
Done when: the agent fixes a planted bug; editing a test is flagged; every done has a proof record.

## 4. Open items
| Item | Status |
|---|---|
| Harder benchmark tasks | Needed before claiming tool improvements |
| Gate heuristic (word error gives false nudges) | Still to be measured with --no-gate |
| Effect of the path fixes on llama3.1:8b | Not measured |
| Public repository | At the V1 release |

## 5. Notes for the assistant helping next
- Owner: Windows 26H2, PowerShell, VS Code, Python 3.14.8, 16 GB RAM, CPU only (i7-13620H), Ollama with llama3.1:8b and llama3.2:3b.
- Docker Desktop must be running for `harness agent` (the sandbox is the default). Commands run on Linux inside it, with pytest only; other packages go into `docker/Dockerfile`.
- Groq and Gemini keys are in GROQ_API_KEY and GEMINI_API_KEY; never ask for them.
- Groq free tier limits tokens per minute (about 7,000 to 8,000), so runs pause; this is normal.
- When replacing files by download, remove the old copy from Downloads first.
- Do not type file contents into PowerShell; say create this file in VS Code.
