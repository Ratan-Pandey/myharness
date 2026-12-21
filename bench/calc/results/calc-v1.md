# Calculator comparison v1

Task: `bench/calc/prompt.txt`. Checker: `bench/calc/check.py`. Date: 21 Dec 2026.

| run | model | checker score | steps | tokens in | tokens out | model s | tool errors | nudges | notes |
|---|---|---|---|---|---|---|---|---|---|
| gptoss20b-1 | openai/gpt-oss-20b | 5/5 | 6 | 4866 | 1371 | 5.3 | 0 | 2 | two false-alarm nudges |
| gptoss20b-2 | openai/gpt-oss-20b | 5/5 | 3 | 1951 | 604 | 2.3 | 0 | 0 | |
| gptoss120b | openai/gpt-oss-120b | 5/5 | 3 | 2005 | 547 | 2.3 | 0 | 0 | |
| qwen27b | qwen/qwen3.8-27b | 5/5 | 6 | 6548 | 715 | 6.0 | 0 | 1 | one false-alarm nudge |
| llama8b | llama3.1:8b (local) | 5/5 | 2 | 1046 | 239 | 54.4 | 0 | 0 | local, CPU only |

## Findings
1. Every model passed, so this task cannot tell models apart. A precise prompt let even the local 8B model pass.
2. The completion check fired on correct output ("Error: division by zero" is the requested behaviour), costing about 2,500 to 4,500 extra tokens in two runs without changing the result.
3. The local 8B model spent 54 s waiting on the model, against 2 to 6 s on Groq.
4. The same model took 6 steps in one run and 3 in another, so benchmarks need repeated runs.