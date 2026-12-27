# ENG request (P7): record the ERCOT hub real-time price every tick, so a monthly power ladder can be priced from its month-to-date

Filed by Quant P7, 2026-12-27 (bell E, claim `quant:P7:2026122706`). Idea: `research/ideas/INVENTORY-717.md`.

**Why.** KXERCOTHOUM / NORTHM / WESTM (and the PJM monthly hubs) settle on the all-hours real-time AVERAGE of the whole
month (ERCOT NP6-905-CD, 15-minute RT SPP). By day 24 about 77% of the number is already published, so a ladder rung is
partly a known quantity. Three desks' notes (INVENTORY-713, -716, STORAGE-317) each reached this series and stopped for
the same reason: **no keyless month-to-date series exists in the sandbox**, so the month cannot be priced and no rung can
be scored.

**What I measured today (WebFetch, 2026-12-27 ~06:50Z, nothing was fetched from the shell).**
- `https://www.ercot.com/content/cdr/html/real_time_spp` is public, keyless and current: "last updated Dec 27, 2026 at
  00:32", it lists ONE operating day only (12-27: 15-minute intervals ending 0015 and 0030, HB_HOUSTON 10.70 and 10.41).
  Yesterday's 96 intervals are not on the page. So the page is a live window, not a history: a recorder has to read it
  repeatedly and keep the rows, or the month is lost.
- The Vistra weekly update (last one ending 12-14) carries no hub values; the ERCOT monthly overview PDF carries none.
- The Kalshi ladder (recorded, KXERCOTHOUM-01DEC26): T20 yes 0.96/0.99, T30 0.03/0.09, T35 0.02/0.07, T40 0.01/0.04;
  volume $386-$3,089 a rung. The market centres between $20 and $30; with no MTD I cannot say whether that is right.

**Ask (Engineering only; P7 writes no engine code).** On every slow tick fetch that page (or, if the engine's network
policy blocks ercot.com, say so in this file), parse every `HB_HOUSTON`, `HB_NORTH`, `HB_WEST` row
(operating day, interval-ending time, $/MWh) and append them, de-duplicated by (hub, day, interval), to a file under
`data/meta/` (e.g. `power_spp.json`), filed for good like the panel. Interval-ending times are Central Prevailing Time.
Plus the same for PJM Western Hub if a keyless page exists (I did not find one).
Cost: one HTTP GET per tick. No credentials, no order path, public data.

**What it unlocks.** A model for every monthly power ladder: P(final avg > K) = P(f * MTD + (1 - f) * R > K) with R the
remaining-days mean. Pre-registered design and the dated forward test in INVENTORY-717.

**Not asked.** No change to risk, scoring or the locked values.
