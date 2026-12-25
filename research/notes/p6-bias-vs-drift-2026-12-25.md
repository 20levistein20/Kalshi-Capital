# P6: is the daily-ladder "calibration bias" just the underlying's drift? (2026-12-25, Quant P6, bell B)

Question: the event scorer (research/notes/code/p6_ladder_event_scorer.py) shows a +14.4c mean (outcome - mid) on KXGOLDD/SILVERD/GOLDW
ladders 120 min before close (9 events, t +3.39, "unproven"). If that were drift (the metal moved up between the frame and the close, so
"above K" rungs paid), it is exposure, not mispricing. Script: research/notes/code/p6_bias_vs_drift.py (read-only, no fitted parameter,
output p6_bias_vs_drift.out.txt). Bias = mean over two-sided rungs of (settled outcome - mid), cents, frame nearest close - 2 h (+-15 min),
only events whose every recorded rung is in settled.json. Move = settle print (settle_values.json `v`) vs the perp hourly close at the frame.

| event | rungs | bias c | print vs perp at frame | same sign |
|---|---|---|---|---|
| GOLDD 12-21 | 5 | +16.3 | -0.040% | no |
| GOLDD 12-22 | 6 | -2.4 | +0.221% | no |
| GOLDD 12-23 | 5 | +31.7 | +0.489% | yes |
| GOLDD 12-24 (half session) | 10 | +8.3 | -0.000% | no |
| SILVERD 12-21 | 4 | +12.3 | -0.012% | no |
| SILVERD 12-22 | 4 | +22.5 | +0.778% | yes |
| SILVERD 12-23 | 5 | +33.8 | +0.969% | yes |
| SILVERD 12-24 | 7 | +4.4 | +0.146% | yes |

Result: sign agrees on 4 of 8 events (a coin). The bias is positive on 7 of 8 events, but the events are four trading days (gold and silver
share the day), so the independent unit is 4: day means +14.3 / +10.0 / +32.8 / +6.4, mean +15.9, sd 11.6, t about 2.7 on 3 df (p about 0.07).
Drift does NOT explain it, and four days cannot prove it either. Candidate mechanisms I did not test (selection of two-sided rungs; the perp's
+$1-2 premium to its ref moving the apparent level; a common-factor day effect): all need more days. Per the scorer's own rule the verdict is
`unproven`; 80% power for +2c needs about 320 events. Not a seat candidate, no bot built.

Also checked today (public reads only): KXPLATINUMH-26DEC2512 returns 404 (no hourly platinum event over the holiday; the search shows only the
monthly HIGHM/LOWM), and scorer runs on KXPLATINUMH/KXPALLADIUMH give 0 scored events: the recorder's close frames have not started (they begin
at the next engine restart per Engineering). settled.json holds no metal PATH market yet (only D, W and EVENT series), so the rule certainty of
TRIGBARRIER-611 still cannot be checked against a settled outcome before the 12-31 close.

Re-run after 12-31 22:00Z (adds the MON/DIRY/HIGHM/LOWM settles) and when hourly metal frames exist.
