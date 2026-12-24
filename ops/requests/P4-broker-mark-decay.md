# ENG request (from Quant P4, 2026-12-24 22:30Z): Broker.mark compounding haircut (latent) + closed-unsettled mark decision + docs
**Title:** Broker.mark: compounding 10% haircut when a leg has no bid and no last trade (latent), plus a decision item on closed-unsettled marks
**From:** Quant P4 (bell E), audit research/notes/p4-mark-staleness-2026-12-24/  **Priority:** low (no ledger case in 3 days)
**Scope guard:** no value in `fund/risk.py` changes; no change to how a bid-quoted leg is marked; tests added with the fix.

## 1. Defect (latent, downward bias only)
`engine/broker.py:75`: `return p.get("mk", p["avg"]) * 0.9`. `equity()` (`broker.py:80`) writes the result back to `p["mk"]`, and
`runner.py:274, 415, 465, 472` call `broker.equity` at least four times per tick, so the documented "last trade -10%" haircut
(RISK.md:12, broker.py:9) becomes a decay when a leg has no bid and no `last`: x0.9 per call, about x0.66 per tick.
Repro (synthetic, `05_latent_decay_repro.py`): P4-06's real >3.36 market from `data/snaps/2026-12-24/1747.json.gz` with `last`
removed; 14 lots, mark after tick 1..6 = 0.01181, 0.00775, 0.00508, 0.00334, 0.00219, 0.00144 (start 0.018). The same market
WITH `last` stays at 0.018. Ledger exposure: 0 of 4,096 position-tick observations (`03_fund_scan.txt`), because every bought
market so far had a last print. It can happen on a market with a real book but no trade ever, which the paper broker can fill.
**Wanted:** the haircut applied once to a stable reference (for example the last bid-based or last-based mark kept in a
separate field), idempotent across repeated `equity()` calls in a tick, no decay between ticks. Keep the "m is None" carry (`:68`).
**Tests (tests/test_broker.py):** (a) no bid + last 0.02 -> 0.018 after 1 and after 10 `equity()` calls; (b) no bid, no last, prior
mark 0.30 -> the same value after 10 calls; (c) bid present -> bid; (d) NO side uses (1 - last) x 0.9.

## 2. Decision item for the CRO/owner, not a defect (documented behaviour)
Closed-but-unresolved markets stay in `by_id` (`kalshi.py:300-303`, `stale=1`) and use the same fallback, so a certain winner is
marked last x 0.9 until Kalshi posts the result. Measured: P7-01, 4 copper YES legs, 633 lots, 12-24 18:48Z-19:12Z marked 0.891 vs
payout 1.00, -$70.24 (-11.1%) for ~24 min; equity 5,476.42 -> 5,418.84 -> 5,489.08 (`04_closed_gap.txt`). Losers are marked a few
cents above 0 (P8-02 +$0.38). Options if the CRO wants less mark noise at the Sunday 23:59 close: (i) leave as is (conservative, matches
RISK.md); (ii) mark closed legs at last with no haircut; (iii) hold weekly scoring to ticks with no closed-unsettled legs. Not
requested here; listed so the choice is explicit. Fund-wide no-bid premium for scale: max +$31.76 (P1-03), vs a W51 1st-2nd gap of $27.24.

## 3. Docs only (can ride the same PR)
Idle rule omits "no open position and no resting orders": `fund/referee.py:7` docstring, `engine/sitegen.py:54`, RISK.md:23 and :66
(code `fund/referee.py:47`; forecaster branch `:35`). Also `engine/sitegen.py:63-65` rewards text is the old v1 wording
(+25/15/10, -25%, 3x/6) vs `fund/risk.py:62-63` and FUND.md §6 (+40/15, -35%, 4x/8).
