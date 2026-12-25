# P3 — is the KXNATGASD ladder calibrated? (researcher B, non-parametric, measurement only)

Files: `p3-ladder-calibration-B-2026-12-25.prereg.txt` (written first, 04:00Z 12-25), `.py` (stdlib, `python3 -I`, read-only on
`data/`), `.out.txt` (full output incl. exploratory variants). No bot, no edge claimed, nothing committed.

**Method.** Per frame, per underlying-day: rungs `K:KXNATGASD-<event>-T<K>` with ask−bid ≤ 0.10, 0.03 < mid < 0.97 (mid = P(S>K)),
≥4 usable and fitted CDF ≤0.25 at the lowest and ≥0.75 at the highest usable strike, else the frame is MISSING. Isotonic (PAV)
regression on mids, linear interpolation in strike, CDF = 0 below / 1 above the outer rungs. Median = Q(0.5), sd = IQR/1.349.
PIT = mean of CDF at the bracket's two edges. z = (bracket midpoint − median)/sd. Lead frames: latest ok frame ≤ T−lead, ≤ 25 min old.

## 1. Settlement brackets (connector `get_market`, status `finalized`; adjacent rungs, 0.005 apart)
| close date | event | highest YES rung | next rung (NO) | settled value S in | verified |
|---|---|---|---|---|---|
| 12-21 | KXNATGASD-26DEC2117 | T3.130 | T3.135 | (3.130, 3.135] | yes |
| 12-22 | KXNATGASD-26DEC2217 | T3.160 | T3.165 | (3.160, 3.165] | yes |
| 12-23 | KXNATGASD-26DEC2317 | T3.175 | T3.180 | (3.175, 3.180] | yes |
| 12-24 | KXNATGASD-26DEC2417 | T3.100 | T3.105 | (3.100, 3.105] | yes |

Also read and consistent (monotone): 12-21 T3.135/3.130 only; 12-22 T3.155 yes, T3.170/3.180/3.185 no; 12-23 T3.165 yes, T3.185 no;
12-24 T3.115/T3.135 no. The connector was rate-limited (HTTP 429) on several calls; each was retried and all eight needed rungs answered.
Caveat: brackets rest on the connector's `result` fields only; I did not cross-check an independent Pyth print.

## 2. Per day, per lead (primary, pre-registered filters)
| day | lead | frame (UTC) | usable rungs | ladder median | implied sd | PIT | z | z using HH perp ref/cs |
|---|---|---|---|---|---|---|---|---|
| 12-21 | 24h | 12-20 21:58 | 10 | MISSING (no 25–75 span) | | | | |
| 12-21 | 12h | none within 25 min | | MISSING | | | | |
| 12-21 | 6h | 15:37 | 26 | MISSING (no 25–75 span) | | | | |
| 12-21 | 3h | 18:42 | 22 | 3.1515 | 0.0337 | 0.277 | −0.56 | −3.04 |
| 12-21 | 1h | 20:44 | 11 | 3.1341 | 0.0137 | 0.450 | −0.11 | −6.17 |
| 12-22 | 24h | 12-21 21:47 | 6 | MISSING | | | | |
| 12-22 | 12h | none within 25 min | | MISSING | | | | |
| 12-22 | 6h | 15:44 | 36 | MISSING (no 25–75 span) | | | | |
| 12-22 | 3h | 18:48 | 28 | 3.1867 | 0.0394 | 0.263 | −0.61 | −2.71 |
| 12-22 | 1h | 20:51 | 11 | 3.1845 | 0.0145 | 0.075 | −1.52 | −6.79 |
| 12-23 | 24h | 12-22 21:52 | 6 | MISSING | | | | |
| 12-23 | 12h | 09:37 | 24 | MISSING (no 25–75 span) | | | | |
| 12-23 | 6h | 15:43 | 33 | MISSING (no 25–75 span) | | | | |
| 12-23 | 3h | 18:48 | 36 | 3.1445 | 0.0321 | 0.845 | +1.03 | −1.04 |
| 12-23 | 1h | 20:50 | 11 | 3.1863 | 0.0126 | 0.240 | −0.70 | −5.83 |
| 12-24 | 24h | 12-23 21:52 | 4 | MISSING | | | | |
| 12-24 | 12h | 09:36 | 0 | MISSING (<4 usable) | | | | |
| 12-24 | 6h | 15:44 | 38 | 3.0829 | 0.0580 | 0.633 | +0.34 | −0.49 |
| 12-24 | 3h | 18:48 | 33 | 3.1255 | 0.0459 | 0.307 | −0.50 | n/a (perp closed) |
| 12-24 | 1h | 20:51 | 15 | 3.1022 | 0.0150 | 0.507 | +0.02 | n/a (perp closed) |

9 of 20 cells usable (24h: 0/4, 12h: 0/4, 6h: 1/4, 3h: 4/4, 1h: 4/4). The main reason is structural, not a filter choice: Kalshi lists
only a window of rungs around the then-current price, and the window grows toward the close. At 24h the event has 4–11 rungs; at 6h three of
four ladders have fitted CDF only up to 0.53–0.68 at their highest usable rung. Two 12h cells have no frame within 25 min (one 46.6-min gap in
the 30-min snapshot cadence).

## 3. Pooled (days are the independent unit; ALL* stacks leads of the same days and is not independent)
| lead | n | mean z | rms z | mean PIT | PITs in outer 20% tails (<0.2 or >0.8) | expected | mean z_perp (n) | rms z_perp |
|---|---|---|---|---|---|---|---|---|
| 24h | 0 | – | – | – | – | – | – | – |
| 12h | 0 | – | – | – | – | – | – | – |
| 6h | 1 | +0.34 | 0.34 | 0.633 | 0 | 0.4 | −0.49 (1) | 0.49 |
| 3h | 4 | −0.16 | 0.71 | 0.423 | 1 (12-23) | 1.6 | −2.26 (3) | 2.43 |
| 1h | 4 | −0.58 | 0.84 | 0.318 | 1 (12-22, PIT 0.075) | 1.6 | −6.26 (3) | 6.28 |
| ALL* | 9 | −0.29 | 0.74 | 0.400 | 2 | 3.6 | −3.72 (7) | 4.41 |

Log score of the settled bracket (sum over cells; natural log; higher better; probability floor 1e-4 never bound):
| lead | n | ladder | N(median, 1.25 sd) | N(median, 0.80 sd) | N(median, 1.00 sd) | better of 1.25 vs 0.80 (cells won 1.25/0.80) |
|---|---|---|---|---|---|---|
| 6h | 1 | −3.352 | −3.630 | −3.237 | −3.428 | 0.80 (0/1) |
| 3h | 4 | −12.860 | −13.260 | −12.398 | −12.728 | 0.80 (1/3) |
| 1h | 4 | −8.951 | −9.568 | −9.067 | −9.179 | 0.80 (1/3) |
| ALL* | 9 | −25.164 | −26.458 | −24.701 | −25.335 | 0.80 (2/7) |

Per day (sum of its usable leads): 0.80 beats 1.25 on 12-21, 12-23, 12-24; 1.25 beats 0.80 on 12-22 (the day the 1h ladder was 1.5 sd off). On
all four days the better of the two normals scored slightly above the ladder CDF itself (12-23 by only 0.02 nats); over 9 cells the N(0.80 sd) beat the ladder by 0.46 nats.

## 4. Power
Width error of 20% (true sd of z = 1.2 or 0.8), test statistic mean(z²) (H0: mean 1, variance 2 per day; H1: mean r², variance 2r⁴), one-sided 5%, power 80%:
n = ((z_α√2 + z_β√2·r²)/(r²−1))², z_α=1.6449, z_β=0.8416 → **85 independent days for r=1.2, 74 for r=0.8**
(log-sd cross-check n = ((z_α+z_β)/(√2|ln r|))²+1 → 94 and 64). The unit is the day: leads within a day share one settle. We have 4 days.

## 5. Verdict (n = 4 days; at most 9 non-independent cells)
- **Centre:** at 3h and 1h the ladder median sat 0.00–0.024 above the settle bracket midpoint in 6 of 8 cells (0.033 below once, ~0 once) (z mean −0.16 / −0.58, se 0.5 each). No cell has |z|>1.6 or a PIT beyond [0.075, 0.845]. That is compatible with calibration and compatible with a +1 sd-ish bias; 4 days cannot separate them. 
- **Width:** rms z 0.71 (3h) and 0.84 (1h) < 1 and the 0.80-sd normal out-scores the 1.25-sd normal and (narrowly) the ladder, i.e. the point estimate leans "ladder a little too wide". With mean z² = 0.5 / 0.7 from 4 days, P(chi²₄/4 ≤ that) ≈ 0.26 / 0.41 under perfect calibration: indistinguishable from noise. Detecting a 20% width error needs ~75–95 independent days, so this sample **cannot show** width miscalibration of that size in either direction, nor prove calibration. It **can** show only that nothing gross happened: no PIT in the extreme tails and no |z|>3 once the ladder is complete (3h and 1h).
- **No edge claimed**; no width-edge (selling or buying the wings) is supported. The 0.46-nat gap between the narrower normal and the ladder is ~0.05 nat per cell and not significant.
- **Perp as centre is dominated by basis, not forecast error:** the HH perp ref/cs sat +0.048 to +0.083 above the ladder median in every available cell (stable, same sign), giving z_perp of −1 to −7 at 3h/1h. Pyth NATGAS-at-17:00 vs the perp's 1M-future ref differ by a roughly constant offset; the ladder is the better centre by construction here. This says nothing against the perp as a hedge.
- Leads 24h/12h are unmeasurable on this data (ladder not yet listed around the settle). 6h is n=1.

## 6. Exploratory (not part of the verdict; full tables in the .out.txt)
E1 (both quote sizes ≥ 5 on usable rungs; removes the dust quotes): only 8 cells survive; 1h 12-22 drops out (5 usable). 3h rms z 0.70, 1h rms z 0.38 (n=3); 0.80 still beats 1.25 on 7 of 8 cells. E2 (spread ≤ 0.05): 9 cells; 12-23 3h median unchanged (3.1445) but sd 0.052 (z +0.64); otherwise identical; 3h tails 0/4. Neither changes the conclusion; neither is selected.

## 7. Frame-level data defects seen
- 243 frames in 12-19…12-25 (UTC), all `ok`; file-name time agrees with `ts` (< 10 min) in all; cadence median 30.6 min, one gap 46.6 min (made the 12h frames for 12-21 and 12-22 unavailable).
- Quote holes: in the frames actually used, 280 of 701 listed rungs (all 19 lead frames inspected) have a null bid or ask (one-sided books, e.g. the low strikes in the 12-21 6h frame); the 25–75 span test fails because of them and the listing window, not because of crossed books (0 crossed, 0 duplicate strikes).
- Raw mids non-monotone in strike: 15 adjacent pairs across the used frames, max violation 0.03 (PAV pools them).
- Dust quotes: 83 of 350 usable rungs have a side with < 1 contract (bid sizes of 0.01 are common on the wings), so some mids are set by one-lot-or-less quotes; the pre-registered filter does not look at sizes (E1 does).
- HH perp: `open`=0 in 64 of 243 frames (weekend/holiday); on 12-24 it closed by 18:48Z and its `ref` froze at 0.3170 (→ 3.170) while the ladder kept moving, hence z_perp n/a. Identical `ref` repeats for up to 45 consecutive frames during closures. In the 7 cells used the ref was live (changing).
- Ladder frames at ≥ 6h lead list only a window of rungs around spot (4–11 rungs at 24h); any analysis needing the full distribution is impossible at long leads.
- Post-hoc additions after the outcomes were loaded (descriptive only, no filter or statistic changed): the frame-diagnostics table and the perp-minus-median basis line in the script.
