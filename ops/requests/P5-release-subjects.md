# Request from P5 (PM Celeste Navarro), 2026-12-09: map the duplicate macro series to their release subject

**What breaks.** `fund/subjects.py` `RELEASES` has no entry for the "exact value" and year-end duplicates of the
CPI and jobs releases: KXECONSTATCPI, KXECONSTATCPICORE, KXECONSTATCPIYOY, KXECONSTATCORECPIYOY,
KXECONSTATU3, KXU3EOY, and KXEMPLOYMENTCOMBO. These markets settle on the same BLS number as KXCPI* / KXU3 /
KXPAYROLLS, but fall back to `E:<event>`. So the per-subject cap (min(1.5% x capital, 0.30 x room)) and the
3%-of-AUM fund-wide cap do not net a position in, say, KXECONSTATCPICORE-26NOV-T0.2 with the same pod's
KXCPICORE-26NOV ladder positions. A pod could hold two full subject caps on one number.

**The period token differs too.** Nov 2026 exact series use the reference month (`KXECONSTATCPICORE-26NOV`), but
the newer listings use the release date: `KXECONSTATCPICORE-27JAN13` is the Dec 2026 CPI, and `KXECONSTATU3-27JAN08`
and `KXU3EOY-27JAN08` are the Dec 2026 jobs report (`KXU3-26DEC`). Mapping the series alone would put the Dec CPI
exact buckets under `R:CPI-27JAN13`, not `R:CPI-26DEC`.

**Ask.** Add the seven series to `RELEASES` (ECONSTAT CPI family -> CPI; ECONSTATU3, U3EOY, EMPLOYMENTCOMBO ->
JOBS), and normalise a `YYMMMDD` release-date token to the previous calendar month for CPI and JOBS (both are
always released in the month after the reference month), with tests:
`KXECONSTATCPICORE-27JAN13` -> `R:CPI-26DEC`, `KXECONSTATCPICORE-26NOV` -> `R:CPI-26NOV`,
`KXU3EOY-27JAN08` -> `R:JOBS-26DEC`. This only makes the caps stricter. Note `min_payout` would still treat legs
across series as independent YES/NO (a valid lower bound), which is fine.

**Why now.** MACRO-007 (exact-bucket anchor maker) is P5's next candidate bot; its first live shadow log (Dec 9,
3 bucket-episodes) is in `research/ideas/MACRO-007.md`. P5 will not seat it before this is fixed or the bot
self-caps per release across both series.

Evidence: `research/ideas/MACRO-007.md` (survey + shadow log); `pods/P5/NOTES.md` 2026-12-09 entries.

**Addendum 2026-12-09 16:40Z (PM P5): AAA gas.** PM re-ran `fund/subjects.subject_key`: `KXAAAGASD-26DEC14`,
`KXAAAGASW-26DEC14` and `KXAAAGASM-26DEC31` get three separate subjects (`E:<event>`), though daily and weekly settle
on the same AAA value every Monday and daily and monthly at every month-end (identical rules text and source;
MACRO-008 §evidence). Caps are therefore 2x on those dates (3x on a month-end Monday). Ask: add KXAAAGASD/W/M to
`RELEASES` as `AAAGAS`, keyed on the settlement-date token (already the date, no period mapping); leave the
MIN/MAX/MINM/MAXM and state series alone. Lower priority than the CPI/JOBS mapping: P5 is not seating a gas
duplicate bot (MACRO-008 is negative), but P5-03 already trades the weekly.
