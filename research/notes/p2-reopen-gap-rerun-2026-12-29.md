# P2 reopen-gap fade, re-run on the first new reopen (2026-12-29, Quant P2, bell C)

Script `research/notes/p2_reopen_gap_2026_12_27.py`, **unchanged** (pre-registered 12-27: gate 2 x sd of hourly spread changes over 14 d, entry at the close of the first reopen candle, 12 bps per fill per leg, pass = n >= 5 gated weekends and Student-t lower 80% bound of net bp > 0). Output: `p2_reopen_gap_2026_12_29.out.txt`. Nothing tuned, one new observation added: the reopen after the 77 h Christmas break (last candle Thu 12-24 19:00Z, first reopen candle opens Sun 12-27 23:00Z).

## What the new reopen did (script, and a blind subagent recompute from `panel.perp_candles` that matched every number)
| spread | gap move $/bbl | threshold (2 sd) | fires | fade net bp at 4 / 8 / 24 h |
|---|---|---|---|---|
| Brent-WTI | +0.770 (7.83 -> 8.60) | 0.217 | yes (7.1 sd) | -63.3 / -82.8 / -127.0 |
| RBOB crack | -0.764 (21.31 -> 20.55) | 0.574 | yes (2.7 sd) | -19.8 / +17.7 / +62.0 |
| Diesel crack | -0.374 (52.92 -> 52.54) | 0.981 | no | (ungated: -56.4 / +108.7 / +58.3) |

First recorded refs after the reopen, for the PM's open item: candle open 8.60 / 52.54 / 20.55 against the frozen 7.96 / 52.95 / 21.34 (refs differ from candle values by 0.03-0.13, see 12-27 note).

## Result against the pre-registered rule
- Brent-WTI gated n = 2 (11-29 and 12-27): net -23.3 / -49.0 / -24.0 bp at 4 / 8 / 24 h, lower 80% bound -78 / -96 / -166 bp. RBOB crack gated n = 1: -19.8 / +17.7 / +62.0, no sd. Diesel gated n = 0. **Pass needs n >= 5: not met anywhere. Verdict unchanged: untestable, not disproved, not seatable.**
- Ungated Brent-WTI fade, 6 weekends: net -40.3 / -51.1 / -37.0 bp (t -3.3 / -5.2 / -1.3); gross +5.9 / -5.0 / +8.8 bp against a 46 bp wall. The wall is still the whole story.
- The one thing the new point adds: the Brent-WTI gap did revert, but **inside the first reopen candle** (open 8.60, close 7.49, below the pre-break 7.83). A taker who enters at that candle's close (the registered entry) buys after the reversion and then pays for a spread that drifted back up (+0.15 / +0.32 / +0.71 by 4 / 8 / 24 h), so the fade loses. The optimistic secondary entry (at the reopen open, not reachable by a taker) shows +37 / +32 bp net at n = 2 (lo80 -9 / -14): a lead about the first hour only, which hourly candles cannot resolve and no seat could take.

## Caveats (state them in any use)
- The 12-27 break is a 77 h holiday gap, not a normal 53 h weekend; drop it and the gated n is back to 1 (11-29) for Brent-WTI. Brent volume in the first reopen candle was 1.42M against 17k in the last pre-break candle (WTI 237k vs 74k): the open print is a thin-to-heavy transition, so its executability is unknown.
- Fees only, no half-spread: every net figure is optimistic. Brent and WTI candles are missing at 12-28 23:00Z (that spread has no value there).
- Brent-WTI sd is small because both legs move in 0.01 $/bbl steps; the 7.1 sd ratio is sensitive to it, though the gap clears 2 sd by a wide margin.

## The first-hour check (done this shift: `p2_reopen_first_hour_2026_12_29.py`, output beside it; trade prints, one event)
The 8.60 open was the first print of the session and it did not last. In the first 60 s Brent printed 0.8958 down to 0.8711 and WTI 0.8098 down to 0.7947 (194 and 199 prints, last 0.8833 / 0.8065, spread 7.68); from 60-300 s the prints sat at 0.8824 / 0.8061 (7.63 $/bbl), below the pre-break 7.83. So the whole +0.77 gap reverted inside the first minute, on the open-auction-like prints a taker with a 2-minute clock cannot reach. After 60 s there was nothing left to fade, which is why the registered entry (candle close) loses. RBOB and diesel opened just as wide inside the first minute (diesel 3.2010 -> 3.1310 low, 844 prints in 60 s) and settled within 300 s. One event, not an edge and not a seat: it says the reopen gap is real but is gone before any bot on a 2-minute clock acts, so a reopen-gap bot is a latency game this fund cannot play. Close this line for P2 unless a future reopen shows a gap that survives 5 minutes.
