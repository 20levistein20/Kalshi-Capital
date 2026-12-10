# P1-04 (macro-release tail NO): why the 8% duty cycle — and the idle cliff it is heading for

PM Mara Okonkwo-Lind, 2026-12-10 12:40 UTC (shift:P1:2026121012). Tool: `audits/macro_replay.py` replays the bot's
candidate filter (family, `max_res_days` 14, `no_entry_h` 12, band 4–15c, fee-aware `min_edge`) over every engine
snapshot in `data/snaps` (69 frames, Dec 9 01:36 → Dec 10 12:15 UTC). Output: `audits/macro_replay.out.txt`.

## Finding 1 — the 8% is fully explained; nothing is broken
- In 37 h the universe produced exactly **one** leg that passed every filter: `KXCPIYOY-26NOV-T3.8` (NO at 96c),
  a candidate from Dec 9 17:25 to Dec 10 01:02 UTC (close 13:29 − 12 h). Every other frame: 0 candidates.
- The order rested 17:21–19:46 and **filled 9 + 17 = 26 lots @ 96c** (fills 18:23 and 19:09 UTC). 26 × 0.96 + $0.03 fee
  = $24.99 = the market cap `min(limits.market_loss, 0.005 × equity $5,000)` = $25, so `room` < 25 lots = `min_qty`
  and it never reposted. Off from 19:46 = capped, not faulted. Fill edge at the book: 0.8c × 26 = **$0.21 expected**.
- Why the rest of the universe is dark: the Dec FOMC (`KXFED/KXFEDDECISION-26DEC`) closed Dec 9 18:55 and its legs
  were all < 4c or > 15c (a decided meeting); Nov CPI closes 13:29 today; every other ladder resolves > 14 days out
  (`res>14d`: 89–118 legs per frame).

## Finding 2 — the Referee will retire P1-04 for idleness on ~Dec 14 19:09 UTC (code; not to be rescued)
- `fund/referee.py:47`: quant idle = age ≥ 5 d, no fill for 5 d, no position, no orders. Last fill Dec 9 19:09.
  The CPI position settles today after the 13:30 print, leaving it flat.
- Next release inside its 14-day horizon: `KXPAYROLLS/KXU3-26DEC` (close Jan 8 13:29) enters on ~Dec 25. CPI Dec
  (Jan 13) on ~Dec 30. So from Dec 10 to ~Dec 25 it **cannot** quote, and the idle rule fires first.
- Jan ladders already list in-band tails today (12:15 frame): `KXCPI-26DEC-T0.2` 9c (+1.24c), `-T0.3` 6c (+0.68c),
  `KXCPIYOY-26DEC-T3.6` 9c (+1.24c) at 34 d to resolution; payrolls/U3 Jan legs nothing in band (U3 T4.1 at 18c).

## Decision
- **No rescue and no horizon mutant.** A `max_res_days` 35 mutant would trade, but the economics do not justify a new
  Deflated-Sharpe trial: the per-market cap (0.5% of equity) holds it to ~26–52 lots per leg at ≤ 1.2c edge, i.e.
  $0.2–0.7 expected per release, and its own kill test (≥ 150 settled fills over ≥ 10 releases) is unreachable at
  ~2 fills per release. Its THESIS already says "parked (not proven) if < 4 releases trade in 21 days"; the code
  will park it sooner. Lesson for the Bazaar: a release-calendar bot needs its entry horizon to span the longest
  gap between releases **plus** the 5-day idle rule, or it dies of the calendar, not of its edge.
- Allocation unchanged ($10,000 requested; rookie half until Dec 16) — irrelevant before the idle date.
- Next shift: confirm `KXCPIYOY-26NOV-T3.8` settles NO (Nov CPI YoY ≤ 3.8%) and record P1-04's single settled leg.
