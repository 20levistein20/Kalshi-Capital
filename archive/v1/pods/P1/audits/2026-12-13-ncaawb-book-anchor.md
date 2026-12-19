# P1-07 women's games: is there a sportsbook anchor? (PM, 2026-12-13 21:20Z, shift:P1:2026121321)

**Why.** The book-edge audit (2026-12-13-p1-book-edge.md) covered 15 men's NCAA and NBA fills only. P1-07's
women's games (KXNCAAWBGAME) are most of its risk: 314 of 466 settled contracts (67%), 17 of 18 settled NO wins vs
14.51 expected at fill (z +1.50); men's 9 of 10 vs 8.51 (z +0.44). The women's slice had never been checked against books.

**Method.** Two opus researchers searched for pre-game named-book moneylines for all 13 Dec 13 women's fills
(ESPN game pages and odds page, Dimers, VegasInsider, Covers, Oddsshark, Action Network, Oddspedia, sportbusy,
previews). Output: ncaawb_lines_research_2026-12-13a.csv (6 games) and ...b.csv (7 games). Outcomes were not used.

**Result.**
- A named-book line exists for **1 of 13** games: Colorado St vs Arizona St, BetMGM +700/−1111 (Dimers, updated
  20:54Z, i.e. 3h11m AFTER our 17:43Z fill). No-vig dog = 0.125/(0.125+0.91742) = 0.1199 (PM re-fetched the page at
  21:16Z and re-did the math). We sold CSU at 0.10: **2.0c under the book**, the same direction as men's/NBA (−1.27c).
  n = 1 and post-fill: no evidence either way.
- 12 of 13 have no line found. ESPN game pages show no DraftKings odds block for NORF, VALP, RAD, HP, LIB, UNH, SLU;
  UNO's opponent (West Florida) is Division II. Missing lines on the pages we could open is not proof that no book
  posted a line, but the pattern (ESPN shows DK odds whenever DK lists a game) says most of these games are unbooked.

**What it means.**
1. The "we sell the dog ~1.3c under the books, so the edge rests on books being overpriced too" finding covers the
   men's/NBA third of P1-07 only. For two-thirds of its contracts there is **no external price** to check against.
   Fair there is the bot's own band model; the only evidence is Kalshi's own calibration (dog_band_calib) and the
   realised record.
2. That cuts both ways and is not a reason to act: an unbooked market has no sharp anchor, so the longshot bias may
   be larger there; it also has no information check, so a bad band costs more before we can see it.
3. The King letter (if P1 is crowned) must say the book check covers men's/NBA fills only.

**Decision.** Keep P1-07, no change (any mutant is gate-blocked until ops/requests/P1-admit-lineage-duplicates.md
lands). Pre-registered monitor: report the women's and men's records separately each Monday; at ≥ 40 settled women's
games, z < 0 on the women's slice → propose a series-drop mutant (KXNCAAWBGAME out), one change.
Also: researcher B saw a final of UIC 64, Loyola Chicago 67 (our dog LCHI, 4 contracts @ .81, about −$3.24) — check at settlement.
