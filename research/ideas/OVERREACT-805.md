---
id: OVERREACT-805
title: Ladder overreaction fade m3 — exit robustness (re-issued exits, state kept until flat) and a derived calendar gate; no new edge claimed
family: overreact
desk: P8
mandate: P8
author: "quant P8 (developer, m3)"
status: gated
claimed_by: null
created: 2026-12-21
---

## Hypothesis
There is no new return hypothesis. OVERREACT-802's thesis (fade a one-tick ladder-mid jump that the perp did not make) and m1's entry model and 7-day hourly vol are carried over untouched. m3 tests one claim: **the seated P8-03 (m1) can leave positions with no managed exit, and a mutant that keeps trade state until the position is flat, re-issues a refused or unfilled exit every tick and stays out of the post-close / post-reopen window is strictly safer**, at the cost of realising exits that m1 would simply carry. File: `strategies/p8_flow/p8_ladder_overreaction_fade_m3.py` (NAME "Ladder overreaction fade m3", POD P8, CADENCE slow, parent m1 = `strategies/p8_flow/p8_ladder_overreaction_fade_m1.py`; one mutation family: exit robustness).

Defects it answers (desk book `pods/P8/desk/2026-12-21.md`, requests 2 and 3; PM note in `pods/P8/NOTES.md`):
- (a) request 3: a horizon/revert sell that is refused (`post_only sell would cross the bid`) or does not fill is never re-issued, and the trade state is dropped on the exit, so 250 Brent lots sat with no resting exit for 18 h.
- (b) request 2: no calendar gate; a fade right after a series' close/settlement print, or right at a perp reopen, is a fade of a repricing, and no resting entry may cross a perp close.

## Mechanism (why the edge exists and who is on the other side)
Unchanged from OVERREACT-802: one impatient taker sweeps a thin rung, the mid moves, the perp ref did not, and makers refill. That is the only source of any return here, and it is unproven (3 live fills, nothing settled, `research/notes/p8-02-m1-vol-fix-2026-12-21.md` section 6).

What m3 adds is control, not edge. From the code (`engine/broker.py`, read, not changed):
- A taker sell fills at most 50% of each displayed level (`fill_fraction`), top-5 depth. A 250-lot exit into a 200-lot bid sells 100, then 100, then 50. m1 issues one sell, pops the trade state, and the rest of the position is never touched again. That is a sufficient mechanism for the 18 h gap and S2a below reproduces it; the live ledger does not show whether the Brent exit failed this way or by the reject, only that no exit followed.
- A post-only sell is refused when `bid >= limit` where the broker's bid is the best of the depth book (`lv`), while m1 prices off the summary quote `yb`/`nb`. When the depth bid is better than the summary bid by a tick the sell crosses (S3 reproduces the exact reject text). I have not confirmed that this is what happened on the live Brent exit; it is a reproduction of the message, not a diagnosis of that fill.
- Under HALT the broker refuses every order, sells included (`execute`, `execute_perp`). m3 re-issues each tick, so it exits when HALT lifts; it cannot exit during HALT (an Engineering question, see Risks).

## What changed (inside the EVOLVE-BLOCK; entry model, margin, jump test, vol, sizing untouched)
1. **State kept until flat.** `trades[tok]` is dropped only when `ctx.pos(tok) < 1`. A market that is no longer listed (closed, awaiting settlement) keeps its state. State is an 8-element list (m1's 5 plus exit reason, exit tick, tries); m1-format records are padded.
2. **Exit re-issued every tick.** Once an exit is due (reverted / horizon / near close / stop, same precedence as m1) it is sticky. Each tick: if a resting sell already covers the whole position, do nothing; otherwise cancel our resting orders on the token and send one sell for `floor(ctx.pos)` (so the sum of resting plus new never exceeds held; a per-tick invariant asserted in the check).
3. **Passive then taker.** A `reverted` exit is passive first (post-only at best bid + 1 tick, where best bid is the higher of the summary and the depth bid, `ttl` 2) and only while the spread is at least 2 ticks (m1's rule). After `exit_passive_ticks` (2) ticks from the trigger, or at once on horizon / stop / near close, it is a taker close, repeated each tick until flat (the broker's 50% fill rule bounds the speed).
4. **Near-close window is a PARAM.** `close_exit_min` 35 (band 20-39) replaces m1's fixed 900 s. A 30 min 40 s clock lands in a 15 min window only about half the time; 35 min lands one tick in it every time, and stays under `stop_min` 40 so no entry is closed straight away. This is a behaviour change, not a pure bug fix (see V2/V3).
5. **Adoption.** A held position in our series with no state (lost memory) is adopted with a restarted horizon clock and no revert test.
6. **Calendar gate, only from `ctx.now`, listed markets' `close` and perp `open` flags.** No new entries in a series within `cal_after_min` (60) minutes after its last passed close (the nearest listed close seen last tick that has now passed), or within `cal_reopen_min` (35: the tick that sees the reopen and the next one) after the perp flag goes 0 to 1. Held positions are always managed. Resting BUY orders on our series are cancelled while the perp is closed or within `cal_pull_min` (45) of a close time of day learned from past open to closed flips (m1/m3 place no resting buys; this is a belt-and-braces rail and is exercised only by an injected order in the check). The gate does not look at tickers or dates.
7. Counters in `ctx.memory["xstat"]`: `passive`, `taker`, `reissue`, `adopted`, `pulled`, `gate_ticks`; `ctx.log` writes one line per re-issue.

THESIS extended with the falsifier "Wrong if ... any position sits more than 2 ticks past its exit trigger with no resting or issued sell, or the calendar gate removes entries whose realised markout was positive on average."

## Markets and data
- KXGOLDD/KXGOLDPERP, KXWTI/KXWTIFUTURE, KXBRENTD/KXBRENTFUTURE, as m1. Perp `ref`/`cs`/`open`, `ctx.perp_hist` (tape/bars/hourly) for fair and vol, `ctx.book` for depth, `ctx.resting`, `ctx.pos`.
- Clock: slow.
- Evidence files: `research/notes/p8-05-m3-exit-gate-check-2026-12-21.py` (check script) and `.out.txt` (its output), `research/backtests/p8_ladder_overreaction_fade_m3.json` (default run), `research/gate/p8_ladder_overreaction_fade_m3.json`, `data/snaps` read through `scripts/backtest.py` (89 steps, 2026-12-19 23:36Z to 2026-12-21 20:44Z).

## Expected edge net of fees and spread, and capacity
None claimed. m3's entries are m1's (same fair, margin 0.03, notional $300, max 4 open), minus the few the gate removes. The change in cost is on the exit side: a taker exit pays `ceil(0.07*C*P*(1-P))` plus the spread to the bid (1.75c per contract at 50c) where m1 on an orphaned position paid nothing, because it never exited. Replay fees: m3 20.85 vs m1 15.39 (+5.46; $4.09 of it is the 235-lot Brent exit). Capacity is m1's.

## Kill condition (pre-declared)
Kill (retire, and keep m1 only if flat) if any of: (i) after 60 settled fades the average mid change over the holding horizon is not in the fade direction, or net P&L per contract after fees is negative (OVERREACT-802's); (ii) any position is observed more than 2 ticks past its exit trigger with no resting or issued sell (`xstat`, `ctx.log` and the fills file make this a mechanical check); (iii) the gate removes entries whose realised markout was positive on average (needs a counterfactual log; `gate_ticks` counts series-ticks only, not the entry that would have fired); (iv) exit slippage: average taker exit price more than 5c below the bid at the trigger tick over 20 exits.

## Risks and failure modes
- **Not shown to make more money; on the one sample it makes less.** See Backtests. m3 realises what m1 carries as an unsettled mark. If the Brent T88 YES settles in the money m1 will have been right to hold; that settlement (22:00Z 12-21) is not in the ledger as of the last snapshot (20:44Z).
- **Exit slippage.** The taker close has no price floor (m1 neither), walks the displayed top-5 depth at 50% per level, and now repeats each tick until flat; on a thin book that can sell the tail of a large position well below the first bid. A floor would reintroduce the "unsold position" defect, so none was added.
- **The gate cannot see the WTI settlement print.** The print that produced the 19:43Z fill (NYMEX settle about 19:30Z) is 4 h before the WTI ladder's `close` field (23:30Z); a gate built from `close` and perp flags does not see it. In the replay the gate flags nothing at the 12-21 19:43Z WTI tick (the only WTI/Brent flags are the 12-20 22:59Z and 23:30Z reopen ticks, about 20 h earlier; no WTI ladder closed inside the replay), so that fill would still be taken. Request 2's WTI example is therefore not fixed. It needs a release/print time the SDK does not give (or m2's edge cap, a different mutation). Also `close` is venue-movable (LESSONS P4-04: a close-convention change silently shifted several bots).
- **Learned perp close times of day** are a lower bound (the last tick that saw the perp open), so a pull window can start up to one tick early; with no history (first day) there is no pull window, only the "perp closed" pull.
- **Paused bots do not run `on_tick`** (`engine/runner.py`: `a["paused"]` then `continue`), so a paused m3 holding a position has no exit either. P8-02 has been in this state (paused with inventory) since the PM's 20:10Z note. Pause with inventory is not safe for any bot; Engineering or the trader's checklist should treat `flatten` as the safe way to stop a bot that holds.
- **HALT blocks closing sells** (broker refuses every order). Needs an Engineering decision; m3 only guarantees the retry.
- Lessons it could repeat: "a kill test the fund cannot reach" (the gate counter does not log counterfactual entries); "one unsettled subject" (every P&L figure here is an open mark or an exit at the bid, not a settlement).

## Backtests (all numbers; every variant tried)
**Gate.** `python3 scripts/admit.py strategies/p8_flow/p8_ladder_overreaction_fade_m3.py --parent strategies/p8_flow/p8_ladder_overreaction_fade_m1.py`: **SHIP**, no problems, no warnings, clock slow; one `--quick` run first (SHIP), then the full run (SHIP), no REWORK. Hash `bb571cdb33480f6a` (`research/gate/p8_ladder_overreaction_fade_m3.json`). Smoke seeds 11/12/13: pnl +44.33 / -13.56 / -188.48 on 8 / 16 / 13 fills (m1: -20.42 / -151.75 / -188.48 on 10 / 13 / 13), 0.81-0.95 ms/tick; replays 0 fills. Duplicate check: similarity of m3 to m1 0.586, to the original 0.530, to m2 0.511 (threshold 0.9), so it passes with or without `--parent`; the P4/P6 lineage requests do not bite here.

**`scripts/backtest.py --mode all --split 0.5`** (sim = 2 seeds x 10 days, plumbing only; snaps = 89 ledger steps; candles = perps only, 0 fills for a ladder bot). The m1 column is the same `_run()` the CLI uses, called on the same data now (m1's own backtest json was not rewritten).

| run | sim#0 pnl (fills) | sim#1 pnl (fills) | snaps pnl (fills, fees, edge@fill) | snaps dd / sharpe | snaps out-of-sample half |
|---|---|---|---|---|---|
| m1 (seated) | -256.48 (48) | -6.28 (5) | **+403.31** (13, 15.39, 0.118) | 0.00773 / 18.1 | +403.31, 13 fills |
| **m3 default** | -93.45 (50) | +8.15 (7) | **+285.42** (22, 20.85, 0.118) | 0.00694 / 16.45 | +285.42, 22 fills |
| V1 `{"cal_after_min":0.0,"cal_reopen_min":0.0}` (gate off) | -93.45 (50) | +8.15 (7) | +285.42 (22) | same | same |
| V2 `{"close_exit_min":15.0}` (m1's window) | -93.45 (50) | +8.15 (7) | +285.42 (22) | same | same |
| V3 `{"cal_after_min":0.0,"cal_reopen_min":0.0,"close_exit_min":15.0}` (re-issue and state only) | -93.45 (50) | +8.15 (7) | +285.42 (22) | same | same |

Three variants run, all recorded; none was cherry-picked. They are identical to the cent because neither the gate nor the near-close window changed a single order in any of these worlds (verified separately, next table): the whole difference between m3 and m1 here is the exit logic. In the snaps run the in-sample half has no fills (every fill is in the second half), so "out-of-sample" is the whole sample. Sim and `candles` are not evidence.

**Where m3 and m1 differ on the 89 ledger steps** (per instrument, net of fees; open positions marked at the bid of the last step, nothing settled):

| position | m1 | m3 | what happened |
|---|---|---|---|
| Brent T88 YES, 250 lots @0.47 | held 250, mark 0.97: **+120.64** | sold 250 (1, 7, 7, 235 lots at 03:22Z, 04:54Z, 05:24Z, 05:55Z at 0.47, 0.59, 0.56, 0.46): **-9.60** | m3 exits on `reverted`; m1 never sells the tail |
| gold T3618 YES, 77 lots | sold 14, held 63 @0.40: -25.37 | sold all 77 over 5 ticks on `stop`: -12.67 | +12.70 for m3 |
| WTI T81.49 YES, 518 lots @0.27 | sold 69, held 449 @0.95: +314.21 | sold 83, held 435 @0.95: +313.86 | thin bid; m3 re-issued 5 times, 435 lots still held at the last step |
| others (Brent T87, T87.50, gold T3638, T3628) | +0.39 +0.26 +0.02 -6.84 | same | |
| total | +403.31 | +285.42 | -117.89, of which Brent -130.24 |

So on this path the "safer" bot gives up an unsettled $121 winner that m1 got by not exiting. That is the cost of control, not a measurement of edge in either direction; one 250-lot position is 110% of the gap.

**What the gate did** (default vs gate-off, same worlds; "entries removed" = buy fills present gate-off and absent gate-on):

| world | series-ticks gated | buys gate-on / off | entries removed |
|---|---|---|---|
| sim seed 31, 10 days | 64 of 1098 | 17 / 17 | 0 |
| sim seed 32, 10 days | 64 of 1098 | 3 / 3 | 0 |
| smoke seed 11, 160 ticks | 24 of 462 | 3 / 4 | 1 (gold NO, 147 lots, one tick after the 22:00 close) |
| smoke seed 12, 160 ticks | 24 of 462 | 5 / 5 | 0 |
| smoke seed 13, 160 ticks | 24 of 462 | 5 / 5 | 0 |
| ledger snaps (89 steps) | 4 of 174 (WTI and Brent, perp reopen 12-20 22:59Z and 23:30Z) | 7 / 7 | 0 |

The series-close branch never fired on the ledger (no ladder closed inside the 89 steps; first close 22:00Z 12-21). The gate is exercised by the sim worlds and the check script, not by live data.

**Check script** (`python3 research/notes/p8-05-m3-exit-gate-check-2026-12-21.py`; the real `engine.sdk.Context` and `engine.broker.Broker` around a scripted rung; deterministic, two runs byte-identical; 51 asserts, 0 failed; full output in `research/notes/p8-05-m3-exit-gate-check-2026-12-21.out.txt`):
- S1: a HALT-refused `reverted` sell at tick t2 is re-issued at t3 (passive 250 @0.47), and at t4 (2 ticks after the trigger) falls to a taker close that sells all 250; state dropped only then. (m1 also re-issues in this case, by cancel and re-post every tick, but never falls to taker before its horizon.)
- S2a: horizon exit into a bid of 200 (100 filled per tick): m3 sells 100, 100, 50 and is flat; m1 sells 100 once, drops the state, and 150 lots sit forever. S2b: a refused horizon taker sell: m3 re-issues the next tick and is flat; m1 leaves all 250.
- S3: depth bid 0.47 above summary bid 0.46: m1's passive sell at 0.47 is refused with `post_only sell would cross the bid`; m3 prices 0.48 and rests.
- Over-sell invariant (resting sells that survive plus new sells never exceed held) checked on every tick of every scenario: 0 violations; total sold in S2a = 250 of 250.
- S4: with a held rung whose exit is due every tick and a -0.10 unexplained jump on another rung at the decision tick: entry allowed in the two controls, **blocked** 10.7 and 41 min after a series close, **allowed** at 72 min; **blocked** on the perp-reopen tick and one tick later, **allowed** two ticks later; the exit sell for the held rung is emitted in all 8 cases; m1 emits the entry in all 8.
- S5: a resting buy is kept 2.5 h before a learned perp close, pulled 30 min before and while the perp is closed; the resting sell is never touched.
- S6: state kept while the market is unlisted with 250 held, dropped when the position settles; a stateless 100-lot position is adopted and exited at its restarted horizon (tick 6).

## Recommendation (honest)
Seat m3 **only as a replacement for P8-03, never beside it** (two bots on one identity split one book, LESSONS), and only if the PM accepts the trade made explicit above: it removes the orphaned-position failure and the post-close / post-reopen fade window, and it realises exits that m1 would carry. It is not shown to be better, it is not shown to be worse, it adds no edge, and on the 89-step replay it is $118 lower because it sold the Brent winner. Swap it in when P8-03 is flat (retiring a bot liquidates at the bid and costs the spread); `new_bot.py ... --parent P8-03`. If the PM would rather keep carrying winners than guarantee exits, do not seat it.

## Sources (each opened by the author; the reviewer opens them again)
- `engine/broker.py` — `_taker` (50% of displayed size per level, held net of resting sells), `_rest` (post-only sell crosses when the depth bid is >= limit), `execute` (HALT refuses every order); `engine/runner.py` (paused bots skip `on_tick`; orders run after `on_tick`).
- `research/notes/p8-02-m1-vol-fix-2026-12-21.md` — m1 entry/vol and its three-fill, no-settlement evidence; `research/notes/p8-02-m2-entry-rail-2026-12-21.md` section 6 — the orphaned 250-lot Brent position; `pods/P8/desk/2026-12-21.md` — requests 2 and 3; `LESSONS.md` — P4-04, "unsettled subject".
- `research/notes/p8-05-m3-exit-gate-check-2026-12-21.py` and `.out.txt` — the check; `research/backtests/p8_ladder_overreaction_fade_m3.json` — the default run.
