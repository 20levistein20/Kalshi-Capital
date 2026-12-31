# P7 ERCOT December 2026: state of the three hub-months at 2026-12-31 ~11:00Z (PM shift, read-only)

Paper only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/` edited. Script `research/notes/code/p7_ercot_dec_state_1231.py`
(stdlib, `python3 -I`), output `p7-ercot-dec-state-2026-12-31.out.txt`. The frozen calls of 12-27 (Houston) and 12-30 (North, West) are
NOT changed; this note only records where the missing intervals now have to land. n_eff stays 1 to 2 (hubs correlate 0.70-0.90).

## What changed since the 12-30 freeze
The recorder holds 2,892 of 2,976 intervals at all three hubs (97.2%, over the venue's 95% line): Dec 1-30 are filed (a few holes on 12-27 to 12-30)
and Dec 31 up to 0430 CPT. The 84 missing slots are the rest of Dec 31 plus the holes. Dec 29-30 printed low (daily slices 3.7 and 6.8 at Houston), so
the month means fell: Houston 25.033 -> **24.782**, North 20.642 -> **20.450**, West 20.029 -> **19.824**.

## Required mean of the missing intervals (`need = (K*2976 - sum)/missing`) against the same labels on the previous 7 filed days
| hub | strike | need | previous 7 days' slices above need | frozen call | now |
|---|---|---|---|---|---|
| Houston | T20 | -144.6 | 7 of 7 | YES | decided in every recorded case |
| Houston | T25 | 32.52 | **0 of 7** (slice mean 16.6, best 27.8) | NO CALL | leans NO; needs one 15-min print near $1,350 or a very hot evening to flip |
| Houston | T30 | 209.7 | 0 of 7 | NO | NO |
| North | T20 | 4.51 | 6 of 7 | NO CALL | leans YES (market already 0.81 / 0.96, last 0.96) |
| North | T25 | 181.7 | 0 of 7 | NO | NO |
| West | T20 | 26.05 | 1 of 7 | NO CALL | leans NO |
Descriptive only: a "same labels, last 7 days" slice is not a forecast. ERCOT prints up to $5,000: a single interval at $1,000 adds 0.34 to a month mean, so
the hub-months are not decided until the 2,976th interval; Houston T25 (strike 0.22 above the MTD) is the one to watch.

## What it means for the desk
- No seat and no trade: P7 has no seated bot, the recorded books are one-sided or stale (Houston T25 never recorded; West has no YES bid on any rung), and the
  one liquid lean (North T20) is already in the price. Nothing here is an edge claim.
- The pre-registered score is unchanged: after 2027-01-01 17:00Z score the frozen calls (T20 Houston YES, T30..T100 NO, North T25+ NO, West T30+ NO) against the
  venue's settlement value; report the three NO CALL rungs separately as "not scored", with this note's leans recorded as post-freeze observations.
