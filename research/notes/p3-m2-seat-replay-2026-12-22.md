# P3 m2 (`p3_hh_ladder_fair_m2.py`) seat-time replay — quant, 2026-12-22 ~01:40Z

Read-only measurement. Repo file untouched (sha256 prefix `6af4843d4658e4b2` = gate hash, printed by the script). Nothing under `data/ engine/ fund/ config/ scripts/ tests/` or another desk edited; no account tools. Script `research/notes/p3_m2_seat_replay_2026_12_22.py`, full output `research/notes/p3_m2_seat_replay_2026_12_22.out.txt` (every number below is from that output unless marked). Connector input for the live-ladder check: `research/notes/p3_m2_live_frame_2026_12_22.json`.

## Verdict: SEAT AFTER FIX (a roster-params fix, no code change), probe size only

m2 is **not blind and not dead**: it emitted 42 orders on 51 live frames. The earlier "0 buys / 0 fills" was a stale measurement. But it has **no demonstrated edge**: its fair is the ladder's own median restated, the only independent input is a constant vol, the one settlement is a coin flip, and as written it risks $900 per event on a $2,500 Rookie stake. Fix = seat at probe size (PM's `new_bot.py --params`, the file hash is unchanged):

```
python3 scripts/new_bot.py strategies/p3_natgas/p3_hh_ladder_fair_m2.py --pod P3 --parent strategies/p3_natgas/p3_hh_ladder_fair_m1.py \
  --alloc 2500 --params '{"notional":100,"event_budget":150,"total_budget":400}' --decision "seat: probe, shape-vs-ladder-width, see research/notes/p3-m2-seat-replay-2026-12-22.md"
```
Replay of that sizing (run F): 2 taker fills, 184 lots, $147 at risk (6% of a $2,500 Rookie stake), +$34.77 settled on the one event. Do not raise size until at least 3 independent settled events exist.

## 0. How it was replayed
- Frames: all 97 `data/snaps` slow ticks since the relaunch (12-19 23:36Z .. 12-22 00:52Z, 49.3 h); **51 have the HH perp open** (first 12-20 22:59Z). `data/episodes` = the same 97 ticks (top-of-book subset + trade prints); I used its prints for maker fills (run E). `data/archive` holds only v1 accounts/fills: zero market frames since the relaunch. `meta/perp_tape.json` (731 rows, 24 h), `perp_bars.json` (100 bars), `cache/perp_candles.json` (488 hourly) used as stored.
- Through the REAL engine (`run_tick`, broker, risk gate), the engine's perp-history call patched to return the bars the live store held at each frame (as-of), with Rookie $2,500. Instrumented subclass `Instr` (outside the repo) vs the pristine class: **order streams identical (42 vs 42)**. Variant B (today's whole 100-bar store) = A. Variant C (perp level ×1.05, returns unchanged) = A, so **the perp level is not an input** (centre = `S + 1.0·(median − S)`, S cancels).
- Watch filter: m2 has 0 `ctx.watch`/`book`/`trades`/`settled`/`hist` reads; it reads `ctx.markets`, `ctx.perp`, `perp_hist(res="bars")`, positions, limits, cash. The engine's watch filter cannot blind it (unlike P4-01…03).
- **Why the earlier backtest said 0 fills:** `research/backtests/p3_hh_ladder_fair_m2.json` covers 51 steps (through 12-21 01:03Z), before the first taker entry (10:31Z). The same `scripts/backtest._run` on all 97 frames now gives 5 fills, pnl +76.14 (run D).
- **Fidelity gaps:** (a) live `ctx.markets` holds EVERY listed rung of KXNATGASD/W (priority series), `data/snaps` drops vol24=0 rungs: the live D ladder at 01:35Z had 50 rungs (40 tight) vs 12 in the 00:52Z snapshot. (b) The W live ladder could not be fetched (connector HTTP 429 on every try), so the full-ladder check is D only. (c) Sandbox pod capital $100k vs live ≈ $95k. (d) Maker fills are a lower bound: prints exist for 26 of 37 maker-order markets (recorder keeps only the top 150 by vol24).

## 1. Funnel (live = perp-open frames, summed over 51 frames; D = daily, W = weekly)
| gate | D | W |
|---|---|---|
| rungs seen | 1,678 | 337 |
| two-sided quote | 1,337 | 323 |
| inside width filter (≤4c spread, used for the median) | 1,254 | 318 |
| events with a usable ladder median (event-frames) | 48 of 64 (9 "few", 7 "nocross") | 50 of 51 (1 "few") |
| rungs with a fair (leave-one-out median OK, ≥0.5 h) | 1,550 | 313 |
| rungs in time (≥1 h) and two-sided; sides inside px band [0.06,0.94] | 2,073 sides | 563 sides |
| fair − ask − fee > 0 (beats fee + half-spread) | 572 | 209 |
| … ≥ 1c to spare | 405 | 194 |
| … ≥ 4c | 95 | 72 |
| … ≥ 8c (`min_edge`, taker gate) | **22** | **0** (max W edge 6.0c) |
| blocked after the gate: already held 15, depth (50% of displayed <1 lot) 15, loop caps 3, budget <$5 (limits/cash) 6 | → | |
| **taker orders** | **5** (3 frames) | 0 |
| maker branch (spread ≥4c) / maker orders | 176 / 27 | 20 / 10 |
Where candidates die: W at the 8c gate (never reaches it); D between 8c and an order (depth and "already held" remove 17 of 22). Closed-perp frames (46): m2 returns at its first gate; shadow evaluation shows 0 signals ≥1c there. Vol input: raw bar estimate 0.32–0.44 (deflated by 46 closed weekend bars), so the **0.60 floor binds on 51 of 51 frames**; realised from hourly candles is 0.559 (2 d), 0.591 (7 d), 0.634 (14 d), 0.671 (28 d), 0.675 (daily closes), so the floor ≈ realised, and re-pricing at 0.591 leaves edge unchanged (+0.033 → +0.035). That passes batch-1 rule 1's first leg; the second leg (ladder-implied) is where it fails, below.

## 2. Fair vs book: what the edge is
Signals (net E = fair_side − ask − fee ≥ 1c, m2 live gates): **599 (frame,rung,side) on 60 distinct rung-sides**, 405 D / 194 W; ≥4c: 167 / 47 rung-sides; ≥8c: 22 on 16 rung-sides, all D, all on one event, on 7 frames (12-20 23:30Z, 12-21 10:31, 13:35, 14:05, 19:43, 20:14, 20:44).

Top 10 distinct rung-sides by E (all KXNATGASD-26DEC2117, settled Pyth close in (3.130, 3.135]; T3, T3.130, T3.135, T3.155 confirmed with `get_market` today):
| frame | rung / side | ask | fair side | E | T to close | result |
|---|---|---|---|---|---|---|
| 12-21 20:44Z | 3.155 Y | 0.06 | 0.194 | +13.0c | 1.3 h | lost −6.4c |
| 12-21 20:44Z | 3.120 N | 0.14 | 0.278 | +13.0c | 1.3 h | lost −14.9c |
| 12-21 14:05Z | 3.075 Y | 0.68 | 0.818 | +12.2c | 7.9 h | won +30.5c |
| 12-21 20:14Z | 3.105 N | 0.10 | 0.224 | +11.7c | 1.8 h | lost −10.6c |
| 12-21 20:14Z | 3.110 N | 0.16 | 0.281 | +11.2c | 1.8 h | lost −17.0c |
| 12-21 20:14Z | 3.100 N | 0.06 | 0.174 | +11.0c | 1.8 h | lost −6.4c |
| 12-20 23:30Z | 3.140 N | 0.63 | 0.757 | +11.0c | 22.5 h | won +35.4c |
| 12-20 23:30Z | 3.145 N | 0.65 | 0.773 | +10.7c | 22.5 h | won +33.4c |
| 12-21 20:14Z | 3.150 Y | 0.08 | 0.192 | +10.7c | 1.8 h | lost −8.5c |
| 12-21 20:14Z | 3.145 Y | 0.13 | 0.244 | +10.6c | 1.8 h | lost −13.8c |
Only one gas ladder has settled since the relaunch, so there is no second event to score (earlier D/W events predate the ledger: no frames to replay). Scored on that one event (one event = one bet; frames/rungs are not independent): E≥1c booked +3.2c, realised **−2.2c**/ct (283/403 winners); E≥4c booked +6.8c, realised **−4.0c**; E≥8c booked +10.4c, realised **+0.3c** (7/22). The replay's own settled P&L (+$88 with prints, +$76 marked) is 2 ITM buys of 250 lots at 10:31Z (T3 Y at 0.79, T2.990 Y at 0.82) that won because gas closed above 3.0; the 4 late small fills lost $3.6.

**Shape vs centre.** Centre = the ladder's own leave-one-out median, shrink 1.0, so **centre edge is zero by construction and the perp is not an input** (run C). Decomposition of fair − mid on the bought side (all E≥1c, n=599): +5.4c = tails +0.8c, storage jump/basis −0.6c, **width +4.7c**, rung noise +0.5c. "Width" = m2's sd (vol 0.60 + 0.4% basis sd [+2.5% jump]) vs the sd fitted to the OTHER rungs' mids. Re-priced at the ladder's own width (m2's mixture kept): mean E −0.6c, only 33% of signals still E>0 (E≥8c: 23%). So **the edge is the disagreement between 0.60 and the ladder's implied width, nothing else**. The sign flips with time to close (ladder-implied calendar vol vs m2's equivalent): D 4–8 h 0.73 vs 0.62, 8–16 h 0.71 vs 0.61, 16–30 h 0.67 vs 0.61 (m2 narrower: it buys inside rungs = short vol); D 2–4 h 0.52 vs 0.64, 0–2 h 0.35 vs 0.78 (m2 wider: it buys the wings; m2's sd is 0.73% vs the ladder's 0.35%, of which the fixed 0.4% `basis_sd` adds about 0.09 points; all the 12-21 evening wing buys lost); W 30–80 h 0.79 vs 0.66. Had the centre been the perp ref (P3-01), the same signals would differ by −9.8c on average (E≥1c) and +5.2c (E≥8c): the basis effect, large and signed either way, which m2 removes.

**Restated Kalshi mid?** Partly. Fair is within 1c of the rung mid on 11% of rungs, 2c on 28% (mean |diff| 3.5c; wings 4.0c). Its only non-Kalshi content is the constant 0.60 vol (set from realised and ladder-implied measures taken 12-20), the mixture and the storage jump. LESSONS' "fair is the Kalshi mid restated" applies to the centre; the shape claim ("retail pays up for tails / ladder carries a variance premium over realised 0.59–0.67 at long T") is a testable thesis with a named counterparty, but 0.73 vs 0.60–0.67 is a small gap and nothing here validates it.

## 3. Expected entries, earliest tick
- Observed (51 live frames, 26.4 h): 5 taker orders on 3 frames, **all on one event** (D 12-21); 37 maker bids (19 frames on D 12-21, 1 on D 12-22, 10 on W); 0 W taker; D 12-22 so far 0 taker (max E 1.4c over 19 live frames). Maker fills in run E: 2 (9 lots). Live D ladder now (01:35Z, 50 rungs): 0 signals ≥1c, 1 maker bid.
- Earliest entry in the replay: first maker bid 12-21 00:01Z (1st frame with a median after the reopen); first taker **12-21 10:31Z, 11.5 h after the perp reopened (frame 23 of 51)**. Mechanically every gate is open at the next tick after a seat; an entry needs a book that disagrees by ≥8c, which the book does not show at 01:35Z (D). A first taker entry would most plausibly come mid-morning 12-22 (the 12-21 pattern, one day).
- Per week: 14 entry-frames (~23 taker orders) at the observed rate × 238 open-perp frames, exact Poisson interval 3–41; unreliable (one event). **Idle window** (seat ~02:00Z 12-22 → 12-27): the connector gives the HH perp `next_close_ts` 2026-12-24 18:45Z with no next open, so ≤129 live ticks, i.e. **~7.6 taker entry-frames (1.6–22), ~13 taker orders** at the observed rate. Idle-retire risk (no fill in 5 days) is low but not nil: it needs a firing day among about three daily events, and maker fills are not guaranteed. **The perp closes 3 h 15 m before the 12-24 daily and weekly close (22:00Z)**: m2 returns at the perp gate *before* its exit and cancel logic, so from 18:45Z it can neither exit nor re-post. Same every weekend.

## 4. EIA calendar — NOT VERIFIED by me
`WebFetch https://ir.eia.gov/ngs/schedule.html` was not answered (permission request timed out; told not to retry), the shell has no network and `WebSearch` returns titles only, so **I read no row of the EIA page**. What m2 assumes (printed by the script): Wed 2026-12-23 17:00Z (12:00 ET), no release Thu 12-24, then Thursday 15:30Z (10:30 ET in EST) on 12-31, 01-07, 01-14, 01-21, 01-28. The 15:30Z = 10:30 ET and 17:00Z = 12:00 ET conversions are right for EST, and the Thursday weekday maths and override logic check out on those dates. The only source for the 12-23 row is the Head of Research note (STORAGE-305), second-hand. Unverified and still to read on the page: 12-23 time, 12-24 "none", **12-31 and every January Thursday** (m2's own comment already says so). Practical effect inside the idle window: only 12-23 matters (it sets the 2.5% jump on W 12-24 and D 12-23); a wrong hour moves the jump by ≤5 h.

## 5. Other findings for the lead
- Gate warning from batch 1 (log funnel counters): m2's `ctx.log` shows only the centre funnel (events used/skipped, LOO skips), not edge/orders gates; add counters in any mutant.
- Ledger blind spot: nobody watches KXNATGAS rungs, so settlements never reach `settled.json` (desk note); m2 holds rungs, so it will fill that gap itself once seated.
- Not blocking, for a mutant: (1) move the perp-open gate below exits/cancels; (2) drop or scale `basis_sd` for T<3 h (it widens the near-close sd, which feeds the wing buys that lost); (3) event risk: m2 holds through the Wed 17:00Z print by design.
