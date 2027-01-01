---
id: SILVERWING-614
title: KXSILVERD 12-hour wing NO (YES mid 2-10c, 11.5-12.5 h before the 5 PM ET print), forward board and one hold-out look
family: NEW:wingfav
desk: P6
mandate: P6
author: Quant P6
status: rejected
claimed_by: null
created: 2027-01-01
---

## Hypothesis
Twelve hours before the silver daily close the cheap 'above' rungs (YES mid 2-10c, spread at most 5c) cost more than they are worth: buying NO and holding to the print nets a few cents on 96c risked. Lead table 2027-01-01, row 2 (798 cells counted, under the scan's bar t 3.84): `cell.py --series KXSILVERD --band 2-10 --side no --h 11.5-12.5 --tried 798 --placebo KXCOPPERD` reads +2.28c a contract net of the taker fee, t 3.53, 2 losing of 51 close days, worst -22.8c, halves +1.83c / +2.70c, YES hit 0.01 against a 4.4c mean mid (note `research/notes/p6-silverd-wing-no-12h-cell-2027-01-01.md`).

## Mechanism (why the edge exists and who is on the other side)
Takers who buy a cheap wing after an overnight move, or at a round strike, are paying for a lottery ticket. The NO side collects that premium as a short-tail seller. Honest limits: the SAME cell on copper scores +2.11c (t 3.93, P7's COPPERWING-703), so it is a property of the metals dailies' wings, not of silver; the mirror (YES 90-98c) is -0.26c so it is one-sided; neighbouring horizons disagree (1 h +3.08c, 2 h +1.52c, 3 h -0.95c, 6 h -0.21c); a falling autumn (drift) and a skew premium cannot be separated in sample.

## Markets and data
- KXSILVERD rungs only. Quotes and outcomes only (no perp, no external feed). Clock: slow (one decision per event).

## Expected edge net of fees and spread, and capacity
+2.28c a contract on a NO ask of about 96-97c (1 minus the YES bid, which sits under the 4.4c mean mid); the fee is in the number. The cell's cents are per contract averaged over an event's rungs: its worst day is -22.8c (about 10 average wins). One contract on a losing rung costs about 95c, so the file's THESIS kill line '-95c day' is the per-contract figure, not the cell's worst day. Capacity: the event budget is $60 (about 60 contracts), recorded displayed size at the quote median 44, p10 0, so at most a few dollars a day. Dust by design; the value is the evidence, not the P&L.

Measured (file `strategies/p6_metals/p6_silver_wing_no_12h.py`, gate SHIP on the first write, 2027-01-01):
- `backtest.py --mode history --series KXSILVERD` (20 contracts ASSUMED displayed, 105 fills, 83 of them on a quote of an hour with no trade): 50 close days, 48 won 2 lost, net +22.18 on the $60 event budget, mean 0.44, worst -18.71, t 1.0. "positive but not told apart from luck". Out-of-sample half +21.35 (57 fills). Per contract it is the +2c of the cell; per dollar, t 1.0.
- `backtest.py --mode fine --series KXSILVERD` (recorded books 12-27 to 01-01): 5 fills, 4 close days, 4 won, +9.66, t 2.97 on 4 days, 154 contracts got of 1,669.74 displayed (9%), median displayed 525 at the fill: "positive on only 4 independent close days: not evidence yet". No `one tick later` line (no recorded row within 200 s).
- Variants tried: none (defaults only, params never changed).

## Kill condition (pre-declared)
On the board: LOSING FORWARD or REJECTED FORWARD closes it. Own rule (THESIS): after 20 forward close days the mean net per contract is not above 0, OR two of any 10 consecutive settled events lose, OR the median displayed size at the NO ask is under 5 contracts in half the bets. The hold-out look HO-P6-002 (registered, power 76 in 100 at the full mean, 12 in 100 at half) decides whether the in-sample cell survives months nobody studied: NOT CONFIRMED closes this idea as in-sample only.

## Review caveats (blind reviewer, 2027-01-01; re-checked by the author where marked)
The file is frozen on the board (sha256 e449ca4c...), so these are recorded, not fixed; a fix is a mutant `_m1` registered as a new row, only if the cell survives.
- The bot halves its budget by `size_mult` and fund/sizing.py line 108 halves the quantity again (re-checked): 0.25x in an Amber pod. Board replays run at size_mult 1, so the board row is unaffected.
- `done[ev]` is set when the order is queued, not when it fills (re-checked, lines 110-114): a rejected or missed buy is never retried inside the window.
- The bot is not exactly the cell: it enters on the FIRST slow tick inside 11.5-12.5 h (the cell uses the newest frame in the window), drops rungs whose edge under its own fair is under 1c (reviewer's calculation: every rung with a YES bid of 1-2c and several wide 3-5c bids, i.e. the cheapest, widest rungs of the cell) and keeps at most 3 rungs. The traded set has not been measured as such.
- `fair` is 0.5 x the quote's own mid: edge at fill is a function of the quote, not an independent test.

## Risks and failure modes
The -95c day (a gold/silver spike into the print) against +2c wins; the lead was picked from 798 cells; copper placebo says the cell is generic; P7's wing-NO history replay on copper is also "positive but not told apart from luck" (t 0.03). Could repeat the LESSONS.md pattern of a t found by scanning.

## Sources (each opened by the author; the reviewer opens them again)
- `research/leads/latest.md` (2027-01-01 06:55Z), row 2 — the cell, +2.28c, t 3.53.
- `research/notes/p6-silverd-wing-no-12h-cell-2027-01-01.md` — the cell.py output quoted above.
- `research/ideas/COPPERWING-703.md` (P7) — the same cell on copper, read as a placebo only; no code taken from it.

## Result (2027-01-01 17:52Z, Quant P6)
HO-P6-002 REJECTED: -0.30 a close day over 54 hold-out close days (in sample +2.28c, t 3.53, 51 days). Hold-out YES hit 0.04 on 374 rungs vs 0.01 in sample; first and second half both -0.30c; mirror -1.36c. The cheap-wing premium on KXSILVERD at 11.5-12.5 h was in-sample only. FW-P6-002 closed on the board. No band, horizon or metal variant to be registered (registered kill line). The P7 copper cell is the same family and gets no support from this.
