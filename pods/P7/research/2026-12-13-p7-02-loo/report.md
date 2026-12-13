# P7-02 leave-one-out test (2026-12-13)
Written by a P7 researcher subagent (the harness blocked its file write; the PM saved the text unchanged). The PM checked: the ledger fills and the live books it cites match; the LOO numbers come from `p7_02_loo.py` (run with `python3 -B`, reads data/ only).

**Verdict: it fails.** The bot quotes 2c of edge, and its held-out error is about that size or larger. In its own settlement window the error is 3–5× the edge at the anchor spacing where all 3 fills happened. Method: hide each interior anchor, rebuild it with the bot's own `group_fairs`, and compare with its mid. Data: 136 slow snaps, 12-09 01:36 to 12-13 11:00Z, all 10 KXRT films.

| Sample (distinct states) | n | MAE | median | p90 | max | share >2c |
|---|---|---|---|---|---|---|
| All films | 1,917 | 2.7c | 1.9c | 5.8c | 22.7c | 49% |
| In window (ZER only), all at gap 10 | 429 | 3.1c | 2.1c | 7.0c | 15.1c | 51% |

Position: next to the range end MAE 2.8c, deep interior 2.7c. Strike gap: gap 5 and gap 10 both MAE 2.7c, so a minimum edge set by strike gap would not help. Bias is small (−0.6c overall, +0.6c in window): the error is scatter, not a tilt a correction could remove. It is not quote noise: hidden anchors with 1c spreads give the same 2.8c.

**What drives the error: dv, the drop in probability between the two anchors** (in-window MAE / p90): dv <0.10: 1.1 / 2.0c · 0.10–0.20: 2.0 / 3.4c · 0.20–0.30: 3.5 / 6.1c · 0.30–0.45: 4.8 / 9.8c · >0.45: 9.4 / 13.4c.

**Fills** ("fair" is the fair at order time; LOO is in-window MAE / p90 at dv within ±5c of the fill's):
| Fill (UTC) | Order | Fair / edge | Anchors, dv | LOO | Anchors moved with fill? | Mark 12-13 |
|---|---|---|---|---|---|---|
| 12-09 14:24 ZER-35 | Y 25 @ 0.80 | 0.822 / 2.2c | 30–40, 0.37 | 4.3 / 7.0c | Probably: the ladder fell 3.5–10c by 14:52, 40 lost anchor status, wing −12.5c at +28 min; no tape prints | 0.99 |
| 12-09 20:44 ZER-35 | Y 40 @ 0.63 | 0.652 / 2.2c | 30–40, 0.42 | 6.2 / 11.6c | No: only the wing traded (263 lots sold at 0.58–0.59, 21 s before); mid 0.825 at +1.8 h | 0.99 |
| 12-10 15:00 ZER-40 | N 26 @ 0.20 | NO 0.220 / 2.0c | 35–45, 0.30 | 3.9 / 6.3c | Yes: YES sweep on 50 and 55 from +149 s; anchors +6c and +8c by 15:19 (fair 0.78 → 0.87) | NO ≈ 0.05 |

**Reject:** one in the ledger. ZER-40:N marked 10c or more below its 0.20 average at 12-11 17:03, and the last ZER fair dates from 12-10 14:54, so the gate blocked further ZER buys. Working as designed.

**Fix (one change):** required edge = max(0.02, 0.25 × (v1 − v2)), where v1 and v2 are the anchor mids; 0.25 is the in-window p90 of |error|/dv. Below dv 0.10 the 2c edge stands (MAE 1.1c). At the fills' dv it needs 7.5–10.5c, so none of the 3 fills would have been quoted. Quotable in-window wing snapshots drop from 53 to 25.

**Caveats:** the in-window calibration rests on one film (ZER), so re-run the script on each new film. The print tape is incomplete (it lacks the prints that filled fills 1 and 3), so "no anchor prints" is not evidence. Books at the fill ticks are inferred from the nearest 30-min snaps plus the ledger fair.
