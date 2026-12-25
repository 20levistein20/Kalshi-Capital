# LADDERFAIR-110 build: `p1_ladder_loo_rv` (quant developer, desk P1 Crude, 2026-12-25)

Built and gated, **not proven**. The ledger holds about 4 settled ladder-days per series (KXWTI 4, KXBRENTD 4, KXBRENTW 1, KXWTIW 0), so nothing here is evidence of edge, for or against.

## 1. What the file does

`strategies/p1_crude/p1_ladder_loo_rv.py`, class `LadderLooRv`, NAME "Crude ladder leave-one-out RV", POD P1, CADENCE slow. One tick:

| Step | Where |
|---|---|
| Group open markets by `m.event`. Series compared by exact membership in `("KXWTI","KXWTIW","KXBRENTD","KXBRENTW")`, strike type `greater`, numeric floor, close in the future. | `on_tick` l.179-192 (`SERIES` l.36) |
| Keep rungs with yb and ya, ya > yb, spread <= 6c (one rung per strike, tighter spread wins); mid = (yb+ya)/2. Stand aside unless >= 8 such rungs and >= 4 mids in 0.08-0.92. This also silences a decided ladder after its settle (every rung 0.01/0.99). | `clean_rungs` l.149-157; gate l.193-197 |
| Clock: stand aside in the last 45 min before close; for KXWTI also within 60 min of settle = close - 14,400 s (`settle_lag_s`). | `stand_aside` l.139-147 |
| Fit: P(S>K) = 1 - Phi((K-c)/w), weights 4p(1-p) floored at 0.05. Start = best of all pairs among the 10 rungs nearest 0.5 (curve through two rungs, scored by a truncated-quadratic loss over all rungs, so one displaced rung cannot steer the start). Then 6 passes of Tukey-bisquare IRLS around a Levenberg Gauss-Newton in probability space (pure stdlib). | `fit` l.79-112, `gauss_newton` l.43-76 |
| Leave-one-out: for each rung, fit the OTHER rungs, `fair_k` = curve at K_k. Rejected if the rung is not strictly inside the others' strike range (`edge_rung`), if w < 1.0 x median strike spacing (`narrow`), or no fit. | `loo` l.115-136 |
| Per-rung gates in order: fit rms of the others <= 3c, 0.10 <= fair <= 0.90, `|fair - mid|` <= 0.20 (a bigger gap is a jump or stale data, not a mispricing). | l.209-227 |
| Entry: YES if fair - cost_per(ya) >= 0.04, NO if (1-fair) - cost_per(na) >= 0.04 (`ctx.cost_per` carries the fee); best edge in the event only, one buy per event per tick, never a held rung, never the other side of a held rung, at most 2 held rungs per event. `fair` passed to `ctx.buy` is P(YES) clamped 0.01-0.99. | l.228-266 |
| Size: min($150 x size_mult, 0.9 x `limits.market_loss` x mult, 0.9 x `limits.subject_loss` x mult minus cost already held in the subject), and at most 50% of the displayed ask size; skip below 5 contracts. | `room_usd` l.160-168; l.258-263 |
| Hold to settlement. Only sell: LOO fair moved against the position by > 0.12 versus the fair stored at entry (`ctx.memory["ef"]`) AND bid >= cost basis - 0.01, sold with a floor at basis - 0.01. | l.215-222 |
| Log one line per tick: `ladder c 88.40 w 0.90 n 13 resid +0.090 rms 0.005` (the event with the largest rung deviation) or a stand-aside line; funnel counters in `ctx.memory["last"]` and `["cum"]`. | `tally` l.171-177; l.268-274 |

Deviations from the brief, both deliberate:
* **Self-check**: the gate's AST sandbox rejects a module-level `if __name__ == "__main__"` (checked: `line 277: only imports, constants, functions and classes at module level`). So the self-check lives outside the file: `research/notes/ladderfair-110-build-selfcheck.py` (output `.out.txt`).
* **KXWTIW settle lag**: the brief groups KXWTI/KXWTIW at close - 4 h. The ledger's weekly event closes 12-24 19:30Z (14:30 ET), which is the settle itself, the daily's close is 23:30Z; so the 4 h lag is applied to KXWTI only (`settle_lag_s = {"KXWTI": 14400}`, a PARAM, so a trader can add KXWTIW). The ledger's KXWTIW is strike type `between`, so it yields no `greater` rung and trades nothing today. The sibling note `research/notes/ladderfair-110-loo-2026-12-25.md` (not mine) reaches the same finding.

## 2. Synthetic self-check (pure fit), `ladderfair-110-build-selfcheck.out.txt`

Ladder c = 88.40, w = 0.90, 13 rungs at 0.5 spacing, mids clipped 0.01-0.99, flag = LOO fair differs from the rung's mid by >= 5c among rungs that pass the rms and 0.10-0.90 gates.
* Clean ladder: no flags. The full fit returns c 88.4001, w 0.8998, rms 0.0048.
* One rung displaced by +/-8c, every rung in turn: each of the 5 rungs whose fair is in 0.10-0.90 (the candidate band) is flagged and nothing else is, both signs, 0 failures (an 8c displacement of a wing rung is not a candidate by design).
* Same with +/-1c uniform noise on every mid, a random interior rung displaced +8c, 200 trials: the displaced rung is flagged in 200/200, **but a neighbour is flagged as well in 15/200 (7.5%)**. A neighbour's LOO fit still contains the displaced rung, and this ladder has only about 5 interior rungs (w = 1.8 spacings). Wider ladders (w/spacing 3 or 4) showed 0% in my sweep. The per-event "best edge only" rule limits the damage but does not remove it.
* An earlier version (Huber weights, then a bisquare from a non-robust start) flagged neighbours in 4, then 3, of the 18 clean one-rung cases; the elemental-pair start fixed that. Noted so nobody reverts it.

## 3. Gate

`python3 scripts/admit.py strategies/p1_crude/p1_ladder_loo_rv.py` (full): **SHIP**, hash `4f5faa2cdc420380` (equals sha256[:16] of the file as it stands), report `research/gate/p1_ladder_loo_rv.json`, no problems, no warnings. Smoke worlds 12.8 / 17.9 / 15.2 ms per tick (limit 400); replays of the recorded and PMB episodes: zero exceptions, zero fills (they hold no crude ladders). `--quick` was run once earlier and also SHIP. No REWORK occurred. `validate.py --strict`: valid.

## 4. Backtest (`scripts/backtest.py`, real engine, ledger snaps 12-19 23:36Z to 12-25 03:29Z, 243 frames)

The sim mode proves plumbing only. Candles mode is perps only: 0 fills, 0 P&L, nothing to judge. Judged: snaps and its out-of-sample half (`--split 0.5`, boundary about 12-22 13:30Z).

| Run | P&L | return | max dd | fills | fees | edge at fill | OOS half (P&L, fills) |
|---|---|---|---|---|---|---|---|
| default (all modes) snaps | +25.13 | +0.25% | 0.06% | 2 | 0.45 | +0.0723 | +0.62, 0 fills |
| default sim#0 (plumbing) | -116.53 | -1.17% | 4.6% | 8 | 29.72 | +0.0583 | -166.34, 2 |
| default sim#1 (plumbing) | -38.88 | -0.39% | 5.1% | 14 | 37.69 | +0.0537 | -132.84, 6 |
| default candles | 0.0 | 0 | 0 | 0 | 0 | 0 | 0.0, 0 |
| V1 `{"margin": 0.03}` snaps | -71.25 | -0.71% | 2.0% | 6 | 5.20 | +0.0539 | -202.74, 2 |
| V2 `{"min_qty": 2}` snaps | +24.48 | +0.24% | 0.06% | 3 | 0.48 | +0.0717 | +0.62, 0 |
| V3 `{"rms_max": 0.04}` snaps | -43.24 | -0.43% | 2.0% | 3 | 3.82 | +0.0951 | -204.38, 0 |

Three variants were run, no others; all are listed, the two losing ones included. Reading the OOS column: both default fills are in the in-sample half, so the default OOS half is a no-trade result (the +0.62 is mark drift of an open position). For V1 and V3 the OOS P&L is not OOS trading: it is the 12-24 settlement of the 250-lot KXBRENTW position bought in the first half, booked in the second half's curve. **The default trades nothing in the out-of-sample half.**

### Fills by settled event (`ladderfair-110-build-fills.out.txt`; P&L recomputed from outcome, fee included)

| Event | Rung / side | Qty @ px | fair (P(YES)) | edge at fill | Outcome | P&L | Runs |
|---|---|---|---|---|---|---|---|
| BRENTD 12-21 | T89.50 NO | 9 @ 0.81 | 0.1215 | +0.0685 | settled.json: YES = 0, NO pays | +1.61 | default, V1, V2, V3 |
| WTI 12-22 | T81.99 YES | 31 @ 0.20 | 0.2734 | +0.0734 | **not in settled.json**; last bid 0.97, inferred YES | +24.45 inferred (engine marks +23.52 at the 0.97 bid) | default, V1, V2, V3 |
| WTI 12-21 | T80.49 NO | 50 @ 0.32 (V1) / 2 @ 0.31 (V2) | 0.628 / 0.630 | +0.052 / +0.060 | settled.json: YES, NO loses | -16.77 (V1) / -0.65 (V2) | V1, V2 |
| BRENTW 12-24 | T88.99 YES | 250 @ 0.31 (V1) / 250 @ 0.26 (V3) | 0.362 / 0.359 | +0.052 / +0.099 | settled.json: NO, YES loses | -81.25 (V1) / -68.37 (V3) | V1, V3 |
| WTI 12-23 | T84.49 NO | 12 @ 0.75 (V1) | 0.203 | +0.047 | last bid 0.01, inferred YES=0, NO pays | +2.84 inferred | V1 |
| WTI 12-23 | T80.99 NO | 5 @ 0.22 (V1) | 0.734 | +0.046 | last bid 0.99, inferred YES, NO loses | -1.17 inferred | V1 |

By underlying-day event the default is 2 fills in 2 events: +1.61 and +24.45 (94% of its P&L from one unsettled-in-the-ledger rung, to be labelled **unproven** under the CRO rule: it does not count until `settled.json` holds it). V1 is 6 fills in 5 events and loses -70.29 (inferred outcomes included) because one 250-lot BRENTW rung loses -81.25. V3 loses -42.31 on the same BRENTW rung. Count events, not rungs or lots: all settled-result figures here are 2 to 5 events.

## 5. Funnel on the 243 recorded frames (fresh memory per frame; `ladderfair-110-build-funnel.out.txt`)

1,000 event-frames; 495 thin or decided (stand aside), 505 live; 3,028 rung-frames assessed after the gates (1,010 `edge_rung` and 44 `rung_rms` dropped, 1,504 outside fair 0.10-0.90); **11 rung-frames with an after-fee edge >= 4c, 7 of those killed by the size gate** (50% of the displayed ask below 5 contracts), 2 orders in a fresh-memory replay. LOO deviation |fair - mid|: mean 0.93c, median 0.73c, p90 1.89c, max 8.84c. Best after-fee edge per rung-frame: median -1.55c, p90 -0.03c, p99 +2.64c, max +6.65c; rung-frames >= 2c: 41, >= 3c: 25, >= 4c: 11. Mean of fair - mid by series and fair bucket is within +/-0.8c of zero (no shape bias from the normal assumption).

## 6. Defects and caveats found in my own model

1. **The signal supply is tiny and thin.** 11 of 3,028 rung-frames clear 4c after fees; most sit on asks of a few contracts. The strategy cannot be sized up on this data, and at default it earns 2 fills in 5 days.
2. **Hindsight diagnostic (not a model input).** On the 940 rung-frames whose event has an outcome (5 events), the LOO fair scores no better than the rung's own mid: Brier 0.1099 vs 0.1076 at |dev| >= 3c (31 rung-frames, 4 events), 0.0906 vs 0.0840 at >= 4c (18), 0.0670 vs 0.0548 at >= 5c (10). Rung-frames within one event are highly correlated; this says nothing is established, and the lean is against. The sibling study reports the same (ladder-day mean -4.06c at margin 0.02, not supported).
3. **A neighbour can be flagged with the displaced rung** (7.5% of noisy synthetic trials, section 2); only the largest-edge rung is traded per event, but nothing in the code checks that the winner stands out from the runner-up.
4. **The stop is almost vacuous by the brief's own wording** (exits only when the bid is within 1c of cost). It fired 0 times on real frames; it was exercised only on a synthetic ladder (YES and NO stop, underwater no-stop, small-move no-stop: `ladderfair-110-build-funnel.out.txt`, last block).
5. **`settled.json` lacks the KXWTI daily results** (the 12-22 rung above), so the backtest marks them at the last bid. Outcome inference from the last frame agreed with `settled.json` on all 27 rungs that are in both (sibling note), but it is inference.
6. **No view on level or time.** A ladder that moves on news re-centres in a few frames, and a trade bought off a stale neighbour is long a ladder-wide shift: the model is exposed to the underlying's drift in the same way as any held rung (it is not hedged; no perp is used).
7. **KXWTIW is dead code today** (type `between`); a between-ladder version would need rung differences, not built.
8. **Size is capped by `limits` but the 250-lot cheap rung shows the cap is notional, not risk**: a 0.26-0.31 YES at 250 lots risks $65-78, within the $150 / market-loss limits by design.

## 7. Files

* `strategies/p1_crude/p1_ladder_loo_rv.py` (SHIP, hash `4f5faa2cdc420380`); `research/gate/p1_ladder_loo_rv.json`; `research/backtests/p1_ladder_loo_rv.json` (default run, all modes).
* `research/notes/ladderfair-110-build-selfcheck.py` / `.out.txt`; `...-funnel.py` / `.out.txt`; `...-fills.py` / `.out.txt` (all research-only, read `data/`, write nothing, run with `python3 -I`).
* Nothing was committed or pushed; no scheduled task touched; `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` untouched; no Kalshi tool called.
