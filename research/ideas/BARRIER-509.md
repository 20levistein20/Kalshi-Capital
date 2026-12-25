---
id: BARRIER-509
title: "When will X hit $B" deadline touch markets (KXWHEN WTI / gold / silver) from hourly-candle vol, checked against the ladder's own vol
family: barrier
desk: P5
mandate: P5
author: "developer subagent for quant P5 (bell A shift), strategies/p5_path/p5_when_touch.py"
status: gated
claimed_by: null
created: 2026-12-25
---

## Hypothesis
KXWHENWTIHIT, KXWHENGOLDHIT and KXWHENSILVERHIT list one YES market per monthly deadline for "will the Pyth one-minute close reach at least $B after <window start> and before <deadline>". A deadline rung is a single up-barrier touch of the underlying, so its fair value is a closed form of the distance to the barrier, the time to the deadline and the vol. The hypothesis is that some rungs are priced off a narrative about a round number (oil to a headline price, gold to a milestone) and not off that closed form, so a taker can buy the cheap side after fees. This is the rewrite of the 'when' branch of `p5_touch_race.py` (BARRIER-502), which has produced zero fills for two reasons fixed here. No edge is claimed; this file records a gated bot and what its replay measured.

## Mechanism (why the edge exists and who is on the other side)
Who pays: retail buyers of round-number touch stories, one deadline at a time, on thin books (displayed depth of 1 to 2,268 lots, median 100; spreads of 3 to 10c, median 10c, on every sixth frame). Why they keep paying: each rung is bought as its own story, while the rungs of one barrier are one nested family whose prices must be consistent with one vol. This is a stated mechanism, not a measured one: the replay below found no rung where the model beat the market after fees.

Model (all of it in `strategies/p5_path/p5_when_touch.py`):
- Level S = the perp's index `ref` / contract size. P(touch) = N((h - b)/s) (S/Be) + N(-(b + h)/s), b = ln(Be/S), s = vol sqrt(T), h = s^2/2, Be = B lifted by the one-minute monitoring shift 0.5826 vol sqrt(60 s / year) (a martingale lognormal, no drift).
- Vol = realised vol of up to 336 hourly candle closes (`perp_hist(pk, 'mid', 'hourly', n=336, und=True, open_only=True)` then `realized_vol_bars(..., 3600)`; trading hours only, a weekend is one gap return over its true elapsed time), at least 100 points over at least 5 days or the bot refuses. Shrunk toward a long-run prior with weight 0.3 (0.15 inside 3 months), no multiplier, no floor.
- Ladder check: the same underlying's terminal ladders (daily, weekly, monthly, year-end series) are fitted in the frame: probit of the rung mids is linear in ln K with slope -1/(vol sqrt T), farthest ladder with at least 4 rungs and R^2 >= 0.9 wins. That implied vol enters the evaluated band as a fourth point, and a model vol under 0.75x the ladder's refuses the rung. With no usable ladder the default stands aside (`need_ladder` 1).
- Band: P is evaluated at vol x 0.8, x 1.0, x 1.2 and at the ladder's vol; lo = min and hi = max of the numbers (not assumed monotone). YES needs lo - ask - fee >= min_edge; NO needs (1 - hi) - NO ask - fee >= min_edge and a YES bid <= 0.7. `fair` on every order is P at the central vol; the tested edge is the worst-case one (the log shows both).
- Parse: the barrier is segment 2 of the id split on ':' and '-' (K, series, barrier, window, deadline); 'P' is a decimal point; the event ticker must agree; anything else returns None.
- Stand-asides (each counted in the bot's memory `fn`): perp closed, `ctx.perp_ref_age` over 1800 s, perp mid more than 1.5% from its index, history short, B <= S, ln(B/S) under the 1% band, the perp's own hourly high since the window start within 1% of B, fewer than 5 days to the deadline, spread over 12c, displayed depth under 5 lots, ask outside 3-97c.
- Sizing: `size_usd` 25 x size multiplier, at most 0.9 of `ctx.limits.market_loss`, at most 0.9 of `subject_loss` less what the same `ctx.subject` already holds (all deadlines of one barrier share one subject), at most half the displayed depth; `max_open` 3 and `max_per_und` 1, so rungs of one underlying never stack.
- Exit: sell when fair < bid - take_gap (0.03) or fair < average price - 0.15. A closed perp is not judged. A held rung whose barrier the perp has printed is valued at 0.9 (it can be sold if the bid is far above that value's complement, never bought).

## Markets and data
- Series: KXWHENWTIHIT (perp KXWTIFUTURE), KXWHENGOLDHIT (KXGOLDPERP), KXWHENSILVERHIT (KXSILVERPERP). Settlement text (data/meta/rules.json): any one-minute closing price published by Pyth at least $B after the window start and before the deadline.
- Data: perp quote (`ref`, `ref_ts`, `open`), 30 days of Kalshi hourly candles (`data/cache/perp_candles.json`, 2026-11-25 to 2026-12-25), the terminal ladders in `ctx.markets`.
- Clock: slow (30 min): horizons are days to months.

## Expected edge net of fees and spread, and capacity
Fee: taker `ceil(0.07 C P (1-P))`: 0.75c per lot at P 0.12, 1.65c at 0.38, 1.75c at 0.50. A rung needs a worst-case band edge of 6c (band 4-12c) after the ask and the fee. Measured, not expected: 0 of 154 priced rung-frames cleared 0c at the default; the best was -2.4c (NO, gold at the deepest rung). Capacity: at most 3 open, about $25 each; displayed depth on the rungs seen was 1 to 2,268 lots (median 100).

## Kill condition (pre-declared)
After 30 settled touch trades, the hit rate of the rungs we sold exceeds the model's mean P(YES) by more than 5 points, or net P&L after fees is negative; or 14 days with no fill (then the idle rule applies anyway: the replay says this bot may never fill at the default); or any fill whose logged ladder vol is under 0.75x of the ladder's, or whose model vol was a floor.

## Risks and failure modes
- Zero drift and lognormal paths; no jump term (oil headline gaps, gold trend); the Pyth feed and the perp index can differ (unmeasured here; the 1% band and the perp-high guard are only a proxy).
- The ladder reference is days to ten days out while a touch deadline is up to 100 days out: a vol term structure is not modelled, so the ladder point in the band is a sanity bound, not the right vol for April.
- LESSONS Batch 9 (floor under the market's vol): no floor, the vol used and the ladder's are logged on every tick and carried in every order tag; a model vol under 0.75x the ladder refuses. LESSONS Batch 9 (band direction): lo and hi are min and max over the evaluated points; for an up-touch P rises with vol on every rung (checked on the traces of all three seeded runs: the band's minimum was the 0.8x vol on every priced rung-frame, 866 of 866 over default, variant 1 and variant 3 combined with overlaps counted per run; its maximum was the 1.2x vol or the ladder's, never the 0.8x or 1.0x one).
- Thin sample: see the next section; one independent barrier per underlying.

## Results (all numbers I got; replay of the ledger's 244 frames, 12-19 23:36Z to 12-25 04:00Z)
Gate: `python3 scripts/admit.py strategies/p5_path/p5_when_touch.py` -> SHIP on the first full run, hash c98f859a48caebe6, warning "never traded in three synthetic worlds"; research/gate/p5_when_touch.json.

`scripts/backtest.py` (default params): sim#0 and sim#1 480 steps 0 fills; snaps 244 steps 0 fills; candles 715 steps 0 fills (no KXWHEN market exists in candle mode); 0 errors. These runs are not informative about pricing: the backtester's sandbox has no candle cache, so `perp_hist(..., 'hourly')` only holds what the replay itself stitched and the bot refused with `short_history` on 202 frame-underlyings out of the 207 frames (of 244) that held a KXWHEN market (52 more were closed-perp frame-underlyings), and 0 rung-frames were priced.

Seeded replay (same engine and sandbox as `backtest.py snaps`, with `data/cache/perp_candles.json` and `data/meta/rules.json` copied in; the engine cuts every candle at ts <= the frame's time; script in the notes file), last 4.9 days so the idle rule does not retire the sandbox bot before the final frames: 230 frames replayed, 195 held a KXWHEN market, 489 rung-frames, 38 perp-closed frame-underlyings, 2 stale-ref (silver, the 12-25 frames, ref age about 7 h), 24 wide or one-sided books.
- Default (min_edge 0.06, ladder needed): 154 rung-frames priced (WTI 107 of 338 with a ladder in the frame, gold 47 of 47), 231 stood aside for no ladder; 0 orders; best net edge after fee and band: YES -7.0c, NO -2.4c; median -9.0c. Model vol 0.31-0.34 WTI, 0.223-0.227 gold; ladder vol present on those 154 rows, model / ladder 0.77-1.08, median 0.90 (no `under_ladder` refusal fired).
- Variant 1 (`need_ladder` 0): 385 priced, 0 orders; best net edge +1.1c (YES, WTI rung ending Jan 1, T 8-11 days).
- Variant 2 (`min_edge` 0.04): 154 priced, 0 orders; same distribution as the default.
- Variant 3 (`need_ladder` 0, `min_edge` 0.04, `vol_unc` 0.1, the loosest legal setting): 327 priced, 1 order. 12-22 13:08Z, WTI Jan rung YES 55 lots at 0.12, fee $0.41, logged fair 0.2331, logged edge at fill +0.1131, worst-case band 0.1865-0.277 so tested net edge +5.9c; the frame's WTI index had jumped to 84.8 from 81.7 six hours earlier; no ladder was available on that frame. Marked at the bid: 0.09 one hour later, 0.01 a day later, nothing settled (the rung ends Jan 1). That is -$1.65 and -$6.05 on the lot at the bid before the fee, one observation.
- Every run: 0 errors, 0 rejects, status active. Plumbing check with quotes overwritten (not evidence; harness in the notes): a rich YES quote gave a NO buy of 63 lots at 0.38 (fee $1.04, logged edge +0.29), a collapsed YES quote gave the exit (sold 63 at 0.86, fee $0.54), then a YES buy of 150 at 0.14; 3 fills, 0 rejects, 0 errors.
- Parse: 21 distinct KXWHEN ids (6 in the snaps, 21 in rules.json) parse 21 of 21; five malformed ids return None.

## What is NOT proven
- No edge. Nothing here is a settled outcome: no KXWHEN market has settled, so every P&L number is a mark at the bid.
- The snaps hold only 6 distinct rungs (four WTI deadlines on one $90 barrier, one gold $4,000 and one silver $50 rung): about three independent underlying/barrier pairs, and the silver rung was seen in two frames only, both with a stale ref.
- That the ladder's vol (1.5 to 10 days) says anything about the vol to a deadline 40 to 100 days out; that Pyth and the perp index touch together; that zero drift is right; that the 0.8x/1.2x band covers vol error at 100 days.
- That the one variant-3 fill is anything but a loss-making sample of one.
- The quote-overwrite plumbing run proves the order, size, exit and reject paths run; it says nothing about prices.

## Sources (each opened by the author; the reviewer opens them again)
- LESSONS.md Batch 9 (P7-01, 2026-12-25) — a fair that was the vol floor under the ladder's vol (0.18 against 0.23-0.27) and a worst-case band tested in the wrong direction; the two failures this bot is built against.
- research/notes/barrier-r-20261224-touch-implied-vol.out.txt — the touch books quoted vol is closer to realised (mean |ln| 0.139) than to the ladder's (0.217) on 268 tight rung-frames; the gold ratio touch/ladder 1.09, WTI 0.81.
- data/meta/rules.json — the KXWHEN rule text (Pyth one-minute close at least $B after the window start and before the deadline).
- STRATEGY_GUIDE.md section 3 (perps: hourly candles, open_only, `perp_ref_age`) and `engine/sdk.py`, `engine/perptape.py` — what `perp_hist(..., 'hourly')` returns and how it is cut at the frame time.
- pods/P5/NOTES.md 2026-12-20 to 2026-12-25 — the `parse_when` segs[1] bug and the diluted-bar vol that left BARRIER-502's 'when' branch with zero fills.
- No external page was opened for this idea.
