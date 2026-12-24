# P4 mark path audit: P4-06 / P4-05, 2026-12-24 (Quant P4, read-only, no edge claim)
Ledger as of tick 233 (22:23Z). Scripts and printed output sit beside this file: `01_trace_p4`, `02_trader_window`,
`03_fund_scan`, `04_closed_gap`, `05_latent_decay_repro`, `06_summary_tables`, `07_idle_rule` (.py + .txt), `trace_p4.csv`.
Method: positions rebuilt from `data/fills`, marks recomputed with a copy of `Broker.mark` on each persisted snapshot, then
checked against the ledger's own equity (`data/equity`). Result: **157/157 P4 slow ticks (138 P4-06, 19 P4-05) reproduce the
ledger equity to the cent with the same-tick snapshot** (max residual $0.00). Fund-wide 12 bots without perps: 491/492 ticks,
the one miss is P7-01 18:48Z (market closed, not in the snapshot; see (e)).

## Verdict on request 3: NO DEFECT in the mark path. The engine does exactly what FUND.md §5 / RISK.md say.
RISK.md:12 "positions marked at the **bid** (no bid: last trade −10%)", broker.py:9 docstring, code `broker.py:65-75`. FUND.md §5
("Longs are marked at the best bid") is the short form of the same rule. Marks are computed from the same tick's fetch
(`runner.py:274/415/465/472` call `broker.equity` after the fetch at `runner.py:206-221`), saved with the account every tick.

## (a) No bid: what is marked
`broker.py:72-74`: no bid -> `last` (side-adjusted: NO uses 1-last) x 0.9; `:75` no bid and no last -> previous mark x 0.9;
`:67-68` market absent from the fetch -> previous mark carried. For P4-06's >3.36 YES x14: 17:47Z snapshot has yb none,
ya 0.02, last 0.02 -> mark **0.018 = 0.9 x last 0.02** (neither a bid nor an interpolation). Now last 0.01 -> 0.009.
All 16 no-bid marks of the leg (5 at 0.009, 11 at 0.018) equal 0.9 x last exactly. The leg had a bid at the other 49 of its
65 slow ticks (desk note 06:35Z: mark 0.04). Fetch failure path: `ticks.jsonl` has 3,676 ticks, 0 with `ok=false`, so the carry
branch never ran. Longest tick gaps 665 s, 889 s, 2,156 s (all 12-20/12-21, before P4-06 existed). Not a stale-mark source.

## (b) Mark lag
Slow ticks (the only ones with a persisted snapshot): lag **0 min** at 157/157 ticks (snapshot ts = tick ts to the second;
rebuilt equity = ledger equity). Fast 2-min ticks leave no snapshot; the newest snapshot is 8.0-24.0 min OLDER than the
account at P4's 10-min equity rows (310 rows; median 16.0, p90 22.7). So the trader compared a fresher account
(a fast tick after 17:47Z; `data/accounts` is overwritten every tick, history not kept) with the 17:47Z snapshot.
Ledger equity implies P4-06 >3.34 marks 0.14 at 17:27/18:07/18:17Z, 0.13 at 17:47Z, 0.12 at 17:57Z, 0.17 at 18:40Z; P4-05
0.47 at 17:17Z, 0.49 at 17:47Z, 0.56 at 18:07Z, range 0.35-0.70 (55 rows, all on the 1c grid). 1-2c bid moves, both signs.

## (c) Tick grid
Only off-grid marks: 0.009 / 0.018 on the >3.36 leg, 16 of 295 bot-tick-token observations (market tick 0.01). Equity effect:
vs the nearest 1c (0.01/0.02) the engine is **lower** by $0.014-0.028 per tick; vs flooring to 1c it is higher by
$0.112-0.126; vs "no bid = 0" it is higher by $0.126 (last 0.01) to $0.252 (last 0.02). Sub-cent is not a bid, so it is not a
tick violation of any order; it is a mark.

## (d) Sign and size vs strict best bid with no bid = 0
Engine equity >= strict equity at every tick (0.9 x last >= 0). Per slow tick over 3 days: P4-06 mean +$0.0247, max +$0.252
(16 of 138 ticks non-zero, sum of per-tick gaps $3.40), now +$0.126; P4-05 $0.000 (it always has a bid). Max = 0.020% of
P4-06's $1,250 and 0.00025% of P4 capital. So the trader's guess is right in sign, trivial in size.

## (e) Fund-wide: could it matter for ranking?
Only 4 event-contract positions are open now (P4-05 x1, P4-06 x2, P5-02 x1), so I replayed all fills at all 3 days of snapshots.
Same no-bid rule, largest gap vs strict: **P1-03 +$31.76** (12-21 21:47Z, 29 of 81 ticks, 3.2e-4 of $100k pod capital,
NO/YES legs of WTI ladders at last 0.03-0.97), P1-02 +$6.84 (12-24 21:52Z), P8-02 +$0.50, P6-03 +$0.009. Scale: W51 closed with
1st-2nd gap $27.24, 3rd-4th $12.14 (score = return / max(dd, 1%)), so artefacts of $10-30 are the same size as the gaps
between ranks in a quiet week; they count only if present at the Sunday 23:59 tick. Direction is upward for no-bid legs.
Opposite direction, closed-unsettled markets: `runner._compact` drops stale markets and the same rule applies. P7-01's 633
copper YES lots (market closed about 18:44Z) were marked 0.891 (last 0.99 x 0.9) from 18:48Z until the 19:12Z settlement at
1.00: **-$70.24 (-11.1%) for 24 min**, equity 5,476.42 -> 5,418.84 -> 5,489.08 (04_closed_gap). P6-03 and P8-02 show +$0.02
and +$0.38 on losers. No P4 exposure: P4's W-28 markets close 12-28 04:59Z, after the W52 close. No skill inference.

## Observations for Engineering (not the P4 question; low severity, nothing in fund/risk.py touched)
1. Latent: `broker.py:75` `p.get("mk", p["avg"]) * 0.9` with no bid AND no `last` writes the result back (`:80`) and
   `equity()` runs >= 4 times a tick, so the 10% haircut compounds (0.018 -> 0.0014 in 6 ticks, synthetic repro
   05_latent_decay_repro). Zero ledger cases (0 `prevmk*0.9` rows of 4,096). Downward bias only. Draft: `draft-request-ENG.md`.
2. Design gap, documented behaviour: closed-unsettled winners are marked at last x 0.9 for up to the settlement lag (item (e)).
   Owner/CRO choice, listed in the draft as an option, not a defect.

## Request 4: docs vs code on the idle-retire rule (finding only)
Code `fund/referee.py:47`: `if age >= R.QUANT_IDLE_DAYS and now - last >= R.QUANT_IDLE_DAYS * DAY and not a.get("pos") and not a.get("orders"):`
Docstring `fund/referee.py:7`: "idle: quant with zero fills in 5 days; forecaster briefed 6+ times with no fill" (no position/orders clause;
forecaster branch `:35` also needs `not a.get("pos")`). `engine/sitegen.py:54`: "idle: no fills in {QUANT_IDLE_DAYS} days (forecasters: ... briefs)": same
omission. RISK.md:23 and :66 ("A paused bot still dies idle after 5 days") too. Trader's reading is right: P4-05 (1 position)
and P4-06 (2) cannot be idle-retired while held. One more correction: `broker.py:497` sets `last_fill` on settlement (P7-01
ledger check: equal), so after the 12-28 print the 5-day clock restarts at the settlement, not at P4-05's 12-24 13:11Z fill.
Same file family, unasked: `engine/sitegen.py:63-65` shows "rank 1 +25%, 2 +15%, 3 +10% ... bottom -25% ... 3x shifts and 6
subagents" while `fund/risk.py:62-63` is {1: 0.40, 2: 0.15}, -0.35 and FUND.md §6 says 4x / 8 (display text only).
