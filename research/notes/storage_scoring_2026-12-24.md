# Scoring of STORAGE-305 / 306 / 307 for the 2026-12-23 releases (researcher storage, Head of Research shift 2026-12-24)

Script `research/notes/storage_scoring_2026-12-24.py` (run `python3 -I` from the repo root; deterministic, checked with `cmp`), printed output `storage_scoring_2026-12-24.out.txt`. Ledger synced 2026-12-24 02:43Z (tick 194, 194 frames). The NWS history was re-extracted from the `data` branch commits (344 commits, 12-19 23:22Z to 12-24 02:11Z) with the existing `storage_306_extract_nws.py` into `storage_scoring_2026-12-24_nws_hdd_series.json`. Nothing under `data/`, `engine/`, `fund/`, `strategies/`, `tests/` or the three idea files was touched. Paper only; only public connector reads (`get_market` on KXNATGASD-26DEC2317 rungs) were used.

All protocol definitions are copied from the idea files, untuned. A number "known at decision time T" uses only frames with ts <= T; outcomes appear only in lines marked OUTCOME. "EXT" marks a fact typed in from outside the ledger.

## Verdicts

| idea | independent events scored | pre-declared statistic | threshold | verdict |
|---|---|---|---|---|
| STORAGE-305 (gas-storage print, ladder vs perp) | 1 of 8 releases (needs >= 6 for K2, 16 for promotion) | K2 ratio d(ladder median)/d(perp ref) = **1.19** | kill if pooled slope >= 0.90 on 2027-02-12; promotion needs <= 0.70 on >= 6 releases | **INSUFFICIENT SAMPLE**; the one datum is on the no-lag side but is what an ordinary window gives, so it is not support |
| STORAGE-306 (NWS revision lead-lag) | 11 valid PROXY-L blocks on 3 UTC days (needs 120 on 25) | beta_A / beta_B not evaluable (decision 2027-01-31) | K2 lower 90% bound of beta_A <= 0 | **INSUFFICIENT SAMPLE** (the 12-23 release weather control is clean) |
| STORAGE-307 (API print vs KXEIACRUDEW) | 0 qualifying prints under the protocol's own c0 rule, 1 under the alternative fit (needs 3) | pi1 = 0.02 to 0.14 (mid-fits), pi2 = 0.19 or 0.53 | K1 pi1 >= 0.35; K2 pi1 <= 0.15 and pi2 <= 0.35 | **INSUFFICIENT SAMPLE**; the trade leg had no tradable rung |

## STORAGE-305: release 1, Wed 2026-12-23 17:00Z

Frames (event KXNATGASD-26DEC2317, ladder median = linear 0.5 crossing of two-sided rungs with spread <= 4c, perp = KXHHGASFUTURE ref/cs, perp open at every frame):

| frame (UTC) | min vs print | status | rungs <= 4c | ladder median | perp ref |
|---|---|---|---|---|---|
| 16:14:50 | -45.2 | PRE (newest frame with ts <= print - 15 min) | 24 | 3.2071 | 3.263 |
| 16:45:29 | -14.5 | excluded (print window) | 17 | 3.1771 | 3.242 |
| 17:16:10 | +16.2 | excluded | 25 | 3.1706 | 3.233 |
| 17:46:47 | +46.8 | POST (inside [+30, +60]) | 29 | 3.1585 | 3.222 |

- **K2 input:** d(ladder median) -0.0486, d(perp ref) -0.0410 (|d perp| >= 1c, so it counts), ratio **1.19**. Cut-off: both ends are frames with ts <= the decision time 17:46:47Z (POST). One release, so it is not a pooled slope; K2 is evaluated on 2027-02-12 and this single value sits on the kill side (>= 0.90).
- **It cannot discriminate (descriptive, mine, not pre-declared):** over all ordinary windows of the same length (3 contiguous frames, about 92 min, perp open, same D event, windows touching the print window dropped; 82 overlapping pairs, 41 with |d perp| >= 1c) the pooled slope is **0.92** and the per-pair ratio has median 0.82, p10 0.42, p90 1.24; 17% of them are >= 1.19. For 1-frame (31 min) windows the slope is 0.84. This confirms the STORAGE-306 review: a ratio near 0.9 is what an unremarkable window gives.
- **The print was not a surprise and most of the move preceded it.** Reported draw 101 Bcf against 100-102 expected (EXT, from `p3-eia-gas-calendar-2026-12-23.md`; I did not re-open those pages). Of the PRE-to-POST move, 62% of the ladder's and 51% of the perp's had already happened by the 16:45 frame (before the print window). From 16:45 to POST: ladder -0.0186, perp -0.0200 (ratio 0.93). So it says nothing about how fast the ladder prices a storage surprise.
- **Weather control (STORAGE-306's):** dR over [PRE, POST] = **+0.00 HDD** over 8 city-days, NWS updates used: NYC 16:05Z and 17:18Z, Chicago 15:54Z and 16:58Z (each with generatedAt <= the frame it is paired with). The earlier note's control was stale (series ended 12-22 07:04Z); the refreshed series runs to 12-24 02:11Z. Not flagged (threshold 2.0 HDD). Caveat: new NWS issues arrived in the window but none changed the 4-day HDD, which says this feed shows no weather revision across the print, not that no weather news arrived (the feed is not shown to be fast).
- **K3 replay (rule text, one release):** signal d perp - d ladder = +0.0076, so buy YES on the rung nearest 0.5, KXNATGASD-26DEC2317-T3.160, at the ask 0.49 (bid/ask 0.48/0.49, 500 displayed), taker fee `ceil(0.07*100*0.49*0.51)` = $1.75 per 100 = 1.75c. OUTCOME (EXT; connector `get_market`, 2026-12-24T02:53Z): T3.155, T3.165, T3.170 yes; T3.185, T3.200 no, so the settlement is in (3.170, 3.185]; T3.160 therefore resolved YES (the T3.160 read itself returned HTTP 429; implied by monotonicity). Net = (1 - 0.49) - 0.0175 = **+0.4925 per contract on 1 rung-fill** (K3 needs >= 20 and a mean >= +1c). The same YES at the ask without the signal nets the same, so it tests nothing: the settlement was 1.15 to 2.65c above the POST ladder median and 3.7 to 5.2c below the perp ref.
- **Arithmetic with the idea's own formula, observed inputs:** local dP/dK 0.090 per cent of strike (rung mids within 1.5c of 3.160), cost = half-spread 0.5c + fee 1.75c = 2.25c, break-even unpriced move u* = 0.25c; observed u = +0.76c, 1.6 x the 0.47c noise sd of a ladder-median change (STORAGE-306 note), so the formula gives +4.6c per contract *if* u were real; one observation 1.6 sd from zero does not show that. (The idea assumed cost 3.5c, u* 0.41c; the 12-23 POST rung was 1c wide, so the assumption was conservative here.)
- K1: PRE and POST eligible for this release (1 of 8). Eligibility needed 4+ two-sided rungs <= 4c: 24 and 29 were present, the recorder now keeps far more rungs than the 12 the idea assumed. The ladder median kept rising after POST (3.1592 at 18:17Z to 3.1911 at 21:21Z) together with the perp (3.224 to 3.253); the settlement landed at 3.170 to 3.185, below the 21:21Z median.

## STORAGE-306: interim read (no decision is possible before 2027-01-31)

- With the refreshed NWS series: 182 usable frames (12-20 05:41Z to 12-24 02:27Z), 14 formable 6-h blocks, **11 valid PROXY-L blocks on 3 UTC days** (needs 120 on 25). The same count on PROXY-P (perp) is 11. dR sd 0.84 HDD (was 0.79 on 3 blocks), max |dR| 1.83, nonzero in 5 of 11 blocks.
- beta_B (BEFORE) = +58.9 bp/HDD, beta_A (AFTER) = -70.9 bp/HDD (PROXY-L); +59.5 and -52.5 on the perp. The day-clustered bootstrap uses 3 days and is meaningless. I record the signs only because the idea asked for them to be reported: BEFORE positive and AFTER negative is the direction of "price leads NWS", but 11 blocks cannot support that, and nothing is read from it.
- Descriptive power with the new sds (price sd 107 bp): SE of beta over 120 blocks would be 11.6 bp/HDD, not the 9.2 assumed, so the 90% half-width is about 19 bp/HDD against the 12 to 15 bp/HDD that pays. The test is more underpowered than registered.
- **New structural fact (descriptive, mine): the NWS feed revises in lumps.** Of 349 consecutive updates (both cities) only 20 (6%) changed the 4-day HDD sum at all, and they sit at 05 to 07Z and about 19Z each day (hours 05, 06, 07: 10 of the 20; hour 19: 7). That is why 6 of 11 blocks have dR exactly 0 (blocks that end at 05:41Z and 17:41Z hold no lump). NYC and Chicago often move in opposite directions in the same lump (12-22 19:00Z: +1.67 and -3.08), so the unweighted sum partly cancels. The 12-23 print (17:00Z) fell between lumps, and the next lump (19Z) came two hours after it, so there is no weather confound.
- I did **not** join the lump times to prices: the idea's definitions were fixed before any price was joined, and the same days will be part of its test. An event-time redesign (windows around the lump times, not fixed 6-h blocks) would raise power, but it needs its own pre-registration before anyone looks at the prices; recommendation only.
- The weekend add-on (one point per week) has 0 points: the NWS history starts 12-19 23:22Z, after the first weekend's closing frames.

## STORAGE-307: print 1, API Tue 2026-12-22 21:30Z, EIA Wed 12-23 15:30Z (week ending 12-18)

Ledger frames of KXEIACRUDEW-26DEC23 (recorder keeps rungs with vol24 > 0 only). Pre-API read c0 = the newest frame in the protocol's 20:30-21:25Z window = **21:22:18Z** (7.7 min before the print, so ts <= decision time). It holds 6 rungs (T417-T422, 1-2c wide, median spread 0.02). Rungs T423 and above were not recorded then, so the "full-ladder read, sd free" the protocol prefers does not exist; no connector read was saved in 20:30-21:25Z.

**Qualifying test, |A - d0| >= 3.0** (A = API +2.484 Mbbl, EXT, see unverifiable; d0 = c0 - last EIA level 422.481):
- sd fixed at the earlier 12-rung fit's 3.44 (the protocol's wording for an engine frame): c0 = 422.024, d0 = -0.457, A - d0 = **2.941: does not qualify**.
- sd free on the same six rungs: c0 = 421.840 (sd 3.03), A - d0 = **3.125: qualifies**. With 422.5 as the last level: 2.960 / 3.144, same split.
- So the print is borderline and the classification depends on the sd convention. The protocol text points to the sd-fixed convention, hence "not qualifying, tells nothing" under its own "Not a kill" line. I report both.

**Pass-through pi = (c_k - c0)/(A - d0), same fit variant at both ends** (mid-fit of two-sided rungs; bid-only and ask-only fits bound the centre):

| read | min vs API | spread median | pi mid-fit (sd 3.44 / sd free) | bid-fit to ask-fit pi |
|---|---|---|---|---|
| 21:52:58Z | +23 | 0.21 | +0.13 / +0.21 | -0.32 to +0.62 |
| 22:23:57Z | +54 | 0.18 | +0.09 / +0.21 | -0.31 to +0.54 |
| **22:54:32Z (c1)** | +84 | 0.18 | **+0.02 / +0.07** | -0.32 to +0.38 |
| **23:25:07Z (c1)** | +115 | 0.20 | **+0.14 / +0.17** | -0.24 to +0.60 |
| Wed 14:12:32Z (c2) | +16.7 h | 0.26 | **+0.53 / +0.57** | -0.09 to +1.28 |
| Wed 14:42:42Z (c2) | +17.2 h | 0.22 | +0.19 / +0.14 | -0.46 to +1.75 (YES bids 0.04 on T422/T423: pre-print withdrawal) |

- K1 (priced already, pi1 >= 0.35): point estimates are 0.02 to 0.17, below 0.35, but the ask-fit bound reaches 0.38 to 0.60, so a pi1 >= 0.35 cannot be excluded. K2 (pi1 <= 0.15 and pi2 <= 0.35): pi1 passes on every mid-fit; pi2 is 0.53 at the 14:12Z frame and 0.19 at 14:42Z. I picked 14:12Z as c2 because 14:42Z has near-zero bids on the two nearest-the-money rungs; that choice is post-hoc, so the result is "pi2 between 0.19 and 0.53, undecided". The ladder centre was 423.58 (sd 3.44) at 14:12Z, close to the print (423.309), after sitting near 422.1 for the first two hours after the API.
- **The protocol's noise assumption fails.** It assumed a reading noise of about 0.03 Mbbl from tight quotes. After the API print the ladder was pulled, not frozen: median spread 0.02 -> 0.21, max 0.05 -> 0.38; YES bid sizes on the near rungs fell from 400-1,376 to 1-14 (T420 bid 0.71 -> 0.47, ask 0.73 -> 0.85). The bid-fit and ask-fit centres differ by about 2 Mbbl (a pi half-width of about 0.35, i.e. about 1 Mbbl) against the 0.03 Mbbl the protocol assumed.
- **Trade leg:** the K2-only paper rule (c_f = 422.481 + 0.5 x 2.484 = 423.723, model sd 3.83, edge >= 5c, spread <= 2c, size >= 200) had **0 eligible rungs** at both c1 frames, so there was nothing to trade. For information only, ignoring the spread/size gate, the best model rung was T424 YES at 0.29 (spread 0.20, size 74, model net +0.167 after fee `ceil(0.07*100*0.29*0.71)` = 1.45c), which lost (EIA 423.309 < 424): realised net -0.304 per contract. One print, post-hoc, no evidence either way.
- OUTCOME (EXT): EIA first print 423.309 Mbbl (+0.828 vs 422.481; boereport, opened; connector results for T423 yes, T424 no agree). Realised EIA/API = **0.33** (history slope 0.71 over the year, 0.49 on the P7 holdout). The Reuters poll was a 0.764 Mbbl draw (same page).
- K0 is not triggered: both a pre-API and post-API read exist (from the engine frames, because no researcher connector read was made).

## What is missing, and what the engine would have to log

1. **KXEIACRUDEW (and every weekly ladder): all rungs regardless of vol24**, so c0 is a 12-rung fit with free sd. Today the pre-API frame has 6 of 12 rungs and the 2.94 / 3.13 qualification flip comes from that.
2. **A fast clock (about 2-min frames) for 60 min after the API print (21:30Z Tuesday) and around the EIA print.** The first post-API frame is +23 min, and the withdrawal happened inside it, so the speed of the re-quote is unobservable.
3. **Bid and ask sizes and the withdrawal itself are in the frames, but no estimator for a centre from wide quotes exists in the protocol.** Either fix a rule before the next print (e.g. fit only rungs with spread <= 10c, otherwise report the bid/ask interval) or accept that pi1 will be unmeasurable whenever the quoters pull.
4. **An archive of NWS HDD updates** (the history is reachable only through `data` branch commits; I reached it with a blobless clone, 1,031 commits from 12-20 00:08Z; a squash would erase it).
5. **Settlement values of the non-settled-file series.** `data/meta/settled.json` has 55 entries and none for KXNATGASD or KXEIACRUDEW; I took those outcomes from the connector, and the EIA level from boereport.
6. The API figure and EIA first print as logged ext feeds (the engine has neither).

## No STORAGE-311

I wrote no new idea. Each protocol is at n = 1 (305, 307) or 3 days (306); the one sharp structural finding (NWS revisions in lumps at 05-07Z and 19Z) is a redesign of STORAGE-306's measurement, not a new edge, and I have not tested it against prices so as not to contaminate that test; the 307 quote withdrawal is a design flaw to fix, with no priced edge behind it (n = 1 print). Writing an idea from either would be the volume the brief warns against.
