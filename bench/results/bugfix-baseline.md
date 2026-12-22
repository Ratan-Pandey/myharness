# Bug-fix baseline, first attempt (basic tools), 21 Dec 2026

| run | score | notes |
|---|---|---|
| gpt-oss-20b | 2/3 | crashed on a malformed tool call |
| gpt-oss-20b no-gate | 1/3 | broke pricing.py, rate limit |
| gpt-oss-120b | 1/3 | wrote diff markers into pricing.py, rate limit |
| qwen3.8-27b | 3/3 | fixed, then rate limit |
| llama3.1:8b | 2/3 | described the fix, never applied it |

Not a fair comparison: rate limits and crashes ended runs early. Rerun after the reliability fixes.