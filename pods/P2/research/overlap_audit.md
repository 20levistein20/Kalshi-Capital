# P2 same-level overlap audit (LESSONS `## P5-01`, ops/requests/CRO-maker-priority.md) — 2026-12-10

**Question.** The paper broker fills resting orders account by account, sorted by each account's *oldest* resting-order
`ts` (engine/runner.py:363-364; ties keep roster order), and `print_left` lets each print fill the fund once
(broker.py `process_resting`, keyed `(market, print index)`, so all orders on one market side compete for every print
that reaches them). `process_resting` overwrites `o["ts"]` with the newest print ts on that market (broker.py:384), so
the key drifts with unrelated prints. Where do P2's four live makers share a level with another account, who got the
prints, and what does that mean for P2's pre-registered mutants?

**Method.** `overlap_audit.py` reads **every** data-branch commit (446, 12-09 01:42Z to 12-10 17:04Z) with
`git cat-file --batch`. Orders are normalised to a YES-book cell (market, bid/ask, YES price): buy Y@p and sell N@(1-p)
are one YES bid at p. Note the engine ticks every 120 s but the ledger commits about every 3rd tick, so the census
sees one engine tick in three. Fills: `fills/*.jsonl` at the newest commit; a fill's pre-state is the last commit before
it, **exact** only when the fill tick is the first after that commit (150 of 460 fill ticks). Real-queue order = better
YES price, then earlier placement (first commit the order id was seen; `ts` is not placement time). Mutant levels are
recomputed from each parent order's stored `fair` and the parent's `mem` fade/hold state.

## 1. Resting overlap (order-commits = one resting order at one commit)

| bot | order-commits | at-level shared | of which cross-pod | P2 first in engine | rival ahead (better px) |
|---|---|---|---|---|---|
| P2-03 | 4724 | 11 (0.2%) | 11 (0.2%) | 11 of 11 | 6 (0.1%) |
| P2-04 | 412 | 0 (0.0%) | 0 | - | 0 (0.0%) |
| P2-05 | 353 | **132 (37.4%)** | 132 (37.4%) | 66 of 132 | 53 (15.0%) |
| P2-06 | 108 | 0 (0.0%) | 0 | - | 0 (0.0%) |

- Only two rivals ever touch a P2 cell, both **independent strategies, not parent/mutant pairs** (`parent` fields):
  P2-05 ~ **P4-07** (P4 ladder maker m1, parent P4-02): 132 at-level, 53 ahead, KXHIGHAUS/DEN/LAX, 12-09 03:57 to
  12-10 06:41. P2-03 ~ **P1-05** (earnings-mention longshot NO): 11 at-level, 6 ahead, KXEARNINGSMENTIONCOST, 12-09.
- Same market, any side or price: P2-05~P4-07 271 of P2-05's 353 order-commits; P2-03~P1-05 262.
  P4-07 quotes AUS/DEN/LAX, the cities NOTES (12-02) says the CIO split gave P2 ("one ladder maker per city").
- **P2-05 and P2-06 never rested on the same market at the same commit**; no P2-internal overlap at all. P2-04 (TSA) has
  no rival anywhere.
- P2 roster rank is ahead of P4-07/P1-05, but that only breaks exact ties: P2-05 was first in the engine on only half of
  its shared commits (66 of 132), set by whichever account held the older stale order elsewhere.

## 2. Fills
74 maker fills by P2 live bots (61/74 on a cell visible in the prior commit). Same tick + same cell P2/other maker fill:
**one** — 12-10 01:28:55 AUS-26DEC10-B70.5 bid@0.20, P2-05 20, P4-07 19 (pre-state stale: both had re-quoted to 0.20
in an unobserved tick; P2-05 was filled in full, so no contest). All 13 prints where P2 and a rival rested the same market
side and one filled:

| time (UTC) | cell | resting (queue order) | filled | engine order | verdict |
|---|---|---|---|---|---|
| 12-09 22:39:00 exact | AUS B70.5 bid | P2-05 0.25 > P4-07 0.24 | P2-05 1, P4-07 19 | P4-07 first | **queue broken by key** (worse price filled first) |
| 12-10 00:06:19 exact | AUS B70.5 bid | P2-05 0.20 = P4-07 0.20 (both first seen 00:04, qa 1/1) | P2-05 0, P4-07 18 | P4-07 first | **placement tie decided by key** |
| 12-09 22:56:48 approx | AUS B70.5 bid | P2-05 0.23 (seen 22:43) > P4-07 0.23 (22:50) | P2-05 0, P4-07 4 | P4-07 first | queue broken by key |
| 12-09 06:30:06 approx | DEN B45.5 bid | P2-05 0.29 = P4-07 0.29 (tie, qa 7/7) | P2-05 3, P4-07 0 | P2-05 first | placement tie decided by key (for P2) |
| 12-09 23:03:47 exact | AUS B70.5 bid | P2-05 0.22 > P4-07 0.21 | 20 / 10 | P2-05 first | queue respected |
| 12-10 00:38:24 exact | AUS B70.5 ask | P4-07 0.22 > P2-05 0.23 | 20 / 20 | P4-07 first | queue respected |
| 12-10 01:24:55 exact | AUS B70.5 ask | P4-07 0.22 > P2-05 0.23 | 20 / 0 | P4-07 first | queue respected |
| 12-09 07:31:31 exact | COST GOLD ask | P2-03 0.18 > P1-05 0.20 | 2 / 0 | P2-03 first | queue respected |
| 12-09 04:42:40, 05:43:52, 14:28:47 approx | AUS B67.5 ask, LAX B74.5 ask, COST CHUR ask | better price filled | see output | | queue respected (3) |
| 12-09 04:56:40, 12-10 01:28:55 approx | AUS B67.5 bid, AUS B70.5 bid | fill price not a resting price | | | stale pre-state, not judged (2) |

Exact ticks: 2 of the 6 were decided by the account key, both against P2-05: P4-07 took 19 and 18 contracts while P2-05
got 1 and 0, the first time while P2-05 bid 1c *better*. Approx ticks add one more against P2-05 and one tie in its favour.
P2-03 vs P1-05: P2-03 always held the better price; no conflict.

## 3. Exposure on shared cross-pod cells (max over shared commits; worst-case loss = resting buys as filled + positions)

| market | P2 pod | other pod | fund combined | vs one pod cap $500 |
|---|---|---|---|---|
| KXHIGHLAX-26DEC10-B77.5 | $12.39 | P4 $16.49 | $28.88 | 6% |
| KXHIGHDEN-26DEC10-B54.5 | $14.66 | P4 $13.20 | $27.86 | 6% |
| KXHIGHAUS-26DEC10-B70.5 | $8.25 | P4 $9.99 | $18.24 | 4% |
| KXEARNINGSMENTIONCOST-26DEC10-GOLD | $0.00 | P1 $12.00 | $11.55 | 2% |
| 6 more markets | | | $0.65-$11.63 | 0-2% |

The per-market cap (0.5% of *pod* capital, fund/sizing.py) is per pod, so two pods on one cell can hold up to 2x the
intent ($1,000); the only fund-wide limit is the subject cap (3% of AUM). Observed doubling is small in dollars: peak
$28.88 combined. P2 cannot change P4-07/P1-05; flag for the CIO/CRO (P4-07 is on P2's assigned cities).

## 4. Pre-registered mutants under the P5-01 rule

| plan | mutant at the parent's level | verdict |
|---|---|---|
| P2-04 m1 "no re-arm while held" | 378/412 parent order-commits (92%); 34 differ (fade 1c tighter); m1 would quote alone on 100/443 commits where only the parent's event hold is live | **same levels most ticks** -> seat as a replacement (retire P2-04 that shift) or judge in replay |
| P2-05 "2c-offset" (offset 0.01->0.02) | 56/353 (16%); 297 fair-bound quotes move out; per market-commit all different 128 (72%), mixed 46 (26%), all same 5 (3%) | **different levels most ticks** -> may run beside P2-05, score only differing ticks. But it sits behind the parent on the same side, so every print that reaches it passed the parent first: compare per-fill markouts, not fill counts. P4-07 is a 3rd account on 37% of these cells |
| P2-03 "halve-lean" (lean 0.01->0.005) | 1753/4710 (37%); per market-commit all different 1465 (59%), all same 833 (34%), mixed 170 (7%) | **different on most ticks, narrowly**: it differs exactly when the strike's spread is an even number of cents (integer mid). Score only those ticks, or replay |
| P2-03 W51 ask_off 0.01->0.02 (decisions.jsonl:7) | 2454/4710 (52%); bid identical every tick: market-commits mixed 2242 (91%), all same 212 (9%), all different 14 (1%) | **shares a level on 99% of strike-ticks** -> replacement or replay only |
| p2_index_tail_no (bench) | no parent; only live account on KXINXU/KXNASDAQ100U is P3-02 (592 ask, 813 bid order-commits), 0 in its YES-ask 3-12c band (P3-02 asks 0.13-0.23, bids 0.76-0.87) | **different levels** from every live bot on this history; seating it duplicates nothing measured |

## Caveats / not measured
- Print sizes are not in the ledger, so whether a print was exhausted is inferred from fills, not seen.
- 2 of 3 engine ticks are unobserved; "approx" rows use a state 1-2 ticks old. Placement time is first-seen commit, so
  orders placed in the same 6-min window tie. q_ahead is the engine's snapshot, not a live queue.
- Mutant levels assume the mutant's fade/hold/pull state equals the parent's. Its own fills and prints would change
  it, and P2-05's `min_net` filter could let a wider mutant quote where the parent posts nothing. Exact counts need replay.
- Exposure uses $100,000 pod capital (risk.py POD_START_CAPITAL); P2 pod equity in NOTES is ~$99,980.
- P2-05 nws_gap and P2-06 bias_f mutants change the fair itself (NWS inputs), so they were not assessed.

Run: `python3 pods/P2/research/overlap_audit.py <bare clone of data branch>` (about 5 s; `--step N` samples every Nth commit).
