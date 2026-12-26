# Price extraction evaluation

Command: `python -m evals.run`  
Run at: 2026-12-26T15:11:28+00:00  
LLM: not run

## Real pages: 1 labelled

**Too small to draw conclusions:** 1 labelled real page(s), and at least 30 are needed. The ranges in brackets show how uncertain each number is.

| Approach | Precision | Coverage | Wrong-price rate | LLM call rate | Median latency | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Structured data | 100% (21% to 100%) | 100% (21% to 100%) | 0% (0% to 79%) | 0% | 34.8 ms | 0 / 0 | $0 |
| Selectors | 100% (21% to 100%) | 100% (21% to 100%) | 0% (0% to 79%) | 0% | 27.0 ms | 0 / 0 | $0 |
| Text patterns | 100% (21% to 100%) | 100% (21% to 100%) | 0% (0% to 79%) | 0% | 26.8 ms | 0 / 0 | $0 |
| Voting, no LLM | 100% (21% to 100%) | 100% (21% to 100%) | 0% (0% to 79%) | 0% | 75.8 ms | 0 / 0 | $0 |
| Voting with LLM | not run | not run | not run | not run | not run | not run | not run |

## Synthetic pages: 9 labelled

Written by hand to cover known situations. They show what the code does, not how often it is right on real pages.

| Approach | Precision | Coverage | Wrong-price rate | LLM call rate | Median latency | Tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Structured data | 12% (2% to 47%) | 89% (56% to 98%) | 78% (45% to 94%) | 0% | 0.2 ms | 0 / 0 | $0 |
| Selectors | 100% (65% to 100%) | 78% (45% to 94%) | 0% (0% to 30%) | 0% | 0.2 ms | 0 / 0 | $0 |
| Text patterns | 100% (65% to 100%) | 78% (45% to 94%) | 0% (0% to 30%) | 0% | 0.1 ms | 0 / 0 | $0 |
| Voting, no LLM | 100% (21% to 100%) | 11% (2% to 44%) | 0% (0% to 30%) | 0% | 0.5 ms | 0 / 0 | $0 |
| Voting with LLM | not run | not run | not run | not run | not run | not run | not run |
