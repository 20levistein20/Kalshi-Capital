# Committee memo: p2_wx_ladder (MAKER-002, City-day ladder maker)

Gate: SHIP, hash d2f38cf27ee84197 (matches), clock fast. Smoke 1/7/2 fills, P&L -0.20 / -3.40 / -7.80. Replay 0 fills (the PMB KXHIGHNY episode has strike=null, so line 148 skips it).

## Bull
KXHIGH* is maker-free on Kalshi's live GET /series (all 54 KXHIGH* series are `quadratic`). The buckets of a city-day are exhaustive and mutually exclusive, so the normalised microprice is a fair with no model, as the lessons prefer. Central buckets currently show 2-4c spreads: CHI 47/49, DEN 27/31, AUS 55/59, PHIL 60/64. The counterparty is the forecast-driven weather taker, the population Prediction Arena shows losing 16-31%. Risk is small and exact. A city-day is one subject, sized with worst_loss and mutually-exclusive enumeration. The cap is $75 per city at $5k equity. Positions settle the next day (exp is about 20:00Z on D+1), well inside 14 days.

What would have to be true: the 60-minute markout against the normalised mid stays above -0.25c. With the fixes below, the 23:08Z snapshot yields about 8 two-sided quotes across 6 cities. About 1,500 contracts (the kill test) would take 1-2 weeks.

## Bear
1. As written, it almost never quotes. Line 145 drops the whole ladder if any bucket lacks a YES bid or ask. Far tails usually have no bid (KXHIGHNY-26DEC02-T55: no bid, 1c ask). At 23:08Z this skipped 7 of 8 next-day ladders; only DEN was quoted.
2. The window runs into the observation day. obs_start_local_h=6 (line 85, cutoff at line 159) keeps quotes up from 00:00 to 06:00 local. The CLI day starts at local midnight, so the running maximum is already observed during those hours. In winter the high is often set around midnight, ahead of a front. P4's twin pulls at midnight.
3. The prefix is too broad. "KXHIGH" (lines 75 and 138) also matches KXHIGHINFLATION, KXHIGHMOVDJT and KXHIGHNY0. It also matches partial KXHIGHT* ladders, which are not priority series, so the vol24/spread filter drops their tails. The sum_ok band (0.85-1.25) still lets a 4-of-6 ladder through, which biases f_k upward.
4. It duplicates p4_ladder_maker (same idea, same markets, same rules). The paper broker consumes prints per account (engine/broker.py:322-367), so both bots fill on the same print and fund P&L is overstated. P1's p1_wx_tail_no holds NO on the same subjects.
5. In all three smoke worlds, a positive edge at fill (1.0-1.5c) ended in negative P&L.

Must-fix (small): at line 145, drop `m.yb is None or m.ya is None` and require `len(ms) >= 6`. At lines 110-116, use `(m.yb or 0) + (m.ya if not None else 1)` for one-sided buckets. At line 172, skip a bucket if its own yb or ya is None. At line 138, add `and m.cat == "weather"`. At line 85, set obs_start_local_h to 0. Re-run the gate.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — only after the line 145/110-116/138/85 fixes and a fresh gate run; if P4 seats p4_ladder_maker on the same ladders, keep only one of them.
