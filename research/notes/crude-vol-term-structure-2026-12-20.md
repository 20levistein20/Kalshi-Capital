# Crude vol term structure: month-end wings vs 1-day rungs (measurement note, 2026-12-20)

Desk P1 (Crude), quant research. Read-only; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched, no orders, no account tools. Tests the claim in `research/ideas/LADDERFAIR-103.md` that the right wing of KXWTIDIRY / KXBRENTMON is priced at an implied vol far above realised, while the 1-day KXWTI rungs are priced below realised. Every number below was printed by a script run in this session (scripts: `scratchpad/volterm.py`, `volterm2.py`, `volterm3.py`, kept outside the repo; they read only `data/snaps/*/*.json.gz` and `data/cache/perp_candles.json`).

This is a **variance-risk-premium measurement, not a proven P&L**. No month-end ladder has settled (KXWTIDIRY and KXBRENTMON settle 2026-12-31) and there are no NO outcomes to score.

## 0. Headline: the specified sample is empty

The task rule: use a frame only when the relevant perp is open (`open==1`), has bid and ask, spread under 60 bps, and |mid - ref| / ref under 1%.

| perp | frames | qualifying | failures by criterion |
|---|---|---|---|
| KXWTIFUTURE | 45 | **0** | closed 45; spread >= 60 bps 45 (173.8 bps, same in all frames); |mid-ref|/ref 0.69% (passes) |
| KXBRENTFUTURE | 45 | **0** | closed 45; spread >= 60 bps 45 (982.8 bps); |mid-ref|/ref >= 1% 45 (1.30%) |

- The 45 frames run Sat 2026-12-19 23:36Z to Sun 2026-12-20 21:58Z: 22.4 hours (0.93 days), not about 1.5 days. The perps reopen Sun 23:00Z (per `commodity-universe-2026-12-19.md`), after the last frame, so **every frame is a closed-perp frame and all 45 were excluded**.
- Both perps show one single `(open, bid, ask, ref, mark, last)` tuple in all 45 frames: WTI `(0, 0.7985, 0.8125, 0.8111, 0.8111, 0.8116)`, Brent `(0, 0.8591, 0.9479, 0.8919, 0.8911, 0.8911)`. So `spot = ref/cs` is a constant, 81.11 (WTI) and 89.19 (Brent), the Friday 2026-12-18 close, in every frame. Frames are not independent perp observations.
- Strict-rule sample: **0 rung observations**, so the implied-vol, moneyness and fat-wing tables required by the spec cannot be produced under the rule. Sections 3 and 4 are therefore **supplements, explicitly not the specified sample**. They are labelled A (spot = the stale perp ref, which reproduces LADDERFAIR-103's inputs) and B (spot = the same-frame centre of the daily ladder, see section 2). Neither is a perp-implied fair from an open perp; treat them as diagnostics.
- LADDERFAIR-103's own table (snapshot 2158, "spot WTI 81.11, Brent 89.19") was computed off these closed-perp refs. Its design rule ("the bot requires an open perp") would have kept the bot out of every one of these frames.

## 1. Realised vol (hourly candles, `data/cache/perp_candles.json`)

Method: close-to-close log returns between consecutive candles (a return that spans a gap, i.e. the daily 22:00Z break or the weekend, is one return); sample variance (ddof 1) x (returns in window / calendar days in window) x 365, then square root. Windows end at the last candle (Fri 2026-12-18 22:00Z). Full window = first candle Fri 2026-11-20 00:00Z to the last, 28.92 calendar days (about 30). Trimmed = the single largest |hourly return| removed (calendar days unchanged).

| perp | window | cal. days | candles (returns) | candles / cal. day | ann. vol | trimmed (largest move out) | largest move (UTC, ln return) |
|---|---|---|---|---|---|---|---|
| WTI | full | 28.92 | 473 (472) | 16.32 | 35.6% | 34.8% | Tue 11-24 16:00, -2.23% |
| WTI | 14d | 14.00 | 229 (228) | 16.29 | 31.0% | 28.8% | Fri 12-11 15:00, -2.22% |
| WTI | 7d | 7.00 | 115 (114) | 16.29 | 24.9% | 24.0% | Thu 12-17 12:00, +0.96% |
| Brent | full | 28.92 | 471 (470) | 16.25 | 62.8% | 49.7% | Tue 11-24 22:00, -10.80% |
| Brent | 14d | 14.00 | 227 (226) | 16.14 | 31.1% | 29.7% | Fri 12-11 15:00, -1.80% |
| Brent | 7d | 7.00 | 114 (113) | 16.14 | 25.2% | 24.3% | Tue 12-15 16:00, -0.89% |

- Brent's full-window number is two bad-looking candles, not a regime. Tue 11-24 22:00Z closes at 0.8009 (low = close) after 0.8922, a -10.80% hour, and Wed 11-25 00:00Z opens 0.8475 / low 0.8000 and closes 0.8868, a +10.19% hour. Trimming the single largest move leaves 49.7%; trimming **both halves of the round trip** (2 returns, 468 left) gives 34.1%. Nature of the spike (bad print, roll, break-hour illiquidity) is unverified.
- Brent's top-5 hourly moves: 11-24 22:00 -10.80%, 11-25 00:00 +10.19%, 11-24 16:00 -1.99%, 12-11 15:00 -1.80%, 11-23 16:00 -1.55%. Returns spanning a time gap carry 34.3% of Brent's total sum of r^2 (3.0% for WTI).
- My WTI figures (35.6% / 31.0% / 24.9%) are close to LADDERFAIR-103's 36% / 31.6% / 25.6%; Brent 14d/7d are 31.1% / 25.2% (it quotes 31.8% / 25.8%). I did not try to reproduce its exact method. The Brent full-window figure there (52%) is not the same as mine (62.8%, 49.7% single-trim).
- The candles end Friday 22:00Z, so none of these windows contains the weekend the ladders were quoted in.

## 2. Data oddities (all measured)

- **Brent perp ref sits above where every Brent ladder centres.** Perp ref/cs is 89.19 (and bid/ask mid is 90.35, 1.30% from ref). The strike at which the mid crosses 0.50 (linear interpolation, earliest-close event, frames with a bracketing pair 45 of 45) has median 88.04 on KXBRENTD (Dec 21 22:00Z; min 87.81, max 88.10; median minus ref = -1.15, -1.29%) and 88.06 on KXBRENTMON (min 87.93, max 88.19; -1.13, -1.27%). WTI is much closer: 80.95 on KXWTI daily (-0.16, -0.19%) and 80.77 on KXWTIDIRY (-0.34, -0.42%). The month-end ladders centre where the daily ladders centre, not at the perp ref. Why the Brent perp index (`BRENT1M`) differs from the Pyth Brent feed the ladders settle on is **unverified**.
- Anchoring a digital implied-vol solve on the Brent ref breaks it near the money: with S = 89.19 a 1-day KXBRENTD rung at K = 89 priced 0.19 returns IV 3,358% (table A below). Those rows are artifacts of the stale anchor.
- **KXWTIW has no "greater" rungs in the ledger**: all 134 rung-frames are `between` buckets (B79.50, B76.50, B80.50, B81.50). KXWTIW therefore has 0 observations everywhere below.
- Snapshots drop markets with vol24 = 0 (LESSONS.md, "Engine and data pitfalls"; likely the cause here, unverified), so the rung set varies by frame: of 67 in-scope ids (the six series), 15 first appear after frame 0 and 12 are gone before the last frame. All have `status: active`, closes at or after 2026-12-21 22:00Z; **none disappeared by settlement**.
- Rung filter counts (all 45 frames, all six series): `greater` rung-frames 2,278, of which 79 have no YES bid (None or 0) and are treated as unquoted; 159 rung-frames lack a bid or an ask; 156 have mid outside (0.03, 0.97). With spot anchored on the daily ladder centre (B), 55 further rung-frames have no digital implied vol because the mid is above the maximum a zero-drift lognormal digital can price at that strike (e.g. K = 87.99 priced 0.495 with S = 87.81), and 14 have none because the mid is too low for ITM rungs.
- Strike used = `strike.floor` (e.g. 80.99 for "above 80.99"); the 1-cent rounding convention of the settlement is not modelled. Time to expiry = `close - ts` in calendar years (365 d); close always equalled `exp` here. KXWTI "daily" contains two events (Dec 21 and Dec 22 close 23:30Z), T about 1-3 days.
- Implied vol: zero-drift lognormal digital P(S_T > K) = N(d2). For K above S the price is not monotone in sigma; the lower (rising-branch) root is used, and rungs with no root are skipped (counts above). The solver round-trips test prices (0.20, 0.32, 0.50, 0.70 recovered).
- Within a frame the quotes are heavily autocorrelated (same rungs, 30-minute spacing). 1,963 observations in A or 1,894 in B are about 67 rungs observed repeatedly, not 1,900 independent observations.

## 3. Implied vol by series and moneyness: SUPPLEMENTS (not the specified sample)

z = ln(K/S) / (0.32 sqrt(T)). Observation = (frame, rung) with both bid and ask quoted, 0.03 < mid < 0.97, T >= 3 h. Spread = ask - bid on YES, in cents. KXWTIW omitted (0 observations).

### A. Spot = stale perp ref/cs (WTI 81.11, Brent 89.19), all 45 frames, 1,963 observations. Reproduces LADDERFAIR-103's inputs; invalid anchor for Brent.

| series | z bucket | n obs | median IV | IQR (p25-p75) | median spread (c) | median OI | distinct rungs | frames |
|---|---|---|---|---|---|---|---|---|
| KXWTI | z<-0.5 | 247 | 28.8% | 27.0%-31.7% | 4.0 | 13 | 7 | 45 |
| KXWTI | -0.5..0.5 | 256 | 28.5% | 21.3%-98.9% | 4.0 | 167 | 7 | 45 |
| KXWTI | 0.5..1.5 | 92 | 23.0% | 22.1%-23.5% | 4.0 | 62 | 4 | 45 |
| KXWTI | z>1.5 | 26 | 30.3% | 27.8%-31.0% | 4.0 | 1,013 | 3 | 25 |
| KXWTIDIRY | z<-0.5 | 45 | 35.8% | 35.4%-36.2% | 2.0 | 8,210 | 1 | 45 |
| KXWTIDIRY | -0.5..0.5 | 45 | 43.6% | 40.2%-46.7% | 4.0 | 15,146 | 1 | 45 |
| KXWTIDIRY | 0.5..1.5 | 45 | 30.0% | 28.9%-51.7% | 5.0 | 12,073 | 1 | 45 |
| KXWTIDIRY | z>1.5 | 62 | 41.3% | 39.1%-81.4% | 3.0 | 16,881 | 2 | 45 |
| KXBRENTD | z<-0.5 | 253 | 51.8% | 42.7%-78.1% | 2.0 | 260 | 7 | 45 |
| KXBRENTD | -0.5..0.5 | 147 | 917.2% | 11.9%-1731.8% | 1.0 | 68 | 4 | 45 |
| KXBRENTD | 0.5..1.5 | 15 | 15.1% | 14.5%-16.9% | 1.0 | 68 | 2 | 8 |
| KXBRENTD | z>1.5 | 0 | - | - | - | - | - | - |
| KXBRENTW | z<-0.5 | 90 | 57.9% | 46.4%-65.5% | 3.0 | 61 | 2 | 45 |
| KXBRENTW | -0.5..0.5 | 45 | 584.2% | 575.5%-598.2% | 2.0 | 491 | 1 | 45 |
| KXBRENTW | 0.5..1.5 | 64 | 25.2% | 22.5%-29.6% | 3.0 | 289 | 2 | 45 |
| KXBRENTW | z>1.5 | 25 | 34.7% | 34.3%-35.2% | 3.0 | 3,615 | 1 | 25 |
| KXBRENTMON | z<-0.5 | 175 | 36.2% | 35.8%-40.1% | 2.0 | 1,236 | 4 | 45 |
| KXBRENTMON | -0.5..0.5 | 90 | 44.6% | 13.9%-83.6% | 2.0 | 1,900 | 2 | 45 |
| KXBRENTMON | 0.5..1.5 | 135 | 28.1% | 25.4%-29.8% | 2.0 | 3,400 | 3 | 45 |
| KXBRENTMON | z>1.5 | 106 | 36.7% | 34.3%-37.9% | 4.5 | 1,082 | 3 | 45 |

The Brent KXBRENTD/KXBRENTW rows with z below 0.5 (medians 51.8% to 917.2%) are the stale-anchor artifact described in section 2 and carry no information.

### B. Spot = same-frame centre of the daily ladder (KXWTI for WTI, KXBRENTD for Brent), 1,894 observations

Caveat: for KXWTI and KXBRENTD themselves this anchor is circular (spot comes from the same ladder's 0.50 crossing), so their ATM numbers just measure ladder slope. For KXWTIDIRY, KXBRENTW and KXBRENTMON (T of 4 to 11 days) it is independent of the rung priced. It assumes zero drift between the daily expiry and month-end. It is not a perp-implied fair either.

| series | z bucket | n obs | median IV | IQR (p25-p75) | median spread (c) | median OI | distinct rungs | frames |
|---|---|---|---|---|---|---|---|---|
| KXWTI | z<-0.5 | 214 | 25.3% | 24.3%-28.3% | 4.0 | 12 | 6 | 45 |
| KXWTI | -0.5..0.5 | 208 | 26.5% | 23.8%-29.4% | 4.0 | 167 | 7 | 45 |
| KXWTI | 0.5..1.5 | 119 | 25.9% | 25.3%-26.4% | 4.0 | 62 | 5 | 45 |
| KXWTI | z>1.5 | 26 | 32.0% | 29.8%-32.5% | 4.0 | 1,013 | 3 | 25 |
| KXWTIDIRY | z<-0.5 | 45 | 34.9% | 34.5%-35.3% | 2.0 | 8,210 | 1 | 45 |
| KXWTIDIRY | -0.5..0.5 | 45 | 39.2% | 33.9%-40.5% | 4.0 | 15,146 | 1 | 45 |
| KXWTIDIRY | 0.5..1.5 | 45 | 31.2% | 30.2%-54.7% | 5.0 | 12,073 | 1 | 45 |
| KXWTIDIRY | z>1.5 | 62 | 42.1% | 39.7%-82.0% | 3.0 | 16,881 | 2 | 45 |
| KXBRENTD | z<-0.5 | 163 | 26.3% | 25.4%-27.7% | 2.0 | 509 | 5 | 45 |
| KXBRENTD | -0.5..0.5 | 140 | 26.1% | 24.1%-27.7% | 2.0 | 114 | 4 | 45 |
| KXBRENTD | 0.5..1.5 | 100 | 29.0% | 27.9%-30.8% | 1.0 | 68 | 3 | 45 |
| KXBRENTD | z>1.5 | 7 | 33.3% | 32.8%-35.2% | 1.0 | 500 | 1 | 7 |
| KXBRENTW | z<-0.5 | 45 | 33.9% | 30.9%-35.7% | 3.0 | 61 | 1 | 45 |
| KXBRENTW | -0.5..0.5 | 90 | 33.0% | 31.9%-35.4% | 3.0 | 379 | 2 | 45 |
| KXBRENTW | 0.5..1.5 | 27 | 32.5% | 31.8%-36.5% | 4.0 | 247 | 2 | 19 |
| KXBRENTW | z>1.5 | 62 | 40.4% | 37.4%-41.6% | 3.0 | 3,358 | 2 | 37 |
| KXBRENTMON | z<-0.5 | 130 | 30.0% | 28.6%-31.7% | 2.0 | 1,373 | 3 | 45 |
| KXBRENTMON | -0.5..0.5 | 125 | 27.5% | 13.1%-36.1% | 2.0 | 1,229 | 3 | 45 |
| KXBRENTMON | 0.5..1.5 | 95 | 35.9% | 34.7%-36.8% | 2.0 | 3,400 | 3 | 45 |
| KXBRENTMON | z>1.5 | 146 | 39.8% | 37.1%-42.0% | 3.0 | 1,756 | 4 | 45 |

### Reading A and B against realised vol (WTI: 35.6% full / 31.0% 14d / 24.9% 7d; Brent: 62.8% full, 34.1% with both spike candles trimmed / 31.1% 14d / 25.2% 7d)

- **1-day rungs.** KXWTI median IV is 25.3-26.5% for z up to 1.5 in B (23.0-28.8% in A), 32.0% / 30.3% for z above 1.5 (3 rungs). That is below the 30-day (35.6%) and 14-day (31.0%) realised vol and about equal to the 7-day (24.9%). KXBRENTD in B is 26.1-29.0% against 31.1% (14d). So "1-day rungs below realised" holds against the 14-day and 30-day numbers and is a tie against the 7-day number; the gap is 3 to 10 vol points, not a large one.
- **Month-end WTI.** KXWTIDIRY medians are 34.9% / 39.2% / 31.2% / 42.1% across the four buckets in B (A: 35.8 / 43.6 / 30.0 / 41.3), that is 0-11 points above the 14-day realised (31.0%) and 6-17 points above the 7-day (24.9%). The upper IQR bound reaches 54.7-82.0% in the right-wing buckets, which comes from two things: the K = 85 rung re-pricing described below, and the K = 100 / 105 rungs priced at 0.02-0.05 against a fat-tailed fair of 0.002-0.005 (IV 64-83%).
- **Month-end Brent.** KXBRENTMON in B is 35.9% (z 0.5-1.5) and 39.8% (z > 1.5), versus 31.1% 14d and 25.2% 7d, i.e. 5-9 points above the 14-day and 11-15 above the 7-day. In A (stale ref, Brent spot too high by about 1.3%) the same buckets read 28.1% and 36.7%, so **whether Brent's wing looks rich depends on a spot choice that the closed perp cannot settle**. KXBRENTW (4 days) is 32.5% / 40.4% in B.
- **The headline 55% at K = 85 is the end of a time series, not its level.** DIRY K = 85 quoted 0.16/0.22 (mid 0.19) at 23:36Z, drifted to 0.15/0.20 overnight (IV about 29-31%), then stepped to 0.24/0.29 at 15:52Z and 0.25/0.33 at 16:23Z (IV A 53%, B 56%), where it sat until 0.26/0.33 at 21:28Z and 21:58Z (A 55%, B 59%). The perp was closed throughout, so there is no underlying move to explain a +9c mid change in an hour; it is a quote re-set by the book's makers on a 5-contract (yes-bid 5.0, ask 5.13) top of book. LADDERFAIR-103's 55% / 45% / 83% at K = 85 / 90 / 105 reproduce, to the precision it states, from the 2158 frame in table A (55.2% / 45.1% / 82.6%). Its 48% at 95 and 64% at 100 use mids of 0.025 which my rung filter (0.03 < mid) excludes. Its "16-23%" for 1-day KXWTI rungs corresponds to the K = 81.49 / 81.99 / 82.49 rows (16.2% / 21.1% / 22.9%) in the 2158 frame with the stale anchor; the same three rungs read 26.3% / 26.7% / 26.8% with the daily-ladder-centre anchor, and the 1-day ATM rows in that frame are not 16-23% at all (K = 80.99: 354% under A, 32.7% under B).

## 4. Fat right wing: KXWTIDIRY and KXBRENTMON, z > 0.5, NO bought at the ask: SUPPLEMENTS

Definitions: YES price = mid; Gaussian fair = P(S_T > K) at 32%; fat fair = 0.70 N(sigma) + 0.20 N(1.5 sigma) + 0.10 N(2.2 sigma) with sigma = 32%, zero drift. NO ask = 1 - YES bid. Fee = 0.07 x p x (1-p) per contract at p = NO ask (unrounded). Net NO edge per contract = (1 - fat fair) - NO ask - fee, held to settlement, no exit cost, no hedge cost. "Main set" = both sides quoted and 0.03 < mid < 0.97 (the same rung filter as section 3): 348 (frame, rung) observations, 9 distinct rungs, 45 frames. "Extended set" drops the mid filter (bid > 0 and ask quoted): 443 observations, 11 rungs.

### Main set, anchor A (spot = stale perp ref)

| series | n | rungs | mean YES mid | mean Gaussian fair | mean fat fair | mean NO ask | mean fee | mean gross NO edge vs fat | mean NET NO edge vs fat | mean NET vs Gaussian |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTIDIRY | 107 | 3 | 0.1212 | 0.0951 | 0.1202 | 0.8998 | 0.59c | -2.01c | -2.60c | -0.08c |
| KXBRENTMON | 241 | 6 | 0.1065 | 0.1149 | 0.1435 | 0.9093 | 0.54c | -5.28c | -5.81c | -2.95c |
| both | 348 | 9 | 0.1110 | 0.1088 | 0.1364 | 0.9064 | 0.55c | -4.27c | -4.82c | -2.07c |

### Main set, anchor B (spot = daily ladder centre)

| series | n | rungs | mean YES mid | mean Gaussian fair | mean fat fair | mean NO ask | mean fee | mean gross NO edge vs fat | mean NET NO edge vs fat | mean NET vs Gaussian |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTIDIRY | 107 | 3 | 0.1212 | 0.0899 | 0.1151 | 0.8998 | 0.59c | -1.49c | -2.08c | +0.44c |
| KXBRENTMON | 241 | 6 | 0.1065 | 0.0798 | 0.1084 | 0.9093 | 0.54c | -1.76c | -2.30c | +0.56c |
| both | 348 | 9 | 0.1110 | 0.0829 | 0.1104 | 0.9064 | 0.55c | -1.68c | -2.23c | +0.52c |

### Observations with NET edge of at least 2c for buying NO (vs the fat-tailed fair)

| anchor | set | obs with net edge >= 2c | share of set | distinct rungs | distinct frames | longest consecutive-frame run | of those, NO ask > 0.93 | (reference) net >= 2c vs Gaussian |
|---|---|---|---|---|---|---|---|---|
| A (stale ref) | main | 2 of 348 | 0.6% | 1 | 2 | 2 | 0 of 2 | 32 of 348 |
| B (ladder centre) | main | 11 of 348 | 3.2% | 1 | 11 | 8 | 0 of 11 | 46 of 348 |
| A | extended | 2 of 443 | 0.5% | 1 | 2 | 2 | 0 of 2 | 32 of 443 |
| B | extended | 11 of 443 | 2.5% | 1 | 11 | 8 | 0 of 11 | 46 of 443 |

- Every edge observation is **one rung, KXWTIDIRY K = 85**, and only after its re-set. Under A the two observations are the 21:28Z and 21:58Z frames (net +2.56c and +2.57c). Under B the 11 frames are 16:23Z through 19:56Z (8 consecutive, +2.25c to +2.71c), 20:57Z (+2.77c), 21:28Z (+3.65c) and 21:58Z (+3.86c); 20:26Z fell to +1.71c on a 0.24 bid. In the 32 frames before 15:52Z the same rung's net edge was -9.02c to -3.41c under B.
- **No KXBRENTMON observation ever clears 2c net vs the fat fair, under either anchor.** KXBRENTMON median net edge by rung under B: K = 91.99 -2.37c, 93.99 -2.64c, 95.99 -2.73c, 97.99 -1.86c, 99.99 -2.46c, 101.99 -1.19c. Under A: -9.38c, -7.75c, -6.02c, -3.94c, -3.72c, -1.94c (YES is cheaper than the fair that the high Brent ref implies).
- NO ask above 0.93, the "not worth the risk room" screen: **54.0% of all 348 main-set observations (188) and 63.9% of the 443 extended-set observations (283)**; but none of the edge observations (0 of 2, 0 of 11) are above 0.93. They sit at NO ask 0.74-0.75 (K = 85), which is where the bot would have to risk about 75c to make about 2.5-3.9c. Rungs by median NO ask: K = 85: 0.85, K = 90: 0.95, K = 95-105: 0.99 (WTI); K = 91.99: 0.78, 93.99: 0.87, 95.99: 0.93, 97.99: 0.96, 99.99: 0.99, 101.99: 0.99 (Brent).
- Depth: in the re-set frames the YES bid, which is what a NO buyer lifts, was 5 to 25 contracts at the touch (e.g. 5.0 in the 21:58Z frame, 11.28 from 16:23Z to 19:26Z, 200 in two frames). That is a few dollars of capacity at the +2.5c to +3.9c level.
- The KXWTIDIRY far rungs (K = 100, 105) show a *positive* net NO edge vs the fat fair of only +0.43c to +0.76c (median, extended set, K = 100 and 105) at a NO ask of 0.99: one cent of margin on 99c at risk, and the fat fair at 0.002-0.005 is a model number, not a measurement.
- The mean net edge is negative against the fat fair in both anchors (-4.82c A, -2.23c B) and about zero to slightly positive against the plain Gaussian at 32% under B (+0.52c). In other words, on this weekend the right wing is priced close to a Gaussian at 32%, which is *below* the fat-tailed fair the idea proposes to sell against. The "edge" over the fat fair that LADDERFAIR-103 expects exists only on the one rung that was re-set upward during the weekend.

## 5. Settled outcomes and Brier

- `data/meta/settled.json` is `{}` (empty).
- None of the 67 in-scope ids settled inside the ledger: the earliest close among the KXWTI / KXBRENTD ids still listed in the last frame is 2026-12-21 22:00Z, after the last snapshot (2026-12-20 21:58Z). The 12 ids that disappear before the last frame were all `active` with closes at or after 2026-12-21 22:00Z when last seen (last-seen vol24 0.42 to 310.0); none settled. Why they left the snapshot is not established (LESSONS.md says snapshots drop vol24 = 0 markets; that is the likely reason, unverified).
- `data/fills/*.jsonl` contains 0 fills on any KXWTI* or KXBRENT* instrument (24 fills in the one file, all other series).
- **There are no settled KXWTI or KXBRENTD daily rungs, so the Brier of the perp-implied fair vs the market mid cannot be computed.** The first KXWTI/KXBRENTD daily outcomes settle 2026-12-21 (KXBRENTD 22:00Z, KXWTI 23:30Z) and the month-end ladders on 2026-12-31. A perp-implied fair from a closed perp will not be scorable at any rate; the Brier test needs frames where the perp was open.

## 6. What would falsify the thesis

The thesis is falsified, for the purposes of this desk, if any of the following shows up once the perp is open and the ledger has settled outcomes. (1) In open-perp frames (first possible: Sun 2026-12-20 23:00Z onward), the month-end right-wing mids are at or below the fat-tailed fair on average, as they already are in the closed-perp supplements here (mean net NO edge -2.2c under B, -4.8c under A, with the single rung showing 2c+ being the one that was re-set up on a weekend). (2) The DIRY K = 85 re-set mean-reverts when the perp reopens, so the edge was a weekend quoting artifact rather than a stable premium. (3) The Brent ladders and the perp stay about 1.3% apart after the open (88.0 vs 89.19 here): then the NO edge on KXBRENTMON is a feed-basis question and not a vol premium, and any fair built on the perp ref mis-prices by about 1.2 dollars. (4) Realised vol on the next candles runs above the implied vols quoted here (about 31-42% on the month-end right wing in B), or a fat-tail event (a jump of the size of the 11-24 Brent spike or larger) occurs in a window where NO is held; a single 100c loss on 75c risked erases about 20 to 30 contracts of 2.5c edge. (5) After 2026-12-31 the realised NO edge on the month-end ladders over the first three monthly cycles is below the idea's own +1c kill line. None of these can be assessed from the ledger as it stands.

## 7. Sample size and limits, stated plainly

- 45 frames over 22.4 hours, all on a weekend with both crude perps closed; **specified sample = 0 frames**. The perps' bid/ask and ref never changed. The realised-vol windows end the previous Friday.
- The supplements (A, B) are about 67 rungs repeatedly observed; effective independent observations are on the order of the number of distinct rungs, not the 1,900 raw counts. The "persistence" of the 2c edge (8 consecutive frames) is a single quote state of one rung, not 8 independent tests.
- Two anchors (stale ref, daily ladder centre) give opposite signs for the Brent wing premium; neither is an open-perp fair.
- No settled outcome exists for any rung of the six series; nothing here is a P&L estimate, Brier score or proof of edge. The fees are computed unrounded per contract, so the order-level round-up to a cent (which can add up to about 1c on small lots) is not in the net edges.
- Open items for the next shift, once the perps reopen: rerun `volterm.py` unchanged on frames after Sun 23:00Z; check whether the Brent perp ref converges to about 88; re-measure DIRY K = 85 mids.
