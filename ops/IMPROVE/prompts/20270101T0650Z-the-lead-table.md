# The lead table: one declared grid, by close day, ranked by the date a cell could be proven

Fable improvement run, 2027-01-01 06:45Z. Role: Head of Engineering (scripts, tests, role files; no engine, fund,
strategy, data or locked value).

## Goal, and why (audit evidence)
- 13 days in: AUM $1,000,263 (+$263), 5 Rookie bots, 0.07% of AUM at work, one lead (the natgas last-hour shoulder).
  The last 22 bell jobs: 0 failed; the last seven quant shifts built no bot and end "nothing built", "no lead"
  (P1 12-31 22Z, P7 22Z and 01-01 05Z, P6 23Z, P4 00Z, P8 02Z, P3 04Z). The engine is clean (tick 576, 0 errors), CI
  is green (every finished run of the last 25), nothing closes until Mon 01-04 04:59Z, the backfill ends about 15Z.
- The fund has a tool for ONE cell somebody thought of (`cell.py`, 20 s, `--tried` typed by hand) and a scan by EVENT
  in five coarse horizons with a 0-10c band (`calibration.py`: its 0-2 h bucket hides that the shoulder lives at one
  hour and is gone at two). Nothing runs the fine, close-day grid whole, so: (a) how many cells were tried is
  whatever a quant remembers; (b) nobody pools a cell across ladders by close day, and three desks each registered a
  PART of one effect (HO-P1-001 Brent, HO-P4-001 AAA and diesel, HO-P6-001 gold and silver: the same NO 10-25c
  0.5-1.5 h cell), each UNLIKELY TO PASS alone (20, 48 and 7 in 100); (c) P7's finding that a 2c favourite needs 229
  close days is a note, not a column, so a desk cannot see which cell is a job of weeks and which of years.
- Nine of the ten backlog items are measurement or process. The owner asked for edges. The cheapest edge-finding
  step left is to read the data the fund already has, whole, once, with the arithmetic it already trusts.

## Exact behaviour
`python3 scripts/leads.py [--top 20] [--data DIR] [--out research/leads] [--no-write]`
1. One pass over `engine.panel.history_frames(data)` with `panel.outcomes(data)` (the DEFAULT readers: in sample
   only; never a `holdout` argument) through `cell.collect`, for every series of `config history.series`.
2. Grid fixed in code: WINDOWS 1, 2, 3, 6, 12, 24, 48 h before the settle instant (centre +/- 0.5 h, as cell.py's
   horizon table) x BANDS 2-10, 10-25, 25-50, 50-75, 75-90, 90-98c (YES mid) x sides NO, YES x pools: each series
   alone, DAILY, WEEKLY, MONTHLY (cadence = the median gap between ALL of a series' settled close days, from
   `panel.history_markets`; inferred from quoted days if absent), ALL. Spread at most 5c.
3. A cell is `cell.events_of` + `cell.pooled`: by close day, net of the taker fee on a 100 lot, held to settlement.
   Counted when it has 20+ close days; `m` = cells counted; the scan's bar = one-sided normal value for 0.05 / m.
4. Reading, fixed in code, from `cell.verdict`: SURVIVES THE SCAN (holds and t >= the scan's bar), LEAD UNDER THE
   SCAN'S BAR (holds, under it), UNPROVEN (no losing day), ONE HALF ONLY, NOT TOLD APART FROM LUCK, LOSES, MEASURED
   NULL (loses on 40+ close days).
5. For every positive cell: `need` = max(20, ceil(n x (board bar / t)^2)) close days at the in-sample mean,
   `need_half` at half the mean (the board's bar from `forward.bar(cfg)`, 3.12), the cell's close days a week over
   the pool's quoted span, and so `by` / `by_half`: the dates the board could read it. Sorted by reading, then date.
6. A group cell that SURVIVES or is a LEAD also gets its weakest leave-one-out reading (`without`).
7. Output `research/leads/latest.md` (the two tables with desk owners from `universe.series_by_pod`, the exact next
   `cell.py` command per row with `--tried m`, the DAILY / WEEKLY / MONTHLY grids printed whole, the places where
   BOTH sides are a measured null, the pools) and `latest.json` (actionable cells in full, the rest one short row).
8. `ops/dispatch.py`: `read_evidence` carries the table; `desk_lead_lines(pod, ev)` prints at most three rows on the
   desk's own series (SURVIVES or LEAD, table order) under every desk job as LEADS, each naming the vault and board
   records already on that series. Never raises; no table, no lines; the queue itself is unchanged.
9. Role files: RESEARCH.md step 1c (run it daily, group rows are the Head of Research's), QUANT.md (no idea of your
   own: take the first row on your series with no file on the board), _COMMON.md (what it is, the first table).

## Contracts to respect
- Read-only on data/, through engine.panel's default readers; `validate.py --strict` must stay green (the vault's
  bypass scan must not see `holdout=`, `set_holdout` or `panel/history` in the new file).
- No change to cell.py, calibration.py, the vault's or the board's rules, bars, budgets or boundary.
- The table is a proposal. Its own text says so, and it prints how many cells were looked at on every page.

## Plan
1. `scripts/leads.py` reusing `cell.collect / events_of / pooled / verdict / day_of / binary`.
2. `tests/test_leads.py`: cadence, need, scan bar, one series cell with the hand arithmetic, the null and the
   both-sides pair, the 20-day floor, group + leave-one-out, declared cadence, every reading, the markdown's command,
   main with spied readers (no argument beyond `data`), the source never names a hold-out mode.
3. Dispatcher lines + tests; role files; first table committed; the first two rows drilled with `cell.py`.

## Edge cases
- A thinly quoted weekly looks monthly from its quoted days: cadence comes from every settled market.
- Overlapping pools and neighbouring windows are correlated: Bonferroni over m is conservative, and said so.
- A short-tail book (wins 2 to 13c, loses 87 to 98c): t is flattered; the page says read `losing days` first, and a
  cell with no losing day is UNPROVEN, never a lead.
- KXWTI settles 4 h before its stated close: `cell.collect` already counts to the settle instant.
- No cell counted (an empty or young data directory): the page prints "None" and m = 0; the bar is the 0.05 value.

## Acceptance
- The natgas cell is reproduced to the cent: KXNATGASD NO 10-25c 1h = +10.85c, t 4.98, 2 losing of 49 close days.
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- The table runs in under 30 s and `python3 ops/dispatch.py status` prints the same queue as before.
- A desk job's printout shows LEADS rows for a desk that has them and nothing for one that has none.
