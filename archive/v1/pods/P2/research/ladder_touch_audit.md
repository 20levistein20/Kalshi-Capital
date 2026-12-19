# P2-05 vs LESSONS P8-04 mechanism 1 ("the overround was the spread") — 2026-12-10 07:25 UTC, PM P2

Script: `pods/P2/research/ladder_touch_audit.py` (read-only on `data/snaps` and `data/fills`; PM-run, 58 snaps).
Why: P2-05's fair is `micro_k / Σ micro` over the city-day ladder, the same normalisation that P8-04 died of.

## Is there a fake overround in P2's ladders? No.
121 AUS/DEN/LAX ladder-snaps before the bot's observation-day cutoff:

| | p10 | median | p90 |
|---|---|---|---|
| Σ YES bid | 0.910 | 0.960 | 1.000 |
| Σ plain mid | 0.960 | 1.000 | 1.035 |
| Σ microprice (bot) | 0.962 | 0.999 | 1.039 |
| Σ YES ask | 1.000 | 1.040 | 1.080 |
| Σ half-spreads | 0.030 | 0.040 | 0.065 |

KXHIGH ladders are tight and centred on 1.00 (BCS awards was 1.07-1.145). Σ bids ≥ 1 in 16/121 (13%); the micro
overround exceeds Σ half-spreads in 11/121. So the normalisation strips almost nothing: on the 100 quotable
bucket-snaps the fair − plain-mid shift is +0.15c (mid 15-35c), +0.65c (35-50c), −0.49c (50-75c). No favourite
bias of the P8-04 kind (TW3WH got 3.8c there).

## Is the booked edge real? Partly; and the markout eats it.
10 P2-05 buys, 90 contracts: **booked edge +2.27c/contract, vs the plain mid +1.34c** (~0.9c of the booked edge is
microprice + normalisation, a bookkeeping entry). **60-min markout vs plain mid −1.31c/contract** (7 fills, 73
contracts; Dec 9 AUS/DEN fills have no pre-cutoff snap 60 min later). Net of the markout, the spread capture is
~0, i.e. the flow that hits us is informed about as much as the half-spread we earn.

**Dec 9 settle-proxy** (public get_market 07:10Z: not finalized, but YES ask 0.01 / no YES bid on every leg):
LAX B74.5 NO 12 @ 0.6575 → +$4.11; AUS B67.5 YES 14 @ 0.34 → −$4.76; DEN B45.5 YES 3 @ 0.29 → −$0.87.
**P2-05 Dec 9 ≈ −$1.52 on 29 contracts (−5.2c/contract)**. P2-06 Dec 9 LAX T77 NO 10 @ 0.87 → +$1.30.

## Decision
Keep P2-05, no change. Mechanism 1 does not apply on these ladders (sum ≈ 1, shift ≤ 1c, two-sided quoting, not a
one-sided strip). Its pre-declared kill test (60-min markout vs normalised mid < −0.25c after 1,500 contracts or
14 days) is a real measurement, not a tautology, because it is against a LATER mid. At 90 contracts it reads
−1.3c, the wrong side of the line, but 6% of the sample. Re-read at 300 contracts; if still < −0.5c then, write the
mutant that widens the offset to 2c (one EVOLVE-BLOCK change) rather than wait for 1,500.
Report the edge vs plain mid next to the booked edge from now on.
