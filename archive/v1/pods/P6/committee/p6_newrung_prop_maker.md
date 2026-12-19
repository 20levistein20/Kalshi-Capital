# Committee memo: p6_newrung_prop_maker (NEWLIST-001 on player ladders), 2026-12-01

Gate: SHIP, hash 6a0dfdd18f084e3f matches. No warnings. Smoke: 71/43/68 maker fills, P&L -22.06/+7.80/+12.72, edge at fill 2.2-3.3c. Churn: fast +27.28 vs slow +16.32. Replay: 0 fills.

## Bull

Fair for each rung comes only from the same player's other rungs. A leave-one-out probit fit (lines 32-44, 112-131) is weighted to the tighter books, rejected if any sibling misses by more than 6c, and clipped to the monotone band. The ladder is one player in one stat series. Quotes go one tick inside the market maker only where the price is at least 1c (after maker fees) better than fair. The NO bid's fair is P(YES) (line 199).

Guards:
- a sibling jumping 5c pauses the ladder for 30 minutes
- at most $100 per player subject, 8 rungs and 10 contracts
- no adding after a 10c adverse move
- pre-game only, and early (lines 84-90)

Live, the targeted rungs exist. On TOR@HOU, Poeltl 5+ is 0.83/0.88 with zero volume, and Poeltl 15+ is 0.17/0.20 with 9.56 lifetime volume.

What has to be true: takers on a new or never-traded rung must be uninformed and pay the market maker's width, while the siblings pin the value within 1-2c.

How fast the ledger shows it: the kill is 60 fills or 30 days, judged on markout (mid 24 h later, or settlement). Props settle the same night, so each fill's settlement P&L shows within a day.

## Bear

**The smoke edge is built in.** The simulator's prop truth is exactly probit-linear in the line (engine/sim.py:191, normal with sd 25), which is the very curve this bot fits. Its prints are on random sides (engine/sim.py:262), so there is no adverse selection. Positive smoke and churn P&L is therefore not evidence.

**Live props are not quoted at a fixed wide width.** On TOR@HOU, 48 of 50 rungs were 1-2c wide, with 700-9,000 contracts of market-maker size. Only 2 rungs (both Poeltl) were at least 3c wide. Capacity is a handful of fills per week, so the bot is likely to trip "fewer than 20 maker fills in 30 days".

**The early stop is harsher than its comment says.** Line 69 says `exp_after_start_h` is used "only when close - 48 h is unknown", but lines 87-89 take `min(exp - 7 h, close - 48 h)`. With tonight's `exp` of 04:30Z, that gives 21:30Z, so quoting stops at 21:00Z, 4.5 h before the 01:30Z tip. That is safe but discards most pre-game flow. **Optional fix:** at line 89 use `est = m.close - 48 * 3600.0` when close - exp ≥ 86,400.

**Adverse selection.** Who lifts a never-traded rung pre-game? Often someone with lineup news (a rest day). DNP settles at a fair price, which softens this.

**Minor issues:**
- `net_cap` lets net inventory reach 29, not 20 (line 182).
- A parametric fit is close to having a view, though band clipping keeps it inside the mandate.

**Overlap.** p8_newlist_maker quotes KXNBAPTS under the same NEWLIST-001 idea.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — no must-fix bug and a fast settlement readout, but the live mechanism appears on only a few rungs a night and the smoke edge is synthetic, so expect the fill-count kill to decide it.
