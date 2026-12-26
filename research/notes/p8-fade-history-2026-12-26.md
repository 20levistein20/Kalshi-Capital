# P8 overreaction-fade family on Kalshi's history (PM Dmitri, 2026-12-26 ~20:40Z)

Question: the new `--mode history` (perps included, 18:50Z) can kill a perp-priced taker idea in 25 s. The only P8 file run in
the first table was the fade parent. I ran the rest of the taker family before anyone argues for a seat. I ran every command
myself; no subagent (nothing here is independent work).

Commands: `python3 scripts/backtest.py strategies/p8_flow/<file>.py --mode history --days 24` (six files), then
`--days 90 --series KXBRENTD` and `--series KXWTI` for the parent and m2. Assumptions as in
`research/notes/perps-in-history-2026-12-26.md` (20 lots displayed per side, takers only, perp quote from the hourly candle,
basis taken as 0). Tried: 6 files + 4 long runs = 10.

| File (24 d) | Close days | Net on $10k | Tool verdict |
|---|---|---|---|
| p8_ladder_overreaction_fade | 7 | -11.08 | LOSES |
| ..._m1 | 8 | -34.89 | LOSES |
| ..._m2 (entry rail: skip edge > 12c, 60-lot cap) | 11 (7-4) | +35.45, t 1.34 | positive, not evidence yet (20+ wanted) |
| ..._m3 | 8 | -44.09 | LOSES |
| ..._m4 | 7 | -29.81 | LOSES |
| p8_ladder_basis_shift_probe | 0 | 0 fills in 24 days | nothing shown |

m2's +$35 is 66% one close day (best day +$23.38), its Brent profit (+21.86) is 85% one day, 22 of 69 fills are on a quote of
an hour in which the rung did not trade, and its two siblings that share the engine path lose. On the 90-day runs (Brent and WTI
only, the perps with candles back to October) m2 is -$13.76 on 3 Brent close days (0 won, t -2.41) and -$2.55 on 4 WTI close days
(1 won); the parent is -$34.60 and -$10.99. Those runs have only 3-5 close days with a fill, so they show a sign, not a size. The
24-day gold/WTI/Brent positive and the 90-day Brent/WTI negative disagree; with this few independent days neither is evidence.

Reading: 4 of 5 fade files LOSE on history; the one that does not rests on a rail that deletes the biggest losers, on 11 days,
with the best day carrying two thirds. It is a lead the tool itself calls "not evidence yet", and it is the parent's claim (fading a
one-tick jump) with a sizing cap, not a new mechanism. The probe never trades, so history says nothing about it.

Not known: size behind any quote (assumed), whether m2's profit sits in the untraded-hour fills (the first split to run, as the
perps-in-history note says for P1), anything about gold beyond 3 close days (gold candles start 11-26).
Reopen m2 when gold/silver candles have walked back and the run shows 20+ close days, or on recorded `data/fine` fills.
