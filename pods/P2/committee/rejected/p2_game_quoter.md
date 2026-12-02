# Committee memo: p2_game_quoter (MAKER-001, Pregame moneyline quoter)

Gate: SHIP, hash dff4102bb4df91ba (matches file), clock fast. Smoke 14/19/16 maker fills, P&L +26.52 / +3.76 / -6.65. Replay: 0 fills in all 4 episodes.

## Bull
MAKER-001 is the cleanest maker mechanism in the pod. The two team markets of one game are complements, so the fair needs no model. Quotes are post-only, no tighter than fair -/+1c, pre-game only. The cutoff is conservative and correct against live data: 16:00 UTC on the ticker date, or exp - 4h, whichever is earlier. For NYK-MIL, exp is 04:00Z and tip is about 01:00Z, so quoting stops at 11:00 ET. There is a per-game inventory cap, a skew, a fade, and a pull after two same-side fills or a 3c move. `fair` is passed as P(YES) on both the YES and NO buys (lines 196-207). The fee gate at line 120 is the safeguard the idea asked for.

For this to pay, Kalshi would have to charge no maker fee on at least one of the four series. Retail flow would then pay about a 2c spread, and our 2-minute fade/pull would have to hold the 30-minute markout above -0.25c. With 25 contracts per side across about 5 games, the ledger would show the markout within 3-5 days, after about 500 filled contracts.

## Bear
The mechanism is missing in the live market. Kalshi's own GET /series metadata (data/cache/kalshi_series.json) gives fee_type `quadratic_with_maker_fees` for KXNBAGAME, KXNHLGAME, KXNCAAMBGAME and KXNFLGAME. The adapter turns that into fee[2]=1 (engine/adapters/kalshi.py:106). Line 120 then skips every market. In the 23:08Z snapshot, all 259 game markets had fee[2]=1, and a one-tick run on that snapshot produced 0 orders. The idea's premise (NBA/NHL/NCAAMB absent from the July PDF) is contradicted by the exchange's live series metadata. The OddsShopper conflict that the idea flagged has resolved against it.

The bot will idle, and the idle rule (no fills and nothing open for 5 days) retires it. The smoke fills are synthetic. They came from the simulator's KXNFLGAME, which it marks maker-free (engine/sim.py:277) and which lists only one team market per game (engine/sim.py:136-137). There, line 135 falls back to the market's own microprice and the complement anchor never runs. The replay NFL episode carries fee[2]=1, which explains its 0 fills.

Setting allow_maker_fee=True would not fix it. At 74c the maker fee is 0.36c per contract against a planned net edge of +0.5c, and min_net=0.4c would block most quotes. That would also be a different strategy, outside the mandate ("series without maker fees").

Committee view: DO NOT SEAT — every series it quotes charges maker fees according to Kalshi's live GET /series, so the zero-fee mechanism is absent and the bot can only sit idle until the 5-day idle rule retires it.
