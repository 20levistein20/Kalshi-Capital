---
id: MAKER-812
title: Resting post-only CLOSE of event-contract inventory (maker exit) instead of the taker exit - measured on the fund's own 35 exits and on 47,756 rung-frame units (REJECTED, null note)
family: maker
desk: P8
mandate: P8
author: "researcher subagent for the Head of Research (maker direction), 2026-12-24"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
MAKER-801..809 all asked "does a two-sided or one-sided quote earn the spread as an ENTRY"? None asked the inventory question: a taker bot that already holds a rung and decides to leave (P1-02 "converged", P1-03 / P6-03 "edge gone", P4-06 "thesis flipped") pays the taker fee plus the spread to exit. Hypothesis: a resting post-only SELL at the token's ask, left for one 30-minute frame and only then crossed, beats the immediate taker exit, because the exit is a hedge/close (no view, no need to be filled) and the series are maker-fee-free, so a fill saves the whole exit wall. Pre-declared bar: contract-weighted mean of (maker-first proceeds minus immediate-taker proceeds) above 0 with a cluster-bootstrap 95% lower bound above 0, in the all-units control or in the fund's own exits.
**Verdict: rejected.** The sign is negative in every pre-declared cell. The one-frame resting exit fills 17.4% of units, saves the wall when it fills, and gives it back (and more) in the unfilled branch because the fills are the rising frames and the non-fills are the falling ones. Nothing to seat; the number to carry is the break-even in the Edge section.

## Mechanism (why the edge would exist and who is on the other side)
- Counterparty the idea needs: a taker who lifts our ask while the mid is NOT moving away from us (pays spread 1.81c plus a fee of 1.25c, both measured below, for liquidity).
- What the data says instead (all from the held ledger, scripts below): that taker mostly arrives when the bid has already risen through our price. Of the units that fill, the certain-fill rule (next frame's bid >= our ask) accounts for essentially all of them: the fraction of units with ANY recorded taker print at or above the ask (queue ignored) is only 3.5% overall and 2.5% in flat states, against a fill share of 17.4% overall and 10.4% flat. The tape adds +0.1 pp of fills (fill_print 0.176 vs fill_cert 0.174). So a fill is a bid that moved up through us, not a patient taker, and an unfilled exit is a bid that stayed or fell: the exit signal ("converged", "edge gone") already selects the falling ones (mean next-frame bid change after the fund's own exits: -3.26c per contract, 50% of contracts fell).
- Structural identity (not a measurement): with a martingale mid and one-tick spreads, "fill iff the bid rises to our ask" makes the policy's gain P(fill) x (spread + fee - E[rise | fill]), which is <= 0 whenever the average rise on a fill exceeds spread + fee. Only prints that hit the ask WITHOUT moving the bid can make it positive, and those are what the tape cannot show (coverage 3-25%, queue ahead unmodelled).
- State dependence: the resting exit is worst after a bid move (S_down and S_up both -1.04c per contract) and least bad in flat frames (-0.28c). It does not turn positive in any pre-quote state.

## Markets and data
- Series: every commodity series in `data/snaps` (cat `commodities`), 189 frames 2026-12-19 23:36Z to 12-23 23:54Z, 30-minute cadence; fee flag `['k', 1.0, 0]`, fee type `quadratic` multiplier 1.0 in `data/cache/kalshi_series.json` (167 commodity series, 0 charge a maker fee; maker fee 0 used throughout).
- Fund's own exits: `data/fills/*.jsonl` (304 fills, 12-20 to 12-23). Population = side sell, inst `K:`, tag in {converged, edge gone, thesis flipped, exit reverted}: 49 fills, 1,664 contracts, fees $18.24 (of $353.76 total fund fees). Forced exits (`retired-by-pm`, `ladder`, `delta hedge`) are excluded by pre-declaration.
- Tape: `data/episodes/*/steps.jsonl.gz` trades (de-duplicated), `books` not used (queue ahead = displayed `yas` / `ybs`).
- Scripts (pre-declared rules in each docstring, `python3 -I`, deterministic, outputs byte-identical on a second run): `research/notes/maker-810-exit-replay.py` (+ `.out.txt`), `research/notes/maker-810-population.py` (+ `.out.txt`), `research/notes/maker-810-breakeven.py` (+ `.out.txt`).
- Clock: slow (30 minutes). A fast clock would help the resting order only if prints could be replayed at 2-minute resolution, which the ledger cannot (frames and episodes are the same 30-minute grid).

## Expected edge net of fees and spread, and capacity
Fee arithmetic: taker `ceil(0.07*C*P*(1-P))` per order; at C = 100 the mean fee over the flat eligible units (bid 0.10-0.90, spread <= 3c) is 1.251c per contract, the mean spread 1.813c, so a fill that does not move the bid is worth 1.813 + 1.251 = **3.064c per contract** against the immediate taker exit (maker fee 0). Pessimistic per-order rounding: the taker side is already rounded up per order, the maker side is 0 on these series.

Measured (control, `maker-810-population.out.txt`; unit = (market, frame, token side), 0.10 <= bid <= 0.90, spread <= 3c, three consecutive frames, C = 100; delta = maker-first minus taker-now, cents per contract; 95% = bootstrap over 401 event-day clusters, which does not remove the serial dependence of 30-minute frames):

| pre-quote state (bid change over previous frame) | units | fill share (certain / with prints) | delta c/ct [95%] |
|---|---|---|---|
| all | 47,756 | 0.174 / 0.176 | **-0.54 [-0.67, -0.43]** |
| S_down (<= -2c) | 7,539 | 0.319 / 0.321 | -1.04 [-1.33, -0.74] |
| S_flat (|chg| < 2c) | 31,354 | 0.104 / 0.105 | -0.28 [-0.36, -0.22] |
| S_up (>= +2c) | 8,863 | 0.300 / 0.302 | -1.04 [-1.21, -0.86] |

Measured on the fund's own voluntary exits (`maker-810-exit-replay.out.txt`; 49 exit fills, 35 replayable, 1,407 contracts, 16 clusters = (bot, market); 9 dropped for a null quote in the frame, 5 for a market missing from the next frame): taker proceeds 46.79c per contract at the frame bid; maker-first (join at the ask or improve by 1c, same result because every spread was 1c) **delta -3.66c per contract, cluster-bootstrap 95% [-9.50, +0.38]**, filled share 24.5%. Dollar decomposition: total -$51.51 on 1,407 contracts; one cluster (P6-03 KXGOLDD-26DEC2217-T3600 NO, 262 contracts, bid 0.53 -> 0.36, -$44.20) is 86% of it; without that cluster the delta is -0.64c per contract. The conclusion rests on the control, not on these 16 clusters.

Break-even (`maker-810-breakeven.out.txt`): in S_flat the delta of -0.28c would be erased by an extra **9.1 percentage points** of non-moving fills (7.2 to 11.8 pp over the interval). The ledger shows a recorded any-print share of 2.5% in that state; at the best tape coverage the earlier audits found (25%) the unrecorded part is at most about +7.5 pp BEFORE the 50% print rule and the queue ahead are applied, so reaching break-even needs better coverage than any audit has measured. This is an arithmetic bound, not a measurement of the unrecorded tape.

Capacity (why even a win would be small): the whole prize is the exit wall on voluntary event-contract exits, 1,664 contracts and $18.24 of fees in 4.5 days at the current Rookie sizes (18.24 / 1,664 = 1.10c per contract of fee on those fills, plus the spread). It does not change any desk's ranking.

## Kill condition (pre-declared)
Status is rejected, so this is the re-open test. Re-run the three scripts unchanged on 2027-01-12 (ledger will hold about 20 days, roughly 4 times the clusters). Re-open only if **all** hold: (1) the all-units control `delta_cert` has a lower 95% bound above 0 with at least 600 event-day clusters; (2) the S_flat cell is above 0 (point estimate) with fill_print minus fill_cert at least 2 pp (the tape finally sees non-moving fills; Engineering tape coverage on the exiting series at least 60% of the change in `vol`); (3) at least 15 voluntary exits by at least 4 bots on at least 8 distinct markets with a mean delta above 0 and no cluster above 40% of the contract-cents. Absent that, a bot design that adds a resting exit (not seated here) is killed on the first 20 resting exits if the realised unfilled-branch loss exceeds the saved wall.

## Risks and failure modes
- Lessons it would repeat: "A resting bid is filled by takers who have already seen the move" (P3-02), in its exit form; "Leaving costs spread plus taker fee ... decide before seating whether the book holds through the reveal" (P1-01, P8-04): the cheaper lever for the taker desks is not to exit near-certain winners at all (several ledger exits sold 0.96-0.99 tokens; hold to settlement costs no fee), which this note did not measure for lack of outcomes (settled.json plus the episode settlement files hold 55 results, mostly AAA, diesel and Brent rungs).
- Replay limits: (a) the actual fill price equals the frame's token bid on only 14 of 35 replayed exits (the broker fills against its own depth book; "depth and summary books disagree", LESSONS), so the taker baseline is the frame bid, not the realised price; (b) frames exist only for markets with vol24 > 0; (c) tape coverage 3-25% means every print fill is a floor, but the any-print column bounds it; (d) one-frame horizon only, a two-frame rest was not run (pre-declared single horizon); (e) the 30-minute frame units overlap in time and in event, so the cluster bootstrap understates the interval; (f) the paper broker cannot post to perps, so the perp version of the same question (MAKER-808) is untestable here.
- Not measured and not claimed: a signal-conditioned exit (exit only after a favourable move), time-to-close splits, and any rung outside the 0.10-0.90 zone (near-certain tokens), because each would be a second or third pre-declared cell on a sample this size.
- Which claim is NOT used as evidence: P8-03's booked +$216.33 (a code-closed position, unproven per LESSONS) is not cited anywhere above.

## Sources (each opened by the author; the reviewer opens them again)
No external web page and no Kalshi connector read were used in this note; every number is from a script run on the held ledger in this session.
- `research/notes/maker-810-exit-replay.py` and `.out.txt`: 49 voluntary exit fills (1,664 contracts, fees $18.24 from `data/fills/*.jsonl`), 35 replayed, delta -3.66c per contract [-9.50, +0.38], filled share 24.5%, 16 clusters; mean next-frame bid change -3.26c, 50% of contracts fell.
- `research/notes/maker-810-population.py` and `.out.txt`: 47,756 units, 401 event-day clusters, delta -0.54c [-0.67, -0.43] overall, -0.28 flat, -1.04 after moves; any-print share 3.5% overall / 2.5% flat.
- `research/notes/maker-810-breakeven.py` and `.out.txt`: S_flat mean spread 1.813c, mean taker fee 1.251c, break-even extra fill 9.1 pp.
- `data/snaps/*/*.json.gz` (189 frames), `data/episodes/*/steps.jsonl.gz` (trade prints, de-duplicated), `data/fills/*.jsonl` (304 fills), `data/meta/settled.json` and `data/episodes/*/settlement.json` (55 outcomes), `data/cache/kalshi_series.json` (167 commodity series, 0 with a maker fee).
- Read, not re-measured: `research/ideas/MAKER-801.md` and `MAKER-803..809.md` (entry-side maker nulls, tape coverage 3-25%, queue and adverse-selection findings), `research/ideas/CROSSTENOR-605.md`, `LESSONS.md`, `pods/P8/NOTES.md`, `roles/_COMMON.md`, `FUND.md` section 1, `research/IDEA_TEMPLATE.md`.

## Review (source check, 2026-12-24)
VERIFIED. No external source was cited. Re-ran `maker-810-exit-replay.py`, `maker-810-population.py` and `maker-810-breakeven.py` with python3 -I: all three outputs byte-identical to the stored `.out.txt`. Caveats accepted from the author: the taker baseline is the frame bid (equals the realised price on 14 of 35 replays), tape coverage is 3-25% so fills are a floor, the cluster bootstrap ignores serial dependence so intervals are too narrow, and the fee schedule is the engine cache, not the primary Kalshi rules. The 35-exit replay is 86% one cluster; the 47,756-unit control is the evidence. Measured null stands; status rejected; re-open test dated 2027-01-12 as declared.

Note (Head of Research, bell B): this idea was written under the number MAKER-810 by a second researcher in the same daily shift that another bell also used; it was renumbered MAKER-812 on merge. The files under research/notes/ keep their original names.
