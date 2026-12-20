---
id: SPREADMR-203
title: Brent-WTI OU reversion robust to a bad print (mutant m1 of P2-01)
family: spreadmr
desk: P2
mandate: P2
author: "quant P2 (mutation of P2-01)"
parent: P2-01
status: gated
claimed_by: null
created: 2026-12-20
---

## Hypothesis
The seated Brent-WTI OU bot (P2-01, idea SPREADMR-201) refits an OLS Ornstein-Uhlenbeck model on the last n bars of the spread every tick. One bad print inside the fit window (the Brent perp candle printed -10.8%, the spread went from +7.8 to -1.5 $/bbl and was back at +7.1 two hours later) is a single huge step plus an equally huge step back; OLS on ds = a + b s treats the pair as a violent, very fast mean reversion, so the fitted half-life collapses and the fit is poisoned (or blind) for the whole window afterwards. Making the fit and the entry robust to such prints should keep the bot's fit honest and stop it from trading or stopping out on a print the live book does not confirm.

## Mechanism (why the edge exists and who is on the other side)
No new edge: the mechanism is the parent's (physical arbitrage pulls Brent-WTI back; the other side is outright crude flow, rolls and venue-specific shocks). This mutation is a measurement fix. A one-bar jump that reverses in about an hour is a print or a thin-book artefact, not a flow the spread arbitrage has to absorb, so it carries no information about the mean-reversion speed. A live book that jumped by that much from the previous bar is a print-versus-book disagreement: the first side to be wrong is not known, so no entry is opened on it and a z stop is not triggered by it.

## The single change (inside the EVOLVE-BLOCK, versus P2-01)
- New PARAM `k_mad` = 6.0, BANDS [4, 10]. Threshold thr = k_mad x median absolute deviation of the one-bar steps of the series (disabled when the MAD is ~0).
- `fit_`: a step with |ds| > thr is dropped from the regression; if the series later comes back within thr of its pre-jump level, the steps and points of the whole excursion are dropped too (the 'sample mean within 2 sd' check also uses only clean points). If it never comes back inside the window (a level shift) only the jump step itself is dropped.
- `on_tick`: `jump` = |live spread - previous bar| > thr (thr from the history, not including the live spread). While `jump` is true no entry is opened and the 'stop z' exit is skipped (the time stop, take profit, weekend flatten and every other rule are as in the parent).
- Unchanged: n, min_bars, z levels, hl window, costs/margin, sizes, cooldown, weekend rules.

## Markets and data
- Perps: KXBRENTFUTURE (long-spread leg) and KXWTIFUTURE; underlying = perp price / contract size; bars from ctx.perp_hist(res='bars', und=True), live mids for the current spread.
- Clock: slow (30 min), as the parent.

## Expected edge net of fees and spread, and capacity
Per-trade economics are the parent's (hurdle: expected reversion must exceed margin 1.1 x the sum of both legs' ctx.perp_cost_bps; perps 12 bps of notional per fill in the paper broker, plus funding which is not modelled). The mutation does not add edge per trade; it can only (a) keep the fit usable after a print so entries are possible during the window the parent would have refused or mis-sized them, and (b) refuse some entries and some stop exits on jump bars. Capacity is the parent's. Whether (a) is worth anything is not measured: see the evidence statement.

## Offline fit check (real data/cache/perp_candles.json hourly closes, cs 0.01, underlying = close/0.01; script in the session scratchpad, check_m1_fit.py)
The cache starts 2026-11-20, so the window ending 2026-11-30 has 155 hourly points (11 days), the window ending 2026-12-18 has 471 (the full cache). Hours are hourly-series steps, not the live 30-min bars.
- window ending 2026-11-30: parent hl=0.42h t=-10.16 mu=7.38 sd=0.827; mutant hl=5.17h t=-3.02 mu=7.49 sd=0.416 (hand-removed spike hours reference: hl=4.87h t=-3.13).
- window ending 2026-12-18: parent hl=1.54h t=-10.19 mu=7.74 sd=0.722; mutant hl=17.02h t=-2.90 mu=7.83 sd=0.611 (hand-removed spike hours reference: hl=13.92h t=-3.43).
- Caveats: at k=6 on hourly steps the threshold is only 0.60-0.81 $/bbl, so the mutant also dropped two small ordinary excursions on the full window (steps of -0.77 and -0.60 $/bbl around 12-01 and 12-08 08:00Z) in addition to the spike, and its half-life (17.0h) sits above the hand-cleaned one (13.9h). That is the specified k, not tuned.

## Variants tried
Exactly one: k_mad = 6.0 (the default). No other parameter value was run in the backtester or the gate. The unit check above used only the default.

## Backtests and gate (sim = plumbing only)
- Gate (full run): SHIP; warning verbatim: "never traded in three synthetic worlds; confirm the entry conditions occur live" (same as the parent: the synthetic spread noise cannot clear the two-leg round-trip cost).
- sim (default seeds): sim#0 480 steps, pnl 4.66, dd 0.00223, fills 32, fees 18.08, errors 0 (out-of-sample half pnl -4.39, fills 22); sim#1 480 steps, pnl 7.88, dd 0.0012, fills 18, fees 8.49, errors 0 (out-of-sample half pnl 8.9, fills 12). Plumbing only, no inference.
- candles mode: 716 steps, 0 fills, pnl 0.0, errors 0. Zero fills is a backtester artefact, not evidence about the strategy. (Correction: an earlier draft blamed the closed weekend spread; scripts/backtest.py line 157 keeps only open-flag bars, so it falls back to a 5 bps spread.) The real causes, measured in the P2 replay note: the Referee idle rule retires the bot at replay step 120 with only 70 history bars against min_bars 96, and with the idle rule off the one |z|>=2 bar has a half-life below hl_min.
- snaps mode not run (the ledger holds no energy-perp snapshots; the parent's idea file says the same).

## NO real-data P&L evidence
There is NO real-data P&L evidence for this mutant or for its parent. The only real-data evidence is the offline fit comparison above, which shows what the fit does on one bad print; it says nothing about whether trades made on the cleaner fit make money after fees and funding. Treat as unproven until it has live paper round trips.

## Kill condition (pre-declared)
Kill if, once it has 20 round trips live, its net P&L after fees and funding is below the parent's over the same period, or if the half-life of its live trades exceeds 3x the entry estimate, or if it has no fill in 5 days (idle rule). Also kill if `jump` suppresses a stop z that then realises a loss larger than the stop would have.

## Risks and failure modes
- Take profit is not suppressed on a jump, so a bad print in the favourable direction can still close a position early (only the entry and the z stop are gated, as specified).
- A real, fast, one-way move (a genuine break, not a print) shows up as a jump too: entries are refused for that bar (fine) and the z stop is delayed by one tick (costly if it keeps going); the time stop and the 8h cooldown logic are unchanged.
- A permanent level shift is not removed from the fit beyond its jump step, and a long excursion that finally returns is removed in full, however many bars it spans.
- Threshold scale: k x raw MAD (about 4 sd for Gaussian steps at k=6) is tight on quiet hourly data (see caveats), loose on noisy data; MAD ~0 (flat series) disables the filter.
- Near-duplicate of the parent by construction (the gate did not flag it); the evidence is one event.

## Sources
- Fund data: data/cache/perp_candles.json (hourly perp candles from Kalshi, cached by the engine), research/ideas/SPREADMR-201.md (parent idea).
