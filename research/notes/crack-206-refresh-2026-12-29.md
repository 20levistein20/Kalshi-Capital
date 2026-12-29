# CRACK-206 refresh, 2026-12-29 ~03:30Z (desk P4 quant) - measured: no edge

Paper money, read-only. Every number below is in `research/notes/crack-206-refresh-2026-12-29.out.txt`, made by
`python3 -I research/notes/crack-206-refresh-2026-12-29.py` (declared design in its docstring, seed 2929, 200,000 draws).
Live book = public `get_event_odds KXUSGASCPI-27JAN13`, fetched 2026-12-29T03:11:01Z, saved as
`crack-206-refresh-2026-12-29-event_odds_20261229T0311Z.json` (page 1 = the 12 open rungs >320..>342; the second-page cursor was rejected by the connector, not retried, so >314/>316/>318 are seen only in the ledger).

## 1. AAA December prints (28 of 31 days observed)
- 12-01..12-28 are **all exact 4-dp settlement prints** (`panel.prints`: 19 days filed from Kalshi's history, 12-20..12-28 from `data/meta/settle_values.json`). **0 days interpolated.** Unobserved: 12-29, 12-30, 12-31. November: 30 of 30 prints, mean 3.8258 (CRACK-206 used bracket mids: 3.8257).
- Consistency: 0 breaches against 996 finalized rungs (`panel.outcomes`) and 0 outside the `gas_prints.csv` brackets. One flag: the AAA page figure in the passthrough-406 fixture for 12-18 is 3.3597, the ledger print is 3.3662 (identical to 12-17, a 0.00 change). The rungs say the print is above 3.365, so I keep 3.3662; the other reading moves the centre by -0.02 index points.
- Dec mean to date 3.4111 (28 prints). 12-22..12-28: 3.3506, 3.3592, 3.3541, 3.3492, 3.3508, 3.3413, 3.3348.
- 12-29 from the newest ledger frame (02:46Z), **a ladder crossing, not a print**: D-26DEC29 0.5-crossing 3.3271 (-0.77c vs the 12-28 print). M-26DEC31 crossing 3.3167 (-1.81c). These are used only in a variant.
- 1-day AAA change (prints): Nov 2..Dec 28 n=57 mean -1.47c sd 1.26c; Dec n=28 mean -0.61c sd 0.91c. The base draws from the 57 changes with the mean removed (zero drift, wide).

## 2. Model re-run (same mapping, same r spread)
| scenario | mean | median | 90% interval |
|---|---|---|---|
| base (e sd 0.0055, r mix .25/.35/.25/.15 of 1.0509/1.0530/1.0552/1.0639) | 326.36 | **326.22** | **[322.93, 330.28]** |
| stress r = 4-yr min 1.0509 | 325.19 | 325.19 | [322.24, 328.15] |
| stress r = 4-yr max 1.0639 | 329.21 | 329.21 | [326.23, 332.21] |
| r min, e sd 0.011 | 325.20 | 325.19 | [319.35, 331.12] |
| r max, e sd 0.011 | 329.23 | 329.21 | [323.30, 335.22] |
| CRACK-206 stress (e sd .011, r -0.015) | 321.73 | 321.67 | [315.63, 328.04] |

P(index > K):
| K | base | r min | r max | r min, e.011 | r max, e.011 | C206 stress |
|---|---|---|---|---|---|---|
| 320 | 0.9993 | 0.9982 | 1.0000 | 0.9276 | 0.9951 | 0.6715 |
| 322 | 0.9836 | 0.9627 | 1.0000 | 0.8147 | 0.9777 | 0.4650 |
| 324 | 0.8634 | 0.7463 | 0.9981 | 0.6299 | 0.9259 | 0.2704 |
| 326 | 0.5416 | 0.3252 | 0.9618 | 0.4090 | 0.8134 | 0.1301 |
| 328 | 0.2198 | 0.0596 | 0.7477 | 0.2168 | 0.6307 | 0.0511 |
| 330 | 0.0619 | 0.0038 | 0.3317 | 0.0911 | 0.4126 | 0.0161 |

Versus 12-22 (326.73, 90% 323.20..330.94): the centre fell 0.5 index points (AAA fell; 28 prints now known). The three remaining days barely matter (the Dec mean's 5-95% range is 3.4012..3.4062); remaining-path variants (Dec-only pool, raw-drift pool, ladder path) move the median by 0.0 to -0.12. **Everything is r.** Conditional on each r (section 3b of the out file) P(>330) is 0.004 / 0.011 / 0.027 / 0.332, and P(>326) is 0.33 / 0.46 / 0.61 / 0.96.

## 3. Live book beside the model (taker side, exact fee via `engine.fees.kalshi_fee`, C = min(displayed, $500 cap))
| K | YES bid (size) | YES ask (size) | vol24 | oi | P model | best side | net edge/contract base | worst of 6 scenarios | C tradable |
|---|---|---|---|---|---|---|---|---|---|
| 320 | 0.99 (3196) | none | 0 | 121 | 0.9993 | NO @0.01 | -0.010 | -0.011 | 3196 |
| 322 | 0.96 (654) | 0.99 (7) | 2343 | 2430 | 0.9836 | YES @0.99 | -0.008 | -0.526 | 7 |
| 324 | 0.85 (100) | 0.93 (0) | 0 | 367 | 0.8634 | NO @0.15 | -0.022 | -0.157 | 100 |
| 326 | 0.54 (0) | 0.69 (2) | 7992 | 9652 | 0.5416 | NO @0.46 | -0.022 (no size shown) | -0.442 | 0 |
| 328 | 0.24 (2) | 0.38 (2) | 8382 | 8634 | 0.2198 | NO @0.76 | **+0.005** | -0.523 | 2 |
| 330 | 0.02 (150) | 0.03 (4975) | 3572 | 5598 | 0.0619 | YES @0.03 | **+0.030** | -0.028 | 4975 |
| 332 | 0.01 (6) | 0.02 (159) | 0 | 475 | 0.0098 | NO @0.99 | -0.002 | -0.213 | 6 |
| 334 | none | 0.01 (3332) | 0 | 431 | 0.0006 | YES @0.01 | -0.010 | -0.011 | 3332 |
| 336 | none | 0.01 (3532) | 0 | 0 | 0.0000 | YES @0.01 | -0.011 | -0.011 | 3532 |
| 338 | none | 0.01 (3532) | 0 | 0 | 0.0000 | YES @0.01 | -0.011 | -0.011 | 3532 |
| 340 | 0.01 (0) | 0.02 (700) | 0 | 200 | 0.0000 | NO @0.99 | 0.000 | -0.002 | 0 |
| 342 | 0.01 (0) | 0.02 (100) | 0 | 0 | 0.0000 | NO @0.99 | 0.000 | 0.000 | 0 |

Sizes are the connector's fixed-point sizes floored to whole contracts. `metadata_updated_at` is 2026-12-11 on every rung (a record stamp, not a quote time); the ledger's 02:46Z frame equals the live quote on the four recorded rungs (>322, >326, >328, >330).
- **Clears fee + half-spread: only two sides, nominally.** >328 NO: +0.5c on 2 contracts (= $0.01; stress -52c). >330 YES at 0.03: +2.98c per contract on all 4975 displayed (fee $10.14, cost $149.25, worst-case loss $159.39, inside the $500 cap which would allow 15,606 at that price; model EV +$148.39; P(lose it all) 0.938).
- **With room (>= 3c at >= 20 contracts and positive in all six scenarios): none.** >330 misses 3c by 0.02c and is negative in the r-min stress (P 0.0038 vs ask 0.03 + fee).
- The >330 claim is a bet on r: P(>330 | r) = 0.004 / 0.011 / 0.027 / 0.332 for r = 1.0509 / 1.0530 / 1.0552 / 1.0639. It needs a weight of at least 0.058 on the 2023 value (declared weight 0.15, n = 4 observed r's) to break even at 3c + fee.
- The CRACK-206 wing claim (>314/>316/>318 YES at 0.95-0.96) is gone: the ledger's last frames (12-28 12:55Z) show a 0.99 bid for ~3000 contracts and **no ask** on >314, >316, >318, >320; the live book shows the same on >320.
- Time path (ledger): >326 mid moved 0.34 (12-27 close) to 0.615 (12-28 19:05Z onwards) and its volume went 1,877 to 9,869; >328 vol 1,974 to 10,356; >330 5,976 to 9,548; >322 vol 90 to 2,433. The book was repriced on 12-28 and now sits on the model's side of 12-22's stale quotes.

## 4. Leave-one-out ladder check
- Book fit (normal on the index, mids of two-sided rungs; core rungs 322-330 and all 8 two-sided rungs give the same): **centre 326.71, sigma 2.20-2.21**. Model: median 326.22, mean 326.36, same fit 326.30 / sigma 2.19. **Centre gap model - book = -0.49 index points (-0.15%), sigma equal.** The book centre sits at what r = 1.0552 gives with a flat path (326.52); r span is 325.19 to 329.21, so 0.5 points is 1/8 of the r uncertainty.
- Rung by rung (F2 core): |model - book| vs |book - LOO fit|: >322 0.009 vs 0.009; >324 0.027 vs 0.001; >326 0.073 vs 0.028; >328 0.090 vs 0.081; >330 0.037 vs 0.062. The model-vs-book gap exceeds the book's own leave-one-out gap on >324, >326 and >328, and all three are the one 0.5-point centre offset (a bet on r), on rungs whose bid-ask is 8-15c wide, so no taker side pays (section 3). The one rung where the book is off its own ladder is >330: book mid 0.025 vs LOO 0.087 (model 0.062); it is the same r bet, thin to the upside, and the only +edge row above.
- The book is internally consistent (rmse 0.021 over 8 rungs) and is no longer stale as on 12-22; its centre is the model's within r.

## 5. Verdict
- **Measured: no edge.** The 12-22 wing claim was repriced away by 12-28; the middle is a bet on the Dec/Nov seasonal ratio r (4 observations), where model and book differ by 0.5 points, and no rung clears fee + half-spread with room. The only positive taker row (>330 YES, +2.98c, 4975 shown) is a 6% event (P 0.062) that flips sign if r is any of the three lower values.
- **Event nature:** one settlement. The 12 rungs are one bet on one number, the Dec 2026 `CUSR0000SETB01` print (BLS release 2027-01-13 13:30Z, close 13:29Z): n_eff = 1, the pod's own loss cap allows 15,606 contracts at 0.03, the book shows 4,975.
- **Pre-declared Wrong-if (number):** this "model centre = book centre, no edge" reading is wrong if the first print is **below 322.93 or above 330.28** (the model's 90% interval; 10% chance if the model is right), or if the implied r = SA_Dec / (NSA_Dec x 1.03045) lands outside [1.045, 1.060], or if |e| >= 0.011 (CRACK-206's own test 2). A single print cannot prove an edge; a print above 330.0 (P 0.062) pays the >330 YES but would be one outcome, not a measurement.
- **Mandate:** `config/fund.json` `universe.series_by_pod` puts `KXUSGASCPI` in P4 only. But `fund/pods.json` P4's mandate text reads "AAA retail gasoline and diesel markets (...) settlement on AAA's published national averages" and never mentions CPI, BLS or FRED, and no other pod's mandate mentions CPI. So the series is on P4's list and the desk is the only candidate, but a BLS-settled contract is outside the literal charter text (the LESSONS P6-05 rule asks for the charter line before any seat; there is none). Nothing is asked for here; no idea file written, nothing seated.

## Not verified
- Page 2 of `get_event_odds` (cursor rejected), so >314/>316/>318 live quotes are unseen (ledger only, 12-28 12:55Z); the connector's quotes carry no quote timestamp; the live book is one pull.
- r rests on 4 first-printed ratios typed from BLS releases (CRACK-206, `bls_inputs.md`; BLS seasonal-factors-2026.xlsx never opened); BLS Dec 2026 collection and any revision of the SA factor are untested; the AAA-to-CPI mapping sd (0.0055) is CRACK-206's, not re-estimated; the CPI collection calendar is not modelled.
- 12-18 print vs page figure (above); `data/snaps` holds no frame of a rung while its vol24 is 0 and it is one-sided, so the path of >324 ends 12-27 21:31Z and wing rungs have no path after 12-28 12:55Z.
- Fit method is least squares on mids of a normal; mids on >326/>328 are 15c-wide quotes, last trades give centre 326.31 (sigma 2.33) on 4 rungs at different times, i.e. the book centre is 326.3-326.7 depending on mids vs last prints.
