---
id: MAKER-807
title: P8-04 maker m4 - cancel resting bids inside the stop zone and while the perp is shut (a DEFECT FIX, not an edge; gate REWORK on near-duplicate only; the maker idea itself stays near-null)
family: maker
desk: P8
mandate: P8
author: "Developer subagent, P8 desk request 2 of 2026-12-22"
status: killed
claimed_by: null
created: 2026-12-22
---

**Read this first.** This is a risk-hygiene patch to the live P8-04 bot (`p8_perp_ladder_maker_m1.py`), not a new source of return. It adds no fill, no edge and no fair. The desk's maker idea measured near-null (MAKER-803, 804, 805, 806) and nothing here changes that. Status `killed` means: killed **as an edge idea** (there is none to claim). The patch itself is built, tested below, and not seated: the gate returned REWORK on the near-duplicate check only (see Test results), so a PM / Engineering decision on the duplicate rule is needed before it can be seated. If the PM obtains a gate exception and a SHIP, change the status to `gated`.

## Hypothesis
m1 only stops *posting* `stop_min` (45 min) before a ladder's close. A bid already resting on the ladder that just entered the stop zone is never cancelled, and its ttl (4 slow ticks = 2 h) can run past the close, so a bid posted at 20:44Z can ride to the 22:00Z close and fill into the last minutes at a price set 75 minutes earlier. Hypothesis: cancelling every resting BUY on a rung within `stop_min` of its close (or past it), and every resting BUY on a series whose perp is not open, removes that exposure without touching exits, fair, vol or sizing. The claim is about risk (no quote rides into the close), not about return.

## What changed (m1 -> m4, one change inside the EVOLVE-BLOCK)
File `strategies/p8_flow/p8_perp_ladder_maker_m4.py`; the diff against m1 is the docstring, NAME, THESIS and one new method `pull_risky_bids` called first in `on_tick` (before the blocked/size check, before any fair is computed). PARAMS are identical (no new parameter; it reuses `stop_min`).
- For every resting order of ours with `side == "buy"` on a market of a series in `PARAMS["series"]`: cancel it if (a) its market is gone from the board or has no close, or `close - now <= stop_min * 60`, or (b) `ctx.perp(<that series' perp>)` is missing or `open` is falsy. Runs for all series every tick, even when `fv` is None or the series is not quotable.
- SELL orders are never touched by this pull (exits that unwind inventory stay).
- Defect verified in the code before changing it: `ok` keeps only ladders further than `stop_min` from the close, `ms_q` is the nearest of those, and the only cancels are for `ms_q` rungs not in `keep` plus the `not quotable` branch. When the next day's ladder is on the board and within `max_hours` (30 h), the function stays quotable and the stop-zone ladder's orders are never cancelled. Confirmed by the replay below (SYN-A).
- **Correction to the trader's second claim.** "Nothing pulls quotes when the perp is closed" is only partly right: in m1, `fair_inputs` returns None when `q.open` is falsy, `quotable` is False and the `not quotable` branch cancels every resting order on that series' quoted rungs (SYN-C: m1 and m4 both end with 0 buys). What m1 lacks is a pull *ahead of* a perp close or reopen (m3's `pull_s` / `closed_min` schedule) and a pull for rungs that are not in its `ms` list (no two-sided quote). m4's rule (2) covers the second, and the first only one tick late (it acts once `open` is already false). m4 does **not** implement m3's anticipatory schedule.
- Known m1 behaviour left as is (the brief says keep exits identical): m1's `not quotable` branch and the "cancel the opposite token before re-posting" step still cancel resting SELL exits too, e.g. when the perp is shut or when no later ladder is on the board. So "exits always stay" is true for m4's new pull, not for the whole bot. A further mutation would be needed to change that.

## Mechanism (why the edge exists and who is on the other side)
There is no edge mechanism in this change. The maker mechanism of P8-04 is unchanged: a post-only bid inside a perp-anchored fair, hit by an impatient taker. The other side of a bid that rides into the close is whoever trades against a stale price in the last minutes, which is adverse selection, not a source of profit. The change removes that exposure; it cannot create P&L. The THESIS in the file names the unchanged mechanism and carries an added "Wrong if" clause (any bid of ours still resting inside the stop window).

## Markets and data
- Series: KXGOLDD (perp KXGOLDPERP) and KXWTI (perp KXWTIFUTURE), as m1.
- Data: the ledger's own 30-min snapshots `data/snaps/2026-12-21/*.json.gz` (47 frames), prints from `data/episodes/2026-12-21/steps.jsonl.gz` (only prints with ts <= the frame ts, as `engine/replay.py` does), perp candles / bars / tape copied into a throw-away sandbox and cut at each frame's time. Nothing under `data/` was written.
- Clock: slow (30 min), as m1.

## Test results
**Gate** (`python3 scripts/admit.py strategies/p8_flow/p8_perp_ladder_maker_m4.py ...`, both runs `--quick`):
1. `--parent P8-04 --quick` (as the brief wrote it): `REWORK ... problem: near-duplicate of strategies/p8_flow/p8_perp_ladder_maker.py (similarity 0.939); fork only the King's template with --parent`. The gate's `--parent` takes a file path or module name, not a bot id, so `P8-04` exempted nothing.
2. `--parent strategies/p8_flow/p8_perp_ladder_maker_m1.py --quick`: the identical REWORK line (similarity 0.939 to the first-generation file `p8_perp_ladder_maker.py`).
Normalised-AST similarity of m4 (`fund.compliance.similarity`): 0.969 to m1, 0.939 to `p8_perp_ladder_maker.py`, 0.875 to m2. `--parent` exempts one file, m4 is over the 0.9 limit against two (its parent and its grandparent), so a one-change mutant of m1 cannot pass this check as the tool is written. Nothing else was flagged: three smoke worlds ran with no exceptions at about 1.2 ms per tick, determinism held, the seven episode replays had no errors. No FULL run was made (stopped after the second REWORK as instructed); no `research/gate/` report was written; the file was not edited to lower its similarity (that would be dodging the check, not meeting it).

**Unit check of the pull** (scratch fake ctx, not committed): buys on a rung exactly 45 min from close are cancelled, 50 min kept; a buy on a market missing from the board is cancelled; sells are never cancelled; a series not in `PARAMS["series"]` is ignored; a shut or missing perp cancels that series' buys only. All 3 cases matched the expected cancel sets.

**Replay test** `research/notes/p8-maker-m4-stopzone-test-2026-12-22.py` (`python3 -I`, output `...out.txt`): m1 and m4 through the real `run_tick` / broker on the 12-21 frames, the 22:00Z gold ladder, 43 frames 00:01Z-21:47Z; the stop zone starts 21:15Z; the next day's ladder is on the board (+24.7 h) so m1 stays quotable.
- Part 1, REAL recorded frames only: m1 had **0** resting orders on the 22:00Z ladder at the first stop-zone frame (21:16:06Z) and at the last frame before the close (21:47:11Z); m4 had **0** and **0**. On the 41 pre-stop frames the order lists and gold positions of m1 and m4 are identical (9 of 41 frames have a resting order on that ladder, for both). **The criterion is met but vacuous: the recorded inputs do not make a persistent-state m1 post into the stop zone, so the real frames cannot show the defect.** Why m1 did not post on gold in the last hours was not diagnosed. Engine errors 0; 1 rejected order each (no-averaging-down rule), identical.
- Part 2, SYNTHETIC (same frames and engine, a resting order injected into the sandbox account shaped like `broker._rest` output, as if posted on the 20:44Z frame; ttl 4 ticks):
  - SYN-A, one BUY on the ATM rung (300 YES at 0.38): resting count after the 21:16Z frame **m1 1, m4 0**; after the 21:47Z frame m1 0 and m4 0, because m1's bid was filled by the real prints (m1's gold position went 57 to 357, +300 contracts; m4's stayed 57). So the defect is real and costs a fill into the last 13 minutes; the P&L of that synthetic fill is not claimed.
  - SYN-B, SYN-A plus a synthetic 100-YES holding and a resting SELL at 0.83 (so no print fills it): buys m1 [1, 0], m4 [0, 0]; sells m1 [1, 1], m4 [1, 1] in the two stop-zone frames: the exit survives the pull.
  - SYN-C, a BUY injected at 14:05Z and the gold perp shown closed (open=0) on the 14:36Z frame: **m1 0, m4 0** (m1 already cancels via its own `not quotable` branch). Rule (2) is redundant with m1 for rungs that are quoted; it only adds cover for rungs that m1's `ms` filter skips.
- Not verified: a replay where m1's own logic posts into the stop zone without injection; the "market gone from the board" branch inside the real engine (only unit-checked); WTI and the perp daily break (the replay checked gold); the effect of the pull on live fills (none exist).

**Backtests** (`scripts/backtest.py`, printed as is; the sim P&L is plumbing only):
| run | sim#0 | sim#1 | snaps (100 steps, 2.1 d) | candles (716 steps) |
|---|---|---|---|---|
| m1 default | pnl -137.6, fills 10, fees 3.86, edge@fill 0.08883, out-of-sample pnl -86.67 (3 fills) | pnl -71.49, fills 8, fees 1.69, edge@fill 0.08552, out-of-sample pnl 127.51 (4 fills) | pnl 0.0, fills 0, fees 0, edge@fill 0.0, out-of-sample pnl 0.0 (0 fills) | the same zeros |
| m4 default | identical to m1 to every printed digit | identical | pnl 0.0, fills 0, fees 0, edge@fill 0.0, out-of-sample pnl 0.0 (0 fills) | the same zeros |
The snaps and candles runs are **uninformative**: the ledger snapshots carry no prints, so a maker order cannot fill in `--mode snaps` (the broker fills only on printed trades), and `--mode candles` has no event markets to quote. The sim worlds never put a perp close or a stop-zone order in play, so m1 = m4 exactly. These runs show only that the patch does not break the engine path (errors 0).

## Variants tried (all of them; at most 3 allowed)
1. m4 `--params '{"stop_min": 60.0}'`: snaps pnl 0.0, fills 0, fees 0, edge@fill 0.0; candles the same zeros, errors 0. (The sim lines of this run were not read.)
2. m4 `--params '{"stop_min": 30.0}'`: snaps and candles the same zeros, errors 0. (Sim lines not read.)
3. m1 `--params '{"stop_min": 60.0}'`: snaps and candles the same zeros, out-of-sample half pnl 0.0 (0 fills); its sim out-of-sample lines (-86.67, 127.51) equal the default's. No variant could move a number because no fill is possible in snaps or candles mode; they carry no information about the pull window.
The backtest report files for m1 were restored to the committed version after these runs overwrote them; `research/backtests/p8_perp_ladder_maker_m4.json` holds the default-parameter run.

## Expected edge net of fees and spread, and capacity
Zero by construction: the patch only removes quotes. Maker fee on KXGOLDD and KXWTI is 0 (MAKER-804, `data/cache/kalshi_series.json`), so there is no fee saving either. What it avoids is an unquantified adverse-selection loss on bids that fill in the last minutes before a close; the desk has no measured size for it (SYN-A's +300 contract fill is an injected order, not a loss estimate). Capacity: not applicable.

## Kill condition (pre-declared)
Retire m4 / drop the patch if, after the gate exception and 14 live days, any resting BUY of ours is observed on a rung within `stop_min` of its close at a tick boundary (the pull failed), or if the pull is shown to cancel an order that should have been kept (a sell, or a buy on a rung outside the stop window while the perp is open). Retire the maker idea for good if the desk's own test (re-open 2027-01-03, MAKER-804/806) stays below fee plus adverse selection; this patch does not change that test.

## Risks and failure modes
- It does not fix the maker's fair (the desk found fair-minus-ladder disagreement, 4.0c gold and 2.8c WTI mean), so a patched m4 still has the artefact that MAKER-804 found; it only stops quotes riding into the close.
- A pull that fires on `ctx.perp(...)` missing would also cancel buys if the perp quote is absent for one tick from a data gap; m4 fails closed on purpose.
- The SELL exit risk above (m1's own cancels) is untouched.
- Repeats the lesson that a gate's duplicate check can reject a legitimate one-change mutant of a mutant; it needs a human decision, not a rewrite.

## Sources (each opened by the author; the reviewer opens them again)
- `strategies/p8_flow/p8_perp_ladder_maker_m1.py`, `..._m3.py` - the defect (lines 90-97, 141-148, 157-164) and the pull-schedule logic.
- `pods/P8/desk/2026-12-22.md` - the trader's finding and Request 2.
- `research/notes/maker-replay-2026-12-21.md` and `maker_replay_2026_12_21.py` - broker print rules, maker fee 0, the weekend/moving-window result.
- `engine/replay.py`, `engine/broker.py`, `engine/runner.py`, `scripts/backtest.py`, `scripts/admit.py`, `fund/compliance.py` - how frames, resting orders, the backtest modes and the duplicate check work.
- `research/notes/p8-maker-m4-stopzone-test-2026-12-22.out.txt` - every number quoted in Test results.
