# Platinum and palladium event markets: inventory, vol, one-frame ladder check, structural checks, verdict (desk P6 quant, 2026-12-23)

Measurement only, nothing built or seated. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` or `pods/` was touched; no Kalshi account tools were called; no commit.
Every figure below is pasted from `research/notes/code/p6_pt_pd_measure.out.txt`, the output of `research/notes/code/p6_pt_pd_measure.py`.
**Rerun:** `cd /home/claude/kalshi-capital && python3 -I research/notes/code/p6_pt_pd_measure.py` (numpy, scipy; a few seconds; deterministic, two runs diffed identical). It reads `data/` plus the saved connector outputs in `research/notes/code/data_p6_pt_pd/` (marked EXTERNAL, each with its `fetched_at`). It imports the helpers of `gold_vol_calibration.py`, as the silver script does.

## Read this first: what the data can and cannot say

- **One frame is not a time series.** The only ladder I could price is ONE hourly platinum event (`KXPLATINUMH-26DEC2314`, close 19:00Z), ONE page of it (12 of an unknown number of rungs, the upper wing only: K 1347.99-1353.49), read at 18:29:19Z. It has no outcome yet in my hands. Nothing in this note can establish an edge; it can only say whether one is visible, and it is not.
- **Connector budget stopped by HTTP 429.** The palladium hourly event read returned 429 (palladium hourly ladder: MISSING). I then made two more reads (a no-query perps search that returned 30 equity perps, no metals; and a page-2 read with a cursor that the server called invalid) and one re-read of the platinum event with `limit` 50, which also returned 429. I stopped there and did not retry. The re-read after the first 429 was a judgment call and arguably a retry; flagging it. Server-reaching calls: 7; three more were refused client-side for `limit` above the tool's cap. Missing as a result: platinum hourly rungs at/below 1347.49 (the at-the-money half), the whole palladium hourly ladder, quotes for every monthly extreme rung except the one the recorder already holds, the 15-minute markets' rules and quotes, and a fresh public perp read.
- **The spot is stale against the ladder by 7.9 minutes.** The perp level is the last row of `data/meta/perp_tape.json` (12-23 18:21:26Z, ref $1,346.30); the connector's perp search failed to return it. This alone changes the ladder-implied vol from 0.22 to anything between 0.10 and 0.55 (S3 profile). Treat every IV in S3 as conditional on a spot I could not pin.
- **Candles are 18.5 h old** (last candle ends 12-23 00:00Z), so the realised vols below are as of then.

## Answers

### Q1. Inventory (S1 of the output)

Series in the Kalshi catalogue starting KXPLATINUM / KXPALLADIUM (`data/cache/kalshi_series.json`, 12-22 23:39Z), the config, the archive:

| series | what it is | open event 12-23 18:29Z (connector search, EXTERNAL) | in P6 `series_by_pod` | rungs with rules text in `data/meta/rules.json` | market-frames in `data/snaps` (178 frames) |
|---|---|---|---|---|---|
| KXPLATINUMH / KXPALLADIUMH | hourly, close on the hour, above-K digital on the Pyth 1-minute close | yes: `-26DEC2314`, close 19:00Z, strikes every $0.50 (platinum 1344.49-1346.49 listed around the money; palladium 922.49-924.49) | no | 0 | 0 |
| KXPLATINUM15M / KXPALLADIUM15M | 15-minute up/down vs a start-of-window target (title: platinum $1,344.987, palladium $922.700) | yes: `-26DEC231330` | no | 0 | 0 |
| KXPLATINUMHIGHM / LOWM | monthly path max / min, Pyth 1-minute closes, window 12-09 17:20 ET to 12-31 24:00 ET | yes: `-31DEC26` | yes | 8 each | HIGHM 0; LOWM 4 (one rung) |
| KXPALLADIUMLOWM | monthly path min | yes | yes | 8 | 0 |
| KXPALLADIUMHIGHM | monthly path max | yes (strikes 950-1100 in the sample) | **no** (the config has the LOW side only) | 0 | 0 |
| KXPLATINUMHIGHY / LOWY, KXPALLADIUMHIGHY / LOWY | yearly path extremes | none open in the search | no | 0 | 0 |

- **No daily and no weekly platinum or palladium series exists** in the catalogue, and each `search_markets` query returned 4 open events with `more_available` false.
- Recorded vs not: of 178 frames, platinum and palladium appear as **perps only** (`P:KXPLATINUMPERP`, `P:KXPALLADIUMPERP`, 178 each). The only metal-event market of these two metals ever recorded is `KXPLATINUMLOWM-31DEC26-T1175` (4 frames, 12-23 16:45-18:17Z). The hourly and 15-minute series are not configured at all. The monthly rungs that are configured are mostly missing: `recorder.max_markets` is 160, ranked by vol24 (P8's request `ops/requests/P8-recorder-ladder-slots.md`).
- **Strikes** (monthly): platinum LOWM 1125, 1175, 1225, 1275, 1300, 1325, 1350, 1375 (spacing 25-50 dollars); platinum HIGHM 1400-1500 step 25, then 1550, 1600, 1650; palladium LOWM 675, 725, 775, 825, 850, 875, 900, 925. **Hourly** rung spacing $0.50 (about 3.7 bps of platinum).
- **Settlement:** every one of them settles on `Pyth - Platinum` / `Pyth - Palladium` (the hourly rules: "close price of the 1-minute candlestick ... above K USD/ounce", rounded to 2 dp, the candle timestamped at the minute before the stated time; monthly: "any one-minute closing price ... strictly above/below $K"). The perp's `ref` is the same family of index (one point: Pyth at 18:15:00Z $1,344.987, from the 15M title, EXTERNAL, vs tape ref $1,345.20, +1.6 bps; n = 1, sign unestablished).
- **Spread, size, volume (hourly platinum, the 12 rungs read):** spread min 5c, median 7c, max 10c; 10 of 12 rungs two-sided; bid size 14-27 contracts, ask size 6 (12.6 on the last); **vol24 0 and open interest 0 on every rung** (the event is new, last updated 17:45Z). Monthly platinum T1175: bid 0.03 / ask 0.13 (100/200) in 3 of 4 frames, 0.02/0.12 in one; vol24 247.26 and OI 247.26 (the same number: every open contract was traded within the last day). Palladium quotes and every other monthly rung: not read.

### Q2. Ladder-implied vol vs realised, per-rung edge (S2, S3)

Realised vol (trading-hour, annualised; weekend closure removed; windows end 12-23 00:00Z):

| perp | 7d | 14d | 30d | 30d, candles ending 19Z (the 18-19Z hour before the hourly close; n=22) | tape 24h, returns >= 8 min |
|---|---|---|---|---|---|
| platinum | 0.362 (n=115) | 0.447 (n=230) | 0.485 (n=507) | 0.272 | 0.409 |
| palladium | 0.408 | 0.509 | 0.584 | 0.423 | 0.424 |
| gold (context) | 0.235 | 0.300 | 0.335 | n/a | 0.232 |
| silver (context) | 0.419 | 0.553 | 0.636 | n/a | 0.479 |

The 12-22 figures (platinum about 0.41, palladium about 0.49, called 30d hourly vol) do NOT reproduce here: this script gives 0.485 / 0.584 at 30d (0.447 / 0.509 at 14d) from the same candles and helper; I did not find why (window start or flat-hour handling are the candidates) and did not chase it. The 7d vol is well below the 14d and 30d for both metals. Excluding flat hours changes nothing (platinum 7d 0.362 both ways).

**Hourly platinum ladder** (EXTERNAL, fetched 18:29:19Z; 0.511 trading hours = 30.7 minutes to close; spot = tape ref $1,346.30 from 7.9 minutes earlier):

| quantity | value |
|---|---|
| least-squares IV on the 10 two-sided mids at spot = ref | **0.222** (rmse 2.99c), i.e. IV/RV7 0.61, IV/RV14 0.50, IV/RV30 0.46 |
| per-rung IV from bid / mid / ask (K 1347.99 to 1352.49) | 0.146-0.258 / 0.180-0.332 / 0.223-0.387 (rises with K, i.e. a smile that is partly the spread and the spot) |
| best-fit IV if the true spot were ref - $1 / - $2 / - $3 / - $4 | 0.310 / 0.391 / 0.469 / 0.545 (rmse 1.60 / 0.86 / 0.82 / 1.13c) |
| spot that fits the mids best at the 7d / 14d / 30d vol | $1,344.63 / $1,343.60 / $1,343.11 (rmse 1.04 / 0.77 / 0.87c), i.e. ref minus $1.67 / $2.70 / $3.19 |
| sd of an 8-minute change of the ref (24h tape, n=709) | 0.153% = $2.06 |

Two readings fit the same quotes and one frame cannot separate them: (A) the ladder prices platinum at about half its recent vol (0.22 vs 0.36-0.49) around a spot of $1,346.3, which would be a large vol mispricing; (B) the ladder is centred $1.7-3.2 lower than my 8-minute-old ref (a one-sd move for 8 minutes at 0.41 vol) and prices the 7d-30d realised vol with a rmse of 0.8-1.0c. (B) needs no mispricing and is the more probable reading; (A) is also not excluded by the hourly candle statistic (the 18-19Z hour realised 0.272 over 22 days against 0.485 for all hours). Net: no evidence of mispricing and no evidence of correct pricing.

**Per-rung model edge after fee and half-spread** (12 rungs x 2 sides = 22 tradable rung-sides; fee = ceil_cent(0.07*C*p*(1-p))/C with C = the displayed size; fair = zero-drift lognormal at spot = ref; "worst of three vols" = the lowest YES fair / highest NO fair among 7d, 14d, 30d vol; sd(fair) = delta method on spot uncertainty and on vol uncertainty (half the range of the 7/14/30d vols, 0.062)):

| test | rung-sides |
|---|---|
| worst-of-three-vols edge after fee and the full spread to the touch > 0 | **7 of 22** (all YES, K 1347.99-1350.99; best +8.1c) |
| of those, edge > sd(fair) with the stale spot (sd(fair) 0.059-0.168) | **0** |
| of those, edge > sd(fair) with a fresh spot and a 210-second quote exposure (spot sd $1.43, sd(fair) 0.045-0.117) | **0** |
| NO side (sell the wing at the bid) edge > 0 | 0 (the bid is far below the fair of the nearest rungs; the far rungs have no bid) |

The 7 positive YES edges are an artefact of the 7.9-minute-old spot, not a result: the 14d-vol lognormal fits the mids to 0.8c once it is centred $2.7 lower (table above), so those edges measure the spot gap. Spread 5-10c (half-spread 2.5-5c) plus fee 0.3-1.8c (0.64c at 10c, 1.8c near 50c at C=6-14) is 3-7c before any edge, against an ATM rung that moves about 8c per dollar in the last 30 minutes. A usable edge would have to be a $0.5-1.0 spot-equivalent mispricing, a quarter to half of the 8-minute sd, with the spot known to better than that. **No rung clears.** Palladium: no ladder in hand, so no count.

**Monthly rung with a quote** (`KXPLATINUMLOWM-31DEC26-T1175`, 12.7% below the ref, 153.5 trading hours to the window end): touch fair (reflection, zero-drift lognormal) 0.0048 / 0.0229 / 0.0365 at 7d / 14d / 30d vol; the YES bid 0.03 implies a vol of 0.468, the mid (0.08) 0.577, the ask (0.13) 0.664, against realised 0.362 / 0.447 / 0.485. Taker NO at the bid (pay 0.97, 100 contracts, fee 0.21c): edge +2.3c / +0.5c / -0.9c at the three vols, against a fair that runs from 0.0027 at vol 0.34 to 0.0659 at 0.55. The bid sits at the realised vol; the ask side is rich (13c against 0.7-6.6c). The only edge is to a maker selling YES between the bid and the ask, one rung, with no fill evidence.

### Q3. Structural checks that need no history (S3-S6)

| check | result | gross violation | verdict |
|---|---|---|---|
| monotonicity within the 12 hourly rungs (bids vs asks across strikes) | 0 crossing pairs; one resting-bid inversion (bid 0.02 at 1350.49 under bid 0.03 at 1350.99); 0 ask inversions | 0c locks | stale/thin resting bid, no arbitrage (the inverted bid is 6-7c under the ask of the same rung) |
| barrier markets vs reflection vs terminal at the same strike | no same-strike terminal market exists (monthly strikes are at least 2% away from the hourly strikes; there is no monthly terminal ladder); reflection touch / terminal at 14d vol is 1.89-2.04 for every monthly rung by construction | not testable as an identity | model-only: only T1175 has a quote, bid at the realised vol, ask 13c rich |
| decided-on-the-perp monthly rungs (candle extreme crossed since 12-09 22:20Z) | platinum LOWM 1275 (0.51% through), 1300, 1325, 1350, 1375; platinum HIGHM 1400 (0.26% through); palladium LOWM 875, 900, 925 (spot 923.5 is under 925) | their quotes were not read | the perp is not Pyth: HIGHM 1400 and LOWM 1275 are within 0.5% of the barrier, so the Pyth outcome could differ; the quotes for these were not read and none were recorded |
| weekly vs the daily that closes at the same moment | no such series for either metal | n/a | cannot be tested |
| 15M vs hourly | after the 15M target is known the 15M is a digital on the same Pyth minute as an hourly rung at that strike | not testable: 15M rules and quotes not read | the one clean cross-series mechanism, recorded as the second ask in `ops/requests/P6-metals-recorder.md` |
| KXGOLDVSSILVER complement (XAU vs XAG sides) | XAU yes bid 0.98 + XAG yes bid 0.02 = 1.00; asks 0.99 + 0.03 = 1.02 | 0c (a lock needs ask sum < 1) | no violation; XAG was last recorded 12-22 21:52Z (vol24 filter) |
| KXGOLDVSSILVER vs the perp gold/silver ratio | ratio 86.48 (gold $3,604.7 / silver $41.68), 30d candle range 79.98-89.18, log-ratio vol 0.374; the YES 0.98-0.99 quote implies a 2025 base ratio of 77-78, 9.7-10.9% below today and below the whole 30-day range | undefined: the base ratio is not in the repo and I did not look it up | not testable; the position is a 1c carry on a 99c claim |

Rules read for both legs of the one lock-like pair: `K:KXGOLDVSSILVER-26DEC31-XAU` "If Gold performs above Silver during 2026 by 0.001% rounded to the nearest thousandth ... Yes" and the XAG mirror; the tie band is 0.001% each way. Nothing here exceeds 2x (fee + half-spread). No 16c-style gross anywhere, so no bug-or-lock question arises.

### Q4. Verdict

**There is no hypothesis on these markets with evidence behind it, and none worth a bot today.** Ranked by expected value, with the counterparty named:

1. **Record, then test the hourly ladders (`KXPLATINUMH`, `KXPALLADIUMH`) against the perp-implied distribution with the perp read at the same instant.** Counterparty if there is an edge: the hourly market maker (6-contract asks, 5-10c spreads) and retail who buy the wing; mechanism: a quote that lags the perp, or a time-of-day vol that is not carried (platinum 18-19Z 0.27 vs 0.49). Expected value: low. The spread and fee wall is 3-7c and the single frame shows nothing clearing it; the test costs only a recorder change and about a week of frames (about 120 independent weekday closes per metal). Written up as `ops/requests/P6-metals-recorder.md`. **Do not seat anything before that test.**
2. **Sell the far wing of the monthly extremes (platinum LOWM 1125/1175/1225, HIGHM 1500+) as a maker between bid and ask.** Counterparty: the lottery-ticket buyer of a 5-13% out touch (T1175 traded 247 contracts in 24 h with both sides 100-200 deep); mechanism: the ask is priced at a vol of 0.66 while realised is 0.36-0.49. Expected value if the realised vol holds: roughly 4-7c per contract at an 8c fill versus a touch fair of 0.5-3.7c (7d-30d vol), but the loss is 92c on a touch, the fair's own sd is 2-3c, the bid (the only taker side) is at the realised vol, there is no fill evidence, and the window closes 12-31 04:59Z, 8 days away, which is shorter than a Rookie period. P5's BARRIER-501 owns this mechanism (its config list has gold, silver and copper extremes, not platinum or palladium) and P5-01 lost on a vol-floor input (LESSONS), so the mechanism is not new. Not worth a bot this month; worth a pre-registered look at the January ladders from their first frame (needs the recorder request).
3. **KXGOLDVSSILVER, platinum/palladium perp spread, release-hour shocks:** already rejected or untestable (SPREADMR-205, OVERREACT-827; the gold-silver market needs the 2025 base ratio and is a 1c carry against a 99c claim).

If the recorder change is made and a week of frames shows implied vol under realised vol at fair-of-fresh-spot by more than the 3-7c wall, then rank 1 becomes a candidate. Until then: nothing.

## What I could not verify

- Everything in S3 is one platinum page, 7.9 minutes of spot staleness, no outcome. The palladium hourly ladder, platinum rungs at and below 1347.49, 15-minute market quotes and rules, and every monthly quote except T1175: not read (HTTP 429, then stopped).
- A fresh public perp read (the `search_perps_markets` call with no query returned equities only; I did not spend another call). The perp's `ref` is assumed to track Pyth; n = 1 point (+$0.21, +1.6 bps at 18:15Z, EXTERNAL).
- The monthly "decided" calls use the perp candle high/low (not Pyth 1-minute closes), candles ending 12-23 00:00Z; anything after that, and any perp-vs-Pyth gap larger than 0.26-0.51%, would change them.
- Time-to-close: the 22:00-23:00Z break is not removed, as in the silver and gold scripts; it does not enter the 0.5-hour hourly horizon.
- The hourly horizon scales an hourly-candle vol to 0.5 h as a random walk; the 24-hour tape gives 0.386-0.409 at 8-30 minute returns for platinum, so no sub-hourly vol shortfall is visible there, but the tape is one day.
- The GOLDVSSILVER base ratio, and whether Kalshi's rounding/tie band matters, are unknown.
- `settled.json` still holds no metal result, so no Brier on official outcomes exists for any of these series.

## Surprising

- The hourly platinum ladder was 60-70 minutes old and showed vol24 and open interest 0 on all 12 rungs, with 5-10c spreads; the lowest-priced wing rungs (1352.99, 1353.49) have no bid at all.
- The one recorded monthly rung has OI equal to vol24 (247.26): everything open was traded within a day, so a maker is present with 100-200 contracts a side.
- `KXPALLADIUMHIGHM` is not in P6's config at all while `KXPALLADIUMLOWM` is, and 23 of 24 known monthly rungs are never recorded.
- Platinum's 7d realised vol (0.36) is well under its 30d (0.49), and the 12-22 note's 0.41 / 0.49 for platinum / palladium does not reproduce (0.485 / 0.584 at 30d here); reason not found.
