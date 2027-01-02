# Silver's frozen index: how long, how far from the perp, and does it say anything about the KXSILVERD print (P8 quant, 2027-01-02)

Answers trader request (11) of 2027-01-01 14Z. Script and output: `research/notes/code/p8_silver_frozen_index_2027-01-02.py` / `.out.txt`
(stdlib + `engine.perptape.stitch`, read-only, reproduces every number below). Tape window 12-24 10:27Z .. 01-02 06:03Z, 6,555 rows a perp.
No edge is claimed and nothing is seated or registered.

## What the tape says
| | silver perp | gold perp (control) |
|---|---|---|
| ref age, median / q90 / q99 | 1.4 h / 54.9 h / 74.1 h | 0.0 h / 0.2 h / 0.9 h |
| share of rows with ref unchanged over 4 h | 47.5% | 0.0% |
| frozen stretches of 4 h or more | 12-24 18:46Z .. 12-27 22:58Z (76.2 h, max gap 94 bp); 12-31 22:00Z .. now (32.0 h and running, max gap 99 bp) | none |

The stretch now open is the 12-31 22:00Z print: silver's index `ref` 4.2272 is exactly the KXSILVERD 12-31 settle print (42.27) divided by 10, it has not moved since, and the perp mid is 4.1897 (-99 bp). Gold's index refreshes every bar; the freeze is silver's alone.

## Is the frozen index worse than the live perp mid as a read of the print?
No, and the live mid is no better (error = ln(print / read), 8 settled KXSILVERD events, 4 to 5 with a tape row within 10 minutes of the horizon, so **n is 4 to 5 per line, not a measurement**):

| h before close | ref mae / rms (bp) | perp mid mae / rms (bp) |
|---|---|---|
| 24 | 236 / 261 (n 4) | 247 / 267 |
| 12 | 129 / 191 (n 4) | 143 / 197 |
| 6 | 57 / 68 (n 5) | 60 / 73 |
| 3 | 19 / 26 (n 5) | 20 / 26 |
| 1 | 20 / 21 (n 5) | 13 / 15 |

The 24 h errors (170 to 430 bp) are just silver's daily move; age of the index is not what separates the two reads. Gold, same table: 118 vs 121 bp at 24 h, 9 vs 12 bp at 3 h.

## Would a silver-only ref-age guard have removed a losing quote?
It cannot be answered from losses, because there is none. The only silver fill by any P8 bot is P8-08's 2 lots at 0.58 (fair 0.59, edge 0.01, 2027-01-01 12:08Z), a 01-04 22:00Z rung that is still open. It was taken 14.1 h into a frozen stretch, so a ref-age guard of 4 h (the shut-perp guard's number) would have removed it; whether that was a loss is decided by the 01-04 print. The guard's case therefore rests on zero outcomes, and LESSONS batch 13 says a fourth swap restarts the 30-fill clock for nothing.

## What I recommend (PM decides; none of it is a seat)
1. Do not build a silver ref-age mutant now. m6 prices from the book mid and reads the perp tape's mid for flatness; the file never touches `ref` (grep: 0 hits); the table shows `ref` carries no information the mid lacks, so a guard on its age guards nothing m6 uses. The real silver risk is the reopen gap after a freeze (first stretch ended with the mid 44 bp above the frozen ref, n = 1), which m6's 23:00Z reopen pull does not look at (it keys on the clock, not on the index gap).
2. Read the open silver fill against the 01-04 22:00Z print (trader, 01-05): the one outcome that would turn this into a number. If it loses and the ladder's own mid was off the frozen ref by over 50 bp at the fill, that is the first observation for a guard; write the mutant then, in one pass with anything else on file.
3. Request (12), the payoff-by-interval line in the reconciler, (the desk's own `research/notes/code/p8-fill-ledger-reconcile-v5-2026-12-30.py`) is still open; it was not started this shift.
