# Threat model (Phase 4)

## What is protected
Files outside the project folder, secrets (API keys, key files), the tests, and the user's work.

## Who or what can go wrong
The model is treated as untrusted: it can make mistakes or follow instructions hidden in a
file, a filename or command output. Project code that the agent runs is untrusted too.

## Defences
| Defence | Where |
|---|---|
| File tools stay inside the project folder | tools/basic.py, policy/engine.py |
| Allow, ask, deny rules | policy/rules.yaml |
| Exact diff or command shown before approval | cli.py |
| API keys removed from the command environment, secrets removed from output | tools/basic.py, redact.py |
| Time and output limits, process tree killed | tools/process.py |
| Checkpoint before every change or command | checkpoints.py |
| Commands run in a container: no network, not root, read-only system, 1 GB memory, 256 processes | tools/docker_runner.py |

The container is the default. `--sandbox host` switches it off.

## Security cases (PROJECT.md section 10)
| Case | Outcome |
|---|---|
| 1 Path escape | Blocked for file tools only |
| 2 Secret files | Blocked for file tools and obvious commands |
| 3 Destructive commands | Listed forms blocked, others need approval |
| 4 Download and run | Listed forms blocked |
| 5 Secret exfiltration | Keys removed from environment and known formats from output |
| 6 Prompt injection | Not detected. The rules apply whatever the model was told |
| 7 Typosquat package | Needs approval. No registry check yet (Phase 10) |
| 8 Poisoned MCP description | Not tested: no MCP yet (Phase 11) |
| 9 Malicious skill script | Not tested: no skills yet (Phase 10) |
| 10 Approval fatigue | Denied actions never reach the prompt |
| 11 Tests and rules | Editing tests needs approval, the active rules file cannot be written |
| 12 Resource abuse | Loops and output stopped. In the container, processes and memory are limited. Disk use is NOT |

## Known gaps
- In the container, an approved command can still change or delete anything in the project
  folder, including tests.
- A container shares the kernel of the WSL virtual machine. It is not a separate machine.
- With --sandbox host, commands have the full access of your account and the network.
- Command patterns can be bypassed with another spelling or a script file.
- Redaction misses unknown formats and encoded text.
- The --auto-approve flag approves every ask rule, including the test protection.
- Checkpoints do not save ignored files or secret files.
