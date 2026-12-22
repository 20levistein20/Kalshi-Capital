---
id: OVERREACT-819
title: Final-two-hours overreaction of the daily ladders' near-the-money rungs (pass-through above 1, fade the excess at the next 30-min frame) - REJECTED on one day (pass-through and reversion look unusual against a simulated null, but the fade nets +6.0c with a 90% interval of [-2.9, +14.7] on 14 clusters, and without gold +1.2c); plus the P8 attribution that explains why the desk is King
family: overreact
desk: P8, P1, P6
mandate: P8
author: "researcher subagent for the Head of Research (overreact direction: last hours before close/settle, P8 flow), 2026-12-22"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
In the last 150 minutes before a daily ladder's settle instant (22:00Z for the Pyth ladders, an assumed 19:30Z ICE print for KXWTI), the near-the-money rungs (mid 0.15-0.85) move by MORE than their own local slope times the perp move (pass-through beta above 1), and the excess gives part of itself back at the next 30-minute frame. If so, a taker who trades against the excess at the touch and marks at the next frame beats the fee. This is the P8-03 fade (OVERREACT-802/806) restricted to the zone those ideas deliberately excluded (OVERREACT-806 stops at 2 h before close; P8-03's `stop_min` is 40 and it still traded at 43.9 min).

## What the ledger says (all numbers printed by `research/notes/overreact-819-final-hour-2026-12-22.py`, output beside it, byte-identical on re-run)
**1. Why P8 is King of the Week (Part A).** POD:P8 is +381.61 on about $126k (0.30%) at 08:12Z, equal to 38.17 (P8-01) + 127.11 (P8-02) + 216.33 (P8-03). Re-running the same entries to their real results (gold settled in (3618, 3628]: I re-read `KXGOLDD-26DEC2117-T3628` and `-T3648` through the connector, both `result: no`; T3638 and T3678 follow by monotonicity; T3618 YES is in `settled.json`):
| bot | ledger net | same entries held to settlement |
|---|---|---|
| P8-01 | +38.17 (an exit at the bid) | -120.91 |
| P8-02 | +127.11 | +126.50 |
| P8-03 | +216.33 (the Risk Engine's forced exit at 0.49) | -289.72 |
| P8 desk | **+381.61** | **-284.13** |
Only P8-02's single Brent settlement (T88 YES, 250 lots at 0.47, ladder mid then 0.46) is a settled result, and at the ladder's own price that is a coin flip that came up. So the desk's rank rests on two exits at favourable bids and one coin flip; none of it is evidence of an edge. The bandit's `overreact` arm reward inherits this.

**2. The final hours are thin (Part B).** Two-sided mid-zone rungs per ladder fall from 1-3 at T-137 min to 0-1 at T-13 min (gold: 3, 2, 1, 1, 1; Brent 2, 1, 1, 0, 0; copper 2, 1, 1, 0, 0; only natgas keeps 3-10). The 44-minute gold frame had one live rung (3618, 0.72/0.73), then 0.28/0.32 at T-13. Prints in the last 40 minutes (12-21 events): gold 317 prints / 9,980 contracts, Brent 39 / 1,143, copper 25 / 540, silver 36 / 1,629, natgas 21 / 4,052, WTI (to its assumed 19:30Z) 206 / 5,576. OVERREACT-816 dropped all of them (`<40min` filter) and fits need 5 anchors, which the last two hours rarely have.

**3. Pass-through and reversion against a simulated correct ladder (Parts C, C2).** Estimator: rung mid change between consecutive frames against the model-free secant slope of its two neighbouring rungs times the perp ref change (no fit, so the few-anchor problem does not bite; but the secant under-states delta when rungs are far apart, so I measured the bias with a simulation: a driftless lognormal digital ladder with the same strike grids, the same five frame times and 1c quotes, 300 days).
| 12-21 | rung-transitions / clusters | beta | excess -> next excess corr |
|---|---|---|---|
| last 150 min, real | 47 / 21 | **1.83** | **-0.49** (27 pairs) |
| same day earlier, real | 1,719 / 228 | 0.99 | -0.23 |
| last 150 min, null sim (median, 5-95%) | 42 / day | 1.27 [1.17, 1.40] | 0.00 [-0.20, +0.19] |
The late real beta exceeds all 300 null days and the late correlation is below all of them. In 6 of 6 series the late beta is above 1.2 (gold 2.07, silver 1.88, WTI 1.24, Brent 1.81, copper 1.92, natgas 2.27). That is a statement about ONE day (Mon 12-21): the 21 clusters share one gold path, one oil path and one set of settles.

**4. The trade does not clear (Parts C, C3, C4).** Fade rule (pre-set before looking at any outcome in this note, E0 = 2c): after a transition with |excess| >= 2c, buy YES at the ask if the excess is negative, sell YES at the bid if positive, mark at the next frame, taker fee `ceil(0.07*C*P*(1-P))` at entry only.
- Mark at next-frame mid: **+7.24c** (25 entries, 14 clusters); at next-frame touch (an exit cost): **+6.02c**, cluster sd 19.61c, SE 5.24c, 4,000-draw cluster bootstrap 90% **[-2.93, +14.69]**, 8 of 14 clusters positive. Null sim median -2.2c (95th percentile +3.5c); the real value sits above 99% of null days, but the sim does not carry the real day's drift, spreads or quoter behaviour.
- Leave-one-series-out: without gold **+1.17c**, without silver +4.31, without WTI +6.91, Brent +7.60, copper +8.64, natgas +7.40. One gold entry (sell YES 0.72 -> 0.30, +38.6c at the touch) carries the mean. Natgas is 12 of 25 entries (4 clusters) on a ladder whose perp ref sits 0.087 above its settle index.
- The same rule earlier in the day: -0.46c at mid (636 entries, 165 clusters), -1.42c at the touch. Held to the real settle: late +14.36c, earlier -4.92c, both on one outcome per ladder.
- The 25 entries are Brent -18.3c and copper -33.2c on the same bar as gold +40.6c: the sign is not stable inside the day.

## Mechanism (who is on the other side) - what is observed and what is not
Observed: in the last two hours the books are 1-2 rungs wide of two-sided quotes, spreads in the mid zone are 1-5c, and a mid-zone rung's quote moves 20-45c between frames (gold T3618 bid/ask: 0.51/0.52, 0.32/0.33, 0.40/0.43, 0.72/0.73, 0.28/0.32 at T-137, -106, -75, -44, -13 min). Not observed: who quotes, and whether they re-quote late (OVERREACT-816 says a seconds-scale quote history does not exist; the recorder keeps books every 30 minutes). The mechanism a fade needs is "makers skew and widen as gamma explodes, then come back"; the data show the skew (beta 1.8) and a reversion, but cannot say whether the counterparty is a slow quoter or an informed taker (the passive-markout note finds makers lose -11.6c per contract inside 3 h, which is the mirror image of an informed taker and the opposite of a fade). Nothing here names a counterparty who keeps paying.

## Markets and data
- Series: KXGOLDD, KXSILVERD, KXBRENTD, KXCOPPERD, KXNATGASD (settle 22:00Z), KXWTI (close 23:30Z, settle assumed 19:30Z per LADDERFAIR-104, unverified; CROSSTENOR-605 owns the 4-hour decided window after it), against KXGOLDPERP, KXSILVERPERP, KXBRENTFUTURE, KXCOPPERPERP, KXHHGASFUTURE, KXWTIFUTURE.
- Ledger: 108 slow frames 12-19 23:36Z to 12-22 ~06Z (`data/snaps`), prints (`data/episodes/*/steps.jsonl.gz`, 4,682 unique on these series), `data/meta/settled.json`, `data/fills`, `data/equity`. Only the 12-21 events have settled (one day). Frames fall at about :16/:47 that day, i.e. T-44 and T-13 min for the 22:00Z ladders; the phase changes with the tick clock.
- Clock: slow (30 min) for the measured fade; a fast clock is needed to learn who updates first and is not available in the ledger.

## Expected edge net of fees and capacity (arithmetic, not a claim)
Fee at 0.50 on 1,000 lots: ceil(0.07 x 1000 x 0.25 = $17.50) = 1.75c per contract; at 0.30 or 0.70 1.47c; taker only (no maker fee on these series, `fee` ["k", 1.0, 0]). Measured late fade net after that fee and the touch: +6.0c, 90% interval [-2.9, +14.7]. Capacity at the fund's cap (worst-case loss <= 0.5% of $100k = $500 per market): 1,000 lots at 0.50, 1,666 at 0.30; if +6c were real that is $60-100 per entry, 3-5 independent entries a day. The P8-03 sizing rule bites first: a $3 gold move is about 21c of rung, so 1,071 lots swing $225 (18% of a $1,250 slot); a position whose bid mark can ratchet its own HWM by more than the ladder's 10% step is killed by the Risk Engine whichever way it settles, so size <= 0.10 x slot / 0.21 = 595 lots on $1,250. Power: with cluster sd 19.61c, 14 clusters detect only 13.0c (one-sided 5%, 80%); +3c needs 264 clusters, +2c 594, +1c 2,378. At 3-4 independent clusters per day (metals move together, crude moves together) that is 75 / 170 / 680 trading days. The minimum detectable edge on a feasible sample (30 days, about 100 clusters) is about 4.9c, above anything the fund has measured on these ladders.

## Kill condition (pre-declared) - the idea is rejected now; this is the only re-open test
Re-open only if all hold, with `python3 -I research/notes/overreact-819-final-hour-2026-12-22.py` re-run unchanged on frames from 12-22 on (it needs the recorder to keep the 22:00Z ladders' late frames; archive them every few days, the perp tape is a rolling 24 h): (a) at least 12 trading days and 100 late clusters, excluding 12-24 and 12-31 early-close days; (b) the day-clustered 90% lower bound of the late fade net at the touch above +1.0c with no single series carrying it (leave-one-series-out mean above +1c); (c) late beta above 1.40 (the null 95th percentile) and late correlation below -0.20 on at least 8 of the 12 days. Earliest evaluation 2027-01-12. Any of (a)-(c) failing there kills the idea for good. Do not seat a bot before then; if one is built anyway, kill after 30 late-zone entries with net at the touch below +1c.

## Risks and failure modes (LESSONS it could repeat)
- "A ladder is one subject" / single settle: everything late is Monday 12-21. The cluster interval treats 14 clusters as independent; they are not (gold, silver and copper share a gold-led path).
- HWM on unrealised bid marks (P8-03, Batch 2): a held digital in this zone is exactly where the code kills a winner. The fade's +14.4c at settle and +6.0c at the touch say nothing about whether the Risk Engine lets it live.
- Fills stamped at tick start: entry here is the frame's quote, but the real fill lands 91-121 s later in a book that moves 20-45c per half hour; the touch mark understates that.
- The estimator's bias (beta 1.27 under a correct ladder) and the 12-21 perp-vs-index noise (natgas ref 0.087 off its settle) are the two readings I could not remove; the simulation is simplified (no VRP, 1c spreads, a constant vol per series).
- Selection: the C3 table lists every late entry; I did not pick E0 after seeing the result (2c and 4c both shown; 4c gives +6.58c at mid on 13 clusters).
- LESSONS "an edge several times the usual is a stale input": +6c on 14 clusters against a 3-5c taker wall elsewhere in the family is exactly that size of error bar.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) (WebFetch 2026-12-22): taker fee = round up(M x 0.07 x C x P x (1-P)), maker = round up(M x 0.0175 x C x P x (1-P)), taker multiplier defaults to 1 and maker to 0 unless a series says otherwise; the page notes rounding up so fee plus cost lands on a centicent (the engine rounds to the cent, the stricter reading used here). The page's non-standard table is garbled and does not list the commodity ladders; the 0 maker flag for these series comes from `data/cache/kalshi_series.json` via OVERREACT-816, not from this page.
- Kalshi connector `get_market` `KXGOLDD-26DEC2117-T3628` and `KXGOLDD-26DEC2117-T3648`, fetched 2026-12-22T08:25:29Z: both `status finalized`, `result no`, close 2026-12-21T22:00:00Z, rules "close price of the 1-minute candlestick for gold ... at 5:00 PM EST", rounded to 2 dp; with `settled.json` (T3608 and T3618 YES) the gold settle is in (3618, 3628].
- Ledger (read-only): `data/snaps`, `data/episodes`, `data/fills`, `data/equity/2026-12-22.csv`, `data/meta/settled.json`, `data/fund/kings.json`. Repo notes read: FUND.md s1/s5, roles/_COMMON.md, roles/RESEARCH.md, LESSONS.md, pods/P8/NOTES.md, OVERREACT-802..817, LADDERFAIR-104/106/107/108, MAKER-801..808, CROSSTENOR-605, `p8-settled-brackets-2026-12-22.md` (the other five 12-21 brackets in the script's `BR` table; not re-fetched by me).

## Review (source check, 2026-12-22, Head of Research, bell D)
**VERIFIED WITH CORRECTIONS (rejection upheld).** Connector `get_market KXGOLDD-26DEC2117-T3628` at 08:40Z: finalized, result `no`, close 2026-12-21T22:00Z, rule "close price of the 1-minute candlestick for gold on December 21, 2026 at 5:00 PM EST above 3628", rounded to 2 dp. This matches the researcher's bracket for gold (settle in (3618, 3628] with `settled.json`). The one-subject-day sample, 14 clusters, MDE 13c and the "+1.17c without gold" result are the researcher's script output; I did not re-run it. The researcher's P8 hold-to-settle claims: P8-03 -$289.72 agrees with LESSONS Batch 2 (the NO on T3618 was bought at 25.7c, and `settled.json` records T3618 as YES, so held to settle it loses the $289.72 cost; I confirmed that record myself); the P8-01 -120.91 and P8-02 +126.50 splits are not independently re-added by me. Corrections: the fee PDF cited carries the standard formula; the maker-0 flag for the commodity series comes from `data/cache/kalshi_series.json`, not that page. Status `rejected` stands: no testable edge on one subject-day. Re-open test: 12 trading days of late frames, earliest 2027-01-12.
