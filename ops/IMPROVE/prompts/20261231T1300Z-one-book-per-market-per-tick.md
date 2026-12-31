# One book per market per tick: a bot decides on the book it is filled on

Written 2026-12-31 13:00Z by the Fable improvement run. Kind: engine correctness (a live/replay disagreement,
backlog 2 of the 07:40Z run). Role for the commit: Head of Engineering.

## Goal and why

The fund's only lead with a t above 3 is the natgas last-hour shoulder (P3-03 slow, P3-04 fast). The forward board
(shipped 07:40Z) and `backtest.py --mode fine` promise that a replayed file earns what a seat would. They do not, and
the cause is in the live tick, not in the replay:

- `engine/fetch.py` scans every market's top of book (`yb`, `ya`, `ybs`, `yas`: `stats.at.scan` 10.35 s into the tick),
  then fetches the top-5 depth book of every held, resting or watched market (`lv`: `stats.at.depth` 16.19 s) and
  attaches it BESIDE the scan quote.
- A strategy reads the scan quote (`m.yb`, `m.ya`, `m.nas`). The broker fills a taker from `lv` when it is there
  (`Broker.levels`), checks post-only crossing against `lv`, and reads the queue ahead from `lv`.
- The recorder keeps `yb/ya/ybs/yas` and drops `lv` (`runner._compact`, `fine.M_KEEP`). So a replay fills at the scan
  quote, live fills at a book about 6 s newer, and a live order whose limit is the scan ask finds nothing when the
  book has moved one cent, with no reject and no record.

Evidence from the ledger (the P3 bots, the only live taker fills since 12-28):

| tick (UTC) | bot | rung | recorded quote: NO ask | live fill | replay fill |
|---|---|---|---|---|---|
| 12-29 20:45:58 slow | P3-03 | T2.790 | 0.81 (500 shown) | none, `rej` 0 | 182 @ 0.81, settles -149.39 |
| 12-29 21:16:46 slow | P3-03 | T2.800 | 0.84 | none (order sent: `subj.fair_ts` 21:16:46.99, fair 0.0963) | 3 @ 0.84 |
| 12-30 20:51:09 slow | P3-03 | T2.770 | 0.77 | 95 @ 0.76 | 95 @ 0.77 |
| 12-30 20:51:09 slow | P3-03 | T2.775 | 0.87 | 85 @ 0.85 | 85 @ 0.87 |
| 12-30 20:47:09 fast | P3-04 | T2.770 | 0.76 | 48 @ 0.76 | not replayed here |
| 12-30 20:47:09 fast | P3-04 | T2.775 | 0.85 | 43 @ 0.80 | not replayed here |
| 12-29 20:47:58 and 21:20:21 fast | P3-04 | three rungs | 0.78, 0.87, 0.88 | filled at the recorded quote | not replayed here |

Five of the nine P3 orders since 12-28 met a book that differed from the quote the bot decided on, by 1 to 5 c,
inside one tick: all four sent on slow ticks (a full scan, an older quote; two seen in the fill price, two inferred
from the missing fill) and one of the five sent on fast ticks. The
replay of P3-03's file from its seat instant reads -$117.45 on two close days; its live record is +$33.57 on one.
The same mechanism explains P8-05's 28 and P8-06's 10 post-only rejects (a bid one tick inside the scan bid crossed
the newer book). A live taker is filled only when the newer ask is at or below the older one: for a NO buyer that is
when YES is being bid up. The live record of every taker is therefore selected in a way no replay reproduces, and
the board's rows are not comparable with a seat.

## Exact behaviour

1. **The depth book, when fetched, IS the market's quote for that tick.** In `engine/fetch.py`, after
   `fetch_orderbooks`, each market that got a book is re-quoted from it: `yb`/`ybs` from the best YES bid, `nb`/`nbs`
   from the best NO bid, `ya = 1 - nb` with `yas = nbs`, `na = 1 - yb` with `nas = ybs` (the same mirror
   `kalshi.normalise` uses). The strategy, the broker, the marks, the recorder's frames, the fine frames and the
   volume-step memory then all see one book per market per tick, and a replay of a recorded frame fills on the book
   the live broker filled on.
2. **A side the depth book does not show keeps the scan quote on that side** (an empty side in a top-5 reply must
   never wipe a bid that marks a position: `_mark_ref` would fall to last x 0.9). If mixing a fresh side with a kept
   side would give a crossed or locked quote (`yb >= ya`), the market is left exactly as scanned (counted `kept`).
3. **Health**: `stats.requote = {"n": books applied, "moved": of those, how many changed yb or ya, "kept": left as
   scanned}`: the share of watched books that move inside one tick, every tick, for free.
4. **A taker order that takes nothing is counted.** `Broker.execute`: a taker buy, or a taker sell of a held
   position, that makes no fill and no reject increments `acct["miss"]` and sets `acct["last_miss"]` (token, side,
   limit, the best displayed price). `engine/stats.py` and `scripts/status.py --pod` show it next to `rej`;
   `scripts/backtest.py` reports `misses`.
5. Nothing else changes: no strategy, no data file, no locked value, perps untouched (their quote and book are
   fetched in the same phase, 1.85 s into the tick), the replay code untouched (frames carry no `lv`; from this
   commit on, the recorded quote of a watched market is its depth book's top).

## Files

- `engine/fetch.py`: `requote(m, lv)` and its call; `stats["requote"]`.
- `engine/broker.py`: `_miss`, the count in `execute`.
- `engine/stats.py`, `scripts/status.py`, `scripts/backtest.py`: show `miss`.
- `tests/test_requote.py` (new): the unit cases, the snapshot integration, the broker cases.
- `roles/_COMMON.md`: one paragraph; `research/notes/live-vs-replay-one-book-2026-12-31.md`: the evidence table.

Contracts to respect: `Market` fields and their None/0.0 conventions; `_compact` and `fine.M_KEEP` unchanged (no new
key in a frame); `new_account` unchanged (old accounts load; `miss` is read with `.get`); the fetch order pinned by
`tests/test_fetch_order.py` (perps first, depth after the scan).

## Plan

1. `requote` as a pure function returning "moved" | "same" | "kept"; unit tests first.
2. Wire it where `lv` is attached; stats; integration test through `live_snapshot` with stubbed fetchers.
3. Broker miss count; tests: counted on a moved book, not on a reject, not on a sell of nothing.
4. Broker test: a taker that buys NO at `1 - m.yb` on a re-quoted market with a depth book fills at the price it read.
5. Full suite, `validate.py --strict`, `drill.py`.

## Edge cases

- Book empty on both sides: nothing to apply, quote kept, `kept` + 1 (the broker still cannot take from an empty book).
- One side empty: that side kept from the scan; crossing check; sizes of the kept side unchanged.
- A depth fetch that failed for a market: no `lv`, untouched (as today).
- Stale markets are never in the depth list. A market whose scan had no quote at all but whose book has one: re-quoted
  (it is in the list only because a bot holds, rests in or watches it).
- Rounding: prices rounded to 6 places as `normalise` does; `moved` compares at 1e-9.

## Acceptance checks

- `python3 -m pytest -q tests` (all, with the new file), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- New tests prove: quote = book top with mirrored sizes; one-sided book keeps the scan side; a crossing mix leaves
  the market untouched; a snapshot from `live_snapshot` carries the re-quoted market and `stats.requote`; a taker
  whose limit is the quote it read is filled at that price; a taker facing a moved book is a counted miss, not a
  silent nothing.
- The replay of P3-03's file is unchanged by this commit (old frames have no depth book): the note says which ticks
  before the commit a replay cannot reproduce.
