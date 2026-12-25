# P5 race settlement: the one settled race, the settlement-source check, and the `model()` blind zone (quant, 2026-12-25)

Paper only. Read-only on the ledger (`bash scripts/sync_data.sh` first: tick 257, 10:52Z; 257 snapshot frames 12-19 23:36Z to 12-25 10:36Z). Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` was edited. Public connector reads used: `get_market` on the three HIT contracts and `get_perps_market` on KXWTIFUTURE, KXGOLDPERP, KXSILVERPERP (copied into `p5-race-settlement-2026-12-25-scripts/connector_reads.json`). No account tools. Scripts and raw outputs: `research/notes/p5-race-settlement-2026-12-25-scripts/` (`run_all.sh` re-runs everything; every number below is printed by one of the `.out` files).

## Verdict

1. **P5-02 would not have traded the settled race, and could not have: `model()` returned None on 77 of 77 recorded frames.** The perp index the bot reads as S (`Commodities.Index.WTI1M/USD`) was at or above the $81 barrier on 66 of the 77 frames (46 closed-perp frames carrying Friday's 81.11, and 20 of the 31 open frames) and inside the 1% band buffer on the other 11 (80.25 to 80.98). The book also blocked a trade: from 12-20 04:09Z there was no YES bid (68 of 77 frames), so `on_tick`'s `m.yb is None` gate skips the market, and no NO ask existed except 0.99 on the first 9 frames (above the bot's 0.97 NO cost gate). No order, no position, no P&L.
2. **The race resolved NO ($81 hit first; `settled.json` yes_payout 0.0) and the perp tape/candles did NOT decide it.** The venue's resolution did. The WTI perp's own hourly candles were at or above $81.00 from 12-17 15:00Z, four days before the market closed (venue `close_time` 2026-12-21 15:21:18Z), and 20 of the 31 open frames show an index at or above 81. So the race's feed (`Commodities.Index.PYTHOIL/USD`, CL hours) sat below the perp's index (`WTI1M`) for days: by at least $0.87/bbl (1.1%) at the 15:00Z bar, if no eligible close reached 81 before the venue's close time. **The perp ref is not the touch process for the WTI race.** This is a lower bound on the first measured WTI feed gap, nothing more.
3. **Brief correction:** the settle timestamp in `settled.json` is 1797868283.8 = **2026-12-21 15:51:23Z**, not 14:51Z. It is the engine's detection time; the connector says `close_time` 15:21:18Z, `metadata_updated_at` 15:51:24Z. The hit candle itself is not observable in the repo (no PYTHOIL data); 15:21Z is inferred from `close_time`.
4. **Part 2: no.** The gold and silver perps never printed at or beyond a barrier at any hour since the relaunch, nor since listing (12-14). Closest approach, gold: one hourly candle, the one ending 12-23 23:00Z, low **3,505.00** (0.14% above 3,500), in what is (on my proxy schedule; the rule text gives no hours) the daily break hour; the same candle opened 3,628.1 and closed 3,622.4 and the index `ref` stayed near 3,622 to 3,625 that hour, so it was a wick on the perp's own book, not a move of the feed. Silver closest: 40.71 (1.78% above 40) and 43.81 (2.63% below 45). Hourly candles within 1% of a barrier since the relaunch: gold 1 of 120, silver 0 of 119; on the 30-min `ref` bars and the 2-minute tape: 0 of 263 and 0 of 763, both metals.
5. **Implication for the bot's `ref`-as-S:** usable for gold (same feed name as the rule, `Metal.Index.1OZGOLD/USD`; ref fresh), with the caveat that gold's ref keeps moving in hours that cannot count; **not** for WTI races (different feed, gap of at least 1.1% on the one event); **not** for silver without a guard (different feed name, `Metal.XAG/USD` vs the rule's `Metal.Index.SILVER/USD`, and its ref has been frozen 15.9 h). Section 2.3.
6. **It is ONE outcome.** It cannot say whether the model is calibrated (no priced frame), what the edge would have been, or the size of the feed gap beyond the bound above. It can say that the bot's WTI input is structurally disconnected from the WTI race settlement.

## 1. The settled race: `K:KXWTIHIT-30DEC272359-73V81-YES`

### 1.1 Contract and result
| | |
|---|---|
| Question | "Will WTI crude oil hit $73 before $81?" YES = $73 first (`yes_sub_title` "$73 first") |
| Rule (primary, connector) | "If the Pyth WTI crude oil feed records a qualifying one-minute candle close that hits $73 before $81 in the period from listing until Dec 30, 2027 at 11:59 PM EST, the market resolves to Yes." |
| Rule (secondary, connector) | Feed `Commodities.Index.PYTHOIL/USD`; "Count only one-minute candles ... within scheduled trading hours for NYMEX Light Sweet Crude Oil (CL) futures on CME Globex. Apply CME's holiday and early-close schedules. Exclude weekends, daily breaks and any period when trading in those futures is closed or halted for all participants. This includes candles based on onchain prices while those futures are closed. CME sets the hours only. ... Round each eligible candle close to two decimals. The first close at or below the lower price or at or above the higher price decides the outcome. Intraminute touches do not count. If $73 is hit first, the market resolves to Yes. If $81 is hit first or neither is hit, it resolves to No" |
| In `data/meta/rules.json`? | **No** (only the KXGOLDHIT and KXSILVERHIT primary texts are cached for the races; `rules_secondary`, which holds the hours clause, is cached for none) |
| Result | connector `status` finalized, `result` "no"; `settled.json` `[0.0, 1797868283.8]`; `settle_values.json` has no KXWTIHIT entry |
| Times | listed 12-14 19:00Z (`open`); `close_time` 12-21 15:21:18Z; engine settle stamp 12-21 15:51:23Z; nominal expiry 2027-12-31 04:59Z |
| Which barrier | **$81 first.** Inference: the market finalised on 12-21, a year before expiry, so a barrier was hit; result No therefore means 81. The rule text gives no clock hours. |
| Which source decided it | **The venue's resolution** (`settled.json` payout 0.0, connector `result` "no", `close_time`). The perp tape/candles can neither confirm nor date the hit: no PYTHOIL series is stored in the repo, and section 1.4 shows the perp was beyond 81 for days before the close. |

### 1.2 What the market quoted (all recorded frames; `quote_runs.out`)
77 frames, 12-19 23:36Z to 12-21 15:07Z (the recorder keeps a market while vol24 > 0 or held; 12-21 01:20Z is absent). The pre-relaunch life (12-14 to 12-19) is not in the ledger. Dollars; "-" = no resting order.

| from | to | frames | YES bid | YES ask | NO bid | NO ask | last |
|---|---|---|---|---|---|---|---|
| 12-19 23:36Z | 23:36Z | 1 | 0.01 | 0.06 | 0.94 | 0.99 | 0.06 |
| 12-20 00:06Z | 03:39Z | 8 | 0.01 | 0.05 | 0.95 | 0.99 | 0.01 |
| 12-20 04:09Z | 04:09Z | 1 | - | 0.05 | 0.95 | - | 0.01 |
| 12-20 04:40Z | 15:52Z | 23 | - | 0.01 | 0.99 | - | 0.01 |
| 12-20 16:23Z | 17:23Z | 3 | - | 0.06 / 0.05 | 0.94 / 0.95 | - | 0.01 |
| 12-20 17:55Z | 12-21 03:22Z | 18 | - | 0.04 | 0.96 | - | 0.04 |
| 12-21 03:53Z | 03:53Z | 1 | - | 0.03 | 0.97 | - | 0.04 |
| 12-21 04:24Z | 15:07Z | 22 | - | 0.04 | 0.96 | - | 0.04 |

Open interest 2,601, then 2,614 from 12-20 04:09Z; YES ask depth 750 to 960 contracts almost throughout (5,256 on the first frame). A YES bid existed on 9 frames only (last 12-20 03:39Z); a NO ask on the same 9. After that the market was one-sided: sellers of YES at 1c to 6c, buyers of NO at 94c to 99c, nobody bidding YES. Quote-implied P(YES) 4% to 6% while the perp index sat at 80.5 to 81.7.

### 1.3 What P5-02's model would have priced, frame by frame
Method (`replay_race.py`, `replay_race.out`): for each of the 77 frames, a **real `engine.sdk.Context`** built from the recorded snapshot (`build_view`), `PerpHistory(tape, bars, candles, now=frame_ts)` (every series cut at ts <= frame time: no look-ahead), the live `TouchRace().on_tick` run with only this market in `ctx.markets`, and `model()` / `race()` called with the bot's own inputs. **Vol used (the bot's own path):** `vol0 = realized_vol(ctx.perp_hist("KXWTIFUTURE","ref","bars",n=336,und=True))`, defined only once >= 48 bars exist (`min_bars`); then `vol = max((0.7*vol0 + 0.3*0.35)*1.1, 0.12)`, bracketed at x0.75 and x1.25. It includes the closed weekend bars (the bot does not use `open_only`), which is the 12-20 vol bug: vol0 reads 0.031 at 12-20 23:30Z (first frame with 48 bars) and rises to 0.190 by 12-21 15:07Z as open bars accumulate (used vol 0.139 to 0.262). **Harness check:** the same harness on the gold frame of the live fill (12-24 06:33:47Z) reproduces the ledger order (buy NO at limit 0.38, fair 0.5410, tag `touch N edge 0.062`; requested 75, filled 10 on depth; `harness_check_gold.out`).

**Result: `model()` is None on all 77 frames.**

| frames | perp state | S (perp ref, $/bbl) | why `model()` is None | count |
|---|---|---|---|---|
| 12-19 23:36Z to 12-20 22:29Z | closed (weekend), ref = Friday's 81.11 | 81.11 | perp closed (not in the cache), vol None (< 48 bars), S >= 81 | 46 |
| 12-20 22:59Z to 12-21 05:24Z, and 11:32Z to 15:07Z | open | 81.01 to 81.71 | S >= 81: fails `L(1+0.01) < S < U(1-0.01)`; `race()` itself also returns None (S not inside (73, 81)). The first of these frames is also vol None | 20 |
| 12-21 05:55Z to 11:02Z | open | 80.25 to 80.98 | S above U(1-0.01) = 80.19, inside `band_buf` | 11 |

The 12-24 desk note's "WTIHIT 0 priced (perp 80.25 to 81.71 sits above the 80.19 in-band cut)" is reproduced.

**Counterfactual (all gates removed; the 11 frames where `race()` exists at all).** The bracket lo = hi because T is 1.02 years; using the 14-day hourly-candle vol (0.317) instead of the bot's bar vol changes P(YES) by less than 0.0001.

| frame | S | model P(YES) | YES ask | YES taker cost (ask + fee) | YES edge net of fee | NO side |
|---|---|---|---|---|---|---|
| 12-21 05:55Z | 80.98 | 0.0024 | 0.04 | 0.0427 | -0.040 | no NO ask |
| 06:25Z | 80.81 | 0.0226 | 0.04 | 0.0427 | -0.020 | no NO ask |
| 06:57Z | 80.67 | 0.0393 | 0.04 | 0.0427 | -0.003 | no NO ask |
| 07:26Z | 80.59 | 0.0488 | 0.04 | 0.0427 | +0.006 | no NO ask |
| 07:57Z | 80.49 | 0.0607 | 0.04 | 0.0427 | +0.018 | no NO ask |
| 08:28Z | 80.37 | 0.0751 | 0.04 | 0.0427 | +0.032 | no NO ask |
| 08:59Z | 80.25 | 0.0895 | 0.04 | 0.0427 | **+0.047 (max)** | no NO ask |
| 09:30Z | 80.61 | 0.0464 | 0.04 | 0.0427 | +0.004 | no NO ask |
| 10:00Z | 80.58 | 0.0500 | 0.04 | 0.0427 | +0.007 | no NO ask |
| 10:31Z | 80.65 | 0.0416 | 0.04 | 0.0427 | -0.001 | no NO ask |
| 11:02Z | 80.88 | 0.0143 | 0.04 | 0.0427 | -0.028 | no NO ask |

Even with the band, perp-state and book gates all off, the best YES edge after the taker fee is +4.7c against the bot's 6c `min_edge` (7.5c override from 12-25) and the NO side has no ask to buy. On the other 66 frames there is no model value (S beyond the barrier): the entry test had nothing to compute. Fee: engine taker rule, ceil-to-cent(0.07 C P(1-P)) averaged over 100 lots (0.0027 at a 0.04 ask). **Would it have traded: no, on every reading.**

### 1.4 The perp path against the barrier (`wti_perp_vs_race.out`)
- The WTI perp follows the CL schedule (no candle in any weekend or break hour: 87 of 87 candles since the relaunch fall in proxy "open" hours), so the "outside hours" question does not arise for WTI; the issue is the feed.
- Hourly candles from listing to the venue close (112 started before 15:21:18Z): high >= 81.00 on 25, **close >= 81.00 on 16**; first high >= 81.00 in the candle ending 12-17 15:00Z (exactly 81.00), first close >= 81.00 ending 12-17 17:00Z (81.13). Max high before the close 81.95 (candle ending 15:00Z on 12-21); the candle ending 16:00Z (82.01) straddles the close. Min low 75.16 (the 73 barrier was never near).
- 30-min bars (perp open) up to the close: bar ref >= 81.00 on 21 of 34, first at 12-20 22:30Z (the Sunday reopen), max 81.87 at 12-21 15:00Z. The last frame before the close (15:07Z) has ref 81.71, +0.71 over the barrier.
- So **either** the Pyth PYTHOIL feed (CL-hours one-minute closes) ran below the WTI1M index by up to about $0.9 (1.1%) for most of four days, **or** the venue determined the hit four days late. The quotes (YES ask 4c, 800 lots offered for days, nobody bidding YES) fit the first reading, and an earlier desk note records the same split of feeds (perp `WTI1M` constant-maturity vs the rule's PYTHOIL feed 3063; `settlement-spec-2026-12-22.md`, mechanism unverified there). The second reading cannot be excluded from the repo, but it would need a 4-day lag on an automated one-minute-close rule.
- Lower bound only: if no eligible close reached 81 before the venue's 15:21:18Z close, WTI1M minus PYTHOIL was at least +0.87 at the 15:00Z bar and +0.71 at the 15:07Z frame. Nothing here gives the typical gap or its sign on other days (the 12-22 basis note could not measure WTI: "no Pyth WTI daily").

### 1.5 The outcome of "such a trade", and what one outcome means
- The bot would have placed no order. For completeness (not a bot decision): a taker YES at the ask on any frame loses 1.07c to 6.40c per lot including the fee (YES pays 0); the only NO ask that existed (0.99, first 9 frames) would have made +0.93c per lot net of fee. These are arithmetic on the settled payout, not evidence of edge.
- **What one outcome can show:** that for WTI races the perp `ref` can sit beyond a barrier for days while the race is alive (a feed-gap fact, one event), and that P5-02's guards (band, perp state, vol history, book) all refused this market. **What it cannot show:** calibration of the model (no priced frame; a single outcome at a 4c to 6c YES price has a Brier score of 0.0016 to 0.0036, which any price near 0 passes), the size or stability of the PYTHOIL/WTI1M gap, the exact hit minute, or anything about the live gold NO. The next WTI settlements are the Dec 31 / Jan 1 rungs.
- Consequence for the bot's band: `band_buf` 0.01 is narrower than the measured gap (>= 1.1%). A WTI frame with the perp index at, say, 79.9 (1.4% under 81) would be priced (P(YES) near 0.1) while the race's own feed could already be at 81.

## 2. Settlement-source check (trader request 3)

### 2.1 What decides a touch, per the rule text (connector `get_market`, fetched 10:59Z and 11:03Z)
| | KXGOLDHIT-30DEC272359-3500V3850 | KXSILVERHIT-30DEC272359-40V45 | KXWTIHIT (settled) |
|---|---|---|---|
| Feed | `Metal.Index.1OZGOLD/USD` | `Metal.Index.SILVER/USD` | `Commodities.Index.PYTHOIL/USD` |
| Observation | one-minute candle CLOSE (rounded to 2 dp): the first at or below the lower / at or above the higher price | same | same |
| Hours clause | "within scheduled COMEX Gold (GC) trading hours on CME Globex ... Apply CME's holiday and early-close schedules. Exclude weekends, daily breaks and any period when GC trading is closed or halted for all participants. CME sets the hours only." | "scheduled trading hours for COMEX Silver (SI) futures on CME Globex", same wording | "scheduled trading hours for NYMEX Light Sweet Crude Oil (CL) futures on CME Globex", plus "This includes candles based on onchain prices while those futures are closed" |
| Clock hours in the text | **None.** Only "CME sets the hours". | none | none |
| Perp `underlying_ticker` | `Metal.Index.1OZGOLD/USD` (**same name**), `schedule` null | `Metal.XAG/USD` (**different**), `schedule` null | `Commodities.Index.WTI1M/USD` (**different**), schedule follows CL |

**Hours proxy (my assumption: NOT in the rule text and not verified in the repo):** the usual CME Globex week, Sunday 18:00 ET to Friday 17:00 ET with a 17:00 to 18:00 ET daily break; in winter closed Fri 22:00Z to Sun 23:00Z and 22:00 to 23:00Z daily; Dec 25 treated as closed; the Dec 24 early close is not modelled. Every "outside hours" label below is this proxy; the unconditional counts do not depend on it.

### 2.2 Did the perps print at or beyond a barrier? (`perp_vs_barriers.out`)
| | gold 3,500 / 3,850 | silver 40 / 45 |
|---|---|---|
| Hourly candles since relaunch (12-19 23:30Z), n | 120 | 119 |
| Max high; distance to upper barrier | 3,691.20 (candle ending 12-21 02:00Z); 4.12% below | 43.61 (12-21 02:00Z); 3.08% below |
| Min low; distance to lower barrier | **3,505.00** (candle ending 12-23 23:00Z, proxy "break" hour); 0.14% above | 40.71 (12-23 15:00Z); 1.78% above |
| Candles at or beyond a barrier, since relaunch / since listing 12-14 | **0 / 0** | **0 / 0** |
| Hourly candles within 1% of a barrier since relaunch | 1 of 120 (0.8%): the 3,505 wick | 0 of 119 |
| 30-min bars (`ref`, `mid`) within 1% since relaunch | 0 of 263 (ref 3,575.0 to 3,686.2) | 0 of 263 (ref 40.76 to 43.51) |
| 2-min tape (12-24 10:27Z to 12-25 10:52Z, 763 rows) within 1% | 0 (ref 3,628.2 to 3,649.5) | 0 (ref 42.36 to 42.84) |
| Full 30-day cache from 11-25 (mostly before the 12-14 listing, so not relevant to these races): within 1% | 10 upper + 16 lower of 714 | 191 upper (silver was above 45 for much of 12-03 to 12-10) + 14 lower |

**The 3,505 print in detail:** hourly candle ending 12-23 23:00Z (the 22:00 to 23:00Z hour, the proxy daily break, 17:00 to 18:00 ET): O 3,628.1, H 3,628.5, L 3,505.00, C 3,622.4. The index `ref` on the 30-min bars at 22:00, 22:30 and 23:00Z read 3,623.1, 3,625.4, 3,625.3, and on the frames at 22:23Z and 22:53Z 3,623.3 and 3,621.7. A -3.4% wick that is not in the index: a trade on the perp's own thin book in a break hour. It is within 1% of the 3,500 barrier but would not count under the rule, which counts only feed candle closes in session. It is the only observation of the perp reaching a 1% zone; "how often" is 1 hour in 120 on candle extremes and 0 on every index series.

**Weekends and the holiday:** the gold and silver perps trade through them (`open` flag 1 on all 263 bars; candles in all 24 proxy-weekend and 4 proxy-break hours). The gold index ref keeps moving outside the eligible hours (`ref_activity.out`, share of 30-min bars whose ref changed: weekend 38 of 47, break 8 of 8, Dec 25 16 of 21, open 183 of 186), consistent with the WTI rule's own sentence about onchain-priced candles while the futures are closed. The silver ref does not (weekend 2 of 47, Dec 25 0 of 21, open 175 of 186) and is now stale: `ref_ts` 12-24 18:44:59Z, age 15.9 h at the 10:36Z frame, and 18 of the 18 frames that carry `ref_ts` are older than 3 h (the WTI ref froze at the same second, the Dec 24 early close).

### 2.3 What this implies for the bot's use of `ref` as S
- **Gold: right level, wrong hours.** Same feed name as the rule, ref fresh (age about 0 s). No outside-hours barrier print has occurred, so no race has been mis-resolved by one. But S moves in hours that cannot count (about 29% of the 262 bar intervals since the relaunch fall in proxy non-eligible hours). If the ref went beyond a barrier in those hours the bot would see "S beyond a barrier" while the race is still open (model None: no entry, no exit) and only the next eligible close would decide. For the order of exit between two barriers, observing only part of the clock changes little for a driftless diffusion (gaps still land on a side); that is an argument, not measured here.
- **Silver: do not trust `ref` as S without a guard.** Different feed (`Metal.XAG/USD` vs `Metal.Index.SILVER/USD`); the ref freezes when COMEX closes, so S is the last in-session print (arguably right for the rule's hours, but a different series); the gap between the two silver feeds is not measured in this repo (the 12-22 note's silver bracket, (-0.21%, +0.38%], is perp vs the KXSILVERD ladder on one day, and I did not check which feed that ladder uses).
- **WTI: the perp ref is the wrong process.** Different feed (WTI1M vs PYTHOIL), one-sided gap >= 0.87 (1.1%) on the only event we have. For WTI races and touches S should be treated as unusable within a few percent of a barrier, not 1%.
- The strategy has no feed-age or session check in `MAP`; `ctx.perp_ref_age` exists (STRATEGY_GUIDE), and the desk's silver stale-reference request is the same issue from the other side.

## 3. Appendix: `model()` within `band_buf` of a barrier (trader request 4)
Source: `strategies/p5_path/p5_touch_race.py` (unchanged); exercised in `model_blind_zone.py` / `model_blind_zone.out` on the latest frame (12-25 10:36Z: gold ref 3,638.60, bot's vol0 0.1785, T 1.016 y, market YES 0.59/0.68, NO 0.32/0.41).

**Where `model()` returns None** (any of): T <= 0 or S <= 0; shape "race": `parse_race(m.id)` fails, or **not `L(1+band_buf) < S < U(1-band_buf)`** (strict both ways, band_buf 0.01); shape "when": strike unparsed, `|ln(S/B)| < band_buf`, or `B < S` (already past); or any of the three vol-bracket values None. For KXGOLDHIT 3500V3850 it is defined only for **3,535.00 < S < 3,811.50**: S = 3,535.1 returns (0.8953, 0.8953), S = 3,535.0 and below, and 3,811.5 and above, return None. The bracket is a point at this T (0.5914 at S = 3,639 for vol 0.17 to 1.0; 0.5844 to 0.5914 even at vol 0.05).

**What the exit logic does then.** In `on_tick`: `if lim.blocked or lim.state in ("halt","frozen"): return` comes before everything (a frozen bot cannot exit either); for each held token `if pk not in cache: continue` (perp closed, < 48 bars, vol None, ref <= 0: no exit); `r = model(...)`; **`if r is None or not bid: continue`**. So with model None the held position is neither stopped nor taken profit on: it is held to settlement or to the next tick where the model is defined. When defined: `p_yes = mean(r)`, `fair = p_yes` (YES held) or `1 - p_yes` (NO held), and the whole position is sold at the taker bid if `fair < bid - 0.01` ("edge gone", which also fires when a bid runs ahead of the model) or `fair < avg - 0.15` (stop). Entries are also never opened inside the band. Exits run once per 30-minute slow tick, so a gap from above the stop through the buffer inside one tick is never seen.

**Worked example: 10 NO at 0.38 (YES = 3,500 first), entry fee 0.17.**
| | gold level | note |
|---|---|---|
| Now | 3,638.6 | model NO fair 0.4086 (driftless log); bid 0.32: no exit (bid - 0.01 = 0.31 is below fair) |
| Take-gap exit fires if the NO bid is | 0.32: gold < **3,605.0**; 0.28: < 3,591.2; 0.24: < 3,577.6; 0.20: < 3,564.0; 0.16: < 3,550.4; 0.12: < 3,536.9 | the level depends on the NO bid at that tick (the book sets it, not the model) |
| Stop (NO fair < 0.23 = 0.38 - 0.15) | gold < **3,577.6** (NO fair 0.2313 at 3,578) | independent of the book |
| **Blind below** | **gold <= 3,535.00** (NO fair at 3,535.01 is 0.1044) | the stop zone is 3,535.0 to 3,577.6 (42.6 points). Now: 103.6 points (2.93%) above the blind edge, 61.0 points (1.71%) above the stop, 138.6 points (3.96%) above 3,500 |
| Blind above | gold >= **3,811.5** | NO is winning there (NO fair 0.8945 at 3,811.49): the bot cannot take profit; held to settlement it pays 1.00 |

- **Gold goes to 3,500 first (YES wins):** NO pays 0, **-$3.97** (10 x 0.38 + 0.17 fee). **Gold goes to 3,850 first (NO wins):** pays 1.00, **+$6.03** (10 x 0.62 - 0.17). `broker.settle` charges no settlement fee. The desk's "$3.97" worst case is right.
- **What blindness costs:** at 3,535.01 the NO is worth about 0.104 x 10 = $1.04 at model fair (less a $0.07 exit fee), so even a perfect exit at the blind edge recovers about $0.97 of the $3.80 premium. If the stop fires with the bid at model fair at 3,578 (0.231): -$1.79; at 3,560 (0.178): -$2.30; at 3,540 (0.119): -$2.86 (each net of entry and exit fees; the live NO bid sits about 8c under fair, so real exits are worse). So the blind zone removes the chance of cutting the $3.97 loss to roughly $2.0 to $2.9 in the last 42 points; it never creates a loss beyond $3.97.
- **For the THESIS (request 4):** inside 1% of the losing barrier the bot cannot exit (a consequence of `band_buf`, not a stated decision); a held position there rides to settlement.

## 4. Commands run
```
bash scripts/sync_data.sh                                        # tick 257, 10:52Z
python3 -I research/notes/p5-race-settlement-2026-12-25-scripts/quote_runs.py        > quote_runs.out
python3 -I .../replay_race.py                                    > replay_race.out        (+ replay_race_rows.json)
python3 -I .../wti_perp_vs_race.py                               > wti_perp_vs_race.out
python3 -I .../perp_vs_barriers.py                               > perp_vs_barriers.out
python3 -I .../ref_activity.py                                   > ref_activity.out
python3 -I .../model_blind_zone.py                               > model_blind_zone.out
python3 -I .../harness_check_gold.py                             > harness_check_gold.out
bash .../run_all.sh        # all of the above;  python3 -m pytest -q tests  -> 261 passed
```
Connector (public reads): `get_market` KXGOLDHIT-30DEC272359-3500V3850-YES, KXWTIHIT-30DEC272359-73V81-YES, KXSILVERHIT-30DEC272359-40V45-YES (the `-YES` suffix is required; the bare event ticker returns 404); `get_perps_market` KXWTIFUTURE, KXGOLDPERP, KXSILVERPERP.

## 5. Caveats and what I could not reproduce
- **The hit time and candle.** No PYTHOIL data in the repo; 15:21:18Z is the venue `close_time`, taken as the hit time by inference. `settled.json` carries only the engine's detection stamp (15:51:23Z); the brief's 14:51Z does not match it.
- **The feed gap.** Only a one-sided bound (>= 0.87 at the 15:00Z bar, >= 0.71 at the 15:07Z frame), conditional on no eligible close >= 81 before 15:21:18Z. I could not measure PYTHOIL vs WTI1M on any other day, nor verify why they differ. A late determination by the venue is not excluded.
- **Session hours.** The rule text gives none; "outside hours" uses my CME-week proxy (unverified here; Dec 24 early close not modelled). The "break hour" label on the 3,505 wick is that proxy. The finding "never at or beyond a barrier" does not depend on it. I used the WTI race's listing time (12-14 19:00Z) for "since listing" of gold and silver too; their metadata stamp is 12-14 23:00Z and no candle in between comes near a barrier.
- **Candles are the perp's trades (hourly, period-end stamped), not index minute closes**; a perp wick (3,505) is not a feed print. The 30-min bars and the tape carry the index `ref`; neither shows an approach to a barrier.
- **The race's pre-relaunch life** (12-14 to 12-19) is not in the ledger (no quotes); the perp candles cover it (section 1.4).
- **The counterfactual edges (section 1.3 table)** are computed with gates the live bot does not remove: for sign and size only. The hypothetical P&L lines are arithmetic on the settled payout.
- **Harness fidelity:** reproduces the live gold order exactly (fair, limit, tag, edge); the broker and book depth are not run, so quantities are requested sizes.
- **Not measured:** the effect of observing only eligible hours on the race probability (an argument only); the silver HIT feed gap; the second independent read of the WTI gap (the KXWHENWTIHIT rungs also settle on PYTHOIL: their status against the perp's highs after the Dec 31 / Jan 1 settlements is the next check).
