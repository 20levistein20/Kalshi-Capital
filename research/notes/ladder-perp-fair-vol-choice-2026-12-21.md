# Does a perp-implied fair beat the ladder mid, and how does it depend on the vol input? (KXGOLDD, KXWTI, KXBRENTD, KXSILVERD)

Author: Sonnet quant researcher, 2026-12-21 (data to 2026-12-21 00:01Z). Script: `research/notes/ladder-perp-fair-vol-choice-2026-12-21.py` (read-only, prints everything below, runs in under a second: `python3 -I research/notes/ladder-perp-fair-vol-choice-2026-12-21.py`). Template: `research/ideas/MAKER-803.md` (ledger-only measurement, say what could not be measured).

## Verdict

**The question as posed cannot be answered: not one event of these four series settled inside the recorded window, so there is no Brier against settlement, for the mid or for any fair. I did not compute one.** `get_market KXGOLDD-26DEC2117-T3648` at 2026-12-21T00:31Z returns `status: active`, `result: ""`; the five events in the snapshots close on 12-21 22:00Z (gold, silver, Brent), 12-21 23:30Z (WTI) and 12-22 23:30Z (the next WTI event). The Friday 12-18 events closed before the first snapshot (12-19 23:36Z), and `data/meta/settled.json` is `{}`. Independent settled subject-days with a recorded ladder: **0**. Rerun the script after 12-21 23:30Z, when four of them will have settled; that adds 4 subject-days, which is still a sample of one day.

What the data does say, with the weight each deserves:

1. **The ladder prices gold and silver as the perp level at a vol of roughly 21% and 34%, and the bot's own vol rule does not.** On the 1,891 rung-steps with 0.1 <= mid <= 0.9, gold fair vs mid has RMS 2.6c with the 7-day candle vol (b), 2.6c with the ladder-implied vol (d), 5.5c at the 16% prior and **13.3c with the bot rule (a)** (median 9.3% vs the ladder's 21.4%). Silver: 2.6c (b), 2.4c (d), 13.9c (a). The bot rule sat on its 0.5x-prior floor in 43 of 49 steps for WTI, Brent and silver, and 8.5-16% for gold, because the weekend bars are flat. A fair built at (a) is therefore a bet that the ladder's vol is wrong by about 2x, and the bar for that bet is the history in point 3, not this weekend. This is a gap against the mid, not a score against an outcome.
2. **Brent: the perp reference is not the ladder's underlying.** The two-rung ladder-implied forward (no perp input) is **86 to 155 bp below the perp ref** (median -89 bp with the perp open, -128 bp with it closed); gold +7 bp, silver 0 bp, WTI -4 to -18 bp. That is why the Brent fair-minus-mid is **+20c at 7-day vol** (+11.5c at 30-day), and why it stays +12c to +29c at any constant vol from 4% to 60%. It is basis (Pyth Brent 3446 vs the perp's index, and the ICE month), not vol, and not an edge. Do not quote Brent off this perp until the basis is explained.
3. **On the vol input itself, the only outcome-based evidence is ladder-free and ~4 weeks long**: synthetic rungs settled on the perp's own hourly candle close at the ladder's close hour (60 subject-days = 4 series x 15 weekdays, 2026-11-30 to 12-18; effectively about 30 independent because metals move together and crude moves together). Pooled Brier x1e4: **(b) 7-day 2106, (c) 30-day 2122, (a)-like 2137, prior only 2170** (always 0.5 is 2500). Paired differences, 95% day-cluster bootstrap: (b) minus (a) **-32 [-60, -0]**, (b) minus prior **-64 [-115, -11]**, (c) minus (b) +16 [-18, +51] (a tie). Best constant vol by outcome: gold 25-30% (Brier 2194), WTI 40-50% (2000), Brent 40-50% (2080), silver 40-50% (2148). The bot's prior of 16% for gold scores 2298, worse than 25% (2197) by 101 points. This ranks vol inputs against realised closes; it does not say whether any of them beats the ladder mid, because there is no ladder before 12-19.
4. **Nothing in the weekend says the fair leads the mid.** Regressing the later mid's move on (fair - mid) gives beta of 0.00 at 2 h, -0.04 to -0.01 at 6 h and +0.05 to +0.22 at the last observation (up to 22 h later); the MSE of fair against the later mid exceeds the mid's own by +56 to +288 (x1e4) for every choice. By construction that is what an efficient mid gives when fair and mid share the same S, so this is a lead-lag diagnostic and not a score. It does show the largest move in the window (the gold mids rose +11.8c on average between the early snapshots and the last, from the 23:00Z Sunday reopen, ref 3655 to 3672) was not anticipated by any fair, as it should not be.

**Net:** no measured evidence that a perp-implied fair beats the ladder mid; strong evidence that the vol input, not the perp, decides how far fair sits from the mid (for gold, 2.6c RMS at 21% against 13.3c at the bot's 9%); moderate evidence (60 subject-days, 15 calendar days, one regime) that a 7-day hourly-candle vol is a better input than the bot's 0.5x-prior-floored rule and the priors.

## Five key numbers

| # | number | value |
|---|---|---|
| 1 | events settled in the window / independent subject-days scored against settlement | **0 / 0** (5 events open at the end; 49 snapshots; 1,891 mid-zone rung-steps) |
| 2 | gold fair - mid, RMS cents, bot rule (a) vs 7d (b) vs ladder-implied (d) | **13.3 vs 2.6 vs 2.6** (mean -0.1 / -0.4 / -0.4c); silver 13.9 vs 2.6 vs 2.4 |
| 3 | ladder-implied vol vs bot rule (a), median over the window | gold **21.4% vs 9.3%**, silver 34.4% vs 15.0%, WTI 24.5% vs 17.0%, Brent 27.2% vs 15.0% |
| 4 | Brent mean(fair - mid) at 7d vol, and the ladder's implied forward vs the perp ref | **+19.95c**; forward -89 bp (perp open) to -128 bp (closed) |
| 5 | ladder-free Brier x1e4 (60 subject-days): 7d / 30d / (a)-like / prior; (b) minus (a) | **2106 / 2122 / 2137 / 2170; -32 [-60, -0]** |

Mean(fair - mid) over all four series, mid-zone: (a) +5.35c, (b) +4.57c, (c) +2.94c, (d) +4.84c, prior +4.29c (n = 1,891). It is dominated by Brent (+11.5c to +25.8c, n = 369); without Brent the gold, WTI and silver means are all within -5.5c to +4.6c, and for (b) within -0.4c to +2.7c.

## Method

- **Snapshots**: `data/snaps/<date>/*.json.gz`, 49 files, 2026-12-19 23:36Z to 2026-12-21 00:01Z, each `{ts, ok, markets[], perps{}}`. Market rows carry `yb/ya` (YES bid/ask), `strike{type,floor,cap}`, `close`, `event`, `series`; perp rows carry `ref`, `cs`, `open`. A rung-step is one market in one snapshot with both `yb` and `ya` (312 one-sided rows dropped; the recorder also drops markets with vol24 = 0, so illiquid rungs are absent). mid = (yb + ya)/2. Mid-zone = 0.1 <= mid <= 0.9. The five events: KXGOLDD-26DEC2117, KXSILVERD-26DEC2117, KXBRENTD-26DEC2117, KXWTI-26DEC2118, KXWTI-26DEC2218.
- **Fair**: N(d2), driftless lognormal, `fair = clip(prob_above(S_t, K, (close - t)/YEAR, vol), 0.005, 0.995)`; checked equal to `engine.sdk.prob_above` and `realized_vol` on random inputs. S_t = snapshot perp `ref` / `cs` (gold 3672.2, silver 43.26, Brent 89.06, WTI 81.11 in the last snapshot). T uses the market `close` as the bot does (WTI 23:30Z although ICE settles about 19:30Z, so WTI T is about 4 h too long).
- **Vol choices, each knowable at t**: (a) the bot's rule: `0.5*prior + 0.5*realised(last <= 96 half-hour `ref` bars with ts <= t)`, clamped to [0.5, 2]x prior; priors gold 0.16, WTI 0.34, and **0.30 for Brent and silver, which is the bot code's default for a series with no prior (those two are not in the bot's series list)**. (b) 7-day and (c) 30-day realised vol from `perp_candles.json` hourly closes with end-timestamp <= t (I checked that a candle's `ts` is the END of its hour: the 00:00 candle holds the 23:00-24:00 Sunday-open move), returns across gaps > 1.1 h skipped, time-scaled. (d) from the two rungs of the event whose mids are nearest 0.5 (inside 3%-97%): s = ln(K2/K1)/(z1 - z2) with z = inverse-normal of the mid, sigma = s/sqrt(T), and the forward from the same two equations, so it uses nothing from the perp. **(d) is the market restated**; it is scored on all rungs including its two anchors, and excluding the anchors it gives n = 1,401, mean +4.21c, RMS 9.36c (still dominated by Brent). "prior only" is a reference.
- **Scores**: mean and RMS of (fair - mid) in cents by series, hours-to-close bucket and perp open/closed. No Brier against settlement (none exists). Substitute 1: mid_t+k as a stand-in (beta and dMSE). Substitute 2, ladder-free: synthetic rungs at S_t exp(z * prior * sqrt(T)), z from -1.28 to +1.28 in steps of 0.32, leads 3/6/12/24/36/46 h before the close hour, outcome = candle close at the close hour above the strike (22:00Z gold/silver/Brent; the 20:00Z candle for WTI as the nearest to the ICE settle, because the perp has no 23:00 candle), S_t = last candle close <= t, Mon-Fri closes. Uncertainty is a 2,000-resample bootstrap over calendar days. (a) in this substitute is an approximation on the last 48 hourly closes, not the bot's 96 half-hour bars.

## What could not be measured

- Anything against settlement: 0 settled events in the window. The mid's own Brier: not computable anywhere, since no ladder history exists before 2026-12-19 23:36Z.
- Hours-to-close buckets only span 22 h to 72 h (the window ends 22 h before the first close); nothing inside the last 22 h, where fair vs mid matters most. The <24h bucket is 131 rung-steps, from the last four snapshots only.
- WTI and Brent perps were closed (`open = 0`) for 669 of 732 and 444 of 473 rung-steps (until Sunday 23:00Z); the bot returns no fair then, so only 63 WTI and 29 Brent rung-steps are ones the bot would have quoted. Closed-perp rows use the Friday ref and are flagged in the open/closed table: on those the fair is +9.8c to +13.5c above the mid (b/(a)), on open rows within -1.4c to +0.8c.
- (b) and (c) include the weekend flat hours for gold and silver (the perps trade, the Pyth index barely moves) and skip them for energy (candle gaps). Brent (c) 30-day vol is 64% median because one hourly candle on 11-24 22:00Z is -10.8%, a 10x outlier (probably a roll or print); I left it in, as specified.
- The prior for Brent and silver is the bot's fallback, not a tuned value. The ladder-implied vol comes from 1c-rounded mids on $10 gold rungs, so each (d) is noisy by roughly +-10% relative; I use the median over steps.
- Independence: the window is one weekend in one regime (flat Saturday, a +0.47% gold move at Sunday 23:00Z). The 60 history subject-days come from 15 calendar days; the day-cluster bootstrap treats days as independent, but the vol regime is one month long. Treat the intervals as optimistic.
- No transaction costs, spreads or fills here; this note only compares probabilities.

## Appendix: full script output (all tables)

## 1. Window inventory (what exists)

snapshots: 49 (1797723380 .. 17978112| tick (UTC) | S $/oz | bars | bar realised vol % | vol USED % | bot fair YES @ 3648/3678 | candle 7d % | candle 48h % | ladder vol, S=ref % | ladder vol, joint fit % |
|---|---|---|---|---|---|---|---|---|---|
| 19 23:36:20 | 3657.9 | 1 | — | 16.00 | 0.5898 / 0.3169 | 21.1 | 16.1 | 16.4 | 16.4 (off +2bp) |
| 20 00:06:53 | 3658.2 | 2 | — | 16.00 | 0.5930 / 0.3185 | 21.1 | 15.7 | 16.4 | 16.6 (off +2bp) |
| 20 00:37:14 | 3658.2 | 3 | — | 16.00 | 0.5936 / 0.3176 | 21.1 | 15.7 | 16.0 | 16.2 (off +2bp) |
| 20 01:07:34 | 3658.3 | 4 | 0.89 | 8.44 | 0.6785 / 0.1863 | 21.1 | 15.5 | 16.2 | 16.2 (off +2bp) |
| 20 01:38:02 | 3658.6 | 5 | 1.04 | 8.52 | 0.6828 / 0.1907 | 21.1 | 15.5 | 15.6 | 15.6 (off +2bp) |
| 20 02:08:35 | 3658.3 | 6 | 1.05 | 8.52 | 0.6788 / 0.1858 | 21.1 | 12.5 | 16.2 | 16.2 (off +5bp) |
| 20 02:39:07 | 3658.5 | 7 | 1.00 | 8.50 | 0.6835 / 0.1862 | 21.1 | 12.5 | 16.2 | 16.4 (off +5bp) |
| 20 03:09:12 | 3653.5 | 8 | 5.02 | 10.51 | 0.5798 / 0.1806 | 21.1 | 12.5 | 17.4 | 17.0 (off +5bp) |
| 20 03:39:32 | 3654.6 | 9 | 4.14 | 10.07 | 0.6005 / 0.1801 | 21.1 | 12.5 | 20.0 | 20.0 (off +0bp) |
| 20 04:09:49 | 3654.6 | 10 | 3.90 | 9.95 | 0.6023 / 0.1758 | 21.1 | 12.4 | 20.0 | 20.0 (off +0bp) |
| 20 04:40:35 | 3653.7 | 11 | 3.78 | 9.89 | 0.5896 / 0.1638 | 21.1 | 12.4 | 20.0 | 20.0 (off +2bp) |
| 20 05:10:54 | 3653.9 | 12 | 3.57 | 9.79 | 0.5943 / 0.1617 | 21.1 | 12.4 | 20.0 | 20.2 (off +2bp) |
| 20 05:41:13 | 3654.4 | 13 | 3.44 | 9.72 | 0.6035 / 0.1637 | 21.1 | 12.4 | 20.2 | 20.2 (off +0bp) |
| 20 06:11:32 | 3654.4 | 14 | 3.31 | 9.65 | 0.6049 / 0.1605 | 21.1 | 12.4 | 20.2 | 20.2 (off +0bp) |
| 20 06:43:11 | 3654.2 | 15 | 3.19 | 9.60 | 0.6030 / 0.1554 | 21.1 | 12.4 | 20.4 | 20.4 (off +0bp) |
| 20 07:13:34 | 3654.3 | 16 | 3.09 | 9.54 | 0.6059 / 0.1535 | 21.1 | 12.4 | 20.6 | 20.6 (off +0bp) |
| 20 07:45:11 | 3655.2 | 17 | 3.10 | 9.55 | 0.6215 / 0.1614 | 21.1 | 12.4 | 20.8 | 20.8 (off +0bp) |
| 20 08:15:47 | 3655.2 | 18 | 3.00 | 9.50 | 0.6229 / 0.1586 | 21.1 | 12.2 | 20.6 | 20.6 (off +0bp) |
| 20 08:46:08 | 3655.2 | 19 | 2.92 | 9.46 | 0.6242 / 0.1559 | 21.1 | 12.2 | 20.0 | 20.0 (off +0bp) |
| 20 09:16:27 | 3655.2 | 20 | 2.84 | 9.42 | 0.6256 / 0.1533 | 21.1 | 11.4 | 20.0 | 19.8 (off +2bp) |
| 20 09:47:09 | 3655.0 | 21 | 2.77 | 9.39 | 0.6235 / 0.1486 | 21.1 | 11.4 | 19.4 | 19.2 (off +2bp) |
| 20 10:17:26 | 3655.0 | 22 | 2.71 | 9.35 | 0.6248 / 0.1461 | 21.1 | 11.4 | 19.4 | 19.4 (off +2bp) |
| 20 10:48:01 | 3655.0 | 23 | 2.65 | 9.32 | 0.6261 / 0.1436 | 21.1 | 11.4 | 19.6 | 19.6 (off +2bp) |
| 20 11:18:34 | 3654.8 | 24 | 2.61 | 9.30 | 0.6237 / 0.1393 | 21.1 | 11.1 | 19.8 | 19.6 (off +2bp) |
| 20 11:48:51 | 3654.8 | 25 | 2.55 | 9.28 | 0.6249 / 0.1368 | 21.1 | 11.1 | 19.8 | 19.8 (off +2bp) |
| 20 12:19:10 | 3654.9 | 26 | 2.50 | 9.25 | 0.6280 / 0.1354 | 21.1 | 10.8 | 20.0 | 20.0 (off +2bp) |
| 20 12:49:28 | 3654.4 | 27 | 2.48 | 9.24 | 0.6200 / 0.1282 | 21.1 | 10.8 | 20.0 | 20.2 (off +5bp) |
| 20 13:19:33 | 3654.7 | 28 | 2.44 | 9.22 | 0.6266 / 0.1290 | 21.1 | 8.2 | 20.0 | 20.0 (off +2bp) |
| 20 13:49:49 | 3655.4 | 29 | 2.46 | 9.23 | 0.6404 / 0.1346 | 21.1 | 8.2 | 21.0 | 21.0 (off +2bp) |
| 20 14:20:06 | 3655.3 | 30 | 2.65 | 9.32 | 0.6383 / 0.1341 | 21.1 | 7.9 | 21.6 | 21.6 (off +2bp) |
| 20 14:50:45 | 3655.3 | 31 | 2.60 | 9.30 | 0.6397 / 0.1316 | 21.1 | 7.9 | 21.8 | 21.8 (off +2bp) |
| 20 15:21:24 | 3655.7 | 32 | 2.61 | 9.30 | 0.6482 / 0.1339 | 21.1 | 7.6 | 21.8 | 21.8 (off +2bp) |
| 20 15:52:29 | 3655.1 | 33 | 2.53 | 9.26 | 0.6388 / 0.1246 | 21.1 | 7.6 | 22.0 | 22.0 (off +2bp) |
| 20 16:23:18 | 3655.6 | 34 | 2.51 | 9.25 | 0.6495 / 0.1276 | 21.2 | 6.7 | 22.2 | 22.2 (off +2bp) |
| 20 16:53:37 | 3655.6 | 35 | 2.47 | 9.24 | 0.6511 / 0.1250 | 21.2 | 6.7 | 22.4 | 22.4 (off +5bp) |
| 20 17:23:58 | 3655.6 | 36 | 2.44 | 9.22 | 0.6526 / 0.1225 | 21.2 | 6.1 | 22.4 | 22.6 (off +5bp) |
| 20 17:55:07 | 3656.0 | 37 | 2.41 | 9.21 | 0.6619 / 0.1244 | 21.2 | 6.1 | 22.6 | 22.6 (off +5bp) |
| 20 18:25:26 | 3655.8 | 38 | 2.38 | 9.19 | 0.6597 / 0.1197 | 21.1 | 6.1 | 22.8 | 22.8 (off +5bp) |
| 20 18:56:15 | 3656.5 | 39 | 2.39 | 9.19 | 0.6747 / 0.1251 | 21.1 | 6.1 | 22.8 | 22.8 (off +2bp) |
| 20 19:26:06 | 3657.2 | 40 | 2.39 | 9.20 | 0.6896 / 0.1308 | 21.1 | 6.1 | 22.8 | 22.8 (off +0bp) |
| 20 19:56:00 | 3657.4 | 41 | 2.37 | 9.18 | 0.6954 / 0.1305 | 21.1 | 6.1 | 23.0 | 23.0 (off +0bp) |
| 20 20:26:34 | 3656.3 | 42 | 2.51 | 9.25 | 0.6744 / 0.1177 | 21.1 | 5.4 | 23.0 | 23.0 (off +2bp) |
| 20 20:57:01 | 3656.8 | 43 | 2.49 | 9.25 | 0.6861 / 0.1207 | 21.1 | 5.4 | 23.4 | 23.4 (off +2bp) |
| 20 21:28:16 | 3657.6 | 44 | 2.51 | 9.25 | 0.7034 / 0.1275 | 21.1 | 3.2 | 23.6 | 23.6 (off +0bp) |
| 20 21:58:41 | 3656.5 | 45 | 2.55 | 9.27 | 0.6832 / 0.1132 | 21.1 | 3.2 | 23.8 | 23.8 (off +2bp) |
| 20 22:29:08 | 3658.8 | 46 | 2.81 | 9.40 | 0.7272 / 0.1408 | 21.1 | 3.1 | 23.8 | 23.8 (off -2bp) |
| 20 22:59:37 | 3656.9 | 47 | 2.96 | 9.48 | 0.6912 / 0.1177 | 21.1 | 3.1 | 23.4 | 23.4 (off +2bp) |
| 20 23:30:25 | 3667.3 | 49 | 6.20 | 11.10 | 0.8252 / 0.3012 | 21.1 | 3.1 | 25.4 | 25.4 (off +2bp) |
| 21 00:01:10 | 3672.2 | 50 | 6.82 | 11.41 | 0.8758 / 0.3901 | 21.4 | 7.7 | 23.4 | 23.6 (off +8bp) |

## 2. Each fill: logged fair vs fair recomputed from the posting tick

| fill ts (UTC) | strike | side | qty | px | logged fair (YES) | recomputed fair (YES) | posting tick | vol used % | booked edge |
|---|---|---|---|---|---|---|---|---|---|
| 20 21:13:01 | 3648 | Y | 5 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:14:16 | 3648 | Y | 7 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:16:16 | 3648 | Y | 5 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:18:16 | 3648 | Y | 57 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:20:16 | 3648 | Y | 45 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:22:16 | 3648 | Y | 10 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:28:16 | 3648 | Y | 2 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:38:16 | 3648 | Y | 13 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:40:16 | 3648 | Y | 51 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:42:41 | 3648 | Y | 5 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:52:41 | 3648 | Y | 3 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 21:58:41 | 3648 | Y | 24 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25 (realised 2.49, 43 bars) | +0.0961 |
| 20 23:59:10 | 3678 | N | 15 | 0.58 | 0.3012 | 0.3012 | 23:30:25 | 11.10 (realised 6.20, 49 bars) | +0.1188 |

## 3. Hourly-candle realised vol (gaps > 3700 s skipped)

| window end | window | vol % | hourly returns |
|---|---|---|---|
| gold, as of last candle 21 00:00Z | 48h | 7.65 | 48 |
| gold, as of last candle 21 00:00Z | 7d | 21.35 | 166 |
| gold, as of last candle 21 00:00Z | 30d | 28.76 | 710 |
| gold, as of posting tick 20 20:57Z | 48h | 5.41 | 47 |
| gold, as of posting tick 20 20:57Z | 7d | 21.14 | 165 |
| gold, as of posting tick 20 20:57Z | 30d | 28.78 | 706 |
| gold, as of posting tick 20 23:30Z | 48h | 3.12 | 47 |
| gold, as of posting tick 20 23:30Z | 7d | 21.08 | 165 |
| gold, as of posting tick 20 23:30Z | 30d | 28.72 | 709 |

## 4. Markout per fill vs independent values at +1 / +2 recorded steps (c per contract; + = value above our price)

Values: A = perp ref -> fair with candle 7d vol as of that step; B = interpolation of the two neighbouring rungs' mids; C = leave-one-out ladder fit (vol+offset fitted without this rung). Side-adjusted (NO value = 1 - YES).

| fill | rung | qty | px | +1 A | +1 B | +1 C | +2 A | +2 B | +2 C |
|---|---|---|---|---|---|---|---|---|---|
| 20 21:13:01 | 3648Y | 5 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:14:16 | 3648Y | 7 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:16:16 | 3648Y | 5 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:18:16 | 3648Y | 57 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:20:16 | 3648Y | 45 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:22:16 | 3648Y | 10 | 0.59 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 20 21:28:16 | 3648Y | 2 | 0.59 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 20 21:38:16 | 3648Y | 13 | 0.59 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 20 21:40:16 | 3648Y | 51 | 0.59 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 20 21:42:41 | 3648Y | 5 | 0.59 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 20 21:52:41 | 3648Y | 3 | 0.59 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 20 21:58:41 | 3648Y | 24 | 0.59 | +1.4 | +1.0 | -0.6 | -0.3 | +0.0 | -0.4 |
| 20 23:59:10 | 3678N | 15 | 0.58 | -1.9 | -5.0 | -4.1 | n/a | n/a | n/a |

| step | rung | value | qty-weighted markout c/ct | contracts |
|---|---|---|---|---|
| +1 | 3648Y | A | -0.10 | 227 |
| +1 | 3648Y | B | +1.16 | 227 |
| +1 | 3648Y | C | -0.92 | 227 |
| +1 | 3678N | A | -1.93 | 15 |
| +1 | 3678N | B | -5.00 | 15 |
| +1 | 3678N | C | -4.10 | 15 |
| +2 | 3648Y | A | -0.07 | 227 |
| +2 | 3648Y | B | +1.18 | 227 |
| +2 | 3648Y | C | -0.82 | 227 |

## 5. What the bot would have posted with a different vol input (inventory skew and adv margin taken as 0)

| rung / posting tick | vol input | vol % | fair of side | edge vs fill px (c) | what the bot does | contracts not filled at the fill px |
|---|---|---|---|---|---|---|
| 3648Y @ tick 20:57 | bot (bars+prior) | 9.2 | 0.6861 | +9.6 | posts 0.59 (edge 7.0c, touch bid 0.59 ask 0.60) | 0/227 |
| 3648Y @ tick 20:57 | candle 7d as of tick | 21.1 | 0.5822 | -0.8 | quote 0.50 < touch bid 0.59 - 2c: pulled | 227/227 |
| 3648Y @ tick 20:57 | candle 48h as of tick | 5.4 | 0.7971 | +20.7 | |fair-mid|>max_gap: rung skipped | 227/227 |
| 3648Y @ tick 20:57 | ladder vol, S=ref | 23.4 | 0.5739 | -1.6 | quote 0.49 < touch bid 0.59 - 2c: pulled | 227/227 |
| 3648Y @ tick 20:57 | ladder vol, joint fit | 23.4 | 0.5739 | -1.6 | quote 0.49 < touch bid 0.59 - 2c: pulled | 227/227 |
| 3648Y @ tick 20:57 | prior 16% (no blend) | 16.0 | 0.6092 | +1.9 | quote 0.53 < touch bid 0.59 - 2c: pulled | 227/227 |
| 3678N @ tick 23:30 | bot (bars+prior) | 11.1 | 0.6988 | +11.9 | posts 0.58 (edge 7.2c, touch bid 0.57 ask 0.59) | 0/15 |
| 3678N @ tick 23:30 | candle 7d as of tick | 21.1 | 0.6096 | +3.0 | quote 0.53 < touch bid 0.57 - 2c: pulled | 15/15 |
| 3678N @ tick 23:30 | candle 48h as of tick | 3.1 | 0.9675 | +38.7 | outside p_lo/p_hi | 15/15 |
| 3678N @ tick 23:30 | ladder vol, S=ref | 25.4 | 0.5920 | +1.2 | quote 0.51 < touch bid 0.57 - 2c: pulled | 15/15 |
| 3678N @ tick 23:30 | ladder vol, joint fit | 25.4 | 0.5920 | +1.2 | quote 0.51 < touch bid 0.57 - 2c: pulled | 15/15 |
| 3678N @ tick 23:30 | prior 16% (no blend) | 16.0 | 0.6418 | +6.2 | posts 0.56 (edge 7.5c, touch bid 0.57 ask 0.59) | 15/15 |

## 6. Inventory and resting orders (ledger data/accounts, read-only) and settlement scenarios

| position | qty | avg | ledger mark (bid) | cost $ | marked $ | unrealised $ |
|---|---|---|---|---|---|---|
| KXGOLDD-26DEC2117-T3648:Y | 227.0 | 0.59 | 0.74 | 133.93 | 167.98 | +34.05 |
| KXGOLDD-26DEC2117-T3678:N | 15.0 | 0.58 | 0.48 | 8.70 | 7.20 | -1.50 |

inventory cost $142.63, marked $175.18, unrealised +32.55; cash 4857.37

| resting order | side | qty | limit | notional $ | YES fair logged | posted |
|---|---|---|---|---|---|---|
| KXWTI-26DEC2118-T81.99:N | buy | 400 | 0.75 | 300.00 | 0.1272 | 21 00:18:13 |
| KXGOLDD-26DEC2117-T3678:N | buy | 576 | 0.52 | 299.52 | 0.3901 | 21 00:01:10 |
| KXWTI-26DEC2118-T81.49:N | buy | 491 | 0.61 | 299.51 | 0.3118 | 21 00:14:30 |

resting notional $899.03

Expected value of the gold positions at S=3684.5 $/oz, 21.6 h to close, under different vols:

| vol | % | expected settlement P&L of the gold inventory $ |
|---|---|---|
| bot vol at last tick | 11.4 | +81.01 |
| candle 7d (end of data) | 21.3 | +51.09 |
| ladder vol (joint, last snap) | 23.6 | +45.68 |
| candle 48h (end of data) | 7.7 | +88.19 |
| 30% | 30.0 | +33.42 |

Settlement P&L by gold close ($, no fees; Y wins if close > K, N wins if close <= K):

| gold close | P&L $ |
|---|---|
| 3600 | -127.63 |
| 3640 | -127.63 |
| 3650 | +99.37 |
| 3660 | +99.37 |
| 3670 | +99.37 |
| 3680 | +84.37 |
| 3700 | +84.37 |
| 3740 | +84.37 |

## 7. WTI leg: bars when the perp is closed and the vol they give

| tick (UTC) | perp open | ref $/bbl | bars | zero-return pairs | bar realised vol % | vol USED % | candle 7d % | candle 30d % | ladder vol S=ref % | ladder vol joint % |
|---|---|---|---|---|---|---|---|---|---|---|
| 19 23:36 | 0 | 81.11 | 1 | 0/0 | — | 34.00 | 30.9 | 43.0 | — | — |
| 20 02:39 | 0 | 81.11 | 7 | 6/6 | 0.00 | 17.00 | 30.9 | 43.0 | 24.4 | 25.0 |
| 20 05:41 | 0 | 81.11 | 13 | 12/12 | 0.00 | 17.00 | 30.9 | 43.0 | — | — |
| 20 08:46 | 0 | 81.11 | 19 | 18/18 | 0.00 | 17.00 | 30.9 | 43.0 | — | — |
| 20 11:48 | 0 | 81.11 | 25 | 24/24 | 0.00 | 17.00 | 30.9 | 43.0 | — | — |
| 20 14:50 | 0 | 81.11 | 31 | 30/30 | 0.00 | 17.00 | 30.9 | 43.0 | — | — |
| 20 17:55 | 0 | 81.11 | 37 | 36/36 | 0.00 | 17.00 | 30.9 | 43.0 | — | — |
| 20 20:26 | 0 | 81.11 | 42 | 41/41 | 0.00 | 17.00 | 30.9 | 43.0 | 24.6 | 24.2 |
| 20 20:57 | 0 | 81.11 | 43 | 42/42 | 0.00 | 17.00 | 30.9 | 43.0 | 25.6 | 24.4 |
| 20 21:28 | 0 | 81.11 | 44 | 43/43 | 0.00 | 17.00 | 30.9 | 43.0 | 25.0 | 25.0 |
| 20 21:58 | 0 | 81.11 | 45 | 44/44 | 0.00 | 17.00 | 30.9 | 43.0 | 26.8 | 26.4 |
| 20 22:29 | 0 | 81.11 | 46 | 45/45 | 0.00 | 17.00 | 30.9 | 43.0 | 27.4 | 26.6 |
| 20 22:59 | 1 | 81.03 | 47 | 45/46 | 1.93 | 17.96 | 30.9 | 43.0 | — | — |
| 20 23:30 | 1 | 81.09 | 49 | 45/48 | 3.16 | 18.58 | 30.9 | 43.0 | 32.8 | 32.8 |
| 21 00:01 | 1 | 81.11 | 50 | 45/49 | 3.16 | 18.58 | 30.1 | 43.0 | 33.0 | 33.0 |

WTI resting-order fairs reproduced from the 2-min tape at the order timestamp (bars for earlier slots, tape ref for the current slot):

| order | limit (NO) | logged YES fair | recomputed | vol used % | YES fair at candle-7d vol | YES fair at ladder vol (last snap) |
|---|---|---|---|---|---|---|
| KXWTI-26DEC2118-T81.99:N | 0.75 | 0.1272 | 0.1745 | 18.9 | 0.2763 (30%) | 0.2938 (33%) |
| KXWTI-26DEC2118-T81.49:N | 0.61 | 0.3118 | 0.3483 | 18.6 | 0.4029 (30%) | 0.4108 (33%) |

305 | 2229 | 2161 | [2148] |

Median vol each choice produced in this history, by series:

| series | prior | (a)~ | (b) | (c) |
|---|---|---|---|---|
| KXGOLDD | 16.0% | 21.1% | 29.8% | 31.2% |
| KXWTI | 34.0% | 35.0% | 41.8% | 46.3% |
| KXBRENTD | 30.0% | 33.5% | 40.6% | 76.7% |
| KXSILVERD | 30.0% | 38.6% | 57.1% | 59.6% |

