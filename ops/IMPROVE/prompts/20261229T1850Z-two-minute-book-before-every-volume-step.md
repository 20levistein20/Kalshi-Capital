# A two-minute book before every volume step, for every market (backlog 1, first half)

Written 2026-12-29 18:50Z by the Fable improvement run. Role: Head of Engineering.

## Goal and why
The only lane of this fund that pays no fee and the only one that fills is the maker lane (P8-05: 25 of the 28 fills
the live bots made, +$17.20, $0 fees). Since 13:10Z a post-only file can be replayed (`backtest.py --mode fine
--prints volume|strict`), but the replay is blind exactly where the flow is:

- `engine/fine.py` keeps a two-minute row only for a market within 3 h of its close. Measured on the full frames of
  2026-12-28 (`data/snaps`, recorded markets only, so a lower bound): **4,460 of the 4,812 half-hour intervals with
  a volume step (93%) and 1,207,942 of the 1,465,761 contracts traded (82%) were in 928 markets MORE than 3 h from
  their close.** Three AAA gasoline series alone (KXAAAGASM, W, D) trade 800k of the venue's 1.44M commodity
  contracts a day at a 1c spread, almost all of it far from the close.
- There the replay sees a book every 30 minutes, so `volume_print` applies its long-gap rule: trade-through only.
  All 10 live fills of P8-05 in the last window were made there; the replay found 7.
- The live tick already re-quotes the whole universe every 120 s. Nothing has to be fetched: the engine only has to
  remember the last tick's book of each market and write a row when its `vol` moved.

This is data that cannot be bought back later: every day it is not recorded is lost.

## Exact behaviour
### engine/fine.py (the recorder)
1. `carry["fine_prev"]` is `{market id: [ts, vol, yb, ya, ybs, yas, last]}`: the book of every non-stale market with a
   `vol` at the last tick that wrote (or tried to write) a frame. In memory; a loop process lives 27 minutes and the
   next starts within 150 s (measured: longest tick gap of the last 400), so `scripts/loop.py` calls
   `fine.save_memory` once when a process ends (`data/cache/fine_prev.json.gz`, about 40 kB, 53 times a day) and a
   process whose carry is empty loads it (`fine.load_memory`: entries older than `steps_keep_s` or misshapen are
   dropped; no file means an empty memory and no step row on that tick, where the replay falls back to its old rule).
   An entry of a market that is absent or stale now is kept as it is, and dropped after `steps_keep_s` (7200).
2. On every live tick that passes `min_gap_s`: a market NOT in the near-close rows whose `vol` is above the
   remembered one gets a row in the frame's `markets`: the usual `M_KEEP` row plus
   `"pv": [ts0, vol0, yb0, ya0, ybs0, yas0, last0]`, the remembered book (the book one tick before the step).
   Biggest step first, at most `fine.max_steps` (400) a tick; `exclude_prefixes` and `status` apply as for the
   near-close rows; a market with no quote on either side is still kept (its `vol` and `last` are the print).
3. A tick with step rows and no near-close row still writes a frame (`markets` = the step rows, the tick's perps).
4. `stats` for health.json: `rows` stays the number of NEAR-CLOSE rows; `steps` (rows written) and `steps_cut`
   (dropped by the cap) appear only when non-zero, so the existing exact-dict tests hold.
5. `fine.steps: false` in config turns the whole thing off (DEFAULT on).
6. Readers: `fine.frames(data, start, end, steps=False)` and `panel.frames(..., fine=True, steps=False)` DROP every
   row that carries `pv`, and a frame left empty, unless `steps=True`. So `cell.py`, the shown-size lookup and
   every desk script that reads `panel.frames(fine=True)` see exactly what they saw: markets near their close.
7. Filing: step rows are ordinary market rows to `panel.encode_day` (`pv` rides in the rest group), so the filed
   day is lossless and `same_frames` checks it. No change in engine/panel.py's format.

### scripts/backtest.py (`--mode fine`)
1. `fine_replay` reads with `steps=True`.
2. A step row in a FINE-ONLY snapshot is served with `stale: True`: the broker's book holds it (a resting order is
   filled from its print, a held position is marked on its fresh quote) but `ctx.markets` does not, and a new order
   on it is rejected. A fast bot therefore never sees two rungs of a twenty-rung ladder. (Live, a fast tick shows
   the whole universe; the replay cannot, and must not invent a partial ladder.)
3. On a slow tick (full frame + fine frame merged) the full frame's row wins as before, and takes the `pv` of the
   fine row of the same market.
4. `step_prints`: when a row carries a `pv` newer than the market's previous replayed observation, the print is
   made against `pv` (about 120 s old: the normal rule with a side from the spread, not the long-gap rule). If the
   remembered volume in `pv` is itself above the previous observation (a step the recorder did not see: cold
   start, cap), that older step is first made a print on the old rule, stamped at `pv`'s time, with `pv`'s `last`.
5. `info["prints"]["pre_book"]` counts prints made against a `pv`; `info["step_rows"]` the rows served. The
   `prints:` line says how many prints had a two-minute book and stops saying every far market is seen each 30 min
   when there are any.

## Contracts to respect
- No venue call, no change in `data/` by hand, no locked value, no strategy file. A fault in the step never costs
  a tick (the runner already wraps `fine.step`).
- Frames recorded before this change have no `pv`: every replay over them is byte-identical to before.
- `tests/test_fine.py` and `tests/test_backtest_fine.py` pass unchanged; new tests are added to both.

## Plan
1. fine.py: `DEFAULTS` (`steps`, `max_steps`, `steps_keep_s`), `step_rows`, `remember`, `build_frame(extra=)`,
   `step`, `frames(steps=)`. panel.py: pass `steps` through.
2. backtest.py: the four points above; docstring and the `prints:` line.
3. status.py: the near-close line also prints the last tick's step rows.
4. Tests: recorder (a far market whose vol moved gets a row with the right `pv`; no row on the first tick, on an
   unchanged vol, for a near-close market, for a stale market; the cap; a steps-only frame; default readers do not
   see the rows; a day with step rows files lossless), replay (a far-market resting order filled in `volume` mode
   from a mid-spread print it could not get on the 30-minute rule; the row is not shown to a fast bot; the hidden
   older step).
5. Docs: roles/_COMMON.md, STRATEGY_GUIDE.md, config `_doc`; LOG.md; push.

## Edge cases
- `vol` falls (a venue correction): no row, the memory takes the new value.
- The same market steps on consecutive ticks: each row's `pv` is the row before; the replay's own memory is as new,
  so `pv` is not newer and the normal path is used.
- An outage: `pv` may be older than 300 s; the replay's long-gap rule applies by itself (`ts - pv.ts`).
- A market that moves inside the horizon between two ticks: it is a near-close row now; its previous replayed row
  may be the 30-minute one. Accepted (one interval per market per close).

## Acceptance
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- A replay of a seated file over the existing frames gives the same result line as before the change.
- After the next live ticks: `health.json` `stats.fine.steps` > 0 and rows with `pv` in `data/fine/<day>/`.
