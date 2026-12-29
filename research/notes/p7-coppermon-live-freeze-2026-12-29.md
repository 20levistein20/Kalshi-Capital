# P7 copper month-end ladder (KXCOPPERMON-26DEC3117) on the LIVE post-reopen frames, and a refreshed freeze (Quant P7, 2026-12-29)

Measurement only. Nothing seated; no `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `strategies/` edit; no Kalshi tool called.
Closes the first item of "What would change the conclusion" in `p7-coppermon-ladder-study-2026-12-25.md` (look again on the first live frames after the 12-27 23:00Z reopen).

## Result: the null holds on live frames, and the ladder is better centred than on the stale ones
- Re-ran `research/notes/code/p7_coppermon_ladder_study.py` unchanged (16 s, 444 event frames, 249 with the perp live on 8 days; output `p7-coppermon-live-rerun-2026-12-29.out.txt`). PRIMARY worst-of set: **0 of 1,981 rung-frames above 3c** after fee and half spread, 2 above 0 (best +0.8c), mean -9.4c; STRICT 0 above 0, mean -14.6c. Live and interior and no seed-size side: 416 rung-frames, 0 above 0, mean -8.6c.
- Direction check, ref live: model (ref-centred, bar vol) minus ladder mid median +0.35c (mean +0.62c); with the ref stale -0.72c. Full-ladder fit centre at the last frame is **+1.7 bp from the ref** (12-25 stale-frame fit: -4.4 bp), fit rmse 0.69c; implied vol 0.265 against bar vol 0.2475 (ratio 1.07; the all-frame median ratio is 1.19, 0.82 against the 14-day candle vol). Nothing here says the ladder is mispriced against the perp; the friction is 6c median spread plus a fee of about 1.2c, about 4.3c, against model gaps of about 1c.
- Independent audit (blind subagent, did not read my script; own code `research/notes/code/p7_coppermon_audit_2026-12-29.py`, output `p7-coppermon-audit-2026-12-29.out.txt`; I checked its one-rung arithmetic for K 5.51: ln(5.515/5.4915) = 0.00427, sd 0.02045, P 0.4173): last frame 0 of 12 rung-sides positive (best -7.69c literal, -4.85c without double-counting the half spread); over 70 frames since the reopen **1 rung-side above 0 (+0.25c), 0 above 3c**, median model-minus-mid +0.13c. Its bar vol 24.82% and hourly 25.46% agree with mine (24.75%, 25.3%). Its P(K 5.51) 0.4173 against mine 0.4131: the gap is vol (24.82 vs 24.75) and median-vs-rounding details, 0.4c.
- Caveat both runs share: in 62 of the 70 frames the perp `ref_ts` is 61-110 s NEWER than the quotes (the pre-12-29 engine order, _COMMON). Same-frame ref is the upper bound, the previous frame's ref (30 min old) is a stale lower bound and manufactures several cents of fake edge (audit: 11 rung-sides above 0, 1 above 3c, max +5.6c, top hit a frame where the ref had just moved -0.8%): do not read it as edge. The only clean frames are the 6 recorded after the fix (12-29 07:56Z on): 0 positive. Pyth-vs-ref basis at 22:00Z and the Dec 31 08:00-10:00Z perp maintenance window (about 1.5 h of 59.5 h, inside the x0.75 band) are unmodelled.
- n_eff = 0 settled bets (1 on 12-31). The 444 frames are one Bernoulli path.

## Frozen forecast (written 2026-12-29 from the 10:30:41Z frame; score after the 2026-12-31 22:00Z settle; supersedes the 12-25 stale-ref freeze)
ref 5.4915 (live, age 0 s), sigma 0.2475 (open-only 30-min ref bars, 189 returns), T_open 59.49 h, no reopen gap, s = 0.0204; YES iff unrounded settle >= K + 0.005. Full 40-strike JSON and its SHA-256 `e77f35e61f3c1a488203a62a60a5814e4316791b54af569da8eaa75868d5615b` are in section 4 of the rerun output (the script's header still says "2026-12-25": that is its run label; the frame is 12-29 10:30Z).

| K | P base | x0.75 | x1.25 | ladder mid | ask |
|---|---|---|---|---|---|
| 5.27 | 0.975 | 0.996 | 0.941 | 0.960 | 0.99 |
| 5.33 | 0.920 | 0.970 | 0.869 | 0.905 | 0.93 |
| 5.39 | 0.805 | 0.875 | 0.753 | 0.795 | 0.83 |
| 5.45 | 0.624 | 0.666 | 0.598 | 0.625 | 0.65 |
| 5.51 | 0.413 | 0.387 | 0.429 | 0.410 | 0.43 |
| 5.57 | 0.227 | 0.160 | 0.273 | (not listed) | |
| 5.63 | 0.101 | 0.045 | 0.153 | 0.125 | 0.15 |
| 5.69 | 0.036 | 0.009 | 0.075 | (not listed) | |

## Pre-registered scoring (written before the print exists)
1. After 12-31 22:00Z take the settle value (the event's result in `data/meta/settled.json` per rung; the print in `data/meta/settle_values.json` or `panel.prints`). Score the frozen base P and the ladder's 10:30Z mid on the same strikes (the 6 listed plus every other strike in the JSON with P in 0.01-0.99): Brier and log loss, clip 0.01-0.99, one event = one bet.
2. Benchmark order named in advance: (a) the 10:30Z ladder mid, (b) the last two-sided mid before 21:00Z on 12-31 (the thin-ladder warning: use last trade if the mid is wider than 10c), (c) the frozen model. Report all three; "model beats the ladder" needs a Brier lower on this one event AND is worth nothing alone (n = 1).
3. Also report the settle minus the perp ref at 22:00Z (the Pyth basis, in bp), the sign of the ladder centre's error, and whether the print landed inside the x0.75 / x1.25 band's central 90%.
4. Kill/keep: a model-minus-mid gap above 5c on the 12-31 21:00-21:55Z frames that points at the settled side on 3 or more rungs is a lead to measure on the next month-end (KXCOPPERMON ends monthly: Jan 2027), not a seat. No seat on n = 1.

## What this changes
No copper month-end bot. The ladder is centred on the live perp within 2 bp and priced at 1.07 of bar vol; the taker cost is 4x the model gap. The one dated test left on this series is the 12-31 settle.
