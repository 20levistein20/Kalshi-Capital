# P8 gold / silver / copper: where do >=4-tick books live? (2026-12-26)

Script: `research/notes/p8-gold-ticks-2026-12-26.py`. Full output (every number below is copied from it): `research/notes/p8-gold-ticks-2026-12-26.out.txt`.
Read only; panel.frames (recorded, 290 frames, 2026-12-19 23:36 to 12-26 03:27 UTC, 30-min cadence) and panel.history_frames (2023 hourly frames, 2026-09-25 to 12-19) are kept SEPARATE. No event is in both sources.

## Definitions / assumptions
- Lead = (close - frame ts) h, evaluated only >= 12 h. Valid rung = yb and ya present, yb>0, ya<1, ya>yb. width = round((ya-yb)*100). Nearest rung = mid in [0.30,0.70] closest to 0.50 (tie -> lower strike). Wings = mid 0.05-0.30 and 0.70-0.95; tails (<0.05, >0.95) memo only.
- Events = distinct `event` ids. n(events) beside every share; < 10 events = UNINFORMATIVE.
- Perp-flat condition NOT evaluated (not part of the data pulled): every count below is an upper bound for P8-05.
- "Windows/day" = 30-min recorded frames (48/day) rescaled by the observed share.

## Gold KXGOLDD, nearest-50c rung (share of frames with width >= 4; events with >=4 ever / events)
| source | lead | frames | events | w1/w2/w3/w4/w5/w6+ | share>=4 | events >=4 ever |
|---|---|---|---|---|---|---|
| recorded | 12-24h | 92 | 4 | 64/18/6/3/1/0 | 4.3% | 2/4 UNINFORMATIVE |
| recorded | 24-48h | 78 | 4 | 11/22/32/10/2/1 | 16.7% | 3/4 UNINFORMATIVE |
| recorded | 48+h | 28 | 1 | 4/6/15/3/0/0 | 10.7% | 1/1 UNINFORMATIVE |
| history | 12-24h | 527 | 44 | 282/144/60/20/0/21 | 7.8% | 20/44 |
| history | 24-48h | 645 | 44 | 114/121/165/241/0/4 | 38.0% | 42/44 |
| history | 48+h | 361 | 10 | 77/106/124/45/6/3 | 15.0% | 9/10 |

Silver (second table; full tables in the out file): recorded 6.5% / 34.8% / 50.0% (12-24 / 24-48 / 48+ h; 4, 4, 1 events, UNINFORMATIVE); history 12.3% (45 ev) / 62.2% (45 ev) / 20.8% (11 ev). Copper (extra): recorded 23.5/58.2/46.7%; history 67.5/81.5/78.4%.

## Key structure found (supplement 2b, not asked but it changes the answer)
The 24-48 h bucket mixes two listing regimes: ladders listed 36 h before close (34 gold history events, 3 recorded) and 84 h before close (10 history, 2 recorded). For the 36 h regime, the nearest gold rung is >=4 wide in 44.6% (lead 24-30 h) and 55.7% (30-36 h) of history frames (34 events; >=4 ever in 28 and 30 of them), i.e. in the first hours after listing; recorded 3 events: 50.0% and 18.2% (UNINFORMATIVE). At 12-24 h lead it falls to 12.8% / 4.9%. In the 84 h regime gold is 0-8% at 12-24 h and 3-42% at 24-84 h (10 events, 60 frames per bin). Silver in the 36 h regime: 88.1% / 90.8% at 24-30 / 30-36 h (history, 34 events). Widths are almost all exactly 4, with w=5 nearly absent (gold history 24-48 h: 241 w=4, 0 w=5), which looks like a fixed-width quoted book (an incumbent maker's width: UNVERIFIED, no depth or owner in the data).

## (2) All rungs, gold (share of rung-frames >= 4; wings are where the 4+ books live)
| source | band | lead | rung-frames | share>=4 | events (with >=4 ever) |
|---|---|---|---|---|---|
| history | central | 12-24h / 24-48h / 48+h | 2649 / 3563 / 2281 | 10.0% / 44.8% / 17.6% | 44 (36) / 44 (43) / 10 (10) |
| history | wings | same | 6039 / 7939 / 5046 | 21.4% / 68.2% / 63.8% | 44 (43) / 44 (44) / 10 (10) |
| recorded | central | same | 338 / 266 / 62 | 1.8% / 11.7% / 4.8% | 4/4/1 events, UNINFORMATIVE |
| recorded | wings | same | 869 / 806 / 150 | 1.8% / 17.1% / 4.7% | 4/4/1 events, UNINFORMATIVE |
Silver and copper bands: out file.

## (3) Persistence (recorded only)
Gold: P(nearest >=4 at next frame | >=4 now) = 31.6% (n=19 transitions, 4 events, UNINFORMATIVE); same rung 26.3% (5/19); baseline entry P(>=4 next | <4 now) = 7.0% (n=172). Silver 40.4% (n=52, 5 events); copper 60.3% (n=68, 5 events). All UNINFORMATIVE. A gold >=4 nearest quote lasts roughly 1-2 frames on this thin sample.

## (4) Conclusion: can a flat-perp >=4-tick 10-lot maker find gold quotes?
Yes, but not where P8-05 looks. In RECORDED frames the nearest gold rung is >=4 wide in 20 of 230 frames (8.7%, 5 events; 4 of them had it at least once): about 4 windows/day on the nearest rung, ~7/day on any central rung, ~15/day on any rung with mid 0.05-0.95 (gold full days 12-20..12-23: nearest 0, 2, 8, 6 frames of ~46; any 0.05-0.95 rung 28, 8, 14, 13). These are clustered in the first hours after a 36 h-life ladder lists (lead 24-36 h) and in the wings; at 12-24 h lead the nearest gold rung is almost never >=4 wide (4.3% recorded, 7.8% history). Silver is wider (nearest >=4 in 53 of 227 recorded frames, about 11 windows/day). The earlier committee note ("never >=4 at >=36 h lead, 21 frames") is not contradicted by the recorded 36+h gold frames (49 frames, 2 events, 6.1%) but the history shows 15.0% at 48+ h (10 events), so "never" is not supported at that sample size. The perp-flat filter, the incumbent's size, and whether a 10-lot posted inside a 4-wide book fills are all unverified here.

## Data defects / caveats
- History = one closing quote per hour per rung, only rungs with a candle that hour, sizes 0: cannot show spread dynamics; stale closing quotes of untraded hours may inflate widths; rungs per event-frame 23.7 (history) vs 13.3 (recorded) for gold.
- Rungs with one side missing: gold recorded 415 of 3482 evaluated, history 8317 of 44732 (excluded). No sentinel, locked/crossed, duplicate, tick or consistency defects found (all counters 0). Event-frames with no rung mid 0.30-0.70 were excluded from nearest tables (gold recorded 32, history 1). Ties for nearest: gold recorded 2, history 71.
- Recorded sample is 5 events per series; 1 gap of 47 min (excluded from persistence); first/last day partial; days 12-24/25 have fewer evaluable frames (reason UNVERIFIED).
- Nearest-rung frames overlap in time within an event (autocorrelated), so frame-share CIs are far too narrow; the event counts are the honest n.

## Reproduce
```
cd /home/claude/kalshi-capital
python3 -I research/notes/p8-gold-ticks-2026-12-26.py > research/notes/p8-gold-ticks-2026-12-26.out.txt
```
(runtime ~5 s; needs only engine.panel and the synced data/.)
