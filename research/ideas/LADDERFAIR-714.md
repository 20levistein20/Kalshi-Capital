---
id: LADDERFAIR-714
title: Copper ladders priced from a 7-day trading-hour hourly-candle vol instead of floored 30-min-bar vol (m2 of the P7 ladder bot)
family: ladderfair
desk: P7
mandate: P7
author: "quant P7 (desk trader request #1 of 2026-12-22 and the CIO flag)"
status: tested                 # gate: REWORK x2 (duplicate detector only), so NOT gated and NOT seatable as it stands; see Results
claimed_by: null
created: 2026-12-22
---

## Hypothesis
`p7_copper_ladder_fair_m1.level()` reads 336 30-minute bars. The engine holds about 100 of them, nearly half taken with the market closed, so its vol is 0.16-0.20 and the `vol_floor` binds. The ladders themselves imply 0.25-0.28 and the trading-hour hourly candles say 0.29 (7 days). m2 changes one thing: the vol that prices every rung is the RMS of consecutive one-hour log steps over the trailing 7 days of calendar time that lie wholly outside the weekend closure (Fri 22:00 to Sun 23:00 UTC), taken from `ctx.perp_hist("KXCOPPERPERP", res="hourly", und=True)`. File: `strategies/p7_industrial/p7_copper_ladder_fair_m2.py` (floor default 0.22, BANDS unchanged [0.15, 0.30], everything else is m1).

**What this idea does and does not claim.** It claims the input is now right (measured below). It does not claim edge. A rung model priced at the market's own vol has no edge, and that is what the numbers say: against the ladder's own fit vol the P7-01 fills are negative (-1.7c per lot) and m2 would take none of them. m2's only taker entries in the replay are cheap out-of-the-money YES wings, and their edge disappears when the ladder's centre offset from the perp is fitted (-0.35c mean). Nothing has settled that could test it.

## Mechanism (why the edge exists and who is on the other side)
Unchanged from LADDERFAIR-701: thin, slowly re-quoted rungs against a perp that trades continuously. The only new element is the vol input. The vol window was fixed before any result: **7 days of calendar time, RMS of 1-hour steps**. Why 7 days: it is the window the desk trader requested and measured (7d 0.295, 14d 0.331), it spans one full trading week (about 114 one-hour steps after dropping the weekend, relative sampling error about 1/sqrt(2n) = 6.6% under normal returns, more with fat tails), and the daily and weekly ladders it prices close within 8 days. RMS rather than a robust estimator because the lognormal's d2 needs the variance of the settlement distribution, not the median hour (the 7d MAD-robust number, 0.235, is a diagnostic). The weakness is stated in the results: the estimate is outlier-driven.

Counterparty and why they pay: not demonstrated. If m2 has an edge it is on wings the market quotes at a vol well under the body of the same ladder (ask-implied vol 0.09-0.19 against a fit of 0.19-0.28), and the replay says most of that gap is the ladder being centred about 0.5c under the perp ref, which is a settlement basis (Pyth against perp index), not a mispricing.

## Markets and data
- KXCOPPERD, KXCOPPERW (Pyth copper 1-minute close at the stated time); KXCOPPERPERP for level (`q.ref / cs`) and, for vol, `res="hourly"` (Kalshi hourly candles stitched to the engine's own bars).
- Series facts that matter (checked in `engine/perptape.py` and `engine/adapters/perps.py`):
  - Candle `ts` is `end_period_ts`: the row stamped T is the hour ending at T and `close` is the price at T. A step from row T to row T+3600 is exactly one hour.
  - There are no weekend candles: the last candle of the week is Fri 22:00 and the next is Mon 00:00 (gap 50 h); Thursday ~09:00 and ~10:00 are also absent (a 3 h gap, 4 times in the 30-day cache). Those steps fail the "exactly one hour" test and never enter.
  - The candle file is refreshed once a day (cache `ts` 00:21Z). The engine's `series(res="hourly")` appends its 30-min bars after the last candle only at whole-hour slots (`row[0] > last + 3500 and ts % 3600 == 0`). A bar row is stamped with its slot START but holds the LAST tick seen in that slot (up to 29 min later), and bars carry an open flag that `series()` drops.
  - So the stitched tail can hold weekend rows frozen at the Friday quote (open flag 0). They are removed by the closure test, not by looking at values.
- Clock: slow (30 min), unchanged.

### How level() handles the series (all checked, `research/notes/code/p7_ladder_m2_replay.py`, plus synthetic tests run in the shell)
- A step (t0, t1) counts only if `t0 >= now - 7d`, `t1 <= now`, `|t1 - t0 - 3600| <= 60 s`, both prices positive, and `closed_hours(t0, t1) == 0` (the same function and convention the strategy already uses for time-to-close). So frozen weekend rows, the Sunday reopening gap, the Thursday break, any missing hour and any irregular spacing are excluded; each kept step is divided by its own length (3600 s).
- Fewer than `min_steps` (default 48) kept steps: `level()` returns None, which stands the whole bot aside (no entries; exits also pause, as when the perp is closed). It does NOT fall back to the floor: a floor-bound vol is "a bet on the floor" (LESSONS Batch 1). Cost: during a candle outage it could not exit. With vol_days 3 at the newest tick it did stand aside (36 steps < 48).
- Synthetic checks (fake ctx with the real `closed_hours`): true vol 0.30, frozen weekend rows, 300 seeds: mean estimate 0.300 (sd 0.020); the same series through the engine's unfiltered `realized_vol` gives 0.259 on one seed. Rows after `now` and rows older than 7 days change nothing. 4 steps: None. True vol 0.08: floor 0.22 used, log says 0.083.
- Stitch quality, measured: at the 25 whole hours where an open bar and a candle overlap, bar mid minus candle close is mean -7.3 bp, sd 12.7 bp, max 31 bp, against a typical hourly move of 31 bp; that is the 0-29 min label shift above, not a level error. The one candle-to-bar junction step (labelled 1 h, really 1 h plus up to 29 min) moves the vol by 0.0006 (0.2955 vs 0.2952 at 12:38Z; 0.2559 vs 0.2556 at 14:11Z). Not corrupting; not zero.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07*C*P*(1-P)); maker fee not charged on this series. Entry needs worst-case-across-the-+-15%-band fair minus (ask + fee) >= 5c (taker) or >= 4c (patient post-only bid). At the newest snapshot (12-22 14:11Z, perp ref 5.4350, D22 ladder fit vol 0.250 on 7 rungs, weekly 0.260) m2's input is 0.256, essentially the market's own vol, so there is no taker edge at all (0 of 13 rungs in the probability band) and one post-only bid (D22 T5.44 YES, 157 @ 0.38, fair 0.4505).

The edge m2 shows in the replay is the wing bet, and it is not independent of the basis:

| m2 taker orders in the replay (17 of 18 are OTM YES wings, 2 events) | mean edge after fee |
|---|---|
| at m2's vol (0.29-0.30) | +12.21c |
| at the event's ladder-fit vol, centred on the perp ref | +7.43c (positive on 17 of 17 with a fit) |
| at the event's joint (centre offset, vol) fit | **-0.35c** (positive on 7 of 17; median offset -0.60c) |

The joint fit over every open tick says the ladder is centred below the perp: KXCOPPERD median offset -0.50c (83 of 86 fits negative), KXCOPPERW -0.55c (71 of 76 negative), median fitted vol 0.260 / 0.250. For a wing 1c above spot that is the whole "edge". It is the same pattern as P3-01 (a basis booked as edge) and is unverified against Pyth. Capacity unchanged: $120 per rung, $400 per event, thin asks.

## Kill condition (pre-declared)
Adapted from the committee memo for m1 (`pods/P7/committee/2026-12-21-P7-03-ladder-m1.md` section 5). m2 is wrong if any of:
1. at 30 fills, the mean over its fills of `prob_above(perp ref at the fill tick, K, t, v_ladder) - fill price - fee` is below **+1.0c per contract**, where `v_ladder` is the vol fitted to that event's rung mids (mid 0.04-0.96, spread <= 5c) in the same snapshot; or
2. net P&L after fees over at least 6 settled closes (distinct events, not rungs) is negative; or
3. its input vol is 0.05 or more below `v_ladder` on over half of its fill ticks (cannot fire at today's 0.256-0.30 vs 0.25-0.28; it would fire if the vol input collapses toward the floor).
Fewer than 10 fills by 12-28 means idle, not wrong. The measurement of (1) must be run with the offset fit too (the joint fit above), or it will credit the basis as edge.

## Risks and failure modes
- **The input is outlier-driven.** At 13:08Z the 7-day RMS is 0.294 and one hour (12-15 15:00Z, +1.6%) is 22.9% of its variance; without it 0.259, without the two largest hours 0.244. At 14:11Z that hour left the window and the input fell to 0.256 (0.240 and 0.230 without the largest one and two). It keeps moving when 12-16 and 12-17 hours leave.
- **The 7-day window is above what happened next, in the only sample available.** On 16 trading days of the 30-day candle cache, the trailing 7-day RMS overstated the next day's realised vol by exp(0.226) = 25% on average (rms log error 0.387; trailing 3 days +0.048 / 0.406; trailing 14 days +0.316 / 0.450). The last two scored days were 0.178 and 0.200. Sixteen autocorrelated days: descriptive only. The window was NOT chosen from this. The 30-day RMS is 0.412 and its robust form 0.264; the six largest hours carry about 26% of the 30-day variance.
- **m2 is long wings when its vol exceeds the market's.** P(YES) of a rung above spot rises with vol, so a vol above the ladder buys cheap OTM YES (all 17 wing orders), the mirror image of P7-01, which sold tails off the floor. If forward vol is nearer 0.20 the wing buys lose, as on D21 (below).
- **Basis.** Ladder centre about 0.5c under the perp ref; Pyth settle versus perp index unverified. A -1% basis allowance in the 701 kill clause is about 5.5c, ten times the effect that matters here.
- **The duplicate detector blocks seating** (below).
- Exits: if m2 inherits positions bought at the floor vol it sells them (edge gone). On the three fill-tick books with P7-01's prior positions it emitted 4 / 2 / 6 sells (00:32, 16:08, 17:10). A fresh seat does not have that inventory.
- LESSONS repeated: P6-01 / P1-01 (floor-bound vol), P3-01 (basis booked as edge), P8-09 (post-only bids behind an older resting order if P7-01 is unpaused).

## Results

### 1. Gate (`python3 scripts/admit.py strategies/p7_industrial/p7_copper_ladder_fair_m2.py`)
**REWORK twice, so m2 is dropped per the rule; it has no SHIP and `research/gate/p7_copper_ladder_fair_m2.json` records REWORK.**
- Run 1 (no flag): `near-duplicate of strategies/p7_industrial/p7_copper_ladder_fair.py (similarity 0.922)`.
- Run 2 (`--parent strategies/p7_industrial/p7_copper_ladder_fair_m1.py`): the same problem, same file, 0.922.
- m2's similarity is 0.929 to m1 and 0.922 to the original bot; `--parent` whitelists one file, so a mutant of a mutant of a bot within 0.9 of each other cannot pass. m1 vs original is 0.992, which passed only because the whitelist covered its single ancestor. Nothing else failed: no policy, shape or phantom-edge problem, smoke in three synthetic worlds with no exceptions (fills 15 / 11 / 4, pnl -110.94 / -141.86 / -58.22, ~0.4 ms per tick; the synthetic ladders are near-fair by construction, so those pnls prove only plumbing), replay on the recorded episodes 0 fills. I did not pad or restructure the file to get under 0.9: that would be gaming the detector. The fix is Engineering's (accept an ancestor list) or the lead's ruling, not a rewrite.

### 2. Replay at seat time through the engine's real `Context` (`research/notes/code/p7_ladder_m2_replay.py`, output `.out.txt`)
123 snapshots (12-19 23:36Z to 12-22 14:11Z), 77 with the copper perp open. Every snapshot is replayed with the history the engine would have held at that instant: tape and bars cut at the tick, the slot's own bar rebuilt from the snapshot quote, candles cut at the last daily 00:21Z refresh, results only once public. Check: at the four exact fill ticks unmodified m1 at floor 0.18 reproduces the committee's finding (23:30Z: 2 takers, D21 T5.44 163 @ 0.72 and T5.42 146 @ 0.81).

**A. Input vol.** m1's raw 30-min-bar vol over the 77 open ticks: min 0.159, median 0.180, max 0.200 (47 rows at 12-20 22:59Z growing to 126 now). The 0.18 floor binds on 39 of 77 ticks. m2: min 0.256, median 0.295, max 0.305, floor 0.22 never binds, never stands aside. Samples (m1 raw / m1 at 0.18 / m2): 12-20 22:59Z 0.163 / 0.180 / 0.303; 12-21 11:32Z 0.183 / 0.183 / 0.300; 12-21 23:50Z 0.173 / 0.180 / 0.291; 12-22 09:02Z 0.195 / 0.195 / 0.294; 12-22 14:11Z 0.199 / 0.199 / 0.256.

**B. Gate funnel, newest snapshots, fresh book** (rungs / in horizon / base fair in [6%,94%] / both sides quoted, then taker / maker / none):

| tick | m1 at 0.18 (vol) | m1 at 0.22 | m2 (vol) |
|---|---|---|---|
| 12-22 14:11Z | 22/22/12/12 (0.199): 0 / 3 / 9 | 22/22/13/13: 0 / 2 / 11 | 22/22/13/13 (0.256): 0 / 1 / 12 |
| 12-22 13:40Z | 22/22/13/13 (0.199): 0 / 1 / 12 | 0 / 0 / 13 | 22/22/14/14 (0.292): 0 / 1 / 13 |
| 12-22 13:08Z | 22/22/12/12 (0.200): 3 / 2 / 7 | 1 / 2 / 10 | 22/22/14/14 (0.294): 1 / 1 / 12 |
| 12-22 12:38Z | 22/22/12/12 (0.197): 0 / 1 / 11 | 0 / 0 / 13 | 22/22/14/14 (0.295): 0 / 0 / 14 |

**C. Every open tick, fresh book, no caps or queue:** m1 at 0.18: taker orders on 41 of 77 ticks (66 orders, events D21, D22, W), maker bids on 77; m1 at 0.22: 8 ticks (9 orders), 43 maker ticks; m2: 15 ticks (18 orders; D21 and D22 only), 40 maker ticks (76 orders). First possible fill: the next tick after seating (112-126 trading-hour steps held against 48 needed, so no warm-up gap).

**D. P7-01's 11 fills, every logged `fair` back-solved** (spot = perp ref at the snapshot of the fill, time with `closed_hours`): all 11 imply vol **0.180 (10) / 0.181 (1)**, the floor. At the same ticks m2's input is 0.290-0.305 and the ladder's fitted vol 0.24 (weekly) to 0.28 (D21), median per-rung implied 0.246-0.290.

| edge per lot, P(YES) at the vol minus (price + fee) | lot-weighted over 1,733 lots |
|---|---|
| bot's floor vol 0.18 | +5.33c |
| m2's vol | -4.22c |
| ladder-fit vol of that snapshot | -1.73c |
| ladder median implied vol | -2.23c |

Sign per rung (11 rungs): at m2's vol 10 negative (-1.3c to -8.0c), 1 positive (+0.7c, D21 T5.48 at 00:32Z); at the ladder-fit vol 10 negative (-0.3c to -3.5c), 1 positive (+1.6c, same rung). m2's own taker gate (worst case over the +-15% band minus ask and fee, needs +5c) passes **0 of 11** (best -0.2c). On the fill-tick snapshots, fresh book: 23:30Z m1 at 0.18 takes 2 and posts 5, m1 at 0.22 nothing, m2 posts 1 (W T5.56 YES, 200 @ 0.26); 00:32Z 3+4 / 0 / 0; 16:08Z 1+8 / 0+2 / 0+3; 17:10Z 0+6 / 0+1 / 0+2 (taker+maker counts).

**G/I. m2's own entries and the basis** are in the table under "Expected edge". Per-order listing with ask-implied vols (0.085-0.188) in the `.out.txt`.

**Honest bottom line.** At the newest tick m2 has nothing to take and one maker bid. Over the 77 ticks it would have sent taker orders on 15 (all D21 12-21 06:25Z-21:16Z except one on 12-22 13:08Z), almost all OTM YES wings, so the sample is two events and one price regime. Its expected entries before the 5-day idle date (seated this afternoon: no fill by about 12-27 15:00Z, and the perp closes Fri 12-25 22:00Z to Sun 12-27 23:00Z, leaving about 79 open hours, 154-158 half-hour ticks): extrapolating the replay's rates gives 16 to 30 taker-order ticks (m1-at-0.22 rate 8/77 to m2's 15/77) and about 80 maker-bid ticks; but those rates come from a vol input of 0.29-0.30 that has already fallen to 0.256 and would fall further as 12-16 and 12-17 leave the window, and the wing edge vanishes with the basis fit. I cannot give a probability for a taker fill. A resting quote counts against the idle rule and m2 posted on 40 of 77 ticks, so idle retirement is unlikely; post-only fill odds are unknown.

### 3. Backtest (`python3 scripts/backtest.py`, 2026-12-22)
- Stock run: sim#0 +175.15 (dd 7.6%, 142 fills), sim#1 -634.52 (111 fills): plumbing only. **snaps: 123 steps, 0 fills** and **candles: 716 steps, 0 fills**. The 0 in snaps is the harness: its sandbox has no candle cache, so m2 sees too few trading-hour steps and stands aside. Candles mode is perps-only. Neither is evidence about m2.
- So I ran the same engine path (`engine.runner.run_tick` over the recorded snapshots, results revealed after settlement, risk gate and broker included) with the candle cache supplied and cut to what the engine held at each tick (`research/notes/code/p7_ladder_m2_backtest.py`). $10,000 base, 2.6 days:

| run | P&L | fills | fees | edge at fill (stated) | out-of-sample half |
|---|---|---|---|---|---|
| **m2 default** (7d, floor 0.22) | -210.76 | 13 | 20.03 | +11.4c | -210.70, 12 fills |
| variant 1: `vol_days` 14 | -443.46 | 14 | 24.27 | +10.1c | -419.65, 12 fills |
| variant 2: `vol_days` 3 | 0.00 | 0 | 0 | n/a | stands aside (36 steps < 48) |
| variant 3: `vol_floor` 0.28 | -210.76 | 13 | 20.03 | +11.4c | identical to default (m2's vol is mostly above 0.28) |
| m1 at floor 0.18 (comparison) | -63.87 | 12 | 14.90 | +10.1c | -81.77 |
| m1 at floor 0.22 (comparison) | -14.48 | 6 | 15.21 | +10.1c | -14.48 |

Variants (all three, registered before running; 3d and 14d are window-sensitivity probes of the pre-registered 7d, not a search for a better window): `{"vol_days": 14}`, `{"vol_days": 3}`, `{"vol_floor": 0.28}`. They were run through the candle-fed harness only (the stock harness gives 0 fills for any of them).

How to read it: the out-of-sample half holds 12 of m2's 13 fills, all on D21, which is **one copper close (n_eff 1)**. The wings bought (T5.50, T5.52, T5.54 YES, 1,398 lots) are not in the ledger's settled results (the ledger holds only D21 T5.42-T5.48, all YES); the harness marks them at their last bid (0.01 or none, perp 5.4986 at 22:00Z against T5.50), so -$210.76 assumes they expired worthless and is not a settled result. "Edge at fill +11.4c" is m2's own fair against price: self-referential, and it is what the offset fit above takes apart. No parameter was tuned on this data, so "out-of-sample" here only means the later half; with one close it carries no information. m1 at 0.22 lost less because it traded less.

## Could not verify
- Pyth 1-minute settle versus the perp index: no Pyth series in `data/`. The -0.5c ladder offset is a fit to 4-9 thin rungs per event, weakly separable from vol when all rungs sit on one side of spot; it could be Pyth basis, a stale quote, or a wing/body vol skew.
- D21 T5.50-T5.58 and every D22/W outcome: not in the ledger or not yet settled. Only one copper close (D21 body rungs) is observed in the ledger.
- Whether the 7-day window forecasts anything: 16 autocorrelated days, one regime, vol falling through the sample.
- The live candle refresh time per day (I assumed 00:21Z daily from the cache's `ts`); older cache states are not stored, so earlier ticks use the same cadence by assumption.
- The engine's real broker and risk gate on m2's emitted orders on the replay harness (`limits` empty, no depth book); the backtest harness, which has them, trimmed fills to 1-250 lots.
- Post-only fill probability and markout of m2's bids (no data), and queue position behind P7-01's resting orders if both run.
- The Thursday ~09:00-10:00 break is visible only as missing candles; if it falls inside the stitched bar tail, frozen bar rows during it would not be excluded by the weekend test (steps would be zero returns plus a reopening jump). Not triggered in this data (Tuesday today); a data-side open flag (ENG request `P2-perp-bars-open-flag`) would remove it.
- Whether a stale daily candle refresh (more than 24 h) leaves enough steps: with candles to 00:00 and bars to now the tail is up to about 24 h; a failed refresh makes it longer and the bar rows (labelled start, valued late) a larger share.

## Next (not built; one change per mutant)
1. The offset: price the ladder at (perp ref + fitted centre offset) or require agreement between perp-centred and joint-fit edge before entry. That targets the thing that actually decides whether m2's wing buys have any edge, and the seat memo can then state a measurable Wrong-if.
2. Seating needs the duplicate detector to accept an ancestor list (Engineering request) or a CRO/lead ruling; I made no ops request and edited nothing outside P7 files.
3. Nothing to do with P7-01: its 7 open YES rungs are priced at -1.7c per lot at the ladder-fit vol; that is the trader's call (hold versus the $15.9 sell fee).

## Sources (each opened by the author; the reviewer opens them again)
- `engine/perptape.py` (`PerpHistory.series`, the hourly stitch rule) and `engine/adapters/perps.py` `fetch_candles` (candle `ts` is `end_period_ts`) in the repo — read in full for the series conventions.
- `engine/sdk.py` (`realized_vol`, `prob_above`, `strike_prob`, `perp_hist`, `Context`) — used by the replay, not modified.
- `pods/P7/committee/2026-12-21-P7-03-ladder-m1.md`, `pods/P7/desk/2026-12-22.md`, `LESSONS.md` (Batch 1 rules, P3-01, P6-01, P1-01) — the claims being tested.
- Replay and measurement code and outputs: `research/notes/code/p7_ladder_m2_replay.py` (+ `.out.txt`), `p7_ladder_m2_backtest.py` (+ `.out.txt`), `p7_copper_vol_window_check.py` (+ `.out.txt`). External sources: none opened.
