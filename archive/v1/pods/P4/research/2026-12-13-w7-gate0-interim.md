# WEATHER-007 Gate 0, interim read (2026-12-13, P4 researcher)

Script `w7_gate0.py`, output `w7_gate0.out.txt`. Kalshi-only; one frame per ladder; outcomes used only for scoring. **This is an interim read on 24 of 300 city-days, not the Gate 0 decision.**

## Data and n
- **Frames.** 166, from 12-01T23:08Z to 12-13T20:05Z. The Dec 1–2 frames came from the data-branch history.
- **Primary sample (D-1 19:00 LST, ±90 min).** 24 city-days over 4 dates: Dec 2 (6), Dec 9 (4), Dec 10 (7), Dec 11 (7). All seven core KXHIGH cities are covered.
- **Outcomes.** All are Kalshi-final: 13 from settled.json, 1 from settled_day.WINS and 10 from `get_market`. None are provisional.
- **Excluded.**
  - Every KXHIGHT event: the frames never hold a complete KXHIGHT ladder near the anchor.
  - Dec 9 NY, MIA and PHIL: the archive starts 96 min after their anchor.
  - Dec 2 AUS: incomplete ladder.
  - Dec 8, 12 and 13: no D-1 evening frames (archive gap, then the outage).

## Numbers (primary anchor)
- **Modal bracket gap.**
  - Overall: it won 15 of 24 (0.625) against a mean normalised mid of 0.542. The gap is **+8.3c**, with a date-clustered 90% CI of [+1.5c, +17.6c].
  - Per date: +16.7c, +21.8c, −0.4c, +2.1c (Dec 2, 9, 10, 11).
  - From Dec 10 (Gate 0's declared window): +0.8c (n 14, 2 dates).
- **Top terciles.**
  - σ_mkt ≥ 1.36°F: +4.4c (n 8, CI [−22.9c, +31.8c]).
  - |Δμ_mkt| ≥ 0.44°F: +3.7c (n 5, Dec 10–11 only, CI [−5.7c, +41.5c]). Δμ is n/a for Dec 2 and 9 (archive starts >3 h after the open).
- **Width.**
  - Mean z² is **1.053** (CI [0.431, 1.725]) against 1.183 expected. Two city-days have |z| > 2: CHI Dec 10 at +3.22 and AUS Dec 11 at +2.16.
  - PIT outer two deciles: 4 on the ladder and 6 on the fitted normal, against 4.8 expected. No clear U-shape.
- **Six-bracket Brier.** Market 0.507; fitted normal σ×1 0.509, ×1.25 0.540, ×1.5 0.574, ×2 0.640. Widening only hurt.
- **Tails.**
  - Both tails: YES won 2 of 48 (0.042), against a mid of 0.048 and a YES ask of 0.053.
  - Brackets with mid ≤ 0.12: YES won 2 of 87 (0.023), against 0.026 and 0.032.
- **Secondary anchor (D0 08:00 LST, not gated).** n 21 over 3 dates. Gap +8.4c, CI [−5.7c, +22.4c]. σ tercile −7.0c (n 7). Mean z² 1.141 against 1.223 expected. Brier: market 0.503, widened normals worse (0.522–0.605).

## Mechanical Gate 0 read
Both branches of the shelve rule are met:
- overall +8.3c ≥ −2c, and both top terciles ≥ −3c;
- mean z² 1.053 ≤ 1.3.

The interim read is therefore "shelve": the ladder does not look overconfident. The decision waits for 300 city-days and 2027-01-15.

## Caveats
- **Sample.** Only 4 dates, with correlated outcomes inside each date. The CIs rest on 4 clusters, and the 2-date subsets have no meaningful CI.
- **Pre-window dates.** Dec 2 and 9 precede the declared window and carry most of the positive gap.
- **Fit quality.** DEN Dec 11 (fit RMSE 3.97c) and DEN Dec 2 (3.11c) fit a normal poorly.
- **Outage.** The outage cost both the Dec 12 and Dec 13 reads.
- **Coverage.** KXHIGHT cities are absent from the sample.

## Implications
- **P4-07 (ladder maker).** There is no sign that the modal mid is too high; if anything the mode won more often than priced. Nothing here supports skewing quotes toward selling the mode.
- **P4-08 (tail NO maker).** Tails resolved YES slightly below their ask, but on only 2 YES events, and not in P4-08's 3–12c band. That cannot confirm or reject longshot overpricing, and no edge claim follows.
