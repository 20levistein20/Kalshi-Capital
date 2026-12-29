# Who trades the AAA / diesel ladders? Scorekit and first counts (Quant P4, 2026-12-29)

A record, not a gate. No bot, no edge claimed. Script `.py` (`--start/--end`), output `.out.txt` (pinned `--end 2026-12-29T23:45:00Z`; rerun identical).

## Pre-registered (definitions in the script docstring, written before any markout was computed)
- Interval = one `pv` row; contracts = vol - pv vol; side from `last` against the pv book (at/above ask BUY, at/below bid SELL, inside UNKNOWN).
- (a) Does the aggressor's side predict the next mid (signed markout vs pv mid, +1/+5/+15 ticks)? (b) Is the average trade a taker at a spread the maker earns (aggressor net of fee; a quote one tick inside the pv book at +5 ticks, before and after fee)? (c) Concentration.
- Unit = completed close day. An average prints only with >= 20 completed close days and >= 100 intervals in the cell; otherwise counts only.

## Counts (4.64 h: 12-29 19:05Z to 23:44Z, 148 ticks)
- Core series (KXAAAGASD/W/M/MAX/MIN/MINM, KXDIESELD/W/MON): **440 intervals, 148,100 contracts, 50 markets, 9 events, 9 (series, close day) units, 3 close dates, 0 completed close days.** Another 745 intervals are state and other series. None dropped; no tick hit the cap.
- Side: 233 BUY, 188 SELL, 19 UNKNOWN (4%). The median trade sits one half-spread from the pv mid; 215 of 378 two-sided pv books were one tick wide.
- Successors: +1 tick 155 of 440, +5 ticks 279, +15 ticks 321.
- Passive quote one tick inside: room in 163 intervals; hypothetical fills 65 bid, 91 ask, 5 ambiguous; 130 have a +5 mid, in 6 events.
- (c) Top market 18% of core contracts, top 5 markets 55% (effective 11.7 markets). The 12-30 KXAAAGASD event alone is 50%, five events 94% (effective 3.3). Median 47 contracts an interval, p90 1,006, p99 4,107.

## Result
**Too thin: no markout average is printed.** (a) and (b) are untested, with 0 completed close days against the 20 required. Only (c) is answered: flow is lumpy. At the structural pace (one daily close per calendar day, first on 12-30 04:59Z) the 20th completed close day is **2027-01-18**; the observed pace is undefined until a close completes.

## Caveats
- One evening; no event has closed.
- Side comes from the last print only; an interval can hold several prices.
- `pv` rows exist only outside a market's last 3 h; last-3 h flow is not here.
- The passive fill rule assumes the whole step fills: an upper bound. KXAAAGASM charges a maker fee, the other core series none.
- `--smoke` (`.smoke.out.txt`) checked the code path with gates off; its numbers are NOT a result.
