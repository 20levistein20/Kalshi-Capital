# P8-05 (fast-clock flat maker): funnel and rejects, tick-days 12-27, 12-28, 12-29 (to 04:08Z)

Read-only study, desk P8. Method and every number: `p8-05-funnel-and-rejects-2026-12-29.py` (replica of the strategy's filters on the ledger) and its output `p8-05-funnel-and-rejects-2026-12-29.out.txt`. Nothing under data/ was written; no Kalshi tool used. **[I] = inference, not read from the ledger.** No edge claim.

## What is exact and what is inferred
- **Exact:** the perp gate. `perp_state` / `near_reopen` / `flat_hold` are replayed verbatim on the 2-minute tape archive (`data/meta/perp_tape_archive`, 2,351 ticks since 12-26 00:00Z) with the perp `open` flag from the recorded frames (12-27 23:13Z on) or the 30-min bars before that. Checks: at the last tick the replica reproduces the ledger's `notes` (GOL:mo, WTI:fl, BRE:fl, SIL:mo, COP:mo, NAT:mo) and `mem.fl` (WTI 4, BRENT 3, rest 0); for all 15 buy fills after 12-26 12:00Z the replica says the gate was open at the tick the order was posted (`posted_ts`).
- **Exact at the 30-min frames only:** the book filters (spread, band, window, room). 148 full frames since 12-26 12:00Z. Between frames the book is carried forward **[I]**: far rungs (more than 3 h from close) are not recorded on fast ticks. Replica wants contained the filled token for 9 of those 15 fills, so it **under-counts** wants.
- **Frame caveat:** the recorder drops unwatched rungs with vol24 = 0. The 12-29 events are listed with Brent 20, gold 40, silver 40, copper 50, natgas 80, WTI 30 rungs (`cache/universe_ids.json`) but the frames hold at most 15/23/17/10/24/14. Rung counts below are lower bounds.
- **Not recorded:** per-order logs. `data/ticks.jsonl` has no per-bot field; `notes` keeps only the last tick; the `data` git repo has one commit, so the `rej` counter has no history.

## Filters in the code (constant: value)
perp gate: `flat_rows` 5, `flat_q` 0.667 of the 24 h tape, `min_tape` 120, `flat_hold` 5 consecutive flat ticks, `reopen_h` 3.0 before and `reopen_after` 0.5 after the 23:00Z reopen (pull = 20:00-23:30Z); book: `min_hours` 12 to the rung's close, `min_spread_ticks` 4, `p_lo/p_hi` 0.05-0.95 on the mid; selection: `rungs` 2 nearest 50c per event; size: `lots` 10 per side, `ladder_cap` 50 contracts (|YES|+|NO| over all open positions of the series, including closed rungs awaiting settlement; a rung needs 20 free); `max_orders` 24; side check: bid+1 tick must be at or below other-ask minus 1 tick. There is no "3 h near-close band" on the ladder: the 3 h is `reopen_h` (the pull). The ladder-side band is `min_hours` = 12 h.

## 1. Blindness by tick (every 2-min tick, exact gate)
| day | ticks | pull 20:00-23:30Z | gate open (quotable by perp state) |
|---|---|---|---|
| 12-27 | 741 | 108 = 14.6% | WTI/Brent/Copper/NatGas 85% (perps SHUT until 23:00Z); Gold 37.5%, Silver 44.7% (perp open, "moving" 276-306 ticks, hold 121-145) |
| 12-28 | 737 | 107 = 14.5% | Copper 40%, Brent 34%, WTI 33%, NatGas 26%, Gold 12%, Silver 10% (perps live: "moving" 156-369 ticks, hold 177-197, pull ~90-103) |
| 12-29 to 04:08Z | 129 | 0 (next pull from 20:00Z) | NatGas 73%, WTI 63%, Brent 57%, Copper 17%, Gold 12%, Silver 8% |

`min_hours`: the daily ladder is listed ~24 h before the 12 h cut (12-29 events opened 12-28 10:01Z; cut 12-29 10:00Z), so the 12 h band by itself leaves about 0 blind time **[I]**; the 2-13% "no rung >12 h" ticks in the output are a recorder artefact (first recorded frame is 20-110 min after listing). The 12-28 events were listed 12-25 10:00Z, so 12-26 to 12-28 10:00Z had one long ~72 h window, not the daily cycle.

## 1b. ladder_cap was the binding filter on three series (from fills; exact)
Held per series (contracts, 20 free needed): WTI 37 from 12-26 03:02Z to settlement 12-28 23:34Z; Brent 32 from 12-27 03:27Z to 22:02Z 12-28; Gold 40 from 12-27 08:55Z to 22:02Z 12-28; Copper 24 (room 26, one rung) to 22:10Z; NatGas 3, Silver 0. Ticks with room < 20: 12-27 WTI 100%, Brent 85%, Gold 63%; 12-28 Gold 92%, WTI 98%, Brent 92%. Cap frees at 22:02Z, inside the 20:00-23:30Z pull, so the new ladder is quotable only from 23:30Z to 10:00Z = 10.5 h **[I from code]**.

## 2. Book funnel at the 30-min frames (sum of rung-frames; full table in .out.txt section 2)
| day, series | rows | window >12h | spread >=4 | band | spr&band | picked (top-2) | room ok | orders wanted |
|---|---|---|---|---|---|---|---|---|
| 12-27 Gold | 728 | 632 | 8 | 530 | 8 | 8 | 3 | 6 |
| 12-27 WTI | 933 | 807 | 423 | 691 | 366 | 173 | **0** | 0 |
| 12-27 Brent | 511 | 467 | 52 | 366 | 52 | 31 | 6 | 12 |
| 12-27 Silver | 452 | 450 | 23 | 422 | 19 | 19 | 19 | 38 |
| 12-27 Copper | 374 | 360 | 330 | 343 | 316 | 90 | 62 | 124 |
| 12-27 NatGas | 788 | 788 | 410 | 788 | 410 | 92 | 92 | 184 |
| 12-28 Gold / WTI / Brent | 1142 / 1421 / 774 | 503 / 877 / 443 | 16 / 163 / 31 | 399 / 648 / 385 | 16 / 152 / 31 | 16 / 67 / 29 | 1 / **0** / 2 | 2 / 0 / 4 |
| 12-28 Silver / Copper / NatGas | 932 / 904 / 2896 | 363 / 287 / 1176 | 25 / 28 / 673 | 303 / 204 / 1078 | 25 / 25 / 622 | 23 / 24 / 70 | 23 / 18 / 70 | 46 / 36 / 140 |
| 12-29 Gold / Silver | 183 / 120 | 150 / 110 | **0 / 0** | 105 / 72 | 0 / 0 | 0 | 0 | 0 |
| 12-29 WTI / Brent / Copper / NatGas | 151 / 106 / 47 / 174 | 143 / 93 / 41 / 158 | 39 / 3 / 12 / 64 | 121 / 79 / 20 / 110 | 39 / 3 / 3 / 50 | 12 / 3 / 3 / 16 | 12 / 3 / 3 / 16 | 24 / 6 / 6 / 32 |

Spread width (`min_spread_ticks` 4) is the dominant book filter for Gold, Silver and Brent (about 0-11% of in-window rungs pass); band is minor; cell width = the same 4-tick test (no separate cell filter). Ticks where the replica has at least one want, after gate and room **[I, carried-forward book]**: 12-27 Copper 84%, NatGas 85%, Brent 15%, Silver 11%, Gold 3%, WTI 0; 12-28 NatGas 22%, Copper 14%, Silver 7%, Brent 1.4%, Gold 0, WTI 0; 12-29 NatGas 73%, WTI 39%, Brent 23%, Copper 8%, Gold/Silver 0.

## 3. Windows A and B (split at the last pre-gap fill, 12-28 03:59:33Z)
Ledger (exact): `acct.oid` = accepted orders: oid 716 at 12-26 13:30Z, 2137 at 12-28 03:57Z, 3032 at 12-29 03:09Z, 3158 now. A = 38.5 h, 1,421 orders (36.9/h), 14 buy-fill rows. B = 24.1 h, 1,021 orders (42.3/h; re-posts after price moves and 30-60 min expiries, since `tick_no` advances only on slow ticks), 1 fill. Posting rate did not fall; resting exposure did **[I]**:

| | A order-ticks (per tick) | A fills | B order-ticks (per tick) | B fills |
|---|---|---|---|---|
| Gold | 70 (0.06) | 4 | 0 | 0 |
| WTI | 0 | 0 | 200 (0.27) | 0 |
| Brent | 266 (0.22) | 3 | 80 (0.11) | 1 |
| Silver | 322 (0.27) | 0 | 196 (0.26) | 0 |
| Copper | 2718 (2.29) | 5 | 180 (0.24) | 0 |
| NatGas | 3736 (3.14) | 2 | 670 (0.90) | 0 |
| total | 7112 (5.98) | 14 | 1326 (1.78) | 1 |

Scaling A's fills per order-tick series by series gives 1.6 expected in B vs 1 observed (Poisson P(<=1) = 0.53) **[I, tiny counts, books carried forward]**. A's fills came while the caps were still filling (WTI cap 12-26 03:02Z, Brent 12-27 03:27Z, Gold 12-27 08:55Z) and on weekend shut perps; since 12-28 04:00Z Gold, WTI and Brent were out by ladder_cap until 22:02-23:34Z, Gold/Silver perps were "moving" 50-60% of ticks, and the pull plus perp reopening took the evening.

Prints (`data/episodes`, recorded markets only): on rungs passing the book filters, ladder_cap room and the gate, A had 6 prints that would reach a bid+1-tick quote (Copper 3 prints / 31 contracts, Brent 2 / 14, NatGas 1 / 6); B had **0** (14 Gold prints, 157 contracts, hit candidate rungs but the Gold gate and cap were closed). The one B fill (Brent T89 N, 4 @0.52, posted 03:09:52Z, filled 03:11:52Z) was not in the replica's wants: T89 showed a 3-tick spread (0.43/0.46 at 02:46Z, 0.47/0.50 at 03:17Z), so the spread test must have passed at a tick between those frames **[I]**.

## 4. Rejects
Recorded: `rej` = 19, `last_reject` = "post_only buy would cross the ask", `errs` 0, `last_error` null, status active, paused false, ladder green, frozen_until 0. The 12-27 value of 5 is as given to me; the ledger holds no earlier value. **Counts by reason cannot be made from the ledger**: only the counter and the last string persist. 19 against 3,158 accepted orders is 0.6%, and 14 since 12-27 against 1,021+ in B is at most 1.4%, so rejects cannot account for the missing fills in size. A "no averaging down" block on a subject would re-reject every re-send each tick, so 19 total points to rare events **[I]**. The strategy checks bid+1 tick <= other-ask - 1 tick on its own quotes, so a "cross" reject needs the broker's book (`lv` top-5 from the order book) to differ from the market row the strategy read; I could not test that without the order book **[hypothesis, not checked]**.

## 5. Answer
The single fill in ~23 h is explained by the funnel, with no sign of a fault in what the ledger shows **[I]**: (1) three series (Gold, WTI, Brent) quote nothing while `ladder_cap` holds 32-40 contracts on ladders that are inside the 12 h cut and unsettled, which was until 22:02-23:34Z on 12-28; (2) the 12-27 conditions that produced most fills (WTI, Brent, Copper and NatGas perps shut for the freeze, a ~72 h ladder window) ended at 23:00Z 12-27, and with live perps the gate is open 10-40% of 12-28 ticks; (3) the 3.5 h pull is 14.5% of each full day and the cap-release at 22:02Z falls inside it; (4) spread >= 4 ticks leaves 0-3 candidate rungs for Gold, Silver and Brent most of the time. Resting orders per tick fell from about 6.0 to 1.8; the ledger's order count did not fall. Evidence a fault would show and is absent: errs 0, ticks ok, bot active and unpaused, replica gate and flat counters match the ledger. Not testable here: whether the broker's cross rejects reflect a book mismatch, and unrecorded wings.
