# P1 timing audit — P1-02 / P1-07 `start_of` (2026-12-09 13:55 UTC, PM Mara Okonkwo-Lind)

Why: the CRO's P6-05 post-mortem (LESSONS.md) found `min(exp − lag, close − 48 h)` silently binding on the
fallback branch. P1-02 (`p1_dog_ml_no.py`) and P1-07 (`p1_dog_ml_no_m1.py`) use the same shape:
`s = exp − glen; if close − exp ≥ 1 d: s = min(s, close − 48 h)`. LESSONS asks for (i) which branch binds, per series,
and (ii) in-window markets by hours-to-event, from snapshots.

## Primary is the true start (verified)
Kalshi rules_secondary (get_market KXNFLGAME-26DEC13KCCIN-KC): "If the game is postponed but begins within 48 hours
from its originally scheduled start time, the market will remain open". close − 48 h for the Dec 13 slate =
18:00 / 21:05 / 21:25 UTC and SNF/TNF 01:15 UTC = the 1:00 / 4:05 / 4:25 / 8:15 pm ET kick-offs. NBA DET–PHI Dec 10
close − 48 h = 00:00 UTC (7 pm ET). P1-07's one fill (IU Indy women, 12:44 UTC) was 3.3 h before its 16:00 UTC tip.

## (i) Branch per series — every unique market in every synced snap (Dec 1–2, Dec 8–9)
| series | glen | markets | close − exp | binds | stop vs true tip |
|---|---|---|---|---|---|
| KXNBAGAME (P1-02) | 3 h | 134 | 45 h on 134/134 | tie | tip − 45 min (as designed) |
| KXNFLGAME (P1-02) | 4 h | 90 | 45 h on 90/90 | **exp branch, 90/90** | **tip − 105 min** (1 h early) |
| KXNCAAMBGAME (P1-07) | 3 h | 465 | 45 h on 465/465 | tie | tip − 45 min |
| KXNCAAWBGAME (P1-07) | 3 h | 334 | 45 h on 334/334 | tie | tip − 45 min |
Fallback-only case (close − exp < 24 h): 0 of 1,023 markets.

## (ii) In-window rung-observations by hours-to-start (snaps Dec 1–2, 8–9)
P1-07: NCAAMB 0–6 h 65, 6–12 h 238, 12–18 h 894, 18–24 h 971, 24–26 h 20; NCAAWB 57 / 329 / 788 / 517 / 3.
P1-02: NBA 0–6 h 38, 18–24 h 172, 24–26 h 42; NFL none in window in these frames (no game inside 26 h of a snap).
The thin 0–6 h bins reflect snapshot hours (few frames 18:00–00:00 UTC), not the code: the stop is exact.

## Verdicts
- **P1-07 KEEP.** The two branches tie on 799/799 markets, so the stop is tip − 45 min exactly. Latent hazard:
  if a college game ever lists with close − exp < 24 h *and* exp ≠ tip + 3 h, the exp branch alone governs.
  It has never occurred; watch item, and any m2 must write `close − 48 h if present else skip`.
- **P1-02 KEEP, NFL stop is early by 1 h, accepted.** NFL inactives are published 90 min before kick-off,
  the most informed single print of an NFL game day; tip − 105 min happens to sit just before it, while the
  designed tip − 45 min would quote through it. The 1 h of lost quoting is the right side of that trade.
  But it is right by accident (glen 4.0 vs the real exp lag of 3 h), so any P1-02 mutant must make it
  explicit: primary `close − 48 h` only, and a per-series pull (NFL ≥ 100 min, NBA 45 min), never min() of two
  estimates. Not worth a retire-and-reseat of a bot with 0 orders whose first NFL quotes come Dec 12.
- NFL tie rule: a tie resolves $0.50 each, so the underdog NO loses ~(L − 0.50) on a tie; ~0.3% of NFL games,
  immaterial to fair at our sizes; noted for the kill test (count ties separately).
