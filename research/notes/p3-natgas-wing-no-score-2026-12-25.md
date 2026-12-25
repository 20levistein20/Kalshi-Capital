# P3 natgas: scoring the T5 wing-NO rule on the settled weekly KXNATGASW-26DEC2417 (2026-12-25)

Script: `p3-natgas-wing-no-score-2026-12-25.py` (stdlib, `python3 -I`, deterministic); output: `p3-natgas-wing-no-score-2026-12-25.out.txt`.
Measurement only. No bot, no edge claimed. Source rule: section "T5 EXPLORATORY" of `crosstenor-r-20261224-natgas-twin.out.txt`.

## 1. Settlement (connector `get_market`, all `status=finalized`, fetched 2026-12-25T02:10Z)
| rung | T3.099 | T3.199 | T3.299 | T3.399 | T3.499 | T3.599 | T3.699 | T3.799 |
|---|---|---|---|---|---|---|---|---|
| result | **yes** | no | no | no | no | no | no | no |

**Settle bracket: 3.099 < S <= 3.199** (Henry Hub 1-minute close at 5:00 PM EST = 22:00Z on 2026-12-24; the "17" in the ticker is the local hour, not 17:00Z). Every wing rung from 3.199 up resolved NO, so a NO buyer won on all of them.
The exact print is not given by the connector; only the bracket.

## 2. Realised P&L per contract (buy NO at 1 - yes_bid, hold, fee ceil(0.07*100*P*(1-P)) per 100-lot, cents)
The script reproduces the twin note's T5 medians exactly on the first 201 frames (T3.299 yb .130 / D-fit .091; T3.399 .040 / .011). The ledger has since grown to 240 frames, so the table below uses more frames (the later ones have lower yes bids: T3.299 median yb .095, D-fit .065).

| rung | rule-true frames | median yes-bid | median D-fit P | mean realised P&L (c/ct, net of fee) | range |
|---|---|---|---|---|---|
| T3.199 | 9 (of 11) | .380 | .358 | +36.7 | 35.4 .. 38.3 |
| T3.299 | 34 | .095 | .065 | +9.05 | 1.9 .. 15.1 |
| T3.399 | 34 | .020 | .007 | +2.77 | 0.9 .. 5.6 |
| T3.499 | 25 | .010 | .001 | +1.15 | 0.9 .. 1.9 |
| T3.599 | 18 | .010 | .000 | +0.93 | 0.93 |
| T3.699 | 6 | .010 | .000 | +0.93 | 0.93 |

Pooled 126 rule-true rung-frames: +6.21c/ct; mean of per-rung means +8.58c. **These numbers are not an edge estimate.** When NO wins, the P&L is just the yes-bid collected minus the fee, so a positive number is guaranteed by the outcome. The T3.199 line (+36.7c) is the rung nearest the settle and reflects that S landed just below it. The twin note's "3c median net edge" was an expectation under D-fit; one outcome cannot confirm it. Under the note's own probabilities the likelihood ratio of this outcome (D-fit : market) is 1.01 to 1.04 per rung, i.e. the data do not distinguish the two models.
Depth: displayed yes-bid size was about 500 at T3.299+ in 91 to 100% of frames, but only about 6 at T3.199, so a 100-lot is mostly fillable on the far wings and not at T3.199. Fees are charged on the 100-lot basis as asked; size caps were not applied to the P&L.

## 3. Other settled ladders scoreable by the same rule
None. `data/meta/settled.json` has 78 entries and none are natgas. In `data/snaps` (first frame 2026-12-19 23:36Z) the only KXNATGASW event is 26DEC2417. The only KXNATGASMON event is 26DEC3117, closing 2026-12-31 22:00Z, `status=active` per `get_market` (so unsettled). KXNATGASHIGHM/LOWM-31DEC26 are open. The KXNATGASD dailies (21 to 24 Dec) are settled but are the fit input, not a ladder the wing rule applies to. A connector search for KXNATGASW returned 0 events, so no earlier weekly is findable, and none would have frames anyway.
**Scoreable clusters: weekly 1, monthly 0.**

## 4. Verdict
- This is **one cluster**: all frames and all rungs share one settle print, so 126 rung-frames are one Bernoulli draw. **No inference is possible**: it neither supports nor refutes the T5 idea. The result is a null/uninformative, not a win.
- Minimum clusters to read a 3c/ct edge (one-sided 5%, 80% power, sigma = sqrt(p(1-p)) of the NO payoff, each weekly event one independent draw at best): about 414 to 590 weeks at T3.299 (8 to 11 years), 47 to 134 at T3.399, roughly 4 to 68 at T3.499+ (tiny-p rungs, where the normal approximation is poor and the 1c tick floor dominates). Per-rung requirements are not additive across rungs because they are perfectly correlated within an event. Practically: do not expect to read a 3c edge from weekly NatGas settlements at all; any such rule needs a different evidence route (cross-sectional across many commodity weeklies, with cluster-robust errors) or a stronger structural argument.
- Caveat: the D-fit extrapolates beyond the daily lattice and was exploratory when declared. On the full ledger the yes-bid minus D-fit gap (median) is 3.0c at T3.299 (3.9c on the twin note's 201 frames) and 1.3c at T3.399 (2.9c), so the claimed gap shrank as more frames arrived.
