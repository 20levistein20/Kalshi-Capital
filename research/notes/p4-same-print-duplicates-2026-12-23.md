# P4: same-print duplicate AAA contracts: lock arbitrage and cross-event bounds (Quant P4, 2026-12-23, measurement)

Paper only. Read-only on `data/`, `engine/` (imported `engine.fees.kalshi_fee` only). Scripts and raw outputs:
`research/notes/p4-same-print-duplicates-2026-12-23/` (`scan_locks.py` does everything in section A/C; `selftest_scan.py` plants
one lock of every class and asserts it is found, "selftest OK"). Data: all **174 frames** in `data/snaps/` (12-19 23:36 to 12-23 16:14 UTC), top of book only
(`yb ya ybs yas`; the snaps drop `vol24=0` rungs, so rungs that never traded are invisible). Fee: taker `ceil_to_cent(0.07*C*P*(1-P))` per leg, series multiplier 1.0
(`m.fee = ['k', 1.0, 0]`; gas M has the maker flag, irrelevant for takers). Depth: sizes are the displayed top level; the engine fills at most 50% of a level, so I report both.

## Numbers first

| item | result |
|---|---|
| Frames scanned / pair evaluations | 174 frames; 2,320 same-print identical-strike, 9,278 same-print bracket (a<=b), 38,168 within-event, 6,936 path-dominance (every ordered containment, YES and NO legs) |
| Same-print identical-strike pairs listed | diesel **MON-31 vs YE-31**: 566 pair-frames in all 174 frames (4.60, 4.80, 5.00, 5.20, 5.40, 5.60, 6.20; 476 two-sided both). Gas D-21 vs W-21: 152 pair-frames in 31 frames (3.30, 3.32, 3.33, 3.34, 3.35, 3.38; 23 two-sided both). Diesel D-21 vs W-21: 59 pair-frames in 31 frames (T5.02, T5.04; 28 two-sided both). |
| Gross locks (ask_A + ask_B-complement < $1) | MON/YE: **46** pair-frames (45 frames), all 12-21 08:59 to 12-22 21:22, gross 1c or 2c, none since. Gas D/W: **0**. Diesel D/W: **0**. Same-print bracket (a<b): **0**. Within-event monotonic (all series incl. states): **0**. Path dominance (M vs MAXM/MINM/MAX/MIN, MON vs MINY): 11 rows in 8 frames, gross 1-4c, all on tie-risk contracts (below). |
| Net-positive after both taker fees | 22 rows in 21 frames: 19 MON/YE rows (**4 distinct quote states**, all T4.80) plus 3 path-dominance rows (2 states). Deployable cost at the top level $41 / $174 / $990 / $1,567; **net $0.05 / $0.73 / $2.72 / $0.45 per frame** (50% fill cap: $0.02 / $0.36 / $1.35 / $0.22). Best net per contract 1.05c; best single-frame net **$2.72**; sum of all net-positive frames $9.57; one frame per state **$4.47** (MON/YE only: $3.95). 23 of 42 non-dust gross locks were fee-negative (1c gross at mid-priced legs). 4 locks were dust (<1 contract). |
| Net-positive now / since 12-22 12:38 | **none** (27 h). Live check 16:30Z (connector `get_market_orderbook`): MON/YE T4.80 YE ask 0.95 + MON NO ask 0.05 = 1.00 (touching); T5.00 sums 1.01 / 1.02. |
| Touching (cost exactly $1.00) | 424 identical-strike, 112 bracket, 40 within-event, 24 path evaluations; within 1c short of a lock: 900 / 1,504 / 3,606 / 784 |
| State daily-change buckets (KXAAAGASCD*, 45 states) | 4,264 state-event-frames with all 5 buckets; 11 gross-positive (1-4c, 1-10 lots), **0 net-positive** (best net -$0.03) |
| Newest frame (12-23 16:14), all 20 P4 events | **0** within-event monotonic violations; best gap per event -1c (MAXM, MAXNY, diesel W-28) to -4c; a lock needs > 0 |
| D-ladder floor tails (strike far above the print: buy NO at 0.99) | 97 rung-frames, 8 event-days: **22 losers** (all gas D-21 3.34, gas D-22 3.35, diesel D-22 5.015), net -$35k at the 50% cap; all tails in the last hour: 7 rung-frames, 0 losers, +0.93c/ct. |
| D-ladder ceiling tails (strike far below the print: buy YES at 0.99) | 66 rung-frames, 7 event-days, 0 losers, +0.89c/ct after fee, 99c at risk per 1c won |

## 1. Which events share a print (rules text, connector `get_market`, `data/meta/rules.json`)

All rules read "strictly greater than / above $X on <date> according to AAA" (gas) or "Diesel Price on <date> is above $X" (diesel): same direction, YES iff print > strike,
so a rung with equal strike on two events is the same contract (compared after rounding to 4 decimals). Gas strikes are 4-decimal for D/W ("3.3400") and 2-decimal for M ("3.30"); diesel is `T`-prefixed (D `T4.970`, W/MON/YE `T4.80`).
Close/expiry (UTC): gas D, W and M all close 04:59Z and expire 15:00Z on their date; diesel D/W/MON expire 08:30Z a week later (D-24: 12-31, W-28: 01-04, MON-31: 01-07), YE 06:30Z on 01-07.

| print | events on it | coexisting in the ledger |
|---|---|---|
| US gas, Mon 12-21 | KXAAAGASD-26DEC21, KXAAAGASW-26DEC21 | 31 frames (12-20 13:19 to 12-21 04:54) |
| US diesel, Mon 12-21 | KXDIESELD-26DEC21, KXDIESELW-26DEC21 | same 31 frames |
| US diesel, Thu 12-31 | **KXDIESELMON-26DEC31 and KXDIESELYE-26DEC31** (same date, same AAA diesel; MON rules say only "Diesel Price", YE says "AAA national average") | **all 174 frames and today** |
| US gas, 12-28 / 12-31 | D-28 + W-28; D-31 + M-31 | **not yet**: D-28 lists about 12-27 13Z (~32 frames with W-28), D-31 about 12-30 13Z; so no coexistence in the data for these, and today's listings (D-24, W-28, M-31) share no print |
| Not the same print | KXAAAGASMTX / EOYNJ / state series (state page), CD buckets (day-over-day change), MAX/MIN path events (max or min over a window; only bounded by the terminals, section 3) | n/a |

Evidence that two event types settle on one number: diesel `KXDIESELD-26DEC14-T5.240` and `KXDIESELW-26DEC14-T5.24` both finalized YES with identical
`metadata_updated_at` 12-14 14:45:45.826109Z; gas `KXAAAGASD-26NOV30-3.5000` and `KXAAAGASM-26NOV30-3.50` both YES (print 3.5075), same 15:00Z expiry; ledger `settled.json`: D-21 T5.020 YES and W-21 T5.02 YES.
**Not verifiable before 12-31: MON vs YE** (no YE history; different expected-expiry clock, 08:30Z vs 06:30Z, and MON's text does not name AAA). That residual risk is the only reason a 1c "lock" there is not a lock.

## 2. (a) Lock arbitrage on identical strikes

Lock: buy YES on A at ask and NO on B at ask; payoff >= $1 whatever the print. The only gross locks ever shown are MON/YE T4.80 (and 3 dust rows at T5.00). Net-positive episodes (frames with an identical state count as one observation):

| episode (UTC) | legs | gross/ct | frames | top-level cap (lots) | cost $ | net $/frame (full / 50%) |
|---|---|---|---|---|---|---|
| 12-21 15:07 to 21:16 | YE T4.80 YES 0.86 + MON T4.80 NO 0.12 | 2c | 13 | 178 | 174 | 0.73 / 0.36 |
| 12-21 23:20 to 12-22 00:21 | MON NO 0.07 + YE YES 0.92 | 1c | 3 | 1,583 | 1,567 | 0.45 / 0.22 |
| 12-22 10:35 to 11:05 | MON NO 0.06 + YE YES 0.93 | 1c | 2 | 41 | 41 | 0.05 / 0.02 |
| 12-22 12:38 | MON NO 0.05 + YE YES 0.94 | 1c | 1 | 1,000 | 990 | 2.72 / 1.35 |

A 1c gross lock is net-positive only with both legs in the wings (0.05/0.94: 1,000 lots pay $7.28 of fees on $10.00 gross); at 0.12/0.86 the fees (1.53c/ct) exceed 1c. D/W gas and diesel never crossed: median summed two-sided spread 3.0c (gas) and 6.0c (diesel), best bid-minus-ask gap 0c in both (gas 9 touching, diesel 7 touching), never above.

## 3. (b) one-sided value and (c) bounds across events

(b) "mids differ by more than half the sum of spreads" is exactly "bid and ask intervals do not overlap", i.e. the gross-lock set: MON/YE 46 pair-frames, gas D/W 0, diesel D/W 0.
A looser version (take the sister event's mid as fair, buy the quote that is off after fee) fires on 434 pair-frames, mostly wide-spread sisters; it is directional, not a lock. On the one print that is known (12-21: gas 3.3425, diesel 5.0225) its 25 D/W trades sum to +$773 at the 50% cap, but that is 2 independent prints (one gas, one diesel); it proves nothing and I do not recommend it.
(c) Bracket bounds P(>a) >= P(>b) for a<b across D/W, W/M, MON/YE: 9,278 evaluations, 0 locks, best gross exactly 0 (112 touching). Path dominance (M or D/W terminal vs MAXM/MAX, MINM/MIN; MON vs MINY): the only gross locks are M-31 3.30 YES + MINM-31 3.30 YES (12-23 09:37 to 15:12, 1-3c gross, 2-98 lots, net +$0.45 at 42-43 lots) and MON-31 T4.90 YES + MINY T4.90 YES (10 lots, +$0.07). These are **not** locks at an exact tie: if the print equals the strike and the minimum never went below it, both legs lose; negligible at AAA's 3-4 decimals but not zero.

## 4. Within-event and bucket locks, newest frame, D-tails

- Newest frame, 20 P4 events (`newest_frame.out.txt`): D-24 gas 13 rungs/5 two-sided, W-28 23/8, M-31 8/2, MAXM 11/4, MINM 8/2, MAX 6/0, MIN 1/1; diesel D-24 11/6, W-28 12/7, MON 5/4, YE 7/4, MINY 3/2; TX, NJ, CA, FL, NY series. 0 violations; across all 174 frames 0 within-event violations (38,168 pair evaluations).
- CD bucket partitions: 4,264 complete state-event-frames; 11 gross locks of 1-4c on 1-10 lots, all net negative after five-leg fees (best -$0.03).
- D tails (`dtails.out.txt`, outcomes from the connector print brackets for 12-20..12-23): the floor-tick tail loses. Gas D-21 strike 3.34 sat at YES bid 0.01 with 1.6-7 h to go and the print landed 3.3425 (YES): a NO buyer at 0.99 lost $926 to $1,519 at the 50% cap where the winners earn about $10-20 per rung. Break-even tail-hit probability is 0.9%, observed 22 loser rung-frames on 3 rungs in 3 of the 8 events. Ceiling tails: 0 losers in 7 event-days (upper 95% bound 35%), +0.89c per contract with 99c at risk. Both stay **INCONCLUSIVE/not recommended**: the independent n is 7-8 event-days and one miss costs about 100 wins.

## Conclusion (5 lines)
1. NO EDGE worth a bot. The only same-print duplicates that ever crossed are diesel MON-31 vs YE-31 at T4.80 (46 of 566 pair-frames, all 12-21 08:59 to 12-22 21:22); gas and diesel D/W (31 frames, 0 gross locks), cross-event brackets, within-event ladders and the CD buckets never crossed net of fees.
2. Best gross 2c/contract; best net $2.72 in one frame (1,000 lots, $990 deployed, 0.27%), 4 distinct MON/YE quote states in 4 days, $3.95 total if one lock per state were hit; deployable size exceeded $20 in all four, net never exceeded $20 (max $2.72) and the lock is closed today (touching at 1.00).
3. Even the literal threshold is met only on notional, not profit, and capital is locked to the 01-07 settlement; risk that MON and YE are not the same print is unresolved until 12-31.
4. Not testable yet: D-28/W-28 (list about 12-27 13Z) and D-31/M-31/MON/YE (about 12-30 13Z); re-run `scan_locks.py` then (class `same_print_identical`, all tools in the folder).
5. Floor/ceiling D tails remain inconclusive (floor lost in 3 of 8 events at 100:1 payoff; ceiling 0 of 7); do not seat a bot on them.

## If a lock were worth building (sketch only)
A taker lock-scanner would, every tick, join identical-strike rungs of events sharing a print and fire both legs only when `1 - ask_A - ask_B_complement` exceeds the engine's per-leg `ceil` fee at the 50% cap and net >= $5, first leg IOC at the thinner side, second at the other; the risk gate sees two subjects, worst-case loss at most one leg. It would have fired 0 times since 12-22 12:38.
