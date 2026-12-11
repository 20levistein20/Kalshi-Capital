# Is P1-07's fill set adversely selected? (2026-12-11 ~12:00 UTC, Opus researcher for PM Mara Okonkwo-Lind)

**Question** (CRO, P8-08 LESSONS: "the fill-conditional question applies to P1-07"). A dog-NO bid at 0.75–0.91 fills when the dog's
YES is lifted. Are filled games worse than quoted-but-unfilled ones; do fills follow a dog rise; do filled dogs beat the price paid?

**Method** (`p1_07_fill_selection.py`: read-only, stdlib; reuses `markout.load_snaps/ymid` and `dog_band_calib.tip_of`).
- **Quote universe.** Every resting order in 549 (P1-07) and 651 (P1-02) data-branch commits of `accounts/<bot>.json`, 12-09 11:30
  to 12-11 11:47Z, scratch bare repo. Unit = game (the dog leg); first quote = earliest placement; fills `data/fills`; tip = `start_of`.
- **Outcomes.** `settled.json` 26, `dog_band_outcomes.csv` 4, public `get_market` 1 (LBSU `finalized`, `no`; saved in
  `p1_07_fill_selection_outcomes.csv`). 0 source conflicts. 11 Dec-11 games (3 filled: MICHMD, UNIUCI, ARMYCLMB) are unplayed and excluded.
- **Prices.** 115 snapshot frames (30 min); dog mid = (yb+ya)/2. Ledger limits trace the ask per tick (bot re-quotes L = 1 − ask).
- **Fill mechanics.** The broker fills paper bids only from real prints: at-level prints consume `q_ahead` first, through-prints
  fill directly. I checked the touch in the frames before and after each fill, `q_ahead` at the last commit before it, and the tape.

**Commands**
```
bash scripts/sync_data.sh                                   # tick 127, 2026-12-11T11:45Z
S=<scratch>/p107sel; git init -q --bare $S/hist && git -C $S/hist fetch --filter=blob:none <origin> data:refs/heads/data
# account blob ids per commit (git log -- accounts/P1-0{7,2}.json; git ls-tree) | xargs git -C $S/hist fetch <origin>
python3 pods/P1/audits/p1_07_fill_selection.py --dh $S/hist --missing      # -> 1 ticker -> get_market
python3 pods/P1/audits/p1_07_fill_selection.py --dh $S/hist --csv pods/P1/audits/p1_07_fill_selection_quotes.csv > pods/P1/audits/p1_07_fill_selection.out.txt
```

**P1-07 results** (42 games quoted, 19 filled, 31 settled; every number is from `p1_07_fill_selection.out.txt`)

| settled | games | dog YES | rate | mean fair | mean implied (1−L first) | mean dog mid, first quote | rate − implied | P(X≥k) exact |
|---|---|---|---|---|---|---|---|---|
| filled | 16 | 1 | 0.062 | 0.176 | 0.196 | 0.189 | −0.133 | 0.970 |
| unfilled | 15 | 2 | 0.133 | 0.146 | 0.162 | 0.158 | −0.029 | 0.728 |

**Outcomes.** Filled − unfilled −7.1 pp (Fisher two-sided p 0.60); difference in excess −10.4 pp, SE 13.6. Vs price paid: 1 win vs
2.93 expected, z −1.26. MDE (α .05 two-sided, power .80): 39 pp filled vs unfilled, 28 pp filled vs implied.

**Dog YES mid path** (cents, + = the dog rose):

| path | mean ± SE | n | up / flat / down |
|---|---|---|---|
| filled: first quote → frame before fill | −1.00 ± 0.29 | 19 | 1 / 6 / 12 |
| filled: first quote → the filled order (ledger ask) | −1.11 ± 0.30 | 19 | 0 / 8 / 11 |
| filled: fill → last pre-tip frame | +0.45 ± 0.55 | 19 | 12 / 3 / 4 |
| unfilled: first quote → last pre-tip frame | −1.46 ± 0.44 | 23 | 5 / 3 / 15 |

**CLV** = last pre-tip dog mid − (1 − fill px), 16 played fills: **−0.16c ± 0.63** (sd 2.53c); the dog closed slightly below our sell price.

**Fill mechanics** (19 fills):
- Frame before the fill at the touch: 15/19. **First frame after the fill: dog ask above our level in 10/19** (other resting game-frames: 29/472 = 0.06).
- `q_ahead` ≥ 1 at the last commit before the fill in 16/19 (CAMPDAV 25,889 ahead, 28 filled): needs a through-print or ≥ 2× queue at-level in one tick.
- The episode tape has the filling prints for only 2 fills (MICHMD through-print at 0.20; ARMYCLMB at-level); it has none for 17.
- Medians: post → fill 49 min; first quote → fill 5.3 h; fill → tip 10.7 h. Freezes: 12/19 filled (all after the fill); 13/23 unfilled
  (11 settled: dog YES 2/11 vs implied 0.18). **P1-02:** 3 games (SAC filled, won; LAC filled, lost; CHIORL unfilled, won): no inference.

**Caveats.**
- Tiny n: 31 games, 3 dog wins. Game is the unit (fills are 1–33 lots); one night's slate shares news. Tape missing for 17/19 fills.
- 30-min frames: the before-frame can predate the order, the after-frame can be 45 min late. The 2c freeze censors pre-fill rises.
- The 0.06 baseline is not a clean control: under the paper fill model a through-print *is* a move toward the dog, so part of the
  10/19 is mechanical. CLV assumes the last pre-tip mid is a fair price; it says nothing about the FLB.

**Verdict.** At the fill instant, selection is there: fills coincide with the dog's ask stepping past our level (10/19 vs 6%).
That fits the CRO's mechanism and the 12-09 markout (−0.7c at 30m). **It does not persist to tip** (CLV −0.16 ± 0.63c), and outcomes
lean the other way (1/16 filled dogs won vs 2.9 expected; filled − unfilled −7 pp, p 0.60). This n rules out only gross selection
(≥ 28–39 pp on outcomes; CLV 95% CI ≈ −1.4..+1.1c). It **cannot tell** a 1–2c selection cost, which is about the whole logged
edge (+1.9c). Unlike the fund's 456-contract sample, P1-07's filled dogs so far win *less* often than the price paid implies.

**Proposed pre-registered monitor: fill CLV.**
- **Rule.** At the **50th played, filled P1-07 game** (game = unit, first fill px), compute mean CLV with this script. If mean CLV
  ≥ +0.70c (t ≥ 1.96, one-sided p < .025), **retire P1-07** (drift eats ≥ half the edge; retire is a Rookie's only lever).
- **Power** (observed sd 2.53c): SE 0.36c, power 0.80 at a true +1.0c, 0.99 at +1.5c (a look at n = 25 would need +0.99c, power
  0.51 / 0.84). 19 games filled in 2.0 days, so at that pace 50 played fills is about a week away.
- **Why not an outcome rule?** At n = 30 (p0 0.18, α .025), "filled dog-YES ≥ k" fires only at ≥ 11 wins (36.7%). Its power is
  0.09 at the CRO's +6.5 pp and 0.19 at +10 pp. 80% power needs about 294 or 128 filled games. The ≥100-fill z-test stays the outcome judge.
