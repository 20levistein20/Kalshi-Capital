---
id: SPREADMR-252
title: Iran-deal x WTI combination market (KXIRANWTICOMBO-28JAN, 8 exclusive legs) against its own marginal KXUSAIRANAGREEMENT-27-28 - partition / marginal-identity / Frechet lock measured on the live books - REJECTED, the cheapest guaranteed-$1 basket costs $1.0147 before fees and $1.0196 after, the 8-leg partition asks sum to 1.291
family: spreadmr
desk: P1, P8
mandate: P1
author: Research subagent C
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
Of the 61 combination ("COMBO") series in the Kalshi catalog, exactly two touch a commodity: KXHORMUZGASCOMBO (already measured in CROSSTENOR-618) and **KXIRANWTICOMBO-28JAN**, "US-Iran nuclear deal x WTI at end of 2027", which no idea or note in `research/` measures (grep of `research/ideas` and `research/notes`: only a search probe in `overreact-813-raw/probes.jsonl`; no ledger frame contains it either, zgrep of all 246 `data/snaps` frames for `IRANWTICOMBO` and `USAIRANAGREEMENT`: 0). It is a partition of 8 mutually exclusive, exhaustive outcomes: {deal agreed, not agreed} x {WTI Feb-2028 settle on 2027-12-31 at 2:30 PM ET: below 60, 60-74.99, 75-89.99, 90 or above}. The rules text (`rules_secondary`) defines "agreed" as "the 'Before Jan 1, 2028' market of the US-Iran nuclear deal event resolves Yes", i.e. exactly KXUSAIRANAGREEMENT-27-28 (OI 55,356 lots, lifetime volume 181,853, 2c wide). So three rule-pinned identities hold with no model: (R1) the 8 YES prices sum to $1; (R2) the 4 DEAL legs sum to the marginal YES and the 4 NODEAL legs to the marginal NO; (R3) every leg is bounded by its marginal (Frechet: P(A and B) <= min(P(A), P(B))). Hypothesis: the books violate one of them by more than the taker fee, so a no-model lock (or a one-leg relative-value trade against the liquid marginal) exists.

## Mechanism (why the edge would exist and who is on the other side)
The only candidate payer is the combo's retail leg buyer, who pays the maker's over-round: at the touch the eight YES asks sum to **1.291** and at mids to **1.071** (bids 0.851). A taker cannot collect that; only a quoting maker can, and the fund's maker evidence (MAKER-803/806/810/813/816, cited in PASSTHROUGH-410) is adverse-selected. On the identities themselves nobody has to be wrong: the combo makers quote each leg off a joint model and then widen the whole set (mean leg width 5.5c, median 50% of mid), which is exactly what keeps the lock shut. No counterparty that keeps paying a taker can be named, so there is no edge for a taker; this is why it is rejected.

## Markets and data
- KXIRANWTICOMBO-28JAN-{NODEAL,DEAL}-{LT60,60-74,75-89,GE90} (8 legs) and KXUSAIRANAGREEMENT-27-28 (marginal). Taker fee flag in `data/cache/kalshi_series.json` (stamp 2026-12-24 23:42Z): both series `f=quadratic, m=1.0` (standard 0.07*C*P*(1-P)); a maker flag for these series is not in that cache (unverified).
- Data: connector `get_market` for all 9 contracts at 2026-12-25 05:21:12-05:21:40Z (snapshot A, plus `get_market_orderbook` for all 9, 10 levels per side) and again at 05:24:12Z (snapshot B, quotes only). Raw JSON is in `research/notes/spreadmr252_raw/`. The hand-copied books are asserted equal to `get_market`'s best bid and ask for all 9 contracts in the script. Prior ledger history: none (series absent from every frame; the recorder keeps only markets with `vol24` > 0 or held).
- Clock: slow (30 min) would be enough; the book did not move in 3 minutes (snapshot B quotes identical to A on all 9 contracts).

## Measurement
Script `research/notes/spreadmr252_iran_wti_combo_lock.py` (run as `python3 -I research/notes/spreadmr252_iran_wti_combo_lock.py snapA_0521Z`), output `research/notes/spreadmr252_iran_wti_combo_lock.out.txt`; the same on snapshot B: `research/notes/spreadmr252_iran_wti_combo_lock.snapB.out.txt`. Pre-declared kill is in the script docstring (written before any number printed). Every number below is from those two outputs.

Quotes (YES, dollars, bid/ask, lots at the touch bid/ask):
| leg | bid | ask | width c | bid lots | ask lots | OI |
|---|---|---|---|---|---|---|
| NODEAL <60 | 0.010 | 0.075 | 6.5 | 50 | 5 | 107 |
| NODEAL 60-74 | 0.100 | 0.150 | 5.0 | 90 | 5 | 117 |
| NODEAL 75-89 | 0.350 | 0.420 | 7.0 | 100 | 5 | 733 |
| NODEAL >=90 | 0.260 | 0.300 | 4.0 | 100 | 5 | 1,256 |
| DEAL <60 | 0.051 | 0.090 | 3.9 | 10 | 4.8 | 1,190 |
| DEAL 60-74 | 0.060 | 0.095 | 3.5 | 20 | 180 | 127 |
| DEAL 75-89 | 0.010 | 0.082 | 7.2 | 50 | 5 | 107 |
| DEAL >=90 | 0.010 | 0.079 | 6.9 | 50 | 5 | 107 |
| marginal (deal before 2028) | 0.170 | 0.190 | 2.0 | 28 | 4,141 | 55,356 |

1. **R1 partition.** Sum of asks 1.2910, sum of bids 0.8510, sum of mids 1.0710. Buying all 8 YES at the asks: 1.2910 + 0.0676 fee = 1.3586 for a sure $1.00 (margin -0.3586). Buying all 8 NO at 1 - bid: 7.1490 + 0.0451 fee for a sure $7.00 (margin -0.1941).
2. **R2 marginal identity.** Four-leg baskets, gross margin before any fee: 4 DEAL YES + marginal NO -0.1760; 4 NODEAL YES + marginal YES -0.1350; 4 NODEAL NO + marginal NO (pays 4) -0.1100; **4 DEAL NO + marginal YES (pays 4) -0.0590**. The sum of the DEAL bids is 0.131 against a marginal ask of 0.19, and the DEAL asks sum to 0.346 against a marginal bid of 0.17.
3. **LP over every basket** of YES/NO on the 9 contracts that pays >= $1 in all 8 states (scipy `linprog`, fractional lots, taker fee at its unrounded minimum 0.07*P*(1-P), which only understates the real rounded fee): minimum cost **1.0147 with fees off, 1.0196 with fees on** (identical on snapshot B). The binding basket is the 4 DEAL NOs plus the marginal YES, a 1.96c shortfall per $1 locked; its sell-side legs have 10, 20, 50 and 50 lots at the bid and the marginal ask has 4,141. Pre-declared lock threshold (cost <= $0.995 after fees at >= 5 lots) is missed by 2.46c.
4. **R3 Frechet containment.** 0 of 8 legs violate their marginal bound (every leg bid is below its marginal's ask-implied bound), snapshot A and B.
5. Descriptive only (mids normalised by the 1.071 sum, not a test): P(deal) from the legs 0.223 against the marginal mid 0.180; P(WTI >= 90) 0.303; P(WTI >= 90 | no deal) 0.336 against P(. | deal) 0.187 (direction as expected, a deal lowers oil). No model-free test of any of this is possible without a Feb-2028 WTI forward, which is not in the ledger (unverified).
6. **Fee arithmetic at the touch** (taker, 5 lots, rounded up per order): 3c to 9c per leg per 5-lot order (NODEAL 75-89 0.09, NODEAL >=90 0.08, others 0.03-0.05); the fee on the best basket adds 0.49c per $1 (1.0196 - 1.0147) on top of the 1.47c gross shortfall. **Capacity**: 3,743 lots open interest on the 8 legs (about $3.7k at $1 notional), 4,704 lots lifetime volume, 7 of 8 legs with 24h volume 0.00 and DEAL <60 at 5.24 lots; the touch is 5 lots on 7 of 8 asks.

n: one 9-contract book observed at two times 3 minutes apart with identical quotes (one independent observation, not two); no history exists, so no confidence interval on a mean can be stated, and none is claimed. The lock is a deterministic comparison of displayed prices, not a sample statistic.

## Expected edge net of fees and spread, and capacity
Taker edge on the lock: **-1.47c per $1 before fees, -1.96c after** (best basket); on the 8-leg partition -35.9c. Capacity at the touch is 5 lots a leg (about $5 at risk) and 3.7k lots of OI in the whole event. A maker complete set is not measurable here: legs are exclusive, so a resting bid on all eight fills only on the leg whose holder sells, and the ledger has no prints of this event (7 of 8 legs traded 0 lots in 24 h). Nothing is seatable.

## Kill condition (pre-declared)
Written in the script docstring before any number printed: kill if the minimum LP cost of a guaranteed-$1 basket after the taker fee is >= $0.995 in this snapshot and in every re-fetch (margin required to proceed: +1.0c per $1 at >= 5 lots). Result: 1.0196, killed on both fetches, status rejected. Dated reopen check (forward, not a prediction): re-run the same script on a fresh `get_market` + `get_market_orderbook` set of the 9 contracts on 2026-12-31 and on the first Monday after any news that moves the Iran-deal marginal by 3c or more; reopen only if the LP minimum falls to <= 0.995 with >= 5 lots at every binding leg.

## Risks and failure modes
- One effective observation of a thin book; a later snapshot could differ (the marginal moves with Iran news while stale 5-lot combo asks lag). That is the only route to a lock (marginal repriced, combo legs not), and it is the thing the dated re-check above measures, not a claim of edge.
- Resolution risk if executed anyway: the combo resolves "No as soon as a qualifying deal occurs" for the NODEAL legs and the marginal's own rules (clarifications dated 04/19, 06/02, 06/17/26) are discretionary on what counts as a deal; the identity R2 is exact only because the combo rules defer to that same market.
- Not repeating a lesson from LESSONS.md: the P7-01 "worst-case band" and P6-03 round-trip-fee lessons concern model fairs; this idea deliberately uses no model. The nearest prior art is CROSSTENOR-618 (Hormuz x gas combo lock: the other commodity combo) and SPREADMR-250 / CROSSTENOR-610 / -612 (ladder-vs-ladder and path-vs-terminal bounds), which all find the same shape: prices are coherent to within the quoted width.
- Unverified: whether the combo series charges a maker fee (cache has no maker flag for it); the Feb-2028 WTI forward; Kalshi's fee schedule PDF (WebFetch blocked, so the fee used is `engine/fees.py`, which cites it).

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_market` / `get_market_orderbook` for the 9 contracts above, fetched 2026-12-25 05:21-05:24Z (rules text, quotes, sizes, OI, volume): raw copies in `research/notes/spreadmr252_raw/`.
- `data/cache/kalshi_series.json` (stamp 2026-12-24 23:42Z): series fee flags and the COMBO series list.
- `engine/fees.py` (taker formula `ceil_cent(0.07*C*P*(1-P))`, repo file).
- Kalshi fee schedule PDF https://kalshi.com/docs/kalshi-fee-schedule.pdf: NOT opened (permission request not answered); figures taken from `engine/fees.py` and the quote of that PDF in `research/ideas/OVERREACT-842.md`.

## Review (source check, 2026-12-25)
VERIFIED WITH CORRECTIONS. Sources are the public connector books and repo files, no web source. The script reads saved raw connector JSON, so I did not re-pull live books. The LP result (min cost 1.0147 before fees, 1.0196 after; 5-lot touch) is a deterministic comparison of one book seen twice, so one observation. The maker-fee question is open. Status stays rejected.
