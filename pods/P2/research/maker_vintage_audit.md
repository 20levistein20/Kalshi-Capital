# P2 maker fill-vintage audit (2026-12-11 03:45Z, PM P2) — script `maker_vintage_audit.py`

**Why.** The CRO's P8-10 lesson (12-11): fills are stamped at tick `now`, but books arrive up to ~100 s later. The maker
analog is in `engine/broker.py`: `_rest` stamps `o.ts = now` (before the fetch), and `process_resting` fills on prints
with `ts > o.ts`. A print in `(now_prev, now_prev + ms_prev]` can predate the book the quote was priced from, so the quote
is back-dated by up to one fetch. Trade-id dedup (`engine/fetch.py`) removes this for prints the previous tick already
delivered. It stays open for prints that tick did not deliver: new trade targets, the 150-market cap, API lag.

**Result (75 P2 maker fills, 473 contracts, from data/fills + the recorder tape in data/episodes):**

| class | fills | contracts | edge@fill (c/ct, by bot) |
|---|---|---|---|
| CLEAN: every reaching print is after the previous fetch ended | 17 | 114 | P2-03 1.84 · P2-05 2.34 |
| AMBIGUOUS: a reaching print is inside the previous tick's fetch window (upper bound) | 16 | 94 | P2-03 1.68 · P2-05 1.31 |
| UNAUDITABLE: no reaching print in the tape near the fill | 42 | 265 | P2-03 1.85 · P2-05 2.41 |

- Edge at fill does not differ between CLEAN and AMBIGUOUS fills (P2-03: 1.84c vs 1.68c). So the back-dated window
  shows no sign of handing us better prices. n is small. This is not yet evidence either way on realised edge.
- **56% of our fills (265/473 contracts) cannot be audited.** For 42 fills, the recorder tape holds no print that
  reaches our price in `(now_prev, fill now + ms]`. The nearest reaching print is 2 min to 17 h older, or missing. The
  engine filled them on prints that are not in `data/episodes`. Likely cause, not verified: the recorder's `rec_tape`
  lives in `carry` and is flushed only at slow steps, so prints from fast ticks in a run that ends before a slow step
  never reach the tape.
- Consequence: the tape cannot confirm any maker P&L (P2-03's kill tally, P2-05/06 legs) print by print. Filed
  `ops/requests/P2-maker-fill-prints.md`: put the filling print ts(s) and `o.ts` in every maker fill record.

**Pre-registered.** Once fill records carry the filling print and `o.ts`, rerun this audit. If AMBIGUOUS fills (print
before the previous fetch end) beat CLEAN fills by ≥ 3c/ct in 30-min markout at n ≥ 30 fills, P2 scores its kill
tallies on CLEAN fills only and reports the gap to the CRO.
