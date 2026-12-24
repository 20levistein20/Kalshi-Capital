# OVERREACT-813 forward window: interim read, 12-22 and 12-23 settles (Quant P8, 2026-12-24 14:37-15:0xZ, bell E)

Interim only. The registered decision is on 2027-01-15 and needs at least 20 qualifying subject-days; this read has 7.
Nothing is seated, claimed or changed by it.

**Files:** `overreact-813-forward-interim-2026-12-24.py` (rule copied from the idea file, not re-tuned), `.out.txt`,
`overreact-813-forward-outcomes.json` (8 connector `get_market` results, read 2026-12-24 about 14:39Z; `settled.json`
held none of the qualifying rungs: for these events it keeps only YES rungs).

## The registered rule on the forward window (scored as written)
Ten perp-anchored daily events closed 12-22 00:00Z to 14:12Z on 12-24 (Brent, copper, gold, natgas, silver on 12-22 and 12-23;
the 12-24 ones close later today). Decision frame for every one: 17:46Z, 4.22 h before the 22:00Z close.

| rung | YES bid (size) | NO ask | z | result | net |
|---|---|---|---|---|---|
| KXBRENTD-26DEC2217-T93.00 | 0.03 (15) | 0.97 | +1.75 | NO | +2.79c |
| KXCOPPERD-26DEC2217-T5.50 | 0.03 (1) | 0.97 | +1.12 | NO | +2.79c |
| KXCOPPERD-26DEC2317-T5.50 | 0.06 (506) | 0.94 | +1.51 | **YES** | **-94.40c** |
| KXGOLDD-26DEC2217-T3620 | 0.03 (527) | 0.97 | +1.48 | NO | +2.79c |
| KXGOLDD-26DEC2317-T3639 | 0.03 (703) | 0.97 | +2.98 | NO | +2.79c |
| KXGOLDD-26DEC2317-T3629 | 0.09 (216) | 0.91 | +2.34 | NO | +8.42c |
| KXSILVERD-26DEC2217-T41.75 | 0.03 (0.01) | 0.97 | +1.29 | NO | +2.79c |
| KXSILVERD-26DEC2317-T42.25 | 0.07 (40) | 0.93 | +2.26 | NO | +6.54c |

**8 contracts on 7 subject-days, NO won 7 of 8, pooled -8.19c per contract** (mean of subject-day means -10.16c).
Natgas 12-22/12-23 and Brent 12-23 had no qualifying rung. Against the pre-registered kill line (+1.0c and a positive
lower bound once n >= 20 subject-days) this is running on the wrong side, but 7 subject-days is noise: one 6c wing
paying out is exactly what a calibrated 6c wing does about 1 time in 17.

**Checked:** a Sonnet subagent re-implemented the rule from its text without opening this script: same 8 rungs, same 7
events, pooled -8.1862c, mean of event means -10.1564c (matches to 4 dp). It flagged two rungs whose YES bid could not
fill one contract (silver 12-22 size 0.01, copper 12-22 size 1); the rule has no size filter, so they stay in as written.

## A flaw in the rule's centre (found here; the rule is not changed)
The registered centre is "perp ref at the decision time" but the code (copied from the 813 author's script) uses the
last END-labelled **hourly candle close**, which at a 17:46Z frame is the 17:00Z close, 46 minutes stale. Measured at the
decision frames (frame `perps[...]['ref']` vs the 17:00Z candle close): staleness +8.7 bp Brent 12-22, -19.2 / +42.5 bp
copper, -22.5 / +45.5 bp gold, -56.8 / +57.9 bp silver (12-22 / 12-23). That is 0.4 to 1.0 of the horizon s.d. it divides by.

The one loss is that error. KXCOPPERD-26DEC2317-T5.50: the 17:00Z close was 5.4488, the 17:46Z frame ref 5.4720
(tape 17:46:48Z bid/ask 5.4709/5.4725); the z the rule saw was +1.51 (normal P above 0.065), the z on the frame's own
ref is +0.82 (P 0.20, against a YES mid of 0.08). The ladder centre at that frame was 5.4672, 0.13 s.d. below the live
perp, so the ladder had already moved with copper; this was a stale input, not a ladder-vs-perp basis. After the
frame copper rose another 1.15 s.d.-units to 5.5108 at the 22:00Z candle close: an ordinary move. (Subagent diagnosis,
`perp_tape` rows and frame refs re-read by me; copper's ladder sits 11-13 bp under the perp mid all day on both days,
gold and silver 1-9 bp, so copper carries the largest standing basis but it was not the cause.)

**Post-hoc diagnostic, no evidence:** with the frame ref as centre, 7 of the 8 selected rungs still qualify and the copper
12-23 loser does not. This was computed after the outcomes were read, and only re-checks rungs the registered rule
selected (a fresh-centre rule could also select rungs the stale one missed; their outcomes were not read), so it says
nothing about a fresh-centre rule's edge.

## Registered now, before its data exists (OVERREACT-813-F, scored alongside the original, never instead of it)
Same rule with one change: centre = the decision frame's own perp `ref` x the series scale (`perps['P:<perp>']['ref']`),
not the last hourly close. Window: events whose decision frame is after 2026-12-24 15:00Z (the first is the 12-24 22:00Z
Brent/natgas closes, decision frame about 17:46Z today; metals close 18:45Z today, decision about 14:45Z, so excluded).
Same kill lines as 813 (20 subject-days, +1.0c pooled and a 90% subject-bootstrap lower bound above 0), evaluated
2027-01-15. Both rules get reported; the original keeps its name and its losses.

## Also for the desk
- Checked the seated maker: `p8_perp_ladder_maker_m1` (P8-04) takes its centre from the live quote, line 52
  `S = q['ref'] / cs` (fallback `ctx.perp_mid`), and only its vol from hourly candles (line 58), so it does not carry
  this error. Any new P8 model must do the same: an end-labelled candle close is not "now".
- For the paper bar: even if 813 cleared its line, capacity at the touch was 0.01 to 703 contracts per rung here, cents
  per contract: a few dollars a day.
