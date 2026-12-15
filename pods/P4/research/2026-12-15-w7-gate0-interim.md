# WEATHER-007 Gate 0, interim read (2026-12-15, P4 researcher)

Script `w7_gate0.py`, output `w7_gate0.out.txt` (run 2026-12-15T01:52Z). Kalshi-only; one frame per ladder; outcomes used only for scoring. **This is an interim read on 24 of 300 city-days, not the Gate 0 decision.** Previous read: `2026-12-13-w7-gate0-interim.md`.

## Headline
**The gated (primary) sample did not grow, so the primary numbers are unchanged.** The archive now has 224 frames (it had 166), but none of the new frames adds a scoreable D-1 19:00 LST city-day yet:
- **Dec 12 and Dec 13.** These events have no frame within ±90 min of their D-1 evening anchor. The data branch has no snaps for Dec 12, and the Dec 13 frames start at 06:00Z, after the outage. The Dec 11 frames end at 16:41Z.
- **Dec 14 and Dec 15.** These events have complete primary-anchor ladders: 13 events, listed as "D-1 19:00: no outcome yet". None of them is settled. Kalshi `get_market` and `get_event_odds` showed them `active` with an empty `result` at 01:51Z on Dec 15.
- **Dec 13's new outcomes.** They enter only the secondary anchor (D0 08:00 LST), which is not part of the gate.

**Shelve verdict (mechanical, primary): the shelve condition is met on every branch.** It is unchanged from Dec 13 and remains INTERIM.

## Data and n
- **Frames.** 224, from 12-01T23:08Z to 12-15T01:22Z, by day: Dec 1: 2, Dec 2: 10, Dec 9: 44, Dec 10: 48, Dec 11: 33, Dec 13: 36, Dec 14: 48, Dec 15: 3.
  - The Dec 1–2 frames come from the data-branch history (blob-less bare clone, `git log --diff-filter=A -- snaps/`).
  - The branch history holds no snaps for Dec 3–8 or Dec 12, so the "full archive" contains no further back-fill.
- **Primary sample (D-1 19:00 LST, ±90 min): 24 city-days over 4 dates.**
  - By date: Dec 2 (6), Dec 9 (4), Dec 10 (7), Dec 11 (7).
  - By city: CHI 4, DEN 4, LAX 4, AUS 3, MIA 3, NY 3, PHIL 3.
  - It is identical, row for row, to the Dec 13 run.
- **Outcomes (primary).** All are Kalshi-final: settled.json, settled_day.WINS, or Kalshi `get_market` result=yes. None are provisional.
- **New this run.** Seven Dec 13 results read with `get_market` (status finalized, result yes, fetched 2026-12-15T01:51:45Z) and added to MANUAL:
  - AUS → B62.5
  - CHI → T44
  - DEN → B36.5
  - LAX → B68.5
  - MIA → B81.5
  - NY → B55.5
  - PHIL → B54.5
- **Excluded (primary).**
  - Every KXHIGHT event (no complete KXHIGHT ladder near the anchor).
  - Dec 9 NY, MIA and PHIL (no frame near the anchor).
  - Dec 2 AUS (incomplete ladder).
  - Dec 1, 8, 12 and 13 (no D-1 evening frame).
  - LAX Dec 15 (the latest frame, 01:22Z, is more than 90 min before its anchor).
  - The Dec 14 and Dec 15 core events (no outcome yet).

## Numbers, primary anchor (the gate)
- **Modal bracket gap.**
  - Overall: the modal bracket won 15 of 24 (hit rate 0.625) against a mean normalised modal mid of 0.542. The gap is **+8.3c**, with a date-clustered 90% CI of [+1.5c, +17.6c].
  - Per date: Dec 2 +16.7c, Dec 9 +21.8c, Dec 10 −0.4c, Dec 11 +2.1c.
  - From Dec 10 (Gate 0's declared window): +0.8c (n 14, 2 dates, CI [−0.4c, +2.1c]).
- **Top terciles.**
  - σ_mkt (≥ 1.36°F): n 8, 4 hits, mean modal mid 0.456, gap **+4.4c**, CI [−22.9c, +31.8c], 4 dates.
  - |Δμ_mkt| (≥ 0.44°F): n 5, 3 hits, mean modal mid 0.563, gap **+3.7c**, CI [−5.7c, +41.5c], 2 dates.
- **Width.**
  - Mean z² is **1.053** (CI [0.431, 1.725]) against 1.183 expected if calibrated. Mean z is +0.002.
  - Two city-days have |z| > 2: CHI Dec 10 at +3.22 and AUS Dec 11 at +2.16.
- **PIT, outer two deciles.** Ladder mids 4 and fitted normal 6, against 4.8 expected. There is no clear U-shape.
- **Six-bracket Brier.** Market 0.507; fitted normal σ×1 0.509, ×1.25 0.540, ×1.5 0.574, ×2 0.640. Every widening is worse than the market.
- **Tails versus mid.**
  - Both tails: YES won 2 of 48 (0.042), against a mean normalised mid of 0.048 and a mean YES ask of 0.053.
  - Brackets with mid ≤ 0.12: YES won 2 of 87 (0.023), against 0.026 and 0.032.

## Mechanical Gate 0 read
From the script:
- **Gap branch.** Overall gap +8.3c ≥ −2c: True. Top-tercile gaps (σ +4.4c, |Δμ| +3.7c) all ≥ −3c: True.
- **Width branch.** Mean z² 1.053 ≤ 1.3: True.
- **SHELVE condition met: True.**
- **Status.** Sample 24/300 city-days; today 2026-12-15 against 2027-01-15. INTERIM, not the decision.

## Secondary anchor (D0 08:00 LST, reported only, not gated)
This anchor gained the seven Dec 13 city-days: n went from 21 to 28 over 4 dates (Dec 9, 10, 11, 13, 7 each).

| Metric | Dec 13 run (n 21) | This run (n 28) |
|---|---|---|
| Modal gap, all | +8.4c [−5.7c, +22.4c] | **+9.5c** [−4.6c, +20.1c] (19 of 28 hits, 0.679 vs mid 0.583) |
| From Dec 10 | −1.0c (n 14) | +3.7c (n 21, 3 dates, CI [−5.8c, +13.2c]) |
| Top tercile σ_mkt | −7.0c (≥ 1.20°F, n 7) | +8.9c (≥ 1.11°F, n 10, CI [−3.0c, +26.7c]) |
| Top tercile \|Δμ_mkt\| | +7.0c (n 5) | +7.0c (n 5, unchanged: Δμ is n/a for Dec 13) |
| Mean z² (expected) | 1.141 (1.223) | 1.213 (1.233), CI [0.905, 1.488], \|z\|>2: 3 |
| Brier: market / σ×1 / ×1.25 / ×1.5 / ×2 | 0.503 / 0.503 / 0.522 / 0.548 / 0.605 | 0.521 / 0.519 / 0.531 / 0.551 / 0.601 |
| Both tails, YES won | 2/42 (0.048; mid 0.042, ask 0.048) | 3/56 (0.054; mid 0.042, ask 0.048) |
| Mid ≤ 0.12, YES won | 3/80 (0.037; mid 0.023, ask 0.028) | 4/108 (0.037; mid 0.022, ask 0.028) |

**Dec 13 itself.** The modal bracket won 5 of 7 against a mean modal mid of 0.583, a gap of +13.1c. The misses:
- DEN: modal B34.5 at 0.631; winner B36.5 (z +1.58).
- PHIL: modal B56.5 at 0.718; winner B54.5 at 0.099 (z −2.35).

On the secondary anchor, the fitted normal at σ×1 now scores marginally below the market (0.519 vs 0.521), and every widening is still worse. The secondary sample also shows no overconfidence.

## How this changed from the 24-city-day read
- **Primary/gated.** Nothing changed: same 24 city-days, same numbers, same SHELVE verdict.
- **Secondary.** It is 7 city-days larger. Its σ-tercile gap flipped from −7.0c to +8.9c, and mean z² moved up to 1.213, still below the 1.233 calibrated expectation.

## Could not verify / caveats
- **Dec 14 and Dec 15 are unsettled.** Their 13 primary ladders (7 Dec 14 and 6 Dec 15) are built, but none can be scored until Kalshi finalises them.
  - I checked these directly and found them active with an empty result: AUS-26DEC14-B54.5, NY-26DEC14-B65.5, all of KXHIGHTMIN-26DEC14 and all of KXHIGHCHI-26DEC15.
  - I did not query the other Dec 14/15 events, but none of their LST days had ended at the 01:52Z run.
  - The next run after Dec 14 settles should take the primary sample to 31 city-days over 5 dates.
- **Market-decided fallback.** It cannot fire in practice. The engine drops each event from the snapshots at close (for example, the last frame holding Dec 13 NY is `2026-12-14/0441`, before its LST day ends at 05:00Z), so a frame after the day ends never exists. Outcomes must come from settled.json, WINS or Kalshi `get_market`. I did not change the script for this.
- **Sample size.** It is still 4 dates for the gate, with correlated outcomes inside each date. Dec 2 and Dec 9 precede the declared window and carry most of the positive primary gap; inside the window the primary gap is +0.8c on n 14.
- **Fit quality.** DEN Dec 11 (fit RMSE 3.97c) and DEN Dec 2 (3.11c) fit a normal poorly on the primary anchor. AUS Dec 13 (3.02c) fits poorly on the secondary.
- **Coverage.** KXHIGHT cities remain absent from the primary sample.

## Implications (unchanged)
- **P4-07 (ladder maker).** There is no sign that the modal mid is too high; nothing supports skewing quotes toward selling the mode.
- **P4-08 (tail NO maker).** The tail counts (2 YES on the primary, 3 on the secondary) are far too few to confirm or reject longshot overpricing. No edge claim follows.
