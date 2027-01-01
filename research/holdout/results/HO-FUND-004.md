# Hold-out look HO-FUND-004 (FUND, backtest)

Run 2027-01-01T15:56:56Z at commit 11670a41e9; registration spec e8d13480717f7164; look 5 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: REJECTED: -0.02 a close day over 41 hold-out close days.**

The tool's own line on this partition: LOSES on Kalshi's history: -0.76 over 41 close days (mean -0.02 a day).

Hypothesis as registered: The seated P3-03 file (natgas last-hour shoulder NO, slow clock, its own edge and cap rules, default params) makes money on Kalshi's hourly closing quotes of KXNATGASD in months it was not written on. This is the bot, not the cell: HO-FUND-001 asks whether the price is wrong, this asks whether the file's rules collect it.

In sample, as registered: scripts/holdout.py check, hold-out excluded, 2026-12-31: quotes-only evidence: t 3.98 on 41 close days (39 won, 2 lost, net +60.17 at 20 contracts ASSUMED displayed a side, mean +1.47 a close day, worst -8.69, 48 fills, fees 5.13).

Before the look (in sample and close-day counts only): power: CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN. In sample the spec bet on 41 of 72 close days of its series; the hold-out holds 81 such days, so about 46 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 4.2, clears 3.02 about 88 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 2.1, about 18 in 100. At the in-sample rate the bar needs about 24 close days with a bet.

If it fails, as registered: REJECTED or NOT CONFIRMED: P3-03 stays a capped Rookie measurement and is not sized up on its candle record; if HO-FUND-001 is CONFIRMED and this is not, the file's filters (edge_min, the one-rung cap) are what to change, as ONE mutant through admit.py. CONFIRMED: the PM may raise the allocation to what the displayed size on recorded books supports; the fast-clock mutant P3-04 is judged on its own 5-event test, not on this.

---
Natgas last-hour shoulder NO (P3) file strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py sha256 c129809e658a5afb070d29991a821825609152e90bf4c5394c0c1f921b83e838
history replay, perps off, 20 contracts ASSUMED displayed a side: 3025 steps, pnl -0.76, fills 48, fees 5.06, errors 0
Kalshi history 2026-03-28 01:00Z to 2026-08-20 21:00Z: 3024 hourly frames, 5145 rungs on 81 events (series KXNATGASD)
ASSUMED: 20 contracts displayed on each quoted side of every hourly CLOSING quote (candles carry no size); taker fills only (no prints: a resting order never fills); no ext feeds; 0 crossed quotes given no size; 0 rungs without a result
perps: none in this replay (--no-perps): a bot that prices from a perp or a ref cannot trade
bets by event (nested rungs of one close are one bet): 41 (34 won, 7 lost), net -0.76, mean -0.02, worst -16.81, best 5.46, t -0.03
bets by close day (ladders closing the same day move together): 41 (34 won, 7 lost), net -0.76, mean -0.02, worst -16.81, best 5.46, t -0.03
  KXNATGASD: 41 (34 won, 7 lost), net -0.76, mean -0.02, worst -16.81, best 5.46, t -0.03
fills on a quote of an hour in which the rung did not trade: 0 of 48
verdict: LOSES on Kalshi's history: -0.76 over 41 close days (mean -0.02 a day)
longest stretch without a fill 23.79 days (idle rule off in this replay)
ranking rules off in this replay (the weekly cull of a desk's worst bot and the death of the bottom desk: a one-bot sandbox is always last, so they would just stop it at its first losing weeks). Live, 'weekly-cull' would have fired first on 2026-08-03 00:00Z if this bot was the worst on its desk or its desk the worst in the fund (worst bot in P3: P&L -0.88, Sharpe -0.05); 4 such weekly passes in all
