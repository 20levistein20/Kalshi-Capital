# PASSTHROUGH-413: AAA diesel ladders on the history sample (2026-12-26)

**Question.** Do KXDIESELD (daily) or KXDIESELW (weekly) leave (A) a fee-surviving mispriced price cell, or (B) a day-ahead centre that a simple forecast of the next AAA print beats? Unit = close day. Extra (C): does the lagged KXDIESELFUTURE change add information?

**Pre-declared method (script docstring, written before the first run).** Hourly history frames: closing best bid/ask, **sizes unknown**, no perps, fills assumed at the touch. (A) 8 ask cells × YES/NO; net = payout − price − taker fee at C=30; day-mean per close day; one-sided sign-flip test; Bonferroni over the 80 cells with ≥5 days; a lead needs ≥20 days, p_bonf<0.05 and net positive in both halves. (B) centre = where the mid crosses 0.5; naive (i) last print known by its settle time; (ii) that plus lag × trailing 5-day mean change; paired sign-flip on squared error, Bonferroni N=10. A skew check on zero-loss cells was added after the first run, labelled so in the script.

**Results.**
- Sample: 69 daily and 10 weekly events have frames (candles start 2026-10-12); 51 daily and 7 weekly have none. The 24h daily cell is empty. 50 of 130 cells (mostly weekly) have under 5 days and are untested.
- (A) 80 cells tested; 11 (14%) are positive in both halves, 2 have p_bonf<0.05. One met the declared lead rule: daily h=3 NO at 95–99c, 55 days, +1.80c/ct, **0 losing days**, p_bonf 0.004. It is a skew artefact: calibrated prices would have lost 1.4 of its 75 rungs, and the nested-ladder probability of no loss in 55 days is 0.29. The other (h=3 YES 90–95c, 13 days, +7.62c, no losses) has null p 0.33. **Final leads: 0.** Most 10–50c cells lose 6–28c per contract; the 1–5c wings lose 0.5–1.7c (the fee).
- (B) Ladder centre vs print, n=62/62/57/47 at 12/6/3/1 h: RMSE 0.63/0.59/0.55/0.17c, bias +0.12/+0.08/+0.09/−0.01c. Naive (i): RMSE 2.3–2.5c, bias −1.7 to −1.9c (prints fall ~1.8c a day). Naive (ii): RMSE 0.97–1.16c, bias ≈ −0.1c. The ladder was closer on 44–59 of 47–62 days at every horizon (paired p<0.0001, passes Bonferroni). **No naive forecast beats the ladder.** Caveats: the sample shrinks near close (22 of 69 events lack a valid crossing at 1h), and 0.17c is inside the 0.5c strike lattice. Weekly: n=6 at 24h (RMSE 0.53c vs 1.54c for (ii), p 0.41), n≤2 beyond; untestable.
- (C) **Untestable.** The perp candle file holds 14 days (2026-12-10 to 12-24), not 69 (those are market candle days). With a 7-day lag only n=2 events qualify (1 fit, 1 out of sample).

**Verdict.** Measured null. The diesel ladders are calibrated to within fees on this sample and the centre is far more accurate than extrapolating published prints. No lead, no seat.

**What would reopen it.** (1) Recorded frames with depth, 60+ close days, a cell with real losses and p_bonf<0.05 in both halves. (2) A next-print source the ladder lacks (AAA intraday, ULSD wholesale with ≥30 out-of-sample days). (3) ≥20 weekly close days (about five more months).


