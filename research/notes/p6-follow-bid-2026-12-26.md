# P6: does following the best YES bid up fill more than holding 0.96, and at what cost per fill? (2026-12-26)

Desk P6, quant, trader request 5. Research only; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` touched, no Kalshi account tool called.
Rerun: `python3 -I research/notes/code/p6_follow_bid.py` (seconds; raw output `research/notes/code/p6_follow_bid.out.txt`; every number below is copied from it).
Labels: **[DATA]** counted from frames; **[RULE]** the paper broker's code re-implemented from `engine/broker.py` (read, not imported); **[INFER]** inference from bid/ask/last; **[ASSUMPTION]** a number the ledger cannot measure.

## Verdict (one line)
**Unmeasurable; only the algebra holds.** One cent of price costs exactly $0.30 per filled 30-lot in every state; the one observed print was at 0.95, which fills every resting bid at 0.96, 0.97 and 0.98 alike under the paper broker, so following adds no fill there and only costs; under price-time matching following could pay only if it more than doubles fills at P(NO) = 0.02 (impossible at 0.03 or more), and n = 1 print cannot say whether it does.

## Data used
- [DATA] 318 frames, 12-19 23:36Z to 12-26 17:47Z (5 more than the PM's 313), median spacing 1838 s, max 2797 s; no `data/fine`. Rungs of KXGOLDLOWM (8), KXGOLDHIGHM (8), KXSILVERLOWM (8) = 24. KXSILVERHIGHM not in scope, not read.
- [DATA] **No individual print exists** for these rungs: the trade tape (`data/episodes`, 28,331 prints in all markets) holds 0 on them. Only the cumulative `vol` field, so a "step" is the sum of prints between two frames (size = upper bound on the largest print, count = lower bound on prints).

## (1) Volume steps, book and print price (full 29-row table in the output, section Q1)
- [DATA] 29 steps on 7 rungs, 0 decreases. [INFER] side by `last` after the step against the best bid/ask before and after: NO-taker 7 (259.45 contracts), YES-taker 11 (76.44), other 11 (493.61). Print price = `last` after the step (exact for a one-print gap, the last of several otherwise).
- [DATA] **Only 1 step had a best bid at or above 0.90: KXGOLDLOWM T3650, 12-26 10:38Z to 11:09Z, +93.76, dOI +93.76, `last` 0.95 before and after, book 0.95 x200 / no ask before and after.** [INFER] a NO taker hit the 0.95 bid at 0.95; 106.24 of the 200 displayed would have been left. A bot at 0.96 or 0.97 (above the best bid) has 0 ahead; a bot at 0.95 has 200 ahead.
- The other 28 steps are on rungs quoted 0.01 to 0.85 or with no bid, and say nothing about a pinned strike. Sizes sorted: 0.01 to 194.56, median 9.96.

## (2) How often the best bid changes, and how long each level stays best
- [DATA] Pinned rungs (best bid at or above 0.95 in more than half their frames): gold LOWM T3650/T3700/T3750/T3800 and silver LOWM T43..T47. Pooled: 619 frame pairs (at most 45 min apart), **9 bid changes**, 316.6 h, 0.015 per pair, **0.68 per rung-day**. The contrast, unpinned T3600, changes in 0.431 of pairs (20.27 per day).
- [DATA] Four P6-05 strikes, whole sample: **0.95 best bid 170.4 h (344 frames, 16 runs, always x200); 0.96 best bid 2.0 h (5 frames, 1 run, x15, still open at the last frame; first seen 12-26 15:45Z on T3650 only); 0.97 and 0.98: never the public best bid (0 frames).** Of the 16 runs at 0.95, 5 ended in a change that I could see (median 124 min to the change; the 5 are drops to 0.75/0.79 on T3650/T3750 and the 0.96 arrival on T3650, 9 bid changes in all), the rest are censored. 0.96 has one run, 123 min first-to-last, not ended.
- So the level a follower moves to (0.97) has existed only as the paper bot's own order, which is not in the recorded book. The 0.96 x15 on T3650 appeared in the same frame in which the desk log says the bot re-priced to 0.97; the frames cannot say whether the two are related.

## (3) Model
**Bot rule** (read by eye): px = min(0.97, best bid + 0.01, ask - 0.01), no order if the best bid is already at or above 0.97. So "follow" means 0.96 over a 0.95 book, 0.97 over a 0.96 book, and nothing above that; it never rests at 0.98. 0.95 and 0.98 are shown because the request asked.

Payoff of a 30-lot buy-YES at p is 30 x (1[YES] - p) - fee, maker fee $0.00 (engine.fees, KXGOLDLOWM not in `maker_series`). Break-even P(NO) = 1 - p, checked: EV at q = 1 - p is +0.0000.

| p | win if YES | loss if NO | break-even P(NO) | EV/fill q=0 | q=.01 | q=.02 | q=.03 | q=.04 | q=.06 | q=.10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.95 | +1.50 | -28.50 | 0.0500 | +1.50 | +1.20 | +0.90 | +0.60 | +0.30 | -0.30 | -1.50 |
| 0.96 | +1.20 | -28.80 | 0.0400 | +1.20 | +0.90 | +0.60 | +0.30 | +0.00 | -0.60 | -1.80 |
| 0.97 | +0.90 | -29.10 | 0.0300 | +0.90 | +0.60 | +0.30 | +0.00 | -0.30 | -0.90 | -2.10 |
| 0.98 | +0.60 | -29.40 | 0.0200 | +0.60 | +0.30 | +0.00 | -0.30 | -0.60 | -1.20 | -2.40 |

**P(NO) = [ASSUMPTION], not a measurement.** n of settled LOWM/HIGHM markets of any month in `panel.outcomes`: **0**; the "YES-always" reading of the rule is unmeasured. I use q = 0.02 as the headline only because it is the midpoint of the IC's inferred 1-3%; the whole grid is shown (it is the PM's grid plus 0.03). A fill is also adversely selected (someone pays 0.05 for NO), so q at a fill is plausibly higher than q unconditionally, by an unmeasured amount. The four strikes fail together (one source disagreement), so a bad outcome is -$115.20 to -$117.60 for four fills, not four independent draws.

**The cost of one cent is state-independent:** EV(p+0.01) - EV(p) = -$0.30 per fill whatever q is. Following buys something only if F_follow x (1-q-p-0.01) > F_hold x (1-q-p). Required fill ratio, follow 0.97 vs hold 0.96: 1.33x at q=0, 1.50x at 0.01, **2.00x at 0.02**, never at 0.03 (EV at 0.97 is zero). Hold 0.97 vs follow 0.98: 1.50x, 2.00x, never at 0.02 or above.

**Fill per NO print, by price.** The observed print is 93.76 at 0.95 [INFER].
- [RULE] Paper broker: a print at y fills an order at L if y <= L, the fill is booked at L, and only a print exactly at L first eats the queue set when the order was posted. The 0.95 print is "through" 0.96, 0.97, 0.98: all fill floor(min(30, 0.5 x 93.76)) = **30**, whatever a rival bids. At L = 0.95 the order is at the level, queue 200, 0.5 x 93.76 = 46.9 < 200: **0 fill**. So in the fund's ledger **following can never add a fill on this print, and costs $0.30 per fill (the order is booked at its own, higher, limit).**
- [ASSUMPTION] A real venue matches the best bid first (price-time). Then follow (0.97, nothing ahead) fills clip(n, 0, 30) and a holder at 0.96 behind a rival of A contracts fills clip(n - A, 0, 30). On the observed 93.76 both fill 30 even behind the 15-lot rival at 0.96. They differ only for prints between about 30 and 30 + A, or all smaller ones. Size proxy from all 29 steps (not pinned rungs, upper bounds): with A = 15 mean fill/30 is 0.419 (follow) vs 0.235 (hold), ratio 1.78, so follow wins only if q < **0.0172**; for the 7 NO-taker-inferred steps 0.640 vs 0.453, ratio 1.41, q* = 0.0057. With A = 100: ratio 5.78, q* = 0.0279; A = 200 (the normal level size): hold never fills, follow wins at any q < 0.04. Where A is small (the only rival seen is 15), the ratio is below the 2.0x needed at q = 0.02.

**Expected fills in 5 days, four orders.** [DATA] rate: 1 NO-taker step in 11.33 strike-days (the PM's 10.90 plus 5 frames) = 0.0883 per strike-day, exact 95% CI 0.0022 to 0.4919. [ASSUMPTION] Poisson, constant rate, independent strikes (they are not: one underlying, one rule), 5 days x 4 strikes. Events: **point 1.766 (P(none) 0.171), CI low 0.045 (P(none) 0.956), CI high 9.838 (P(none) 0.000)**. One step carries no weight; the interval spans a factor of 220.

| p | fill per event (of 30) | E[30-lot fills] point / low / high | P(>=1 fill) point / low / high | EV per fill at q=0.02 | E[P&L] 5 d at q=0.02, point / low / high |
|---|---|---|---|---|---|
| 0.95 | 0.00 | 0.000 / 0.000 / 0.000 | 0.000 / 0.000 / 0.000 | +0.90 | +0.000 / +0.000 / +0.000 |
| 0.96 | 1.00 | 1.766 / 0.045 / 9.838 | 0.829 / 0.044 / 1.000 | +0.60 | +1.059 / +0.027 / +5.903 |
| 0.97 | 1.00 | 1.766 / 0.045 / 9.838 | 0.829 / 0.044 / 1.000 | +0.30 | +0.530 / +0.013 / +2.951 |
| 0.98 | 1.00 | 1.766 / 0.045 / 9.838 | 0.829 / 0.044 / 1.000 | +0.00 | +0.000 / +0.000 / +0.000 |

Sensitivity [DATA]: adding the five pinned silver LOWM rungs (12.94 pinned strike-days in all, 1 step) gives 0.0773 per strike-day, CI 0.0020 to 0.4307; same single step.

## (4) Conclusion
Following the bid up is **not shown to be worth its cost**. In the paper ledger it adds 0 fills on the one observed print and costs $0.30 per fill (E[P&L] at q = 0.02: +$1.06 holding 0.96 vs +$0.53 at 0.97, both on the same 1.766 expected fills). On a real price-time venue it could pay only where a rival bid sits in front and prints are small, and it would need at least 1.33x to 2.00x the fills (q = 0 to 0.02) to break even, none at q = 0.03 or more. With one pinned-rung print, no individual prints, one 15-lot rival seen for 2 hours, and no settled month, the fill ratio and the tail are both unmeasured: the algebra ($0.30 per cent per fill, break-even P(NO) = 1 - p) is the only firm result.

## Caveats
1. Frames are about 30 minutes apart and partial; the print and the book "before/after" can be up to 2976 min from each other (typical 31); several prints merge into one step.
2. Side and price are inferred from one `last` per step; 11 of 29 steps are "other".
3. The recorded book is the public book; the paper bot's orders are not in it, so "0.97 never appeared" means never as a public bid.
4. Step sizes in the follow-vs-hold proxy come from unpinned rungs (prices 0.01 to 0.85); the pinned-rung size distribution has one point (93.76).
5. The paper broker re-sets `q_ahead` only when an order is posted (bot `ttl` 6 ticks; whether the bot re-posts on expiry was not checked here); the conclusion "through-print fills at any L >= print price" does not depend on it.
6. Poisson CI assumes constant rate and independent strikes; the four strikes share a barrier, so fills and losses are correlated.
7. Written after reading the data; no pre-registered threshold; nothing here is a claimed edge.
