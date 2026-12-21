# P6-02 Gold/silver ratio reversion: blind or patient? (2026-12-21, quant P6)

Script: `research/notes/code/p6_ratio_funnel.py` (read-only on `data/`, stdlib only; prints every number below).
Data: `data/meta/perp_bars.json` (engine 30-min bars), `data/cache/perp_candles.json` (715 hourly candles, 2026-11-21 01:00 to 2026-12-21 00:00 UTC, gold and silver aligned), `data/meta/perp_tape.json` (`_spread`), `config/fund.json` (perps.fees.taker_bps = 12).
Bot seated 2026-12-20 ~20:49 UTC (`born` 1797799741 in `data/accounts/P6-02.json`), so it has run about 3.5 h / 7 slow ticks. 0 fills, 0 rejects, 0 errors, `mem` empty.

## 1. Verdict

**Blind today, then patient and without demonstrated edge.**
- The first gate is `min_bars` (L46). The live call `ctx.perp_hist(..., res="bars", n=480)` returns only what the engine has recorded since the relaunch. That is 50 bars (2026-12-19 23:30 to 2026-12-21 00:00), not 480. The bot needs 96, so it is 46 bars short and every tick returns at L47. Bar 96 lands at 2026-12-21 23:00 UTC.
- The data path is the cause, not the threshold. The same function with `res="hourly"` would already hold 715 bars of 30-day history. The bot never reads it.
- Even with `min_bars` waived, the 50-bar fit fails the next screen: half-life 7.7 bars, t-stat -0.85 against `adf_t` -1.0 (L119), so it would still return.
- After the history fills, the funnel is thin but not empty (section 3). The edge is not shown to survive costs (section 4).

## 2. Every condition on the path to an order (strategy file lines)

| # | Condition | Line | Live state |
|---|---|---|---|
| 1 | both perps quoted | 69 | pass |
| 2 | both mids non-null | 75 | pass |
| 3 | flat book (no orphan or open pair) | 81-111 | pass (no positions) |
| 4 | both `open` flags set | 113 | pass (all 100 bar rows have open=1) |
| 5 | `hours_to_weekend >= no_entry_hours` (6 h), i.e. not inside Fri 16:00 to Sun 23:00 UTC | 113, 33-38 | pass now (Sun 23:xx to Mon 00:19 UTC); blocks ~32% of the hours of a week |
| 6 | **history `len(ratio) >= min_bars` (96)** | 46-47 | **FAIL: 50 of 96 bars** |
| 7 | AR(1) slope b < 0 and the fit is valid | 59 | pass (b < 0 on the 50 bars; the fit is valid) |
| 8 | half-life in [hl_min 3, hl_max 300] bars | 119 | pass (7.7) |
| 9 | t-stat of b <= adf_t -1.0 | 119 | would FAIL on the 50-bar fit (-0.85) |
| 10 | `abs(z) >= z_in` (2.0) | 122 | not reached |
| 11 | both legs' `perp_cost_bps` not None | 124-126 | pass (books are two-sided) |
| 12 | `(abs(z) - z_out) * sd / r * 1e4 >= hurdle_mult * (cg + cs)` | 127-129 | hurdle = 1.5 x 51.4 = **77.2 bps**; not reached |
| 13 | `n_usd = min(2500 * size_mult, 0.45 * free_cash) >= 100` and not `limits.blocked` | 130-133 | free_cash ~5,000 gives 2,250; not reached |
| 14 | legs fill (50% depth rule) | broker | not reached |

Two further facts:
- The Referee retires a quant bot with 0 fills for `QUANT_IDLE_DAYS` = 5 (`fund/risk.py:29`, `fund/referee.py:47`). P6-02 is therefore retired around 2026-12-25 20:49 UTC if it is still idle. Only about 4 days of that clock remain after bar 96 arrives.
- `perp_cost_bps` uses the config fee of 12 bps per fill, not the 10 bps in the idea file (`engine/sdk.py:272-279`). Per leg it is 2 x 12 + spread. Gold is 24 + 1.4 = 25.4 bps and silver is 24 + 2.1 = 26.1 bps, so the pair costs **51.4 bps** of leg notional. The idea file's "40-45 bps" is low.

## 3. The ratio over the last 30 days (hourly closes)

- Ratio (price per contract, scale-free): min 0.800, mean 0.844, max 0.892 (underlying about 80 to 89). The 30-day range is 11.5%, and the last value is 0.848.
- Time steps: 710 consecutive 1-hour steps, 1 gap of 3 h and 3 gaps of 2 h. The market is effectively 24/7 here, so the AR(1) uses only the 710 clean 1 h steps (weekends are not excluded).
- **AR(1) of the log-ratio (hourly):** b = -0.0145, t = -2.26, **half-life 47.5 h**. First half 42.7 h (t -1.6), second half 42.7 h (t -2.0). One-hour step sd is 34 bps and the stationary sd about 2.0%.
- The half-life depends strongly on the window. The bot's own fit gives 17.6 h on the last 240 h and 60.4 h on the last 480 h. The 10th, 50th and 90th percentiles over the 30 days are 6.0, 25.4 and 59.7 h (240 h window).
- The mean-reversion evidence is borderline: t -2.3 on the full sample, with the OU screen passing in 394 of 452 fit-ok hours.
- Current bot-style z (candles): -1.08 on a 240 h window and +0.32 on a 480 h window. Neither is near |z| = 2.

### Funnel counts per condition (hours replayed over 30 days; hours are autocorrelated, so read each count as episodes, not independent trades)

| Condition | Live-equivalent (240 h window, min 48 h, hl 1.5-150 h) | Harness convention (480 h, min 96 h, hl 3-300 h) |
|---|---|---|
| hours replayed | 715 | 715 |
| pass history length | 668 | 620 |
| blocked by weekend no-entry window | 216 (32%) | 216 |
| fit valid (b < 0) | 452 | 404 |
| half-life band | 438 | 404 |
| t-stat <= -1.0 | 394 | 392 |
| **abs(z) >= 2.0** | **16** | **8** |
| cost hurdle (77.2 bps) | 15 | 8 |
| entries (hours) | 15 | 8 |

- Reading the table: of 394 hours that pass every statistical screen, |z| >= 2 occurs in 16 (4.0%) under the live-equivalent window. Of those, 15 clear the cost hurdle.
- The 15 qualifying hours come from the 4 trade episodes in section 4, the first three in the first 2 days of data (warm-up, 48 h window). The harness-convention 8 are one episode, 12-14 to 12-15 at z = 2.0 to 2.13.
- The cost hurdle is not binding. At the median stationary sd of 154 bps, |z| = 2 gives 247 bps gross against the 77 bps hurdle. The hurdle needs only |z| >= 0.9. **`z_in` is the binding gate.**
- The z distribution (fit-ok hours, live-equivalent) has p95 1.93 and max 3.46. The share at or above 1.5 is 15.7%. The naive rolling z over 240 h is at or above 2 in 8.4% of hours, which shows how much the OU screen and weekend window thin it.
- Expected entry cadence is roughly 1 to 3 episodes per 30 days, so at most 2 to 5 round trips by the Referee's idle date. The bot's own kill rule needs 40 round trips, which is unreachable at this rate.

## 4. Reversion size against round-trip cost

Gross at a fill is (|z| - 0.4) x sd / r. At the median sd of 154 bps and z = 2 that is **247 bps**, against **51.4 bps** cost. That looks like a 4.8x cushion on paper.

Applying the bot's own exit rules to the 4 live-equivalent entry episodes, using hourly closes and the entry-frozen mu and sd. The 4 trades are a small in-sample sample, run once with no tuning:

| Entry (UTC) | z at entry | Exit reason | Hold (h) | Net bps after 51.4 cost |
|---|---|---|---|---|
| 11-23 00:00 | -3.46 | mean reached | 2 | +49.7 |
| 11-23 15:00 | -3.29 | time stop | 8 | -20.2 |
| 11-24 16:00 | +2.26 | time stop | 14 | -123.2 |
| 12-10 21:00 | +2.13 | weekend flat | 24 | -108.4 |

- Net sum **-202 bps** over 4 trades, 1 win out of 4.
- Gross per trade is about +1 bp (net sum + 4 x 51.4 = +3.6 bps). Realised reversion is about 1 bp against the 247 bps the model expects at entry.
- Two of the four exits were time stops: the entry-frozen sd (z of 2 to 3.5 on a 10-day window) reverts on a ~47 h half-life, so reaching z 0.4 from 2 takes about 110 h. That is longer than 3 half-lives of the 6 h to 17.6 h fits used in the time stop. The weekend flat at Fri 20:00 cuts holds that would otherwise complete.
- With n = 4, none of this is a statistical rejection. It is only the sign of the evidence, and it points the wrong way.

## 5. Backtests (`scripts/backtest.py`, no `--params` variants run)

| Mode | Steps | Fills | P&L | Out-of-sample half |
|---|---|---|---|---|
| sim#0 | 480 | 0 | 0 | 0 fills |
| sim#1 | 480 | 30 | +123.36 (planted OU, plumbing only) | +105.41 on 22 fills |
| snaps | 49 | 0 | 0 | 0 fills |
| candles | 716 | 0 | 0 | 0 fills |

- snaps has 49 steps against `min_bars` 96, so it can never fit. This reproduces the live block.
- candles reports `status: retired`, 0 rejects, 0 errors. My replay of the same convention finds 8 qualifying hours, but the first falls at hour 567 of 716, after about 24 days. The Referee's idle rule (5 days with 0 fills) is a consistent explanation for the backtest bot being retired before it, but I did not confirm the retirement reason in the harness. Treat "0 fills in candles" as inconclusive, not as evidence of no signal.
- Running the backtest rewrote `research/backtests/p6_gold_silver_ratio.json` (the tool's own output). I edited no strategy file.

## 6. Recommendation

**No edge after costs; retire P6-02.** It is blind today. The one-line repair, `res="bars"` to `res="hourly"` at L42-43, would unblock it, but the numbers do not support seating it as is:
- gross reversion captured is about +1 bp per round trip against 51.4 bps cost (4 trades in-sample);
- the log-ratio half-life of 47.5 h (t -2.3) is too long for a 6 h, Friday-flat holding window, and it changes by 3.4x between windows (17.6 h to 60.4 h);
- the expected cadence is 1 to 3 entries per 30 days, so the bot's own kill test (40 round trips) can never be met;
- the Referee will retire it on the 5-day idle rule around 2026-12-25 20:49 UTC anyway.

If the PM prefers a repair before retiring, the single change is `res="bars"` to `res="hourly"` on the two `perp_hist` calls. It yields about 8 to 15 qualifying hours in 30 days (1 to 3 episodes). It is a data-path fix, not a parameter, and no variant of `z_in` or `hurdle_mult` changes the conclusion above because the cost hurdle (|z| >= 0.9) is not what blocks entries.

Not tested: 30-min resolution (only hourly closes exist before 2026-12-19), funding (00/08/16 UTC), and depth-limited partial fills.
