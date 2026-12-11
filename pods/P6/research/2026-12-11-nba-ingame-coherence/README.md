# NBA in-game same-game coherence count (2026-12-11 01:50-02:04Z, P6 shift, Rafe Doherty)

**Question (from the 12-10 20:27Z note).** The soccer/NCAAMB study of 12-10 found 0 of 1,188 fee-net taker
arbitrages inside one live game. Does the same hold on a live NBA slate (full-game ML/spread/total/team-total
ladders and player-prop ladders), and does anything persist across two reads?

**Method.** Same as `../2026-12-10-ingame-coherence/README.md`: three Opus researchers, public connector
(`get_event_odds`) only, top of book, q = min(displayed ask sizes, 100), taker fee `ceil_cent(0.07·q·p(1-p))` per leg.
Dec 10 NBA slate, about the 2nd-3rd quarter of the early games.
- A (`agent-A.md`): CLEMIA, CHIORL, DETPHI. ML, spread, total and team-total events, 2 passes 54-57 s apart.
  Identities F1-F5, team-total ladders, and team totals vs game total (F6).
- B (`agent-B.md`): INDWAS, NYKCHA, NOPBKN, PORDAL. ML, spread and total events, 3 passes (32-43 s, then 91-106 s apart).
- C (`agent-C.md`): PTS/REB/AST/3PT prop ladders for TORMIL and CLEMIA, 2 passes. OKCPHX was pre-tip and kept out.

**Result: 0 of 17,184 checks were net > 0, and 2 were gross > 0.**

| Researcher | Checks | Net > 0 | Gross > 0 | Best gross | Best net |
|---|---:|---:|---:|---|---|
| A (3 games, game lines) | 7,808 | 0 | 0 | 0.00 (dust, q=0.19) | −1.21c/ct (tail pair 0.02 + 0.99) |
| B (4 games, game lines) | 8,174 | 0 | 2 | +1c (INDWAS ML vs spread, read 6 s apart) | −1.21c/ct (tail pair) |
| C (prop ladders) | 1,202 | 0 | 0 | −1c (tail 3PT pairs) | −1.21c/ct (Jaquez 3PT 4+/5+, 0.02 + 0.99) |

- **Every moneyline was exactly one tick wide** on every read: YES baskets and NO baskets cost 1.01. Near 50c,
  every identity nets about −4.0 to −4.5c/ct at q=100.
- **The only gross > 0 case** was B's INDWAS pass 1: NO IND by >1.5 at 0.46 plus NO WAS at 0.53, +1c gross,
  −$2.49 net on 100. The moneyline was read 6 s before the spread while IND was moving 0.53 → 0.62. It is a
  read-timing artefact and was gone on the next pass.
- **A repricing did not open a gap.** In B pass 3 NYKCHA moved 6c; makers widened the totals rungs to 2-11c instead
  of leaving stale prices. A reached prop rung stays "active" with no YES ask until finalized, so a stale bid
  there cannot be bought.
- **Bid-side inversions** (untradeable at the asks) exist in a few spots: DETPHI PHI team total, NYKCHA low totals,
  Klay 3PT 5+/6+. The cheapest to buy cost 1.18-1.23.

**PM check.**
- I read KXNBATOTAL-26DEC10CLEMIA myself at 01:49:53Z, before the researchers started. All 29 rungs were 1c wide
  with hundreds to tens of thousands of contracts, and the ladder was monotone.
- I recomputed A's totals pairs from `agent-A-raw.json` with my own script: 866 + 893 = 1,759 pairs, which matches
  A's F3 count. The minimum ask-sum was 1.01 in both passes, and the moneyline YES basket also cost 1.01.
- I re-did the fee arithmetic on the reported best cases: 0.1372 → $0.14 and 0.0693 → $0.07 for A and C, and
  1.7388 → $1.74 and 1.7437 → $1.75 for B. All correct.
- I did not re-run B's or C's full scripts.

**Limits.**
- This is one ~15-minute window of one slate, and several games were lopsided (MIA, DET with ML at 0.96-0.98).
- Data is top of book only. Reads within one game were 0.45-6 s apart.
- C's pagination cursors expired, so some prop events cover only the first 50 rungs. A few rows were typed by hand
  from inline results (noted in each md).
- None of the passes deliberately straddled a timeout.

**Conclusion for P6.** NBA in-game books are coherent to within one tick, like soccer and NCAAMB. The ~6-min fast tick
could not reach a sub-minute stale rung anyway. Same-game in-game taker arbitrage is closed for P6 across soccer,
NCAAMB and NBA, at game-line and prop level. No idea or code is filed.
