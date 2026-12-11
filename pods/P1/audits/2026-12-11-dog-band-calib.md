# Are cheap underdog moneyline legs overpriced on Kalshi? (2026-12-11 02:20 UTC, Opus researcher for PM Mara Okonkwo-Lind)

**Question.** P1-07 (NCAAMB/NCAAWB) and P1-02 (NBA/NFL) rest maker NO on the 6–25c dog leg before tip. Using the
fund's ledger at larger n than our fills: do buyers of the dog's YES in that band win less often than the price
they pay, after fees, with game-clustered errors?

**What the code assumes** (`p1_dog_ml_no*.py` PARAMS): band `lo/hi` = 0.06–0.25 on the dog's YES ask; tip =
`min(exp − glen, close − 48 h)`, with glen 3 h (NBA/NCAA) and 4 h (NFL); quotes run 26 h to 45 min before tip;
`fair = y·(1 − flb_m)` with flb_m = 0.10, so the bots assume **excess = won − price = −0.10·price ≈ −1.5c** at 15c
(haircut 0.4c plus min_edge 0.4c on top).

**Method** (`dog_band_calib.py`, new; `taker_flb.py` untouched).
- **A. Prints:** taker YES buys at 6–25c in `data/episodes/*/steps.jsonl.gz` (deduplicated as in `taker_flb.py`;
  in a tie-free two-leg game a 6–25c YES leg is the dog), timed against tip exactly as `start_of()` does.
- **B. Print-free:** for each played game in the snapshot frames, the two-sided pre-tip frame with lead nearest 2 h.
  Dog = lower YES mid, kept if 6–25c. Result vs the mid, and vs the ask where the bots could quote (spread ≤ 3c,
  ask sum 0.98–1.08, lead 0.75–26 h). One row per game, so the SE is game-clustered.
- **Outcomes:** ledger `settlement.json` › `meta/settled.json` › `taker_flb_outcomes.csv` › **new
  `dog_band_outcomes.csv`** (65 tickers from the connector's public `get_market` this shift, all `finalized`,
  10 yes / 55 no). A basketball leg implies its sibling. 26/26 games with both legs known are complementary,
  0 results are non-binary, and no played in-scope ticker lacks an outcome.
- **Fee:** taker 0.07·p(1−p) per contract, unrounded (`engine/fees.py`); net = excess − fee (the taker's view).
- **Extra frames:** retention leaves only Dec 9–11 snaps on the branch. The 12 Dec 1–2 frames were recovered
  read-only from branch history into the scratchpad; nothing under `data/` was touched.

**Commands**
```
bash scripts/sync_data.sh                       # tick 108, 2026-12-11T02:07Z
python3 pods/P1/audits/taker_flb.py             # re-run: 112,048 of 228,252 prints have outcomes
S=<scratch>; git init -q --bare $S/hist && git -C $S/hist fetch --filter=blob:none <origin> data:refs/heads/data
#  for each snaps/2026-12-0[12]/*.json.gz added in history: git -C $S/hist show <adding commit>:<path> > $S/oldsnaps/<path>
python3 pods/P1/audits/dog_band_calib.py --extra-snaps $S/oldsnaps/snaps --missing   # -> 65 get_market fetches
python3 pods/P1/audits/dog_band_calib.py --extra-snaps $S/oldsnaps/snaps > pods/P1/audits/dog_band_calib.out.txt
```

**Results** (excess = won − price; negative means the dog YES is overpriced, which is what the bots need).

| sample | group | games | price | won | excess | taker fee | net | SE (clust.) | t |
|---|---|---|---|---|---|---|---|---|---|
| B: vs ask, quotable, bots' window | NCAAMB | 28 | 14.2c | 14.3% | +0.1c | 0.83c | −0.7c | 6.5c | +0.02 |
| | NCAAWB | 21 | 17.6c | 9.5% | −8.1c | 1.00c | −9.0c | 6.4c | −1.25 |
| | NBA | 1 | 22.0c | 0% | −22.0c | 1.20c | −23.2c | – | – |
| | NFL | 0 | – | – | – | – | – | – | – |
| | **pooled** | **50** | 15.8c | 12.0% | **−3.8c** | 0.91c | −4.7c | 4.5c | **−0.83** |
| B: vs mid, bots' window | pooled | 55 | 15.4c | 14.5% | −0.8c | 0.89c | −1.7c | 4.7c | −0.18 |
| B: vs mid, any lead | NCAAMB / NCAAWB | 37 / 34 | 14.0 / 16.1c | 18.9 / 14.7% | +4.9 / −1.4c | 0.8 / 0.9c | +4.1 / −2.3c | 6.3 / 6.1c | +0.79 / −0.23 |
| | pooled | 72 | 15.1c | 16.7% | +1.6c | 0.87c | +0.7c | 4.3c | +0.37 |
| A: prints, bots' window | pooled (MB 1, WB 2, NBA 1 game) | 4 | 21.4c | 0% | −21.5c | 1.17c | −22.6c | 0.9c | (−23; 4 clusters) |
| A: prints, any pre-tip | pooled (+1 NFL game) | 5 | 17.8c | 0% | −17.8c | 1.00c | −18.8c | 3.8c | (−4.7; 5 clusters) |
| A: prints, in-game | pooled | 21 | 15.1c | 23.6% | +8.6c | 0.87c | +7.7c | 10.9c | +0.78 |

Part A is contract-weighted. Its pre-tip rows rest on 4–5 games, all of which the dog lost, so those t values
mean nothing. The capture holds almost no pre-game tape, and 11,795 of the 11,966 band prints are in-game, which
is not what the bots trade. In Part B, only 21 of 72 chosen frames are 1–3 h before tip (median lead 18 h), and only
4 of the 50 quotable games are games P1 booked, so B is close to independent of P1-07's own P&L.

**Power.** Showing the assumed −1.5c at t = −2 with one row per game (binomial sd ≈ 0.36 at 15c) takes **about
2,100–2,250 games**; we have 50–72 (≈ 3%). Pooled 95% CI vs ask **[−12.6c, +5.1c]** (vs mid, any lead: [−6.9c, +10.0c]).
This weakly rules out quotable dogs being underpriced by more than about 5c (a reverse FLB that would sink a
dog-NO maker). It cannot rule out zero edge, the assumed −1.5c, or a Moskowitz–Vasudevan-sized −3.4c.

**Verdict for the PM (evidence, not a decision).** NCAAMB (P1-07) neither contradicts nor supports the thesis:
+0.1c ± 6.5c on 28 games. NCAAWB (P1-07) leans the thesis's way (−8.1c, t −1.25, 21 games, 2 dog wins), but this is
not significant and not robust: −1.4c (t −0.23) vs the mid over all 34 games. It does not contradict. NBA and NFL
(P1-02) give no evidence either way (1 and 0 games in the window). Pooled, −3.8c vs the ask (t −0.83, 50 games) is on
the side the bots need; it does not contradict the dog-NO thesis but is not evidence for it. The ledger cannot
settle this at any n we will reach soon. The test remains the pre-declared z-test on the bots' own settled fills
(≥ 200 fills over ≥ 60 games). Do not quote the pre-tip print rows or the NCAAWB t as support.

Files: `dog_band_calib.py`, `dog_band_calib.out.txt`, `dog_band_outcomes.csv` (all in `pods/P1/audits/`).
