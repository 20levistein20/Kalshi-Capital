---
id: CRACK-209
title: P2-04 "fit lost" exit (first live trade -$29.69, ~$10.7 fees): flicker or persistent, which fit_ condition, and does a frozen entry fit for up to N=4 fit-less ticks help? - NO SUPPORT, the live event was persistent and the frozen fit lost $10.68 more; no mutant written
family: crack
desk: P2
mandate: P2
author: "Quant P2 subagent (Sonnet), bell A, 2026-12-23"
status: killed                 # no support under the pre-registered rule; no mutant written (see Results)
claimed_by: null
created: 2026-12-23
---

## PRE-REGISTRATION (written before any replay of this study was run; section "Results" is appended after)

### Question
P2-04's first trade (diesel long / WTI short, entered 2026-12-23 07:35Z at z=-2.06, `data/fills/2026-12-23.jsonl`)
closed 14:12Z with tag "fit lost": `fit_` returned None on one tick and `on_tick` flattens at taker cost with
reason "fit lost" (m1 lines `if z is None: reason = "fit lost"`). Net -$29.69 of which about $10.7 fees (4 fills x 12 bps).
(1) Across all replayable ticks, how many ticks after an entry does fit_ return None, how often is a fit-less tick
followed by a valid tick while a position is held (flicker) versus a persistent loss, and which fit_ condition causes it?
(2) Does ONE change help: keep the entry-time fit (mu, sd, hl) frozen for management when fit_ is None and exit on the
other rules (take profit, stop z, time stop), or after N=4 consecutive fit-less ticks?

### Hypothesis and mechanism
A fit that goes invalid for one tick is a validity flicker (a statistic such as the OLS t, or |mu - sample mean| vs 2 sample
sd, hovering at its threshold on an overlapping 336-bar window that moves by one bar per tick), not evidence that the crack
has stopped reverting. The parent pays the whole round trip (2 x 12 bps fee + 2 legs' spread) to leave. The counterparty
for the trade itself is unchanged from P2-04's THESIS (outright product and crude flow that ignores the margin); this
idea changes only the exit plumbing, so it creates NO new edge and any lift is a plumbing fix, not proven alpha.

### Data and instrument (all read-only)
- D30: engine 30-minute bars `data/meta/perp_bars.json` (178 bars per ticker, Sat 12-19 23:30Z .. Wed 12-23 16:00Z);
  each slow tick = one bar slot, quotes rebuilt from the slot's bar row (bid/ask = mid -+ bar spread/2), bars <= the slot only.
- DH: hourly candles `data/cache/perp_candles.json` (diesel/RBOB 197 candles from 12-10 16:00Z; WTI 496), converted to
  bar rows [label, close, close, spread, open]; label = END of the hour (feasibility note section F: candle label L matches the
  bar at L-1800 s), so the close is known at label L. Spread = the ticker's median open-bar spread fraction from
  perp_bars.json x close (exactly the backtester's candle convention). Labels on Saturday, Sunday and 23:00Z are CLOSED hours:
  open=0 and spread None, so the bot's own open_() filter drops them as it does on the live engine.
  Bot params stay in bar units (n=336, min_bars=96, hl in bars): on DH one bar = 1 hour, so DH is a different clock and is
  reported separately, never pooled with D30 for the headline.
- Driver: the bot's OWN class (`strategies.p2_spreads.p2_crack_ou_m1.CrackOUOpenBook`, live PARAMS, roster has no override)
  through `engine.sdk.Context` with a stub account (as `research/notes/p2_gate_feasibility.py`). Orders are filled by a stub
  broker at the displayed quote (buy at ask, sell at bid, full size, depth treated as unlimited) with the fee from
  `config/fund.json` perps.fees.taker_bps = 12 bps of notional per fill; the spread is the quote's own spread. No funding
  (not modelled: three charges a day on ~$2.5k legs, sign-unknown). Notional stays at the live param 2500 (live fill was
  depth-limited to ~$2.25k: results are in bps so scale-free).
- Validation of the replay before any result is read: D30 parent at z_in=2.0 must reproduce the live trade (entry slot
  07:30Z, diesel long z about -2.06, exit "fit lost" slot 14:00Z). Any mismatch is reported as is.

### AMENDMENT 1 (written after "run 0", before any decision; arms, definitions and decision rule below are unchanged)
Run 0 replayed D30 from the stored bar row of each slot (quote = that row). It FAILED the validation: the parent entered at
07:00Z (z -2.19) instead of 07:35Z (z -2.06) and exited 12:00Z instead of 14:12Z. Cause found by comparing
`data/snaps/2026-12-23/*.json.gz` with `perp_bars.json`: the engine's `perptape.update` runs on EVERY tick (fast ticks every
2 min too) and overwrites the slot's bar, so the stored row of the current slot is an end-of-slot quote up to ~25 min AFTER
the slow tick saw it (07:35:02Z snapshot diesel mid 3.3613 vs stored 07:30 bar mid 3.34325). Using it is look-ahead.
Fix (no arm, parameter or rule changed): D30 now replays the ledger's own slow-tick snapshots (173 ticks, real timestamps and
the quotes each tick saw) for the CURRENT bar and quote, and the stored bar rows of EARLIER slots only (final values, all
written before the tick) for history. Run 0 numbers (1 trade at z_in 2.0 parent and mutant on D30, 0-2 on DH) are discarded as
look-ahead contaminated; they were not used for any decision. DH (hourly candles, label = end of the hour, close known at the
label) is unaffected. Snapshots keep no depth levels (their `bs`/`as` are top-of-book sizes of under one contract, e.g. 0.89/0.74 at 07:35Z, so
they cannot size anything), so sizing depth is unlimited (n = the param 2500) and fills are at the displayed bid/ask with
unlimited depth (the live entry walked about 5 bps into a deeper level and was sized to about $2.25k: not modelled).

### Definitions fixed in advance
- Held fit-less tick: a tick with a position open, the books open (view_ not None), and fit_ returning None.
- Episode: maximal run of consecutive held fit-less ticks. Flicker = an episode of exactly 1 tick followed by a valid tick
  while still held. Short episode = length <= 3 followed by a valid tick. Persistent = length reaching 4 (the mutant exits
  at 4; what follows is unobserved by design). Censored = ended by a take profit / stop / time stop / flatten / data end
  before recovery.
- Unconditional (no position needed): over all ticks with both books open and a valid fit at t, P(fit None at t+1); and the
  run-length distribution of fit-None runs. Cause = the FIRST failing condition in fit_ order: short (fewer than min_bars
  joint open bars), flat, b>=0, phi outside (0,1), t > t_max, mu far (|mu - mean| > 2 ssd). A diagnostic copy of fit_ is
  asserted equal to the bot's fit_ on every tick. "Bars aging out" is not a separate fit_ branch (the window is the last
  336 joint open bars, so old bars only slide out); it is reported as the previous valid tick's margin to the failing
  threshold (a hover at the threshold = sliding-window flicker) and as the joint open bar count vs min_bars.
- Trade = flat -> flat. Net bps per trade = net $ / mean entry leg notional (the two legs' average) x 1e4, net of the 4 fees and
  both spreads. Win = net > 0. Day cluster = UTC date of the entry (one cluster per distinct date).

### Arms (the ENTIRE set of strategy configurations I will run; nothing else is tuned or tried)
Everything else = P2-04's live PARAMS.
  P0  parent m1, z_in 2.0 (the live setting; not a variant)
  V1  parent m1, z_in 1.5 (BANDS lower edge 1.5; a requested variant)
  V2  mutant M3 (frozen entry fit, N=4), z_in 2.0
  V3  mutant M3 (frozen entry fit, N=4), z_in 1.5
That is 3 variants (V1, V2, V3) plus the live parent P0. N=2 and N=8 are NOT run. Slices of the same arms (not new arms):
product restriction (diesel only, RBOB only, via the instance's PRODS) and the headline "as live" (both products, bot picks
the larger |z|), each on D30 and DH. Headline for the decision = as-live on D30 and on DH, z_in 2.0.

### Mutant M3 (ONE change, inside the EVOLVE-BLOCK)
At entry the memory state also stores the entry fit's mu and sd. While managing a position, when view_ gives fit None, z is
computed from the frozen entry (mu, sd) as (s_now - mu0)/sd0 and a counter of consecutive fit-less ticks increments (it
resets on any valid-fit tick, where behaviour is exactly the parent's). Exit order: take profit, stop z, time stop (using
the stored entry hl), then "fit lost" only when the counter reaches NOFIT_N = 4 (a class constant inside the EVOLVE-BLOCK,
so PARAMS and BANDS stay byte-identical). Entry logic, sizing, fair, weekend flatten, cool-down: untouched.

### Decision rule for writing strategies/p2_spreads/p2_crack_ou_m3.py (declared now)
Write the file only if ALL hold: (a) the parent replays contain at least one "fit lost" exit, and at least half of the held
fit-less episodes observed under the mutant (D30 + DH, z_in 2.0 and 1.5) are short episodes that recovered; (b) pooled
over the as-live z_in 2.0 runs on D30 and DH, the mutant's total net $ over trades >= the parent's, and its mean net
bps per trade >= the parent's; (c) the mutant's worst single trade is no worse than 1.5x the parent's worst single trade in
bps. If any fails, no mutant is written and the idea is closed `killed` as "no support". Either way n is tiny (a handful of
trades on about 4 days of 30-min bars and about 2 weeks of hourly candles) and no result is evidence of alpha.

## Expected edge net of fees and spread, and capacity
No new edge claimed. Cost anchor: taker 12 bps per fill, 2 fills per leg per round trip = 48 bps of leg notional for the
pair of legs plus the two legs' spreads (live: WTI ~3 bps, diesel ~17 bps at open) ~ 55-75 bps per round trip at the
bot's own `perp_cost_bps` sum. A premature exit therefore forfeits all the expected reversion while still paying that cost.
Capacity = the parent's: notional 2500 per leg (band 0-4000).

## Kill condition (pre-declared)
Do not write / abandon the mutant if the decision rule above fails on the replay. If written and seated later: kill m3 if
over its first 8 live round trips (or by 2027-01-09) the sum of net P&L after fees is below the parent's THESIS
threshold (net negative) AND at least 3 of those trips contain a frozen-fit management tick that ended at stop z or time stop
(the freeze converted a flicker into a worse exit than "fit lost" would have). The parent's THESIS "Wrong if" is unchanged.

## Risks and failure modes
- Frozen mu0/sd0 can be stale: a real regime change that kills the fit is then managed on the old mean until stop z (4 sd of
  the OLD fit) or the time stop (3 half-lives) or 4 ticks, whichever is first; bounded by N=4 ticks (2 h at 30 min).
- Tiny n; the replay uses the same bars the live bot saw, and the fit was fitted on those bars: in-sample for every z-score
  but no parameter is fitted to the exits (arms pre-registered above).
- LESSONS: exit-rule tweaks on a single losing trade are exactly the "tune to the last loss" pattern; the pre-registered
  decision rule and the all-ticks flicker statistic are the guard against it.

## Sources (each opened by the author)
- Repo (read only): `strategies/p2_spreads/p2_crack_ou_m1.py`, `p2_crack_ou_m2.py`, `research/notes/p2_gate_feasibility.py` and
  `.out.txt`, `data/fills/2026-12-23.jsonl` (the P2-04 trade), `config/fund.json` (perps.fees), `engine/sdk.py`, `engine/perptape.py`,
  `scripts/backtest.py`, `data/meta/perp_bars.json`, `data/cache/perp_candles.json`. No external page opened.

## Results (appended after the replay; full tables in research/notes/p2-fitlost-exit-study-2026-12-23.md and .out.txt)
Replay validated against the live trade after Amendment 1: entry 07:35Z diesel long z -2.06, exit 14:12Z "fit lost", net $-31.39
(-125.6 bps) vs live $-29.69. The first live "fit lost" was the t-statistic bound only (t -1.68 -> -1.47 on the entry-fit
window, then -1.08, -0.93, -0.96: None for 4 ticks, no recovery) while the crack kept falling (frozen-fit z -3.4 -> -4.4): a persistent
loss, not a flicker. Across all replayable ticks every fit-None tick after warm-up was `t > t_max` (b>=0, phi, the mu-consistency
check never fired; bars did not age out, the 336-bar window was never full). Short None runs do exist in the hourly proxy (diesel: 4 of 6
runs lasted 1-2 ticks, onsets within 0.01-0.1 of the -1.5 bound). RBOB: no valid D30 fit in 32 eligible ticks (t bound), none fit-less on
DH. Arms (all four recorded, nothing else run): as-live, trades / wins / mean net bps / day clusters:
D30 P0 z2.0 1/0/-125.6/1; V1 z1.5 1/0/-147.1/1; V2 mutant z2.0 1/0/-168.3/1 (stop z after 2 fit-less ticks); V3 mutant z1.5 1/0/-147.1/1 (identical to V1).
DH P0 z2.0 0 closed (1 RBOB open, -45.9 bps marked); V1 z1.5 1/0/-86.9/1; V2 0 closed; V3 1/0/-68.8/1. Pooled z2.0 mutant minus parent
$-10.68 and -42.7 bps/trade (rule (b) fails); z1.5 $+4.53 and +9.1 bps/trade from one hourly-proxy trade. Rule (a) 2 of 4 episodes
recovered (boundary), (c) 1.34 (ok). **Decision: no `p2_crack_ou_m3.py`, no gate or backtest run; status killed (no support).**
n is tiny (4 closed trades in all arms, all losers, 1-2 day clusters, one falling-crack regime, replay windows 16 h (D30 eligible) and 7 days (DH)); a lift
would have been a plumbing fix, not alpha, and its absence is not a refutation. Reopen only with a new pre-registration (for example a hysteresis on the t bound, which
this single event cannot size) after at least 10 live P2-04 round trips or the RBOB fit becoming valid.
