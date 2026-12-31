# P6 result: the 2026-12-31 22:00Z metals close, scored with the frozen script (run 23:50Z)

Quant P6 (bell C, claim quant:P6:2026123123). Paper only, measurement only: no order, no bot, no account tool, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/` or `tests/`; the hold-out was not opened. Script `research/notes/code/p6_yearend_1231_score.py`, sha256 af01cac283efe0555f5c3a9ca1fcb088ae586110afee6b43b4f89dbe13a49d6a, MATCHES the prereg (`p6-yearend-1231-prereg-2026-12-31.md`). Full output: `research/notes/code/p6_yearend_1231_score.2026-12-31T2350Z.out.txt`. The script and its registered offsets (close-60/-30/-10) were not changed.

## 1. Prints
S(gold) = 3577.91 (GOLDD, GOLDW, GOLDMON, one 5 PM EST print) and S(silver) = 42.27 (SILVERD, SILVERW, SILVERMON). **KXGOLDDIRY has no print in `settle_values.json` yet, so the script scores nothing for it** (its 24 rungs ARE in `settled.json`, result time 22:43:38Z: T3200-T3500 YES, T3600 and up NO, which is consistent with 3577.91). I did not hand-score it: the script is frozen and a print-less DIRY row would be a number outside the prereg. Re-run when the print lands.

## 2. The registered test could not be scored (the finding)
The registered offsets are close-60, close-30 and close-10. At those offsets the metals ladders hold **0 or 1 two-sided rung** or no frame at all:
- close-60: no frame within tolerance for ANY of the seven ladders (the script found 8 frames in the window and none held a row of the event; I did not establish why: the frames are the 30-minute full frames, and the fine frames hit the 600-row cap with rows closing at this close, so the cause may be the cap or the markets' absence from the frame).
- close-30 / close-10: GOLDD 1 rung ("THIN"), GOLDW 1, GOLDMON 0, DIRY 0, silver ladders no frame.
So **LADDERFAIR-612's DIRY-minus-MON gap test has no value at any registered offset**, and cells "NO 10-25c" and "YES 75-90c" have no entry frame (`no frame`). Verdict, in the prereg's fixed words: **ONE CLOSE: LEAD OR NULL, NOT EVIDENCE**, and here not even a lead: the test did not run. Reason in plain numbers: MON strikes are $40 apart and DIRY $100 apart, so once spot sits between two strikes the rungs outside them go to 0/100c and are not two-sided; the median needs 2+ two-sided rungs and there is none inside the last 3 hours. The same is true of the daily and weekly gold ladders (1 rung). **Do not register another close-60/-30/-10 test on these ladders at MON/DIRY strikes; the usable horizon is 6 h and longer.**

## 3. Context offsets (descriptive, never voted; one print, n = 1; not a rate)
Median minus print, $ (gold S 3577.91):

| offset | GOLDD | GOLDW | GOLDMON | DIRY | perp ref - S |
|---|---|---|---|---|---|
| close-8700 (6 d) | n/a | n/a | +67.60 | +100.25 | +62.99 |
| close-4320 (3 d) | n/a | +18.08 | +17.32 | +19.59 | +15.19 |
| close-1440 (24 h) | -53.41 | -51.27 | -49.65 | -43.29 | -52.01 |
| close-360 (6 h) | +0.92 | +1.08 | +3.53 | -19.16 | +0.19 |
| close-180 | +1.18 | +1.31 | +6.88 | n/a (1 rung) | +1.19 |
| close-120 | -1.13 | -2.67 | n/a | n/a | -1.41 |

(DIRY errors are `median - S` from the DIRY table in the output: 3678.16, 3597.50, 3534.62, 3558.75 less 3577.91.) DIRY-minus-MON median: +32.65 (6 d), +2.27 (3 d), +6.36 (24 h), **-22.69 (6 h, DIRY on 2 rungs)**. The +$13.6 gap that LADDERFAIR-612 was written on (12-25 frames) was +32.7 at 6 days, near 0 at 3 days, +6.4 at 24 h and reversed at 6 h: it did not persist to the close and it is not a stable rich-upside premium. MON was closer to the print than DIRY at 3 of 4 context offsets (not the registered test). Both ladders were wrong by about the perp's own error 24 h out (the market moved +$52 from 12-30 22:00Z to the print; the perp missed by the same $52): that is a gold move, not a ladder width error.
Silver: the last-6h medians sit +$0.27 to +$0.30 high and the 24 h one -$1.79 (the metal rose 4.4%).
Calibration `outcome - mid` on the context rungs: GOLDD +17.45c at 24 h, then -4.7c, -10.3c, -7.9c in the last 6 h (rung counts 11, 6, 5), SILVERD +42.18c at 24 h; the 24 h sign is the 12-30 -> 12-31 move, one outcome.

## 4. What this changes
- LADDERFAIR-612: 1 of 3 closes done, **unscorable at the registered offsets**. The rule for a second and third close (01-30 month-end, 02-27) needs a different offset set: 360 and 1440 minutes, where MON/DIRY have 2 to 6 two-sided rungs. KXGOLDDIRY is the year-end ladder (its ticker carries the 12-31 close; I did not check whether Kalshi lists another), so the DIRY-versus-MON comparison will likely not repeat before the next year-end and the idea's own kill line (3 closes) is out of reach: I recommend the PM close LADDERFAIR-612 as untestable for DIRY; I have not changed its status.
- No seat, no bot built, no look spent (HO-P6-001 waits for the backfill, about 2027-01-01 12Z, `stats.history.todo`).
- SPREADMR-208 settles 01-01 04:59Z: nothing to score yet.
