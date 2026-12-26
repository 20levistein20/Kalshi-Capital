# Risk — how the code enforces FUND.md §5

All numbers are in `fund/risk.py` (locked). The engine evaluates on every fast tick (120 s).

## Measurement
- Equity = cash + positions marked at the **bid** (no bid: last trade −10%). Settled markets pay Kalshi's `result`.
  Option, OFF by default and decided only by the CRO/owner: config `execution.closed_haircut` (e.g. 1.0) replaces the −10% for a
  market already past its close and not yet resolved (it stays −10% while the market is still trading). Absent = unchanged.
- Capital sent back (Red cut, allocator, PM allocation cut) is booked in `wd` and is never a loss:
  `loss = HWM − (equity + wd)`, `loss_frac = loss / HWM`. So after a Red cut the Black line stays at 7.5% of the
  capital at the ORIGINAL HWM.
- Capital changes by the allocator, the CIO or a PM allocation change reset the HWM and capital base to the
  equity after the change. The Red cut does not. Probation ending without Black resets the HWM.

## Pod ladder (`fund/ladder.py`)
| State | Trigger | Code does |
|---|---|---|
| Green | loss < 2.5% | normal limits |
| Amber | ≥ 2.5% | order sizes × 0.5; dispatcher sends the PM (recovery note) |
| Red | ≥ 5% | half the pod's equity owed to the reserve; every bot owes half its equity; excess closed worst-first if cash is short; no new buys until paid; 14-day probation; room measured to Black |
| Black | ≥ 7.5% of HWM capital, or a 2nd Red within 30 days, or a confirmed compliance case | all bots liquidated at marks and buried; pod cash to the reserve; PM fired; CIO hire queued |

## Bot ladder
−10% from the bot's HWM: allocation halved (owed to the pod), no new entries for 24 h, PM decides keep/retire.
−15%: retired. 6 consecutive strategy errors: retired. Idle: a quant (5+ days old) with no fill in 5 days AND no
open position AND no resting orders (an open perp counts as a position, a resting perp quote as an order), or a forecaster with 6 briefs since its last fill AND no open position: retired.
Weekly cull: the worst bot per pod with 7+ days, 10+ fills, P&L < 0 and Sharpe < 0.
Forecasters with 30+ resolved forecasts and a Brier worse than the market's: retired.

## The risk gate on every buy (`fund/sizing.py`)
Worst-case loss = cost including fees minus the minimum payout over every outcome the legs can jointly
produce (`fund/subjects.py`): numeric strikes of one subject are enumerated on the real line, mutually exclusive
events by winner, everything else as independent YES/NO. Resting buys count as filled.
- per market (pod): ≤ 0.5% × pod capital
- per subject (pod): ≤ min(1.5% × capital, 0.30 × room); room = dollars to the Red line (Green/Amber) or the
  Black line (Red)
- per subject (fund): ≤ 3% × AUM across all pods
- HALT, a frozen bot, a bot or pod that owes capital: nothing new
- no averaging down: a subject 10c+ against a held token is blocked until the bot's `fair` for it moves ≥1c

Subjects: one player (`G:<game>|<player>`), one game (`G:<game>`), one number at one instant
(`U:BTC@<close>`), one data release across its series (`R:CPI-26NOV`, `R:FOMC-26DEC`, `R:JOBS-26NOV`),
otherwise one event (`E:<event>`).

## Drill
`python3 scripts/drill.py` injects losses through the real runner and asserts Amber → Red (capital halved)
→ Black (flattened, graveyard, PM fired, hire queued) → new PM, and a bot's −10% then −15%.

## Perps (v2, 2026-12-19) — `engine/perps.py`, `fund/sizing.Gate.max_perp`
- **Positions**: signed contracts per perp, cash-collateralised, no leverage: opening or growing locks |q| × entry
  price of free cash; unrealised losses lock more. Equity = cash + unrealised P&L at conservative marks.
- **Marks**: long at the bid, short at the ask while open; while the market is closed (weekends, daily break) at
  the exchange's settlement mark less half the last open spread; no quote: last price moved 1% against you.
- **Fees** 12 bps of notional per taker fill (config `perps.fees`, conservative until docs/PERPS_SPEC.md confirms
  Kalshi's schedule). **Funding** at 12 AM, 8 AM and 4 PM US Eastern: position × mark × rate (the API's rate when published, else the
  premium of mid over the reference index, clamped).
- **Stress sizing**: each perp has a group (`CRUDE` WTI/Brent/RBOB/diesel, `NATGAS`, `PRECIOUS`, `INDMET`) with a
  group shock (12%, 25%, 7%, 9%) and an idiosyncratic shock (2–10%, `config perps.tickers[*].idio`). Worst loss of
  a book = for each group, the max over group move ∈ {−G, 0, +G} of Σ(−notional × move + |notional| × idio).
  | Limit | |
  |---|---|
  | per market (pod) | net position in that perp × its idio shock ≤ 0.5% × pod capital |
  | per subject (pod) | the pod's perps in one group, worst case ≤ min(1.5% × capital, 0.30 × room) |
  | fund-wide | every pod's perps in one group, worst case ≤ 3% × AUM |
  A trade that lowers the stress loss is always allowed (hedges and closes). Perps and event contracts on the same
  commodity are separate subjects (no netting credit: conservative).
- **Liquidation** (retirement, Black, Red cut short of cash): perps close first at their marks with taker fees.
- **Trader controls** (`pods/<P>/overrides.json`): params clamped to the strategy's BANDS; `pause` stops new risk
  (resting buys cancelled); `flatten` liquidates a bot once per stamp. A paused bot still dies idle after 5 days,
  but only if it also holds no position (event or perp) and has no resting orders (event or perp quotes).
