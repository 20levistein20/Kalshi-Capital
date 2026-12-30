---
id: MAKER-822
title: P8-05 mandate fix (m4) - the fast-clock flat-perp maker stops quoting KXCOPPERD, a P7 series; compliance, NOT an edge claim
family: maker
desk: P8
mandate: P8
author: Quant P8 developer, 2026-12-29 (bell C)
status: seated
claimed_by: null
created: 2026-12-29
---

**Read this first.** This is a mutant (`strategies/p8_flow/p8_fastclock_flat_maker_m4.py`) of the PARENT P8-05 (`p8_fastclock_flat_maker.py`, idea MAKER-811), not of m1-m3, with ONE change. It exists to put the bot inside its desk's mandate. No edge is claimed, none is added, and nothing is seated by this file: the PM decides.

## Hypothesis
Mandate compliance, nothing else. `config/fund.json` `universe.series_by_pod` gives KXCOPPERD to P7, not P8 (P8: KXAAAGASW, KXAAAGASD, KXDIESELW, KXDIESELD, KXGOLDD, KXWTI, KXBRENTD, KXNATGASD, KXSILVERD, KXAAAGASM, KXDIESELMON). P8-05's `PARAMS["series"]` contains KXCOPPERD, so the strategy code itself makes the bot quote a series outside P8's mandate (LESSONS P6-05: a bot's series must sit inside its desk's mandate). m4 skips it. The prediction for everything else is the parent's, unchanged, and the parent's prediction was null (MAKER-811 expected a bid-marked markout at or below zero).

## Mechanism (why an edge might exist, who is on the other side)
Not a new claim. The mechanism is the parent's (MAKER-811, copied, not strengthened): a retail taker who crosses a 3-4 tick spread on a far-dated daily rung while the perp is flat or shut pays for convenience, not information; the bot keeps a half-spread at best. The desk's own measurements say makers on these ladders are adversely selected (`research/notes/p8-maker-family-fine-replay-2026-12-29.md`, `p8-ladder-printmarkout-2026-12-29-rerun.md`; Brent -2.20c, gold -0.62c, natgas -3.54c, silver -0.20c at 10 minutes on one close day each). The fix does not touch any of it.

## The change (the only one)
Inside the EVOLVE-BLOCK: a class-level `MANDATE = ("KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXNATGASD")` (the five of the parent's six series that are in P8's list) and, at the top of the loop `for ser, perp in p.series.items():`, `if ser not in self.MANDATE: continue`. PARAMS, THESIS, BANDS, CADENCE, the kill line, rung selection, sizes, the flat/reopen logic are byte-identical to the parent. The docstring has one added sentence naming the change and the reason. The EVOLVE-BLOCK route was accepted by the gate on the first run (SHIP, `--parent P8-05`); the alternative (copper removed from PARAMS `series`) was not tried, because PARAMS sits outside the block and the first route was accepted.

## Markets and data
- Series quoted: KXGOLDD, KXWTI, KXBRENTD, KXSILVERD, KXNATGASD with their perps (KXGOLDPERP, KXWTIFUTURE, KXBRENTFUTURE, KXSILVERPERP, KXHHGASFUTURE). KXCOPPERD is no longer quoted.
- Data: as the parent (2-minute perp tape, ladder books, `ctx.positions`). Clock: fast (2 min), as the parent.

## Expected edge net of fees and spread, and capacity
None claimed. Maker fee is 0 on these series, so any positive number is half-spread. Capacity is the parent's minus copper: 10 lots a side per rung, `ladder_cap` 50 per series, at most 24 wanted quotes (the copper ladder no longer takes any of that budget, which is the one indirect effect: it can only free budget for the series after it in the dict, KXNATGASD).

## Variants tried
1. Only the one change above, tried once. No `--params` variant was run. No outcome was read to choose it: the change follows from the mandate list.

## Kill condition (pre-declared; inherited from the parent verbatim, nothing added)
Wrong if, after 100 maker fills or by 2027-01-14, the bid-marked markout of its fills is below +0.3c per contract or its cluster-bootstrap lower bound is below -1.0c, or if fewer than 30 fills arrive, or if the freeze reopen costs more than the half-spread earned in the freeze. (MAKER-811's PM later replaced the metric with the next-frame mid markout; whichever line P8-05 is held to governs m4 too.) A mandate retire of the parent is recorded "out of mandate", not as a result on the idea.

## Risks and failure modes
- Without copper the bot has fewer chances to fill: it may reach fewer than 30 fills by 2027-01-14 (the parent's kill line includes that).
- m4 quotes the same rungs as P8-05, so if both are seated the broker serves the older equal order first and m4 only gets leftovers (the MAKER-821 tie-break finding); it is a replacement for P8-05's copper line, not a second independent book.
- Same stale-quote and reopen risks as MAKER-811; nested rungs are one bet (LESSONS P8-01).
- The gate and the replays cannot say whether it earns: the replay has 4 fills on one WTI close day.

## Sources
- `config/fund.json` `universe.series_by_pod` (P7 holds KXCOPPERD; P8's list above) and `pods/P8/desk/2026-12-29.md` (the trader's finding and request to exclude it).
- `LESSONS.md` P6-05 (mandate drift rule).
- `research/ideas/MAKER-811.md`, `strategies/p8_flow/p8_fastclock_flat_maker.py` (the parent, read in full) and `p8_fastclock_flat_maker_m3.py` (read only for how a mutant is labelled).
- `research/notes/p8-copper-mandate-m4-2026-12-29.md` (gate, tests and replays of this file).
