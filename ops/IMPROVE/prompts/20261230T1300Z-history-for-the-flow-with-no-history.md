# Kalshi's own history for the third of the flow that has none (Fable improvement, 2026-12-30 13:00Z)

Role: Head of Engineering. Paper only. Public reads only. No strategy, no seat, no locked value, nothing in `data/`.

## Goal and why (audit evidence)

`engine/history.py` files Kalshi's own settled markets, settlement prints and hourly candles for the 120 days before
the engine's first frame, for the series in `config history.series` (38 names: the daily and weekly price ladders, the
monthly high/low and max/min, the AAA monthly). Every tool the desks use on more than a few closes reads it
(`calibration.py --history`, `cell.py`, `backtest.py --mode history`, `panel.prints`).

Measured on the 12:36Z frame of 2026-12-30 (2,504 markets, 951,767 contracts in 24 h):

- The series that are NOT in `history.series` traded **32.5% of the venue's commodity contracts** in the last 24 h;
  the 17 added here are 22.6%, so the share of the flow with history goes from 67.5% to 90.1%. The biggest: KXHORMUZWEEKLY 107,023 (11.2% alone; with PEAK, MAX, NORM, ZERO the Hormuz family is 15.6%), KXGOLDMON
  43,105, KXDIESELMON 31,987, KXGOLDDIRY 26,273, KXEIACRUDEW 9,074.
- Settlement prints on file for them: KXHORMUZWEEKLY 2, KXHORMUZPEAK 2, KXEIACRUDEW 1, every month-end ladder 0
  (they first settle tomorrow, 12-31), KXOILRIGS 0, KXSPRLVL 0.
- What that costs in shifts: P7's note of 12-29 (`research/notes/p7-hormuz-census-freeze-2026-12-29.md`) finds that
  the four Hormuz series trade 1.64 M contracts against 0.08 M in all copper, where the desk's dozen nulls sit, and
  then reads the weekly ladder's centre on "n_eff = 2 events; the sign would need roughly ten more weeks".
  CROSSTENOR-617 (the WEEKLY / PEAK clustering) has "6 finalised weeks, 1 with both ladders recorded" from hand-typed
  connector results. P7's EIA, SPR and rig-count scorekits are date-gated one print a week. Every month-end ladder
  goes into its first settlement tomorrow with no earlier month to compare.
- The venue still serves these: the same listing and candle routes the module already uses; the module already
  re-opens a finished state for a new name (Engineering, 12-27, tested).

Two things this run looked at first and rules out (so nobody builds them):

- **A forecast of the AAA print does not beat the weekly ladder's centre.** 45% of the venue's commodity volume is
  KXAAAGASW + KXAAAGASM, and the daily AAA print is strongly autocorrelated (daily changes: lag-1 0.73 gasoline, 0.81
  diesel; 130 prints). Out of sample that momentum cuts a random walk's error by 30 to 40%, and it still loses to the
  ladder at every horizon from 2 to 7 days: gasoline 2 days out, ladder centre rmse 0.32c against 1.23c (AR closer in
  2 of 13 weeks); 4 days out 1.21c against 2.90c (1 of 13); diesel the same shape. The slope of (print - centre) on
  (AR - centre) is about 0: the momentum is in the price. `research/notes/code/fable_fuel_centre_vs_momentum.py`.
- **The IMF PortWatch daily series (the number the Hormuz ladders settle on) cannot be a feed.** Its ArcGIS item
  points to the IMF terms as its licence, and those say "The IMF prohibits bulk download of information by automated
  technology without explicit permission" and ask for permission for commercial reuse. No engine fetch is added. The
  log carries this for the owner.

## Exact behaviour

1. `config/fund.json` `history.series` gains 17 names, every one already in `universe.series_by_pod` (the existing
   test requires it): KXHORMUZWEEKLY, KXHORMUZPEAK, KXMAXSHIPSHORMUZ, KXEIACRUDEW, KXSPRLVL, KXOILRIGS, KXGOLDMON,
   KXSILVERMON, KXCOPPERMON, KXBRENTMON, KXNATGASMON, KXTTFMON, KXTTFD, KXTTFW, KXDIESELMON, KXUSGASCPI, KXEIAGASINVM.
   The `_doc` says why and when.
2. Not added, with the reason in the `_doc`: KXHORMUZMAX, KXHORMUZNORM, KXHORMUZZERO (in no desk's list: a mandate
   question for the CIO); the yearly ladders (no settled event inside 120 days); the hourly and 15-minute platinum and
   palladium markets (an hourly candle of an hourly market is one quote).
3. No code change in `engine/`: `step` already treats a name with no finished pass as not done, pages only that name,
   queues its traded markets for candles and files them (at most 24 GETs and 15 s on a fast tick).

## Contracts to respect

- `tests/test_history.py::test_every_configured_history_series_is_a_series_of_the_universe` (no typo, no duplicate).
- History is filed once per id and never rewritten; a candle that does not parse halts the filing.
- Nothing may cost a tick (the runner wraps `step`).

## Plan

1. Add the names and the `_doc` sentence (string edit, so the file's layout is kept).
2. Tests: a count ladder of a venue category that is not "Commodities" (Hormuz is "Politics"), integer print, four
   rungs: filed with result, print, strike and candles, and `panel.prints` / `outcomes` / `history_frames` read it;
   the config holds the 17 names and still holds the price ladders.
3. `roles/_COMMON.md`: one paragraph saying what is new and how to read it; `DATA_SOURCES.md`: PortWatch under "not
   used" with the terms sentence.
4. A note with the two measurements above and their scripts and outputs.

## Edge cases

- A series the venue lists nothing for in the window (TTF daily may be younger than the window): the pass ends
  `done` with 0 markets.
- Monthly ladders are open a month; candles are kept for the last 192 h before the close (`panel.HIST_SPAN_H`), as
  for every other series.
- A "which day" market (KXHORMUZMAX) has no strike and a non-numeric print: left out with its family's two other
  unowned series.
- Load: about 850 more markets to candle (17 weeks x about 17 rungs, 6 Hormuz weeks x 26, 4 month-ends x about 90):
  under two hours of fast ticks at the configured budget.

## Acceptance

- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- After the push (not checkable from a session: the shell cannot reach the venue): `health.json` `stats.history`
  shows `series` 55 and `todo` falling to 0, `done` 1 again, `halt` absent; `python3 scripts/status.py` shows more
  settled markets and events than 28,208 / 810; `panel.prints` holds about 8 KXHORMUZWEEKLY events, about 18
  KXEIACRUDEW events and 4 month-ends of each monthly ladder. The next run checks this and reports the counts.
