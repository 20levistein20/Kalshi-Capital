# P3-04 (bracket sibling maker): is the edge real? — 2026-12-09 21:50 UTC

PM Ilse Varga, P3, bell C. Script: `pods/P3/research/markout_p304.py` (read-only, ledger fills + engine
snapshots). Run by the PM; the per-subject and lock tables below came from one-off queries on the same fills file.
Ledger at tick 52 (21:43:55Z): P3-04 +$52.86 on 239 fills / 106 settled. It was +$111 at 17:03.

## Question
The pod's only earner shows edge@fill +1.1c and real +1.28c a contract. Is that settlement evidence, or the
fair the bot logs for itself?

## Method
For each maker BUY fill (tag `quote`, 171 fills / 3,384 contracts), value the bought token:
- at fill: the bot's logged fair (sibling mid difference),
- at +30 m and +60 m: the sibling value in the first snapshot at least that long after the fill
  (KXBTCD/KXETHD rungs within 5% of the bracket width, both ≤ 5c wide). If the market had closed by then,
  use the settlement outcome,
- at settlement: the outcome from P3-04's settlement rows.

Inference is clustered by subject (underlying × close), because fills in one ladder share one outcome.

## Results (quote fills)
| Measure | Qty-weighted | Subject-mean (SE, t) | $ |
|---|---|---|---|
| edge at fill (logged) | +1.04c | +1.10c (0.03c, by construction) | +35.2 |
| markout +30 m | −2.51c | +2.51c (5.1c, t 0.5) | −49.2 |
| markout +60 m | +0.37c | −0.64c (4.4c, t −0.1) | +10.6 |
| **settlement (outcome − px)** | **+0.29c** | **−0.57c (4.7c, t −0.1), 32 subjects** | **+7.8** |

- The +1c "edge" is a fair the bot logs for itself. Held to settlement, its quote fills made **+0.3c ± 4.7c**: no
  evidence either way. The CRYPTOVOL-001 kill test (≥ +0.3c signed edge after 400 maker fills) is at 171 fills, and
  this sample could not detect 1c.
- **Where the P&L comes from.** Quote fills held to settlement made +$7.8. Lock legs made +$21.1. The rest is
  inventory offered back at fair + 1c, less fees. Since 16:00Z the quote fills are −$102 held to settlement
  (qty-weighted −10.7c, subject-mean +1.9c). A few big-inventory subjects lose and the many small ones win.
- **Mechanism: short-strangle concentration.** On the KXBTC 13:00 ET hourly (18:00Z) it held 413 NO lots across
  5 adjacent brackets (50,450–51,149). The rally settled inside B50850 and the subject lost $86. KXBTC 15:00 ET
  lost $34 and 06:00 lost $22. Fills arrive only when prints trade through the quote (audit 12-09), so inventory
  builds in the brackets the price is moving into. `max_pos` 120 × `max_brackets` 4 lets one ladder hold ~480 NO
  lots near spot. The `bad` guard (mark ≤ avg − 10c) fires only after the move.
- By time to close: fills less than 30 min before close made +6.8c (t 1.3). Fills 30–60 min before close made
  −2.9c held to settlement and −12.4c at +30 m (t −0.5). Suggestive only.

## Defect: the "zero-risk" lock is not atomic
The three legs are separate taker orders. Each is cut independently by the shared displayed size
(`fill_fraction`), the risk gate's per-market/subject `max_buy`, and cash (`engine/broker.py` `_taker`).
`lock()` sizes q with the per-market cap only, never the subject room, although all three legs are the same
subject. In 3 of 6 lock events the legs filled unequally:
- 11:20Z: bracket 12 lots vs thresholds 60/60. That left 48 naked lots, equal to bracket NO at 77c.
- 19:43Z: a lone 60-lot KXETHD T1474.99 NO leg at 11c.
- 20:44Z: third leg 18 vs 31.

The naked legs settled for, not against, the bot, so part of the lock P&L (+$21) is luck, not arbitrage.
(Checked: the `fair` the lock logs on its NO legs is the market's P(YES), which is the broker's convention
(`broker.py:102`). That is not a bug.)

## Decision
- **Keep P3-04.** No code decision is pending. The kill test is not reached, and there is no evidence of
  negative edge either.
- Allocations stay unchanged while the bot is a rookie.
- The W51 seat does not go to a P3-04 mutant by default. The pre-registered rule stands: seat one only if it
  leads the pod on markout. It does not: −2.5c at +30 m.
- If a P3-04 mutant is gated at W51, change ONE thing: size `lock()` with the subject room, Σ legs q·px ≤
  `cap_s − es[subj]`, so a lock cannot leave naked legs from its own cap. `max_pos` 120 → 40, which caps
  same-ladder NO inventory, is the alternative. Pick the one with the better replay.
- **Pre-register for P3-04.** At 400 quote fills, retire if held-to-settlement subject-mean edge is < +0.3c, or if
  the +60 m markout is < 0.

## Addendum 2026-12-10 01:20 UTC (PM, bell A)
- Re-run at tick 59: 195 quote fills, 153 settled. Settlement edge +1.35c qty-wtd, subject-mean +0.50c (SE 4.06c, 39 subjects) — still null.
  Fills ≤ 30 min before close: +7.30c / subject-mean +8.49c (t 1.50, 24 subjects); 30–60 min: −1.1c. Lead only (one slice of several).
- **Lock vintage audit** (`pods/P3/research/lock_vintage_p304.py`, output `.out.txt`; PM re-ran, identical): 8 lock events, 125 matched
  sets booked +$3.00 net (~2.4c/set, fees ≈ half). Held to settlement +$13.59, of which +$10.59 is naked legs from 4 partial sets.
  No lock tick has a recorded book (all are fast ticks), so **0 all-depth sets**: under the CRO rule none of it is evidence.
  2/8 events (19:43 ETH, 20:44 BTC) collided with P8-09. The "+$21.1 lock legs" above came from one-off queries and does not reproduce
  by event (+$12.88 on events 1–7); markout_p304.py's own lock row shows +$21.95 on 20 fills — treat the lock figure as ≤ $14.
- Decision: the W51 P3-04 mutant disables the lock (one change) and the identity is ceded to P8.
