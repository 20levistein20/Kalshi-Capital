# OVERREACT-838 on Kalshi's own months of hourly history (quant P8, 2026-12-26)

**Question (the idea's pre-registered K1, rule unchanged):** at 12-20 h before the close, is the quoted width (probit sd) of the AAA day-ahead ladders KXAAAGASD / KXDIESELD narrower than the realised error of the centre against the print, by enough to pay the outside bracket? The recorded run had 3-5 dates (INCONCLUSIVE). Same code path, now on `engine.panel.history_frames` + `panel.prints`.

**Run:** `python3 -I research/notes/p8-838-history-width-2026-12-26.py` (output beside it; reads `data/` only). Tried: 3 variants (V0 pre-registered, V1 decision frame, V2 sd floor 0.30c), all printed.

**Stated differences from the recorded run:** a frame is one closing bid/ask per hour (a quote can be stale; 15% of fitted rungs at the decision frame had no trade that hour); sizes are unknown, so **K2 (>= 25 contracts at the ask) is untestable here** and the recorded 0.5-25 contract depth stands; the target is the exact 4-dp print.

**Result (98 dates, 162 events, Aug 25 to Dec 19; holiday dates 11-26..29 excluded):**
- Date-level mean z^2: V0 **2.21**, V1 2.17, V2 2.21; 90% date bootstrap **[0.82, 4.04]**; median **0.42**.
- It is three dates: 09-09 gas (print +6.1c off a 0.66c-sd centre, z^2 86), 12-18 diesel (+3.96c off 0.42c, z^2 87) and 09-11. They carry **65%** of the sum; without them the mean is **0.80**. Halves: 1.91 [0.78, 3.76] then 2.50 [0.55, 6.02], median 0.48 / 0.34. A typical day's ladder is honest or slightly wide; the excess is fat tails on regime-turn days.
- Pre-registered K1: SUPPORTED needs mean >= 2.0 and lower bound >= 1.3 (mean met, bound **not**); KILL fires on a lower bound under 1.0 (**0.82 fires**). Literal verdict: **K1 killed**. Honest reading: tails are real, the bootstrap bound is wide because of three dates, and nothing tradable follows (below).
- The outside bracket at the decision frame (NO at the strike below the centre + YES at the next strike, asks, 100 lots, real fee): 97 dates, hit rate 0.701 vs mid-implied 0.690, **net -0.068 per $1 pair, 90% bootstrap [-0.134, -0.003]**, 55 of 97 dates positive, first half -0.042, second -0.092. Mean wall (fee + two half-spreads) 0.076, so the extra tail hits barely cover half the wall.

**Check:** a blind subagent re-derived the statistic from the panel without reading my files. First pass disagreed (94 dates, mean 1.38): my fit rule `spread <= 0.04` dropped rungs whose float spread was 0.04000000000000004 (it excluded diesel 12-18, the 87 date). With a 1e-9 tolerance mine equals theirs: 98 dates, 162 events, mean 2.17 / 2.21 (theirs 2.170), top dates identical, holiday exclusion identical.

**Reading:** the width idea is a tail-risk story with a median that points the other way; with the wall at 7.6c per pair and depth of 0.5-25 contracts it is not a bot. No seat, no edge claimed. Reopen only on recorded frames with displayed size and 20+ more dates, or a tail-selecting rule stated before it is run (the largest misses were all days the ladder sat on a 0.4-0.7c sd).
