# W10: would a residual-capped microprice-fair ladder maker have made money? (P4 researcher, 2026-12-15)
Script `w10_residual_cap.py` (stdlib, read-only on data/), output `w10_residual_cap.out.txt`. Ledger: the 142 rows of
P4-07, P4-02 and P2-05 in data/fills (35 bot-markets, 18 city-days). Question from LESSONS "## P4-07" and MAKER-002 "## Outcome".

**Answer: no, not on this ledger. A per-market net cap cuts the loss by about $32 but takes it to roughly zero, not
to a profit. The one positive setting (C=5) was picked after the fact, is +$3 on 391 ct, and goes negative when Dec 10 or
Dec 9 is dropped. A drift stop adds nothing. In P4's own cities every C ≥ 10 still loses.**

## 1. Baseline reproduced exactly
Avg-cost split per bot-market: m = min(YES, NO bought); matched = m(1 − aY − aN), legs 2m; residual = total − matched.
Convention L (buys only, settled markets, sells ignored) matches LESSONS to the cent: P4-07 +9.35/434 legs, −36.06/328 ct;
P4-02 +0.51/68, +4.09/92; P2-05 0/0, −9.54/125; pooled matched +9.86/502, residual −41.51/545, total −31.65.
LESSONS treated P2-05's 20-ct inventory sell (AUS 12-10 B70.5 YES at 0.23) as held to result, and it left out the two
markets P2-05 exited at retirement (AUS 12-14 B54.5, 12-15 B58.5). **Headline convention R** applies every sell at its px
(less its fee) against the counterfactual holding (inventory sell: min(qty, held); retirement sell: all held), and the
rest settles at the result. At no cap it equals the ledger's realised P&L (data/accounts): −26.71, +4.60, −12.971 → pooled −35.08.
Outcomes: 25 markets from ledger settle rows (all match data/meta/settled.json); the 2 AUS markets are unresolved (Kalshi
get_market 12-15 05:12Z, result ""), fully exited in R and excluded in L, so no outcome is assumed.

## 2-3. Counterfactuals (convention R; matched $/legs | residual $/ct | total, c/ct)
| config | pooled | P4 cities (CHI MIA NY PHIL) | P2 cities (AUS DEN LAX) |
|---|---|---|---|
| baseline | +9.86/502 \| −44.94/572 \| **−35.08** (−3.27c) | +1.24/134 \| −42.72/240 \| **−41.48** (−11.1c) | **+6.40** (+0.91c) |
| C=5 (best, chosen after) | +2.14/220 \| +1.09/171 \| **+3.24** (+0.83c) | **+2.68** (+1.96c) on 137 ct | **+0.56** |
| C=10 | **−3.89** (−0.59c) | **−4.14** | **+0.25** |
| C=20 | +7.12/462 \| −9.87/444 \| **−2.75** (−0.30c) | +0.66/134 \| −20.52/164 \| **−19.86** (−6.66c) | **+17.11** (+2.81c) |
| C=40 | **−26.10** | **−35.30** | **+9.20** |
| C=20, X=3 / 5 / 8 | **−3.73 / −5.59 / −2.75** | −23.09 / −26.70 / −19.86 | +19.36 / +21.11 / +17.11 |
Per bot at C=20: P4-07 +9.36 (from −26.71), P4-02 +0.64 (from +4.60), P2-05 −12.75 (from −12.97). The cap mostly removes
P4-07's big drifted inventories (AUS B70.5, MIA B85.5/B87.5, NY B49.5). It does nothing for P2-05, which never matched a pair, and it
also cuts winners (CHI-10 +17.20 → +13.24 at C=20 → +4.65 at C=5).
Drift stop (fill px ≥ X c below the side's first accumulating fill, latched; C=20): never binds at X=8, worse than the plain
cap at X=3/5 pooled. Convention L ranks the same: base −31.65, C=5 +6.60, C=20 +4.68, C=40 −22.47.

## 4. Concentration
18 city-days (P4 7, P2 11). Observation days Dec 11-15 are P2-05 only. The pooled base is −14.06 on Dec 10 and −7.65 on Dec 9.
**Leave Dec 10 out (pooled): base −21.02, C=5 −3.34, C=20 −11.44, C=20/X=3 −13.24.** Leaving Dec 9 out: C=5 −1.88, C=20 −4.68.
Without Dec 10: P4 cities base −25.03, C=5 −1.37, C=20 −15.45; P2 cities +4.01 at both base and C=20 (the cap adds nothing there).
Every pooled configuration is negative without Dec 10.
## 5. Honest bounds
City-day bootstrap (2000 draws, seed 20261215), pooled: C=20 −2.75 [−91.8, +82.0], P(>0) 0.49; C=5 +3.24 [−26.2, +32.9],
P(>0) 0.60; base −35.08 [−140.1, +69.7]. Paired difference from base: **C=20 +32.33 [+3.3, +67.2]** (the cap reliably
lost less in this sample); C=5 +38.32 [−43.2, +121.5]. P4 cities (7 city-days): C=20 −19.86 [−92.0, +39.5], C=5 +2.68
[−20.2, +21.8]. Selection: of 7 configs, the in-draw best is C=5 in 50% of draws, C=20 in 24% and C=20/X=3 in 17%. Picking
the best after the fact is worth about +$11.2 of optimism on average, which is more than C=5's whole +3.24.
**Main bias (favours the cap):** it keeps every reducing-side fill as it happened; a real bot quoting only the reducing
side at the cap would see other flow and queue position, and the replay cannot add fills, only delete them. C=5 is in effect a 5-lot clip
on a book that filled 20-lots. Also untested: the per-city-day cap in the LESSONS corollary (AUS-10 and LAX-10 each had 2-3
buckets). The drift stop uses the bot's own fill prices, not snapshot mids.

## 6. Matched-pair rate
Pooled, 502 of 1,074 contracts (46.7%) were ever matched: P4-07 434/762, P4-02 68/160, P2-05 0/152. Of 94 buys, 42 saw a
later opposite-side fill in the same market; the median wait was 1.64 h (IQR 0.44-3.53 h). The other 52 never did. The FIFO
contract-weighted median delay to the matching fill was 2.35 h over 251 pairs. The spread is real but small: +1.5c/leg at C=20.
## Read for WEATHER-010
Cap alone, on a fair that is the market's own microprice: about break-even pooled, and negative in P4's own cities at C ≥ 10.
The only positive cap (C=5) is within selection noise and is gone without Dec 10. This does not support pre-registering a
capped copy of the same maker as a money-maker. The cap is a risk control (it reliably lost less), not an edge. This agrees
with MAKER-002's Outcome: a successor needs a fair Kalshi did not set. If WEATHER-010 goes ahead, it should pre-register a
fixed C (not 5 chosen here) and treat this replay as an upper bound.
