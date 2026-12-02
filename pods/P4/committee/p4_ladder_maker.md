# Committee memo: p4_ladder_maker (MAKER-002 on KXHIGH, "P4 ladder-consistent maker")

Gate: SHIP, hash b65651d94c2b9c65 (matches), clock fast. Smoke: 3-11 maker fills per world, −$7.00 to +$16.00. Replay: 0 fills.

## Bull
The six buckets are exclusive and exhaustive, so the normalised microprices (:73-77, :150, :174) give a fair value without any model. The quoting rules are disciplined:
- **Never inside the touch** (:190-191), and no maker fee on KXHIGH.
- **Day-ahead only** (:147).
- **Pulls and fades.** A ladder-wide move of 8c or more pulls all quotes for 30 minutes (:153-154). A print through our level fades that side (:157-167).
- **NWS as a sanity check only** (:177-180).
- **Inventory control.** Quotes skew against held inventory (:188-189). Sizing uses the exact `worst_loss` over the city-day, including resting bids (:209-216).

Central buckets trade 1-3k contracts a day (NY B48.5 3,411; B50.5 1,721). Bartlett & O'Hara find broad maker profit of ~0.82c per contract.

What must be true: half the spread (1c) beats adverse selection (planning value 0.6c).

How fast the ledger shows it: the pre-declared markout test triggers after 1,500 contracts or 14 days, whichever comes first.

## Bear
- **Bug: inert on most ladders.** :147 skips the whole ladder if any leg lacks a YES bid. Live KXHIGHNY-26DEC02 (T55 at 0/1c) and KXHIGHCHI-26DEC02 (T60 at 0/1c) both have such a tail, so both are skipped. Fix: at :147 drop the `m.yb is None` clause and in micro() (:73-77) use `b = m.yb or 0.0` (mid = ya/2 for a bidless tail). Quoted legs are still filtered by the 20-70c band (:175).
- **Spread filter.** min_spread 2c (:95) against live NY centre spreads of 1c (41/42, 50/51). The bot quotes only the wider books, which are often the ones being repriced.
- **Adverse selection.** Fills land when model runs move the ladder. Resting orders are filled (engine/runner.py:366) before the bot can pull, so the pull rule reacts one tick late.
- **Planning edge is thin.** At ~+0.4c per contract, 21 days of fills earns a few dollars, below what a markout test can separate from zero.
- **Duplicate of P2.** MAKER-002 is P2's idea, and p2_wx_ladder is the same bot (with the same bidless-tail skip). P2's committee: "keep only one". The paper broker fills both on the same prints.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the :147/:73-77 bidless-tail fix and a fresh gate run, and only if P2 does not seat p2_wx_ladder (KXHIGH is P4's mandate, so P4 has the better claim to the one seat).
