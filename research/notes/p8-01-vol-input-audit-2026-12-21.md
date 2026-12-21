# P8-01 vol-input audit: is the +9.6c booked edge a stale input? (2026-12-21)

Data as of the ledger tail, 2026-12-21 00:21Z (last snap 00:01:10Z; Kalshi public reads at 00:31Z). Paper only. Script: `research/notes/p8-01-vol-input-audit-2026-12-21.py` (re-run line at the end).

## Verdict

**Yes. The +9.6c (and the +11.9c) is a vol-input artefact, not edge. It is not stale data, it is a biased estimator.**

1. The logged fair is reproduced to 4 decimals: 0.6861 at the 20:57:01Z tick and 0.3012 at the 23:30:25Z tick. The vol used was **9.25%** at 20:57 and **11.10%** at 23:30. Realised vol of the last 43 / 49 `ref` bars was only **2.49% / 6.20%**; the other half is the 16% prior (`0.5 x 16% + 0.5 x 2.49%`). The 8% clamp floor was not binding.
2. With independent vols, the edge at the 0.59 fill is **-0.8c** (candle 7d, 21.1%), **-1.6c** (ladder-implied, 23.4%), **+1.9c** (prior 16%, no realised blend). The fair equals the fill price at **19.4%** vol. The bot's own gate only quotes 0.59 if vol is **<= 12.2%**. Any of those three vols would have pulled the quote: **0 of 227 contracts** would have filled at 0.59.
3. Markout at +1/+2 recorded steps against independent values is about 0, so the fills were not adversely selected and not a bargain either: **-0.10c / -0.07c** per contract (perp ref with 7d vol), +1.2c / +1.2c (neighbour rungs), -0.9c / -0.8c (leave-one-out ladder fit). The +9.6c was never there.
4. The **+$34 unrealised gain on the 227 contracts is luck, not edge**: gold ref gapped up at the Sunday reopen (3656.9 at 22:59Z, 3667.3 at 23:30Z, 3684.5 at 00:31Z, +0.76%), which is after every fill. The tracker will read it as "fair was right". It is one directional move on one subject.
5. **Realised P&L: not available.** Both markets are `status: active`, `result: ""` at 00:31Z, and they close 2026-12-21 22:00Z (17:00 EST). `data/meta/settled.json` is empty. Scenario P&L is in section 6.
6. **The WTI leg has the same bug, worse.** The closed-weekend bars are 45 of 45 zero-return pairs, so realised vol is 0.00% and the bot's vol is exactly the **17.0% floor** (half the 34% prior). WTI candle 7d is 30.9% (30d 43.0%) and the ladder implies 24-27% on the weekend, 33% now. The 96-bar window carries about 45 flat bars until roughly 48 h after the Sunday 22:30Z reopen.

## Five numbers

| | |
|---|---|
| vol the bot used for the 3648 fills | **9.25%** (realised 2.49% blended 50/50 with 16%) |
| independent vol (candle 7d / ladder-implied) | **21.1% / 23.4%** at the same tick |
| true edge at 0.59 with those vols | **-0.8c / -1.6c** vs +9.6c booked (zero-edge vol 19.4%) |
| markout +1 / +2 steps, perp ref at 7d vol | **-0.10c / -0.07c** per contract (227 contracts) |
| P8-01 gold inventory at risk | **$142.63** cost; **-$127.63** if gold closes <= 3648; plus **$899.03** of resting bids on the same fairs |

## 1. What the bot's vol input and fair were (gold, selected slow ticks; full list is the script's section 1)

`vol USED` = clamp(0.5 x 16% + 0.5 x realised vol of the last <= 96 `ref` bars, 8%, 32%). The current 30-min slot holds that tick's own quote (this is what reproduces the log).

| tick (UTC) | S $/oz | bars | bar realised vol % | vol USED % | bot fair YES 3648 / 3678 | candle 7d % | candle 48h % | ladder vol % |
|---|---|---|---|---|---|---|---|---|
| 19 23:36 | 3657.9 | 1 | n/a (prior) | 16.00 | 0.5898 / 0.3169 | 21.1 | 16.1 | 16.4 |
| 20 01:07 | 3658.3 | 4 | 0.89 | 8.44 | 0.6785 / 0.1863 | 21.1 | 15.5 | 16.2 |
| 20 03:09 | 3653.5 | 8 | 5.02 | 10.51 | 0.5798 / 0.1806 | 21.1 | 12.5 | 17.4 |
| 20 12:19 | 3654.9 | 26 | 2.50 | 9.25 | 0.6280 / 0.1354 | 21.1 | 10.8 | 20.0 |
| 20 18:56 | 3656.5 | 39 | 2.39 | 9.19 | 0.6747 / 0.1251 | 21.1 | 6.1 | 22.8 |
| **20 20:57:01** | **3656.8** | 43 | **2.49** | **9.25** | **0.6861** / 0.1207 | 21.1 | 5.4 | 23.4 |
| 20 21:28:16 | 3657.6 | 44 | 2.51 | 9.25 | 0.7034 / 0.1275 | 21.1 | 3.2 | 23.6 |
| 20 22:59:37 | 3656.9 | 47 | 2.96 | 9.48 | 0.6912 / 0.1177 | 21.1 | 3.1 | 23.4 |
| **20 23:30:25** | **3667.3** | 49 | **6.20** | **11.10** | 0.8252 / **0.3012** | 21.1 | 3.1 | 25.4 |
| 21 00:01:10 | 3672.2 | 50 | 6.82 | 11.41 | 0.8758 / 0.3901 | 21.4 | 7.7 | 23.6 |

All 12 fills on 3648 YES carry fair 0.6861 (the order was posted at 20:57:01 and rested ~1 h; its logged fair never refreshed while the bot's own fair moved 0.6744 to 0.7034). The 3678 NO fill carries 0.3012 (posted 23:30:25, filled 23:59:10). The 576-lot 3678 NO bid resting now carries 0.3901, which also reproduces from the 00:01:10 tick (vol 11.41%).

**The bars are the problem, twice over.** (a) 30-min `ref` bars on a weekend with the underlying cash market closed (to about 23:00Z Sunday) move almost nothing: realised 0.9-5% against the candle 48h of 5-16% and 7d of 21%. (b) The ladder settles 25.05 h after the 20:57 tick, of which only 2.05 h (8%) is the closed stretch; 92% of the horizon is open-market hours that include the Sunday reopen gap. A weekend-window estimator describes the wrong 8%.

### Hourly-candle realised vol (gaps > 3700 s skipped; candle ts = period end)

| as of | 48h | 7d | 30d |
|---|---|---|---|
| last candle 21 00:00Z (after the Sunday gap) | 7.65% | 21.35% | 28.76% |
| posting tick 20 20:57Z (what was knowable at the 3648 fills) | 5.41% | 21.14% | 28.78% |
| posting tick 20 23:30Z | 3.12% | 21.08% | 28.72% |

The head-of-research figures (7.7 / 21.4 / 28.8) are reproduced. The 7d number is stable (21.1% before the gap), so the finding does not depend on look-ahead.

### Ladder-implied vol

Least-squares vol against the 0.08-0.92 rung mids with spread <= 3c. With S = ref: 16.4% (Sat 00:00Z), about 20% (Sat midday), **23.4% (20:57)**, 25.4% (23:30). A joint fit with an index offset gives the same vol within 0.2 points and an offset of -2 to +8 bp, so the ladder is centred on the perp ref; the disagreement is vol, not basis. The "about 20%" quoted in the note is the Saturday average; at the fill time it was 23.4%.

## 2. Each P8-01 fill (13 fills, 242 contracts; 227 on 3648 YES, 15 on 3678 NO)

All 13 reproduce (|logged - recomputed| < 6e-5).

| fills (UTC) | rung | qty | px | logged fair YES | recomputed | posting tick | vol used | booked edge |
|---|---|---|---|---|---|---|---|---|
| 21:13:01 to 21:22:16 (6 fills) | 3648 YES | 129 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25% | +9.61c |
| 21:28:16 to 21:52:41 (5 fills) | 3648 YES | 74 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25% | +9.61c |
| 21:58:41 | 3648 YES | 24 | 0.59 | 0.6861 | 0.6861 | 20:57:01 | 9.25% | +9.61c |
| 23:59:10 | 3678 NO | 15 | 0.58 | 0.3012 (NO 0.6988) | 0.3012 | 23:30:25 | 11.10% | +11.88c |

Why the bid sat at 0.59: the bot's quote is `min(fair - edge, ask - 1c)`. At 20:57 `fair - edge` = 0.6861 - 0.0702 = 0.616, above the touch, so the bid was the **touch** (ask 0.60 minus 1c). It was not "inside fair" by 3c, it was the market's own best bid with a fair 8.6c above the ask. The only thing the inflated fair did was keep the quote alive.

## 3. Markout against independent values (cents per contract; + = value above our price)

A = perp ref converted with candle-7d vol as of that step. B = linear interpolation of the two neighbouring rungs' mids (own mid not used). C = leave-one-out ladder fit (vol and offset fitted without this rung). NO value = 1 - YES. Step 0 is the last recorded snap at or before the fill; +1 and +2 are the next snaps (about 30 min apart).

| fills | qty | +1 A | +1 B | +1 C | +2 A | +2 B | +2 C |
|---|---|---|---|---|---|---|---|
| 3648 YES, step 0 = 20:57 (21:13-21:22) | 129 | +0.1 | +1.0 | -0.9 | -0.9 | +1.5 | -1.1 |
| 3648 YES, step 0 = 21:28 (21:28-21:52) | 74 | -0.9 | +1.5 | -1.1 | +1.4 | +1.0 | -0.6 |
| 3648 YES, step 0 = 21:58 | 24 | +1.4 | +1.0 | -0.6 | -0.3 | 0.0 | -0.4 |
| **3648 YES, qty-weighted** | 227 | **-0.10** | **+1.16** | **-0.92** | **-0.07** | **+1.18** | **-0.82** |
| 3678 NO (23:59:10; step 0 = 23:30) | 15 | -1.9 | -5.0 | -4.1 | n/a (no 2nd later snap) | n/a | n/a |

Reading: 3648 YES was bought at roughly its independent value (within about +-1.2c; the three estimates disagree in sign, so the honest number is 0 +- 1.2c, not +9.6c). B is biased a little positive by the convexity of a linear interpolation. The 3678 NO fill is -2 to -5c after one step (the gap had begun).

Live (Kalshi public reads at 00:31:03-08Z; S = 3684.5): 3648 YES 0.78/0.79 (mark vs 0.59: +19.0c, +$43.13); 3678 YES 0.58/0.59 so NO bid 0.41 (mark vs 0.58: -17.0c, -$2.55 on 15). Both are the gap, not the model: the logged NO fair on 3678 (0.699) now sits 28c above the market's NO bid, and the 3648 gain is luck.

## 4. What the bot would have posted with a different vol (inventory skew and the adverse-selection margin taken as 0)

| rung / posting tick | vol input | vol % | fair of the side | edge vs fill px | what the bot does | contracts not filled at the fill px |
|---|---|---|---|---|---|---|
| 3648 YES @ 20:57 | bot (bars + prior) | 9.2 | 0.6861 | +9.6c | posts 0.59 (touch) | 0 / 227 |
| | candle 7d | 21.1 | 0.5822 | -0.8c | quote 0.50 < bid 0.59 - 2c: pulled | 227 / 227 |
| | ladder-implied | 23.4 | 0.5739 | -1.6c | quote 0.49: pulled | 227 / 227 |
| | prior 16%, no blend | 16.0 | 0.6092 | +1.9c | quote 0.53: pulled | 227 / 227 |
| | candle 48h | 5.4 | 0.7971 | +20.7c | rung skipped (fair - mid > max_gap 12c) | 227 / 227 |
| 3678 NO @ 23:30 | bot | 11.1 | 0.6988 | +11.9c | posts 0.58 (touch bid 0.57) | 0 / 15 |
| | candle 7d | 21.1 | 0.6096 | +3.0c | quote 0.53 < 0.57 - 2c: pulled | 15 / 15 |
| | ladder-implied | 25.4 | 0.5920 | +1.2c | quote 0.51: pulled | 15 / 15 |
| | prior 16%, no blend | 16.0 | 0.6418 | +6.2c | posts 0.56 (below the 0.58 fill) | 15 / 15 |

Vol sensitivity of the fair against the fill price (3648 YES at 20:57, S 3656.8, px 0.59): 8%: 0.713 (+12.3c); 9.25%: 0.686 (+9.6c); 12%: 0.645 (+5.5c); 16%: 0.609 (+1.9c); 20%: 0.587 (-0.3c); 21.1%: 0.582 (-0.8c); 23.4%: 0.574 (-1.6c); 28.8%: 0.559 (-3.1c). For 3678 NO at 23:30 (px 0.58): fair equals the price at 29.6% vol, and the bot's gate posts only if vol <= 18.2%. Note the 48h candle vol (5.4%) is a weekend-window input of the same kind as the bars (it would give the same bias, and it is not a fix).

If the bot had run on 21.1% vol, the 227 contracts would not exist, and the +$34 mark would not exist. That is correct accounting: the expected edge on them was about -$2 to -$4 at fair (0.59 vs 0.574-0.582, 227 contracts), and the mark is the Sunday gap.

## 5. Which side loses if the model is wrong, and the exposure now

The error is one-directional: a vol that is too low pushes the fair of every in-the-money rung away from 0.5, so P8-01 **buys the favourite side** (3648 YES with spot above the strike; 3678 NO with spot below it) and never the longshot. Both positions are short volatility around the strike. If true vol is higher (21-29%), the ITM rung's fair falls and **the long 3648 YES (227 contracts) loses**; the 15 3678 NO lose if gold has pushed through 3678 (it has: -17c).

Ledger (`data/accounts/P8-01.json`, read-only) and live reads:

| position | qty | avg | ledger mark (00:01) | cost $ | marked $ | unrealised $ | live bid mark (00:31) | live P&L $ |
|---|---|---|---|---|---|---|---|---|
| 3648 YES | 227 | 0.59 | 0.74 | 133.93 | 167.98 | +34.05 | 0.78 | +43.13 |
| 3678 NO | 15 | 0.58 | 0.48 | 8.70 | 7.20 | -1.50 | 0.41 | -2.55 |
| total | | | | **142.63** | 175.18 | +32.55 | | +40.58 |

Resting orders, all on the same low-vol fairs (post-only bids, total notional **$899.03**):

| order | qty | limit | notional $ | logged YES fair | note |
|---|---|---|---|---|---|
| 3678 NO (gold) | 576 | 0.52 | 299.52 | 0.3901 | posted 00:01:10 when gold was 3672; live NO bid is 0.41 / ask 0.42, so the limit is 10c above the market. A YES lift at 0.58-0.59 is a NO print at 0.41-0.42 through the bid. Unless the next slow tick (about 00:31Z) already cancelled it (the bot cancels when its re-quoted px < bid - 2c), it fills at 0.52 against a 0.43-0.45 value: about -$46 to -$52. I could not check; I did not read the order book or any account tool |
| 81.99 NO and 81.49 NO (WTI) | 400 + 491 | 0.75 / 0.61 | 599.51 | 0.1272 / 0.3118 | see section 6 |

Settlement P&L of the two gold positions (no fees; YES wins if close > K, NO wins if close <= K):

| gold close | <= 3648 | 3650-3678 | > 3678 |
|---|---|---|---|
| P&L $ | **-127.63** | +99.37 | +84.37 |

From S = 3684.5 with 21.5 h left, P(close <= 3648) is 17.4% (7d vol), 21.6% (ladder vol), 25.4% (30% vol): about one in five to one in six of losing $127.63. Expected P&L of the gold inventory: +$51 (7d vol), +$46 (ladder vol), +$33 (30% vol), +$81 (the bot's 11.4%). The inventory is a positive-EV directional bet after the gap, not edge. It is one subject (`U:GOLD@<close>`), so the 227 and 15 contracts are one bet; I did not check the risk gate.

## 6. WTI (KXWTI) leg: same bug, larger

The perp is closed on weekends (`open` 0 until 22:30Z Sunday) and the bars carry a frozen ref of 81.11.

| tick (UTC) | perp open | ref $/bbl | bars | zero-return pairs | bar realised vol % | vol USED % | candle 7d % | candle 30d % | ladder vol % |
|---|---|---|---|---|---|---|---|---|---|
| 19 23:36 | 0 | 81.11 | 1 | 0/0 | n/a | 34.00 (prior) | 30.9 | 43.0 | n/a |
| 20 02:39 | 0 | 81.11 | 7 | 6/6 | 0.00 | **17.00** | 30.9 | 43.0 | 24.4 |
| 20 11:48 | 0 | 81.11 | 25 | 24/24 | 0.00 | **17.00** | 30.9 | 43.0 | n/a |
| 20 20:57 | 0 | 81.11 | 43 | 42/42 | 0.00 | **17.00** | 30.9 | 43.0 | 25.6 |
| 20 22:29 | 0 | 81.11 | 46 | 45/45 | 0.00 | **17.00** | 30.9 | 43.0 | 27.4 |
| 20 23:30 | 1 | 81.09 | 49 | 45/48 | 3.16 | 18.58 | 30.9 | 43.0 | 32.8 |
| 21 00:01 | 1 | 81.11 | 50 | 45/49 | 3.16 | 18.58 | 30.1 | 43.0 | 33.0 |

While the perp is closed `fair_inputs` returns None, so there were no WTI quotes on the weekend and **no P8-01 WTI fills exist** (checked: all 13 fills are gold). The bug bites after reopening: with 45 zero returns in the window the vol is the floor (17.0% against 30.9% 7d, 33% ladder), and stays near it until the flat bars roll out of the 96-bar window (about 48 h, i.e. until about Tuesday 22:30Z). Two resting WTI NO bids are live on it (close 2026-12-21 23:30Z, S = 81.11):

| order | qty | limit | notional $ | logged YES fair | recomputed | YES fair at candle-7d vol | YES fair at ladder vol | booked NO edge | NO edge at 7d vol | at ladder vol |
|---|---|---|---|---|---|---|---|---|---|---|
| 81.99 NO | 400 | 0.75 | 300.00 | 0.1272 | 0.1285 (vol 18.6%) | 0.2403 | 0.2598 | +12.3c | +1.0c | -1.0c |
| 81.49 NO | 491 | 0.61 | 299.51 | 0.3118 | 0.3110 | 0.3785 | 0.3884 | +7.9c | +1.2c | +0.2c |

(The two orders reproduce within 0.1c: they were posted by fast steps at 00:14 and 00:18 that re-used the 00:01:10 slow snapshot, t taken from the order timestamp.) Both bids join the touch (YES 0.24/0.25, NO bid 0.75), so a fill is a favourite-side purchase at an edge of about +-1c, not 8-12c. Same mechanism, same direction (buys the ITM side of a one-sided move), $599.51 resting, nothing filled.

Other bots on the same plumbing (grep only, not audited): `p8_perp_ladder_maker_m2.py` and `p8_ladder_overreaction_fade.py` (P8-02) use the same `realized_vol` of 96 `ref` bars blended 50/50 with a prior; `p8_perp_ladder_maker_m1.py` is untracked and its comment says it handles flat intervals (not read). `p1_wti_ladder_perp.py`, `p3_hh_ladder_fair*.py`, `p7_copper_ladder_fair.py`, `p5_touch_race.py` and `p5_reflect_extremum.py` import `realized_vol` and are worth the same check on any closed-perp weekend. P8-02 holds no positions now.

## 7. Caveats

- Replication assumes the bot's tick `now` equals the snap `ts` (it reproduces the gold fairs exactly, so yes) and that no earlier engine bar overwrote the current slot (also reproduces). The WTI orders reproduce to within 0.1c, not exactly.
- Section 4 sets the adverse-selection EMA and inventory skew to 0. They only lower the quote, so they cannot make the quote at the touch more likely; the conclusion (pulled) is conservative.
- Markout A uses a perp ref converted with the same lognormal driftless formula the bot uses. The finding that the edge is about 0 rests on the 7d vol being the right scale; the zero-edge vol is 19.4%, and anything from 16% (+1.9c) upward gives at most +1.9c. The ladder itself (23.4%) is not an independent opinion of the future, only of the market.
- The settled outcome is unknown until 22:00Z on 2026-12-21; none of the dollar scenarios above is a realised result.
- Items the kill rule needs: with the vol bug, the "150 fills" clock in P8-01's THESIS (average fair at the following tick below our fill price net of fees) is measuring a biased fair. Its fair at the following tick uses the same vol.

## Method (re-run)

```
python3 -B research/notes/p8-01-vol-input-audit-2026-12-21.py \
  --live-S 3684.5 --live-ts 1797813068 --live-quotes "3648=0.78/0.79,3678=0.58/0.59"
```

1. Load `data/snaps/*/*.json.gz` (slow ticks, `ts` = the bot's `ctx.now`), `data/meta/perp_bars.json` (`[slot, mid, ref, spread, open]`), `data/cache/perp_candles.json` (`[end_ts, o, h, l, c, vol]`), `data/fills/*.jsonl` for P8-01 and `data/accounts/P8-01.json`.
2. Bot vol: bars with slot < the tick's 30-min slot, plus the tick's own `ref` for the current slot, last 96, `ref / cs`, `engine.sdk.realized_vol`; `vol = clamp(0.5 x prior + 0.5 x v, 0.5 x prior, 2 x prior)`; `t = (close - ts) / YEAR_S`; fair = `prob_above(S, K, t, vol)` clamped to [0.005, 0.995]. Match each fill to the latest tick whose fair equals the logged fair (|d| < 6e-5).
3. Candle vol: hourly closes with ts <= the tick, pairs more than 3700 s apart skipped, `sqrt(sum(log r)^2 / span x YEAR_S)`.
4. Ladder vol: grid search (vol 1.6%-80%, index offset +-75 bp) minimising squared error against rung mids in [0.08, 0.92] with spread <= 3c; the leave-one-out version drops the rung being marked.
5. Markouts: step 0 = last snap <= the fill ts; +1 and +2 = the next snaps; values A, B, C as above, side-adjusted, in cents against the fill price (maker fee 0 on this series).
6. Counterfactual quote: the on_tick quote block (candidate filter p_lo/p_hi/max_gap/4 nearest, `edge = max(inside, adv_base + model_margin) + 0.8 x stale`, `px = min(fair - edge, ask - 1c)`, floor to tick, pull if `px < bid - 2c`), with only the vol swapped.
7. Live quotes come from Kalshi public `get_market` and `get_perps_market` (00:31Z) and are passed on the command line; no account tool was used.
