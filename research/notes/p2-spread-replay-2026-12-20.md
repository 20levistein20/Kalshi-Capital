# P2 spread replay: OU mean reversion on hourly perp candles, raw vs robust fit (2026-12-20)

Desk P2 (Energy spreads), quant research. **Read-only on the repo**: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or any other desk's files was edited, no orders were placed, no Kalshi account tool was called, nothing was committed. Every number below was printed by a script run in this session. The scripts live outside the repo, in `/tmp/claude-0/-home-claude-kalshi-capital/991f46ed-c488-5946-a81d-5188024502ab/scratchpad/`: `p2_spread_replay.py` (the replay), `verify_checks.py`, `verify_background.py`, `contam.py`, `diag_quotes.py`, `diag_run.py`, `build_note.py`; raw outputs are the `*.out` files next to them.

## 0. Bottom line

- **No evidence of a net edge, and no evidence against the mechanism either.** Across the 30-day candle cache the replay made 6 Brent-WTI round trips (2 raw fit, 4 robust fit; they are only 2 distinct episodes, 11-30/12-01 and 12-09/12-10), 0 crack trades (RBOB, diesel, 3-2-1) and 1 diesel-RBOB trade. **Every Brent-WTI trade lost net at every cost level, including the cheapest one (5 bps full spread + 12 bps fee per fill, 58 bps round trip for two legs).** Their gross (mid-to-mid) result was between -44 and +47 bps per trade, against a cost of at least 58 bps per trade. The only net-positive number in all tables is one diesel-RBOB trade at the 5 bps spread (+17 bps), which turns negative at 15 bps.
- **The sample is far too small to prove anything**: 1 to 4 round trips per variant, about 3 independent episodes in total. Read the tables as "what happened", not "what to expect".
- **Your backtester claim is not supported by the code or by a re-run** (section 4). `candle_snaps` never uses the 983 / 962 / 174 / 156 bps closed-book spreads: its median is taken only over bars with the open flag set, there are none for these four perps, so it falls back to a 5 bps full spread and `perp_cost_bps` is 29.0 bps per leg. The existing bot's 0 fills come from something else: the Referee retires it as idle on day 5.0 of the replay (11-25 00:00Z) when it has only 70 history bars against the 96 it needs to fit, and even with the idle rule switched off (in a scratch copy) it finds one |z| >= 2 bar in 30 days and never reaches the cost gate.
- **Surprise worth acting on**: the weekly mean of the Brent-WTI spread moves by up to 1.15 $/bbl between weeks (7.28, 8.43, 8.06, 7.28) while the within-week sd is about 0.3. The 7-day OU fit sees a 2-5 h half-life around a mean that itself drifts, so all six trades were stopped by the 3-half-life time stop (3 x 2-5 h = 6-16 h) before the spread had come back (section 2.4).

## 1. Method

**Data.** `data/cache/perp_candles.json` (Kalshi hourly candles, dict keyed by ticker, rows `[ts, open, high, low, close, volume]`). Candle `ts` is the **end** of the period (the adapter prefers `end_period_ts`; the weekend gap is Fri 22:00 -> Mon 00:00, i.e. the last candle ends at the Friday close and the next one covers the Sunday 23:00 reopen), so the close stamped `T` is known at `T`. Brent and WTI: 471 and 473 candles, 2026-11-20 00:00 to 2026-12-18 22:00 UTC (471 joint bars). RBOB and diesel: 148 candles each, 2026-12-10 16:00 to 2026-12-18 22:00 (143 joint bars with WTI). Contract sizes (`cs`) WTI 0.01, Brent 0.01, RBOB 1, diesel 1 (confirmed against the newest ledger snapshot, section 3.5); value of one barrel = `close / cs` for crudes and `42 x close / cs` for the products ($/gal).

**Spreads** (all in $/bbl, side +1 = long the spread, long the first-named side):

| variant | s | legs (dollar- or barrel-matched, as the bots do) |
|---|---|---|
| Brent-WTI | Brent - WTI | dollar-neutral: $1 long Brent, $1 short WTI (p2_brent_wti_ou.py sizes by notional) |
| RBOB crack vs WTI | 42 RBOB - WTI | 1 bbl RBOB vs 1 bbl WTI (p2_crack_ou.py barrel-matches) |
| Diesel crack vs WTI | 42 diesel - WTI | 1 bbl vs 1 bbl |
| 3-2-1 crack | (2 x 42 RBOB + 42 diesel - 3 WTI) / 3 | 2 bbl RBOB + 1 bbl diesel vs 3 bbl WTI |
| Diesel-RBOB | 42 diesel - 42 RBOB | 1 bbl vs 1 bbl |

**Rules, copied from `strategies/p2_spreads/p2_brent_wti_ou.py` (parameters converted from 30-minute bars to hours):**

- Fit on the trailing 168 joint hourly bars including the current bar (same 7-day span as the bot's n = 336 half-hour bars), at least 72 steps (the bot's min_bars = 96 half-hours is 48 h; the brief asked for 72). OLS of `ds = a + b s`; `phi = 1 + b`; half-life `ln2 / -ln(phi)`; `mu = -a / b`; stationary sd `sqrt(rv / (1 - phi^2))`; `z = (s - mu) / sd`. A fit is usable only if `b < 0`, `0 < phi < 1`, t-stat <= -1.5, and `|mu - mean(window)| <= 2 sd(window)` (the bot's own validity tests). The window is the last 168 *bars*; a weekend or an hour with no candle is one step, as in the bot.
- Entry: flat, usable fit, `2 <= |z| < 4`, half-life inside 2-120 h (bot: 4-240 half-hour bars), not from Fri 16:00 UTC, not in the 8 h cool-down after a non-profit exit. Signal and fill are at the same bar's close.
- Exit (checked from the bar after entry): flat from Fri 20:00 UTC (weekend flatten); fit lost; take profit when `side x z > -0.3` (the bot's one-sided rule: back to the mean or through it); stop when `-side x z > 4`; time stop when hold > 3 x the entry half-life (hours). Cool-down 8 h after stop / time stop / fit lost.
- **Fills**: candle close crossed by half the full spread (buy at close x (1 + S/2), sell at close x (1 - S/2)); **fee 12 bps of each fill** (`config/fund.json` `perps.fees.taker_bps`, printed in 3.5). Per-leg round trip = 2 x 12 + S = 29 / 39 / 54 / 84 bps for S = 5 / 15 / 30 / 60 bps; a two-leg trade pays about twice that (printed as "mean cost per trade" in Table 1).
- **P&L unit**: bps of *per-leg notional* (for a 3-leg trade, half the sum of the leg notionals), summed over trades, not compounded, no funding. "Gross" is mid-to-mid on closes with no fee and no spread. Win = net > 0.
- **Halves**: the evaluable span runs from the first bar that has a usable-length window (72 steps) to the last bar; the split is the midpoint in calendar time; a trade belongs to the half of its entry. The dates are printed in Table 2.
- **Cost gate** (information only): the bot refuses entries unless its expected gain `(1 - 0.3/|z|) x |s - mu|` (in bps of per-leg notional) is at least 1.1 x the round-trip cost of both legs. The replay does **not** apply it (so the trade list is the same at every cost level); the last column of Table 1 says how many of those trades the bot's gate would have let through at each cost level, and their net.
- **Robust variant (Brent-WTI only)**: first pass OLS on all steps; `MAD = median |residual - median residual|`; **drop every step with `|ds| > 6 x MAD`** from the regression and from the window mean/sd check; refit; and **refuse an entry on any bar whose own step into that bar is flagged** (the bar right after the jump). Everything else is identical to the raw variant. Only these two variants differ by this one switch; nothing else was tuned. The only things swept are the four spread levels and raw/robust.
- *Implementation note, disclosed.* My first implementation of the robust drop flagged steps by the size of their *residual* from the first-pass fit, not by `|ds|`. Looking at its fitted half-lives I saw it left the second half of the bad print in the window (my reading: the first-pass slope is itself poisoned by the print and predicts exactly such a rebound, so the +8.65 step has a small residual; I did not dig further), so windows from 11-25 to 11-30 still had a 0.3 h half-life. I switched to the literal rule above (`|ds| > 6 MAD`). I had seen that first version's P&L before switching (it is kept as `run_v1_residual_rule.out`): 3 round trips, 0 winners, net -148 / -209 / -299 / -479 bps at 5 / 15 / 30 / 60 bps. The switch was made on the fit-health evidence, but you should know I looked at both.

**What I did not model**: funding, depth and size-dependent slippage, partial fills, latency (signal and fill share a close, which is optimistic: live, the close is only known when the bar ends), the bot's `ctx.free_cash` / depth sizing, the stress gate, or any intra-hour path (a stop or take profit that triggered inside an hour is only seen at the next close).

## 2. Results

### 2.1 Key table (whole sample)

#### Table 1. Whole sample (net of 12 bps taker fee per fill + full spread per leg)

| Variant | spread/leg | round trips | win rate | gross bps | net bps | avg hold h | max single loss bps | mean gross / mean cost per trade | mean net/trade (se) | passes bot cost gate |
|---|---|---|---|---|---|---|---|---|---|---|
| Brent-WTI raw | 5 bps (RT/leg 29) | 2 | 0% | +77 | -39 | 9.0 | -28 | +38 / 58 | -20 (9) | 2 of 2, net -39 |
| Brent-WTI raw | 15 bps (RT/leg 39) | 2 | 0% | +77 | -79 | 9.0 | -48 | +38 / 78 | -39 (9) | 1 of 2, net -48 |
| Brent-WTI raw | 30 bps (RT/leg 54) | 2 | 0% | +77 | -139 | 9.0 | -78 | +38 / 108 | -69 (9) | 0 of 2 |
| Brent-WTI raw | 60 bps (RT/leg 84) | 2 | 0% | +77 | -258 | 9.0 | -138 | +38 / 167 | -129 (9) | 0 of 2 |
| Brent-WTI robust | 5 bps (RT/leg 29) | 4 | 0% | -16 | -249 | 11.0 | -102 | -4 / 58 | -62 (13) | 3 of 4, net -148 |
| Brent-WTI robust | 15 bps (RT/leg 39) | 4 | 0% | -16 | -329 | 11.0 | -122 | -4 / 78 | -82 (13) | 1 of 4, net -62 |
| Brent-WTI robust | 30 bps (RT/leg 54) | 4 | 0% | -16 | -450 | 11.0 | -152 | -4 / 108 | -112 (13) | 1 of 4, net -93 |
| Brent-WTI robust | 60 bps (RT/leg 84) | 4 | 0% | -16 | -691 | 11.0 | -212 | -4 / 169 | -173 (13) | 0 of 4 |
| RBOB crack vs WTI | 5 bps (RT/leg 29) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| RBOB crack vs WTI | 15 bps (RT/leg 39) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| RBOB crack vs WTI | 30 bps (RT/leg 54) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| RBOB crack vs WTI | 60 bps (RT/leg 84) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| Diesel crack vs WTI | 5 bps (RT/leg 29) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| Diesel crack vs WTI | 15 bps (RT/leg 39) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| Diesel crack vs WTI | 30 bps (RT/leg 54) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| Diesel crack vs WTI | 60 bps (RT/leg 84) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| 3-2-1 crack | 5 bps (RT/leg 29) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| 3-2-1 crack | 15 bps (RT/leg 39) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| 3-2-1 crack | 30 bps (RT/leg 54) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| 3-2-1 crack | 60 bps (RT/leg 84) | 0 | - | - | - | - | - | - | - | 0 of 0 |
| Diesel-RBOB | 5 bps (RT/leg 29) | 1 | 100% | +75 | +17 | 27.0 | +17 | +75 / 58 | +17 (n/a) | 1 of 1, net +17 |
| Diesel-RBOB | 15 bps (RT/leg 39) | 1 | 0% | +75 | -3 | 27.0 | -3 | +75 / 78 | -3 (n/a) | 1 of 1, net -3 |
| Diesel-RBOB | 30 bps (RT/leg 54) | 1 | 0% | +75 | -33 | 27.0 | -33 | +75 / 108 | -33 (n/a) | 1 of 1, net -33 |
| Diesel-RBOB | 60 bps (RT/leg 84) | 1 | 0% | +75 | -93 | 27.0 | -93 | +75 / 168 | -93 (n/a) | 1 of 1, net -93 |

Gross = mid-to-mid on candle closes. All P&L in bps of per-leg notional (sum over trades, not annualised, not compounded).

*(RT/leg = round-trip cost per leg in bps = 2 x 12 + S. "mean gross / mean cost per trade" is in bps of per-leg notional. "se" = standard error of the mean net per trade; with 2-4 trades it is not an interval.)*

### 2.2 First half versus second half

#### Table 2. First half vs second half (split at the midpoint of the evaluable span; trades assigned by entry time)

| Variant | spread/leg | half | span | round trips | win rate | gross bps | net bps | avg hold h | max single loss bps |
|---|---|---|---|---|---|---|---|---|---|
| Brent-WTI raw | 5 | 1st | 2026-11-25T03:00 -> 2026-12-07T00:30 | 0 | - | - | - | - | - |
| Brent-WTI raw | 5 | 2nd | 2026-12-07T00:30 -> 2026-12-18T22:00 | 2 | 0% | +77 | -39 | 9.0 | -28 |
| Brent-WTI raw | 15 | 1st | 2026-11-25T03:00 -> 2026-12-07T00:30 | 0 | - | - | - | - | - |
| Brent-WTI raw | 15 | 2nd | 2026-12-07T00:30 -> 2026-12-18T22:00 | 2 | 0% | +77 | -79 | 9.0 | -48 |
| Brent-WTI raw | 30 | 1st | 2026-11-25T03:00 -> 2026-12-07T00:30 | 0 | - | - | - | - | - |
| Brent-WTI raw | 30 | 2nd | 2026-12-07T00:30 -> 2026-12-18T22:00 | 2 | 0% | +77 | -139 | 9.0 | -78 |
| Brent-WTI raw | 60 | 1st | 2026-11-25T03:00 -> 2026-12-07T00:30 | 0 | - | - | - | - | - |
| Brent-WTI raw | 60 | 2nd | 2026-12-07T00:30 -> 2026-12-18T22:00 | 2 | 0% | +77 | -258 | 9.0 | -138 |
| Brent-WTI robust | 5 | 1st | 2026-11-25T05:00 -> 2026-12-07T01:30 | 2 | 0% | +26 | -90 | 12.5 | -48 |
| Brent-WTI robust | 5 | 2nd | 2026-12-07T01:30 -> 2026-12-18T22:00 | 2 | 0% | -43 | -159 | 9.5 | -102 |
| Brent-WTI robust | 15 | 1st | 2026-11-25T05:00 -> 2026-12-07T01:30 | 2 | 0% | +26 | -130 | 12.5 | -68 |
| Brent-WTI robust | 15 | 2nd | 2026-12-07T01:30 -> 2026-12-18T22:00 | 2 | 0% | -43 | -199 | 9.5 | -122 |
| Brent-WTI robust | 30 | 1st | 2026-11-25T05:00 -> 2026-12-07T01:30 | 2 | 0% | +26 | -190 | 12.5 | -98 |
| Brent-WTI robust | 30 | 2nd | 2026-12-07T01:30 -> 2026-12-18T22:00 | 2 | 0% | -43 | -259 | 9.5 | -152 |
| Brent-WTI robust | 60 | 1st | 2026-11-25T05:00 -> 2026-12-07T01:30 | 2 | 0% | +26 | -311 | 12.5 | -158 |
| Brent-WTI robust | 60 | 2nd | 2026-12-07T01:30 -> 2026-12-18T22:00 | 2 | 0% | -43 | -380 | 9.5 | -212 |
| RBOB crack vs WTI | all | both | 2026-12-15T19:00 -> 2026-12-18T22:00 | 0 | - | - | - | - | - |
| Diesel crack vs WTI | all | both | 2026-12-15T20:00 -> 2026-12-18T22:00 | 0 | - | - | - | - | - |
| 3-2-1 crack | all | both | 2026-12-15T21:00 -> 2026-12-18T22:00 | 0 | - | - | - | - | - |
| Diesel-RBOB | 5 | 1st | 2026-12-15T17:00 -> 2026-12-17T07:30 | 0 | - | - | - | - | - |
| Diesel-RBOB | 5 | 2nd | 2026-12-17T07:30 -> 2026-12-18T22:00 | 1 | 100% | +75 | +17 | 27.0 | +17 |
| Diesel-RBOB | 15 | 1st | 2026-12-15T17:00 -> 2026-12-17T07:30 | 0 | - | - | - | - | - |
| Diesel-RBOB | 15 | 2nd | 2026-12-17T07:30 -> 2026-12-18T22:00 | 1 | 0% | +75 | -3 | 27.0 | -3 |
| Diesel-RBOB | 30 | 1st | 2026-12-15T17:00 -> 2026-12-17T07:30 | 0 | - | - | - | - | - |
| Diesel-RBOB | 30 | 2nd | 2026-12-17T07:30 -> 2026-12-18T22:00 | 1 | 0% | +75 | -33 | 27.0 | -33 |
| Diesel-RBOB | 60 | 1st | 2026-12-15T17:00 -> 2026-12-17T07:30 | 0 | - | - | - | - | - |
| Diesel-RBOB | 60 | 2nd | 2026-12-17T07:30 -> 2026-12-18T22:00 | 1 | 0% | +75 | -93 | 27.0 | -93 |

### 2.3 Coverage and what blocked entries

#### Table 3. Coverage and what blocked entries

| Variant | bars | first fit bar | last bar | bars with a valid fit | bars with abs(z)>=2 (valid fit, flat) | entries | exits by reason | entry blocked by | fit invalid because | max abs z seen |
|---|---|---|---|---|---|---|---|---|---|---|
| Brent-WTI raw | 471 | 2026-11-25T03:00 | 2026-12-18T22:00 | 399 | 11 | 2 | {'time stop': 2} | {'half-life outside 2-120h': 3, 'cool-down': 6} | {'short': 72} | 3.27 |
| Brent-WTI robust | 471 | 2026-11-25T05:00 | 2026-12-18T22:00 | 354 | 15 | 4 | {'time stop': 4} | {'cool-down': 11} | {'short': 74, 't/phi': 43} | 3.29 |
| RBOB crack vs WTI | 143 | 2026-12-15T19:00 | 2026-12-18T22:00 | 71 | 0 | 0 | - | - | {'short': 72} | 1.5 |
| Diesel crack vs WTI | 143 | 2026-12-15T20:00 | 2026-12-18T22:00 | 55 | 0 | 0 | - | - | {'short': 72, 't/phi': 16} | 1.54 |
| 3-2-1 crack | 143 | 2026-12-15T21:00 | 2026-12-18T22:00 | 67 | 0 | 0 | - | - | {'short': 72, 't/phi': 4} | 1.34 |
| Diesel-RBOB | 148 | 2026-12-15T17:00 | 2026-12-18T22:00 | 76 | 1 | 1 | {'weekend flatten': 1} | - | {'short': 72} | 2.06 |

How to read it: "bars with a valid fit" counts bars with a usable OU fit; RBOB, diesel, 3-2-1 and diesel-RBOB only have 143-148 bars, so the 72-step minimum leaves 55-76 bars (about 3 trading days) on which a trade is possible, and the largest |z| any of them reached was 1.5 / 1.54 / 1.34 (cracks) and 2.06 (diesel-RBOB), against an entry threshold of 2.

### 2.4 Every round trip

#### Every round trip (net bps at spread/leg = 5 / 15 / 30 / 60)

| Variant | entry UTC | exit UTC | side | z0 | hl0 h | z at exit | hold h | reason | gross | net@5 | net@15 | net@30 | net@60 | exp. gain bps |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Brent-WTI raw | 12-09 19:00 | 12-10 02:00 | +1 | -3.25 | 2.0 | -2.20 | 7 | time stop | +30 | -28 | -48 | -78 | -138 | 93 |
| Brent-WTI raw | 12-10 11:00 | 12-10 22:00 | +1 | -2.08 | 3.6 | -0.86 | 11 | time stop | +47 | -11 | -31 | -61 | -121 | 70 |
| Brent-WTI robust | 11-30 04:00 | 11-30 13:00 | -1 | +2.15 | 2.8 | +1.56 | 9 | time stop | +10 | -48 | -68 | -98 | -158 | 65 |
| Brent-WTI robust | 11-30 21:00 | 12-01 13:00 | -1 | +2.83 | 5.2 | +1.91 | 16 | time stop | +16 | -42 | -62 | -93 | -153 | 122 |
| Brent-WTI robust | 12-09 12:00 | 12-09 19:00 | +1 | -2.01 | 2.0 | -3.29 | 7 | time stop | -44 | -102 | -122 | -152 | -212 | 50 |
| Brent-WTI robust | 12-10 03:00 | 12-10 15:00 | +1 | -2.31 | 3.7 | -1.52 | 12 | time stop | +1 | -57 | -78 | -108 | -168 | 72 |
| Diesel-RBOB | 12-17 17:00 | 12-18 20:00 | -1 | +2.06 | 11.8 | +1.28 | 27 | weekend flatten | +75 | +17 | -3 | -33 | -93 | 224 |

Reading the list:

- All 6 Brent-WTI trades ended on the **time stop** (7-16 h), none on a stop or a take profit. Their entry half-life estimates were 2.0-5.2 h, so the time stop sits at 6-16 h; the spread had not come back by then (z at exit between -3.29 and +1.91).
- The bot's own expected gain at entry was 50-122 bps; realised gross was -44 to +47 bps.
- The two raw trades (12-09 19:00 and 12-10 11:00) are the same episode as the robust 12-09 12:00 and 12-10 03:00 trades; the two 11-30 shorts exist only in the robust variant because the raw fit is blind then (2.5).
- The spread's weekly mean (excluding the one bad bar) by ISO week, printed by `verify_background.py`: W47 7.62 (23 bars), W48 7.28, W49 8.43, W50 8.06, W51 7.28, with within-week sd 0.28-0.36 (full table in 3.4). The 12-10 11:00 long was opened at z = -2.08 against a fitted mean of 8.33 (printed in 3.1); the spread then spent W51 at a mean of 7.28, so the trailing 7-day fit's "long-run mean" was the wrong anchor for that trade. With four weeks of data I cannot say whether a longer anchor would fix that; it is a hypothesis, not a result.

### 2.5 Raw versus robust: what the bad print does to the fit

`contam.py` fits every bar's trailing window both ways. The Brent print (11-24 22:00, -10.23% close to close, WTI +0.26% the same bar; spread +7.82 -> -1.52 -> +7.13 two hours later) is inside the window until 12-04 14:00:

```
bad print bar index 68 -> rolls out of the 168-bar window at bar index 236 12-04 14:00
raw    windows CONTAINING the print   valid fits 165 | hl median   0.4 h (min 0.2 max 9.0) | sd median 0.920 | bars |z|>=2: 0 | hl<2h: 164
raw    windows after it rolled out    valid fits 234 | hl median   8.5 h (min 1.7 max 19.7) | sd median 0.424 | bars |z|>=2: 19 | hl<2h: 14
robust windows CONTAINING the print   valid fits 163 | hl median   5.6 h (min 2.3 max 11.5) | sd median 0.431 | bars |z|>=2: 17 | hl<2h: 0
robust windows after it rolled out    valid fits 191 | hl median   8.1 h (min 2.0 max 24.1) | sd median 0.396 | bars |z|>=2: 21 | hl<2h: 2
```

So the raw fit is blind for about 9 days (11-25 03:00, the first evaluable bar, to 12-04 14:00): its median half-life is 0.4 h, the fitted sd 0.92 $/bbl (about double the clean 0.42), and not one bar reaches |z| >= 2. The robust drop restores the half-life (median 5.6 h, none below 2 h) and the sd (0.43), and with it two entries on 11-30 that the raw bot could not make. Both lost. **The robust fit fixes the measurement; it did not add profit.** The "refuse the bar after a flagged step" rule never fired: the two flagged steps are before the first evaluable bar, and no later bar's latest step exceeded 6 x MAD (0 bars, checked by hand in a separate loop too).

## 3. Checks on the replay itself

### 3.1 One trade recomputed by hand and the fit against numpy

`verify_checks.py` recomputes Brent-WTI raw trade 2 (12-10 11:00 -> 22:00) straight from the JSON with plain arithmetic (not the replay's functions), then re-fits the entry bar's window with `numpy.polyfit`:

```
=== (1) HAND RECOMPUTE of one trade straight from the JSON (no replay functions) ===
replay trade: 2026-12-10 11:00 -> 2026-12-10 22:00 side 1 z0 -2.075
closes: Brent in 0.8922 out 0.8884 | WTI in 0.8159 out 0.8086  (perp $/contract; cs=0.01)
qty Brent 1.12082 WTI -1.22564 contracts; gross $ = 0.004688 -> 46.88 bps of $1 per-leg notional
  spread  5 bps: price pnl 36.91 bps, fees 47.84 bps, net -10.93 bps | replay -10.93 bps
  spread 15 bps: price pnl 16.98 bps, fees 47.84 bps, net -30.86 bps | replay -30.86 bps
  spread 30 bps: price pnl -12.92 bps, fees 47.84 bps, net -60.76 bps | replay -60.76 bps
  spread 60 bps: price pnl -72.72 bps, fees 47.84 bps, net -120.56 bps | replay -120.56 bps
replay gross bps 46.88

=== (2) numpy cross-check of the OLS/OU fit at that trade's entry bar ===
window points 168 steps 167
replay : {'hl': 3.6238, 'mu': 8.3305, 'sd': 0.3376, 't': -3.7995}
numpy  : {'hl': 3.6238, 'mu': np.float64(8.3305), 'sd': 0.3376, 't': np.float64(-3.7995)}
z replay -2.0750  z numpy -2.0750  (s=7.6300)
```

By hand: 1.12082 contracts long Brent bought at 0.8922 x (1 + S/20000), sold at 0.8884 x (1 - S/20000); 1.22564 contracts short WTI at 0.8159 -> 0.8086; gross 46.88 bps; fees 12 bps x (entry + exit notional) of both legs = 47.84 bps; net at 5 bps spread -10.93 bps, equal to the replay's -10.93 to two decimals at all four spread levels. The fit matches numpy to four decimals.

### 3.2 No look-ahead

Truncating the data at a cut-off bar must not change any trade that was fully closed before it (fits use trailing bars only, decisions use the current close only). `verify_checks.py` does this at three cut-offs for both variants:

```
=== (3) LOOK-AHEAD test: truncate the data at several cut-off bars; every trade fully closed before the cut must be identical ===
cut 2026-12-08 14:00 robust=False: closed-before-cut trades full=0 truncated=0 identical=True
cut 2026-12-08 14:00 robust=True: closed-before-cut trades full=2 truncated=2 identical=True
cut 2026-12-11 18:00 robust=False: closed-before-cut trades full=2 truncated=2 identical=True
cut 2026-12-11 18:00 robust=True: closed-before-cut trades full=4 truncated=4 identical=True
cut 2026-12-16 19:00 robust=False: closed-before-cut trades full=2 truncated=2 identical=True
cut 2026-12-16 19:00 robust=True: closed-before-cut trades full=4 truncated=4 identical=True
```

### 3.3 Controls: the machinery trades a planted OU and loses on a random walk

Synthetic closes through the same code (Brent-WTI variant, 960 weekday hourly bars, planted OU spread with half-life about 6.6 h and sd about 0.35 versus a random-walk spread); this checks the plumbing, not the strategy:

```
=== (4) planted-OU control and random-walk control through the same machinery (synthetic closes; Brent-WTI variant) ===
ou   seed 1: bars 960 trades 7 gross +319 bps net@5 -86 bps wins(net)=4
ou   seed 2: bars 960 trades 4 gross +305 bps net@5 +73 bps wins(net)=3
ou   seed 3: bars 960 trades 9 gross +588 bps net@5 +66 bps wins(net)=7
walk seed 1: bars 960 trades 0 gross +0 bps net@5 +0 bps wins(net)=0
walk seed 2: bars 960 trades 1 gross +36 bps net@5 -22 bps wins(net)=0
walk seed 3: bars 960 trades 1 gross -37 bps net@5 -95 bps wins(net)=0
```

### 3.4 Your background numbers, re-measured

```
joint Brent/WTI bars: 471 11-20 00:00 -> 12-18 22:00
all bars, raw                                        steps 470  b -0.3629  hl   1.54 h  t -10.19  mu 7.738  sd(stationary) 0.722  sd(level) 0.720
bad print bar 11-24 22:00 spread before/at/after: 7.82 -1.52 7.13 (next bar 11-25 00:00 )
Brent close-to-close -10.23%, WTI same bar 0.26%
drop the single bad bar 11-24 22:00                  steps 469  b -0.0490  hl  13.79 h  t -3.45  mu 7.747  sd(stationary) 0.578  sd(level) 0.580
steps with |ds|>3 $/bbl: [('11-24 22:00', -9.34), ('11-25 00:00', 8.65)]
raw series, drop the two outlier steps from the regression steps 468  b -0.0488  hl  13.87 h  t -3.48  mu 7.777  sd(stationary) 0.571  sd(level) 0.720
median |ds| 0.100  MAD of ds 0.100  99th pct |ds| 0.576  max |ds| 9.340
steps by gap length (h): {1: 446, 2: 15, 3: 4, 4: 1, 50: 3, 52: 1}
mean of s by calendar week (excl bad bar):
   2026-W47 n  23 mean 7.62 sd 0.29 min 7.02 max 8.24
   2026-W48 n 108 mean 7.28 sd 0.28 min 6.70 max 7.92
   2026-W49 n 113 mean 8.43 sd 0.30 min 7.46 max 9.03
   2026-W50 n 113 mean 8.06 sd 0.36 min 7.36 max 9.10
   2026-W51 n 113 mean 7.28 sd 0.32 min 6.77 max 8.06

Contract sizes in the newest ledger snapshot (read-only):
snaps/2026-12-20/2229.json.gz {'KXBRENTFUTURE': 0.01, 'KXDIESELFUTURE': 1.0, 'KXRBOBFUTURE': 1.0, 'KXWTIFUTURE': 0.01}
config taker/maker bps: {'_doc': "bps of notional per fill. Kalshi's perps fee schedule (CFTC filings 2026; help.kalshi.com 'Fees'): tiered by 30-day volume, base tier 0 taker 12 bps / maker 2 bps; energy and FX perps carry fees (Oct 2026 filing). A new paper account sits in tier 0, so we charge tier 0. Re-verify monthly.", 'taker_bps': 12.0, 'maker_bps': 2.0}
```

Your figures reproduce: all 471 bars give a 1.54 h half-life (t -10.19) because of the bad bar; without it 13.8 h, t -3.45, mean 7.75, sd 0.578. The whole-sample sd of 0.58 is mostly week-to-week level movement (the weekly means above), not noise around a fixed mean.

### 3.5 Contract sizes and fee

The printed `cs` of the newest ledger snapshot and `perps.fees` from `config/fund.json` are the last two lines of 3.4 (cs: Brent 0.01, WTI 0.01, RBOB 1.0, diesel 1.0; taker 12 bps, maker 2 bps).

## 4. The candle-backtester finding: your explanation is not what happens

Claim to verify: `scripts/backtest.py --mode candles` gives 0 fills because `candle_snaps` quotes candles at close +- half of the median spread in `data/meta/perp_bars.json` (the closed weekend book: Brent 983 bps, RBOB 962, WTI 174, diesel 156), so `perp_cost_bps` never clears the bot's hurdle.

**The spreads you quote are real, but the backtester does not use them.** Exact lines (`scripts/backtest.py`):

```
157:         sps = sorted(r[3] for r in bars.get(t, []) if len(r) > 3 and r[3] and r[4])
158:         half_frac = None
159:         for ts, o, h, l, cl, v in rows:
160:             if cl is None:
161:                 continue
162:             if half_frac is None:
163:                 half_frac = (sps[len(sps) // 2] / cl / 2.0) if sps else 0.00025
164:             half = cl * half_frac
165:             by_ts.setdefault(ts, {})["P:" + t] = {
166:                 "id": "P:" + t, ... "bid": round(cl - half, 6), "ask": round(cl + half, 6),
```

`engine/perptape.py` writes each bar as `[slot, mid, ref, spread, open]` (lines 50-53: `... sp, int(bool(q.get("open")))]`), so `r[3]` is the absolute spread and **`r[4]` is the open flag**. Line 157 keeps only bars with `r[4]` truthy, i.e. only bars recorded while the perp was *open*. All 47 bars of Brent, WTI, RBOB and diesel in the ledger have `r[4] = 0` (they were recorded on the closed weekend book), so `sps` is empty and line 163 takes the fallback `0.00025`: a half-spread of 2.5 bps, a **full spread of 5 bps**. `engine/sdk.py` lines 272-279 then give `perp_cost_bps = 2 x taker_bps + (ask - bid) / mid x 1e4`, i.e. 2 x 12 + 5 = 29 bps per leg. Printed by `diag_quotes.py` on a scratch copy of the repo (the 983/962/174/156 figures are the bar medians the filter throws away; 0 of 47 rows pass the filter):

```
steps 716
KXBRENTFUTURE quotes 471 spread bps min/max 4.988 5.012 cost_bps(2*fee+spread) 29.009 cs 0.01
KXWTIFUTURE quotes 473 spread bps min/max 4.987 5.013 cost_bps(2*fee+spread) 29.001 cs 0.01
KXRBOBFUTURE quotes 148 spread bps min/max 4.996 5.004 cost_bps(2*fee+spread) 28.997 cs 1.0
KXDIESELFUTURE quotes 148 spread bps min/max 4.997 5.003 cost_bps(2*fee+spread) 28.998 cs 1.0
KXBRENTFUTURE bars 47 open-flag rows 0 median abs spread (all rows) 0.08879999999999999 => bps of bar mid 982.8 | rows passing backtester's `r[3] and r[4]` filter: 0
KXWTIFUTURE bars 47 open-flag rows 0 median abs spread (all rows) 0.014000000000000012 => bps of bar mid 173.8 | rows passing backtester's `r[3] and r[4]` filter: 0
KXRBOBFUTURE bars 47 open-flag rows 0 median abs spread (all rows) 0.22940000000000005 => bps of bar mid 962.0 | rows passing backtester's `r[3] and r[4]` filter: 0
KXDIESELFUTURE bars 47 open-flag rows 0 median abs spread (all rows) 0.0524 => bps of bar mid 155.8 | rows passing backtester's `r[3] and r[4]` filter: 0
```

The bot's hurdle is `margin 1.1 x (ca + cb)` = 1.1 x (29.009 + 29.001) = 63.8 bps; the expected gain of a z = 2-3 Brent-WTI entry on a clean fit is 50-120 bps (Table 2.4), so the cost gate is not what stops it. In fact **the gate was never reached**: instrumenting a scratch copy of the bot (`p2_brent_wti_ou_diag.py`, in `repo_copy/` in the scratchpad, never in the repo) logged zero "gate" events in the pristine run and in the idle-rule-off run.

**What actually produces 0 fills** (all runs in a scratch copy of the repo, `/tmp/claude-0/-home-claude-kalshi-capital/991f46ed-c488-5946-a81d-5188024502ab/scratchpad/repo_copy`, since `backtest.py` writes `research/backtests/<stem>.json`; the repo's own `research/backtests/p2_brent_wti_ou.json` was already modified by someone else before I started and I did not run the backtester in the repo):

1. **Retired by the Referee on day 5.** The replay runs the daily referee. `fund/referee.py:47-48`: `if age >= R.QUANT_IDLE_DAYS and now - last >= R.QUANT_IDLE_DAYS * DAY and not a.get("pos") and not a.get("orders"): out.append((bid, "idle", ...))`, with `fund/risk.py:29: QUANT_IDLE_DAYS = 5`. In the replay (status printed whenever it changes, plus a few fixed indices):

```
0 11-20 00:00 nperps 9 Brent True WTI True ('active', None, None, False, [])
1 11-20 01:00 nperps 9 Brent True WTI True ('active', None, None, False, [])
69 11-22 21:00 nperps 2 Brent False WTI False ('active', None, None, False, [])
70 11-22 22:00 nperps 2 Brent False WTI False ('active', None, None, False, [])
71 11-22 23:00 nperps 2 Brent False WTI False ('active', None, None, False, [])
72 11-23 00:00 nperps 9 Brent True WTI True ('active', None, None, False, [])
120 11-25 00:00 nperps 9 Brent True WTI True ('retired', None, None, False, [])
300 12-02 13:00 nperps 9 Brent True WTI True ('retired', None, None, False, [])
```

   The bot is `retired` from step 120 = 2026-11-25 00:00Z, exactly 5.0 days after the first step. Everything after that is a dead bot; the 716 "steps" of the output are mostly empty.
2. **It could not have traded in those 5 days anyway.** In the backtester the bot's `ctx.perp_hist(..., "bars")` history is only what the replay itself has recorded (one bar per hourly step), and the candle feed has no bars on the weekend (steps 69-71 show only 2 perps), so by day 5 there are 70 joint bars; `fit_` needs `min_bars` = 96 (the diag run printed `nser` up to 70) so it never fits. (Live, the bot also reads only `res="bars"`, i.e. the engine's own 30-minute bars, not the hourly candles, so it needs 96 engine bars too: the ledger held 47 on 12-20. `PerpHistory` has a `"hourly"` resolution that stitches the 30-day candles, but this bot does not use it.)
3. **Units.** The strategy's parameters are in 30-minute bars; the candle replay feeds hourly bars, so `n = 336` is a 14-day window and `hl_min = 4` is 4 hours, not 2.
4. **Even with the referee's idle rule switched off in a scratch copy (`QUANT_IDLE_DAYS = 999`) it still has 0 fills**: 
```
bot ticks 471 valid fit 376 |z|>=2 with valid fit 1
   2026-12-15 21:00:00+00:00 z -2.37 hl 1.17 bars (bot hl_min=4)
gate/size events: 0
```
   (`valid fit` 376 of 471 bars; the single |z| >= 2 bar has a fitted half-life of 1.17 bars, below `hl_min = 4`, because the bad print is still inside the 14-day window.)

**Where your instinct is right**: the closed-book quotes are 983 / 174 / 962 / 156 bps wide and they would price the bot out of any weekend entry. But live, `on_tick` returns before that point whenever `qa.open` / `qb.open` is false, and the backtester's `candle_snaps` never reads them. SPREADMR-203.md (the robust-fit mutant of P2-01, status gated) repeats the closed-weekend-spread explanation in its "candles mode" bullet; that bullet is wrong in the same way and should be corrected by its author.

**Consequence for evidence**: `--mode candles` for these perps is not a test of the strategy at all; "0 fills" says nothing about the spread. The sweep in section 2 replaces it, and its cost levels (5-60 bps) are assumptions: **the ledger contains no open-book spread observation for Brent, WTI, RBOB or diesel** (`perp_tape.json` `_spread` has only gold and silver; the ledger starts on a weekend), so 5 bps is the backtester's guess, not a measurement.

## 5. What this does and does not prove

Proves (to the extent a replay on one month can):
- On these hourly closes, at the bot's own thresholds, a 2-5 h half-life reversion with a 2-sigma entry and a 3-half-life time stop gross -44 to +47 bps per trade. That cannot pay 58 bps (two legs at the cheapest cost level) and does not come close at 15-60 bps. **The edge per trade is smaller than the round-trip cost, at the horizon the fit chooses.**
- A single Brent print can blind the raw 168-bar fit for about 9 days (zero bars with |z| >= 2), which the robust drop repairs; the repair gives more trades, not better trades.
- The code path is internally consistent (hand-recomputed trade, numpy fit, truncation test, planted-OU control).
- The existing candle backtest's zero fills are caused by the idle retirement and warm-up, not by the closed-book spread.

Does not prove:
- **That the strategy has no edge.** 1-4 trades per variant, 3 independent episodes, all within one 4-week regime in which the spread's weekly mean moved by about 1 $/bbl. A net-negative result of that size is what costs alone would give; it does not estimate a population mean.
- Anything about the cracks (RBOB/diesel history is 6.5 trading days, 55-76 evaluable bars, no |z| >= 2) or the 3-2-1.
- Anything about real fills: spreads in the sweep are assumed, there is no depth model, no funding, and fills are at the signal bar's close.
- That the robust rule is better: it was not specified before seeing results beyond the choice of 6 x MAD, it flags legitimate large moves as well, and its only effect here was extra losing trades.
- The "first half / second half" split: halves contain 0-2 trades each (Table 2).

## 6. Recommendation

1. **Do not size up or claim edge on the Brent-WTI bot from this evidence.** At every cost level in the sweep every Brent-WTI trade is net negative; even at the 5 bps spread the gross is below the cost on all 6.
2. **Treat the robust fit as a measurement fix, not an alpha source** (it is what SPREADMR-203's mutant is): it is worth having because a single print otherwise disables the bot for about 9 days, but it should not be seated on a P&L argument. Judge it only on live paper round trips against its parent over the same period, with the pre-declared kill conditions in that idea file.
3. **Measure the real open-book spread before more spread work.** The first open-hours snapshots (from Sun 23:00Z) will give the actual S for Brent, WTI, RBOB and diesel. Re-run `p2_spread_replay.py` with it in place of the 5-60 sweep (one line, `SPREADS`). Even at S = 5 bps a two-leg trade costs about 58 bps, above the best gross trade here (+47), so the structural question is the horizon: costs are per trade, so a reversion with a longer half-life and a larger |s - mu| in bps amortises them better. That is a hypothesis to test on the next four weeks of candles as a pre-registered hold-out, not on this month (I did not test it: only the four spread levels and raw/robust were varied).
4. **Cracks and the 3-2-1**: do not seat or conclude anything until the RBOB/diesel candle history reaches about 30 days (the daily backfill keeps a 30-day window; if the history keeps starting at 2026-12-10 as it does in this cache, that is about 2027-01-09), and re-run this replay then.
5. **Engineering request (not mine to make, I cannot edit `scripts/` or `fund/`):** (a) the candle/snaps replay should pre-seed the bot's bar history from the candles (the live engine stitches 30 days of candles via `PerpHistory`) and either skip the daily referee or exclude the idle rule, otherwise every perp bot with `min_bars` above a few days reports 0 fills regardless of the strategy; (b) `scripts/backtest.py:157` should not gate on `r[4]` silently: print which spread it used so that "5 bps fallback" is visible; (c) the docstring line "quoted at close +- half the median live spread from data/meta/perp_bars.json (or 5 bps)" should say that closed-book bars are excluded.
6. Correct the "closed weekend spread" statement in `research/ideas/SPREADMR-203.md` (author's file; I did not touch it).

## 7. Reproduce

```
cd /tmp/claude-0/-home-claude-kalshi-capital/991f46ed-c488-5946-a81d-5188024502ab/scratchpad
PYTHONDONTWRITEBYTECODE=1 python3 p2_spread_replay.py        # tables.md, trades.md, results.json, trades.json
PYTHONDONTWRITEBYTECODE=1 python3 verify_checks.py           # hand recompute, numpy, truncation, controls
PYTHONDONTWRITEBYTECODE=1 python3 verify_background.py       # OU on the 30-day series, weekly means, cs and fee
PYTHONDONTWRITEBYTECODE=1 python3 contam.py                  # raw vs robust fit while the print is in the window
PYTHONDONTWRITEBYTECODE=1 python3 diag_quotes.py ; python3 diag_run.py   # backtester finding (scratch copy repo_copy/)
```

The scratchpad is session-local and may be cleared; copy the scripts out if they are to be kept. `p2_spread_replay.py` only reads `data/cache/perp_candles.json`.

