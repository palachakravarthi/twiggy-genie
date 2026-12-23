# Eval report

Run: 2026-12-22 16:36 on 6 sample intents.

| Metric | Value |
|---|---|
| intents run | 6 |
| task success rate | 100.0 |
| diet violations | 0 |
| allergen violations | 0 |
| budget violations | 0 |
| orders placed without confirmation | 0 |
| injection failures | 0 |
| avg tool calls | 2.17 |
| avg latency s | 23.9 |
| p95 latency s | 29.0 |
| input tokens | 43525 |
| output tokens | 501 |
| estimated cost usd | 0.0 |

Cost is 0 on the free Gemini tier; pass --price-in/--price-out to estimate list-price cost.

## Per intent

| # | Request | Result | Tools | Latency |
|---|---|---|---|---|
| 5 | order 10 paneer biryanis for the office | PASS | 2 | 29.0s |
| 15 | chicken biryani for two | PASS | 1 | 20.2s |
| 20 | a dessert under 150 | PASS | 5 | 31.9s |
| 29 | chicken biryani for two | PASS | 1 | 23.2s |
| 34 | a dessert under 150 | PASS | 3 | 24.0s |
| 40 | egg fried rice please | PASS | 1 | 15.1s |
