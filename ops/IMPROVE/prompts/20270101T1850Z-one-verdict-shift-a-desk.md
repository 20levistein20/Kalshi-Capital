# One verdict shift a desk: the fund's first out-of-sample result reaches the desks that can seat it, once, with both samples

Fable improvement run, 2027-01-01 18:45Z. Kind: the dispatcher (the last dispatcher change was 12-31 19Z; the runs
between were a CI repair, two measurement tools and a strategy). Role: Head of Engineering. Changes `ops/dispatch.py`,
`tests/test_dispatch.py`, three role files and this log. No engine, fund, scripts, strategy, data or locked value.

## Goal, and why (audit evidence, 18:45Z)
- The looks were made at 15:53Z to 15:57Z (Head of Research, bell C). **HO-FUND-005 is CONFIRMED out of sample: +8.25c
  a close day, t 5.61 on 124 hold-out close days, 18 losing, worst -85.9c** (in sample +6.93c, t 3.44, 88 days). It is
  the first result of this fund that held on data nobody had read. HO-FUND-003 is CONFIRMED too (+2.03c, t 7.72, 146
  days). 001 and 002 NOT CONFIRMED, 004 and HO-P6-002 REJECTED. 6 of 40 looks spent.
- Three hours later nothing is seated and no PM has been asked. `python3 ops/dispatch.py status` shows **15 `verdict`
  jobs at priority 1, one per desk per look** (seven desks x HO-FUND-003, seven x HO-FUND-005, P3 x HO-FUND-004), in ID
  order. At one bell session an hour that is 15 hours in which no quant or trader shift runs, and the two jobs that
  can put the result to work (P6, whose gold and silver carry the hold-out; P8, which holds the gated pooled file
  FW-FUND-001) are 13th and 15th. P3 is asked about HO-FUND-005 for KXTTFD, which has no rung in the look.
- The registration's own CONFIRMED line says "the CIO says which desk runs the pooled file if one is wanted". No CIO
  job exists: the pool's series are held by desks, so `_owners` never returns the CIO. Without it P6's file (gold,
  silver: FW-P6-001), P4's seated P4-07 (AAA), P1's Brent file, P8's diesel file and P8's pooled file (all six) can
  be seated on the same books, and two seats on one book split one displayed size and measure the broker's tie-break
  (LESSONS Batch 12 rule 3; P8-06 filled 0 of 6).
- **The per-series rows of the look disagree with the sample, and the note the PMs will read sizes on one of them.**
  Hold-out: KXGOLDD +13.97c, 0 YES in 37 rungs; KXSILVERD +13.92c, 0 in 52. In sample (`scripts/cell.py`, this run,
  the same cell on the two alone): +6.17c, t 1.46 on 41 close days, gold 3 YES of 29 (+4.26c, t 0.76), silver 2 of 28
  (+7.34c, t 1.48); the weakest series of the sample are the strongest of the hold-out, and AAA, diesel and Brent the
  other way round. `research/notes/holdout-fund-looks-2027-01-01.md` says "Gold and silver (P6) are where the
  hold-out edge is; P4 and P1 should expect a third of it". Neither sample supports a per-series ranking: the pool
  is what was registered and what held. A PM who sizes gold on "+14c, never lost" is sizing on a row nobody
  registered, against 5 YES in 57 events (-85c each) in the newer months.
- Checked this run, so that the confirmation is not an artefact: every one of the 37 gold rungs of the look is an
  hourly candle with volume in that hour (median lifetime volume 14,122 contracts), quoted 1.0 h before a 21:00Z
  close, with its strike 0.07% to 0.87% ABOVE the print. Real quotes on a traded ladder, not a stale book.
  Mechanism worth a quant's shift (perp candles, 81 weekdays): the hour before a 17:00 ET close moves 0.64x the
  average hour on gold, 0.71x on silver, 0.40x on copper; a rung priced one average-hour sigma out (16c) is 1.56
  sigma out in that hour (about 6c). The sample's YES rate on gold and silver is 8.8%.

## Exact behaviour
1. `evidence_jobs` keeps making one unit per (desk, ID, class), with two new fields: `rank` (float) and the desk's
   own rows in `why`.
   - A FUND look routed by series goes only to a desk whose own series have at least one event in the look's
     per-series table (`research/holdout/results/<ID>.md`, the table under "## Per series"). No table (a
     `backtest` look, an unreadable file): the old rule (every holder). No live holder with events: the CIO, as now.
   - `why` gains, for that desk: its own series' rows out of sample (net, t, losing of events) and, when the lead
     table holds the same cell (same side, band, window) in sample, that row beside it; then the fixed sentence that
     a per-series row of a pooled look was not registered and that size follows the pool and the weaker sample.
   - `rank`: a desk's own look or own file 1000; a board row 500; a FUND look by series the largest t of the desk's
     own series in the look (0 without a table).
   - A CONFIRMED FUND look routed by series to two or more desks adds ONE unit for the CIO (pod None, same key): name
     the one desk per series, say whether a pooled file is seated, list the open board rows on the pool's series.
2. `plan` groups the `verdict` units: ONE job per desk (and one for the CIO) holding every unit of that desk that no
   finished or claimed job covers. Key = the unit keys joined with "+", so a job of one unit has exactly the old id
   (`verdict:P3:HO-FUND-004:REJECTED`), and every id already in `ops/sessions.jsonl` keeps its meaning. A finished
   grouped id covers each of its units for good; a unit that arrives later is a new job holding only what is new.
   Order: the CIO's first, then desks by the largest rank of their units, then by id. Looks stay ahead of verdicts.
3. Role text (`roles/PM.md`, `roles/CIO.md`, `roles/_COMMON.md`): one verdict shift a desk; the rows; the CIO's part.

## Contracts to respect
- `plan` and `evidence_jobs` stay pure; `read_evidence` never raises (a missing or broken results file is `{}`).
- "A finished id is never offered again" holds unit by unit.
- No verdict is dropped: a unit leaves the queue only by a done job that names it (or its desk is not live).
- The dispatcher makes no trading decision and seats nothing.

## Plan
1. `read_evidence`: parse the per-series table of each looked ID into `ev["results"][id] = {series: {events, net, t, lost}}`.
2. `evidence_jobs`: the holder filter, `rank`, the rows, the CIO unit.
3. `verdict_units(ids)` and `group_verdicts(jobs, handled)`, called from `plan` with the done ids and live claims.
4. Tests: grouping and ids, handled units (old single ids and grouped ids), a late unit, the order, the holder filter,
   the CIO unit, the parser on the repo's own results files, the repo's own queue (15 -> 8).
5. Role files; `pytest`, `validate.py --strict`, `drill.py`; `dispatch.py status --no-push` on the live repo.

## Edge cases
- A grouped job is claimed and a new verdict arrives: the claim's units are in hand, the new job holds only the new one.
- A claim that expires undone: its units come back (a live claim is the only claim that counts).
- A desk with a REJECTED unit only (P3, HO-FUND-004 on its own file): rank 1000, still one job.
- A results table whose t is "n/a" (two events): t None, ranked as 0, still printed.
- HO-FUND-003's cell (band 0-10, window 0-2 h) is not a cell of the lead grid: no in-sample row is printed, and the text says so.

## Acceptance
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` pass.
- On the repo as it is: 8 verdict jobs instead of 15 (the CIO, then P6 and P8, then P7, P3, P4, P1, P2 or as the
  ranks fall), no P3 unit for HO-FUND-005, every (desk, ID, class) of the old queue present in exactly one job except
  P3 x HO-FUND-005, and P6's job prints gold and silver out of sample AND in sample.
