# P5-01 M1 vs parent: replay on the recorded frames (evolve W52)

Author: quant analyst, desk P5. Paper only; read-only on `data/`; no edit to engine/fund/config/scripts/tests/strategies; no Kalshi account tool used.
Files (same prefix, `research/backtests/`): `p5-evolve-2026-W52-m1-replay.py` (drives both bots through `engine.runner.run_tick`),
`p5-evolve-2026-W52-m1-replay.out.json` (raw log), `p5-evolve-2026-W52-m1-analysis.py` (tables), `p5-evolve-2026-W52-m1-analysis.out.md` (every table below, unabridged).
Re-run: `PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-2026-W52-m1-replay.py && PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-2026-W52-m1-analysis.py`

## 0. Result in eight lines

1. `diff` parent vs M1 confirms one logic change: the vol line (`realized_vol(bars)` min 48 -> `realized_vol(perp_hist(pk,"mid","hourly",n=336,und=True))` min 100). Besides it: class name, NAME, PARAMS gain `n_hourly: 336`, `min_bars: 100`. Nothing else differs.
2. 54 frames (12-19 23:36 to 12-21 02:51 UTC, 27 h; the "47+" of the brief is now 54).
3. **Parent replay reproduces the live ledger exactly**: the 4 fills of 12-20 23:30:25 (qty, px, fee, fair, edge identical to `data/fills/2026-12-20.jsonl`; cash 4862.07, fees 3.03). So the harness is faithful.
4. **Parent**: vol exists in 7 of 54 frames (23:30 on). 1 frame has entries: 4 orders / 4 fills (all NO buys, edge 0.19-0.32 net 0.17-0.24, vol used 0.12-0.177). With max_open lifted 6 entries (+ gold HIGHM T3850 and T3900 NO). Marked at the bid at 02:51: -$28.35 on $134.90 cost (+ $3.03 fees).
5. **M1**: vol exists in 54 of 54 frames; 247 priced market-frames (18 distinct markets), **0 frames with edge >= 0.05, 0 orders, 0 fills**. Best gated net edge seen: **-0.023** (Brent HIGHM T92 YES, 01:50). 156 of 247 market-frames are worse than -0.10.
6. M1 applied vol / market-implied vol: 1.08 (gold) to 1.32 (Brent), median per perp; parent 0.44-0.47. On the four markets the parent bought, M1 shows YES edge -0.04 to -0.17 and NO edge -0.13 to -0.27.
7. **Month-window bug (B1) is live in M1** (`month_start_day(close-1)` = 2027-01-01, `hit` mode fired 0 times in 247 rows). In the frames no crossed market produced an M1 order. But **outside the frames**: Brent HIGHM T90 (perp high 90.17 = +0.19%, inside the 0.4% buffer, so the intended logic would stand aside) is quoted live YES 0.60/0.70; M1's fair is 0.825-0.881 and it **buys YES iff ask <= 0.76: at 0.70 it would buy YES** (qty about 50-55). Section 5.
8. 84 of the 117 P5-01 markets in `data/meta/rules.json` are in none of the 54 frames (22 of 117 in the latest frame). The replay cannot see entries there.

## 1. Method and the no-look-ahead rule

* Real engine: `engine.runner.run_tick(now=frame ts, snapshot=frame)` in a throwaway sandbox (`scripts/backtest._sandbox`: one bot, pod P5, $10,000 request seated at the Rookie half = $5,000, as live). Real `Context`, `Market`, `PerpHistory`, broker, fees (taker 0.07*P*(1-P) rounded up), fill_fraction 0.5. `scripts/backtest.py --mode snaps` was NOT used as is: it builds the sandbox with no candle file, so M1's hourly series would hold only 1-2 stitched bars and M1 would see vol None (a harness artefact, 0 trades for the wrong reason).
* Frame time = the snapshot's own `ts`. Before each frame the sandbox is rewritten:
  * `perp_bars.json`: rows of the real file with **slot < the frame's 30-min slot**; the frame's own slot is rebuilt from the frame's quote by `perptape.update` inside `run_tick` (what the live engine does before a strategy runs).
  * `perp_candles.json`: rows with **ts + 3600 <= frame ts** only (a closed candle), asserted per frame. The file's last candle (12-21 00:00) was fetched at 00:01:10, so it holds about 70 s of data; it is used for frames from 01:00 on, as the live bot's cache holds the same row.
  * `snap["resolved"]` only for settlements with settle time <= frame ts (`ledger_snaps`).
  * Inside each tick the strategy wrapper asserts every bar ts <= frame ts and every hourly point ts <= frame ts. No assertion fired in 54 frames x 3 variants.
  * Strategy memory (`days_*`) carries across frames as live.
* One reconstruction: recorded frames drop `nbs/nas` (NO-side sizes). A NO ask is the YES bid, so I set `nas = ybs`, `nbs = yas` in memory (not on disk). Without it every NO buy rejects to 0 fills (first run). With it the parent's fills equal the ledger's.
* Caveats: candles are perp prices/closes, not the Pyth 1-minute closes the markets settle on; the live bot's candle cache may have been refreshed earlier than my cut (I give it every closed candle); the replay fills against the recorded top of book; nothing here has settled, so there is no realised P&L and no outcome evidence for either bot.
* Definitions. "Priced" = `model()` returned a value for a not-held market with a two-sided quote and spread <= 0.15. "Edge" = P(side) minus cost (price + fee per 100-lot), after the strategy's own gates (price window 0.03-0.97, `yes_cap` 0.6 for NO), min_edge 0.05.

## 2. Funnel (54 frames)

| variant | frames: an open perp has a vol | frames with >=1 priced market | frames with edge >= 0.05 | frames with an order | orders | fills | priced market-frames | of which edge >= 0.05 |
|---|---|---|---|---|---|---|---|---|
| parent (as run) | 7 | 1 | 1 | 1 | 4 | 4 | 14 | 6 |
| M1 | 54 | 54 | 0 | 0 | 0 | 0 | 247 | 0 |
| parent, max_open 99 (diagnostic) | 7 | 7 | 1 | 1 | 6 | 6 | 66 | 6 |

(Parent "priced" is 1 frame because after 4 fills it stops at `max_open`; the 99-open diagnostic shows 7.)

| perp | frames perp open | parent: frames with vol (first) | M1: frames with vol (first) |
|---|---|---|---|
| KXWTIFUTURE | 8 (from 12-20 22:59) | 7 (12-20 23:30) | 8 (12-20 22:59) |
| KXBRENTFUTURE | 8 | 7 | 8 |
| KXCOPPERPERP | 8 | 7 | 8 |
| KXHHGASFUTURE | 8 | 7 | 8 |
| KXGOLDPERP | 54 | 7 | 54 |
| KXSILVERPERP | 54 | 7 | 54 |

M1 priced rows by series: GOLDHIGHM 102, GOLDLOWM 54, WTIMAX 49, BRENTHIGHM 15, NATGASHIGHM 8, WTIHIGHM 7, SILVERLOWM 7, WTIMIN 4, COPPERLOWM 1. Modes: `model` 247, `hit` 0, spot-beyond-barrier (P=1.0) 0.

## 3. Orders

Parent (as run), all at 12-20 23:30 (frame 47, the first with 48 bars). All four were filled; qty ordered 65/69 was cut by the 0.5 x displayed size (100).

| market | side | limit = fill px | fill qty | fee $ | fair P(YES) | fair P(side) | edge gross | edge net (tag) | raw vol | vol used | implied vol | M1 P(YES) lo-hi same frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SILVERLOWM T41 | buy N | 0.59 | 50 | 0.85 | 0.0905 | 0.9095 | 0.3195 | 0.242 | 0.154 | 0.177 | 0.407 | 0.488-0.651 |
| BRENTHIGHM T92 | buy N | 0.56 | 50 | 0.87 | 0.1173 | 0.8827 | 0.3227 | 0.236 | 0.060 | 0.120 | 0.280 | 0.513-0.658 |
| GOLDLOWM T3500 | buy N | 0.73 | 53 | 0.74 | 0.0355 | 0.9645 | 0.2345 | 0.191 | 0.062 | 0.120 | 0.265 | 0.266-0.463 |
| BRENTHIGHM T94 | buy N | 0.79 | 49 | 0.57 | 0.0154 | 0.9846 | 0.1946 | 0.169 | 0.060 | 0.120 | 0.281 | 0.284-0.469 |

Parent with `max_open` 99 adds two more NO buys at the same frame (tag edge net 0.165 each): GOLDHIGHM T3850 at 0.77 (parent fair 0.0281 vs M1 0.235-0.423, implied 0.261) and GOLDHIGHM T3900 at 0.81 (fair 0.0073 vs M1 0.134-0.313, implied 0.305). No parent entry in any later frame (frames 48-53): none of the not-held markets passes 0.05.

**M1: no orders.** Nearest approaches (net edge after fee and gates; entry needs 0.05):

| frame | market | M1 P(YES) lo-hi | yes bid/ask | YES edge | NO edge | vol used | implied |
|---|---|---|---|---|---|---|---|
| 12-21 01:50 | BRENTHIGHM T92 | 0.525-0.667 | 0.45/0.53 | -0.023 | -0.235 | 0.362 | 0.266 |
| 12-21 02:20 | BRENTHIGHM T92 | 0.524-0.667 | 0.45/0.53 | -0.023 | -0.234 | 0.362 | 0.266 |
| 12-21 00:32 | BRENTHIGHM T92 | 0.524-0.667 | 0.44/0.54 | -0.033 | -0.244 | 0.370 | 0.272 |
| 12-21 00:32 | BRENTHIGHM T94 | 0.291-0.476 | 0.21/0.31 | -0.034 | -0.277 | 0.370 | 0.277 |
| 12-21 00:01 | BRENTHIGHM T94 | 0.288-0.472 | 0.21/0.31 | -0.037 | -0.274 | 0.370 | 0.279 |

Distribution of best-side gated net edge over M1's 247 priced market-frames: < -0.10: 156; -0.10 to -0.05: 71; -0.05 to 0: 20; 0 to 0.05: 0; >= 0.05: 0. (WTIMIN T57 rows show raw NO edge +0.009 but the NO ask is 0.99, outside the 0.03-0.97 window, gated to -1.)

Parity with the ledger (P5-01, `data/fills/2026-12-20.jsonl`): 4 of 4 fills identical in qty, px, fee, fair, edge and ts. Replay account: cash 4862.07, realised -3.03, same as `data/accounts/P5-01.json`.

## 4. Vol per perp: parent vs M1 vs market-implied

Implied vol = the bot's own reflection formula (with its discretisation shift) inverted at the quote mid, per rung with mid 0.10-0.90; the median over rungs, n in brackets. Applied = max(1.15 x raw, 0.12).

Frame 12-20 23:30 (parent's first eligible frame):

| perp | parent raw (30-min bars) | parent applied | M1 raw (336 hourly pts) | M1 applied | implied (n) | parent / implied | M1 / implied |
|---|---|---|---|---|---|---|---|
| WTI | 0.032 (49 bars) | 0.120 | 0.319 | 0.367 | n/a (no rung mid .1-.9) | | |
| Brent | 0.060 | 0.120 | 0.322 | 0.371 | 0.281 (2) | 0.43 | 1.32 |
| gold | 0.062 | 0.120 | 0.258 | 0.297 | 0.265 (3) | 0.45 | 1.12 |
| silver | 0.154 | 0.177 | 0.470 | 0.541 | 0.407 (1) | 0.43 | 1.33 |
| copper | 0.056 | 0.120 | 0.293 | 0.337 | n/a | | |
| HH gas | 0.340 | 0.391 | 0.536 | 0.617 | n/a | | |

Latest frame 12-21 02:51:

| perp | parent raw (55 bars) | parent applied | M1 raw | M1 applied | implied (n) | parent / implied | M1 / implied |
|---|---|---|---|---|---|---|---|
| WTI | 0.105 | 0.121 | 0.320 | 0.368 | n/a | | |
| Brent | 0.108 | 0.125 | 0.315 | 0.362 | 0.279 (2) | 0.45 | 1.30 |
| gold | 0.138 | 0.159 | 0.258 | 0.297 | 0.286 (3) | 0.56 | 1.04 |
| silver | 0.213 | 0.245 | 0.468 | 0.538 | 0.464 (1) | 0.53 | 1.16 |
| copper | 0.091 | 0.120 | 0.284 | 0.326 | n/a | | |
| HH gas | 0.334 | 0.384 | 0.536 | 0.617 | n/a | | |

Across all frames (priced rows in `model` mode with mid 0.10-0.90, not held):

| perp | M1 rows | M1 raw range over frames | M1 applied (median) | implied (median) | M1 applied / implied | parent rows | parent applied (median) | parent applied / implied |
|---|---|---|---|---|---|---|---|---|
| Brent | 15 | 0.315-0.322 | 0.362 | 0.279 | 1.32 | 14 | 0.120 | 0.44 |
| gold | 156 | 0.258-0.261 | 0.297 | 0.274 | 1.08 | 21 | 0.120 | 0.47 |
| silver | 7 | 0.466-0.473 | 0.538 | 0.442 | 1.22 | 7 | 0.202 | 0.47 |
| copper | 1 | 0.284-0.293 | 0.336 | 0.299 | 1.12 | 0 | n/a | n/a |
| WTI, HH gas | 0 | 0.318-0.321 / 0.530-0.536 | n/a | n/a | n/a | 0 | n/a | n/a |

Read: M1's applied vol is 4-32% above the implied vol (the 1.15 multiplier on realised), the parent's is 43-56% below. Implied vols rest on few rungs (n = 1-3 per perp-frame; the gold figure on 156 rows is one or two rungs repeated across frames). WTI and HH gas have no rung with a 0.10-0.90 mid.

## 5. Month-window bug (B1) test

Code: `ws = month_start_day(m.close - 1)`; for close 1798779599 that is day 20819 = 2027-01-01 (confirmed by running it). `extreme(days, ws-1, ...)` then sees only days >= 12-31; memory holds days from the relaunch only, so `wide`/`strict` are None and `hit` / stand-aside never fire. Observed: 0 `hit` rows in 247. Window per rules and market `open`: 2026-12-09 22:20 UTC (5:20 PM ET).

Crossing test per frame (cut as in section 1): perp hourly candle high/low of whole candles from 23:00 UTC 12-09, plus bars-ref and the frame's ref. Candle prices divided by `cs`. Gold's 12-09 22:00 candle (high 3855.8) straddles the 22:20 open and is excluded; with it gold HIGHM T3850 would be +0.15% (inside the 0.4% buffer).

Monthly markets in the frames whose barrier the perp had crossed (all 16 monthly markets seen, with their margins, are in `...analysis.out.md` E0):

| market | perp extreme since open (when) | beyond barrier | frames present | M1 priced it | quotes | M1 decision |
|---|---|---|---|---|---|---|
| NATGASHIGHM T3.7 | closes to 3.798 (12-11); high 4.00 is one 12-14 00:00 weekend-open candle (open 3.66, high 4.00, close 3.635) | +2.6% on closes, +8.1% on the 4.00 wick | 44 | 8 frames | latest yes 0.03/0.13 | no order; best YES edge -0.039, NO edge -0.204 |
| NATGASHIGHM T3.8 | high 3.82 (12-11 12:00), wick 4.00; closes max 3.798 | +0.5% on 3.82, +5.3% on the wick | 54 | 0 (perp closed early; later YES bid None) | latest yes None/0.08 | not priced |
| SILVERLOWM T41 | low 40.868 (12-15 06:00) | +0.32% (inside buffer) | 7 (from 23:30) | 7 | 23:30 yes 0.41/0.51; 02:51 yes 0.53/0.63 | no order; YES edge -0.040 to -0.098, NO edge -0.183 to -0.258 |
| BRENTHIGHM T90 | high 90.17 (12-10 15:00), close 90.01 | +0.19% (inside buffer) | 33 (last 12-20 15:52, perp closed all of it) | 0 | yes 0.61/0.71 then 0.60/0.70 | not priced in the frames |

In every priced crossed market M1 bought neither side. The reason is price, not the window logic: the model P(YES) from the current spot is not below the market on the NO side, and not far enough above the ask on the YES side. Entry thresholds at the latest state (M1 fair from latest perp, M1 vol; YES needs ask + fee <= lo - 0.05; NO needs NO ask + fee <= 1 - hi - 0.05 and YES bid <= 0.6):

| market | in snaps | perp extreme vs barrier | perp now | M1 P(YES) lo-hi | M1 buys YES iff ask <= | M1 buys NO iff NO ask <= | last quote |
|---|---|---|---|---|---|---|---|
| BRENTHIGHM T90 | yes (to 12-20 15:52) | +0.19% inside buffer | 89.05 | 0.825-0.881 | **0.76** | 0.06 | live (public get_market, 03:20 12-21): yes 0.60/0.70, ask size 100 |
| SILVERLOWM T41 | yes | +0.32% inside buffer | 42.93 | 0.549-0.696 | 0.48 | 0.24 | yes 0.53/0.63 |
| NATGASHIGHM T3.7 | yes | +8.1% (wick) | 3.196 | 0.081-0.237 | never | 0.69 | yes 0.03/0.13 |
| NATGASHIGHM T3.8 | yes | +5.3% (wick) | 3.196 | 0.040-0.163 | never | 0.77 | yes None/0.08 |
| GOLDLOWM T3600 | yes | 3605.1 low, -0.14% short | 3648.2 | 0.749-0.833 | 0.68 | 0.10 | 12-20 22:59 yes 0.69/0.79 |
| GOLDHIGHM T3850 | yes | 3843.5 high, -0.17% short | 3648.2 | 0.187-0.374 | 0.12 | 0.55 | yes 0.22/0.32 |
| WTILOWM T76 / T78 / T80 | ABSENT | low 75.16, +1.1% / +3.6% / +6.1% | 81.30 | 0.193-0.392 / 0.425-0.600 / 0.755-0.838 | 0.13 / 0.35 / 0.69 | 0.54 / 0.33 / 0.10 | T78 live: YES bid 0.99, no ask 0.01 |
| BRENTLOWM T84 / T86 / T88 | ABSENT | low 81.98, +2.4% / +4.7% / +6.8% | 89.05 | 0.253-0.452 / 0.495-0.654 / 0.815-0.878 | 0.19 / 0.42 / 0.75 | 0.48 / 0.28 / 0.06 | T86 live: YES bid 0.98, no ask 0.02 |
| GOLDLOWM T3650-T3800, SILVERLOWM T43-T47, NATGASLOWM T3.2-T3.4, COPPERLOWM T5.6 | ABSENT | spot already beyond barrier | | 1.000 | 0.94 | never | none recorded |

Answers:
* **YES vs NO.** In the frames: neither, at any price seen. Where the bug matters: **YES** on Brent HIGHM T90. The live ask 0.70 is below the 0.76 threshold, M1 fair 0.825-0.881, net edge about 0.11. The perp's own 90.17 print is inside the 0.4% buffer, which is exactly the case the dead `wide` branch ("ambiguous: stand aside") exists for. I cannot say whether that YES is wrong: the market quotes 0.65 mid against the model's 0.85 for a barrier the perp has already touched, which says Pyth Brent has not closed above 90 (audit section 5); the size of that perp-to-Pyth gap is not in the repo.
* **NO on a crossed market** is blocked only by `yes_cap` (YES bid <= 0.6) plus the price window. On WTI LOWM T78 / Brent LOWM T86 the NO ask is 0.01-0.02 and the model's NO fair is about 0.35-0.58; the entry is stopped solely because the YES bid (0.98-0.99) is above 0.6 and because the YES ask is None (`m.ya is None` skips the market). If one of those books gets a YES bid at or below 0.6, M1 buys NO.
* Naive fix of B1 alone would create the opposite error: a strict crossing returns fair YES 0.97, so NATGASHIGHM T3.7 (YES ask 0.13) and T3.8 (ask 0.08) become YES buys at +0.84 / +0.89 edge, on a perp-vs-Pyth gap the exchange prices at 0.08-0.13. So M3 (window) must come with M5-type settlement-source handling.

## 6. Markets live but absent from the snaps

Source: `data/meta/rules.json` (the engine's universe with rules text) crossed with the 54 frames; the 117 count equals the audit's.

| series | in rules.json | in >= 1 frame | absent from all frames |
|---|---|---|---|
| KXWTIHIGHM | 7 | 4 | 3 |
| KXWTILOWM | 8 | 0 | 8 |
| KXBRENTHIGHM | 8 | 3 | 5 |
| KXBRENTLOWM | 8 | 0 | 8 |
| KXGOLDHIGHM | 8 | 2 | 6 |
| KXGOLDLOWM | 8 | 2 | 6 |
| KXSILVERHIGHM | 8 | 0 | 8 |
| KXSILVERLOWM | 8 | 1 | 7 |
| KXCOPPERHIGHM | 8 | 0 | 8 |
| KXCOPPERLOWM | 8 | 2 | 6 |
| KXNATGASHIGHM | 8 | 2 | 6 |
| KXNATGASLOWM | 8 | 0 | 8 |
| KXWTIMAX | 10 | 10 | 0 |
| KXWTIMIN | 12 | 7 | 5 |
| **total** | **117** | **33** | **84** |

Present in the latest frame (02:51): 22 of 117. Silver LOWM T41, Gold LOWM T3500 and Brent HIGHM T94 enter the frames only at 12-20 23:30, the frame at which the parent bought them (positions are kept in the snapshot by `keep_ids`); before that they were absent. That is why no replay can show an entry in an absent market: the opportunity is recorded only after a fill. Whether all 84 are still open and what they quote is not in the repo; I spot-checked three with the public `get_market` (Brent HIGHM T90 two-sided; WTI LOWM T78 and Brent LOWM T86 one-sided YES bid 0.98-0.99), not counted above.

## 7. Verdict on seating M1 as a half-size Rookie replacement for P5-01

* On recorded data M1 removes the mechanism that produced the parent's four fills (vol 0.12 floor against 0.26-0.47 realised): 0 orders in 54 frames, applied vol 1.04-1.32 times the market's, parent's 0.43-0.56 times. The parent's four positions are -$28.35 at the bid after 3 h.
* Size is small by construction: `size_usd` 40 per order, `max_open` 4, so at most about $160 of notional; worst-case loss per market is far below the locked 0.5% of pod capital.
* Not shown: any edge. Nothing settles before 12-31; M1 has no entries; 54 frames cover 27 h and 2 perps for the whole window (gold, silver).
* Known live exposure: B1 plus the unobserved 84 markets. The replay's only concrete hit is Brent HIGHM T90 YES at about 0.70 (see section 5), probably at the first slow tick after seating. Secondary: the NO side on a crossed market is protected only by `yes_cap` and the YES-ask-None skip.
* My read: **safe to seat as a half-size Rookie** (no loss-making rule found, bounded size), **provided** the parent P5-01 is paused and flattened first, the PM accepts the Brent T90 YES as a likely first trade and the B1 exposure, and the next mutant is M3 (window start 12-09 22:20 UTC, seed from candles, stand aside inside the buffer) rather than a bigger M1. It is a risk-removal, not evidence of edge. Whether to seat is a PM/trader call.

Not computed: outcomes (none settled); the Pyth-versus-perp gap; quotes for the 84 absent markets; a candle cache as of each live tick (I used all closed candles).
