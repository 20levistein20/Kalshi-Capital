# Committee memo: p5_fed_identity (MACRO-001, "Fed ladder-decision identity")

Gate: SHIP, hash 8f05f13f285da999, clock fast. Smoke: 0 fills in all three worlds ("never traded"). Replay: 0 fills, and no replay episode is a Fed market. Live check (public API, 2026-12-01 23:21Z): KXFED-26DEC T4.25 at 5/6c, T4.00 at 98/99c; KXFEDDECISION-26DEC H26 at 5/6c, H25 at 93/94c, H0 at 1/2c, C25/C26 at a 1c ask with no bid. The identities hold to the cent. Closes 18:55Z/18:59Z Dec 9, which is inside 14 days.

## Bull

- **The code is correct.** It infers U from the books and does not hard-code it. On today's quotes the bot gets U = 4.00 with a worst fit of 0.5c, and every other candidate misses by more than 90c (p5_fed_identity.py:161-189).
- **The mapping is right.** T4.50 is correctly treated as straddled by H26, so it is never traded (:144-153).
- **Each variant pays its stated constant** (:214-215).
- **`fair` is P(YES)** for every leg, including the NO legs (:254-263).
- **Sizing respects the fill rule.** Legs are sized to half the displayed size (:238), and uneven fills are flattened on the next tick (:267-288).
- **The trade is close to riskless.** A basket has no view on the Fed. It is entered once at a locked edge, so the KA-014 lesson does not apply.
- **What would have to be true:** after a data print (jobs on Dec 4) or a Fed headline, the thinner ladder (226k OI on T4.25 against 6.2M on H26) lags the decision book by at least about 1.7c. That is roughly 0.7c of taker fees plus the 1c `min_net` (:42).
- **How fast the ledger shows it:** within one fast tick of the violation. Each basket settles on Dec 9, so a basket paying anything other than its constant would be visible by Dec 10.

## Bear

- **The mechanism is unobserved.** Neither the seed snapshot nor today's snapshot shows a violation, and makers already arbitrage these two books to the cent.
- **The sub-2c filter blocks most baskets.** `min_px` 0.02 / `max_px` 0.98 (:45-46, :232) rule out every 1c C25/C26 leg and the 99c T4.00 YES. Only the two-leg T4.25 vs H26 pair and the T4.00-NO + H25 + H26 basket remain.
- **Capacity is trivial.** As a Rookie the bot caps each market at 0.5% of $5,000, which is $25 (:220). That allows about 26 contracts on the 95c NO leg, so a 1c basket earns about $0.26, and six baskets at most earn about $1.50.
- **The gate does not credit the hedge.** KXFED and KXFEDDECISION are one subject (R:FOMC-26DEC), but they are different series, so `fund/subjects.py:206-207` falls through to "independent" (:223-228). A riskless basket is charged its full cost against the pod's shared $1,500 FOMC room. It competes with ladder_band_maker's KXFED quotes for that room.
- **The idle rule will almost certainly retire it.** The bot is a taker with no resting quote. With no violation by about Dec 6 it is retired. Even with fills, it holds nothing after Dec 9, and the January meeting re-enters the 14-day window (:40) only around Jan 13.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the code is correct and nearly riskless, but it is a measurement sleeve that is likely to retire idle within a week or two unless a post-print violation appears.
