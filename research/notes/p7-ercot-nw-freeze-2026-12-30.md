# P7 INVENTORY-717, December 2026 ERCOT monthlies at three hubs - frozen 2026-12-30, before the last intervals print

Author: P7 researcher subagent (for the lead). Paper only. Script `research/notes/code/p7_ercot_nw_freeze.py` (stdlib + `engine.panel`, `python3 -I`, writes only the three files below, nothing under `data/`), output `p7-ercot-nw-freeze-2026-12-30.out.txt`, inputs `p7-ercot-nw-freeze-2026-12-30.input.json`, frozen calls `p7-ercot-nw-freeze-2026-12-30.frozen.json`.
**No-look-ahead clock:** power file `data/meta/power_spp.json` fetched **2026-12-30 12:36:29Z** (newest interval: Dec 30 label 0630 CPT = 12:30Z) and the newest recorded frame **12:36:29Z** (495 frames scanned). Nothing later is used. The 12-27 Houston freeze (`p7-ercot-dec-mtd-freeze-2026-12-27.md`) stays the registered Houston freeze; section 4 below only refreshes it and agrees with it.
Events settle on 2027-01-01 05:59Z close / 06:00Z expiry. Rules (venue rules text read from the public connector 12:52Z): simple average of all 2,976 15-min NP6-905-CD prices of Dec 1-31 CPT, negatives count, rounded to 2 dp, equality -> No, first published prices, average the available prices if >= 95% of intervals are available.

## 1. Data completeness (`powerspp.mtd`, month 2026-12)
| hub | n | share of 2,976 | mean | days | complete_days (>=92) | first | last |
|---|---|---|---|---|---|---|---|
| HB_HOUSTON | 2806 | 94.2876% | 25.033250 | 30 | 29 | 2026-12-01 | 2026-12-30 |
| HB_NORTH | 2806 | 94.2876% | 20.642113 | 30 | 29 | 2026-12-01 | 2026-12-30 |
| HB_WEST | 2806 | 94.2876% | 20.028952 | 30 | 29 | 2026-12-01 | 2026-12-30 |
(HB_HUBAVG 21.545706 and HB_BUSAVG 21.169027, same 2806, for reference only.)
- Dec 1 and Dec 2 are now back-filled (96 rows each); the 12-27 gap is closed. Dec 1 Houston daily mean 41.9 (third-party read of 12-27: 41.77, unverified), Dec 2 27.2.
- **Missing 170 intervals = 70 of Dec 30 (labels 0645..2400; the file stops at 0630) + 96 of Dec 31 + 4 holes** in finished days: Dec 27 labels 2345 and 2400, Dec 28 label 2400, Dec 29 label 2400. No null prices; every day has 96 rows except those. Reading `engine/powerspp.py`: back-fill skips a day with >= 92 rows (`min_rows`), so the 4 holes will probably never be re-read; Dec 30 and Dec 31 will probably lose their 2400 label the same way (my inference from the pattern, not checked). Expect the recorder to end near 2,970 of 2,976.
- **Today the recorder is below the venue's 95% line** (2,827 needed; 2,806 held, 21 short). It passes after the next two days' back-fill; the recorded final mean will still lack the holes.
- `data/health.json` `stats` of the 12:48:38Z tick (not a slow tick) has no `powerspp` key, so I could not read `pages/errors/last_err` there; the file itself is the evidence it parsed (no nulls, columns line up).
- Nov check (new, same file): recorder Nov mean vs the venue's print: Houston 31.3375 vs 31.37 (-0.0325), North 29.2454 vs 29.28 (-0.0346), West 34.5914 vs 34.62 (-0.0286), 2879 of 2884 intervals. The recorder reads about 0.03 low at all three hubs; unexplained (adders / true-up / 5 missing). A rung flips only if a strike lies within about 0.04 of the final mean; none of the calls below is that close.
- Houston 12-27 slice (Dec 3 .. Dec 27 label 0530): n 2326, sum 56780.76, identical to the 12-27 freeze, so no revision of those intervals.

## 2. Recorded ladders (latest recorded row of each rung, `engine.panel.frames`; the table is the whole ledger for these events, all frames since 12-19)
Only some rungs of each ladder are recorded; stale rows are marked. YES bid / ask and displayed size, last, cumulative `vol`, `vol24`, open interest.
| rung | yes bid / ask | size bid / ask | last | vol | vol24 | oi | last seen (age at 12:36Z) | frames |
|---|---|---|---|---|---|---|---|---|
| **HOU T20** | 0.96 / 0.99 | 192.0 / 100.0 | 0.95 | 385.86 | 32.92 | 179.01 | 12-24 12:40Z (143.93 h) | 81 |
| HOU T30 | 0.03 / 0.09 | 100.0 / 100.0 | 0.09 | 2598.87 | 20.89 | 904.48 | 12-28 06:47Z (53.81 h) | 315 |
| HOU T35 | 0.02 / 0.06 | 100.0 / 4.0 | 0.02 | 3140.08 | 50.0 | 983.5 | 12-30 12:36Z (0 h) | 285 |
| HOU T40 | 0.01 / 0.04 | 100.0 / 27.0 | 0.03 | 500.0 | 100.0 | 400.0 | 12-28 03:42Z (56.9 h) | 47 |
| HOU T100 | 0.01 / 0.05 | 100.0 / 151.0 | 0.01 | 1205.06 | 100.0 | 1200.0 | 12-30 12:36Z (0 h) | 10 |
| **NORTH T20** | 0.75 / 0.89 | 1.0 / 0.27 | 0.74 | 3037.89 | 603.78 | 1410.57 | 12-30 12:36Z (0 h) | 141 |
| NORTH T25 | 0.02 / 0.08 | 124.26 / 50.0 | 0.08 | 258.5 | 0.23 | 113.7 | 12-29 23:50Z (12.77 h) | 113 |
| NORTH T30 | 0.02 / 0.04 | 751.47 / 855.0 | 0.02 | 3820.36 | 50.0 | 1886.78 | 12-30 12:36Z (0 h) | 140 |
| WEST T25 | none / 0.03 | 0.0 / 495.38 | 0.03 | 1814.85 | 0.62 | 1171.32 | 12-30 12:36Z (0 h) | 19 |
| WEST T40 | none / 0.08 | 0.0 / 217.0 | 0.08 | 1416.17 | 1.17 | 583.0 | 12-28 05:15Z (55.36 h) | 33 |
| WEST T100 | none / 0.07 | 0.0 / 50.0 | 0.07 | 7.58 | 1.34 | 1.34 | 12-28 05:15Z (55.36 h) | 33 |
- Houston T45/T50/T60/T65 and T10/T15/T25; North T10/T15/T35/T40/T45/T50/T60/T65/T100; West T10/T15/T20/T30/T35/T45/T50/T60/T65: **never recorded**. West has no yes bid on any recorded rung (a NO cannot be bought there; the NO side only has a resting bid).
- Outside the ledger, a public connector read at 12:52:57Z (venue's own listing, not used by the script): North lists T10, T15, T20, T25, T30, T35, T45, T60, T100 (T10 and T15 yes bid 0.94 for 202 and 251, no ask); West lists T0, T15, T25, T30, T40, T60, T100 (T0 yes bid 0.99 for 875; T15 bid 0.93 for 202; T30 ask 0.06 for 231; T60 ask 0.07 for 90). The ledger's recorded rungs matched the venue where both exist (West T25 ask 0.03 / 495.38; North T30 0.02 / 0.04).

## 3. The rule, and what it says
**The rule is the 12-27 note's comparison, not a new one.** The 12-27 script prints for each strike K the mean the MISSING intervals must average for the month to finish above K (`need = (K*2976 - sum)/missing`) beside the highest mean of a window of that many filed intervals (window = missing count, step 24 intervals) and the note called T20 YES (need far under every window) and T30..T100 NO (need over the highest window). It never wrote a numeric rule for the middle, so the script applies the same comparison in both directions and nothing else: **YES if need < the lowest same-length window mean; NO if need > the highest; otherwise NO CALL**; also NO CALL if a hub has fewer recorded intervals than the 12-27 freeze had (2,326). The script replays the rule on the 12-27 Houston slice and reproduces all seven 12-27 calls (needs 4.21, 50.00, 72.89, 95.78, 141.57, 210.24, 370.49; windows 14.95 / 34.95). **Not used:** the 12-27 judgement terms (expected final mean 22-25, tail probabilities); they are a judgement, not a rule, and I did not extend them to North or West. Coverage test: all three hubs hold 2,806 intervals (> 2,326), so no hub is NO CALL for lack of data.
"Recorded-days-only bound" below = the final mean if the 170 unrecorded intervals all equal the hub's lowest / highest recorded 15-min price (a bound from recorded prices only, not a worst case: ERCOT prints up to $5,000); "decided at min/max" means the rung is settled even at that extreme.

### Frozen table (window = 170 intervals; "win<=need" is DESCRIPTIVE only, the share of the 110 overlapping filed windows whose mean is <= need, not used by the rule)
**HB_HOUSTON** KXERCOTHOUM-01DEC26: sum 70243.30, MTD 25.0333, windows min 4.404 / max 38.947, 15-min min -20.17 / max 105.18; final if rest = recorded min 22.4511, = MTD 25.0333, = recorded max 29.6115.
| rung | need (mean of missing for YES) | call | win<=need | bound | quote vs call |
|---|---|---|---|---|---|
| T10, T15 | -238.137, -150.608 | YES | 0.000 | decided at min | not recorded |
| T20 | -63.078 | **YES** (12-27: YES) | 0.000 | decided at min | mid 0.975 (stale 144 h): YES ask 0.99 size 100, payoff if right 0.01 |
| T25 | 24.451 | NO CALL | 0.545 | open | not recorded; MTD 25.03 sits on the strike |
| T30 | 111.981 | **NO** (12-27: NO) | 1.000 | decided at max | mid 0.06: NO ask 0.97 size 100 (53.8 h old), payoff 0.03 |
| T35 | 199.510 | **NO** (NO) | 1.000 | decided at max | mid 0.04: NO ask 0.98 size 100, payoff 0.02 |
| T40 | 287.039 | **NO** (NO) | 1.000 | decided at max | mid 0.025 (56.9 h old): NO ask 0.99, payoff 0.01 |
| T45, T50, T60, T65 | 374.569, 462.098, 637.157, 724.686 | NO | 1.000 | decided at max | not recorded |
| T100 | 1337.392 | **NO** (NO) | 1.000 | decided at max | mid 0.03: NO ask 0.99 size 100, payoff 0.01 |

**HB_NORTH** KXERCOTNORTHM-01DEC26: sum 57921.77, MTD 20.6421, windows min 3.840 / max 37.751, 15-min min -25.49 / max 97.52; final if rest = min 18.0069, = MTD 20.6421, = max 25.0337.
| rung | need | call | win<=need | bound | quote vs call |
|---|---|---|---|---|---|
| T10, T15 | -165.657, -78.128 | YES | 0.000 | decided at min | not in the ledger (venue shows yes bid 0.94 / no ask, 12:52Z) |
| **T20** | **9.401** | **NO CALL** | 0.055 | open | mid 0.82 (0.75/0.89, size 1.0/0.27: dust), last 0.74, vol24 603.78, oi 1410.57 |
| T25 | 96.931 | **NO** | 1.000 | open (max-price bound reaches 25.03 > 25) | mid 0.05 (12.8 h old): NO ask 0.98 size 124.26, payoff 0.02 |
| T30 | 184.460 | **NO** | 1.000 | decided at max | mid 0.03: NO ask 0.98 size 751.47, payoff 0.02 |
| T35, T40, T45, T50, T60, T65, T100 | 271.990, 359.519, 447.048, 534.578, 709.637, 797.166, 1409.872 | NO | 1.000 | decided at max | not recorded |

**HB_WEST** KXERCOTWESTM-01DEC26: sum 56201.24, MTD 20.0290, windows min -0.370 / max 43.072, 15-min min -26.75 / max 111.90; final if rest = min 17.3568, = MTD 20.0290, = max 25.2770.
| rung | need | call | win<=need | bound | quote vs call |
|---|---|---|---|---|---|
| T10, T15 | -155.537, -68.007 | YES | 0.000 | decided at min | not in the ledger (venue: T15 bid 0.93 for 202, T0 bid 0.99 for 875) |
| T20 | 19.522 | **NO CALL** | 0.482 | open | not recorded |
| T25 | 107.052 | **NO** | 1.000 | open | yes ask 0.03 for 495.38, no yes bid: a NO cannot be bought, only rested; last 0.03, vol 1814.85, oi 1171.32 |
| T30, T35, T45, T50, T60, T65 | 194.581, 282.110, 457.169, 544.699, 719.757, 807.287 | NO | 1.000 | decided at max | not recorded |
| T40 | 369.640 | **NO** | 1.000 | decided at max | yes ask 0.08 for 217 (55 h old), no yes bid |
| T100 | 1419.993 | **NO** | 1.000 | decided at max | yes ask 0.07 for 50 (55 h old), no yes bid |

Summary of frozen calls: **Houston** T10-T20 YES, T25 NO CALL, T30 and above NO (unchanged from 12-27). **North** T10-T15 YES, **T20 NO CALL**, T25 and above NO. **West** T10-T15 YES, **T20 NO CALL**, T25 and above NO.
Honest reading of the one live rung: North T20 needs the 170 unrecorded intervals (Dec 30 after 0630, Dec 31, 4 holes) to average more than **9.40**. The filed month's own windows sit below that in 5.5% of cases (Dec 6, Dec 25-26 holiday lows), which the rule does not turn into a call; the market's mid is 0.82 on a 1-lot / 0.27-lot touch. North T20 and West T20 are exactly where this freeze is silent.
"Payoff if right" is the gross touch price, before the taker fee (ceil(0.07*C*p*(1-p)), about 0.2c a contract at 100 lots on a 0.97 side) and before spread to exit; every size is displayed size, and for stale rows (up to 144 h) it is not a live quote. The 1-3c carry is the 12-27 note's own scale and is an information seat, not a trade: nothing here is sized or seated.

## 4. Houston refresh vs the 12-27 freeze
All seven 12-27 calls (T20 YES; T30, T35, T40, T50, T65, T100 NO) are reproduced with Dec 1-2 now in the file (needs -63.078, 111.981, 199.510, 287.039, 462.098, 724.686, 1337.392; the 12-27 third-party-adjusted needs were 56.4 / 88.9 / 121.4 for T30/T35/T40 with 458 missing, now 170 missing). Houston Dec 28 and Dec 29 daily means 22.4 and 31.7 (12-27 note expected the rest at 10-25): Dec 29 sits at the upper end of the filed month, and is why the Houston MTD rose 24.41 -> 25.03. The 12-27 statement of an expected final Houston mean of 22-25 is not re-frozen here; for reference the final is above 25.0333 only if the last 170 intervals average above 25.0333, and above 24.45 for T25.

## 5. Scoring plan (after settlement; none of it is run yet)
1. **When:** settlement expected 2027-01-01 06:00Z; the Nov precedent settled 10.3 h after close (about 16:15Z). Run after 17:00Z; if `data/meta/settled.json` has no result for `K:KXERCOTNORTHM-01DEC26-T*`, rerun on 2027-01-02. The recorder must have back-filled Dec 30-31 (>= 95% = 2,827 intervals).
2. **Compare against Kalshi's settlement value:** `panel.history_markets(data)` / `panel.prints(data)` give the print `v` of each event (Nov: Houston 31.37, North 29.28, West 34.62 are there). For each hub record (a) the print `v`, (b) `powerspp.mtd(data, hub, 2026, 12)` final mean, n and share, (c) their difference (expect about -0.03 as in November; flag anything larger than 0.1 as a data problem), (d) the realised mean of the unrecorded 170 intervals, derived as `(print*2976 - sum)/170`, against the `need` of each rung and the filed window range (was it inside min..max?).
3. **Per rung:** result = print > K (print rounded to 2 dp, equality -> No); a rung with a call is HIT or MISS; NO CALL rungs are not scored but their `need` against the realised remainder is recorded (North T20: realised remainder above or below 9.40; West T20: 19.52; Houston T25: 24.45). Recorded rungs also vs `settled.json` results and vs the quote (mid, and the call-side ask) in the table above; unrecorded rungs are scored only against the print and carry no market column.
4. **Kill rule (INVENTORY-717):** the idea's own text: one miss kills it, where a miss is a DECIDED rung whose decided side loses; it also dies if fewer than 3 decided rungs are quoted 2c or more from certainty by January and February combined, and it seats only with >= 5 independent hub-months, >= 3c net carry, 0 misses. The 12-27 note's stricter headline: one miss on any called rung kills it. I apply the stricter one: **any YES/NO call above that settles the other way kills INVENTORY-717**, counted once whichever hub it is in. Rungs quoted 2c or more from certainty on the called side at the freeze (recorded rows): Houston T30 (3c), Houston T35 (2c), North T25 (2c), North T30 (2c). The idea's decided-rung definition (12-month R_lo/R_hi) is still not in the ledger, so none of these is formally "decided" in the idea's sense (`p7_scorekit_inv717.py` runs a labelled proxy).
5. Do not retune the rule after the print; if North T20 or West T20 resolves, say which side and what the remainder averaged, and leave the rule as written.

## 6. n_eff, honestly
The three hubs, and the 12-27 Houston freeze, are four events from one calendar month that share the same 170 unrecorded intervals, the same weather and the same ERCOT system conditions. The filed daily means of the three hubs correlate 0.70 (Houston-North), 0.70 (Houston-West) and 0.90 (North-West) over 29 complete days (descriptive, same-month, partly common trend). Every call here would fail together on a price spike or a cold snap in the last 1.8 days. **n_eff is 1 hub-month of evidence, at most 2 if West's wind-driven basis counts as separate; it is not 3 or 4.** The pre-registered gate of 5 independent hub-months is therefore 1 of 5 at best after January 1, and "one miss kills" is a single draw. The 12-27 note and the scorekit's `p7_scorekit_inv717.py` count Houston only; this freeze adds events, not independent evidence. Calls on rungs that need 100+ (nearly all of them) are near-certain by arithmetic and carry almost no information about the idea: only rungs with `win<=need` between 0 and 1 (Houston T25, North T20, West T20, all NO CALL) could discriminate, and the rule declines them.

## 7. Problems and limits
- The rule's middle band is the writer's reading of an unwritten step; a different reading (for example adding the 12-27 judgement term, an expected remainder) could give North T20 and West T20 a call. I did not use one, and did not test what it would say.
- Thin or stale quotes: Houston T20 144 h old, several rows 54-57 h; West has no yes bid; North T20 touch is 1.0 / 0.27 contracts.
- Recorder holes (4) and a 21-interval shortfall of the venue's 95% line today; a recorded-vs-print gap of about 0.03 from November.
- `ops/requests/P7-power-mtd-capture.md` named in the task is no longer under `ops/requests/` (filed away); not needed here.

## 8. Hashes (all runs used the ledger as synced; the script ran twice, byte-identical)
- Script `research/notes/code/p7_ercot_nw_freeze.py` sha256 99913508d03dbc4948e23a7d8c054611ae391dcec0c0535b3d375f28952b794d
- `.out.txt` md5 d789f8830adc89fead16432ecc5dd8cb (both runs); `.input.json` md5 5a7735ca6addc8aa4383f0b047bfeb89 sha256 9ff25c127fd9d1a6129f835aa8d04b331b6bba0ff892f63c50abf97e31b97d09; `.frozen.json` md5 d4761d7e0780bb6ddea9e3c9b632951c, **sha256 dedb804db8e0cac90dd56e2ac2aea5083cb771352c65dd634b89ac225b0015a3**.
- `python3 -I research/notes/code/p7_ercot_nw_freeze.py --verify` recomputes from the stored input file only and prints "IDENTICAL to the frozen JSON".
