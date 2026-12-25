# p5_aaa_path: stand aside on a carried-forward ladder level, pre-registered replay, 2026-12-25

Author: quant P5 (subagent, read-only on data/, engine/, fund/, config/, scripts/, tests/, pods/). Paper only. The Kalshi connector is not used; every figure comes from the synced ledger and code I ran (scripts folder next to this note).

**Verdict: the stand-aside is NOT supported, and nothing here is distinguishable from noise. No mutant file was written, so nothing was gated.** Per the rule I fixed before running: the parent reproduced (6 fills, +$0.70, $0.22 fees on the earlier 240 frames), but the carried group's booked-minus-leave-one-out gap on clearing row-frames is **smaller** than the fresh group's (4.3c vs 5.9c, the pre-registered falsifier), only one fill is removed (the condition on removed fills needs two), and a direct check says the carried level did not cause the loser: re-pricing the 12-24 07:34Z frame with the next fresh level gives a conservative edge of 7.6c against 8.0c, so the NO buy happens either way. The change only moves P&L by one 4-lot leg (+$0.35 on the 257 frames now in the ledger: +$0.89 vs +$0.54), on 2 independent events (gas and diesel, both settling 2026-12-31), 0 settled.

Key numbers (all from code in the scripts folder; frames 12-19 23:36Z to 12-25 10:36Z, 257 frames, default params):
- Parent: 6 fills (4 buys, 2 sells), fees $0.22, +$0.54 marked at the bid (+$0.70 on the first 240 frames; the carried NO leg's bid fell 0.06 to 0.02 since). Mutant (both variants identical): 5 fills, fees $0.19, +$0.89, removes exactly the 12-24 07:34Z diesel NO 4 @0.10 and adds nothing.
- Carried level is a daily 05:00-12:59Z window: 249 of 943 tradeable row-frames (26%), clearing rate 10.0% (25) vs 6.3% (44) fresh. All 25 carried clearers are one diesel rung; gas had none. The change would remove 25 of the 69 clearing row-frames (36%).
- Booked vs leave-one-out gross edge, mean absolute gap: fresh 5.9c (n 44), carried 4.3c (n 16 priced; 9 not priceable). Per cluster (market x day) it points the other way, 10.8c carried (3 clusters) vs 5.3c fresh (4), one-sided permutation p 0.20: post hoc, not significant.
- Level staleness is real but small: diesel carried S sits 1.9c above the next fresh print on average (94% of 64 frames over 1c, always the same sign in this falling market), gas 0.6c. It moves the price of the carried clearers by 0.8c of conservative edge (11.8c to 11.0c), and all 16 with a later fresh level still clear.

## 0. PRE-REGISTRATION (written 2026-12-25 11:0xZ, BEFORE any replay of the mutant or any group split; nothing below this section was known when it was written)

**Hypothesis H (PM, single fix):** `p5_aaa_path` loses edge when its start level S is a carried-forward value (`B["fresh"] == False`: the next-day / weekly ladder had no usable bracket this frame, so S, N come from `mem["last_<und>"]`). Standing aside from new entries when the level is carried removes bad fills and keeps good ones.

**Change under test (exactly one):** in the entry loop of `on_tick`, `for r in ok:` gets one added line `if not r["B"]["fresh"]: continue` (entries and resting quotes both skipped; exits, which only reprice a held position, are untouched). Nothing else changes. Default params. If I write a file it is `p5_aaa_path_m1.py`; the replay may use a monkeypatch of the same behaviour, checked identical.

**Data:** every recorded snaps frame at the time of the run (257 frames, 12-19 23:36Z to 12-25 10:36Z). The previous note's 240-frame set (to 12-25 01:58Z) is the reproduction check: the parent run on those 240 frames must give 6 fills, +$0.70, $0.22 fees; if it does not, I report that and stop trusting the harness.

**Definitions fixed in advance**
- Fresh / carried row-frame: a row-frame with `why is None` (tradeable) and `B["fresh"]` True / False.
- Clears: `edge_y >= 0.04 or edge_n >= 0.04 or bound_y >= 0.03` (the bot's own rule, default params).
- Booked edge of a fill: the engine's edge at fill (fair mid of the bracket minus price). Bot's own conservative edge: the number in the order tag (bracket end, net of fee).
- Leave-one-out (LOO) ladder error for a row: the same `scan` pricing run again with the one terminal-ladder rung nearest to the row's strike K removed (all terminal series of that underlying; ties to the lower strike) and everything else, including carried memory, identical. Per row-frame I report the gross mid-fair edge of the side that clears, under the live ladder and under the LOO ladder; "gap" = live minus LOO (signed) and absolute. For each fill I also report the LOO |CDF error| of the nearest anchor.
- Markout of a fill: the bid of the token held (YES bid for a YES, NO bid for a NO) at the first frame at or after fill + 30 min, + 3 h, + 24 h, minus the fill price, gross of fees; clipped to the last frame and flagged when the frame does not exist. Markout is evaluation only; no decision uses it.
- Independent event: one per (underlying, settlement date) of the market's ticker.

**Decision rule (what would support / falsify H).** H is SUPPORTED by this replay only if ALL hold:
1. the parent reproduces (6 / +$0.70 / $0.22 on the 240 frames);
2. the carried group's mean absolute booked-minus-LOO edge gap on clearing row-frames is >= 1.5x the fresh group's, with both groups having >= 10 clearing row-frames;
3. the fills removed by the change have a lower mean markout per contract at +3 h AND +24 h than the fills kept (>= 2 removed fills needed to say anything);
4. the mutant's total P&L is >= the parent's (it adds no losing replacement fills).
H is FALSIFIED if any of: the carried group's gap is <= the fresh group's; the removed fills are net winners at +24 h (or final bid) after fees; the mutant removes every fill or every clearing row-frame (nothing left to trade); the change opens a new losing fill the parent did not have.
Anything in between is INSUFFICIENT DATA. Separately and whatever the above says: with fewer than 10 independent settled events, nothing here is distinguishable from noise and nothing may be seated; the earlier note's wrong-if (a)-(c) for 2027-01-02 still stands.

**Mutant file rule:** I write and gate `strategies/p5_path/p5_aaa_path_m1.py` only if conditions 1, 2 and 4 hold and 3 is not contradicted; at most two REWORK attempts at the gate, then the file is dropped. At most 3 variants are run, all listed in section 6; variant 1 is the one defined above.

## 1. Commands (run by me, from /home/claude/kalshi-capital; `run_all.sh` re-runs all of it)

```
bash scripts/sync_data.sh                      # tick 257, 2026-12-25 10:52Z
D=research/notes/p5-aaa-carried-2026-12-25-scripts
export P5_SCRATCH=<scratch dir>; bash $D/run_all.sh        # logs land in $D/out/*.txt
# or one by one:
python3 $D/make_variants.py                                    # builds the two mutant sources from the parent by one edit each, prints the diff
python3 $D/harness.py strategies/p5_path/p5_aaa_path.py $S/par_all.pkl 0      # real engine loop; 0 = all frames, 240 = the earlier note's frame set
python3 $D/harness.py $D/variants/p5_aaa_path_v1_entry_standaside.py $S/v1_all.pkl 0
python3 $D/official.py <strategy.py> [240]                     # scripts/backtest.py's own snaps loop (_run + snaps_seed), prints pnl/fills/fees/edge; writes nothing
python3 $D/analyze.py $S/par_all.pkl $S/v1_all.pkl $S/v2_all.pkl   # fills, P&L, markouts, LOO per fill, removed/kept/added
python3 $D/groups.py $S/par_all.pkl research/notes/p5-aaa-carried-2026-12-25-groups.csv   # fresh vs carried, gaps
python3 $D/wouldbe.py $S/par_all.pkl research/notes/p5-aaa-carried-2026-12-25-wouldbe.csv # counterfactual entries by cluster
python3 $D/carried_error.py $S/par_all.pkl ; python3 $D/refresh.py ... ; python3 $D/refresh_report.py ...   # how wrong the carried level is
python3 $D/ladder_motion.py ; python3 $D/events.py $S/par_all.pkl $S/v1_all.pkl
```
`scripts/backtest.py` itself was NOT run on a file (it overwrites `research/backtests/<stem>.json`, outside the files I may write, and the rule said to run it only on a kept mutant). `official.py` calls its `_run`/`snaps_seed` unchanged, so its numbers are the backtester's.

Reproduction (step 1 of the job): on the first 240 frames the parent gives **6 fills, $0.22 fees, +$0.70, edge at fill 0.1012** (in-sample +$0.09, out-of-sample +$0.61), identical to the earlier note, through both my harness and `official.py`. On all 257 frames: 6 fills, $0.22, +$0.54 (in +$0.37, out +$0.17): the same 6 fills, the 12-24 NO leg is simply marked lower.

## 2. Every fill, kept or removed (parent, 257 frames; markouts = bid of the token held minus fill price, gross of fees, first frame at or after fill + the delay)

"booked" = engine edge at fill; "tag" = the bot's own conservative edge (bracket end, net of fee); "LOO gross" = mid-fair edge of the same side when the terminal rung nearest the strike is removed and the row is repriced (anchor-gap guard off so it can be scored); "anchor err" = |CDF read from the two neighbours - CDF actual| at that removed rung, bid and ask curve averaged (end rungs cannot be scored, n/a).

| fill (UTC) | level | side, rung | qty @ px | fee | booked | tag | LOO gross | booked - LOO | anchor err | +30m | +3h | +24h | by M1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-20 09:47 | fresh | gas NO MIN 3.20 | 3 @ 0.88 | 0.03 | 9.7c | 6.6c | 0.8c | +8.8c | n/a (end rung) | -0.05 | -0.05 | +0.03 | kept |
| 12-22 00:52 | fresh | diesel NO MINY T4.90 | 2 @ 0.27 | 0.03 | 9.8c | 5.5c | 18.2c | -8.3c | 9.0c | -0.06 | -0.07 | +0.10 | kept (sold 12-23 13:11 @0.39, fee 0.04) |
| 12-23 13:41 | fresh | diesel YES MINY T4.90 | 3 @ 0.61 | 0.05 | 10.4c | 6.7c | -0.5c | +10.9c | 13.0c | +0.01 | +0.18 | +0.30 | kept (sold 12-23 15:12 @0.79, fee 0.04) |
| **12-24 07:34** | **carried** (S 4.9875, N 7) | diesel NO MINY T4.90 | 4 @ 0.10 | 0.03 | 10.4c | 8.0c | 32.1c | -21.7c | 23.2c | -0.02 | -0.03 | -0.08 | **REMOVED** |

- Removed: 1 buy (4 contracts, $0.40 risk, fee $0.03). Kept: 3 buys (8 contracts) and their 2 exits. Added by the change: none.
- Qty-weighted markout per contract, removed vs kept: +30m -0.02 vs -0.03; +3h -0.03 vs +0.03; +24h -0.08 vs +0.15. The direction agrees with H but it is one fill; the pre-registered condition needed two removed fills.
- P&L (lots FIFO, open lots at the last bid, fees included): parent +0.54 (gross +0.76, fees 0.22); mutant +0.89 (gross +1.08, fees 0.19). The +$0.35 difference is the removed leg: 4 x (0.02 - 0.10) = -$0.32 gross plus the $0.03 fee. On the 240-frame set the same leg marks 0.06 and the difference is +$0.19.
- The gas fill's LOO gross is 0.8c (live 9.7c) and the YES's is -0.5c (live 10.4c): the booked edge of fresh fills disappears under a one-rung interpolation as often as the carried one's does. The carried fill has the largest LOO gap and anchor error, one observation.

## 3. Fresh vs carried row-frames (parent, every frame; a row-frame = one market in one frame; clearing = the bot's own min_edge 0.04 / bound_edge 0.03 rule on the conservative edge)

| group | tradeable | clearing | share | markets that clear | gas / diesel clearing | |gap| booked vs LOO (mean, median, n) | signed gap | LOO still clears |
|---|---|---|---|---|---|---|---|---|
| fresh | 694 | 44 | 6.3% | 2 | 19 / 25 | 5.9c, 8.5c, 44 | +0.7c | 16 of 44 |
| carried | 249 | 25 | 10.0% | 1 | 0 / 25 | 4.3c, 3.2c, 16 (9 clearing rows cannot be LOO-priced: removing the rung leaves 3 anchors) | -1.5c | 8 of 16 |
| diesel only: fresh | 210 | 25 | 11.9% | 1 | | 5.5c, 8.3c, 25 | -3.7c | 16 of 25 |
| diesel only: carried | 109 | 25 | 22.9% | 1 | | 4.3c, 3.2c, 16 | -1.5c | 8 of 16 |
| gas only: fresh | 484 | 19 | 3.9% | 1 | | 6.5c, 8.8c, 19 | +6.5c | 0 of 19 |
| gas only: carried | 140 | 0 | 0% | 0 | | | | |

- The earlier note's counts reproduce on its 240 frames: 913 tradeable, 236 carried (25.8%), 60 clearing of which 16 carried.
- Pre-registered condition 2 asks carried gap >= 1.5x fresh: it is 0.73x. The falsifier "carried gap <= fresh gap" fires.
- Sensitivity, post hoc and not part of the rule: clustering row-frames by (market, UTC day, fresh/carried) gives fresh 5.3c over 4 clusters vs carried 10.8c over 3, difference +5.4c, one-sided permutation p 0.20 (diesel only: 5.8c over 2 vs 10.8c over 3, p 0.40). With 3 to 4 clusters per group that is a coin toss, and the clusters are three days of one rung.
- The gap is a measure of interpolation fragility, not of level staleness; section 4 measures staleness directly.
- Counterfactual entries (every clearing row-frame bought at the ask, position limits ignored, first row-frame per market x side x UTC day x group; `wouldbe.py`, csv next to this note): fresh 5 clusters, mean markout +3h -0.8c, +24h +4.2c; carried 4 clusters, +3h -1.0c, +24h -7.3c (3 unclipped). Direction agrees with H again, but the 9 clusters sit on 2 markets and 1 settlement date.

## 4. Does the carried level drive the loss? (`carried_error.py`, `refresh.py`, `refresh_report.py`, `ladder_motion.py`)

- When: carried rows exist only in the 05:00-13:xxZ frames (diesel and gas; one diesel frame at 13Z), the window in which the next-day ladder is not listed (diesel KXDIESELD: 11 rungs at 04:30Z and at 13:11Z on 12-24, 0 in between; per-hour counts in `out/carried_error.txt`).
- Size: carried S minus the S of the first fresh frame after it, for the 64 diesel and 44 gas carried frames that have one: diesel mean +1.9c (all positive, median 1.75c, max 3.0c, 94% over 1c), gas mean |0.6c| (27% over 1c). The carried level lags a one-day walk in a falling market: for a MIN barrier it overstates the distance to the barrier and flatters NO buys, which is the direction of the 12-24 loser.
- Effect on price (look-forward re-pricing, evaluation only, same ladder and quotes, memory replaced by the next fresh (S, N)): all 16 clearing carried row-frames with a later fresh level (one diesel NO rung) still clear; mean conservative edge 11.8c to 11.0c, gross 17.7c to 17.3c. The 12-24 07:34Z frame: S 4.9875, N 7 to S 4.9725, N 6; conservative edge 8.0c to 7.6c, gross 10.4c to 10.2c. (The earlier note's 4.9675 is a later print; the first fresh frame, 13:11Z, reads 4.9725.)
- So the stale level changes that edge by about 0.4c, which is not the mechanism. What the frames show: the path market's YES bid moved 0.71 (05:01Z) to 0.85 (05:32Z) to 0.90 (07:34Z) while the model's bracket stayed 0.778-0.827 for six frames (05:32-09:36Z); the model reached the market at 10:07Z (0.82-0.88) when 5 of the 16 terminal rungs changed (0-3 changed per frame before). The loss reads as the path book repricing before the ladder-derived model did, not as a bad starting level. I did not test that as a hypothesis; it is what the frames show on one fill.

## 5. Independent events and what settled

- Independent events (underlying, settlement date): the traded markets are `KXAAAGASMIN-26DEC31` (gas) and `KXDIESELMINY-26DEC31` (diesel): **2 events, 1 settlement date (2026-12-31)**. The removed fill sits in the diesel event with the three kept diesel fills. Tradeable markets over the whole sample: 8, again 2 events.
- `data/meta/settled.json` (2,240 entries): **0** path-series entries (KXAAAGASMIN/MINM/MAX/MAXM, KXDIESELMINY/MAXY), so none of the 6 fills has an outcome.
- Distinguishable from noise: **no.** The mutant's +$0.35 over the parent is one 4-lot mark ($0.10 to $0.02) on one event; markout comparisons rest on n = 1 removed fill; the cluster-level gap test has 3 to 4 clusters per arm (p 0.20 / 0.40). The earlier note's bar (10 independent settled events, not before 2027-01-31) is nowhere near met, and 2 events of 1 date cannot give it.

## 6. Variants run (2 of at most 3; the third would have been a different carried-age cut and neither variant left anything to separate)

| # | one change | fills (all 257 frames) | removed | added | fees | P&L (mark to bid) | edge at fill |
|---|---|---|---|---|---|---|---|
| 0 | parent, defaults | 6 | | | 0.22 | +0.54 (+0.70 on 240 frames) | 0.1012 |
| 1 | entry loop skips rows with `not B["fresh"]` (entries and resting quotes; exits untouched), file `variants/p5_aaa_path_v1_entry_standaside.py` | 5 | diesel NO 4 @0.10 (12-24 07:34Z) | none | 0.19 | +0.89 (in +0.37, out +0.52) | 0.0997 |
| 2 | `build()` returns "carried_level" instead of using the memory level (entries, quotes AND exits of held positions stand aside), `variants/p5_aaa_path_v2_price_standaside.py` | 5 | same | none | 0.19 | +0.89 | 0.0997 |

Variants 1 and 2 are identical in this sample (no exit would have fired in a carried frame). The sources live under `research/notes/.../variants/`, not under `strategies/`: nothing was copied there, no `p5_aaa_path_m1.py` exists, `admit.py` and the `--parent` gate were not run (the mutant rule required conditions 1, 2 and 4, and 2 failed). `validate.py --strict` passes.

## 7. Caveats

- Everything is one rung of one diesel market plus one gas rung; the fills are 2-4 lots ($0.27-$2.64 of risk). A +$0.35 swing is the whole effect.
- The ledger grew from 240 to 257 frames while I worked; the pre-registered frame set is "all frames at run time" (257) and the 240-frame numbers are reported alongside. The 12-25 morning carried window added 9 clearing carried row-frames (diesel NO at ask 0.03, cons edge 5.6c) that the parent did not trade because it already held that rung.
- LOO uses one removed rung (the nearest to the strike) and turns the anchor-gap guard off to score it; gas MIN 3.20 sits on an end rung, so its anchor error is not measurable; the earlier note's per-frame LOO means (gas 6.5c, diesel 15.3c) are a different statistic and were not re-run.
- Markouts are bids, gross of fees, taken at the first frame at or after the delay; nothing has settled, so none is a realised outcome. Resting quotes (101 in the earlier note) cannot fill in a snaps replay.
- The look-forward re-pricing in section 4 is evaluation only; no decision in any replay uses data after its frame.
- No live book and no connector read: the Dec 31 settlement rules and current liquidity were not re-checked.

## 8. What would change the answer, and the next step

- Falsifiers already registered stand: re-run on or after 2027-01-02 with the Dec 31 results (net P&L after fees <= 0, or fewer than 10 independent settled events by 2027-01-31, or any fill priced on a carried level that has since moved more than 1c: the 12-24 07:34Z fill's level moved 1.5c, so that clause already trips on it, and 15 of the 16 carried clearing row-frames with a later fresh level moved more than 1c). A carried-level stand-aside should be revisited only if settled outcomes of carried entries are worse than fresh ones across at least 10 independent events.
- If the PM wants a cheap safeguard anyway: the change costs 36% of clearing row-frames and one 05-13Z window a day and prevents nothing proven; the measured cause of the 12-24 loss (the path book moving ahead of the ladder-based bracket, the bracket frozen for six frames) is the thing to test next, with the same pre-registration, before any file is seated.
