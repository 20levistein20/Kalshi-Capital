# Gas trend persistence: is there a Kalshi-only fair that beats the M and W mids? (2026-12-13)

*P5 researcher (Opus), for PM Celeste Navarro. Read-only on `data/` and `engine/`. Kalshi public read tools only
(get_market, get_event_odds, get_market_orderbook, search_markets), all calls 2026-12-13 22:10:36Z-22:18:50Z. Script:
`pods/P5/research/gas_trend_persistence.py` (stdlib; its full output is in the appendix). No orders. Every number below comes
from a tool read listed in §1 or from that script's output. "n = 0" or "not read" means exactly that.*

## 0. Bottom line
- **No candidate edge.** The pre-declared trend fair B prices M-26DEC31-3.30 YES at 0.58 against a 30/32 book. That is
  +24c on paper. It is not evidence:
  - The whole M ladder disagrees with it, and so does the MINM ladder.
  - Reasonable variants of the same "trend persistence" model put the Dec 31 mean anywhere from 3.18 to 3.36. The
    market's 3.26 sits inside that range, and one variant (AR with intercept, 3.196) lands on the *other* side of the market.
  - The M ladder's big reprice (Dec 11, 13:07Z to 16:41Z) came with no move in the Kalshi gas level. A fair built only
    from Kalshi data cannot see the information behind it.
- **Persistence, measured.** n = 8 settled weekly changes (9 with the live Dec 14), all from one declining episode
  (4.35 → 3.42 in 9 weeks).
  - Lag-1 autocorrelation r = +0.48 (settled only) / +0.54 (with Dec 14), naive SE ≈ 0.35-0.38. That is not
    distinguishable from 0.
  - The through-origin AR slope φ = 0.87 (SE 0.19) mostly reflects the regime mean of about -10c/wk. With an intercept,
    b = +0.51 ± 0.42.
  - Weekly change sd 6.9-7.2c; RMS 12.3-12.8c. Daily change sd 0.95c (n = 7, Dec 7-14).
- **Fair A (driftless random walk) is dead on arrival.** It gives P(>3.50) = 0.33 against a 3/4 book holding 12.6k/6.8k
  lots. By the P4-09 rule, a model that disagrees with the whole ladder is wrong.
- **Next weekly ladder:** KXAAAGASW-26DEC21 returned **HTTP 404 at about 22:18Z**, so it is not listed yet. W-26DEC14's
  strikes carry `metadata_updated_at` 2026-12-07T13:00:00Z, which suggests a Monday ~13:00Z listing. That is an inference,
  not checked.
- **Forward test (pre-registered, §5):** shadow rows only, scored on Dec 21, Dec 28 and Dec 31. Fair B is killed if its
  Brier on M is not below the mid's, or if it loses to the W ladder's 50% level in ≥ 3 of 4 W rows.

## 1. Level history from Kalshi settlements
**Rules** (read on every market): YES iff "average regular gas prices for United States are strictly greater than $x on
<date> according to AAA". Source: https://gasprices.aaa.com/.
- Close is 04:59Z (03:59Z before Nov 1, i.e. 23:59 ET in both cases); expected expiration is 15:00Z (14:00Z in October).
- A YES at x and a NO at y bracket the level in (x, y].

**Listing settled events is not possible.** `get_event_odds` on a settled event (W-26DEC07, W-26OCT05, W-26SEP28) returns
the event header with `markets: []` ("open outcomes" only). `search_markets` returns only open events. Every settled
market below was therefore reached by **guessing the ticker** with `get_market`; a 404 means no such strike. All `status`
values are `finalized`.

| Event (Monday) | Strikes read → result | Bracket |
|---|---|---|
| KXAAAGASW-26OCT12 | 4.2000 Y, 4.3000 Y, 4.3200 Y, 4.3400 Y, 4.3600 N, 4.3800 N, 4.4000 N; 4.1000 404 | (4.34, 4.36] |
| KXAAAGASW-26OCT19 | 4.2000 Y, 4.2200 Y, 4.2400 Y, 4.2600 Y, 4.2800 Y, 4.3000 N, 4.4000 N, 4.5000 N | (4.28, 4.30] |
| KXAAAGASW-26OCT26 | 4.1000 Y, 4.2000 Y, 4.2200 Y, 4.2400 Y, 4.2600 Y, 4.2800 Y, 4.3000 N, 4.4000 N | (4.28, 4.30] |
| KXAAAGASW-26NOV02 | 4.1000 Y, 4.1200 Y, 4.1400 Y, 4.1600 Y, 4.1800 N, 4.2000 N, 4.3000 N; 4.0000 404 | (4.16, 4.18] |
| KXAAAGASW-26NOV09 | 4.0000 Y, 4.0200 N, 4.0400 N, 4.0600 N, 4.0800 N, 4.1000 N; 3.8400/3.9000/3.9600 404 | (4.00, 4.02] |
| KXAAAGASW-26NOV16 | 3.7000 Y, 3.7200 Y, 3.7400 Y, 3.7600 Y, 3.7800 Y, 3.8000 Y, 3.8200 N, 3.8400 N; 3.6000/3.6400/3.6500/3.6600 404 | (3.80, 3.82] |
| KXAAAGASW-26NOV23 | 3.5400 Y, 3.5600 Y, 3.5800 Y, 3.6000 Y, 3.6200 Y, 3.6400 N, 3.6600 N, 3.6800 N, 3.7000 N; 3.5000/3.5200 404 | (3.62, 3.64] |
| KXAAAGASW-26NOV30 | 3.4800 Y, 3.5000 Y, 3.5200 N | (3.50, 3.52] |
| KXAAAGASW-26DEC07 | 3.4600 Y, 3.4800 N | (3.46, 3.48] |
| KXAAAGASW-26OCT05 | event exists (strike_date 2026-10-05T03:59Z), but 4.2000, 4.3000, 4.3100, 4.3300, 4.3500, 4.3900, 4.4000, 4.4100, 4.4500, 4.5000, 4.6000, T4.30 all 404 | **n = 0** (strike format unknown) |
| KXAAAGASW-26SEP28 | event exists; 4.3000, 4.4000 404 | **n = 0** |
| KXAAAGASM-26OCT31 (Sat) | 4.10 Y, 4.20 N, 4.30 N | (4.10, 4.20], consistency check only |
| KXAAAGASM-26SEP30 | 4.20, 4.30, 4.40 404 | n = 0 |

| Daily event | Strikes read → result | Bracket |
|---|---|---|
| KXAAAGASD-26DEC07 | 3.4750 Y, 3.4800 N | (3.475, 3.480] |
| KXAAAGASD-26DEC08 | 3.4550 Y, 3.4600 N, 3.4650 N, 3.4700 N, 3.4750 N | (3.455, 3.460] |
| KXAAAGASD-26DEC09 | 3.4600 Y, 3.4650 N | (3.460, 3.465] |
| KXAAAGASD-26DEC10 | 3.4600 Y, 3.4650 N | (3.460, 3.465] |
| KXAAAGASD-26DEC11 | 3.4500 Y, 3.4550 N | (3.450, 3.455] |
| KXAAAGASD-26DEC12 | 3.4300 Y, 3.4350 N | (3.430, 3.435] |
| KXAAAGASD-26DEC13 | 3.4200 Y, 3.4250 N | (3.420, 3.425] |
| KXAAAGASD-26DEC14 (**live**, 22:18:12Z) | 3.4150 93/94 (1018/1007.37), 3.4200 1/2 (4052/6069.93) | ≈ (3.415, 3.420], P ≈ 0.92 |

Live W-26DEC14 at 22:18:12Z agrees: 3.4000 99 bid (2526.5), no ask; 3.4200 1/2 (7234.95/2054). At 22:17:44Z, 3.4250 had a
2c ask (28,077.3) and no bid.

Not obtained: anything before Oct 12, and the EIA weekly U.S. regular retail series. The shell got 403 from the proxy for
www.eia.gov, and WebFetch of the EIA history page was refused ("permission request not answered"; blocked URL:
`https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W`). **The EIA leg is n = 0.** EIA is a
different survey from AAA's daily average. I did not compare the two because I could not open either history.

## 2. Persistence (script §2-4)
- Weekly changes, Oct 12 → Dec 14 in cents: −6, 0, −12, −16, −20, −18, −12, −3.25, −6. The last one is from the live Dec 14 ladder.
- Lag-1 r: +0.482, 7 pairs, settled only; +0.537, 8 pairs. Redrawing every level uniformly inside its bracket (5,000
  draws) gives r 5-95% of +0.45 to +0.59, so bracket width is not the issue. Sample size is.
- AR through the origin: φ = 0.864 (SE 0.197) / 0.872 (SE 0.185), residual RMS 6.6 / 6.3c.
  - With an intercept: a = −5.4 / −5.1c, b = +0.51 (SE 0.42) / +0.54 (SE 0.34).
  - The origin slope is mostly the regime mean: every change is ≤ 0.
- One-week-ahead, leave-one-out: origin AR RMSE 6.8c against 12.8c for a zero-drift walk (closer in 5 of 8 weeks).
  - A known constant drift does as well in-sample (sd of changes 6.9c), so "persistence" adds nothing measurable over
    "the regime mean continues".
- 17-day horizon: there are only 6 overlapping 2-week windows (effective n ≈ 3).
  - The ratio of next to prior 2-week change fell steadily: 4.67, 3.00, 1.36, 0.83, 0.40, 0.31. The decline is
    **decelerating**.
  - Origin slope 0.78.
- Daily, Dec 7-14 in cents: −2.0, +0.5, 0, −1.0, −2.0, −1.0, −0.5. Mean −0.86c/day, sd 0.95c, n = 7. Scaled by √17 that is
  3.9c, but iid scaling is wrong when changes trend.
- **Regime caveats:**
  - One episode: a fall of about 93c in 9 weeks, which is decelerating.
  - No rising or flat regime is sampled except Oct 19 → 26 (0c).
  - Every estimate above would change sign or size in a different regime.

## 3. Fairs vs the live M ladder (script §5; fair rules declared in the script header before the comparison)
- X0 = 3.4175, the live D-26DEC14 bracket midpoint. h = 17 days.
- **A:** N(X0, 19.1c).
- **B:** N(X0 + φ·r·h, 9.8c), with φ = 0.872 and r = −0.661c/day (Nov 30 → Dec 14). Drift −9.8c, mean 3.3195.
- **Market** (probit through the 3.20 and 3.30 mids): mean 3.2604, sd 8.0c. That implies −15.7c, or −0.92c/day, which is
  *more* than the recent −0.66c/day.

| KXAAAGASM-26DEC31 | YES bid (size) / ask (size) | fetched_at (get_market) | mid | fair A | fair B | B: buy YES @ask, net of taker fee | B: buy NO @1−bid, net |
|---|---|---|---|---|---|---|---|
| 3.20 | 0.76 (5787) / 0.79 (2950) | 2026-12-13T22:18:50.538Z | 0.775 | 0.873 | 0.889 | +8.8c | −14.2c |
| **3.30** | **0.30 (2046) / 0.32 (2000)** | **2026-12-13T22:18:50.525Z** | 0.310 | 0.731 | **0.579** | **+24.4c** | −29.4c |
| 3.400 | 0.08 (4103.12) / 0.09 (5646.43) | 2026-12-13T22:18:50.552Z | 0.085 | 0.537 | 0.205 | +10.9c | −13.0c |
| 3.50 | 0.03 (12608.04) / 0.04 (6818) | 2026-12-13T22:17:53.437Z (event odds) | 0.035 | 0.333 | 0.032 | −1.0c | −0.5c |

- **Fees:** taker fee = ceil(0.07·C·P·(1−P)) at C = 100, which is 1-2c/contract here.
- **Other strikes:** M strikes 2.90, 3.00 and 3.10 sit at a 99 bid, and 3.60-4.00 at 1/2. 3.25 and 3.35 do not exist (404).
- **Order book:** `get_market_orderbook` M-26DEC31-3.30, about 22:18:4xZ, no timestamp returned. YES bids 0.30×2046,
  0.28×2000, 0.25×200; NO bids 0.68×2000, 0.66×2018, 0.56×40.
- **Earlier today:** the M ladder was 29/33 (4096/4061) on the event-odds read at 22:17:53Z.

**Why the +24c is not an edge** (script §6-8):
1. **The market's drift moved without the level.** The M 50% level was 3.40 on Dec 9-10 and 3.358 at Dec 10 23:56Z. It
   then stepped to 3.26 on Dec 11: M-3.30 went from 67/68 at 13:07Z to 54/55 at 13:37Z and 34/35 at 16:41Z. Over the same
   period, the settled Kalshi level moved only −1c (Dec 10 → Dec 11).
   - The information came from outside the Kalshi gas tape, and fair B cannot see it. LESSONS: "your model usually moves
     to Kalshi's price".
2. **Specification spread is larger than the gap.**
   - Same idea, other reasonable choices of rate window × φ: Dec 31 mean 3.18-3.36.
   - AR with intercept, iterated 2.43 wk: 3.196, which is bearish *of* the market.
   - The pre-declared B is one point in a range that contains the market.
3. **Backcast (as-of information only).**
   - W-26DEC07 from Dec 1: fair B −10.8c error. Market +2.4c; the market number is from the MACRO-008 doc, not re-read.
   - W-26DEC14 from Dec 8: fair B −1.65c, market +1.90c.
   - W-26DEC14 from Dec 10: fair B +0.73c, market +1.24c.
   - Fair B has the larger RMSE. The W ladder's 50% level was too high in both target weeks, by 1.2-2.4c, so it
     under-extrapolated declines. n = 2 targets, which is a hint only. Both Dec 14 numbers use the unsettled live bracket.
   - On Dec 8-10, fair B's M mean (3.24-3.26) was *below* the M ladder (3.36-3.40), and the ladder later moved to it.
     That is one path, not scored, and it is the reverse of today's sign.
4. **The bound side agrees with the market.** MINM-3.30 YES ~0.79 (minm-shadow-log, 18:28Z) is consistent with M's lower path.

**Next weekly (W-26DEC21):** not listed at 22:18Z (404). No table possible; it is the first row of the forward test.

## 4. Verdict
- No edge, after fees and spreads.
- The honest evidence bound: 8 weekly changes from one decelerating episode. Persistence beyond a constant drift has not
  been shown (r SE ≈ 0.35, intercept-model b = 0.5 ± 0.4). The two short-horizon backcasts that can be scored favour the
  market's 50% level over fair B.
- Fair B's 24c disagreement on M-3.30 is the P4-06/P4-09 pattern: the model disagrees with the whole ladder, and that
  selects the model's error.
- Shadow-log only. No build, no seat request.

## 5. Pre-registered forward kill test (no orders; the PM records by hand with public get_market)
**Frozen parameters:** φ = 0.872, σ_B = 6.27c·√(h/7), r = (last settled Monday midpoint − the Monday two weeks earlier)/14.
X0 = the latest **settled** KXAAAGASD bracket midpoint, available after 15:00Z each day. Fair B P(YES at x) =
1 − Φ((x − (X0 + φ·r·h))/σ_B), where h = days from X0's date to the target.

**Rows to record:**
- **R0:** this report (M only, table §3).
- **R1:** Mon Dec 14, after 15:00Z. M, and W-26DEC21 if listed.
- **R2:** Thu Dec 17, about 16:00Z. M and W-26DEC21.
- **R3:** Mon Dec 21, after 15:00Z. M and W-26DEC28.
- **R4:** Thu Dec 24, about 16:00Z. M and W-26DEC28.
- **R5:** Mon Dec 28, after 15:00Z. M only.

**Each row records:** fetched_at; X0; r; fair B mean; and, for every strike with mid 5-95c, YES bid/ask/sizes, mid and
fair B. Also the ladder's 50% level (linear interpolation of mids).

**Scoring:** W-26DEC21 settles Dec 21, W-26DEC28 settles Dec 28, M-26DEC31 settles Dec 31 (15:00Z, Kalshi `result`). Read
the brackets as in §1.

**Kill fair B if ANY of:**
- **K1:** pooled Brier over M rows R0-R5, strikes 3.10-3.50, is ≥ the pooled Brier of the mids. For R0 alone at 3.30:
  - Dec 31 ≤ 3.30 gives fair B 0.335 against the mid's 0.096.
  - Dec 31 > 3.30 gives 0.177 against 0.476.
- **K2:** |fair B mean − realised| > |W 50% level − realised| in ≥ 3 of the 4 W rows (R1-R4).
- **K3:** the realised Dec 31 value is outside R0's fair B mean ± 2σ_B = 3.3195 ± 0.195, i.e. [3.124, 3.515].

**Even with no kill**, fair B advances only to a January re-run with the same frozen φ. One month is one path.

## 6. Could a bot compute fair B from Kalshi alone?
- **Partly.**
  - `ctx.settled` is filled only for markets in the engine's `must` set: held, resting or `ctx.watch`ed by any bot
    (`engine/fetch.py:46`, `engine/adapters/kalshi.py:270-276`). It is pruned after 30 days (`engine/runner.py:448`).
  - `data/meta/settled.json` holds **no** KXAAAGAS* market today (926 entries, one "GAS" hit, a basketball game).
  - So a bot sees a gas result only if it watched that strike before settlement.
- **What it would watch.**
  - Each Sunday evening (final hours before the 04:59Z Monday close), the two KXAAAGASW-<Mon> strikes straddling the
    ladder's 50% crossing. On weekdays, optionally the two KXAAAGASD-<date> 0.5c strikes straddling the crossing.
  - Strikes are inserted dynamically (W-26DEC14 has 3.4250/3.4300/3.4350), so the bot must pick them from the live ladder.
    It cannot hard-code them.
  - That is 2-4 watch slots a week, out of the cap of 20. Add 3-5 M strikes (3.10-3.50) for depth and prints.
  - The vol24 > 0 archive filter is irrelevant to the bot's live view of P5 priority series. It matters only for replay.
    Watching the strikes also archives them (`2026-12-13-archive-vs-live-universe.md`).
- **Simpler and equivalent.** Store the last pre-close D/W 50% crossing in `ctx.memory` each day. The D ladder priced Dec 14
  at 3.4172 at 21:35Z (script §6), against the bracket midpoint of 3.4175.
- **What it cannot do.**
  - Backfill: φ needs about 10 weeks of history, so it must be a frozen PARAM from this in-sample study.
  - See whatever moved M on Dec 11.

## Appendix: script output (`python3 pods/P5/research/gas_trend_persistence.py`, run 2026-12-13 ~22:25Z)
```
## 1. Level series (midpoints of settled brackets; last row live)
2026-10-12  (4.340, 4.360]  mid 4.3500  W
2026-10-19  (4.280, 4.300]  mid 4.2900  W
2026-10-26  (4.280, 4.300]  mid 4.2900  W
2026-11-02  (4.160, 4.180]  mid 4.1700  W
2026-11-09  (4.000, 4.020]  mid 4.0100  W
2026-11-16  (3.800, 3.820]  mid 3.8100  W
2026-11-23  (3.620, 3.640]  mid 3.6300  W
2026-11-30  (3.500, 3.520]  mid 3.5100  W
2026-12-07  (3.475, 3.480]  mid 3.4775  W+D
2026-12-14  (3.415, 3.420]  mid 3.4175  LIVE D ladder, unsettled
weekly changes (c): -6.00 +0.00 -12.00 -16.00 -20.00 -18.00 -12.00 -3.25 -6.00
daily changes Dec 7->14 (c): -2.00 +0.50 +0.00 -1.00 -2.00 -1.00 -0.50

## 2. Persistence of weekly changes
[settled only (Oct 12 - Dec 7)] n changes 8, mean -10.91c/wk, sd 7.20c, RMS 12.82c
   lag-1 Pearson r = +0.482 (n pairs 7; naive SE 1/sqrt(n) = 0.38)
   AR through origin: phi = 0.864 (SE 0.197), residual RMS 6.60c, pairs 7
   AR with intercept: a = -5.44c, b = +0.514 (SE 0.417), pairs 7
[incl. live Dec 14] n changes 9, mean -10.36c/wk, sd 6.93c, RMS 12.25c
   lag-1 Pearson r = +0.537 (n pairs 8; naive SE 1/sqrt(n) = 0.35)
   AR through origin: phi = 0.872 (SE 0.185), residual RMS 6.27c, pairs 8
   AR with intercept: a = -5.05c, b = +0.537 (SE 0.344), pairs 8
   bracket-width MC (5000 draws, incl. Dec 14): r 5/50/95% = +0.451/+0.527/+0.591; phi 5/50/95% = 0.836/0.868/0.895

## 3. One-week-ahead out-of-sample check (leave-one-out phi, origin AR)
   target 2026-10-26: actual  +0.00c  RW err  +0.00  AR(phi_loo=0.90) err  +5.38
   target 2026-11-02: actual -12.00c  RW err -12.00  AR(phi_loo=0.87) err -12.00
   target 2026-11-09: actual -16.00c  RW err -16.00  AR(phi_loo=0.82) err  -6.21
   target 2026-11-16: actual -20.00c  RW err -20.00  AR(phi_loo=0.78) err  -7.51
   target 2026-11-23: actual -18.00c  RW err -18.00  AR(phi_loo=0.86) err  -0.80
   target 2026-11-30: actual -12.00c  RW err -12.00  AR(phi_loo=0.94) err  +4.91
   target 2026-12-07: actual  -3.25c  RW err  -3.25  AR(phi_loo=0.95) err  +8.10
   target 2026-12-14: actual  -6.00c  RW err  -6.00  AR(phi_loo=0.86) err  -3.19
   RMSE: random walk 12.82c, AR 6.79c, n = 8
   AR closer than RW in 5/8 weeks

## 4. Horizon ~17 days: realised 2-week-ahead vs prior 2-week change (overlapping, same regime)
   from 2026-10-26: prior 2wk  -6.00c  next 2wk -28.00c  ratio +4.67
   from 2026-11-02: prior 2wk -12.00c  next 2wk -36.00c  ratio +3.00
   from 2026-11-09: prior 2wk -28.00c  next 2wk -38.00c  ratio +1.36
   from 2026-11-16: prior 2wk -36.00c  next 2wk -30.00c  ratio +0.83
   from 2026-11-23: prior 2wk -38.00c  next 2wk -15.25c  ratio +0.40
   from 2026-11-30: prior 2wk -30.00c  next 2wk  -9.25c  ratio +0.31
   origin slope next2wk ~ prior2wk = 0.782, n = 6 (overlapping windows, effective n ~ 3)

## 5. Fairs for KXAAAGASM-26DEC31 (Dec 31 AAA value), pre-declared rules
   X0 3.4175; h 17 d; recent rate r -0.661c/day (Nov 30 -> Dec 14)
   A: mean 3.4175, sd 19.09c   |  B: phi 0.872, drift -9.80c, mean 3.3195, sd 9.77c
   diagnostic: daily changes Dec 7-14 mean -0.857c sd 0.945c (n 7); iid sqrt(17) scaling -> 3.90c
   market-implied (probit through 3.20 and 3.30 mids): mean 3.2604, sd 7.99c, implied drift -15.71c = -0.924c/day

   | strike | YES bid (size) / ask (size) | fetched_at | mid | fair A | fair B | B edge YES@ask | B edge NO@1-bid | fee/ct @C=100 |
   | 3.20 | 0.76 (5787) / 0.79 (2950) | 2026-12-13T22:18:50.538Z | 0.775 | 0.873 | 0.889 | +8.8c | -14.2c | 1c / 1c |
   | 3.30 | 0.30 (2046) / 0.32 (2000) | 2026-12-13T22:18:50.525Z | 0.310 | 0.731 | 0.579 | +24.4c | -29.4c | 2c / 1c |
   | 3.40 | 0.08 (4103.12) / 0.09 (5646.43) | 2026-12-13T22:18:50.552Z | 0.085 | 0.537 | 0.205 | +10.9c | -13.0c | 1c / 1c |
   | 3.50 | 0.03 (12608) / 0.04 (6818) | 2026-12-13T22:17:53.437Z | 0.035 | 0.333 | 0.032 | -1.0c | -0.5c | 0c / 0c |

## 6. Archive: market-implied 50% level of W-26DEC14 and M-26DEC31 by day (last frame of each day)
   2026-12-09 0136Z: W 3.4365 (9 strikes) | M 3.4019 (10 strikes) | D 26DEC09 3.4587 (2 strikes)
   2026-12-09 2331Z: W 3.4477 (5 strikes) | M 3.4016 (8 strikes) | D 26DEC10 3.4628 (2 strikes)
   2026-12-10 0001Z: W 3.4458 (3 strikes) | M 3.4016 (8 strikes) | D 26DEC10 no crossing (1 strikes)
   2026-12-10 2356Z: W 3.4299 (2 strikes) | M 3.3583 (6 strikes) | D 26DEC11 3.4518 (2 strikes)
   2026-12-11 0026Z: W 3.4263 (2 strikes) | M 3.3570 (6 strikes) | D 26DEC11 no crossing (1 strikes)
   2026-12-11 1641Z: W no crossing (2 strikes) | M 3.2603 (7 strikes) | D 26DEC12 no crossing (1 strikes)
   2026-12-13 0600Z: W no crossing (2 strikes) | M 3.2678 (7 strikes) | D -
   2026-12-13 2135Z: W no crossing (1 strikes) | M 3.2602 (7 strikes) | D 26DEC14 3.4172 (2 strikes)

## 7. Backcast: fair-B mean (as-of info only) vs the market 50% level in the same frame
   W-26DEC07 from Dec 1: X0 3.5100, phi 0.938, r -2.143c/d, h 7d -> fairB 3.3693 | market 3.5013 [MACRO-008 doc, Dec 2 00:09-01:41Z probit mean 3.5008-3.5018 (not re-read)] | realised 3.4775: fairB err -10.82c, market err +2.38c
   W-26DEC14 from Dec 8 settle: X0 3.4575, phi 0.864, r -1.089c/d, h 6d -> fairB 3.4010 | market 3.4365 [snap 12-09 0136Z (sec. 6)] | realised 3.4175: fairB err -1.65c, market err +1.90c
   W-26DEC14 from Dec 10 settle: X0 3.4625, phi 0.864, r -1.089c/d, h 4d -> fairB 3.4248 | market 3.4299 [snap 12-10 2356Z (sec. 6)] | realised 3.4175: fairB err +0.73c, market err +1.24c
   M-26DEC31 from Dec 8 settle: X0 3.4575, phi 0.864, r -1.089c/d, h 23d -> fairB 3.2410 | market 3.4019 [snap 12-09 0136Z (sec. 6)] | unsettled (Dec 31)
   M-26DEC31 from Dec 10 settle: X0 3.4625, phi 0.864, r -1.089c/d, h 21d -> fairB 3.2648 | market 3.3583 [snap 12-10 2356Z (sec. 6)] | unsettled (Dec 31)

## 8. Specification sensitivity of the Dec 31 mean (not pre-declared; shows model uncertainty)
   AR with intercept iterated 2.43 wk: drift -22.11c -> mean 3.1964
   last 1 wk rate -0.857c/d x phi 0.50: mean 3.3446
   last 1 wk rate -0.857c/d x phi 0.87: mean 3.2907
   last 1 wk rate -0.857c/d x phi 1.00: mean 3.2718
   last 2 wk rate -0.661c/d x phi 0.50: mean 3.3613
   last 2 wk rate -0.661c/d x phi 0.87: mean 3.3198
   last 2 wk rate -0.661c/d x phi 1.00: mean 3.3052
   daily Dec 7-14 rate -0.857c/d x phi 0.50: mean 3.3446
   daily Dec 7-14 rate -0.857c/d x phi 0.87: mean 3.2907
   daily Dec 7-14 rate -0.857c/d x phi 1.00: mean 3.2718
   last 4 wk rate -1.402c/d x phi 0.50: mean 3.2983
   last 4 wk rate -1.402c/d x phi 0.87: mean 3.2102
   last 4 wk rate -1.402c/d x phi 1.00: mean 3.1792
```
Note on §7: the "realised" Dec 14 value is the live, unsettled D bracket. Re-score after Dec 14 15:00Z.

### R1 — Mon Dec 14 (PM, public get_market / get_event_odds, fetched 2026-12-14T21:29Z)
- X0 = 3.4175: KXAAAGASD-26DEC14 3.4100 Y, 3.4150 Y, 3.4200 N, 3.4250 N (all `finalized`), so (3.415, 3.420]. Weekly W-26DEC14
  settled 3.4200 N / 3.4250 N (3.4000 sat at 99c bid at the close). r = (3.4175 − 3.51)/14 = −0.661c/day (same as R0: the
  Dec 14 anchor R0 used was the live D bracket, which is where it settled).
- **M-26DEC31** (h = 17, fair B N(3.3195, 9.77c)): 3.20 78/79 (1927.52/4217), mid 0.785, fair B 0.889 · **3.30 26/27
  (2038/2000), mid 0.265, fair B 0.579** · 3.400 6/7 (1540/4747), mid 0.065, fair B 0.205. Ladder 50% level (linear) 3.255.
  M-3.30 fell 4.5c since R0 (0.310 → 0.265): the market moved away from fair B.
- **W-26DEC21** (h = 7, fair B N(3.3772, 6.27c)): 3.3600 15/16 (2000/1029), mid 0.155, fair B 0.608 · 3.3800 9/10, mid 0.095,
  fair B 0.482 · 3.4000 6/7, mid 0.065, fair B 0.358. Strikes ≥ 3.42 at 1/2c. The 50% level is below 3.36 (page 1 of the
  event ends at 3.36; lower strikes not read this shift), so the W ladder and fair B already disagree by > 2 sd on the
  Dec 21 number: the market prices a faster fall than −0.66c/day. Dec 21 settles it.
