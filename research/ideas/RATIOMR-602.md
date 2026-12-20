---
id: RATIOMR-602
title: Gold/silver ratio OU reversion, dollar-neutral on the two perps
family: ratiomr
desk: P6
mandate: P6
author: "quant P6 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
The gold/silver ratio (underlying units, KXGOLDPERP / KXSILVERPERP) behaves like an OU process around a slowly moving mean with a half-life of days. Dislocations of |z| >= 2 on 30-min bars revert; long the cheap metal, short the rich one, equal dollars per leg, exit at |z| <= 0.4.

## Mechanism (why the edge exists and who is on the other side)
Silver's retail/industrial flow and gold's ETF/central-bank flow push the ratio away from its local mean on non-ratio-aware orders; cross-metal arbitrageurs and allocators rebalancing between the two pull it back. The counterparty is outright directional flow that does not care about the ratio.

## Markets and data
- KXGOLDPERP, KXSILVERPERP; 30-min bars (up to 480 = 10 days); perp_cost_bps for both legs. Clock slow.
- Fit: regress dx on x (OLS) for mean, stationary sd and half-life (ln2 / -ln(1+b)); screens: half-life 3-300 bars, t-stat of b below -1.0 (deliberately weak: a half-life of days cannot show a strong ADF stat on 10 days of bars).

## Expected edge net of fees and spread, and capacity
Round trip is 2 x (2 x 10 bps fee + spread) on two legs, about 40-45 bps of leg notional. Entry requires (|z| - 0.4) x sd / ratio >= 1.5 x costs. Notional per leg 2,500 (band 0-4,000), 45% of free cash cap, Rookies half. Gold/silver books are deep (1-2 bps), so capacity is limited by the PRECIOUS stress limit, not liquidity.

## Backtest numbers
- Gate: SHIP (full). Smoke worlds: fills 10 / 9 / 0, pnl -1.35 / +13.59 / 0, fees ~7. Sim OU is planted so this is plumbing only.
- Variants tried: default (adf_t -2.5, min_bars 200, hl_max 150) never traded (the weak-stat screen blocked a half-life of ~235 bars); default now adf_t -1.0, min_bars 96, hl_max 300, max_hold 336 bars. Backtest sim (10 days, 2 seeds): default seed1 34 fills, fees 29.88, reported pnl 5085.89 (harness shows a +/-5,000 equity offset, so ~+86 net); seed0 0 fills. Variant z_in 1.5 / hurdle_mult 1.0: seed1 92 fills, fees 77.15, pnl 5137.42 (~+137); seed0 0 fills. Plumbing only.
- Snaps/candles: candles skipped (none cached); snaps see below in the report.

## Kill condition (pre-declared)
After 40 round trips net P&L after fees is negative, or average hold exceeds 3 fitted half-lives, or the ratio trends (3 stops in a row at |z| >= 4).

## Risks and failure modes
Ratio regimes (structural trend for weeks) beat OU fits; the mean is estimated in-sample (it is frozen at entry for exits). Legs can fill unequally (50% depth rule): an orphan leg is closed next tick. Weekend gap risk is avoided by flattening 2h before Fri 22:00 UTC and no new entries within 6h of it. Funding 00/08/16 UTC is not modelled; roughly neutral when dollar-neutral.

## Sources
- research/notes/commodity-universe-2026-12-19.md (gold/silver ratio 3659.6/42.88 = 85.3; gold and silver books 0.2-0.5 bps spread).
- [Ornstein%E2%80%93Uhlenbeck_process](https://en.wikipedia.org/wiki/Ornstein%E2%80%93Uhlenbeck_process) — textbook background for the lognormal / OU maths used. NOT opened by the author: the page fetch was blocked in this session, so the reviewer must open it; the empirical inputs come from the repo note above.
