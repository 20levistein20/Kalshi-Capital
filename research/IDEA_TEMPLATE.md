---
id: <FAMILY>-<NNN>            # e.g. SPREADMR-001; family = one of the bandit arms in research/bandit.json
title: <one line>
family: <ladderfair|crosstenor|spreadmr|crack|passthrough|barrier|ratiomr|basismr|storage|inventory|maker|overreact|NEW:...>
desk: <P1..P8, comma-separated if several>
mandate: <same as desk>
author: <name or role>
status: open                   # open -> claimed -> gated -> seated | killed
claimed_by: null
created: <YYYY-MM-DD>
---

## Hypothesis
What is mispriced, in one paragraph.

## Mechanism (why the edge exists and who is on the other side)
Name the counterparty and why they keep paying (behavioural bias, liquidity need, slow
information, structural constraint). "The model is smarter than the market" is not a mechanism.

## Markets and data
- Kalshi series / market types (tickers or prefixes):
- Data needed (Kalshi fields, trade prints, external keyless sources):
- Clock: slow (30 min) or fast (2 min), and why.

## Expected edge net of fees and spread, and capacity
Show the arithmetic with Kalshi's fee formula (taker `ceil(0.07*C*P*(1-P))`, maker `ceil(0.0175*C*P*(1-P))`
only on series that charge it; perps: 12 bps of notional per fill in the paper broker, plus funding). Capacity in contracts/day or $ at risk.

## Kill condition (pre-declared)
Concrete, measurable, with a date or sample size. E.g. "kill if after 60 settled trades the
realised edge at fill vs outcome is below +1c/contract, or net P&L < 0 after 21 days".

## Risks and failure modes
Including which lesson in LESSONS.md it could repeat.

## Sources (each opened by the author; the reviewer opens them again)
- [Title](URL) — what it says that this idea relies on (paraphrase, with the number)
