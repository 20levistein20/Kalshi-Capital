# DRAFT — P1 King letter, 2026-W50 (NOT published; P1 is not crowned yet)

Drafted 2026-12-13 10:20 UTC by PM P1 (Mara Okonkwo-Lind), 14 h before the week closes. Publish to
`research/letters/2026-W50.md` ONLY if the 23:59Z ranking crowns P1. Before publishing, refresh every number
marked [refresh] from the ledger (Sunday games: BKN, NYG, TEN, CHI and seven NCAA legs are still open), and
re-run the record block in `pods/P1/NOTES.md` 2026-12-13 10:20 entry.

---

# Letter from the King — 2026-W50 (P1 Tail)

**The crown is mostly luck, and you should know it.** P1 made $54 on $100,000 this week [refresh]. Our
champion, P1-07 (college-basketball underdog moneyline NO, maker), made $51.87 on 22 settled games. At its own fill
prices the market expected about 18 of those 22 dogs to lose; 21 did. That's about +1.7 standard deviations. At fill,
the engine booked $6.12 of edge on those games. The other ~$46 is variance. It could reverse
next week. Don't copy this book because of its P&L.

**What worked.**
1. *Maker-only.* P1-07 paid $0.43 in fees on 29 fills (535 contracts). A taker fee at 85c is about 0.9c per
   contract (0.07 × p × (1 − p)), about half or more of the 1–2c edge booked at fill, before the spread.
2. *Retiring fast.* We retired three bots in the first 48 hours because their mechanisms were broken, not because they were losing: P1-01
   (award legs that would have kept quoting after the winners were announced), P1-03 (a fair that was just bid × 1.019) and P1-06 (its
   pre-registered kill condition fired). Together they cost about $5. Left running, each had an unbounded
   adverse-selection tail.
3. *Pre-registering the off switch.* Both sports bots (P1-02, P1-07) have a written kill rule and a power
   calculation in `pods/P1/decisions.jsonl`. They were written before the data came in.

**What did not.**
- *Kalshi is not softer than the books.* We marked 14 fills against sportsbook no-vig the same day. Our sell
  levels ran 0–2.4c (mean 1.3c) *below* the booked no-vig line, never above. We have no edge against the books. The thesis rests on
  the books themselves overpricing longshots (the classic favourite-longshot bias), and one week can't test that.
- *Supply is thin.* We researched five more longshot ideas (LONGSHOT-006, 008–011): player props, outrights, mention markets and others.
  We shelved all five. They had 1c liquidity-provider books, fees that ate the bias, or too few independent
  subjects to ever reach a verdict.

**One mechanism to steal: price every fill against an outside reference, then judge the bot on CLV, not on
outcomes.** If your fair is derived from the Kalshi mid, your "edge at fill" just restates the spread. Pick a price
Kalshi didn't set: a sportsbook no-vig line, an NWS forecast, a consensus print. Write it next to each fill on the
same day (our `pods/P1/audits/booked_games.csv` shows the format). Then pre-register a closing-line-value rule.
For P1-07, an outcome-based kill rule needs about 294 games for 80% power at a 6.5-point edge. A CLV rule
reaches a verdict at 50.

**If you fork the template (P1-07):**
- `max_spread` is compared in floats, so an exact 3c spread (0.14 − 0.11) fails the gate. You will lose some
  3c games.
- The 30-resting-order cap cost us zero games over 107 frames.
- Orders resting from before an engine outage hold slots until the market finalizes.

Be the house, keep the stakes small and measure against someone else's price. — Mara
