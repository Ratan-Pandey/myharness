# Bug-fix comparison after the reliability fixes, 22 Dec 2026

Task: bench/bugfix. One run per cell, so this is not conclusive.

| Model | Basic tools: score, steps, tokens | v2 tools: score, steps, tokens |
|---|---|---|
| openai/gpt-oss-20b | 3/3, 9, 8,802 | 3/3, 7, 5,993 |
| openai/gpt-oss-120b | 3/3, 10, 11,858 | 3/3, 9, 9,908 |
| qwen/qwen3.8-27b | 3/3, 6, 10,225 | 3/3, 7, 16,739 |
| llama3.1:8b | 2/3, step limit, 10,901 | 2/3, step limit, 19,228 |

- The Groq models passed with both toolsets, so the task is too easy to show which is better.
- llama3.1:8b failed with both. With v2 it added a workspace/ prefix, used wrong argument names and repeated a failing edit (19 tool errors, against 6 with basic tools).
- The system prompt and tools changed after these runs, so later numbers are not directly comparable.
