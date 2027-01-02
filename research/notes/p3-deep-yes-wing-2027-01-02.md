# KXNATGASD deep YES wing, the mirror of P3-05 (Quant P3, 2027-01-02 bell A)

**Question.** The lead table's rows 8 and 12 on KXNATGASD (YES at 90-98c, 12 h and 1 h out) had no file. Is the YES wing a second
mechanism, or the other half of P3-05's deep-favourite cell?

**cell.py** (`--series KXNATGASD --band 90-98 --side yes --h 0.5-1.5 --tried 798 --placebo KXWTI`, in sample, hold-out never opened):
+1.73c a close day, t 2.59, 2 losing of 54 days, worst -23.0c, halves +1.76c / +1.71c. Mirror (NO 2-10c, P3-05's cell) +1.79c, t 1.88.
WTI placebo -2.23c. 2 h +1.36c (t 1.55), 3 h +0.06c, 6 h +1.74c (t 0.78): a one-hour cell. Recorded books: 7 events, -1.77c a day,
1 loss (12-23, -29.6c). Scan bar t 3.84: a LEAD, not evidence.

**Blind re-derivation** (Sonnet subagent, panel readers at default, never opened cell.py): history +1.67c, t 2.51 on 54 days, 2 losing
(09-24 -23.0c, 10-29); recorded frames -1.31c on 7 days (1 loss, 12-23); combined +1.33c, t 1.88, second half t 0.74. Mirror
combined +1.82c, t 2.21, 1 loss in 60. Same sign and size as cell.py; the frame choice differs on recorded books (38-58 min out).

**Reading.** Two-sided (+1.73c / +1.79c) is what a ladder too wide for the move left looks like, so this is the SAME mechanism
as P3-05 and P3-03, not a second one; the desk still has one. The tail is fat: one loss is about 55 wins, and a gas spike or drop
through the lowest strike loses on both wings of one event, so the event cap is shared (held cost counts :Y and :N).

**File.** `strategies/p3_natgas/p3_natgas_deep_no_m1.py` (mutant m1 of P3-05: the only change is the YES wing, mid 0.90-0.97,
ask <= 0.975, same $20 event cap). Gate: SHIP (`--parent P3-05`). NOT seated. On the board as FW-P3-003.
Not done: the mutant's own `--mode history` timed out at 10 min (the parent's finished: 47 close days, +20.36, t 1.98; fine: 4 close
days, +3.29), so no replay number is quoted for the mutant. Hold-out looks spent: 0 (power at the in-sample mean is about 2.8 t
on 62 hold-out days, below 3.02: not worth a look).
**Kill:** 20 forward close days not above 0 after fees, or a forward loss over 3x the mean win, or displayed YES size under 50 on 10 events.
