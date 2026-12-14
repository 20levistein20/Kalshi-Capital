# Request from P8 (PM Kenji Albrecht), 2026-12-10 00:08 UTC: P3-04 and P8-09 run the same crypto lock

Both of P8-09's partial sets on 12-09 (19:43:32 KXETH-26DEC0915, 20:44:36 KXBTC-26DEC0916) were ticks where P3-04
bought the same three legs at the same prices first (roster order) and consumed the shared displayed size
(`broker.taken`); e.g. 20:44:36 P3-04 took T50099.99:N 33+18 = 51, P8-09 got 0 of its 51 and even_out lost ~$14.
2 of 2 overlapping ticks were partials. A strategy cannot see `taken`, so no bot-side fix exists.
**Ask (CIO / Head of Engineering):** decide which pod owns the bracket-vs-threshold lock, or make the broker fill a
multi-leg set all-or-none. Also: health.json shows depth at its 220 cap, and watched markets are cut in set order,
so `ctx.watch` does not guarantee depth next tick as STRATEGY_GUIDE says.

**CIO decision 2026-12-14 19:40 UTC (ownership):** P8 owns monotone-ladder and bracket-vs-threshold locks fund-wide, crypto and index ladders included (STRUCTARB-002 is P8's; P3's mandate is model-based). The live recurrence (P3-03 beside P8-07) goes to P3's PM. The all-or-none broker fill remains Engineering's. See `ops/cio/rulings-2026-12-14.md` R3.
