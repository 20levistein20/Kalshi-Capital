# P2-03 inventory runs: is a repeat same-side fill toxic? (PM P2, 2026-12-13 20:00Z)

**Trigger.** CCL HOLL (Dec 18 call): P2-03 bought NO 1+2+1+1+15 = 20 ct at 0.42-0.44 from 16:28Z to 18:27Z and never
filled YES. At 19:50Z the Kalshi book was YES 71/74, last 70 (NO bid 0.26, -$3.04 marked); the engine's
no-averaging-down rule (10c+ against the last fair) now blocks further NO bids. KMX MAXC ran the same way (NO 33 ct, avg 0.657,
book NO bid 0.57 at 19:50Z). The maker question: should P2-03 stop bidding a side it already holds (an inventory-run cap)?

**Method.** `p203_inventory_runs.py` (output `p203_inventory_runs.out.txt`). Each P2-03 maker buy gets run position k =
1 + earlier same-strike same-side fills since the last opposite fill (uses only earlier fills: no look-ahead).
h60/h180 markout from the snapshots; end value = settlement if settled, else latest-snapshot mid (MARK).

| group | h60 c | h180 c | end c | contracts | settled fills |
|---|---|---|---|---|---|
| first (k=1) | -0.44 | -0.76 | -2.90 | 177 | 18 |
| repeat (k>=2) | -1.61 | -0.85 | +5.90 | 217 | 25 |
| repeat (k>=3) | -1.80 | -1.18 | +9.18 | 146 | 14 |

End P&L: first fills -$5.14, repeat fills +$12.80. 58 of 61 fills are NO (the bot is a NO accumulator by design).

**Read.** Repeat fills DO look toxic on a 1-hour markout (-1.6c vs -0.4c), but they earned more at settlement. By event,
the settled repeat P&L is COST +$18.18, CIEN +$0.78, CHWY -$0.91: one call carries it, so n is three events, not 25 fills.
A run cap (k<=2) would have cut the COST NO inventory, the best trade the bot has made. The short-horizon markout is the wrong
yardstick for a NO-skew mention maker: the edge is the settlement premium, which the markout cannot see.

**Decision.** Keep P2-03 unchanged, no run cap. The engine's 10c no-averaging-down rule is already the stop on a run that
the market moves through (it is binding on CCL HOLL now). Pre-registered for when the four open runs settle
(ORCL ORAC, NKE TARF, KMX MAXC, CCL HOLL; marked together -$6.52 at 19:50Z): if their repeat fills (k>=2) end at
<= -$10 combined, the W52 mutant for P2-03 is a same-side run cap of k<=3 per strike (one change). Otherwise no cap.
