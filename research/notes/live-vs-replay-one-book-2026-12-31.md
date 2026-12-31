# Live against replay: one of them was wrong about 12-29, and it was the live tick

Fable improvement run, 2026-12-31 13:15Z. Closes backlog 2 of the 07:40Z run. Nothing here is an edge claim.

## The disagreement

P3-03 (`strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py`, slow clock, seated 12-26) has a live record of two
fills, both on the 12-30 natgas close, +$33.57. The same file replayed from its seat instant
(`forward.replay(reg, since=1798269312)`, series KXNATGASD, 595 frames, 211 slow ticks, clock forced 0 times)
buys on 12-29 as well and reads -$117.45 on two close days.

| tick (UTC) | bot | rung | recorded quote: NO ask (size) | live | replay |
|---|---|---|---|---|---|
| 12-29 20:45:58 slow | P3-03 | T2.790 | 0.81 (500) | no fill, `rej` 0 | 182 @ 0.81, settles -149.39 |
| 12-29 21:16:46 slow | P3-03 | T2.800 | 0.84 (500) | no fill; an order was sent (`subj.fair_ts` 21:16:46.99, fair 0.0963 = 0.55 x mid 0.175) | 3 @ 0.84, +0.45 |
| 12-30 20:51:09 slow | P3-03 | T2.770 | 0.77 | 95 @ 0.76 | 95 @ 0.77 |
| 12-30 20:51:09 slow | P3-03 | T2.775 | 0.87 | 85 @ 0.85 | 85 @ 0.87 |
| 12-30 20:47:09 fast | P3-04 | T2.770 | 0.76 | 48 @ 0.76 | not replayed here |
| 12-30 20:47:09 fast | P3-04 | T2.775 | 0.85 | 43 @ 0.80 | not replayed here |
| 12-29 20:47:58 fast | P3-04 | T2.790, T2.795 | 0.78, 0.87 | 47 @ 0.78, 42 @ 0.87 | not replayed here |
| 12-29 21:20:21 fast | P3-04 | T2.800 | 0.88 | 2 @ 0.88 | not replayed here |

Five of the nine orders met a book that was not the recorded quote: all four sent on slow ticks (two seen in the
fill price, two inferred from the missing fill) and one of the five sent on fast ticks. A slow tick runs the full
scan, so its quote is older when the depth book arrives.

## The cause (read from the code, consistent with every row; the depth books themselves were not recorded)

`engine/fetch.py` scans the top of book of every market (10.35 s into the tick at tick 541), then fetches the
top-5 depth book of each held, resting or watched market (16.19 s) and attached it as `lv` beside the scan quote.
The strategy read the scan quote. `Broker.levels` fills from `lv` when it is there. `runner._compact` and
`fine.M_KEEP` record the scan quote and drop `lv`, so a replay fills on the scan quote.

A taker with limit = the scan ask is then filled only if the newer ask is at or below it, at the newer price. In the
only code path that returns no fill and no reject (`_taker`: the level is above the limit, or under one contract),
P3-03's two 12-29 orders took nothing: the YES bid was 0.18 two minutes before 20:45:58 and 0.19 at the scan
(a one-cent flicker back makes the NO ask 0.82 against a 0.81 limit), and it fell from 0.16 to 0.12 in the two
minutes after 21:16:46. On 12-30 the newer book was 1 to 5c better on three of four orders and they filled there.
The same mechanism produces a maker's post-only rejects (P8-05 28, P8-06 10: a bid one tick inside the scan bid
crossed the newer book).

Not checked, because it cannot be from the ledger: what `lv` held on those ticks. The inference rests on the code
path and on the neighbouring frames.

## What it means for a reading

- Before this commit, a live taker's record is selected by a 6 s price move that no replay sees. For a NO buyer the
  fill happens when YES is being bid up and is missed when YES falls. P3-03's +$33.57 contains a missed losing
  fill of about -$149: a bot that decides on the book it is filled on would have taken it.
- P3-03's file on the two closes since its seat: live +33.57 on one close day, replay -117.45 on two. Neither is
  evidence at n = 1 or 2; the point is that they were not measuring the same thing.

## The fix

`engine/fetch.py::requote`: the depth book's top, when fetched, becomes the market's quote (yb/ybs from the best
YES bid, ya/yas from the best NO bid, the NO side mirrored). The strategy, the broker, the marks and the recorded
frames then hold one book per market per tick. A side the book does not show keeps its scan quote; a mix that would
cross leaves the market as scanned. `stats.requote = {n, moved, kept}` in health; `acct.miss` / `last_miss` count a
taker that took nothing. Tests: `tests/test_requote.py`.

## The check to make after the 12-31 22:00Z natgas close (backlog 2 of this run)

Replay `p3_natgas_shoulder_sell_m1.py` and `_m2.py` with `since` = this commit's instant and set the fills beside
`data/fills/2026-12-31.jsonl` for P3-03 and P3-04: same ticks, same prices, same lots up to the seat's size. If
they still differ on a watched rung, the next candidates are the sandbox's $10,000 against the Rookie's allocation
in `ctx.limits` and the seated params.
