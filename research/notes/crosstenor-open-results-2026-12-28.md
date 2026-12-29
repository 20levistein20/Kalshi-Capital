# CROSSTENOR open ideas: what happened (Head of Research shift 2026-12-28, bell C)

Script `research/notes/crosstenor-open-results-2026-12-28.py` (rerun: `python3 -I research/notes/crosstenor-open-results-2026-12-28.py`, read-only, ~7 s, deterministic: two runs byte-identical, `cmp` checked), output `crosstenor-open-results-2026-12-28.out.txt`. It reads `data/` only through `engine.panel` (frames incl. the near-close fine frames, outcomes, prints, history) plus `data/fills`. Frames after 2026-12-29 00:45Z are ignored (last frame 00:43:58Z). No Kalshi tool, account or order call was made; no web page was opened. Fee everywhere = taker `ceil(0.07*C*P*(1-P))` per order to the cent, C = min(displayed sizes, cap). Frames of one close are not independent; every count below names its unit.

## Verdicts

| Idea | Close passed? | Verdict | Status written |
|---|---|---|---|
| CROSSTENOR-603 gold year-end DIRY vs MON zone pair | Dec 31 22:00Z no (0 settled rungs); **kill test 1 was due 12-24 00:00Z and has fired** | **KILLED on test 1**: pooled median net +1.40c over 141 weekday frames (3 close days) against the pre-declared +3c | `killed` |
| CROSSTENOR-605 WTI weekly bucket vs daily on one ICE print | 12-24 print passed (the only post-creation co-listing) | Mechanism measured dead (weekly result arrives 346-3,571 min after its close, 18 of 18 weeklies, always after the daily's close when the daily closes at 23:30Z); the formal K1/K2 counts need a second post-creation co-listing (Jan 8) | stays `open`; kill recommended |
| CROSSTENOR-615 WTI weekly bucket vs daily ladder, 3-leg replication | 12-24 print passed | K1 not met: best net +0.60c at 53 contracts (bar +1.0c at >= 20); the 12-24 print is a null; identity holds; the kill stop is 2027-01-16 | stays `open` |
| CROSSTENOR-616 AAA weekly-to-month-end bridge | weekly (12-28) passed; month-end 12-31 not | Checkpoint 1: the package cannot be executed (the 3.40 NO leg has no YES bid) and the 3.30 sign reversed under the pre-declared sig3; 2 of 3 checkpoints and K2 not yet due | stays `open`; checkpoint 2 is 12-29 12:00Z |
| CROSSTENOR-607 Hormuz AVG-A60 vs NORM-B270101 | NORM 2027-01-01, AVG 2027-04-05: no | The lock existed in 211 of 303 frames (12-21 13:35Z to 12-27 18:57Z), nobody ever held it, and the AVG YES bid has been absent since 12-27 18:57Z; K2's date (12-26) passed with the bid present | stays `open` |
| CROSSTENOR-617 Hormuz weekly trio | week Dec 21-27 prints 12-29 15:00Z | Nothing new can be scored before 2027-02-03 (needs 12 weeks, ledger has 6 + 1 pending); only 1 of the 6 hand-transcribed weeks can be re-read from the ledger and it agrees | stays `open` |
| CROSSTENOR-618 Hormuz GASCOMBO partition | 2027-07-31 | The ledger holds 1 of 8 legs (47 frames, last 12-22 05:27Z): the lock is not measurable from the engine; K0 due 2027-01-07, first manual pull 12-31 | stays `open` |

New idea: **none written** (reason at the end).

## CROSSTENOR-603: killed on its own test 1

Pre-declared (idea, "Kill condition", item 1, due 2026-12-24 00:00Z): on the weekday frames Mon 12-21 to Wed 12-23, kill if the median net edge of the 3606.99/3600 zone pair (1 - MON YES ask - DIRY NO ask - fees at C = min(sizes, 30)) is below +3c, or fewer than half the frames show 10+ contracts on both legs, or the median DIRY-minus-MON mid gap at 3600 is below 3c.

| UTC day | frames | median net (idea's formula) | same, minus the zone-loss term | share with >= 10 ct on both legs | median gap at 3600 |
|---|---|---|---|---|---|
| 12-21 | 47 | +7.00c | +6.12c | 0.72 | 12.08c |
| 12-22 | 47 | -1.52c | -3.37c | 0.57 | 2.58c |
| 12-23 | 47 | -0.55c | -2.38c | 0.53 | 3.01c |
| **pooled** | **141** | **+1.40c (bar +3c): FIRED** | -0.87c | 0.61 (bar 0.50): not fired | 5.75c (bar 3c): not fired |

Robustness: among the 86 frames with 10+ contracts the median is +1.50c; 49 of 141 frames are at or above +3c (37 of them with 10+ contracts); the median of the three day-medians is -0.55c. The zone-loss term is MON's interpolated mid between 3566.99 and 3606.99, times 6.99/40 (the idea's 1.6-1.8% zone). Independent units: 3 close days, not 141 frames. P6's rescan (`p6-zonepair-rescan-2026-12-27.md`, best pair per frame, zone-adjusted: -3.6c, -10.1c, -7.9c) reaches the same sign by a harsher definition; I used the idea's own fixed pair and formula.

What the regime did afterwards (not part of the test): median pair net +10.2c (12-20), +8.7c (12-24), +8.5c (12-25), +9.0c (12-26), +4.4c (12-27) on days when the gap at 3600 was 7-15c, and -0.5c on 12-28 (gap 2.1c); at the last frame (12-29 00:43Z) the gap is 3.4c and the pair nets +1.0c on 2 contracts. The gap is open on 12-20, 12-21, 12-24 to 12-27 and shut on 12-22, 12-23, 12-28. I did not establish why (weekends/holiday closures coincide with the open days, untested). **Kill test 2 (settled MON and DIRY rungs consistent with one 5 PM EST print) is still a free measurement after 12-31 22:00Z** and the only thing that says whether the two Pyth symbols differ; killing the idea does not change that.

## CROSSTENOR-605: certificate arrives after the daily has closed; stays open only on the formal count

Kalshi's own result times (from `panel.history_markets`/`outcomes`, the venue's settle time) for every KXWTIW weekly in history plus the ledger, 18 weeklies from 2026-08-28 to 12-24: result lag after the weekly's own close: minimum 346 min, median 3,511 min (Monday 05:00-06:00Z), maximum 3,571 min; **0 of 18 within 120 min**. Both weeklies that sat beside a 23:30Z-closing daily (K1's co-listing type):

| event | weekly close | weekly result | lag | daily close | daily result |
|---|---|---|---|---|---|
| 12-18 | 12-18 19:30Z | 12-19 03:00Z | 451 min | 12-18 23:30Z | 12-19 00:40Z |
| 12-24 | 12-24 19:30Z | 12-25 01:15Z | 346 min | 12-24 23:30Z | 12-25 00:39Z |

So the weekly's result was never visible while the daily was still trading (0 frames between "weekly result + 10 min" and the daily close on 12-24: the K2 window is empty). The 605 premise "the weekly's Kalshi result is the only in-repo certificate" fails on timing. K1's literal wording is "later than 120 min on 2 of the first 3 events": 1 of 1 post-creation events (12-24) is late, 2 of 2 if the 12-18 Friday the idea itself names counts; K0 lists Jan 8 and Jan 15 as the others. I did not call that a kill. **Recommendation: kill when the lead reads K1 as satisfied by 12-18 + 12-24, or on 2027-01-16 under K0.**

K3 identity holds: the weekly and the same-date daily print the same settle in 18 of 18 dates (e.g. 12-24 both 80.93; weekly B80.50 YES, daily T80.49 YES and T80.99 NO). K4 not fired (weekly 19:30Z, daily 23:30Z). K5 (the daily-only version, stale decided-side quotes with 100+ contracts at net +1c or more, a frame 30+ min after the print, `print = daily close - 4 h`): 12-21 yes (the base day: 81.49 YES ask 0.98 x 264, +1.86c at 20:14Z); **12-22, 12-23, 12-24, 12-28: 0 of 4**. On 12-22 the decided YES rungs show only YES bids of 0.97-0.99 and no ask (2 offers in 8 frames, none at size); on 12-23 and 12-24 there is no offer at all; on 12-28 the near-close fine frames (100 frames, 2 minutes apart) show none. The idea needs fewer than 40% of the first 10 dates to call it a one-off: 4 dates seen, 0 qualifying, so the K5 verdict needs 3 more dates without a qualifying quote (it can only be failed once 7 have been seen). The earlier 30-minute frames could miss a short-lived quote; the 12-28 two-minute frames rule that out for that date only.

## CROSSTENOR-615: the 12-24 print is a null

Same sets as `crosstenor-614-wti-bracket-replica.py` (L1: buy weekly bucket YES, daily D(>b-0.01) NO, D(>b+0.99) YES, pays $1; L2 the mirror, pays $2), taker fee per order, C = min(sizes, 100). 65 co-listed frames (12-23 09:37Z to 12-24 18:17Z, one print), 642 three-leg sets, 51 with gross > 0, 5 with net > 0. K1 window (12-24 00:24Z to 19:00Z): 36 frames, 316 sets, 4 with net > 0 (all at 0.00 to +0.60c), **0 with net >= +1.0c at size >= 20**; best at size >= 20: 12-24 17:47Z, bucket 80, L2, gross 4.0c, net +0.60c, 53 contracts. So K1 is not met and the pre-declared reading is "the 12-24 print is a null". K3 passes (weekly YES bucket B80.50, daily last YES rung 80.49 and first NO rung 80.99, both prints 80.93). The kill is K2 (2027-01-16): the same test on the next two co-listed prints, or fewer than two further co-listings by then. None can be named today: no KXWTI daily is listed for 12-30 or 12-31; `KXWTIW-26DEC3114` (buckets, 12-31 19:30Z) sits beside `KXWTIDIRY-26DEC31H1430` on a $5 grid, which needs a 7-leg strip (5 buckets + 2 rungs); 0 complete strips in 110 frames (the 83 bucket is not quoted), exploratory and not a K1 test.

## CROSSTENOR-616: checkpoint 1 cannot be traded; sign reversed under the pre-declared sig3

Inputs recomputed as the idea says: S(Dec 28) = 3.3348 (weekly and daily print agree), sig3 = demeaned sd of three-day changes of the AAA daily prints 11-01..12-27 (54 overlapping changes, mean -4.54c) = 3.22c (the idea had 2.94c to 12-21), mu = 0. Bridge: P(S31 > 3.30) = 0.860, P(S31 > 3.40) = 0.021, P(inside) = 0.839. The weekly's result is stamped 12-28 14:10Z; 21 frames follow (to 12-29 00:43Z). Checkpoint 1 (first frame, 12-28 14:27Z): M3.30 mid 0.905 vs bridge 0.860 (bridge-minus-mid -4.5c: the 3.30 rung is RICH, the pre-declared sign was cheap); M3.40 has **no YES bid**, so `buy M NO > 3.40` cannot be done; the package is executable in 0 of 21 frames. The recorded NO ask of the 3.40 rung is None too. The 3.30 sign is sensitive to sig3 (bridge-minus-mid negative in 0/21 frames at 2.0c, 12/21 at 2.94c, 19/21 at 3.22c, 21/21 at 4.0c), so I do not call the sign prong demonstrated; the package prong is not either, because the rule is the median of three checkpoints and two are in the future. At the last frame the month-end 3.30 mid is 0.875 against the bridge 0.860 (the gap is -1.5c) and `KXAAAGASD-26DEC29` prices tomorrow's print at about 3.322. **What is missing:** checkpoint 2 at 12-29 12:00Z, checkpoint 3 at 12-30 12:00Z, and K2 (first frame of `KXAAAGASD-26DEC31`, about 12-30 14:42Z, not yet listed). If the NO leg stays unquoted the idea will fail K1 at checkpoint 2.

## CROSSTENOR-607: the lock closed before anyone took it

`yb(AVG-A60) - ya(NORM-B270101) >= 0.005` with 200+ displayed on both legs held in 211 of the 303 frames in which AVG-A60 is recorded (first 12-21 13:35Z, last 12-27 18:57Z; the AVG leg is absent from a frame whenever it has no volume). On 12-26 23:58Z (K2's date) the bid was 0.01 x 15,093 against a NORM ask of 0.003, so K2 did not fire. Since 12-27 18:57Z (29.8 h to the last frame) AVG-A60 has no YES bid, so its NO cannot be bought, while the NORM ask fell to 0.001. No fill exists in `data/fills` on either leg (0 lines), neither market has resolved. K1 (the test) is a settlement-consistency check on 2027-01-06 and up to 2027-04-06, so the idea cannot be scored, only watched. It is moot unless a bid returns; I leave the status because K2's date passed unfired.

## CROSSTENOR-617 and 618: nothing scorable yet

617: the Dec 21-27 week prints Tue 12-29 15:00Z (0 settled rungs in the ledger); K1/K2 are evaluated on 2027-02-03 with 12 finalised weeks: 6 are in the idea's table and the 7th prints 12-29 15:00Z, so 5 more weeks (to Jan 25-31) must still resolve. The ledger holds only Dec 14-20 among the six hand-transcribed weeks (the history does not cover Hormuz): PEAK M in (6, 7] and WEEKLY S in (25, 27], consistent with the idea's "M = 7, S 26-30". The other five (Nov 9 to Dec 13) remain the prior author's transcription. Last frame books (12-29 00:43Z): PEAK >4 0.43/0.44, >5 0.23/0.26, >6 0.11/0.13, >7 0.06/0.08; WEEKLY >15 0.70/0.73, >17 0.40/0.43, >20 0.19/0.23 (the same PEAK >5 asked 0.51-0.53 on 12-24, so the market has since moved down as the week's days elapsed). 618: frames by number of combo legs recorded: 0 legs in 378 frames, 1 leg (BACK-LT3.40) in 47 (12-21 05:55Z to 12-22 05:27Z); NORM-B270701 is in 385 frames. The 8-leg lock is unmeasurable from the engine until the recorder keeps all legs (K0, 2027-01-07); the first manual pull K1 is 12-31.

## 604's re-open scan R1 on the frames so far (context for the new-idea decision)

Dec 31 22:00Z now has same-close weekly and month-end ladders for Brent, copper, natgas, silver (and gold with a third, KXGOLDDIRY). Same-strike locks (YES in one ladder, NO at the same strike in the other, pays $1 if both read one print), 12-25 22:20Z to 12-29 00:43Z: Brent 914 sets, 0 net > 0; copper 716, 0; natgas 2,779, 1 net-positive (+0.13c at 30 contracts); silver 1,184, 1 (+0.10c at 30); gold has no common strike between W and MON. The books agree to inside the fee wall, as 613 found for D vs W.

## New idea: none

The only things that moved under test today were (a) the 603 gap regime, now killed on its test and tradable at most for $2-3 a day on 30 contracts, (b) one WTI day (12-21) of stale decided-side quotes that has not recurred on four later dates, and (c) a timing fact (the weekly settles hours to days after the daily) that removes 605's mechanism rather than creating a trade. R1 above is another measured null. Nothing here supports a sharp falsifiable crosstenor claim that is not already a dated test in an existing file, so I wrote none (research volume does not make money).

## Not verified

No connector was used, so no live depth, no rules text and no settlement source was re-read; every number is the recorded ledger. The ICE print time 19:30Z is the ideas' own assumption (the daily's close minus 4 h). The 12-22 to 12-24 K5 frames are 30 minutes apart. 616's sig3 sign sensitivity is stated above. 607 and 618 depend on the recorder keeping a market only when it has volume.
