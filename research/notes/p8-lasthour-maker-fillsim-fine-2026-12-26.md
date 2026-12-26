# P8: the last-hour maker fill simulation, ready for the two-minute frames (2026-12-26, quant bell F)

Quant P8. Nothing here is a result about money. It is a tool, checked, and a rule written down before the data exists.

## What was built
`research/notes/p8-lasthour-maker-fillsim-fine-2026-12-26.py` is `p8-lasthour-maker-fillsim-2026-12-26.py` (the replay of
`strategies/p8_flow/p8_brent_lasthour_maker.py` on recorded frames, filled by the engine's own maker rule, settled from
`panel.outcomes`) with four changes: `--fine` reads `panel.frames(fine=True)`, so the bot decides every ~120 s as the seated fast bot would;
`--from-close` / `--to-close` replace the hard-coded v1 cutoff; an order's life is `ttl x slow_minutes` of TIME under `--fine` (v1 counted frames,
which at two-minute cadence would expire a quote after four minutes instead of an hour); a fine frame within 30 s of a full frame is dropped (the
full frame already holds those markets).

## Checks run (all on this checkout, 2026-12-26 18:0xZ)
1. **Regression.** Without `--fine`, with the default dates, v2 prints 273 lines identical to v1 (`diff` empty). With `--fine` today it is also
   identical to v1, because `data/fine` does not exist yet (below).
2. **Mechanics, on a stream that is NOT data.** `--selftest-upsample` interpolates the recorded slow frames onto a 120 s grid in the last 2 h of
   each close and runs the same replay: it completes in 3 s at 2-minute cadence (136 frames per series in the window against 8 in v1). Its
   output is in `...fine-2026-12-26.selftest.out.txt`; it shows 164 natgas orders on 4 events and 0 simulated fills. Both numbers are properties of
   an interpolated quote that moves every two minutes (the bot re-posts, losing queue) and of a tape that holds 17% of natgas volume; neither is
   evidence about the bot. Interpolated Brent quotes cross into the band, so "2 of 4 Brent events quoted" there is an artefact, the real v1 count is 0 of 4.
3. **Not exercised, so not claimed:** all 170 simulated orders in the self-test ended by "cancelled" (the interpolated quote moves every
   tick), so the new time-based expiry (`exp_ts`, 2 x 30 min) and the "ran to close - 0.5 h" branch never fired. The first real read must
   check that an order whose price does not change ends as "expired" about 61 minutes after its post, before any number from it is used.
4. Not run: any fill or P&L claim. There are no real two-minute frames to run it on.

## Why there is nothing to read yet
`data/fine/` and `data/meta/panel/fine/` are not on the `data` branch at 17:52Z. That is expected, not a fault I can see: the engine keeps near-close
frames only for markets within 3 h of their close, and today is Saturday, with the energy ladders shut until 12-27 23:00Z and no Brent or natgas close
until Monday 12-28 (22:00Z). The first window is 12-28 19:00-22:00Z. If `data/fine` is still absent on 12-29, that is Engineering's, not the desk's.

## Rule fixed before the data (so Monday's read cannot be chosen after the fact)
- Command: `python3 -I research/notes/p8-lasthour-maker-fillsim-fine-2026-12-26.py --fine --from-close 2026-12-28 --to-close <first unsettled close day>`.
- Read first, claim nothing: per event, the number of fine frames in 0.5-1.6 h, how many have an eligible in-band two-sided rung, the orders posted,
  and the queue ahead (displayed size at the best NO bid).
- A fill count or net $ is quoted only with its event count, n = close days of Brent and natgas separately, and the V2 tape upper bound beside it. Under
  8 events with a fill (MAKER-820's own kill count) it is "no read". The tape holds 17-32% of volume, so zero simulated fills is a lower bound.
- Looks counted: this tool has been run on 0 fine-frame samples; v1's variants (improve_ticks 3 and 2, tape upper bound) are the only variants.
- Does not decide MAKER-820. The bot stays unseated until the PM reopens it.
