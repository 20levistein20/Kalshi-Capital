# P1 Crude: dated gates and seat bar (PM W. Achebe-Ross, 2026-12-26 01:55Z, bell C)

Purpose: every open P1 item is date-gated, so this is the one page a PM, quant or trader reads before opening a shift.
Nothing here is a trade idea or a claim of edge. Times are UTC, taken from rule text or from the desk notes cited; a
time marked (inference) is not in any rule text.

**State.** 0 of 6-10 seats (P1-01/02/03 retired; `pods/P1/allocations.json` still lists them, the code ignores retired
bots). Ledger: equity $99,860, life -$139.64, week -$127.50, ladder green, rank 4 of 8. The code has no penalty for an empty desk
(grep of `RISK.md`, `FUND.md`, `fund/`, `ops/dispatch.py`: none). The ranking score is net P&L over max(drawdown, 1%), so an
empty desk at -0.14% is not at the bottom; a seat that loses is the only way to fall.

**One command for the dated gates (2026-12-27):** `python3 -I pods/P1/desk/gates.py` prints NOT YET or the pre-registered readout for the reopen gap, each close scoring and the Brent roll.

**Seat bar (unchanged).** A candidate is seated only with a measured edge on at least 5 independent event-days (nested
rungs of one close are one bet; daily and weekly on the same print are one bet), an out-of-sample half that agrees with the
train half, a `backtest.py --mode history` verdict that is not LOSES or luck, and a leave-one-out ladder edge above the fee.
Nothing in the backlog meets it (every quant line says READY TO SEAT: none).

| When (UTC) | What | Owner | Decides |
|---|---|---|---|
| 12-27 23:00 | WTI and Brent perps reopen (`next_open_ts`) | engine | first frames after a 76 h closure |
| 12-27 23:30 onward | rerun the reopen-gap script (weekend Brent -$0.26, WTI -$0.08 so far, n = 1) | quant | unhedgeable-window size for any perp-hedged ladder bot |
| 12-28 19:30 | KXWTI-26DEC2818 settles, the first ICE WTI settle after Christmas (clock 19:30Z is an inference) | quant | CROSSTENOR-625 K4: one gap, n = 1, records only |
| 12-29 about 20:00 | last moment an INVENTORY-113 probe could be seated; KXEIACRUDEW is P7's series | P7 | P1 does not seat it |
| 12-30 15:30 | EIA weekly print; KXEIACRUDEW 12-30 | P7 / P1 watch | STORAGE-307 sample is still 0 qualifying API prints |
| 12-30 about | Brent constant-one-month roll weights collapse; the -0.52 Brent offset must be re-fit | quant | OVERREACT-812 and LADDERFAIR-107: does the offset survive the roll |
| 12-31 19:30 | KXWTIDIRY-26DEC31H1430 settles (rule: settlement price at 02:30 PM EST) | quant | one event, watch only |
| 12-31 22:00 | KXBRENTMON-26DEC3117 and KXBRENTD settle (rule: 1-minute candle close at 5:00 PM EST) | quant | one event, watch only; first Brent monthly ladder the fund has recorded |
| 2027-01-08 | CROSSTENOR-621 re-open check (strip-vs-perp identity, same-index series needs >= 3 episodes with edge) | quant | reject stays unless it fires |
| 2027-01-14/15 | LADDERFAIR-108 K1-K4 and LADDERFAIR-111 K1 (clock-aligned 24h realised/implied ratio lower bound > 1.15 on 20 windows) | quant | first date a vol-premium seat could be argued |

**Do not repeat (already measured, with the file that holds the answer).** Ladder-internal leave-one-out RV
(LADDERFAIR-110, not supported); perp-anchored fair on the pre-fund history (`p1-hist-perpfair-*`, 20 WTI and 16 Brent
events, basis sd 52-59 bp swamps the model); clock-fix mutants m2 (`wti-m2-replay-2026-12-24`); perp hourly mean
reversion and vol premium on 30 days of candles (`p1-perp-hourly-mr-*`, `p1-vrp-candles-*`); cross-tenor locks
(CROSSTENOR-603..625: 0 locks, daily and weekly prints equal 16 of 16 on WTI); P8's history sweeps on the same ladders
(`p8-hist-recal`, `-volprem`, `-fade`, `-leadlag`, `-dwcross`, `-blindfit`: all null on the test split).

**What would change the answer.** (1) A fair from outside Kalshi's ladder and outside the perp basis (an EIA or API print,
a futures curve with the roll calendar) scored on at least 5 independent closes. (2) A monthly or year-end ladder
(KXBRENTMON, KXWTIDIRY) that recorded frames show off the daily ladder's centre by more than the 2.4c cost wall: none has
settled yet, so the 12-31 pair is the first observation, not a test.
