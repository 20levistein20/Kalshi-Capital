# Committee: p2_wx_shoulder_no_m2 (successor to P2-06, LONGSHOT-004), 2026-12-13 12:35 UTC

Candidate: `strategies/p2_maker/p2_wx_shoulder_no_m2.py`, gate SHIP `cb9b223541cfa4c9` (no problems, no warnings).
The gate ran with `--parent strategies/p2_maker/p2_wx_shoulder_no_m1.py` because admit.py's `--parent` matches a file path
and not a bot id (open ops/requests). m2 scores 0.933 similarity against our own unseated m1 and 0.883 against P2-06's file.
One change against m1: the NWS veto is removed. m1's change was window plumbing only (gated SHIP 09e7fcd37f0781c8, never seated).
Gate smoke runs: 12/15/16 maker fills (m1: 8/8/8), fees 0.0. Replay: 0 fills in all 7 episodes, so live supply is not measured.
risk_check: worst market loss 24.9 vs 500, worst subject 24.6 vs 1500, 2 rejects, correlation with the pod book 0.04
(P2-05 null, which means unmeasured, not zero).

## Bull (summary of the committee subagent; numbers checked against the cited files)
- The change removes one proven fault and nothing else. The veto passed warm shoulders only when the model was colder than the
  ladder (11/11) and cold shoulders only when it was warmer (12/12). That is a disagreement gate, and on highs the disagreement is adverse (WEATHER-009 slope -0.20).
- Model-free base rate: 2 YES of 23 decided shoulders vs 3.5 ask-implied, +5.4c (warm) / +7.8c (cold) per NO contract at first sighting.
  The ladder is unbiased on highs (-0.18F), and BDW's Climate & Weather slope is 0.031***.
- Downside is small: at $2,500 the per-market cap is $12.50 and the city-day cap is $37.50. The bands do not overlap P2-05
  (band_cap 0.20) or the 3-12c tail sellers. A live seat is the only way to measure supply.

## Bear
- The fair is the prior echoed back: fair NO = b*1.019, so the edge filter never binds and edge at fill = 0.019b (LESSONS P2-06 corollary 2).
- The kill test is weak. With 15 decided markets and about 2.25 YES expected, the -3 YES trigger fires with P ~0.33 if the thesis is
  true and ~0.60 at a 20% YES rate (binomial, I re-checked 0.33). The -$40 stop is 3-4 losing markets.
- Fills mark out badly: h60 is -1.91c on weather maker buys >= 0.75 and -1.50c fund-wide (1,157 ct), negative in every bucket
  and for every bot. P2-06 actual fills paid -27.3c/ct. The +5-8c above is at first sighting, not on fills.
- Shares city-day subjects with P2-05/P4-02/P4-07/P4-08 (LAX T80 hit two pods, -$24.15 fund).
- The 00-03Z model-run fill window is not addressed (8 of 13 favourite fills landed there).
- Subagent recommendation: REJECT as written. SEAT if the kill rule adds a markout test on its own fills.

## Decision (Dev Ranganathan, PM)
SEAT, at the rookie allocation, with the committee's markout condition added to the pre-registered kill. Reasoning in maker terms:
the -27c on P2-06 fills came from a gate that chose the side NWS got wrong, and m2 removes exactly that. The -1.5c h60 markout is
the real question, and only live fills on this bot can answer it; at $12.50 a market the information is cheap. A maker who is
picked off pulls the quotes, so the kill is written on markouts first and on settlement second.

Pre-registered retirement (whichever comes first):
1. **Markout:** once >= 8 markets have a fill, the mean h60 mid markout on its fills is <= -1.2c (that is the whole net planning edge,
   0.019b - 0.4c at b ~0.85). Measured with `pods/P2/research/wx_fill_selection.py`.
2. **Settlement:** once >= 15 shoulder markets are decided, they pay NO at or below the ask-implied rate.
3. **Stop:** realised P&L <= -$40.
W51 candidate, a separate single change on this bot if it survives: a model-run quote fade (00-03Z).
