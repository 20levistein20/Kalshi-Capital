# P5 quant, 2026-12-30 (bell A): three scheduled re-runs, nothing seated

Desk P5, Quant. Paper only. Read-only on `data/` (frames through `engine.panel` and `data/snaps`); nothing under
`engine/ fund/ config/ scripts/ tests/ data/` touched; no Kalshi account tool; no network. Every script below is an
existing, already committed one, run unchanged (no parameter, no new variant), so no new "tried" count is added.
Raw outputs sit beside this note. All three were due by the notes of 12-26 to 12-29.

## 1. BARRIER-504 re-open test (model-free bounds between path markets and terminal ladders): NOT MET, stays rejected
`python3 research/notes/barrier_bounds_scan.py` on **486 frames, 12-19 23:36Z to 12-30 07:59Z** (the idea's own re-open test
asked for 200 further consecutive frames including one after 12-28 00:00Z and at least 5 frames with an exact-tier lock
netting >= +0.5c with >= 100 lots on both legs). Output: `p5-bounds-rescan-2026-12-30.out.txt`; the run is deterministic
(a second run diffs identical).
Exact tier, every family, all underlyings pooled (pair-frames compared / gross > 0 / net > 0 at the lots shown):
- i path-max vs terminal ladder: 5,369 / 0 / 0.
- ii-s strike monotonicity inside a path event: 4,881 / 0 / 0.
- ii-t strike monotonicity inside a terminal ladder: 446,798 / 19 gross (18 pairs, 16 frames) / 0 net.
- ii-w wider window vs narrower: 373 / 0 / 0.
- iv path-min YES + terminal YES, same strike: 1,648 / 20 gross (2 pairs) / net > 0 in 4 frames (5 pair-rows), $1.04 in all,
  none at >= 100 lots: KXAAAGASMINM 3.30 (YES 0.15) + KXAAAGASM 3.30 (YES 0.82), cost 0.97, 42 lots 12-23 13:11Z, 43 lots
  13:41Z, 27 lots 12-26 18:49Z (a second AAA pair, a repeat of the same two markets on three frames of two different days:
  a small, real, recurring lock, about $0.5 a time, capacity far under the 100-lot bar); KXDIESELMINY T4.90 + KXDIESELMON
  T4.90, 10 lots 12-23 13:11Z and 1 lot 12-24 18:17Z. No such frame after 12-26 18:49Z in 4 days.
- iv with the terminal strike below: 10,656 / 4 / 1 frame, $0.14, 1 lot level.
Frames with a net >= +0.5c lock at >= 100 lots on both legs: **0** (needed 5). Inexact tier (other source, WTI ICE): WTI
HIGHM T90 vs KXWTIDIRY T90 shows 22 depth-net frames, $3.05, one pair, one event, a different settlement source (not a lock).
Verdict: BARRIER-504 stays rejected; the quoters do read each other. Nothing to build.

## 2. Decided-barrier scan on today's frames (the 12-26 scan, unchanged): the natgas prediction stands
`p5-decided-barrier-scan-2026-12-26.py` copied to scratch with only its ROOT line changed (output:
`p5-decided-scan-rerun-2026-12-30.out.txt`, 486 frames, 8,328 touched row-frames, 34 touched rungs of 10 events).
- Oil, Brent, copper, silver, gold, natgas LOWM, silver LOWM: every touched rung the book quotes sits at yes_bid 0.95 to
  0.99, no ask (decided; nobody sells). Exception that explains itself: KXGOLDLOWM T3600 shows yes_bid 0.21, no ask. The
  gold terminal ladders (KXGOLDD, W, MON) centre at about $3,566 now and the perp ref is 3.5619, so gold is BELOW 3600 today
  and has closed below it in 57 hourly perp candles of the window; the 0.21 is a low-ball resting bid with the sell side
  empty (the quote history shows ask None since 12-24 20:19Z), not a view that the rung is open. Unbuyable, no edge. The one-candle
  perp low 3.505 (12-23 23:00Z, close 3.6224) is a wick; it is not what decides T3600 any more.
- KXNATGASHIGHM T3.7 (perp record 4.00, +8.1%) now bid 0.02 / ask 0.09, T3.8 ask 0.04, T3.9 ask 0.02: the 12-26 prediction
  ("resolve NO on 01-01 despite the perp record") is unchanged and is still the one to read after the print.
- Predictions filed now, before any outcome: all touched oil, Brent, copper, silver, gold and natgas-LOWM rungs above
  resolve YES; KXGOLDLOWM T3600 resolves YES; KXPALLADIUMHIGHM T950 (margin 0.4%, flagged stale_ref) is unsure, read it as
  a thin-margin case.
- Coverage note for the 01-01 scorer: KXPALLADIUMHIGHM and KXPLATINUMLOWM have 0 rung rows in the sampled frames
  (`score_extrema.py --dry-run`): the engine records only one palladium HIGHM rung and no platinum HIGHM/LOWM rungs, so those
  two events drop out of the score; nothing to change.

## 3. BARRIER-511 (stale-book taker on KXGOLDHIT / KXSILVERHIT): a third episode, and it did not converge
`research/notes/code/p5_race_convergence_2026_12_29.py` unchanged on 480 gold and 248 silver frames, through 12-30 07:59Z
(`p5-race-convergence-2026-12-30.out.txt`). Beta of the market's change on the martingale's: 2 h pooled +0.70 (n 188),
6 h +0.85 (64), 24 h +0.98 (17): the quotes lag the model and do not hold another view (12-29: +0.70 / +0.85 / +0.98).
Episodes with |R| >= 0.10, R six hours later:
- gold 12-24 08:05Z: R +0.130 -> +0.045 at 6 h (closed 66%), +0.060 at 72 h.
- silver 12-29 16:07Z: R -0.108 -> -0.036 at 6 h (closed 67%).
- **gold 12-29 18:42Z: R -0.101 -> -0.130 at 6 h (did NOT close; it widened by 29%)**, 24 h not yet recorded. P5-02 bought
  5 YES KXGOLDHIT 3500V3850 at 0.75 at 17:41Z, inside this episode; its fair was 0.846 (F) against a market of 0.745.
Count: 3 episodes (kill rule needs 10; two are on one metals factor and one of the three is a miss). The silver book moved
from 0.52/0.53 to 0.72/0.78 at 20:15Z and has since drifted to 0.66/0.72 (mark only, F 0.665 to 0.777): the 20 YES at 0.53 are
in profit on the bid and unsettled. No seat; the 12-29 decision stands.

## Next
12-31 04:59Z: AAA monthly and yearly closes (predictions in `p5-aaa-endgame-2026-12-29.md`: MINM 3.30 NO, MINY 4.90 YES).
12-31 19:30Z and 01-01 05:00Z: `score_extrema.py --score` and `score_touch.py --score` unedited, then read the natgas touched
stratum and the gold T3600 prediction above. Re-run `p5_race_convergence_2026_12_29.py` when the gold 12-29 episode has its
24 h reading (12-30 18:42Z).
