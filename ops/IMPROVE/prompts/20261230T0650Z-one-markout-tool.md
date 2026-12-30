# One markout tool: who is paid on each ladder, the maker, the one who follows the flow, or nobody

Written 2026-12-30 06:50Z by the Fable improvement run. Role: Head of Engineering. Paper only; read-only on `data/`.

## Goal and why (audit evidence)

The fund has no proven edge (5 bots on $16,250 of $1,000,000; AUM $1,000,176; live models 3 of 10) and since
2026-12-29 19Z it has had, for the first time, a book before every traded interval of every market (the `pv`
volume-step rows) next to the two-minute rows of every market in its last 3 h. That is the data that says, per
series, whether a resting order is paid, whether the flow is informed, and whether following or fading a trade
pays after the fee. It is the only place a maker edge or a flow edge can be found, and the maker lane is the only
fee-free lane on this venue.

What the desks did with it in 36 hours: they wrote the same tool eight times. Since 12-29 00Z:
`maker823_stepmarkout.py` (488 lines, Research), `p4-aaa-flow-markout-2026-12-29.py` (624) and
`p4-aaa-passive-flow-2026-12-30.py` (745, P4), `p6_flow_markout.py` (454) and `p6_lowm_flow.py` (290, P6),
`p8-ladder-printmarkout-2026-12-29.py` (432, P8), `inventory719_markout.py` (226), `p2_maker_markout_real_prints`
(81): about 3,340 lines, five desks, each with its own side rule (the old book against `last`, or the row's own mid),
its own fill price (at `last`, one tick inside, joined), its own mark (the nearest row, the next row after 300 s, the
next full frame), its own unit (event x side x 15 minutes, series-day, event x close day) and its own verdict.
Their numbers cannot be laid side by side (MAKER-823: -1.12c at +5 min on 18 units; P6: -3.97c against a 4.26c wall on
9 clusters; P8: "not told apart from zero" on 4 close days), six of the last eight quant shifts ended "nothing
seatable", and each shift spent most of its 25 minutes writing the reader. `cell.py` ended the same duplication for
calibration on 12-26 and found the fund's one lead the same day. Backlog item 1 of the last run.

## Exact behaviour

`python3 scripts/markout.py [--series A,B] [--by series|und|all] [--split ttc|band|spread|dir|size] [--h 120,600,1800]
[--mark 600] [--cap 100] [--days N | --from ISO] [--to ISO] [--data data] [--json]`

1. **Steps.** Stream `panel.frames(data, start, end, fine=True, steps=True)` in time order. For each market row, the
   book BEFORE is `pv` when the row carries one, else the market's previous row; either must be at most 200 s older
   than the row (`MAX_GAP_S`), else the step is counted `old_book` and dropped. A step is `vol` minus the old `vol`,
   more than 0, with a `last` strictly between 0 and 1.
2. **Side** (the rule every desk already uses, and `backtest.volume_print`): `last` at or under the old best bid: a
   taker SOLD yes (s = -1); at or over the old best ask: a taker BOUGHT yes (s = +1); inside the old spread: dropped
   and counted `inside`; no quote on the side `last` is on: `one_sided`. One print a step, at `last`: a step can hold
   several prints on both sides; the output says so.
3. **Six books per step**, in cents a contract, net of the fee of that book (`engine.fees`, the row's own `fee`):
   - `aggr`: the taker who made the print, at `last`, taker fee. Is the flow informed?
   - `mk@touch`: a resting order AT the old touch the taker hit (old bid when it sold, old ask when it bought), first
     in its queue, maker fee (0 on every commodity series today). The incumbent: an upper bound, not a book a new
     quote can have. (A resting order priced at `last` would be the mirror of `aggr`, so it is not a book.)
   - `join`: the same order BEHIND the size displayed at that touch in the old book: it weighs only the contracts
     the step leaves after that queue (0 when the step did not clear it). The book a quote that joins really gets:
     filled when the level is swept.
   - `mk+1`: a post-only quote ONE TICK INSIDE the old touch (old bid + tick when the taker sold, old ask - tick
     when it bought), only where the old spread was at least 2 ticks: first in line, every step of its side.
   - `follow`: a taker who sees the row and trades the aggressor's way at the row's own touch (ask for a buy, bid
     for a sell), taker fee. `fade`: the same against it.
4. **Marks.** `+0` (the row's own mid), each `--h` horizon (the market's first row at or after ts + h, at most 1,900 s
   later so the next 30-minute full frame always serves: the median real lag is printed), and `settle` (the result in
   `panel.outcomes`). A mark needs a two-sided book. `mk+1` is also marked at the touch it would be closed into
   (`mk+1 exit`: bid for a long, ask for a short; no taker fee added, said in the legend).
5. **Weights and unit.** A step weighs min(contracts, `--cap`) (default 100: a quote of that size; 0 = every contract).
   The unit is the UTC day: per cell and mark, the weighted mean of each day (the trade day for a horizon mark, the
   close day for `settle`), then mean, t (mean over sd/sqrt(days)) and the count of positive days across days.
6. **Verdict, fixed in code**, per cell, on `--mark` (default +600 s): fewer than 6 days: `TOO FEW DAYS (k of 6): count
   nothing`. Else, for `join`, `mk+1`, `follow` and `fade`: `LEAD` only if t at the mark is at least the Bonferroni
   bar for (cells x 4 books) looks (never under 3.0), at least 80% of days are positive, and the book is also positive
   held to the result (`settle` mean over 0 on 3+ close days; a `join` lead says it needs the queue and a replay).
   `CLOSED` for a book whose t is under minus the bar. Otherwise `not told apart from zero`. The line carries the
   looks and the bar. A t is printed in the table only from 6 days on; under that the cell shows positive days/days.
7. **Output.** `--brief`: one line a cell (the scan). Default: one block a cell, biggest weight first: counts (steps, contracts, days, dropped by reason),
   a table mark x book as `c (t, days)`, the verdict. `--json` prints the same as one JSON object. A header says the
   window, the first step-row time, what a near-close step and a far step are, and the caveats in three lines.

## Files and contracts

- New `scripts/markout.py` (read-only; imports `engine.panel`, `engine.fees`; never writes under `data/`; no venue
  call). Pure functions so tests feed frames directly: `collect(frames, series=None, ...) -> (steps, drops)`,
  `pnl(step, cfg) -> {mark: {book: cents}}`, `cells(steps, by, split, cap) -> {...}`, `verdict(cell, looks, mark)`.
- New `tests/test_markout.py`.
- `roles/_COMMON.md`: replace "read the `pv` rows yourself" in item (3) of the step-row paragraph with the command,
  and one sentence: a desk script for markouts is accepted only for what this tool does not print.
- `ops/IMPROVE/LOG.md`.
- Not touched: `engine/`, `fund/`, strategies, `data/`, locked values, schedules.

## Plan

1. `collect` with the pending-mark stream (no per-market history kept in memory). 2. `pnl` and the fee calls.
3. `cells`, t and the verdict. 4. CLI and printing. 5. Tests. 6. Run on the ledger: whole universe, then the AAA
family split by spread against MAKER-823's cell, then gold/silver against P6's sign. 7. Role paragraph, log.

## Edge cases

- The same live tick is a full frame and a fine frame within 1 s: the second row has no volume step, so no double
  count; a far market in a full frame and as a step row of the same tick is counted once (through `pv`).
- A `pv` carried across a process restart can be up to 2 h old: the 200 s bound applies to it too.
- One-sided old book: classified only on the side that exists. One-sided mark: no mark for that step (counted).
- A market that closes before a horizon: no horizon mark, `settle` still counts.
- `vol` going down or missing, `last` missing, 0 or 1: dropped by reason.
- Old spread of 1 tick: no `mk+1` (a post-only quote cannot improve it); `mk@last` still counts.
- No fine frames at all, or none in the window: a sentence, exit 0.
- Fee rounding: `fees.fee_per_contract(..., lot=100)`.

## Acceptance checks

- `python3 -m pytest -q tests` (all, with the new file), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- Tests fix by hand: side rule (bid, ask, inside, one-sided, old book, `pv` over memory); each of the six books on
  one step against numbers computed by hand, fee included; the horizon mark takes the first row at or after +h and
  refuses one later than +h + 1,900 s; settle clusters by close day; the cap and the queue of `join`; t over days;
  the three verdicts.
- The whole-universe run finishes in under 2 minutes and prints a block for every series with a classified step.
- On KXAAAGASD, W, KXDIESELD, W with `--split spread`, the `mk+1` mean at about +5 min in the 3+ tick cell has the
  sign MAKER-823 measured (negative); on gold and silver the `fade` book loses (P6's sign).
- `git status` shows nothing under `data/`.

## Changed while building (same run)

The first run showed `mk@last` to be the mirror of `aggr` and biased (a step that walks the book is priced at its last,
best-for-the-maker print), so it was replaced by `mk@touch` (first in line at the old touch) and `join` (behind the
displayed queue, weighted by what the step leaves). The second mark of every judged book became the result, and the
table prints a t only from 6 days on (a t of -302 on 3 days was on the first print).
