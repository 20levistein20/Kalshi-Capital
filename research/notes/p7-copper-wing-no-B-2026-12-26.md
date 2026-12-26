# P7: does selling the far-OTM YES wing of the copper ladders pay after the taker fee? (study B)

Desk P7, quant. Script `research/notes/code/p7_copper_wing_no_B.py` (sha256 `7d13df3366ea612e7ca1af20b7f0f786adff629638b503b55ee76e4fb8fdbe8e`; run twice, outputs byte-identical). Full output: `research/notes/p7-copper-wing-no-B-2026-12-26.out.txt`. Built from the raw panel (`panel.history_frames` + `panel.frames` + `panel.outcomes`), not from `calibration.py` tables. No other researcher's note was read.

## Question and design (fixed before any result)
Buy 1 NO at the taker NO ask (= 1 - YES bid; `engine/panel.py` builds `na = 1 - yb`), hold to settlement, KXCOPPERD and KXCOPPERW only. Net cents per contract after the entry fee (`engine.fees.fee_per_contract`, 100-lot, so rounded up to the cent per lot; settlement free).
- Cluster = one close timestamp (a daily and weekly sharing a close are one cluster; nested strikes are one bet). Cluster P&L = equal-weight mean over its candidate rungs.
- Horizon H in {24 h, 8 h, 2 h}: per event the last frame at or before close - H that holds a quote of that event, at most 90 min older than that instant, else no observation.
- Candidate rung: two-sided quote, YES bid >= 2c, YES mid <= 10c. Outcomes from `panel.outcomes`.
- PRIMARY: H = 24 h, DAILY+WEEKLY pooled. All 9 cells (3 H x D/W/pooled) are the multiple-comparison family; candidate bar t >= max(3.34, Bonferroni z over 9 cells = 2.77) = 3.34.
- Verdict rule: candidate = >= 30 clusters, mean > 0, t >= 3.34, >= 1 losing cluster; no edge = >= 10 clusters and |t| < 1; else unproven. "Losing cluster" = cluster mean net < 0.
- Nothing was tuned after seeing results; no bug found, no rerun other than the determinism check.

Sample: 59 events (46 daily, 13 weekly), 58 distinct closes, 2026-10-08 to 2026-12-18 settled (events from 12-21 on are unsettled or had no candidate rung). 1,848 hourly history frames + 252 recorded frames carry a copper D/W quote. Only 1 close is shared by a daily and a weekly, and it has no candidate rung, so the pooling is almost a union of two disjoint sets (history has no Friday daily). No crossed quotes; no frames with ok = False; no near-duplicate close timestamps.

## Results (net cents per contract after the taker fee; mean is over clusters)
| cell | clusters | rungs | YES hits rungs | hit clusters | mean c | SE | t | losing cl. | worst rung | 95% CP upper per rung | break-even hit | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **H24 POOLED (primary)** | 38 | 95 | 4/95 (4.21%) | 2/38 | **+0.28** | 3.13 | **0.09** | 2 | -97.2 | 9.38% | 4.47% | **no edge** |
| H24 DAILY | 27 | 68 | 0/68 | 0/27 | +4.92 | 0.21 | 23.2 | 0 | +1.9 | 4.31% | 4.64% | unproven |
| H24 WEEKLY | 11 | 27 | 4/27 (14.8%) | 2/11 | -11.11 | 10.34 | -1.07 | 2 | -97.2 | 30.8% | 4.04% | unproven |
| H8 POOLED | 55 | 152 | 0/152 | 0/55 | +3.69 | 0.09 | 41.2 | 0 | +1.9 | 1.95% | 3.62% | unproven |
| H8 DAILY | 44 | 131 | 0/131 | 0/44 | +3.68 | 0.10 | 37.6 | 0 | +1.9 | 2.26% | 3.62% | unproven |
| H8 WEEKLY | 11 | 21 | 0/21 | 0/11 | +3.73 | 0.23 | 16.4 | 0 | +1.9 | 13.3% | 3.64% | unproven |
| H2 POOLED | 48 | 68 | 2/68 (2.94%) | 2/48 | +0.33 | 2.35 | 0.14 | 2 | -98.1 | 8.97% | 3.34% | no edge |
| H2 DAILY | 40 | 59 | 2/59 (3.39%) | 2/40 | -0.26 | 2.81 | -0.09 | 2 | -98.1 | 10.3% | 3.37% | no edge |
| H2 WEEKLY | 9 | 9 | 0/9 | 0/9 | +3.21 | 0.59 | 5.48 | 0 | +1.9 | 28.3% | 3.21% | unproven |

The large t-values in loss-free cells are the skew artefact the fund rule guards against (the SE is tiny only because no loss has occurred); none of them is a candidate. 24 h clusters by close weekday (primary): Mon 6, Tue 7, Wed 7, Thu 7, Fri 11.

Primary cell, split and stress:
| | clusters | rungs | hits | mean c | SE | t | 95% CP upper | break-even | verdict |
|---|---|---|---|---|---|---|---|---|---|
| first half (10-08..11-13) | 19 | 42 | 2 | -0.54 | 5.30 | -0.10 | 14.2% | 4.69% | no edge |
| second half (11-18..12-18) | 19 | 53 | 2 | +1.09 | 3.50 | 0.31 | 11.4% | 4.29% | no edge |
| entry 1c worse | 38 | 95 | 4 | -0.66 | 3.13 | -0.21 | 9.38% | 3.53% | no edge |

The four primary-cell hits are two clusters: weekly 2026-10-09 (T6.66 and T6.69 rungs, both bids 6c and 3c a day before the close, both finished YES) and weekly 2026-11-27, the Thanksgiving-week half-day close at 19:45 UTC (T5.57 and T5.60, bids 9c and 5c, both YES). Cluster nets -95.8c and -61.7c. Every other cluster earned +2.8 to +8.4c. The two hit-day outcomes are real settled results, not data artefacts (checked: outcome 1.0 on each, quotes jumped into the money before the close). The two H2 hits are dailies of 2026-12-09 (YES bid 4c at 20:00 UTC, 48c an hour later) and 2026-12-23 (bid 2c, 86c at the close).

## (1) The fee wall
Average NO price paid 95.21c; fee 0.32c per contract (taker fee 7% x p(1-p), rounded up on a 100-lot). A winning NO earns on average 4.47c, a losing one loses 95.53c, so the break-even YES hit rate is 4.47% (1 - price - fee). Gross pre-fee mean per rung is +0.58c; the fee takes 0.32c of it, more than half. One cent worse on entry moves the break-even to 3.53% and the primary mean to -0.66c.

## (2) Expected net cents per contract if the true per-rung YES hit rate were h (same prices)
h = 1%: +3.47c; h = 2%: +2.47c; h = 3%: +1.47c; break-even 4.47%. The edge exists only if the true hit rate is below roughly 4%, and the primary sample has 4.21% (95% upper bound 9.4%), so it is not distinguished from either side. The cell mean's 95% interval is about +0.28 +/- 6.3c (t with 37 dof).

## (3) Fund-rule verdict
- **Primary cell (H24, D+W pooled): NO EDGE** (38 clusters >= 10, |t| = 0.09 < 1). It is also not a candidate on any other count: t 0.09 vs 3.34.
- By the rule, H2 POOLED and H2 DAILY are also "no edge". H24 DAILY, H24 WEEKLY, H8 (all three) and H2 WEEKLY are "unproven": H24 DAILY and all three H8 cells (and H2 WEEKLY) have no loss at all, so they cannot be candidates until a loss is observed. H24 WEEKLY has 2 losses but only 11 clusters and a -11c mean with SE 10.
- Loss-free cells, how far from the bar: for H24 DAILY (0/68 rungs; upper bound 4.31% vs break-even 4.64%) the per-rung bound is already just under break-even. For the primary cell (4 hits) the per-rung bound would fall under 4.47% only after about 108 further loss-free rungs (about 44 closes at 2.5 rungs per close). Treating each close as one trial (cluster hit = any rung hit), 2/38 hits needs about 101 further loss-free closes. Rungs of one close are nested and move together, so the per-rung figures understate the closes needed; the cluster-level number is the more honest one.
- The calibration table's "0 hits, NO +2.4c, unproven" is a DAILY-only statement, and my own DAILY cells agree (0 hits at 24 h and 8 h). It is not representative of the wing as a whole: the two weekly closes with a late jump dominate the loss side.

## What the numbers say
Selling the far-OTM YES wing of the copper ladders earns a small positive net P&L on the typical close (+3 to +6c per contract, cluster net) and loses ~60-96c on the rare close where copper jumps through a wing strike. On the primary cell the two kinds net to +0.3c per contract, indistinguishable from zero (t 0.09) and negative with entry 1c worse. The daily series alone has never lost in 27 (24 h) and 44 (8 h) closes, which is consistent with a hit rate near or below the 4.5% break-even and with an edge, and also with none; the weekly series (11 closes at 24 h) lost on 2.

## Caveats
- Hourly closing quotes: `yb`/`ya` of history frames are the best bid/ask at the end of the hour, one quote an hour (about 20% of two-sided quotes repeat the previous hour); sizes are 0, so depth is unknown. A 100-lot taker fill at the best NO ask is assumed and may not have existed; real fills may be worse than the 1c-worse stress. 8 h and 2 h frames are hours-old closing prints, not the quote at that instant (up to 90 min stale, so a "2 h" observation can be 3.5 h before the close).
- Only about 2.5 months and one regime of copper (10-08 to 12-18 settled; the 252 recorded frames start 12-19 and contribute no settled candidate here); clusters are not independent in volatility terms (same-week closes share a regime).
- A Monday close's 24 h frame is Sunday evening, when the market reopens thinly; Mon clusters are 6 of 38 in the primary cell and all were wins, so they do not drive the result. The Thanksgiving weekly (19:45 UTC half-day close) has its 24 h frame on the holiday itself.
- Daily/weekly sharing closes: only one close was shared and it had no candidate rung, so the pooling is mostly a union; the "pooled" mean is a mix of 27 daily and 11 weekly clusters and is dominated by the weekly losses.
- Candidate rungs depend on which rungs have a candle in the chosen hour (missing candle = absent rung); a frame can hold a partial ladder.
- "Losing cluster" is defined as cluster mean < 0; with two hits among three rungs a cluster can still lose with fewer hits. Per-rung CP bounds treat nested rungs as independent and are optimistic.
- Nine cells, so the 8 non-primary cells are descriptive; none is claimed as an edge.
