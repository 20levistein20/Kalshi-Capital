---
id: OVERREACT-833
title: Fee-structure search for a cheap-to-trade cell on the six perp-linked daily ladders - REJECTED, no cell has a one-way taker wall at or under 1.0c (cheapest cell mean 1.18c, wings, 4 clusters; the cheapest cell with 8+ events 1.42c), so no sub-1c overreaction signal can be traded; no new overreaction idea survived scrutiny, gap list attached
family: overreact
desk: P8
mandate: P8
author: "Head of Research subagent"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Brief: find one sharp, untested overreaction/staleness mechanism, with the Kalshi fee rule as the suggested territory. The fee rule is `taker = ceil_cent(0.07*C*P*(1-P))`, maker 0 on every series whose `fee` field is `['k', M, 0]` (`engine/fees.py`). Because P(1-P) falls to 0.09 at P=0.10, a taker should pay only about 0.25-0.4c per contract on a wing rung against 1.6-1.75c at the money. **Claim C (pre-declared before the first output):** some cell of (P bucket x hours-to-close) with at least 8 independent event clusters and at least 25 lots displayed has a one-way hold-to-settle taker wall (fee per contract + half the quoted spread) of at most 1.0c in at least half of its sides. If C were true, the family's measured sub-3c reversions (best: +2.86c, OVERREACT-832) could clear the wall there. **Kill K:** C false, stop.

**Result: C is false. K fires.** The fee falls on the wings exactly as predicted (0.22-0.37c per contract), but the half-spread on a wing rung (1.0-1.6c, a one-tick book on a price of 0.05) swamps it, so the cheapest cell is still 1.18c-1.42c and no cell reaches 1.0c on average.

## Mechanism (why the edge exists and who is on the other side)
None claimed. No counterparty that keeps paying was identified. The fee-structure mechanism (cheap wings) exists in the formula but not in the quotes: the makers on the wings quote one tick (1c) around prices of 3-10c, so the spread, not the fee, is the wall.

## Markets and data
- Series: `KXGOLDD, KXSILVERD, KXCOPPERD, KXBRENTD, KXNATGASD, KXWTI` (the six perp-linked daily ladders), all 122 frames in `data/snaps/2026-12-19/2336` to `2026-12-22/1340`, all with `fee = ['k', 1.0, 0]`.
- Script: `research/notes/overreact-833-wall-map.py`, output `research/notes/overreact-833-wall-map.out.txt` (`python3 -I`, repo files only, byte-identical on re-run). Lot 25, fee from `engine.fees.kalshi_fee`, buy YES at the ask or NO at 1 - bid, side kept only if the displayed size is at least 25 lots, mid 2-98c, time to close above 0.
- Clock: not applicable.

## Expected edge net of fees and spread, and capacity
No edge is claimed. The wall map (cents per contract, one way, hold to settlement; n = side-frames, ev = distinct events with at least one side in the cell; frames of one event are not independent, so ev is the cluster count):

| P cell | to close | n | ev | fee | half-spread | wall (mean) | wall p10 |
|---|---|---|---|---|---|---|---|
| body 25-75c | >12h / 3-12h / 1-3h | 4369 / 881 / 51 | 16 / 12 / 5 | 1.61-1.63 | 1.2-1.4 | 2.82-3.07 | 2.0-2.1 |
| shoulder 10-25c, 75-90c | >12h / 3-12h / 1-3h | 3606 / 737 / 36 | 15 / 12 / 5 | 0.96-1.00 | 1.1-1.25 | 2.05-2.25 | 1.3-1.4 |
| wing <10c, >90c | >12h | 3621 | 16 | 0.37 | 1.59 | 1.96 | 0.90 |
| wing | 3-12h | 1226 | 12 | 0.34 | 1.08 | **1.42** | 0.86 |
| wing | 1-3h | 115 | 6 | 0.24 | 1.11 | 1.35 | 0.78 |
| wing | <1h | 23 | 4 | 0.22 | 0.96 | 1.18 | 0.98 |

Only 828 of 14,678 sides (5.6%) have a wall at or under 1.0c, all of them wings, all from 13 of the 17 events. Arithmetic example: at P = 0.05, lot 25, `0.07*25*0.05*0.95 = 0.083`, rounded up to 0.09 USD = 0.36c per contract; with a 1c quoted spread the half-spread is 0.5c, wall 0.86c; with the typical 2c spread it is 1.36c.
- Reading: on the wings a hold-to-settlement taker needs about 1.4c of edge, which is the 813 (far-wing longshot) test and the 810 result (wing pass-through 0.85-0.95, excess reversion 0.4-0.6c, numbers from that file, not re-run here). The body needs about 3c, which is above every measured gross reversion in the family. Nothing new.
- Capacity: not computed, because no signal passes.

## Kill condition (pre-declared)
Fired on the recorded frames (claim C false, wall-map output above). Re-open only if, re-running the script unchanged after 2027-01-12, a cell with at least 8 events has a mean wall at or under 1.0c (it needs the wing half-spread to fall under 0.65c, i.e. sub-cent ticks, which no perp-ladder series has; `tick` is 0.01 on all six). Expected: it will not.

## Risks and failure modes
- n: 17 events on 4 calendar days; the wall map is a descriptive census, not a returns test, so the 8-cluster bar is met for most cells but the wing <1h cell has 4 events.
- Displayed size is the top of book only; a 25-lot clip walks no levels. A larger clip pays more.
- The half-spread assumes a fill at the touch; a taker lifting the ask on the wings that moved against it would pay more (adverse selection is not measured here).
- Lesson it would repeat if someone seated a body fade anyway: LESSONS "taker fee wall is about 7c x sum p(1-p) per unit plus up to 1c per leg".

## What else I checked and why no idea survived (gap list)
Ordered by what each would need; none is an idea I could make testable on the ledger today.
1. **Fee ceiling / lot rounding as a lever**: already measured, `p8-fee-rounding-ledger` (excess 0.1-1.0% of paper fees, 0.004c per contract overall; the 1-4 lot clips pay 0.25c extra). Not a lever.
2. **Maker fee asymmetry**: only `KXAAAGASM` charges a maker fee among the universe (`p8-maker-fee-series`); every other series is fee-free for makers, and the fee-free maker is already measured at -2.9c/contract at the next-frame mid (`p8-ladder-flow-markout`). A fee-free post-only wing seller (maker version of OVERREACT-813) would differ in fee but cannot be tested: the recorded tape reconciles with cumulative volume in 19.5% of active rung-frames (OVERREACT-829), so fills cannot be reproduced, and the settled wing sample is one day (12-21).
3. **Settlement-source quirks**: gold/Brent/natgas/WTI/copper owned by 807, 824, 831, LADDERFAIR-104/107, CROSSTENOR-605.
4. **Scheduled-release windows 12-23/12-24**: crude Wednesday is OVERREACT-814, gas storage is STORAGE-306 (which says Wednesday 12-23 17:00Z, not Thursday, as P8's trader note also does); Christmas closures are OVERREACT-808/812/820. **Not verified by me**: the EIA gas storage schedule page (`https://ir.eia.gov/ngs/schedule.html`) was blocked (permission not granted), so the Wednesday vs Thursday date is the repo's, not confirmed by a source I opened. Worth checking by whoever runs the 12-23 frame.
5. **Intraday variance profile vs the ladder's implied variance clock** (the "next step" named in LADDERFAIR-101-era notes and as a competing reading in LADDERFAIR-108: realised/V7 rms 0.63 in the last hour): not tested here. It is a vol-premium question, not overreaction, and on 4 trading days it is 4 clusters; it could be tested on the 30 days of hourly candles for the realised half, but the implied half exists for 4 days only.
6. **Spread width as a staleness state** (a rung whose spread widened to 2x its own median): no existing idea; at 30-minute frames, with the taker wall 3x larger on a widened spread and the maker markout negative, I did not build it. If the fund records 2-minute ladder frames, it is the first thing I would test.
7. Where the volume is (OVERREACT-832 check 3): the AAA/diesel weeklies and Hormuz books hold most volume and have no perp-implied fair, so they are outside this family; PASSTHROUGH and OVERREACT-826/828 own the AAA ones.

Conclusion: I found no new overreaction mechanism that survives my own scrutiny and is testable on this ledger. The one new thing is the wall map, which tells a future author that the cheapest tradeable cell on these ladders costs 1.2-1.4c one way (wings) and the body costs about 3c; any new fade must show a gross reversion above those numbers in its own pre-declared cell on at least 8 independent clusters.

## Sources (each opened by the author; the reviewer opens them again)
- No web page was opened: the one attempt (EIA natural gas storage schedule, `https://ir.eia.gov/ngs/schedule.html`) was blocked by the permission layer, so nothing here depends on it.
- Repo files read: `FUND.md` section 1, `roles/_COMMON.md`, `engine/fees.py` (taker `ceil_cent(M*0.07*C*P*(1-P))`, 100 contracts at 0.50 = $1.75; maker only when the market `fee[2]` is nonzero), `data/snaps/*/*.json.gz` (122 frames), `research/ideas/OVERREACT-802..832` (titles; 806, 821, 824, 832 in full), `pods/P8/NOTES.md`, `research/notes/p8-fee-rounding-ledger-2026-12-22.out.txt`, `research/notes/p8-maker-fee-series-2026-12-22.out.txt`, `LESSONS.md`.
