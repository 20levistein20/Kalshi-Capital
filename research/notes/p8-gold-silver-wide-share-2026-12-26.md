# P8: gold and silver daily ladders, nearest-to-the-money rung at >= 4 ticks (2026-12-26)

Script `research/notes/p8-gold-silver-wide-share-2026-12-26.py` (stdlib, `python3 -I`, deterministic), full output `...out.txt`.
Nearest rung = two-sided rung whose yes mid is closest to 0.50 (tie: lower strike); wide = (ya - yb) / tick >= 4; lead = hours to close.
Cells never mix sources. rec = 295 recorded 30-min frames (12-19 23:36Z to 12-26 06:02Z), real sizes. hist = 2,191 hourly candle frames
(09-18 to 12-19), closing bid/ask of the hour only, sizes unknown. Cells under 10 close days are marked u (uninformative).

## Answer (share of (frame, event) observations; events = close days with frames in the cell)

| cell | lead >= 12 h | lead >= 24 h |
|---|---|---|
| gold hist, no perp condition | 22.8% (388/1702, 49 ev) | 30.6% (341/1114, 49 ev) |
| silver hist, no perp condition | 36.3% (635/1750, 49 ev) | 47.8% (555/1162, 49 ev) |
| gold hist, flat-proxy gate (frames from 11-27) | 19.2% (46/239, 11 ev) | 24.2% (39/161, 11 ev) |
| silver hist, flat-proxy gate | 31.4% (91/290, 12 ev) | 38.2% (79/207, 12 ev) |
| gold rec, no perp condition | 9.8% (23/235, 5 ev) u | 13.3% (19/143, 5 ev) u |
| silver rec, no perp condition | 23.3% (54/232, 5 ev) u | 34.3% (48/140, 5 ev) u |
| gold rec, P8-05 gate (flat + 5-row hold, or shut) | 9.3% (7/75, 5 ev) u | 10.9% (6/55, 5 ev) u |
| silver rec, P8-05 gate | 26.2% (21/80, 5 ev) u | 31.0% (18/58, 5 ev) u |

- Same hist window without the gate (frames from 11-27, state known): gold 17.2% / 23.7%, silver 30.8% / 40.3%. The gate moves the share by +2.0 / +0.5 (gold) and +0.6 / -2.1 (silver) points.
- By lead, hist, no gate: gold 12-24 h 8.0%, 24-36 h 44.4%, >= 36 h 15.3% (11 ev); silver 13.6%, 71.6%, 23.6% (12 ev). Event-mean share >= 24 h: gold 44.0%, silver 73.5% (frame share is diluted by Monday events listed 83 h out).
- Drift (hist, 24-36 h, by close month): gold 55.0% (Sep, 5 ev u), 58.8% (Oct, 17), 37.6% (Nov, 16), 27.3% (Dec, 11); silver 75.0%, 79.9%, 68.7%, 62.1%. rec December: gold 18.8% (4 ev u), silver 31.7% (4 ev u). Two-sided rungs per ladder frame at >= 12 h by month: hist 18 to 27, rec 10 to 13 (12-24 h lead 16 to 18).
- Width: hist wide frames are exactly 4 ticks in 89.7% (gold) and 95.4% (silver); >= 5 ticks: gold 2.4%, silver 1.7% of all lead >= 12 h frames. rec: 73.9% and 100% exactly 4.

## (2) Fixed quote or moving market

- Hist pairs (same rung, next hour) where the perp's hourly close moved by more than one rung spacing (median strike spacing: gold $10, silver $0.25): (yb, ya) unchanged in 0 of 15 gold pairs (8 ev, u) and 0 of 25 silver pairs (10 ev, u). Moved by > 0.25 spacing: 0 of 25 gold (10 ev, u), 0 of 72 silver (12 ev). rec: > 1 spacing 0 of 2 gold, 0 of 1 silver; > 0.25 spacing 0 of 14 gold (3 ev), 0 of 16 silver (3 ev). Perp values exist for hist only from 11-26, so these pairs cover 23 close days.
- Unchanged (yb, ya) over all pairs, no perp needed: hist wide 9.4% gold (383 pairs, 49 ev), 7.4% silver (625, 49 ev); hist narrow (< 4 ticks) 11.2%, 11.7%. rec wide 4.3% (23 pairs, 4 ev), 11.1% (54, 5 ev); rec narrow 22.9%, 20.5%.
- Longest run of an unchanged 4+ tick nearest-rung quote: hist gold 4.0 h (perp range 0.07 spacing), hist silver 2.0 h; rec 1.0 h. Most common (yb, ya) of wide frames: 0.46/0.50 is 14% of hist gold wide frames (55 of 388); 0.49/0.53 is 13% of silver (81 of 635); the top pairs run from 0.45/0.49 to 0.51/0.55.
- Reading: the 4-tick width repeats, the level follows the perp (bid and ask move together). No fixed anchor quote.

## (3) Realised cost, 4+ tick nearest rung, lead >= 12 h, gate = flat-proxy (hist) or P8-05 gate (rec); |change in rung mid|, cents. Half spread 2c; P8-05 quotes one tick inside the bid, so its edge to the mid at a 4-tick spread is 1c.

| cell | next 1 h med / p90 (n, ev) | next 3 h med / p90 | to last quote (median lead 3-4 h) | to settlement payout |
|---|---|---|---|---|
| gold hist gated | 1.5 / 19.1 (45, 11) | 4.2 / 31.7 (46) | 45.0 / 50.5 | 49.5 / 53.0 |
| silver hist gated | 3.0 / 12.7 (87, 12) | 6.7 / 21.5 (86) | 47.0 / 51.0 | 50.0 / 53.0 |
| gold hist ungated | 3.0 / 13.4 (383, 49) | 5.0 / 22.0 | 45.5 / 50.5 | 49.2 / 53.0 |
| silver hist ungated | 3.0 / 14.0 (625, 49) | 6.0 / 22.0 | 45.5 / 50.5 | 50.0 / 53.0 |
| gold rec gated u | 2.0 / 5.9 (7, 3) | 7.5 / 10.9 | 29.5 / 48.7 | 49.0 / 51.2 (5) |
| silver rec gated u | 1.5 / 6.0 (21, 5) | 3.5 / 14.5 | 43.5 / 50.5 | 48.0 / 55.6 (15) |

Share of 1-h changes above 2c: hist gated gold 44.4%, silver 52.9%; hist ungated 59.5%, 59.2%; mean 1-h |change| 5.4 to 6.4c (gated and ungated, both metals). The numbers are magnitudes, not signed fill losses: no maker fill is simulated here.

## (4) Independent events per cell
hist ungated 49 gold, 49 silver (>= 12 h and 12-36 h); hist >= 36 h: 11 and 12. hist gated or state-known: 11 gold, 12 silver (>= 36 h: 2 and 3, u). rec: 5 gold, 5 silver at >= 12 h, 4 at 12-36 h, 2 at >= 36 h; all u. 4-tick frames inside the gated hist cost cells come from 11 and 12 close days.

## Limits
- hist flat condition is a proxy (one-hour candle close move against the 0.667 quantile of 24 hourly moves), not P8-05's 10-minute rule; against the tape rule on 126 recorded hours it agrees on 72.3% (gold) and 66.1% (silver) of flat/moving hours (two independent 2/3-flat labels agree on 55%). Perp candles start 11-26 02:00Z, so 1,342 gold and 1,318 silver hist obs (lead >= 12 h) have no state.
- hist quotes are one closing quote an hour on rungs the candle carries; rec shows 10 to 13 two-sided rungs per ladder where hist shows 22 to 26 (Dec), and rec is lower on the same metal in December (gold 24-36 h 18.8% vs 27.3%; silver 31.7% vs 62.1%). The two sources do not reconcile on level and are not pooled.
- Not reconciled to the PM line (12-25): gold 24-36 h 44.4% here (24-30 h 40.8%, 30-36 h 48.1%) vs 45 to 56%; silver 71.6% vs 88 to 91%; gold 12-24 h 8.0% (18-24 h 5.8%) vs 5%. The PM code was not run; 49 events here vs 34.
- Gold perp was open in all 295 recorded frames (silver likewise), so the 'shut' branch of P8-05 never applies to these two.
- Nearest rung is among two-sided rungs; a one-sided rung nearer 0.50 is skipped. 144 of 3,919 obs at lead >= 12 h are ties.
- 'to settlement' misses events not yet settled (12-28 close).

## Sentence that would change the desk's decision (thresholds proposed here, not pre-registered)
If, on recorded 30-min frames from at least 10 gold close days (5 now; about 5 more weekday closes), the median 1-h |change| of the nearest rung's mid on gated 4-tick frames at >= 12 h is 2c or more (history proxy: 1.5c gold, 3.0c silver; recorded 2.0c and 1.5c on 3 and 5 events), the half spread does not cover a typical hour and gold and silver come out of P8-05's series; if it is under 1c with a p90 under 4c (history proxy p90: 19.1c gold, 12.7c silver) and the gated share is at or above 10% (recorded now 9.3% gold, 26.2% silver), the lots on those two ladders can be raised.
