# P6 audit of TRIGBARRIER-611 (strategies/p6_metals/p6_triggered_barrier.py), 2026-12-25 ~07:00Z
Independent read. Data: newest snapshot data/snaps/2026-12-25/0632.json.gz (ts 1798180336 = 12-25 06:32:16Z), data/cache/perp_candles.json
(fetched 12-25 00:57Z, last candle ends 12-25 00:00Z, so it is 6.5 h behind the snapshot), data/meta/perp_bars.json, rules.json, settled.json.
Public connector get_market was reachable (3 reads fine; get_event_odds returned HTTP 429). Nothing under data/ or engine/ etc. was edited.
Method: ctx.perp_hist replica (engine.perptape.PerpHistory: candles to 00:00Z plus the engine's :00 30-min bars stitched after, now = snapshot ts),
price / cs with cs from the snapshot perp quotes: GOLD 0.001, SILVER 0.1, PLATINUM 0.001, PALLADIUM 0.001 (same as the research script; units
check: gold 3.6384/0.001 = 3638.4, silver 4.256/0.1 = 42.56, platinum 1391, palladium 938). Rows with ts_end > open + 60 s. Margin = (extreme close / K - 1) for HIGHM, (1 - extreme close / K) for LOWM; positive = barrier crossed by closes.

## 1. Every metals path market in the newest snapshot (6 of the 500 markets in it)
| market | K | YES bid x size / ask x size | extreme perp hourly CLOSE since open | margin | crossed by closes? | bot (margin 1.0) |
|---|---|---|---|---|---|---|
| KXGOLDHIGHM-31DEC26-T3850 | 3850 | 0.12 x 5 / 0.20 x 205 | max 3829.70 (12-09 23:00Z) | -0.53% | no (wick 3843.50, -0.17%) | skip |
| KXGOLDLOWM-31DEC26-T3300 | 3300 | none / 0.08 x 200 | min 3572.70 (12-22 13:00Z) | -8.26% | no | skip |
| KXGOLDLOWM-31DEC26-T3400 | 3400 | none / 0.11 x 200 | min 3572.70 | -5.08% | no | skip |
| KXGOLDLOWM-31DEC26-T3600 | 3600 | 0.16 x 1 / none | min 3572.70 | +0.76% | yes, 20 of 365 closes below; first 3598.10 12-22 05:00Z | skip (needs 1.0%) |
| KXGOLDHIT-30DEC272359-3500V3850-YES | 3500 before 3850 | 0.59 x 185.95 / 0.68 x 106.25 | closes since its open (12-14 23:00Z): 3572.70 to 3721.20 | neither barrier | no | not in RX, ignored |
| KXSILVERHIT-30DEC272359-40V45-YES | 40 before 45 | 0.44 x 100 / 0.54 x 200 | closes since open: 40.80 to 43.72 | neither barrier | no | ignored |

The newest snapshot does NOT contain the triggered strikes. Metals path markets seen earlier in the ledger (last snapshot where each appeared) , same method:
| market | K | last seen | last YES bid x size / ask | extreme close | margin | crossed? | bot (1.0) |
|---|---|---|---|---|---|---|---|
| KXGOLDLOWM-31DEC26-T3650 | 3650 | 12-25 04:30 | 0.95 x 200 / none | min 3572.70 | +2.12% | yes, 101 of 365 closes; first 3644.60 12-11 03:00Z | BUY |
| KXGOLDLOWM-31DEC26-T3750 | 3750 | 12-22 15:13 | 0.95 x 200 / none | min 3572.70 | +4.73% | yes, 349 of 365; first 3737.10 12-10 16:00Z | BUY |
| KXGOLDLOWM-31DEC26-T3800 | 3800 | 12-25 04:30 | 0.95 x 200 / none | min 3572.70 | +5.98% | yes, 362 of 365; first 3763.40 12-10 02:00Z | BUY |
| KXGOLDLOWM-31DEC26-T3500 | 3500 | 12-21 02:51 | 0.32 x 200 / 0.42 x 100 | min 3572.70 | -2.08% (wick 3505.00 = -0.14%, a flash print, ref was ~3625) | no | skip |
| KXGOLDHIGHM-31DEC26-T3900 | 3900 | 12-25 05:00 | none / 0.10 x 200 | max 3829.70 | -1.80% | no | skip |
| KXGOLDHIGHM-31DEC26-T3950 | 3950 | 12-24 05:32 | 0.01 x 3 / 0.09 x 203 | max 3829.70 | -3.05% | no | skip |
| KXPALLADIUMHIGHM-31DEC26-T950 | 950 | 12-25 04:30 | 0.95 x 200 / 0.99 x 1 | max 950.70 (12-09 23:00Z, the first candle) | +0.07%, 1 close of 265 | barely, one close | skip |
| KXPLATINUMLOWM-31DEC26-T1175 | 1175 | 12-24 16:15 | none / 0.08 x 100 | min 1272.90 | -8.33% | no | skip |
| KXSILVERHIGHM-31DEC26-T48 / T49 | 48 / 49 | 12-23 23:54 / 12-24 08:05 | none / 0.09, 0.07 | max 46.99 | -2.11% / -4.11% | no | skip |
| KXSILVERLOWM-31DEC26-T37 | 37 | 12-24 14:12 | none / 0.08 x 200 | min 40.80 | -10.28% | no | skip |
| KXSILVERLOWM-31DEC26-T41 | 41 | 12-21 02:51 | 0.53 x 200 / 0.63 x 100 | min 40.80 (12-23 14:00Z) | +0.48% (4 of 364 closes) | yes but thin | skip |
Why the 04:30 markets are gone from 05:00 on is not shown in the data (snapshots hold 497 to 500 markets since 05:00 vs 523 to 528 before); cause unverified. The connector at 07:00:59Z still lists T3650 and T3800 active (yes bid 0.95 x 200, no ask, T3650 volume 198.41, OI 102.46; T3800 volume 200.04, OI 200.02) and T3600 (bid 0.16 x 1, last trade 0.99, volume 217.50, 24 h volume 3.00).

### Rules (data/meta/rules.json, confirmed by connector get_market on T3650, T3800, T3600)
- LOWM T3600 / T3650 / T3800: "If any one-minute closing price for gold published by Pyth - Gold is strictly below $K per ounce after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027, the market resolves to Yes." rules_secondary (connector only): "Settlement uses the close of each one-minute candlestick from Pyth - Gold (Metal.Index.1OZGOLD/USD, feed 3712) ... A candle counts if it closes after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027. The same window applies to every strike."
- HIGHM T3850: same wording with "strictly above". PALLADIUM HIGHM T950 and SILVER LOWM/HIGHM in rules.json: same template ("Pyth - Palladium", "Pyth - Silver"; strictly above/below).
- So: STRICT inequality; window start 5:20 PM ET Dec 9 = 22:20Z = snapshot `open` 1796854800 (checked on all 17 path markets above: all share that open); window end Jan 1 00:00 ET = close 1798779599 (01-01 04:59:59Z); Pyth feed 3712 for gold. The platinum/palladium/silver feed ids are not in rules.json (it keeps 500 chars of rules_primary only); not fetched.
- HIT markets: "qualifying one-minute candle close that hits $A before $B" (first passage between two levels); the bot does not touch them (RX is HIGHM|LOWM only).

### Is a perp hourly close a valid proxy for "a Pyth 1-minute close beyond K"?
Direction of the error: a perp close beyond K can be a false positive only if the perp is above/below Pyth by more than the margin AND no Pyth 1-min close crossed. Missing candles or a stale cache only cause misses (crossing is monotone: once crossed, always crossed).
Measured perp mid vs index `ref` (30-min bars, open bars only, 5.3 days since the relaunch; the index is Kalshi's `ref`, NOT shown to be the Pyth feed):
- gold: n 255, mean +0.035%, sd 0.025%, range -0.088% to +0.134%
- silver: n 255, mean -0.014%, sd 0.077%, range -0.459% to +0.196%
- palladium: n 209 open bars, mean +0.079%, range -0.352% to +0.526% (rows with the closed-perp stale 879.1 vs 926.9 excluded by r[4]==1)
- platinum: n 209, 4 bars (12-24 08:00 to 09:30Z) at 1580.4 vs ref about 1394 = +13.2% to +13.6%: one-sided/stale book mid. In a replay with the candle cache cut at 12-24 07:00Z the bot's open_only series DROPPED those 4 bars (wide-spread filter), so it would not have used them. Candle closes for the same hours were 1396.0 and 1396.7 (the 09:00Z candle is flat O=H=L=C, volume 720).
One paired observation against Pyth-based settlement: KXGOLDD-26DEC2217-T3600 is `finalized`, result `no` (connector, fetched 07:00:59Z): the 1-minute candle close for gold at 12-22 5:00 PM EST (22:00Z) was NOT above 3600. The perp hourly close ending 22:00Z that day was 3601.6, ref 3602.3 (bar mid 3604.2). So the perp was at least 1.6 to 2.3 USD (0.04% to 0.06%) ABOVE the settlement price at that minute. Same direction, small. Also 12-21 22:00Z perp close 3619.6 with T3608 and T3618 settled yes (settled.json), and 12-24 18:00Z perp close 3631.6 with KXGOLDD-26DEC2413-T3624 yes: consistent, but only lower bounds.
Conclusion: for GOLD a close beyond K by >= 1% is about 7x the largest basis seen (0.134%) so the proxy is adequate; for SILVER and PALLADIUM the worst bar basis (0.46%, 0.53%) is as large as the band floor margin_pct 0.5; for PLATINUM the book can be 13% off. It is inferred, with n = 5.3 days of bars and one paired settlement point. Not proven for silver, platinum, palladium.
NOTE the KXGOLDD rules text (primary and secondary) printed by the connector does not name Pyth; idea file and research note call it "a Pyth close" without that being in the rule text I fetched.

### Proven vs inferred
PROVEN by a finalized settled market: only that KXGOLDD-26DEC2217-T3600 finalized `no` (so the gold candle close at 12-22 22:00Z was <= 3600.00), which, IF that daily uses the same gold source as Pyth feed 3712 (not stated), means a close < 3650, < 3750 and < 3800 inside the window: T3650, T3750, T3800 certain YES. Equality at exactly 3600.00 cannot be excluded from "not above 3600", so T3600 itself is NOT proven by it.
NOT proven: no KXGOLD/SILVER/PLATINUM/PALLADIUM HIGHM/LOWM/HIT market has settled (settled.json holds 78 results; metals are only KXGOLDD-26DEC2117 T3608 yes, T3618 yes, KXGOLDD-26DEC2413 T3624 yes; the 12-22 KXGOLDD event is not in settled.json, I saw it only through the connector). data/meta/settle_values.json does not exist in the local data checkout nor in the origin/data tree I could read (meta has perp_bars, perp_tape, relaunch, rules, settled), so no settlement print was usable. Path markets end 12-31; no result of the strategy exists.
INFERRED from the perp: every row of the "crossed" column above (min close 3572.70 at 12-22 13:00Z; first crossing dates), T3600's +0.76%, silver T41 +0.48%, palladium T950 +0.07%.
Also from the connector: T3600 last trade 0.99 while the only bid is 0.16 x 1: someone has paid 0.99; the T3600 0.11 to 0.16 bid looks stale rather than a hint that resolution differs. Not verified.

## 2. Code audit of strategies/p6_metals/p6_triggered_barrier.py (line by line)
No bug found that buys an uncrossed market at the default parameters. Specific checks:
- HIGHM vs LOWM sign: `k = floor if HIGH else cap`; HIGH tests max(closes) >= k*(1+mg), LOW tests min(closes) <= k*(1-mg). Correct for the 17 observed markets (HIGHM strike type 'greater' with floor, LOWM 'less' with cap). Not checked against strike["type"].
- Strict vs non-strict: code uses >= / <= against k*(1 +/- 1%) while the rule is strict. Irrelevant at margin >= 0.5% (BANDS floor); would matter only at margin 0 (outside BANDS).
- Uncrossed barrier: needs a CLOSE (never high/low) after open+60 s. Wicks are the dangerous data: gold hourly low 3505.00 at 12-23 23:00Z (a 3.24% intra-hour flash vs ref about 3625) sits under T3500 and would have fired a wick rule; closes-only avoids it. Verified.
- Stale candle cache: rows are cut at t <= ctx.now (no look-ahead); a stale cache can only delay a trigger (monotone), never create one. The scale guard compares only the LAST row with ref/cs (30% tolerance), so it is not a data-quality guard for old rows; I found no glitch in the metals candle history (largest hourly close-to-close move since open: gold 1.43%, silver 3.40%, platinum 2.59%, palladium 2.15%, all at 12-10 02:00Z, a common-factor move, not checked against a primary source).
- Stitched bars (after the last candle) are 30-min bar mids at :00, not closes; open_only drops closed, stale and wide bars (see platinum replay above). Residual risk: a one-sided mid that is not flagged. Cost of a false trigger at 1% margin on platinum/palladium is a full position loss, so this is the weakest link.
- Contract size per metal: the bot takes `cs` from the live quote (gold 0.001, silver 0.1, platinum 0.001, palladium 0.001 today), not hard-coded; correct. It applies today's cs to the whole 30-day history (a cs change would mis-scale old rows; the guard only tests the last row).
- Margin is ONE global 1.0% for every metal, with BANDS [0.5, 3.0]. At 0.5 the silver (0.46% worst basis) and palladium (0.53%) markets are inside the observed basis noise, and T3600 +0.76% would trigger (correctly for gold). A per-metal margin (gold about 0.3%, others >= 1%) would capture T3600 (bid 0.16 x 1, last 0.99) and keep silver/platinum/palladium safe. Suggestion, not a bug.
- Price cap vs fair: fair_trig 0.99 declared on every order (the true fair of a crossed market is 1.00). Taker only if ask <= 0.99 - 0.02 - fee(1 lot) where fee(1 lot) = ceil to the cent = 0.01 at any ask in 0.90 to 0.99, so highest taker ask = 0.96. Maker post-only bid = min(0.97, best bid + 1c, ask - 1c); these series have maker fee 0 (`fee ['k', 1.0, 0]`, not in maker_series), so cost = price and the highest maker price is 0.97. No order can exceed 0.97, so no order is above the fee-adjusted fair of 1.00. With no bid the seed is 0.90; with bid 0.16 it bids 0.17.
- Edge check (cost_per uses a 100-lot average fee): requires 0.99 - cost >= 0.015 (edge_c 0.02 minus 0.005 slack). Taker passes at ask 0.97 (0.0179) and fails at 0.98 (0.0086); but the first rule (0.96) binds, so the highest taker ask is 0.96.
- Size vs ctx.limits: qty = min(qty_cap 200 - held, budget / cost), budget = min(0.9 x market_loss x size_mult - held cost, 0.8 x subject_loss x size_mult - subject cost, cash, 0.9 x equity - spent). With limits per fund/risk.py (market 0.5% of pod capital, subject 1.5%) and a $100k pod (assumption: I did not read live ctx.limits) market_loss = $500, so 0.9 x 500 = $450 vs 200 x 0.97 = $194: qty_cap binds, not the limits. All strikes of one event share one subject (E:KXGOLDLOWM-31DEC26, subject cap about $1500 x 0.8). size_mult is applied in the bot AND the engine floors qty x size_mult again (fund/sizing.py max_buy): at Amber (0.5) the order size is effectively halved twice for the cash caps and once for qty; harmless. fund_subject_loss is not read by the bot; the engine clips in max_buy.
- Other: HIT series never handled (RX); fallback `k = cap if floor is None else floor` would pick the wrong barrier for a malformed strike (not seen); a market that drops out of ctx.markets is not in `want` and its resting order is only removed if ctx.get(o.inst) still resolves it (otherwise it lingers to its ttl of 6 ticks); the bot never sells, no perp leg.
- Operational blocker: at 06:32 the snapshot no longer contains T3650/T3750/T3800 (see 1), so on that tick `want` would be empty and nothing would be placed.

### Fee-adjusted edge per contract (taker fee = ceil_to_cent(0.07 x C x P x (1-P)) per order; settlement of a certain YES = 1.00, no settlement fee assumed)
| ask | C | raw fee $ | fee $ (ceil) | fee / ct | edge vs 1.00 | edge vs bot fair 0.99 |
|---|---|---|---|---|---|---|
| 0.90 | 100 | 0.6300 | 0.63 | 0.0063 | +0.0937 | +0.0837 |
| 0.90 | 10 | 0.0630 | 0.07 | 0.0070 | +0.0930 | +0.0830 |
| 0.95 | 100 | 0.3325 | 0.34 | 0.0034 | +0.0466 | +0.0366 |
| 0.95 | 10 | 0.0333 | 0.04 | 0.0040 | +0.0460 | +0.0360 |
| 0.97 | 100 | 0.2037 | 0.21 | 0.0021 | +0.0279 | +0.0179 |
| 0.97 | 10 | 0.0204 | 0.03 | 0.0030 | +0.0270 | +0.0170 |
| 0.98 | 100 | 0.1372 | 0.14 | 0.0014 | +0.0186 | +0.0086 |
| 0.98 | 10 | 0.0137 | 0.02 | 0.0020 | +0.0180 | +0.0080 |
Highest ask that still clears the bot's own margin (0.02 edge, 0.015 after slack, fair 0.99): by the take rule 0.96 (fee(1 lot) = 0.01); by the 100-lot cost test alone 0.97 (0.0179 >= 0.015), 0.98 fails (0.0086). So 0.96 taker, 0.97 maker. Against a true fair of 1.00 the edge at 0.98 is still +0.0186 (100 lots), so the bot's 0.99 fair plus 0.02 edge gives up 0.97 to 0.99 asks that are positive after fee IF the barrier is truly crossed. Real constraint is certainty, not fees.
Capacity (from the idea file, not re-measured): T3650 24 h volume 89.95 on 12-25 snapshot; connector now says 24 h volume 0.00 on T3650 and T3800. A maker bid fills only on a NO buyer; the ledger has no trade print on any HIGHM/LOWM market.

## 3. Gate and backtest (run 2026-12-25 ~07:05Z; the runs rewrite research/gate/ and research/backtests/ json, which I restored with git checkout, so the repo is unchanged)
`python3 scripts/admit.py strategies/p6_metals/p6_triggered_barrier.py`:
SHIP. warning: never traded in three synthetic worlds; confirm the entry conditions occur live. smoke x3: fills 0, pnl 0.0, 0.13 to 0.14 ms/tick. replay KXBTCD-26JAN2017 129 steps, KXHIGHNY-26JAN20 171, KXNCAAF-26 23, KXNFLGAME-26JAN11BUFJAC 406, live-2026-12-23 6, live-2026-12-24 6, live-2026-12-25 3: all fills 0, pnl 0.0.
`python3 scripts/backtest.py strategies/p6_metals/p6_triggered_barrier.py` (params {}):
sim#0 480 steps, pnl 0.0, fills 0, errors 0; sim#1 same; snaps 249 steps pnl 0.0, dd 0.0, fills 0, errors 0, OOS fills 0 (longest stretch without a fill 5.29 days, flagged by the tool as >= 5 days); candles 596 steps pnl 0.0, fills 0 (the replay carries `markets: []`, so a path-market bot cannot trade there by construction). Tool notes: 47 of 249 snapshots in the weekend closure; 0 of 2739 perp quotes with a depth ladder; candle basis not testable.
Zero fills is a mechanics result (no trade prints on these markets, no ask), not evidence for or against the edge. referee.py exempts an agent with a resting order from the idle rule; a bot that only abstains for 5 days would be idle.

## What I could not verify
- Pyth feeds for silver, platinum, palladium and whether Kalshi's `ref` equals Pyth; any Pyth 1-minute data (none in the repo). All perp-vs-Pyth statements are from one gold settlement point plus the perp/ref basis.
- Why T3650, T3750, T3800 and palladium T950 left the snapshot, and whether the live engine sees them.
- That KXGOLDD settles from the same source as the path markets.
- settle_values.json (absent); any settlement of a path market (none before 12-31).
- Live ctx.limits values and size_mult (assumed $100k pod); whether the paper broker fills a post-only bid when no trade print exists (idea says no).
