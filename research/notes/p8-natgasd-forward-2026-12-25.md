# P8: frozen forward scorer for the MAKER-819 natgas lead (2026-12-25)

Measurement only, no bot, no edge claimed. Script `p8-natgasd-forward-2026-12-25.py` (stdlib, `python3 -I`, reads `engine.panel` only), output `.out.txt`; blind re-implementation (a subagent given only the rule text, scipy fit in log s) `p8-natgasd-forward-blind-2026-12-25.{py,out.txt}`. Both tables agree on all 12 event-horizon rows to the cent (net, cost, rungs traded; c and s to 3 decimals).

## Rule (frozen before any recorded natgas close was scored; it is MAKER-819's "Wrong if" line made exact)
At h = 1, 2, 4 h before an event's close take the last recorded frame at or before close - h (skip if older than 30 min). Fit c, s to the interior two-sided mids (0.03 < mid < 0.97, at least 4 rungs, P(YES) = 1 - Phi((K-c)/s), least squares). Buy NO at 1 - yb on every rung with (K-c)/s >= 1.5 and mid < 0.15, size min(100, 0.5 x displayed YES-bid size), taker fee ceil(0.07 q p (1-p)). Settle on the print (YES iff print > K). One event is one bet. Verdict needs 12 recorded events; reopen only if losing events <= 1 of 12 and net per event > 0 after fees. Nothing tuned, one variant.

## Result so far (recorded frames only; 4 events: 12-21, 12-22, 12-23, 12-24)
| h | traded events | losing | net $ (fees included) |
|---|---|---|---|
| 1 | 4 | 0 | +21.40 |
| 2 | 4 | 0 | +45.61 |
| 4 | 2 | 0 | +25.20 |

All 36 traded rungs resolved NO. The three horizons of one event are nested: 4 independent bets, below the 12 the rule needs, so **no verdict**. A win here pays only the YES bid collected (about 1 to 2c a lot after fee) while a loss costs about 93 to 99c a lot: break-even loss rate about 1.7%, so 4 of 4 is nearly uninformative (p(0 losses in 4 | 1.7% loss rate) = 0.93).

## Defects and limits to remember
- **Depth is suspect:** displayed YES-bid size is exactly 500 on almost every rung (a few 515, 881, 882), so every trade hit the 100-lot cap after halving. A standing 500-lot placeholder would make the sizing fictional. Not checked against a fill.
- 319 of 642 rungs in the frames used are one-sided and excluded; no crossed book, no stale frame (frames 8 to 20 min before target).
- The fitted c at h = 1 sits within 0.002 to 0.022 of the print (3.134 v 3.134, 3.185 v 3.163, 3.186 v 3.180, 3.102 v 3.103); a 12-22 centre 2.2c over the print is the sort of miss a wing-NO seller is paid to take.
- 64 further natgas prints exist from the history backfill but with zero sizes and hourly quotes only; they are not scored here (MAKER-819 already did them, as a lead).
- Re-run after each new natgas daily settles: `python3 -I research/notes/p8-natgasd-forward-2026-12-25.py`. The 12-28 event (frames recorded, no print yet) enters on its own.
