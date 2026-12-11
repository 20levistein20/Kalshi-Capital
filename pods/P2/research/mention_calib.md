# P2-03 mention calibration: early read (2026-12-09)

`mention_calib.py` (read-only); results `mention_results.json` (get_market, 17:51Z). Pre-call = last
snapshot before call_day + 4h UTC (or the actual close, if earlier).

**Coverage.** Used 6 events with 52 settled strikes: CRM, DOLLARGENERAL, DOCUSIGN, CBRL, AZO, CHWY.
Excluded ADBE, AVGO, MTN (26DEC09): not yet settled (probed strikes active). No snapshots exist from Dec 2 04:45Z to Dec 9 01:36Z, so Dec 3/8 prices are 24-144h old. CBRL closed
Dec 2 18:52Z, not Dec 8 as its ticker says; its Dec 2 04:14Z price is still pre-call.

**Calibration** (gap = mid - YES rate; + favours the thesis)

| set | n | ev | mid | YES | gap | SE iid/clust |
|---|---|---|---|---|---|---|
| all | 52 | 6 | .619 | .654 | -3.5c | 5.4/4.3 |
| band | 20 | 6 | .599 | .650 | **-5.1c** | 11.2/**9.3** |
| band ex-CHWY | 17 | 5 | .581 | .588 | -0.7c | 12.9/10.0 |
| full eligible() | 11 | 4 | .615 | .727 | -11.2c | 13.3/18.2 |
| mid .15-.35 | 1 | 1 | .270 | 1.00 | -73c | - |
| mid .35-.65 | 10 | 6 | .482 | .600 | -11.8c | 14.5/15.0 |
| mid .65-.85 | 9 | 6 | .764 | .667 | +9.8c | 17.3/13.6 |

Band strikes per event (n / mid / YES): AZO 4/.489/.75, CBRL 4/.611/.50, CHWY 3/.695/1.00,
CRM 2/.655/.50, DOCU 4/.600/.75, DG 3/.592/.33.

**Settlement markout**, would-be quotes, band, per contract (fills not modelled):
- NO side: -4.85c (clustered SE 9.34c).
- YES side: +7.85c (9.34c).
- Pooled: +1.50c (SE 0), uninformative: per strike the two sides sum to ask - bid = 3c.
- NO side without CHWY: -0.41c (10.1c).

**Caveats.** 13/20 band books had < 5 contracts at the top of one side; 5-9c spreads were common. AZO and
CBRL fail eligible() (exp 2027-03-31 > max_settle_days 20).

**Verdict.** CHWY 4/4 fits the market's prices. Its four NO-held strikes had pre-call mids of .45,
.535, .735 and .815, so P(all four YES) = 0.144. Unremarkable for one correlated call. The
band sample leans slightly *against* the thesis: -5.1c ± 9.3c (t = -0.55). Without CHWY it is
-0.7c. Both are noise. Twenty strikes in six clusters cannot resolve a few-cent edge. The
pre-registered kill rule decides, not this read: after 20 calls and 800 filled contracts, mean signed
settlement markout < +0.25c, or net P&L < -$300.

## Update 2026-12-10 14:51 UTC (PM, bell C): MTN finalized, CIEN post-call, per-call kill-rule tally

**Inputs.** `mention_results.json` += MTN-26DEC09 (14 strikes, `get_market` status finalized, 14:50Z; 11 YES / 3 NO).
`mention_results_provisional.json` = that + CIEN-26DEC10 from post-call public books (`get_event_odds` 14:49Z: 99c/1c,
status active, result empty, so NOT finalized; 9 YES / 3 NO; PLUG "3+ times" excluded at 0.90/0.94).
Snapshot retention now starts 2026-12-09, so CRM/DG/DOCU/CBRL/AZO are outside the window and the 12-09 table above
cannot be rerun; these numbers cover CHWY, MTN, CIEN only (G = 3 clusters, so the clustered SE is not trustworthy).

| set (provisional file) | n | ev | mean mid | YES rate | gap mid-YES | SE iid / binom-null |
|---|---|---|---|---|---|---|
| all strikes | 37 | 3 | .677 | .811 | **-13.4c** | 5.0 / 6.7 |
| band (= full eligible) | 9 | 3 | .463 | .556 | -9.3c | 14.4 / 15.3 |
| band ex-CHWY | 6 | 2 | .347 | .333 | +1.3c | 20.3 / 19.1 |

Band would-be NO-quote settlement markout: -8.9c (n 9, per strike CHWY -26/-18/-46, CIEN BLUE +45 HEAD -71 SUBS -52,
MTN +36/+23/+29). Finalized-only file (CHWY+MTN): all -15.7c (n 25), band -0.8c (n 6).

**P2-03's own fills, at settlement (fills x result; CIEN at the post-call book):**

| call | contracts | P&L | c/contract |
|---|---|---|---|
| CHWY 12-09 | 70 | -$13.04 | -18.6 |
| MTN 12-09 | 4 | -$0.68 | -17.0 |
| CIEN 12-10 (provisional) | 39 | +$4.93 | +12.6 (BLUE 24 NO +$10.08, INVE 15 NO -$5.16) |
| **resolved total** | **113** | **-$8.79** | **-7.8** |
| COST 12-10 (call 22:00Z), ORCL | 203 + 20 | open | |

**Read.** Kill-rule progress: 3 of 20 calls, 113 of 800 contracts, net -$8.79 against the -$300 line. The rule decides,
not this read, and nothing here triggers it. The one signal with any weight points against the thesis outside the
band: across all 37 strikes, mentions resolved YES 13c more often than their pre-call mid (about 2 binomial SEs). Most
of that comes from 0.85+ favourites printing YES, and the bot does not quote those. Inside the band the read is noise
(9 strikes). **Watch item:** if the band gap stays at or below -5c once n reaches 30 band strikes (about 7 more calls),
pre-register a mutant that halves `lean` (one EVOLVE-BLOCK change). Do not seat it before then.

## Update 2026-12-11 00:55 UTC (PM, bell C): CIEN finalized, COST post-call, tally from fills (`mention_tally.py`)

**Inputs.** `mention_results.json` += CIEN-26DEC10 (12 strikes, `get_market` status finalized 00:51Z; identical to the
12-10 post-call read). `mention_results_provisional.json` = that + COST-26DEC10 from post-call public books
(`get_event_odds` 00:51Z: all 21 open strikes 99c/1c, status active, result empty, so NOT finalized; Kalshi's expected
expiration is 12-24 15:00Z, which is also when the engine will settle P2-03's COST inventory). 10 YES / 11 NO.
ORCL-26DEC10: books still two-sided (e.g. ORAC 46/56), no call yet; P2-03 holds ORAC NO 20.

| set (provisional file, 4 calls) | n | ev | mean mid | YES rate | gap mid-YES | SE iid / cluster |
|---|---|---|---|---|---|---|
| all strikes | 58 | 4 | .644 | .690 | -4.6c | 4.1 / 7.6 |
| band (= full eligible) | 16 | 4 | .399 | .375 | **+2.4c** | 9.6 / 13.4 |
| band ex-CHWY | 13 | 3 | .331 | .231 | +10.0c | 10.7 / 12.5 |

Band would-be NO-quote settlement markout: +2.75c (n 16, clustered SE 13.4c); COST band 6 of 7 NO (CANN/CHUR/GOYT/HOT/
REV/VALU +15..+61c, UBER -33c). The all-strike gap moved from -13.4c (3 calls) to -4.6c: COST's favourites split
(GLP1 .68 and MIDE .64 resolved NO). Finalized-only file (CHWY+MTN+CIEN): all -13.4c n 37, band -9.3c n 9.

**P2-03's own fills at settlement** (`mention_tally.py`, fills x result, fees 0):

| call | fills | contracts | P&L | c/contract |
|---|---|---|---|---|
| CHWY 12-09 | 6 | 35 | -$13.04 | -37.3 |
| MTN 12-09 | 1 | 2 | -$0.68 | -34.0 |
| CIEN 12-10 (finalized) | 7 | 39 | +$4.93 | +12.6 |
| COST 12-10 (provisional, 99/1 books) | 35 | 203 | +$27.28 | +13.4 (REV NO +15.75, HOT NO +8.34, GLP1 NO +6.29, BUYB NO +5.13; EXPN NO -10.55) |
| **total** | 49 | **279** | **+$18.49** | **+6.6** |
| ORCL 12-10 | 4 | 20 open | | |

**Correction.** The 12-10 14:51Z table gave CHWY 70 and MTN 4 contracts. The fills file has 35 and 2 (the P&L figures
were right). The earlier count added the engine's settle rows to the fills, so it counted each contract twice. The
correct resolved total before COST is 76 contracts, not 113.

**Read.** Kill-rule progress: 4 of 20 calls, 279 of 800 contracts, net +$18.49, +6.6c per contract. That is above the
+0.25c line, but COST is one correlated call and supplies 73% of the contracts. Nothing triggers. The band gap moved
from -9.3c to +2.4c (n 16). The halve-lean watch item (band gap <= -5c at n >= 30) is not in play. KEEP, no change.
