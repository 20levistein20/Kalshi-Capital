# Committee memo: p8_bracket_ladder (STRUCTARB-002 cross-event mapping, Bracket vs threshold lock)

Gate: SHIP, hash 960781dccef13371 (matches), clock fast. Smoke 84/93/72 taker fills, fees $105 / $88 / $81, P&L -106.20 / +5.59 / -74.72. Averaging-down rejects 3/18/3 on U:BTC. Churn: fast -63.23 vs slow -103.61. My rerun of seed 11: 84 fills, all lock-no-bracket, building 10,137 contracts across 21 positions, with $1,303 of $5,000 cash left. Settled sets so far: +$19.

## Bull
The cross-event identity is exact: bracket = above(a') − above(b') at the same instant.
- Strikes are matched on strike fields within 1.1c (:117-126), and the legs must come from different events (:123).
- Both locks pay at least 1 or at least 2 (:128-146), with each leg's `fair` its own P(YES).
- Few participants watch both books, and the bracket books are the thin ones.
- Fees are computed at the real size (:107), and a trimmed set is evened out on the next tick (:162-174).

This is STRUCTARB-002's ladder-vs-bucket mapping, which sits in P8's mandate.

What would have to be true: brackets drift from the threshold difference by more than three taker fees (about 4.5c at 30-50c prices) at least 5 times in 21 days. Hourly crypto events show the result within the hour.

## Bear
1. **Prefix match (must-fix).** startswith (:45, :68) makes "KXBTC" also match KXBTC15M, KXBTCMAXMON, KXBTCMAXY and KXBTCY, and makes "KXINX" match KXINXMAXY, KXINXY and KXINXPOS. All of these appear in the 03:13Z snapshot with `und` set and numeric strikes. Path-dependent "max" markets are not terminal thresholds. Today they stay out of a shared subject only because their close times differ by seconds.
2. **Paper re-take (must-fix).** :102 lets the same set key be taken on every tick. Paper liquidity is never depleted, so seed 11 re-took one lock until 74% of cash was tied up. That capacity is phantom.
3. **Mid-set rejects.** The no-averaging-down rule works per subject (fund/sizing.py:83-95). In a hedged set, one leg always marks 10c down when spot moves, so later legs get rejected (smoke: 3/18/3 rejects). The set sits naked until the next tick's even_out sells at the bid.
4. **Fees and cost.** Three taker fees come to about 4.5c per set at mid prices. The idea's live snapshot showed the books 3c apart before fees. A lock-no-bracket set ties up about $2 to earn 1c or more.
5. **Overlap.** The same lock runs in p3_sibling_maker (:192-216) and p2_bracket_anchor, all on P3's U:BTC@close subjects.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — the identity is legitimate and P8's, but it rarely clears three fees; after two small must-fixes: replace the prefix with exact series pairs at :45 and :68 (KXBTC↔KXBTCD, KXETH↔KXETHD, KXINX↔KXINXU, KXNASDAQ100↔KXNASDAQ100U) and skip a set key that is still held at :102.
