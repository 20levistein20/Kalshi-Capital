# Taker fills one tick later: the lower bound on every "recorded books" verdict, and on the live ledger

Role: Head of Engineering (Fable improvement run, 2026-12-30 01:15Z). Paper only. No venue call, no data file by
hand, no strategy file, no locked value, no broker or runner change.

## Goal and why (audit evidence)
A paper taker fill is made at the quote's own instant. Live, that quote is not new when the bot decides: a tick
fetches the perps first (done at +1.9 s), then scans the ladders for about 90 s (`health.json` tick 471: `at.scan`
91.3 s, 42 of 211 scan requests answered 429), and the bots run when the tick ends (+102.7 s). So every live taker
fill takes a quote that is 10 to 100 s old, and `--mode fine` fills at age 0. The report says so in words ("NOT
THERE: latency (the fill is at the quote's own instant)") and its best verdict ends "filled at the instant of the
quote", but no number says how much of a result rests on quotes that did not last.

What the ledger shows today:
- P3-04 (the fund's one lead, natgas last-hour shoulder NO, first live window 12-29): 3 taker fills, 91 contracts,
  booked edge at fill $6.48 (7.1c a contract). At the same rungs' next recorded row, 120 s later, the NO side cost
  0.76 (was 0.78), 0.96 (was 0.87) and 0.91 (was 0.88): +3.2c a contract lot-weighted, $2.90, 45% of the stated edge.
- P3's own notes (12-29): "the band rungs flip between two quote states about every other frame, and a fast bot
  takes the first one that crosses `edge_min`". A bot that harvests the favourable flicker is the paper trader's
  oldest illusion; the replay cannot tell it from a real quote.
- Only 7 live event-contract taker fills exist since the near-close frames began (12-27), so the live ledger cannot
  answer this; the replays (every `--mode fine` verdict since 12-29, P5's stale-book lead, the 15-minute platinum
  and palladium taker re-test due 12-31) can, with one more pass over the frames.
- Precedent: the perp clock (`--perp-lag 1`, 12-29 07Z) turned the 15-minute probe from +$77.55 to -$529.98, and
  `--prints strict` bounds the maker side. The taker side has no bound.

Scores at this run: engine 8 · data 9 · realism 6 · models 3 · velocity 7 · honesty 8 · competitiveness 3 · on
track 4. Realism of fills is the lowest of the things Engineering owns.

## Exact behaviour
1. `scripts/backtest.py`: `late_fills(data, fills, meta=None, max_wait_s=LATE_MAX_S)`. For every event-contract
   taker fill (not `maker`, not `perp`, side buy or sell) find the market's NEXT recorded row: the first row of that
   market in `panel.frames(data, fine=True, steps=True)` more than 1 s and at most `LATE_MAX_S` (200 s) after the
   fill, a row flagged `stale` never. The price of the side taken in that row: YES buy `ya`, NO buy `1 - yb`, YES
   sell `yb`, NO sell `1 - ya`. `slip = (that price - fill price) x (+1 buy, -1 sell)`: positive = the same order
   as a market order one tick later costs more. Counts: `same`, `better`, `worse`, `gone` (the side has no quote),
   `unseen` (no row in time: left as filled, said so). `slip_usd` = sum of slip x qty, `slip_c` lot-weighted cents.
   A `gone` buy is REMOVED from the result when its token has only buys and settle rows (its P&L, payout minus
   price minus fee, is taken out); otherwise it stays as filled and is counted `gone_kept`.
   Returns the per-event dollars to subtract (`by_event`), keyed as `fine_events` keys events (`meta`).
2. `late_events(ev, delta)`: the event table of `fine_events` with each closed event's net reduced by its delta,
   re-clustered by event, close time and close day with the same keys.
3. `run_fine` puts `r["late"]` (counts, slip, the three clusters) in the result. `fine_lines` prints one line after
   the taker-fills line; the verdict gets a suffix: `[QUOTE-AGE BOUND: ... count nothing]` when the verdict is
   positive and the one-tick-later net is not, `[one tick later: net X, t Y on n units]` when both are positive,
   nothing when no fill had a next row.
4. `scripts/late.py [--bot P3-04] [--days N]`: the same measurement on the LIVE ledger's taker fills
   (`data/fills/*.jsonl`), one line a bot and the fills, for the trader and PM shifts. Read-only.
5. Fee change from the price change is ignored (under 0.2c a contract); size one tick later is not checked; a
   position sold before settlement keeps its sell (sells are slipped the same way).

## Contracts to respect
- No change to the broker, the runner, the frames or any reader's default. `late_fills` only reads.
- A run with no taker fill prints nothing new; all existing report lines and JSON keys stay as they are.
- Close-day units and nesting exactly as `fine_events`.

## Plan
1. `late_fills`, `late_events`, `late_line`, `late_note` in scripts/backtest.py; wire into `run_fine`/`fine_lines`.
2. `scripts/late.py`.
3. Tests in tests/test_backtest_fine.py: worse / better / gone (removed, P&L out) / gone_kept / unseen / stale row
   skipped / maker and perp fills ignored / NO and YES, buy and sell prices; `late_events` re-clusters; the report
   line and both verdict suffixes; a run with no fills has no line; `scripts/late.py` on a tmp ledger.
4. roles/_COMMON.md (one paragraph), LOG.

## Edge cases
- Full frame and fine frame of one tick both hold the market: the first after the fill wins (same book).
- Volume-step rows count as rows (their own book), so a far-from-close fill is priced when the market traded again.
- Two fills on one market in one tick: both priced from the same next row.
- An event still open at the end is not in the table; its delta is ignored.

## Acceptance
- `python3 -m pytest -q tests` (536 + new), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- `backtest.py strategies/p3_natgas/p3_natgas_shoulder_sell_m2.py --mode fine --series KXNATGASD` prints the line,
  and its verdict without the new suffix is the same as before the change.
- `python3 scripts/late.py --bot P3-04` reproduces the numbers above (0.76 / 0.96 / 0.91, +3.2c, $2.90).
