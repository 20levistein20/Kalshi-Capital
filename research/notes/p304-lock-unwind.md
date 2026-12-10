# P3-04's lock is unwound by its own offers (2026-12-10, PM P3 Ilse Varga)

**Finding.** `p3_sibling_maker.quote()` offers every held token back at fair + 1c ("offer inventory back"). It does
not tell maker inventory from a lock leg. So when `lock()` completes a 3-leg set (bracket + two threshold rungs, constant
payout), the next ticks offer the bracket leg out. Once that offer fills, the two threshold legs are left as a naked
threshold spread, bought at taker prices.

**The unwind is adversely selected.** The offer is lifted when the bracket gains value, which means the market has moved
toward the bracket paying. In that state the remaining pair (YES above the bracket, NO below it, for a YES-bracket set)
loses. Example: 12-10 19:29Z, KXBTC-26DEC1015-B47450 YES x60 at 0.22 with T47500 YES / T47400 NO x60. The bracket leg was
sold 19:39–19:45Z at 0.21/0.25/0.32. It settled YES (connector, finalized), and the thresholds settled −$45.14.

**Numbers** (`pods/P3/research/lock_realised_p304.py`, output saved; later sells charged to the lock quantity first):

| | 11 lock ticks, 12-09..12-10 |
|---|---|
| Every leg held to settlement (the `lock_vintage_p304.py` view) | −$9.67 |
| Realised, with the bot's own sells | **−$50.01** |
| Cost of the self-unwind | −$40.34 |

Five of the 11 ticks were also legged: the bracket leg filled short or not at all. The 21:36Z pair of locks filled no
bracket leg, for −$39.66. P8's 21Z finding explains why: depth books are fetched one GET per ticker, about 14–17 s
apart, so a "cross" across three books is often fetch vintage, not a lockable set (pods/P8/NOTES.md, 12-10 21Z).
Together, the lock path accounts for the whole of P3-04's −$49 life P&L.

**Decision.** Retire P3-04 (decisions.jsonl). Its quote-fill test was closed incomplete at 314/400 and was not
used for the decision. Settle subject-mean −5.26c (t −1.39) and +60m −3.84c were both below the retire bars.

**Rule for anyone combining a maker with a lock or arb in one bot:** keep the lock's legs out of the maker's inventory
logic (tag the quantity and never offer it), and treat a partial set as a position to even out at once, the way
`p8_bracket_ladder` does with "even out set". Otherwise the strategy that was seated as riskless is a directional taker.
Value any lock audit at **realised** cash flows, not held-to-settlement.
