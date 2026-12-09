# Committee memo: p1_dog_ml_no (LONGSHOT-005, "Pre-game underdog moneyline NO")

Gate: SHIP, hash 128dd69e916e5aa8 (matches), clock fast. Smoke, replay and churn: 0 fills, because those worlds have no KXNBAGAME/KXNFLGAME; warning "never traded". Live reads were made through the public Kalshi connector, 2026-12-09 01:37-01:41Z.

## Bull
- **A maker on the side takers overpay.**
  - M&V: the biggest-underdog moneyline decile returned −22.6%, against −1.5% for favourites, with no slope on spreads.
  - Becker: the sports maker-taker gap is 2.23pp.
  - The bot only joins the NO-bid queue at 1 − YES ask (:118), so its counterparty is a YES lifter.
- **The start estimate fails safe; checked live.** start = min(exp − length, close − 48 h) (:65-72).
  - NBA: KXNBAGAME-26DEC13BOSBKN (close 12-15 20:00Z, exp 12-13 23:00Z) and -26DEC10DETPHI (close 12-13 00:00Z, exp 12-11 03:00Z) agree both ways.
  - NFL: exp is start + 3 h (KXNFLGAME-26DEC20DALLAR: close 12-22 21:25Z, exp 12-21 00:25Z). So exp − 4 h is 1 h early, and the window and the pull both come early: the safe direction.
  - A market with no exp is never quoted.
- **Careful code.**
  - Exact series, at most 2 legs, asks summing to 0.98-1.08 (:98-105), spread ≤3c (:113).
  - A 45-min pull (:111) and a 2c freeze (:86-89).
  - Never adds after a fill (:90-98).
  - Fee charged on the actual size (:149); `fair` is P(YES) (:119, :151).
- **No overlap.**
  - P8's p8_mx_overround_maker quotes only ≥30 h before exp (:42, :105) and cancels when an event leaves its window (:71-74). This bot starts ≤26 h before the start, ≤29 h before exp in the NBA.
  - P6's moneyline bots are takers on locks.
- **Fees are real.** The engine's series cache lists both series as "quadratic_with_maker_fees", and `ctx.fee` charges them.
- **Bounded and fast.**
  - ≤0.5% of equity per game (:135-137).
  - Settles hours after the game.
  - Near-daily NBA quotes avert idling.

What would have to be true: 9-25c underdogs settle YES at least ~1c less often than their ask. How fast: 60 games is about 4-6 weeks.

## Bear
1. **The edge is a planning number.**
   - fair = 0.9 × ask (:119), and 1c of the 1.8c edge is just the half-spread.
   - The fund keeps sports out of its other longshot bots for lack of BDW evidence (p1_bucket_tail_no :14, :40; p1_fav_maker :18).
   - M&V's sample is 2005-2013 sportsbooks, whose bettors made no profit after the vig. Kalshi's game books are professionally made.
2. **Fills are adverse on deep books.**
   - A joined order fills only after prints consume the queue ahead (counted at 50%), or on prints through it, which means the dog being bid up.
   - KXNFLGAME-26DEC13INDPHI: IND ask 66,096 at 0.43.
   - The freeze (:86-89) acts the tick after such a fill, and injury/rest news lands inside the 26 h window.
3. **No eligible game today.** I read 7 games and none qualifies:
   - DET 39/41, DEN 44/46, CHA 28/30, CLE 42/43 (Dec 10).
   - IND 42/43 and DAL 27/29 (NFL).
   - BKN 18/23 is 5c wide and fails :113.
   - My searches found no Dec 9 NBA game; it is NBA Cup knockout week.
4. **Payoff.** A 30-lot at 0.82 makes +$5.32 or loses −$24.68, so one upset erases ~4.6 wins. The z-test needs ≥200 fills over ≥60 games.
5. **A reduced seat never trades.** Rookies trade on half the allocation (fund/risk.py ROOKIE_ALLOC_MULT 0.5). At a $5,000 seat the game cap is 0.5% × $2,500 = $12.50, at most 16 contracts, which is below min_qty 20 (:60, :147). No order means idle retirement in 5 days.
6. **ttl 4 (:62, :151)** lets a "kept" quote (:124-133) lapse every 2 h, back of the queue.

Must-fix bugs: none in the code. Allocation constraint: standard seat only (Bear 5).

Committee view: SEAT — careful, capped, fast-settling code testing a plausible but unmeasured premium; it must take the standard $10,000 because a reduced seat cannot reach min_qty, and the pre-declared z-test, −3% stop and 15-game park rule (PM-enforced) decide its fate.
