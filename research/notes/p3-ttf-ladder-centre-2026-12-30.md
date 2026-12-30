# TTF and natgas weekly / month-end ladders: where the print lands against the ladder's own centre (P3 quant, 2026-12-30)

Pre-registered before any z was computed: `p3-ttf-ladder-centre-2026-12-30.prereg.txt`. Script (read-only, `python3 -I`, repo root):
`p3-ttf-ladder-centre-2026-12-30.py [maxspread]`. Outputs: `.out.txt` (prereg spread 4c) and `.spread10.out.txt` (the one deviation, 10c).
Frames: Kalshi's hourly history (closing quotes, size 0, no perps) plus recorded frames; z = (print - c)/s from the shared normal fit
(`storage-319-fit.py`), one observation per event per lead. Variants run: 1 (spread cap 0.04 -> 0.10, TTF only needed it; NATGASW/MON are
near-identical at both caps). Cells looked at: 5 series x 5 leads = 25.

## Findings
1. **Under the pre-registered 4c spread rule TTF is untestable.** KXTTFD history quotes are 7 to 9c wide for at least 80% of rows (the 10th to 80th percentiles run 7-9c); only 42 of 2,869
   in-window rows pass 4c, 2,283 pass 10c, and ladders carry 3-8 usable rungs. So **a taker on TTFD pays about 4c of half-spread plus the fee on every
   contract before any model edge**: the first number any TTF bot must clear.
2. **KXTTFD (18 events with a print), 10c cap, lead 6 h: n 10, mean z +1.06 (t +1.39), rms z 2.53; 12 h n 8 mean +1.49 (t +1.91), rms 2.54;
   3 h n 11 mean +0.85, rms 2.24; 24 h n 14 mean +0.50, rms 1.69.** Claim A (|t| >= 2.5 at two adjacent leads, same sign in both halves, n >= 15)
   FAILS (max t 1.91, halves disagree: half 1 +2.07 / half 2 +0.06 at 6 h). Claim B (rms outside 0.80-1.25 at two adjacent leads, n >= 15) is **not
   met on n** (n 8-14), though the point estimates are far outside.
3. **The TTFD width is two events, not a trend.** 11-11 (z +4.57) and 11-12 (z +6.21) had the ladder centred 9.5 and 12.8 EUR/MWh under the print
   six hours out (a 10-14% miss; cause not investigated: roll, stale quotes or a real gap, all unknown). Removing them: 8 events, mean z about 0.00, **rms z 0.74**.
   That second look is POST HOC (look count now 26) and descriptive only. It says the late-Nov / Dec ladder is, if anything, a little wide, like the natgas daily
   (rms z 0.61 at 1 h, `p3-ladder-calibration-history-A-2026-12-25.md`).
4. **KXNATGASW (17 events): the weekly ladder is too wide, like the daily.** rms z 0.75 at 24 h (n 16, mean -0.17), 0.84 at 12 h (n 14), 0.62 at 6 h (n 9);
   mean z within +-0.2 (no centre bias). The width rule is met at 24 h only (the one lead with n >= 15), so it is not a claim by the prereg. It
   fits the calibration scan's shoulder cells on the same series (`calibration.py --history --no-write --series KXNATGASW`: YES 90-100c and NO 0-10c
   at 2-6, 6-24 and 24-72 h each +1.9 to +2.3c a contract net of fee, 17-18 events, t 7-15, **0 losing events**, tagged "unproven": no loser yet).
   A too-wide ladder prices its wings too high, so buying the near-certain side collects the excess; the two measurements agree on the direction.
   A break-even loss share at about 95c and +2c is roughly 2%: 17 wins in 17 cannot rule that out (95% upper bound on the loss rate about 16%).
5. KXNATGASMON (4 events) and KXTTFW (4) and KXTTFMON (1): too few to say anything; month-end rms z 0.3 at 24 h on 4 events is not a measurement.

## Verification
A blind subagent rebuilt the table from `panel.history_frames` / `panel.prints` without reading my files. **Matches to 3 dp:** KXTTFD 12 h, 6 h, 3 h (n 8 / 10 / 11,
mean z +1.485 / +1.064 / +0.848, rms 2.538 / 2.528 / 2.237), all ten 6 h per-event z values, and rms 0.740 without 11-11 and 11-12. **Differs:** event counts at KXTTFD 24 h
(12 against my 14: mean +0.53 / rms 1.79 against +0.50 / 1.69) and KXNATGASW 12 h and 6 h (n 13 and 5 against my 14 and 9; rms 0.73 / 0.79 against 0.84 / 0.62).
Cause: I fall back to the nearest frame that PASSES the fit within 1 h, the subagent takes the single closest frame and drops the event if it fails. Both are
defensible; the 6 h natgas weekly cell is the fragile one (n 5 to 9). KXNATGASW 24 h agrees (n 16, rms 0.745 against 0.74).

## What this changes for P3
- No TTF model or bot: the half-spread cost alone is about 4c, the ladder is not told apart from calibrated in the last 8 events, and the perp TTF candles run only
  from 12-22 (100 hours), so a perp-based fair cannot be tested.
- No seat from the weekly shoulder: 17 events with no loss is what a 2% loss rate looks like most of the time. Forward test only: KXNATGASW closes 12-31 22:00Z onward.
  Score each close with `calibration.py --history --no-write --series KXNATGASW` (shoulder cells) and this script; kill if any of the next 8 closes loses a shoulder rung
  at 90c+ AND the pooled net is then below +1c; consider a capped Rookie only after 25 events with the loss share's 95% upper bound under 12%.
- Caveats: history frames are one closing quote an hour, sizes unknown, 8c TTF spreads make candle asks pessimistic or stale; early-November TTF may be a different regime.
