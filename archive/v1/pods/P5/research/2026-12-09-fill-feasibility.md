# P5 maker fill feasibility (LESSONS rule: count prints in-universe and prints reaching the quote)

*2026-12-09, P5 researcher. Read-only on `data/`. Scripts (scratchpad, not committed): `p5_fill_count.py`, `p5_vol24.py`,
`p5_analog.py`, `p5_queue.py`.*

## Method
Resting orders were confirmed in `data/accounts/P5-0{1,5,7,8}.json` (key `orders`); all four accounts have `n_fills` 0.
Eligibility filters and kill lines come from each bot's code (`strategies/p5_macro/`) and card (`pods/P5/bots/`). Engine
maker model (`engine/broker.py` 316–380): a resting buy fills only from trade prints on the other side at or through
its limit; each print counts at `maker_print_fraction` 0.5; prints **at** the limit first use up `q_ahead`, which is the
size displayed at that price when the order was posted; prints **through** the limit fill directly. Data: all 32 snapshots
(`data/snaps/2026-12-02` 00:09–04:45, 10 snaps; `2026-12-09` 01:36–12:19, 22 snaps). A window is two consecutive snaps
≤45 min apart. A window has a print if lifetime `vol` rose. It reached the quote if `last` was at or through the bot's
limit (YES buy at L: last ≤ L; NO buy at L: last ≥ 1−L). Episode tapes (`data/episodes/2026-12-09`) carry real prints for
the combo and claims markets: 0 prints, which agrees with the snaps. On 12-09 lifetime `vol` was flat on all six markets,
so each drop in `vol24` dates trades to 24 h earlier. That extends the look-back to about 35 h. A series-level analog uses
the same rules on every market of the bot's series that passed its price and days filters.

**Two findings that apply to all four bots.** (1) No P5 maker filters on the absence of flow. There is no vol, vol24, oi
or "untraded" gate, so a first trade does not eject a market. The only flow rule is P5-01/08 `adverse()`: a print
*through* its level fades the cell for 1 h, after the fill. (2) P5-05 and P5-07 re-post each order one tick before it expires
(P5-05: about every 1.5 h, ttl 4; P5-07: about every 2.5 h, ttl 6 slow ticks). Each re-post resets `q_ahead` to the full
displayed size, so prints at the limit must clear 2 × queue within a single order life. Note also that `fund/referee.py:47`
counts a bot as idle only if it has **no resting orders**. A maker that keeps quoting with zero fills is never idle-retired.

## P5-01 / P5-08: CPI combo Frechet maker (same order: buy YES KXCPICOMBO-26NOV-0101B @0.13 ×30, q_ahead 0)
| item | value |
|---|---|
| Snaps / 30-min windows on 0101B (12-09) | 22 / 21 |
| Windows with a print · contracts | 0 · 0 (vol 1164.61 flat; episode tape 0 prints) |
| Windows reaching 0.13 | 0 |
| 35 h look-back (vol24) | 5 contracts, 12-08 12:19 to 12-09 01:36; book 0.09–0.10 / 0.17, last 0.14 |
| Analog: in-universe combo cells | 4 cells, 76 market-windows (38.8 cell-h): 1 print window (0103E, 110 lots, last 0.31), 0 reached a quote |
| Flow eligibility filter | none; `adverse()` fades for 1 h after a through-print |
| Quoting time left | Nov combo until 12-10 12:25 UTC (stop 60 min before close); Dec combo only from ~12-30 (max_days 14) |
| Kill floor | P5-01: ≥15 fills across the Dec-2026 and Jan-2027 releases (~15 quoting days). P5-08: mean(outcome−fill) ≥ 0 after Nov settles, or idle |

The two bots compete for the same prints: the fund-wide `print_left` takes 0.5 × n across both.

- **P5-01: UNKNOWN, leans CANNOT PASS.** It needs about 1 fill a day. The observed rate is 1 print (any side, any price) per
  38.8 cell-hours, or about 24 print windows over its ~15 quoting days at 2.5 cells. More than 60% of all prints would have
  to reach a quote set 3c outside the band, and 0 of 1 did.
- **P5-08: UNKNOWN.** The Nov combo gives it until 12-10 12:25 UTC for one NO-taker print of 2 or more lots at ≤0.13.
  0101B printed 0 times in 10.7 h and 5 contracts in the 24 h before that. If it gets no fill, it has no orders from
  12-10 to 12-30 and is idle-retired about 12-14/15 by `fund/referee.py:47`.

## P5-05: Jobs & GDP lower-tail seller (buy YES KXJOBLESSCLAIMS-26DEC10-175000 @0.95 ×26 q_ahead 50; -180000 @0.87 ×28 q_ahead 75)
| item | 175000 | 180000 |
|---|---|---|
| Snaps / windows (12-09) | 22 / 21 | 21 / 20 |
| Windows with a print · reaching the bid | 0 · 0 | 0 · 0 |
| 35 h look-back (vol24) | 50 lots 12-08 06:42–07:13, 20 lots 12-08 12:19–12-09 01:36; last 0.97 (above the 0.95 bid) | 0 (lifetime vol 3, oi 3) |
| Contracts at the limit needed per order life (2 × q_ahead, ~1.5 h) | 100 | 150 |

| Analog universe (DOWN strikes, NO ask 4–15c, 0.5–14 d; KXPAYROLLS/U3/JOBREVISIONS/GDP/JOBLESSCLAIMS) | value |
|---|---|
| Market-windows · market-hours · markets | 95 · 48.5 · 8 (3.2 in universe at a time) |
| Windows with a print · contracts | 3 · 273.6 (all KXU3-26NOV-T3.9, last 0.92 vs quote 0.91) |
| Windows reaching the quote | 0 → point estimate 0 fills/30 d; rule-of-3 95% upper bound 144 reaching windows/30 d, before the queue |
| Flow eligibility filter | none (price band, days, blackouts only). Quotes are cancelled 12 h before close (12-10 01:29 UTC) |
| Kill floor | its test needs ≥150 settled fills across ≥10 releases (z-score), or net P&L < −$300 |

- **P5-05: UNKNOWN, leans CANNOT PASS.** Nothing structural blocks it. But 0 of 3 in-universe print windows reached its bid.
  The 70 lots on 175000 printed at 0.97, above its 0.95 bid. Each re-post needs 100–150 lots of sellers at the limit.
  The point estimate is 0 fills a month against a 150-fill test, so the test may never arrive, and the idle rule cannot
  retire it while it rests.

## P5-07: Inflation upper-tail premium m1 (NO bids, ttl 6 slow ticks)
| order | q_ahead | contracts at limit per ~2.5 h life (2 × q) | windows (in-universe, 12-09) | prints · reached | 35 h look-back |
|---|---|---|---|---|---|
| KXCPI-26DEC-T0.2 NO @0.95 ×26 | 600.01 | 1,200 | 21 | 0 · 0 | 34 lots 12-08 07:43–08:14 (before the 36-d window opened 12-08 13:29), 7 lots 12-08 12:19–12-09 01:36; last 0.04 = YES bid (wrong side) |
| KXCPI-26DEC-T0.3 NO @0.96 ×26 | 2,455.01 | 4,910 | 21 | 0 · 0 | 10 lots 12-08 12:19–12-09 01:36; last 0.03 = YES bid (wrong side) |
| KXCPICOREYOY-26DEC-T3.1 NO @0.95 ×26 | 2 | 6 (or any YES print ≥0.06) | 15 | 0 · 0 | 0 lots since 12-08 04:39 |

Week before (lifetime vol 12-02 04:45 → 12-09): T0.2 +30,113 (YES mid 0.205 → 0.045, mostly YES selling), T0.3 +8,739,
T3.1 +9,022. On 12-02 these strikes were outside the 36-day window.

| Analog universe (gate ignored, so an upper bound: YES mid 3–15c, 0.5–36 d, 4 CPI ladders) | value |
|---|---|
| Market-windows · market-hours · markets | 237 · 121.0 · 13 |
| Windows with a print · contracts | 12 · 1,914.4 |
| Windows where last reached the touch | 7 |
| Same, after the queue (0.5 × window vol − displayed YES-ask size) | 0 of 7. Queues 1,545–39,384 vs 0.5 × vol 9–500 |
| Flow eligibility filter | none (mid band, centre gate, days, min_qty) |
| Kill floor | card: ≥1 fill by the 2027-01-13 settlement (else retire); thesis: 120 filled contracts over ≥4 subjects by 2027-03-31 |

- **P5-07: CAN PASS the kill line (feasible, not shown).** T3.1 has only 2 lots ahead. Over about 35 days, one YES buy of
  6 or more lots at 0.05, or any YES print at 0.06 or higher, fills it. T3.1 traded 9,022 lots the week before. T0.2 and
  T0.3 are effectively unfillable: they need 1,200 and 4,910 lots of YES buys within one 2.5 h life, and 0 of 7 analog
  touch windows cleared their queue. The thesis target of 120 contracts across 4 or more subjects is therefore unlikely
  unless shallow-queue strikes like T3.1 recur.

## Caveats
- 30-min snaps miss intra-window prints. `last` shows only the final print, so "reached" can be wrong in either direction.
  The sign of a print (taker side) comes only from the episode tape, which covered the combo and claims markets only.
- Coverage is thin: 15.5 h of windows (4.6 h on 12-02, 10.7 h on 12-09) plus a ~35 h vol24 look-back. The 6.8 days in
  between are unobserved. The rule-of-3 upper bound (144 windows / 30 d) reflects the sample size and does not measure flow.
- Release-eve flow (12-10 claims and CPI) is not in the sample and may be higher than what was observed.
- The analogs ignore P5-07's centre gate and P5-01/08's Frechet band, so their universes are upper bounds. Only 4 of the 16
  Nov combo cells had a book with room to improve.
- The engine's `q_ahead` only falls from prints, never from cancellations ahead, which is conservative. The real fill
  odds at the touch can be higher than the paper model's.
