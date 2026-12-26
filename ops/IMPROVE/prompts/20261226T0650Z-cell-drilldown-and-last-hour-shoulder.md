# A drill-down for one calibration cell, and its first use: the last-hour shoulder across series

Written 2026-12-26 06:50Z by the Fable improvement run. Role for the commits: Head of Engineering.

## Goal and why
The fund has one lead with money behind it: buy NO on KXNATGASD rungs whose YES mid is 10-25c in the last hour
before the close (`research/calibration/history.md`: 31 events, +12.73c net, t 11.1 by event; `backtest.py --mode
history` on P3's gated bot: t 1.83 as built, t 3.32 on the 10-25c variant). Nothing has been seated on it, and no
desk has a second lead. Audit evidence that the validation step is the bottleneck, not the scan:
- `calibration.py` finds a cell in seconds. To check ONE cell, P3 wrote five separate scripts in two days
  (`research/notes/p3-*`), each with its own clustering, fee and window rules; P6, P7, P1 and Research wrote their own.
  Since the last run: 9 quant shifts, 0 builds, all "measurement only".
- Nobody has asked the three questions that decide whether a cell is an edge or an artefact: (1) does it hold at
  the neighbouring horizons and on the other side of the ladder, (2) does it hold on the other series that close
  the same way, by CLOSE DAY, (3) do the recorded books (real displayed size, 8 days) agree with the hourly candles.
- A scout in this run answered them for the shoulder and the answers are new: the effect lives only in the last
  hourly candle before the close (natgas 10-25c NO: +9.6c at 1 h, +1.7c at 2 h, -4.4c at 3 h), only on the upper
  side (buying YES on the 75-90c rungs earns +2c, t 0.4), on every daily that settles on the 5:00 PM ET minute
  (Brent +10.0c t 2.76, gold +6.9c, silver +5.9c, copper +2.2c) and NOT on WTI, which settles on the 2:30 PM ET
  settlement price (-2.0c). The recorded books show a median of 500 contracts displayed at the quote the bot would
  take, against the 20 that history mode assumes. Backlog item 4 asked for exactly this study.

So: ship the tool that answers those questions for any cell in one command, with the fund's rules built in, and
file its first output as the cross-series shoulder study every desk can act on.

## Exact behaviour
`python3 scripts/cell.py --series KXNATGASD[,KXBRENTD,...] --band 10-25 --side no [--h 0.5-1.5]
[--max-spread 5] [--horizons 1,2,3,6] [--placebo KXWTI] [--out research/notes/<name>.md] [--no-write]`

- An observation is one rung of one event at ONE frame: the last frame whose time to the market's close is inside
  `--h` (hours). Sources are scored separately and never mixed: `history` (hourly candle closes from
  `panel.history_frames`, size unknown) and `recorded` (the engine's own frames from `panel.frames`, with the
  displayed size at the quote taken).
- A rung qualifies when its strike type is `greater`, both quotes exist with 0 < bid < ask < 1, the spread is at
  most `--max-spread` cents and the YES mid is inside `--band` (cents, low inclusive, high exclusive).
- `--side no` buys NO at 1 - YES bid; `--side yes` buys YES at the YES ask. Net is the payout minus the price minus
  the taker fee per contract on a 100 lot (`engine.fees.kalshi_fee`, the market's own multiplier), in cents; no
  exit fee, held to settlement. Results come only from `panel.outcomes`; a market without a binary result is dropped.
- Units: nested rungs of one event are ONE bet (the event's mean); events that close on the same UTC day are ONE
  day (the mean of that day's event means). Per series the table is by event; anything pooled is by close day.
- Output: (1) a per-series table (events, rungs, mean mid, hit rate, net per event, t, losing events, worst event,
  first-half and second-half means by date); (2) the pool by close day, with and without each `--placebo` series
  (placebos are reported, never pooled); (3) the same pool at each `--horizons` centre (window centre +/- 0.5 h) and
  on the MIRROR cell (the other side of the ladder: band 100-hi..100-lo, opposite side), which says whether the
  effect is a width error (both sides pay) or a one-sided one; (4) the recorded frames: events, days, net, and the
  median and 10th percentile of displayed size at the quote taken; (5) a verdict line.
- Verdict, fixed in code: `not evidence yet` under 20 close days; `LOSES` if the mean is at or below 0;
  `unproven: no losing day` if no day lost; `not told apart from luck` if t under 2; `one half only` if either
  half's mean is at or below 0; else `holds on candle quotes: a lead to confirm on recorded books, not a seat on
  its own`. It always prints how many cells the caller says were tried (`--tried N`, default 1) and divides
  nothing by it: it is a reminder line, the Bonferroni bar is in `calibration.py`.
- Read-only: reads `data/` through `engine.panel`, writes only the `--out` file. No network.

## Files and contracts
- New `scripts/cell.py` (pure functions `observe_frames`, `summarise`, `verdict`; `main`). No change to engine/,
  fund/, data/, the locked values, or any seated strategy. `calibration.py` unchanged.
- New `tests/test_cell.py`: fee and side arithmetic against hand values; last frame in the window wins; nested
  rungs are one bet and two events on one day are one day; the mirror cell; every verdict branch; a non-binary
  result and a one-sided quote are dropped.
- `roles/_COMMON.md` and `roles/QUANT.md`: one paragraph on when to run it (after a scan names a cell, before any
  build) and that its verdict line is quoted whole.
- `research/notes/last-hour-shoulder-2026-12-26.md`: the first output plus what it does and does not show.
- Short notes for the desks that own the series (P1 Brent, P3 natgas, P6 gold and silver, P7 copper, P8 all).

## Plan
1. Write `scripts/cell.py` around one pass over each source that keeps, per (series, event), the newest frame in
   each requested window. 2. Tests. 3. Run it on the shoulder (five 5 PM series, WTI as placebo), check the numbers
   against the scout. 4. Notes, roles, log. 5. pytest, validate --strict, drill. 6. Commit, rebase, push.

## Edge cases
- History frames carry size 0: the size columns are printed only for the recorded source.
- A day with events of several series is one day in the pool; a series with under 3 events prints no t.
- Half-session closes (18:45Z on 12-24) are handled by using each market's own `close`.
- The mirror of 10-25 NO is 75-90 YES. A band that straddles 50 mirrors onto itself and is refused for the mirror.
- The recorded source has few days: its line is printed with its count and never given a verdict.

## Acceptance
- `python3 -m pytest -q tests` (348 + the new tests), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- `python3 scripts/cell.py --series KXNATGASD --band 10-25 --side no --max-spread 8 --no-write` reproduces the
  scout (which allowed an 8c spread: 36 events, +9.59c, t 3.37) and runs in under 30 s.
- If the natgas cell still holds after the drill-down: a mutant of P3's gated file narrowed to what the evidence
  supports, through `admit.py --parent` (SHIP) and `backtest.py --mode history`, handed to P3's PM as a READY TO
  SEAT line. The seat is the PM's call; this run does not seat.
- The default scan (`calibration.py`) output is byte-identical before and after.
