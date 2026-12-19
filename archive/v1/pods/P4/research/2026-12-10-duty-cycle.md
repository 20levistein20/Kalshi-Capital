# P4 duty cycle + P4-06 filter funnel — 2026-12-10 11:05 UTC (PM, shift:P4:2026121010)

Applies the newest LESSONS rule ("after 24 h live, print the duty cycle; 0 is a finding, not a quiet day").
Method: `data` branch history (375 ledger commits since 2026-12-09T01:42Z, ~6 min apart) in a scratch bare clone; per commit,
`accounts/P4-*.json` resting `orders` (status active). Tool: `research/duty.py` (adapted from pods/P1/audits/duty.py).
`grep ctx.tick strategies/p4_weather/*.py` → no hits: every P4 duration is seconds on `ctx.now` (the CRO's fund check holds for P4).

| Bot | Ticks | Duty (≥1 resting) | Max resting | Pattern / reason |
|---|---|---|---|---|
| P4-01 bucket-sum basket | 372 | 0% | 0 | by construction: 1c legs below min_px, sums leave no room after fees (known; idle rule ~Dec 14) |
| P4-02 ladder maker | 372 | 47% | 10 | ON from ladder listing (~15Z) to the LST-day start; off now (Dec 11 ladders not listed at 10:47Z) |
| P4-03 KXLOW running-min | 372 | 0% | 0 | in-day only, needs a decided low with a live bid; no opportunity seen yet |
| P4-04 pre-dawn floor | 372 | 0% | 0 | needs a cold-advection night (none Dec 9-10) |
| P4-05 station floor | 372 | 0% | 0 | 0/67 dead-bracket obs had YES bid ≥ 2c on Dec 9 (no opportunity, not a fault) |
| P4-06 tail NO maker | 372 | **3%** | 1 | ON Dec 9 15:13-15:56 (LAX) and 19:33-20:06 (PHIL) only; off 14.7 h |
| P4-07 ladder maker m1 | 350 | 62% | 20 | healthy; off since 08:02Z = every Dec 10 day started, Dec 11 not listed |

## P4-06: why 3%
Funnel replay (`research/tailno_replay.py`): 69 snapshot frames Dec 9 00:01 → Dec 10 10:43, each with `cache/ext.json` of the
latest ledger commit at or before it, running the bot's own `obs_day_start`, `fc_max`, veto and `quote_for` (maker fee 0).

| Params | In-window legs | Out of 3-12c band | veto_f (≤2F from fc+1) | nws_margin fail | PASS (leg-frames / markets) |
|---|---|---|---|---|---|
| live (sigma_f 3.0) | 1,533 | 1,256 | 213 | 59 | **5 / 2** (LAX D10 T80 ×4, PHIL D10 B50.5 ×1) |
| sigma_f 1.5 | 1,533 | 1,256 | 213 | 14 | 50 / 7 |
| sigma_f 1.5, veto_f 1.0 | 1,533 | 1,256 | 177 | 50 | 50 / 7 |

- Replay matches live: the two PASS markets are exactly the two live ON windows; the live LAX quote filled (N13 @0.90).
- **On all 59 nws_margin fails the bot's normal(fc, 3F) prices the tail at or above its YES ask** (median +5.8c, min +0.2c).
  Same finding as P1-06 (pods/P1/audits/2026-12-10-duty-cycle.md): at sigma 3F the model calls every surviving tail *cheap*,
  so the "NWS as a veto only" design is in fact a kill switch, and the bot fires only where NWS disagrees with the ladder.
  Ladders imply σ ≈ 1.1-1.5F (WEATHER-004); at sigma_f 1.5 the gate passes 10× more leg-frames on 7 markets.
- veto_f (77% of in-band legs) is the bigger filter but is the bot's stated thesis guard (no tail within 2F of the forecast);
  loosening it to 1.0 does not add markets, so it is not the binding constraint once sigma is fixed.
- Empirical check on Dec 9 (decided buckets, not Kalshi result): 7 day-ahead tails at 3-12c (last pre-day frame), sum of asks
  0.45, 0 won. Consistent with tails rich but n = 7 is noise; recorded, not acted on.

## Decision
P4-06 KEPT (code has not ruled; 1 open fill, 0 settled). Pre-registered for the W51 Monday evolution: if P4-06's duty cycle
Dec 10 15Z → Dec 14 00Z is below 10%, the evolution is a one-param mutant `sigma_f` 3.0 → 1.5 (`--parent P4-06`), gated and
replayed with this script first; the parent is then retired. If duty ≥ 10% the parent runs unchanged.
