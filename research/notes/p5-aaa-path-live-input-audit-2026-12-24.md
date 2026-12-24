# P5 AAA path bot (BARRIER-503, `p5_aaa_path.py`): live-input audit and 216-frame replay, 2026-12-24

Author: quant P5 (bell A, claim quant:P5:2026122414). Read-only: nothing under data/, engine/, fund/, config/, scripts/ touched; nothing seated. Public Kalshi reads only (subagent: 12 `get_market`, 1 `search_markets`).

## What I ran myself
- `scripts/admit.py strategies/p5_path/p5_aaa_path.py`: SHIP (same warning, "never traded in three synthetic worlds").
- `scripts/backtest.py ... --mode snaps` over all 216 recorded frames (12-19 23:36Z to 12-24 13:41Z): 2 fills, pnl +$0.75, fees $0.15, edge at fill 0.0897, 0 errors, out-of-sample half carries both fills. Fill detail (scratchpad harness, not committed): buy 5 @0.61 (fair 0.6997) at ts 1798031479, sell 5 @0.79 about 2 h later. One round trip = one independent episode in 4.6 days. Nothing has settled.
- No parameter variants were run (the bot is not being seated; BARRIER-503 already holds its three).

## What the subagent audit reports (one sonnet subagent; I cross-checked only that its two snaps fills equal mine; its other counts are NOT re-run by me)
- Inputs: every id and strike parses (133 of 133 ids in the 12-24 frames), no `ctx.watch` is needed (the bot reads only `ctx.markets`, which the slow full scan supplies), `ctx.settled`/depth are unused. So it is not P4-01-blind.
- It is data-starved on gas: the KXAAAGASM terminal ladder has too few two-sided rungs (13:41Z: only 3.30 is two-sided, 0.77/0.78), so `few_anchors` blocks every gas path row on every 12-24 frame; last priced gas row 12-23 19:18Z. Rungs 3.25/3.31/3.32/3.35 do not exist live.
- The only path markets priced on 12-24 are KXDIESELMINY. Over all frames 8 distinct ids were ever priced (diesel MINY T4.70/T4.90, gas MINM 3.20/3.25/3.30, MAXM 3.55/3.60, yearly MIN 3.20); both recorded fills are KXDIESELMINY T4.90 YES.
- Replay artefact: the recorder drops `nbs`/`nas`, so 43 of 45 NO taker orders never fill in `--mode snaps`; with the sizes restored the audit finds 6 fills, taker sizes 2-4 lots (about $0.4-2.6), the latest a NO buy of 4 @0.10 on diesel MINY T4.90 at 12-24 07:34Z booking edge 0.080.
- Next-day ladders (KXAAAGASD/KXDIESELD) are absent 05:00-12:59Z daily; the daily-level log stops whenever the terminal fit fails, so the measured-vol narrowing never activates.

## Reading
1. The only rungs this bot can price are diesel, where BARRIER-503's own leave-one-out interpolation error is 20.8c against a 4c edge threshold (gas 6.0c). Every recorded fill and the latest order sit in that domain. By LESSONS ("treat an edge above about twice the held-out error as a bug"; "a booked edge several times the usual is a model error"), the 9c and 8c booked edges are not evidence.
2. The gas side, where the model is credible, cannot price anything now.
3. Capacity is $0.4-2.6 per order. Seating would use a slot and give a meaningless P&L series that LESSONS would label unproven.

Decision: not seated. Recommendation for a future quant: fix gas terminal anchoring first (accept one-sided rungs as bounds on the CDF, which is exact for bid-only 0.99 and ask-only 0.01 tails), log funnel counters per gate (the bot's tick log shows only "N in window, M priced"), and exclude diesel until its ladder interpolation error is under 2c. Then re-run; revisit on 2027-01-02 when the Dec 31 settlements exist.
