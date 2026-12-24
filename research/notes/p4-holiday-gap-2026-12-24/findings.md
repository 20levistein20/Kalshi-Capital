# P4 holiday gap, 12-24 18:45Z: do P4-05 / P4-06 read a stale perp or skip? (paper, measurement only, no edge claim)

Scripts `00`..`06` (+ `h.py`) with outputs beside them; real unmodified bot files (hashes = account hashes), the engine's own `Context` and `perptape` code. Frames: ticks 1..233, last 12-24 22:23:05Z.

## Answer
**Neither bot skips.** Both read the closed perp as if it were live. **No order was placed on it:** live fills after the close = 0 for every P4 bot (`06_live_fills_after_close.txt`; last fills P4-06 12-23 13:41, P4-05 12-24 13:11).
**P4-06 cannot be hurt on today's events** (W-28 centre does not read the frozen part: identical to 5 decimals under a +-10% RBOB shock). **P4-05 can** (centre reads it with ~5% weight); it is paused from tick 228, so it cannot act.

## 1. What a bot sees while closed (`00_inspect.txt`)
- Quotes keep coming: `open=0`, `bid/ask/last/ref/mark` frozen. Tape: last changed row 18:44:29, first frozen row 18:46:29, 114 identical rows to 22:23:06 (both perps). Tick 226 (18:48) is the first closed frame.
- RBOB frozen: bid/ask 2.4166/2.4336 (spread 1.70c vs 0.24c last open), ref 2.4257. Diesel: 3.1780/3.1791, ref 3.1784.
- Bars: engine writes a flat bar every 30 min (18:30..22:00 = 8 bars, open flag 0, `perptape.py:51-53`) but `perp_hist(res='bars')` drops the flag (`perptape.py:110-112`). **Last-bar age at tick 233 = 23.1 min; it can never exceed 30.** Candles end 12-24 00:00 (daily refresh), nothing about today.
- Hourly candles show closures as MISSING hours, not flat bars. Ledger precedent: 46 flat closed bars (12-19 23:30..12-20 22:30), before either bot was seated: **ticks 226-233 are the only closed ticks either bot has lived.**
- Reads: P4-05 `:216` only tests that the quote exists (a closed perp's is truthy), `:219` `len(bars)<48`, bars via `:218`. P4-06 `:93-100` curve = candles + bar `ref` + **live ref appended at ctx.now** (`:97-98`); its age guard `:320` therefore sees age 0.0 min at every tick (column `curveAge`) and cannot fire while a ref is quoted. No file reads `q.open`, `ref_ts` or `next_open` (the ledger drops the last two, `runner.py:_compact`).

## 2. Replay validation (`01_validate.txt`)
P4-06 ticks 95..233: gate counts `fn/efn`, `why/last/need/wat/want/prt`, `cnt` (bars 238, rbob [387, 2.4257], anchor 3.3481, margin 0.7547, gate) all equal live; 4 buys + 2 sells equal live fills. Only `ids` differs ([22,0] vs live [42,0]: snaps keep only vol24>0 or watched markets, `runner.py:541`). P4-05: replay memory equals live through tick 227, first difference tick 228 (`wl`) => paused from tick 228 (19:49Z); tick 215 order replays to fair 0.7662 = logged fill.

## 3. Gate per tick since 18:45Z (`02_replay_postclose.txt`; centre, W-28 crossing, shift/gap in c)
| tick (Z) | P4-06 m0.75 live book | shift/need | P4-06 m0.93 live | P4-05 as-if-unpaused, live book (gap) |
|---|---|---|---|---|
| 226 18:48 | shift_small | +0.82/0.86 | held | inside max_gap, no rung passes (+2.84) |
| 227 19:18 | **held** | +0.87/0.85 | held | same (+2.58) |
| 228-233 19:49-22:23 | shift_small x6 | +0.87/0.88 down to +0.67/0.85 | held x6 | same (+2.47 .. +2.63) |
- P4-06 m0.75 centre 3.3389..3.3402 vs W-28 crossing 3.3307..3.3334; orders 0, closes 0. m0.93 centre 3.3545..3.3558, shift +2.2..+2.4 vs need 1.6; orders 0.
- **Flat (no position) variants would have ordered:** P4-06 m0.75 once (tick 227: 110 YES >3.33 @0.55, 347 YES >3.34 @0.17); m0.93 every tick (16 orders); P4-05 7 of 8 ticks (544-638 x YES >4.92 @0.61-0.72, fair 0.85-0.86). **Same orders appear at open ticks 224/225** (P4-05 618 @0.63): ladder quotes drive them, not the closure.
- P4-05 as paused: `on_tick` not called ticks 228-233 (`runner.py:425-428`; buys cancelled); ticks 226-227 ran live, no order.

## 4. How much can the frozen input move the centre? (`03`, `04`)
- Time alone, flat bars: P4-05 centre 4.95080 (19:00) -> 4.94399 (+96 h) = -0.68c; **identical to "bars stop"** (EMA is continuous-time, diff 0.000).
- P4-05 hidden move of x% at the close (bars+quote shifted, real code, tick 233): **+-0.165c per 1%** (1% = 3.18c): +-5% -> +-0.82c, +-10% -> +-1.65c. Gap now +2.51c vs `min_shift` 2.50c and `max_gap` 5.0c: -1% (gap +2.34) switches a flat bot's order off, +1% keeps it. Live book (13 YES >4.92): no order at any shock.
- P4-06 W-28 (lookups 12-20..12-22, all real): d(centre)=0.000 for RBOB +-10%. First event day reading the frozen value: **12-31** (lookup 12-25 00:00). Per 1%: 12-31 0.053c, 01-02 0.157c, 01-04 0.255c, 01-05 0.303c vs need ~0.85c. In the 22:23 frame only D25, W28 (+ monthly M31, ignored by P4-06) exist.
- History (`04`, hourly candles 12-10..12-24): reopen gaps RBOB +0.41/+0.14% (weekends), +1.24% (2-h halt); diesel +0.02/+0.44%, +0.92%. |24h| move median 1.4%/2.1%, p90 4.6%/4.3%, max 5.2%/7.3% (RBOB/diesel). At p90 a hidden diesel move = ~0.7c of centre error, at max ~1.2c.

## 5. Conclusions
**(a) Defect: yes in the code, dormant in the numbers.** (i) P4-06 `:96-98` + `:320`: the freshness guard is vacuous (live ref appended at now), `:114` reads the frozen value for any event day >= 12-31. (ii) P4-05 `:216/:219/:246`: no closed/frozen test; entries on a flat book would continue on the frozen bars. No live order resulted.
**(b) Smallest guards** (`guard_proposal.diff`, not applied; in-memory patch replayed on all frames, `05_guard_test.txt`):
- P4-06: `frozen_after(ctx)` (closed AND flat bars > 6 h) + `carry_forward` returns None when a lookup is after it => `no_bars` for that event only. **Behaviour change: none on ticks 95..233** (0 differing), none on W-28; from 00:30Z 12-25 it blocks events with day >= 12-31 (and, on weekends, events whose lag lookup falls in the closure).
- P4-05: add `and ctx.perp("KXDIESELFUTURE").open` to `usable` (`:246`), entries only, exits untouched. **Behaviour change: yes** - no entries while the perp is closed (7 of 8 flat-book orders removed at ticks 226-233; 0 changes with the live book; closed = 54 of 238 bars in the 30-day store). Given 0.165c/1%, the trader may prefer to leave P4-05 paused instead.
**(c) 12-25 frames, perp still closed:** P4-05 paused => nothing. P4-06's W-28 gate follows only the ladders: on frozen ladders `shift_small` (+0.67 vs 0.85) with the live book holding; the closure changes nothing there. D25 closes 04:59Z, the anchor rolls to the next daily ladder, which is not in the ledger frames. **Reopen:** P4-06 W-28 no jump risk; later events 0.05-0.3c per 1%. P4-05 (if unpaused) +-0.165c per 1%: the observed worst reopen gap (1.24%) = 0.2c; first-tick risk is its threshold sitting 0.01c from a flip, not the size of the jump.

## Caveats
Counterfactual shocks are what-ifs, not data. Margin schedule 0.75/0.93/0.75 from trader notes (as in earlier harnesses); the 0.93 variant forks memory at 12-24 00:00Z. Frames are the 30-min slow ticks only. History n: 2 weekend gaps, 1 halt, 13 days of candles; no holiday precedent. Pause tick 228 is inferred from memory, not logged.

## NOT shown
Whether the underlying NYMEX RBOB/ULSD moved while the perp is shut; the reopen time (`next_open` unpublished and dropped by the ledger); D26/Jan listings (unrecorded markets); any fills, P&L or edge; whether live `ctx.perp` carries `ref_ts` (ledger cannot show it); an engine-level fix (exposing the open flag in `perp_hist` bars is Engineering's call).
