# P4: the HO-FUND-003 deep favourite on KXDIESELD alone (2027-01-02)

Author: P4 developer-quant. Paper only. Not registered, not seated. A candidate file and a null-leaning reading, not an edge.

## Question
HO-FUND-003 (NO on a rung with YES mid under 10c in the last 2 h before a daily close, held to settlement) read CONFIRMED on the nine
dailies pooled (+2.03c a close day, t 7.72, 146 hold-out close days; `research/holdout/results/HO-FUND-003.md`). P4-08 carries it for
KXAAAGASD. The PM did not seat KXDIESELD (pods/P4/NOTES.md): "a board row for the 003 cell on KXDIESELD only if a quant writes a diesel
file that passes the gate". Does a one-line mutant (SERIES = ("KXDIESELD",)) pass the gate, and does anything justify a seat?

## File
`strategies/p4_fuel/p4_dieseld_deepfav_no.py`: mutant of `p4_aaa_deepfav_no.py` (P4-08). ONE change inside the EVOLVE-BLOCK
(`SERIES = ("KXDIESELD",)`); NAME, class name, THESIS (keeps a `Wrong if` clause, diesel numbers stated) and docstring updated.
PARAMS and BANDS untouched. fill_frac left at 0.3: displayed size on recorded diesel rungs in the cell is median 3028, p10 1001
contracts (cell.py below), and the $75 event cap buys about 78 contracts, so fill_frac never binds (1001 x 0.3 = 300). No `--params`
variants were run (0 of 3 used).

## cell.py (in sample, default readers, hold-out excluded)
Command: `python3 scripts/cell.py --series KXDIESELD --band 0-10 --side no --h 0-2 --tried 1 --no-write`
Verdict line, whole: **Verdict (pool by close day): positive but not told apart from luck: +1.13c over 87 close days, t 0.99 (bar 2.0).**
- 87 events, 142 rungs, mean mid 3.2c, 1 losing event, worst -96.3c; halves +1.86c / +0.42c (decaying).
- Mirror (YES 90-100c): +0.89c, t 0.71, 81 days, 1 losing, worst -99.1c.
- Horizons: 1 h +1.14c t 0.98; 2 h +0.29c t 0.23; 3 h +0.47c t 0.38; 6 h +0.67c t 0.56.
- Recorded books: 13 events on 13 close days, 20 rungs, +2.21c a day, 0 losing; displayed size median 3028, p10 1001.
- Hold-out (read in HO-FUND-003's filed result, not re-opened by me): KXDIESELD 10 events, +3.29c, t 5.12, 0 losing. Ten events is
  not a sample; the pooled result is driven by the other series.

## Gate
Command: `python3 scripts/admit.py strategies/p4_fuel/p4_dieseld_deepfav_no.py --parent P4-08`
Output (first run, no REWORK): `SHIP: strategies/p4_fuel/p4_dieseld_deepfav_no.py  (clock: slow)`. Notes: lineage exemption for the
declared parent (1.0 similar) and the two ancestors; warning "never traded in three synthetic worlds; confirm the entry conditions
occur live"; smoke fills 0 (as expected for a diesel-only longshot bot on synthetic worlds).
SHIP is a plumbing gate. It says the file runs and is not a hidden copy; it says nothing about an edge.

## Backtests
1. `python3 scripts/backtest.py strategies/p4_fuel/p4_dieseld_deepfav_no.py --mode history --series KXDIESELD`
   (hourly closing quotes, 20 contracts ASSUMED displayed, Kalshi history 2026-08-21 to 2026-12-19, 120 events)
   - `bets by close day (ladders closing the same day move together): 60 (59 won, 1 lost), net 9.0, mean 0.15, worst -5.78, best 0.5, t 1.47, best is 6% of the profit`
   - `fills on a quote of an hour in which the rung did not trade: 7 of 60`
   - `verdict: positive but not told apart from luck: t 1.47 on 60 close days (2+ wanted); 1 losing days, worst -5.78 against a mean of 0.15`
   - History mode prints no `taker fills` or `one tick later` line (only `fine` does). Dollars are on the $10,000 sandbox.
   - 60 close days (the task expected few; the diesel ladder has history back to 2026-08). 59 wins, 1 loss: the loss (-5.78) cancels
     about 39 wins of +0.15 on average.
2. `python3 scripts/backtest.py strategies/p4_fuel/p4_dieseld_deepfav_no.py --mode fine --series KXDIESELD`
   (recorded two-minute books with displayed size, 2026-12-27 to 2027-01-02, 7 events, 1 still open)
   - `bets by close day: 5 (5 won, 0 lost), net 11.48, mean 2.3, worst 1.41, best 3.64, t 5.32, best is 32% of the profit`
   - `taker fills 6: 461 contracts got of 11295.5 displayed at the fill (4%), median displayed 2000, 0 fills under 5 contracts`
   - `one tick later (the same 6 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 0 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result; +0.00c a contract over 461 contracts (-0.00 dollars). Bets by close day one tick later: 5 (5 won, 0 lost), net 11.48, mean 2.3, worst 1.41, best 3.64, t 5.32, best is 32% of the profit. ...`
   - `verdict (unit: close day): positive on only 5 independent close days: not evidence yet (20+ wanted)  [one tick later: net 11.48, t 5.32 on 5 close days]`
   - Size is not the problem: 461 contracts is 4% of what was displayed.

## READ
Close days: history 60 (verdict wants 20+: met, but t 1.47 is under its 2+ and the verdict reads "positive but not told apart from
luck"); fine 5 (verdict "not evidence yet"). cell.py: t 0.99 on 87 days. Nothing here justifies a seat. The arithmetic is the issue: the bet
earns about 1c a contract, a loss costs about 95c, so the diesel book needs to be right about 99 times in 100 forever; with 87 in-sample
days, 1 loss, the loss rate's confidence interval covers both 0% and the 2% break-even. The in-sample halves decay (+1.86 to +0.42c).
The 10 hold-out diesel events (0 lost) are consistent with the pooled claim but cannot tell diesel from the other eight ladders.
The only support for diesel is the pooled confirmation plus diesel not being an outlier: that is a reason for a board row, not a seat.

What the board would need before a seat: 20+ forward close days on the board (about 4 weeks at about 1 event a day), at least 1 of
which may lose without the mean going negative (i.e. forward net per contract after fees above 0 with the loss counted), a positive
board verdict (CONFIRMED FORWARD), and recorded fills averaging 20+ contracts (already true: about 77). No diesel-specific edge can
be claimed from a 1-in-87 loss count; a second loss in the first 10 forward events would reject it by its own Wrong-if clause.

## Board command (NOT run; the lead runs it after checking)
```
python3 scripts/forward.py register strategies/p4_fuel/p4_dieseld_deepfav_no.py --id FW-P4-004 --pod P4 --author "P4 developer-quant" \
  --clock slow --series KXDIESELD \
  --why "Unseated: HO-FUND-003 cell (NO on YES mid under 10c, last 2 h, one per event) on KXDIESELD alone, mutant of P4-08. Pooled cell CONFIRMED out of sample (+2.03c, t 7.72, 146 days) but diesel alone: cell.py +1.13c, t 0.99, 87 close days, 1 lost (-96.3c); hold-out 10 events +3.29c; history replay t 1.47 on 60 days (20 lots ASSUMED); recorded fine 5 days +2.3c. Gate SHIP. A lead carried on the board, not a seat." \
  --kill "Wrong if 2 of the first 10 settled events lose, or after 30 settled events the net per contract after fees is not above 0, or fills average under 20 contracts after 10 events; one loss alone is the price of the bet. Not seated before 20 forward close days and a CONFIRMED FORWARD verdict."
```
