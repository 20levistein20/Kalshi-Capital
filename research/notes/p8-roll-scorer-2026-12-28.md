# P8 pre-registered scorer for the 12-28..12-30 roll tests (written before any 12-28 frame exists)

Script `p8-roll-scorer-2026-12-28.py` (read-only, `python3 -I`, usage in its docstring: `... 2026-12-28 2026-12-29`). Rehearsal output on 12-23/12-24: `p8-roll-scorer-2026-12-28.rehearsal.out.txt`.
Blind check: `p8-roll-scorer-blind-2026-12-24.{py,out.txt}`, a Sonnet subagent writing from the spec alone (it never opened my script). Every bias, mean|e|, median|e|, win count, daily median basis, forecast and verdict matches mine to the printed digits; only print order and wording differ.

## Why it exists
MAKER-817/818 and OVERREACT-812 registered tests for 12-28..12-30 (WTI roll shift vs trailing median vs zero; natgas 12-28; Brent 12-30) but no script that scores them. Left to the day, the scorer's definitions (rung filter, window, abstain rule, tie rule) would be chosen after seeing the frames. This freezes them now. Definitions are those of `p8-roll-basis-model-2026-12-24.py` (same-frame basis b = ladder centre - perp ref from `p8-session-basis-log`, S = b/g(w), predictors zero / A trailing 24 h median of b / B g(w) x trailing 24 h median S, >= 8 earlier frames else abstain).

## Fixed verdict lines (not tuned; no variant was run)
1. WTI rule A (MAKER-818): KILL the roll model if the pooled median |e_B| >= median |e_A| over scored target frames.
2. WTI rule B (MAKER-818): KILL if |median b| < 0.05 on every target day that has frames.
3. Natgas (OVERREACT-812): KILL if the 12-28 median b <= -0.04.
4. Brent (OVERREACT-812): KILL if the 12-30 median b <= -0.25.
Mean |e|, win counts and bias are printed as context and decide nothing.

## Rehearsal (12-23 + 12-24, plumbing only; the forecast there reuses 12-24 frames, so it is not a test)
- Scored 65 Brent, 74 natgas, 64 WTI frames (0 abstained). Mean |e| zero / A / B: Brent 0.524 / 0.064 / 0.054, natgas 0.068 / 0.0096 / 0.0051, WTI 0.0795 / 0.0456 / 0.0435.
- **Rule A is a tie on WTI at these weights: median |e_B| 0.03814460 vs median |e_A| 0.03813248, a 1.2e-5 gap, so the strict rule prints KILL while B has the lower mean (0.0435 vs 0.0456) and wins 40 of 64 frames.** At w about 0.10 the shift is 0.10 against a noise sd of 0.065, so the median rule cannot separate the two. On 12-28/12-29 the shift is about 0.19-0.21 (about 3 sd of the same-frame noise), so the rule should have power; if it again ties within 1e-3 I will report it as a tie and not as a kill or survive, and say so before reading the rest. The rule text above is unchanged.
- Rule B survives (WTI median b +0.068 and +0.090, both over 0.05); natgas and Brent lines print n/a (not target days).

## Limits
Two days, one roll, same-day ladder fits only (>= 5 rungs, perp open): if the 12-28 WTI ladder never has 5 rungs in the 0.03-0.97 / spread <= 0.05 filter the scorer prints NOT YET and nothing is scored. Frames within a day are correlated, so counts are descriptive. No edge is claimed; this scores a fair-value input, nothing is traded on it.
