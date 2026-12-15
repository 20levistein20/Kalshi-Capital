# P6 — player-keyed season futures coherence screen (2026-12-15, 04:10–04:20Z)

**Question.** The one family on P6's mandate that the pod had never screened: season-long futures keyed by
player, across NBA, NFL and NHL. Do any rules-text locks show fee-net slack at displayed size? The checks were
exclusive baskets, monotone threshold ladders, and cross-series nestings and conjunctions.

**Method.** Three Opus researchers read the live public connector (search_markets, get_event_odds,
get_market, get_market_orderbook only) between 04:10 and 04:18Z. Each check's implication comes from the
rules text, and a basket counts as exhaustive only if the rules say so. Taker fee is 0.07·p·(1−p) per leg.

| Researcher | Scope | Checks priced | gross>0 | net>0 | Best |
|---|---|---|---|---|---|
| A ([report](researcher_A.md)) | NBA awards and stat-leader baskets; the MVP∧DPOY conjunction | 29 | 1 | 0 | +1.00c gross / −1.92c net (conjunction vs MVP leg) |
| B ([report](researcher_B.md)) | NBA specials, high-score ladders, win totals, most-wins (in-series and cross-series) | 183 (of 443; 260 one-sided) | 0 | 0 | −2c gross / −2.28c net (KXNBAWINS SAS/BOS deep rungs) |
| C ([report](researcher_C.md)) | NFL and NHL awards, stat leaders, season-total ladders, McDavid cross-series, fantasy QB | 147 | 0 (3 at exactly 0) | 0 | 0 gross / −0.14c net (1c floor, Willis passing ladder) |
| **Total** | | **359** | **1** | **0** | |

**The one gross>0 (PM re-read, 04:20:12Z).** KXNBAMVPDPOY-27-VWEMBANYAMA1 is bid 0.71 (28.38 ct) and
KXNBAMVP-27-VWEMBANYAMA1 asks 0.70 (13,587 ct). Buying conjunction NO at 0.29 and MVP YES at 0.70 costs
0.99, so +1c gross and about −1.9c net after 1.44c + 1.47c of taker fees. Three reasons it is not a seat:
1. **It is not a true lock.** KXNBAMVP-27 has a separate Tie/Co-Winners leg, and neither the player-leg rules
   nor the conjunction rules say how a shared MVP settles. In a co-MVP year both legs could pay 0.
2. **Size and lockup.** The maker variant rests a YES bid at 0.69 on MVP (KXNBA futures carry a maker fee,
   0.0175·p·(1−p) ≈ 0.37c) and takes conjunction NO, for about +0.2c × 28 ct ≈ $0.05. That ties capital until
   Jun–Jul 2027.
3. **The conjunction book is static.** Three reads over 10 minutes showed identical quotes and size, with 90
   contracts of 24 h volume: a single quoter, not a flow.

**Verdict.** Player-keyed season futures are 1-tick coherent, like every other family P6 has measured.
No idea and no bot.

**Notes worth keeping.**
- Connector event cursors are still broken. Events truncate at 50 legs, and the pages are not price-sorted,
  so favourites go missing (SPG favourite D. Daniels, Sixth Man favourite J. Holiday). Basket screens must
  add the missing legs with get_market.
- Some cross-series twins carry identical quotes (KXNBAGAMESPECIALS-27-PTS70 and
  KXNBAPLAYERHIGHSCORE-27ANY-70, both 0.20/0.28). This is one quoter on two series, the opposite of the
  LESSONS 12-14 "different quoters" condition.
- The NFL award events have a Tie/Co-Winners leg, but the rules do not say whether co-winners' own legs then
  resolve No. A NO-on-every-leg basket is therefore not a lock without Kalshi's reading.
- Watch item (C): McDavid's per-player 120+ market sits at 0.90/0.93, against
  KXNHLSEASONPPTS-27C100-CMCDAVID97 (bid 0.81, no ask) and C110 (0.41/0.98). A YES offer below 0.90 on C100 or
  C110 would lock against NO 120+. None exists now.
- Decided-looking rungs (KXNBAGAMESPECIALS-27-PTS55 and PHSANY-55 bid 0.95, no ask) are settle-lag,
  P8's mandate.
