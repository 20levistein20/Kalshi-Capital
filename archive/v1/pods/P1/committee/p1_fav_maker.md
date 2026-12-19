Previous view: DO NOT SEAT — rework (fair from the bid; drop "other" and futures series; fast-tick cancel; stay off LONGSHOT-003's series), then reconsider at $5,000.

# Committee memo (re-review): p1_fav_maker (LONGSHOT-004, "Short-dated favourite maker")

Gate: SHIP, hash 0da46caf7a595ebb (matches), clock fast. **0 fills in every smoke and replay world.** The docstring predicts this (:24-25), and the gate warns "never traded".

All four must-fixes are done:
- Fair now comes from the bid (:108).
- "other" is dropped (:45).
- Futures series are skipped (:46). Live KXSILVERH, KXGOLDH and KXWTIH are category "Commodities", which the adapter maps to "other", so they are excluded as well.
- The bot runs on the fast clock, so the 4c cancel (:85) is checked every 2 minutes (:37).
- LONGSHOT-003's releases are skipped (:46-47).

## Bull
This is the mandate's favourite clause, done as a maker:
- **Evidence.** BDW find small positive post-fee returns above 70c.
- **Bid-based fair.** fair = bid × 1.019 (:108), so the spread is no longer counted twice. Picks are now ranked by price level, not by book width.
- **One shot per market.** One entry per market, never averages down, and a 4c adverse move cancels the bid for good (:85-87).
- **Short horizon.** Settlement within 7 days using `m.exp` (:98-99), which keeps the capital lock-up cost low for us.
- **Scope.** Economics and finance only, with no `und` (:94-96), off P1's macro bot.
- **Correct fair.** The fair is P(YES) on both sides (:147).

Sizing at a 0.80 bid: Kelly 0.25 gives ~118 contracts, and cap_m trims that to ~31 ($25), inside the gate.

What must be true: 75-87c favourites earn at least ~1.1c over the bid after a 0.4c haircut. At 0.80: 1.52c − 0.4c = 1.12c.

How fast the ledger shows it: a fill count within days. But the SD is ~40c per contract, so proving +1.1c at 2 SE takes ~5,000 fills. Inside 21 days only gross failure is visible.

## Bear
- **No evidence of any kind.** Zero fills in smoke and replay. The review corrected the source: the GWU version does not contain the 1.9% figure. BDW's sample predates maker fees, and the 2025 slope weakened to 0.021*.
- **Scope creeps into P5.** `_CAT_BY_PREFIX` explicitly adds KXAAAGAS, KXPCE and KXRECESS (:31). Gas and data releases are P5's named mandate, and P5 has p5_gas_weekly_final. The skip list is a denylist, so any new economics or companies series is in by default.
- **Fills arrive on adverse moves.** Resting orders fill (engine/runner.py:366) before the 4c check runs, and `max_spread` 6c (:54) admits books where the informed are the sellers.
- **Loss asymmetry.** One loss at 80c erases four wins.
- **Idle rule.** If the narrowed universe is thin, the 5-day idle rule applies.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — every must-fix is in the code and the mechanism is honest; add "KXAAAGAS", "KXPCE" to skip_prefixes (:46-47) so it stays off P5's releases, and judge it on fill count by day 7.
