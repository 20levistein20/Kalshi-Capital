# P2-04 "fit lost" exit study (CRACK-209), 2026-12-23, desk P2

Script `p2-fitlost-exit-study-2026-12-23.py`, raw output `p2-fitlost-exit-study-2026-12-23.out.txt`, mutant source tested
`p2-fitlost-exit-study-2026-12-23.mutant-candidate.py.txt`. Idea file `research/ideas/CRACK-209.md` (arms, definitions and the decision
rule were written there before the replay). Paper only; nothing under data/, engine/, fund/, config/, scripts/, tests/ touched.

## Verdict
**No mutant written.** The first live "fit lost" exit was not a flicker, and managing on the frozen entry fit would have lost more
on that trade. The pre-registered rule (b) fails (mutant total net $-42.07 vs parent $-31.39 at z_in 2.0), so `p2_crack_ou_m3.py`
was not created and no gate or backtest was run. n is tiny (see below): this is "no support", not "refuted".

## Method (all read-only)
- Driver: the bot's own `CrackOUOpenBook` (P2-04 live PARAMS, roster has no override) through `engine.sdk.Context` with a stub
  account; a stub broker fills at the displayed bid/ask (buy ask, sell bid) with `config/fund.json` perps.fees.taker_bps = 12 bps
  of notional per fill: the 4 fills of a pair round trip cost about 48 bps of the mean leg notional in fees; the spread is paid inside the fill prices
  (so it is inside the gross column of the out file). No funding. Sizing depth unlimited (n = 2500 notional; live was depth-limited to about
  $2.25k, results are in bps).
- D30 = the ledger's 173 slow-tick snapshots (`data/snaps`, 12-19 23:36Z .. 12-23 15:43Z) for the current quote and bar, stored
  `perp_bars.json` rows of earlier slots only for history. DH = 190 hourly-candle ticks (`perp_candles.json`, diesel/RBOB
  12-10 16:00Z .. 12-23 00:00Z; label = end of hour; spread = median open-bar spread fraction, the backtester's convention).
  DH runs a 30-minute-clock bot on an hourly clock (hl and time stop are in bars, `age` in 30-minute units): a plumbing view only.
- **Look-ahead trap found and fixed (Amendment 1 in CRACK-209).** `perptape.update` runs on every tick (fast ticks too), so the stored
  bar row of the current slot is an end-of-slot quote up to about 25 min after the slow tick saw it (07:35:02Z snapshot diesel mid
  3.3613, stored 07:30 bar 3.34325). A first replay from the stored rows ("run 0") entered at 07:00Z, not 07:35Z; it was discarded.
  Replaying the snapshots reproduces the live trade: entry 07:35Z diesel long z -2.06 (identical), exit 14:12Z "fit lost" (identical),
  replay net $-31.39 = -125.6 bps vs live $-29.69 (about -132 bps; the live fill walked about 5 bps into the book).

## 1. How many ticks after entry does fit_ return None, and why
Per product, all replayable ticks (a fit can exist only from the 97th joint open bar: D30 from 12-22 23:55Z, DH from 12-16 19:01Z).

| set / product | eligible ticks | valid | fit-None ticks | onsets (valid->None) | None runs (closed) | cause of every None after eligibility |
|---|---|---|---|---|---|---|
| D30 diesel | 32 | 28 | 4 | 1 | none closed; the run is still open (4 ticks at data end) | t > t_max (-1.5): 4/4 |
| D30 RBOB | 32 | 0 | 32 | 0 (never valid) | one run of 32, never recovered | t > t_max: 32/32 |
| DH diesel | 95 | 83 | 12 | 5 | lengths 1, 1, 2, 2, 6 | t > t_max: 12/12 |
| DH RBOB | 95 | 95 | 0 | 0 | - | - |

- P(None at t+1 | valid at t): D30 diesel 1 of 28 = 3.6%; DH diesel 5 of 77 = 6.5%. Of the 6 diesel None runs, 4 were 1-2 ticks and recovered
  (hourly proxy), 2 were persistent (6 ticks DH; the live event, 4+ ticks and counting).
- Cause: **only the t-statistic bound (t > -1.5)**. b >= 0, phi outside (0,1) and the |mu - mean| > 2 ssd check never fired after eligibility;
  "short" is only the pre-warm-up state. Bars aging out cannot be the cause on this data: the window n = 336 was never reached (D30 about 125
  joint bars, DH about 190), so the window was still expanding. The onsets sit at the threshold: DH t -1.52 -> -1.41, -1.56 -> -1.45, -1.55 -> -1.48,
  -1.57 -> -1.49, -1.63 -> -1.49 (a hover of 0.01 to 0.1 on the bound); the D30 live onset was -1.68 -> -1.47.
- Ticks from entry to the first fit-less held tick (parent): D30 diesel z 2.0 entry 07:35Z -> #13 (6.6 h later), exit "fit lost"; D30 diesel z 1.5 entry 06:33Z ->
  no fit-less tick, time stop at #13; DH diesel z 1.5 entry 12-17 11:01Z -> #1 (one hour later), exit "fit lost". RBOB: no entry on D30 (never a valid fit);
  on DH RBOB entered at z 2.0 (12-22 18:01Z) and z 1.5 (16:01Z) and was still open at the data end (marked -45.9 and -64.8 bps), never fit-less while held.

## 2. The live trade, tick by tick (section F of the out file)
Entry fit mu0 59.447, sd0 0.610, hl 5.7 bars. The crack never reverted: z under the refit stayed -1.2 to -2.2 for 6.6 h while the
frozen-fit z drifted from -2.06 to -3.4; at 14:12Z t = -1.47 (fit lost), then t = -1.08, -0.93, -0.96 at the next three ticks (None for
4 ticks, no recovery) and the crack kept falling (57.37 -> 56.90 -> 56.75 $/bbl, frozen z -4.18, -4.42). So the live "fit lost" was
the fit reporting that the series had stopped looking mean-reverting, and it stayed lost: persistent, not a flicker.

## 3. Parent vs mutant (M3: frozen entry fit, exit on other rules or after N = 4 fit-less ticks), same replay, same costs
As-live (both products, the bot picks the larger |z|). Win = net > 0 after fees and spread. Day cluster = distinct entry UTC dates.

| set | arm | trades | wins | win rate | mean net bps / trade | sum net $ | day clusters | exits |
|---|---|---|---|---|---|---|---|---|
| D30 | P0 parent z 2.0 | 1 | 0 | 0% | -125.6 | -31.39 | 1 | fit lost |
| D30 | V2 mutant z 2.0 | 1 | 0 | 0% | -168.3 | -42.07 | 1 | stop z (14:42Z, 2 fit-less ticks) |
| D30 | V1 parent z 1.5 | 1 | 0 | 0% | -147.1 | -36.76 | 1 | time stop |
| D30 | V3 mutant z 1.5 | 1 | 0 | 0% | -147.1 | -36.76 | 1 | time stop (identical to V1, no fit-less tick) |
| DH | P0 / V2 z 2.0 | 0 | - | - | - | - | - | 1 RBOB open at data end, -45.9 bps marked (both arms) |
| DH | V1 parent z 1.5 | 1 | 0 | 0% | -86.9 | -21.72 | 1 | fit lost after 1 tick; plus 1 RBOB open at end (-64.8 bps) |
| DH | V3 mutant z 1.5 | 1 | 0 | 0% | -68.8 | -17.20 | 1 | fit lost after N = 4 (held 17 ticks, 2 short episodes recovered) |

Pooled over D30 + DH (overlapping calendar days 12-19..12-23, so not independent): z 2.0 parent 1 trade, mean -125.6 bps; mutant 1 trade, mean -168.3 bps; mutant minus parent
$-10.68 total and -42.7 bps per trade; worst-trade ratio 1.34. At z 1.5 parent 2 trades -117.0 bps, mutant 2 trades -107.9 bps (mutant minus parent $+4.53, +9.1 bps), driven by one hourly-proxy trade.
Held fit-less episodes under the mutant: 4 (D30 z 2.0: 1, not recovered; DH z 1.5: 3, of which 2 recovered in 2 ticks and 1 reached N = 4).
Per product (diesel only, RBOB only) the numbers are the same trades, except RBOB which never traded closed.

Pre-registered rule: (a) >= 1 parent fit-lost exit and >= half of the held episodes short and recovered: met only at the boundary (2 of 4);
(b) mutant pooled total net >= parent and mean bps >= parent at z 2.0: **FAILED** (-$10.68, -42.7 bps); (c) worst trade <= 1.5x: met (1.34).
All three had to hold, so no mutant file.

## What this does and does not say
- n is tiny: 1 live trade, 1 replayed trade at the live setting on 4 days of 30-minute data (32 eligible ticks), 1 closed hourly-proxy trade, one product
  (RBOB has no D30 fit at all), one regime (a falling crack). Win rate 0 of 4 closed trades in every arm, so there is no edge claim in either direction and
  any lift of the mutant would have been a plumbing fix, not proven alpha. Day clusters: 1 (z 2.0) and 2 (z 1.5).
- What is supported: (i) fit loss is entirely the t bound; (ii) in the hourly proxy short None runs do occur (4 of 6 diesel runs <= 2 ticks), so a flicker
  mechanism exists, but the single live event was a persistent loss and the frozen fit lost $10.68 more on it; (iii) with `t_max` -1.5 the RBOB crack has no valid
  D30 fit at all on 4 days of bars.
- Not tested (outside the three allowed variants): N = 2 or 8, a different t bound, a hysteresis on t_max (e.g. exit only when t > -1.2), management on the refit
  window. A hysteresis on the validity test is the natural next idea, but a single-event study cannot pick its width without fitting it to the trade.
- Not verified: live fills' depth walk and funding (not modelled); DH's hourly clock vs the bot's 30-minute units; whether the same look-ahead (current bar from
  the stored row) affects earlier P2 replays that built the context from `perp_bars.json` rows (for example `research/notes/p2_gate_feasibility.py`'s `make_ctx`).
