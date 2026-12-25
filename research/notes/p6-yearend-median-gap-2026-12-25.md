# P6: Dec-31 gold ladders, model-free median vs perp ref and MON vs DIRY (measurement note, 2026-12-25)

Desk P6, quant, bell B (claim quant:P6:2026122510). Measurement only: no bot built, nothing under `data/`, `engine/`, `fund/`, `scripts/`, `tests/` touched, no Kalshi connector call. Answers the trader's standing request (12-24/12-25) to price the year-end rungs off the perp with a ladder-fitted vol: the result below says what the ladder-fitted route can and cannot be.

Script: `research/notes/code/p6_yearend_median_gap.py` (`python3 -I ...`, stdlib only, deterministic, reads `data/snaps/*/*.json.gz`). **Blind replica** (a subagent that had not seen the script or any note) reproduced every table below to the cent: live d_MON 5.89 / d_DIRY 18.44 / gap 13.64, HOL and closure rows, per-day rows.

## Definition (fixed before reading any outcome)
Rungs of an event: `greater` strikes with yb and ya both quoted, ya-yb <= 0.10, mid in [0.02, 0.98]. Median = strike where mid crosses 0.5 (linear interpolation between the first adjacent pair mid_i >= 0.5 > mid_{i+1}). No vol, no centre, no fit: only the rungs. KXGOLDMON-26DEC3117 and KXGOLDDIRY-26DEC31H1700 settle on the same print (Dec 31 2026 5 PM EST, one-minute close; rules in `data/meta/rules.json`). Spot = perp ref / cs.

## Result (dollars; 256 frames 12-19 23:36Z to 12-25 10:06Z; live = outside weekend closure and the 12-24 18:30Z..12-25 22:00Z holiday gap)
| live, 178 frames | n | median | p10 | p90 | share > 0 |
|---|---|---|---|---|---|
| MON median - spot | 175 | +5.9 | +0.1 | +15.0 | 0.91 |
| DIRY median - spot | 178 | +18.4 | +4.0 | +37.3 | 0.90 |
| DIRY median - MON median | 175 | +13.6 | -3.8 | +25.1 | 0.87 |

Per UTC day (live), DIRY-MON gap: 12-21 +22.3, 12-22 +9.8, 12-23 +6.3, 12-24 +14.6 (MON-spot +9.8, +6.5, +4.9, +3.2). Holiday-gap frames: gap +10.2 (0.97 positive); weekend-closure frames: +25.3 (all positive). The zero-drift lognormal median sits only about $1.5-2.5 under spot at this tenor, so it does not explain either number. Interpolation matters little: PCHIP instead of linear moves the DIRY median by +$0.3 (replica). 41 of 178 live frames are non-monotone in at least one ladder (MON 32, DIRY 9): MON is thin, and three 12-24 morning frames have no MON median.

## What it means
1. **The two ladders on one print disagree by about $14 at the median** (a 14c move at the money, roughly 7 x the taker fee at p = 0.5 of 1.75c), and the sign is stable (87% of live frames, 100% of closed-market frames). The gap was $22 on 12-21 and $6 on 12-23: it is not constant, and it is not shrinking monotonically (12-24 +14.6).
2. **MON's median is within about $6 of the perp, DIRY's is $18 above it.** The earlier "+$18 year-end offset" in `p6-multiday-ladders-2026-12-25.md` is therefore a DIRY property, not a gold-ladder-wide one. DIRY has the retail lottery strikes (T4000-T4200: 107k, 27k, 20k contracts traded at 1-3c, OI 30k on T4000), MON does not: the likeliest mechanism is bullish retail demand for the upside wing on the product people can find, but that is a guess, not measured.
3. **There is no static arbitrage in it**: MON and DIRY strikes interleave ($40.99-spaced MON, $100 DIRY) and the earlier arb scan already found crossings only of 0.1-2.5c on 1-60 contracts. The gap is a statistical relative-value claim (sell DIRY's upside, buy MON's) that needs the settle to be tested, and it has **one event** (12-31 22:00Z). That is a single Bernoulli per rung; it proves nothing either way, whichever side wins. A bot built on this today would be the P7-01 pattern (one close, all rungs nested).
4. **Pricing the year-end rungs off the perp with a ladder-fitted vol** (the trader's request) would mostly price DIRY's upside wing high because the fit would absorb the $18 centre: it would then see no edge, or see it only against MON. The model-free reading says the vol/centre fit is the wrong object here; the median gap is the measurable quantity.

## Pre-registered scoring for the 12-31 22:00Z settle (before the outcome exists)
When `data/meta/settle_values.json` carries the KXGOLDDIRY-26DEC31H1700 print S (same print for MON): record (a) sign of S - median_MON and S - median_DIRY at the frozen horizons (frames nearest to 120, 72, 24 and 6 trading hours to close), (b) whether S falls below DIRY's median (a DIRY-rich confirmation). One event: record, do not conclude. The idea is only promoted to a seat candidate after at least 3 independent monthly/year-end closes show a same-sign DIRY-over-MON gap AND the settled outcomes lean MON's way (the January monthly ladders open about 12-31, per ops/requests/P6-metals-recorder.md).

## Not done / limits
Held to the frame data: no fills, so no capacity measurement of the DIRY rungs at size; MON rung sizes are 5-220 lots and often one-sided. The frame class "HOL" is only partly observed (data ends 12-25 10:06Z). Nothing here is a trade recommendation.
