# Risk — how the code enforces FUND.md §5

All numbers are in `fund/risk.py` (locked). The engine evaluates on every fast tick (120 s).

## Measurement
- Equity = cash + positions marked at the **bid** (no bid: last trade −10%). Settled markets pay Kalshi's `result`.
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
−15%: retired. 6 consecutive strategy errors: retired. Idle 5 days (quant) or 6 briefs with no fill
(forecaster): retired. Weekly cull: the worst bot per pod with 7+ days, 10+ fills, P&L < 0 and Sharpe < 0.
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
