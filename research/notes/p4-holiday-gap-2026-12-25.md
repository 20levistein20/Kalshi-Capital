# P4 holiday gap, ledger frames 12-24 18:17Z .. 12-25 01:27Z (ticks 225..239): do P4-06 / P4-05 act on a closed or stale perp? (paper, measurement only, no edge claimed)

Scripts and outputs: `research/notes/p4-holiday-gap-2026-12-25/` (`python3 -I <script>` from anywhere; each adds its own folder and the repo root to sys.path).
Real, unmodified bot files (hash = account hash, `01_validate.txt`); the engine's own `Context`, `perptape.update` and `PerpHistory(now=, bar_s=)` as of Engineering's commit `2042db86`.
Extends `research/notes/p4-holiday-gap-2026-12-24/` (ticks to 233): same harness, updated to the new engine API, frames to tick 239. Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ or pods/ was touched; nothing committed.

## Verdict
**Defect in the code, dormant in the numbers.** Neither bot tests whether its perp is open or stale, so both run their full order/exit logic on a closed book. In the 15 frames since 18:00Z **no order and no exit came from that**: P4-06 (live book, margin 0.75 and 0.93) 0 orders / 0 exits; P4-05 (if un-paused) 0 exits, and the entries it would make on a flat book are the same ones it made at the last open tick. **The 7c RBOB mid-vs-ref bias does not reach either bot**: P4-06 reads `ref`; P4-05 reads diesel `mid`, and diesel's closed book has mid-ref +0.015c. Proposal for the guard: `p4-holiday-gap-2026-12-25-proposal-p406-m1.diff` (one change, gate SHIP in a scratch copy).

## 1. Replay validation (`01_validate.txt`)
- Replay of P4-06 ticks 95..239 reproduces live memory exactly (`fn efn why last need wat want prt`, `cnt` gate/anchor/margin/bars/rbob/obs/prints) and the 4 buys + 2 sells; only the `ids` counter differs ([24,0] vs live [42,0]: snaps keep fewer markets). 0 mismatches. P4-05 replay memory equals live through tick 227 (paused from 228), tick 215 order replays to fair 0.7662 = logged fill. Bot hashes `f16fcf6e3f1e2d9f` / `e4b0ee744497bf19` equal the account hashes.
- Margin schedule 0.75 / 0.93 (12-22 11:10..12-23 17:20) / 0.75 is from trader notes (as in earlier harnesses); the "0.93" column forks at 12-24 00:00Z.

## 2. What the closed book looks like (`00_closed_book.txt`)
- Both perps closed from tape row 18:46:29Z (tick 226 is the first closed frame, bar slot 18:30 the first `open=0` bar). `ref_ts`, `next_open`, `next_close`, `halt_sources` are **None in all 239 frames**, so `ctx.perp_ref_age()` = None; the 01:27Z frame is 7 min after Engineering's commit.
- **RBOB**: ref 2.4257 flat since the close. At **00:00:38Z the closed book's bid fell 2.4166 -> 2.27** (ask 2.4336 unchanged): spread 1.70c -> 16.36c, mid 2.3518, **mid - ref = -7.39c**; it enters the bar store from slot 00:00 (first seen by a bot at tick 237, 00:26Z). **Diesel**: bid/ask 3.178/3.1791 unchanged, mid 3.17855, ref 3.1784, mid - ref +0.015c.
- Engine bar flags: all 61 closed RBOB bars (of 245 in the store) are `open=0, stale=0`; the newest open, non-stale bar is slot 12-24 18:00Z (age 7.5 h at tick 239).
- Reads in the two files: P4-05 `:216` (`ctx.perp(...)` truthiness only), `:218` bars **default field = mid**; P4-06 `:93` bars `field="ref"`, `:95` hourly candles (mid, only before the first engine bar), `:96-98` live `q.ref`, `:320` age guard. No line reads `q.open`, bar `open`/`stale`, `open_only`, `perp_ref_age`, `next_open`, `next_close` or `ref_ts`.

## 3. P4-06 per frame, live book (YES 118 >3.34 @0.56 + 14 >3.36 @0.19), `02_frames_p406.txt`
Field read: **ref** (bars `ref` + live `q.ref`); value used = ref/cs. "guard age" is `ctx.now - curve[0][-1]` (line 320); newest-open-bar age is what that guard should have measured.

| tick | Z | RBOB open | ref used | bar mid-ref (c) | guard age / newest-open-bar age (min) | D-25 anchor | W-28 cross | centre 0.75 | shift/need 0.75 (c) | gate 0.75 | centre 0.93 | shift/need 0.93 (c) | gate 0.93 |
|--|--|--|--|--|--|--|--|--|--|--|--|--|--|
| 225 | 18:17 | 1 | 2.4181 | -0.04 | 0 / 18 | 3.3464 | 3.3308 | 3.3386 | +0.79/0.87 | shift_small | 3.3543 | +2.35/1.65 | held |
| 226 | 18:48 | 0 | 2.4257 | -0.06 | 0 / 48 | 3.3467 | 3.3307 | 3.3389 | +0.82/0.86 | shift_small | 3.3545 | +2.38/1.64 | held |
| 227 | 19:18 | 0 | 2.4257 | -0.06 | 0 / 79 | 3.3476 | 3.3310 | 3.3397 | +0.87/0.85 | held | 3.3553 | +2.42/1.63 | held |
| 228 | 19:49 | 0 | 2.4257 | -0.06 | 0 / 110 | 3.3482 | 3.3316 | 3.3403 | +0.87/0.88 | shift_small | 3.3558 | +2.42/1.66 | held |
| 229 | 20:19 | 0 | 2.4257 | -0.06 | 0 / 140 | 3.3481 | 3.3319 | 3.3402 | +0.83/0.86 | shift_small | 3.3557 | +2.38/1.64 | held |
| 230 | 20:51 | 0 | 2.4257 | -0.06 | 0 / 171 | 3.3481 | 3.3330 | 3.3402 | +0.71/0.85 | shift_small | 3.3557 | +2.26/1.63 | held |
| 231 | 21:22 | 0 | 2.4257 | -0.06 | 0 / 202 | 3.3481 | 3.3334 | 3.3402 | +0.68/0.85 | shift_small | 3.3557 | +2.23/1.63 | held |
| 232 | 21:52 | 0 | 2.4257 | -0.06 | 0 / 233 | 3.3481 | 3.3335 | 3.3402 | +0.67/0.84 | shift_small | 3.3557 | +2.22/1.62 | held |
| 233 | 22:23 | 0 | 2.4257 | -0.06 | 0 / 263 | 3.3481 | 3.3334 | 3.3402 | +0.67/0.85 | shift_small | 3.3557 | +2.22/1.63 | held |
| 234 | 22:53 | 0 | 2.4257 | -0.06 | 0 / 293 | 3.3481 | 3.3334 | 3.3402 | +0.68/0.85 | shift_small | 3.3557 | +2.23/1.63 | held |
| 235 | 23:24 | 0 | 2.4257 | -0.06 | 0 / 324 | 3.3482 | 3.3337 | 3.3403 | +0.66/0.85 | shift_small | 3.3558 | +2.21/1.63 | held |
| 236 | 23:54 | 0 | 2.4257 | -0.06 | 0 / 355 | 3.3482 | 3.3349 | 3.3403 | +0.54/0.88 | shift_small | 3.3558 | +2.09/1.66 | held |
| 237 | 00:26 | 0 | 2.4257 | -7.39 | 0 / 386 | 3.3486 | 3.3365 | 3.3406 | +0.41/0.84 | shift_small | 3.3561 | +1.96/1.62 | held |
| 238 | 00:57 | 0 | 2.4257 | -7.39 | 0 / 417 | 3.3485 | 3.3363 | 3.3406 | +0.43/0.84 | shift_small | 3.3561 | +1.97/1.62 | held |
| 239 | 01:27 | 0 | 2.4257 | -7.39 | 0 / 448 | 3.3485 | 3.3371 | 3.3406 | +0.35/0.85 | shift_small | 3.3561 | +1.90/1.63 | held |

- Orders emitted: **0** at every frame, both margins; exits (`thesis flipped`): **0**. Gate counts at ticks 226..239: 0.75 `shift_small` x13 + `held` x1; 0.93 `held` x14. The perp quote is "closed" in 14 of them; nothing in the gate depends on that.
- **The guard never fires**: `wholesale_curve` appends `(ctx.now, q.ref)` whenever a ref is quoted (`:97-98`), so `curve[0][-1] == ctx.now`, age 0.0 min at every tick, while the newest open bar is 18 -> 448 min old (it passes 6 h at tick 237). The guard can fire only if the quote disappears for 6 h.
- Flat-book variants (what the closed input could have opened, `02_frames_p406.txt`): margin 0.75 one order (tick 227: 110 YES >3.33 @0.55 + 347 YES >3.34 @0.17); margin 0.93 an order at **every** frame including the open tick 225 and all 14 closed ones (27 buys in 14 closed frames). Same orders on open and closed ticks: they follow the D-25 anchor vs the W-28 ladder, not the perp.
- The W-28 ladder moved up: crossing 3.3307 (tick 226) -> 3.3371 (tick 239); the held >3.34 leg is bid/ask 0.35/0.36 at 01:27Z (0.13/0.15 at 17:47Z). That is the ladder, not RBOB: the centre moved only 3.3389 -> 3.3406.

## 4. Can P4-06 emit an order or exit from a stale/closed perp input? (`03_sensitivity_p406.txt`, `04_bias_dollars_p406.txt`)
**In code: yes. For the events it trades today: no.**
- The centre reads the wholesale curve only at `day - 6 d` (00:00Z) for each day from the anchor day+1 to the event day. **W-28 reads 12-20, 12-21, 12-22 (all real, before the 12-24 18:00Z last open slot): 0 of 3 lookups are on the closed stretch.** Engine replay of tick 239 with RBOB x0.90 / 0.95 / 1.05 / 1.10 from the close, with the closed bid 30c lower, with `open=1`, gives **the same centre 3.34060, same gate `shift_small`, no order, no exit** (identical to 5 decimals). So no change of the closed perp can create an order or exit on W-28.
- First event days that read the closed value: **day >= 12-31** (lookup 12-25 00:00Z). In the ledger frames the only listed events are D-25 (the anchor), W-28 and M-31 (monthly, ignored by P4-06), so nothing is exposed yet. When a D/W event with day >= 12-31 lists inside `max_days` 10 (e.g. W-04JAN), its centre depends on the forward-filled frozen ref: **+0.125c (12-31) .. +0.199c (01-04) of AAA centre per +1c of RBOB** at margin 0.75 (0.248 .. 0.328 at 0.93), against a W-28 `need` of about 0.85c. That forward-fill of the latest ref beyond `now` is also how the bot treats any open tick (lag 6 d, horizon up to 10 d), so closure matters only through how old the frozen ref is.
- **Mid-vs-ref bias (-7.39c on RBOB): effect on the W-28 centre = 0.000c, on the held 118 + 14 lots = $0.** The bot reads `ref` (bars `field="ref"`, live `q.ref`), and mid enters nowhere on the live path. Counterfactuals (not data): had the -7.39c entered the bar-mid lookups from the close on, W-28 still 0.000c (lookups pre-close), a W-04JAN-type event (day 01-04) -0.778c at 0.75; had it entered **all** W-28 lookups, centre -0.477c (0.75) / -0.891c (0.93), model fair of the held legs $52.72 -> $38.86 at 0.75 (-$13.86; the >3.36 leg has no bid so it carries no model value) and $60.22 -> $60.22 at 0.93 (fair is capped at rung mid + 0.15); no exit either way (shift +0.35 -> -0.13c vs need 0.85c at 0.75; +1.90 -> +1.01c vs 0.85c at 0.93). Those fairs are the bot's model, not P&L: the legs settle on the 12-28 print.
- A thesis-flip exit of the YES legs needs the W-28 lookups to be about **18.7c lower (0.75) or 36.2c lower (0.93)** at every lookup; they are 12-20..12-22 history.
- Closure cost if a stand-aside rule is added: the ledger has one closed block lived by P4-06 (this one, 7.2 h so far); the weekend before seating (12-19/20) predates both bots; 0 P4-06 or P4-05 fills happened on a closed frame (`07_history_closed_frames.txt`: last fills 12-23 13:41 and 12-24 13:11, all perp-open). The reopen is unpublished; Christmas Friday + weekend means the closure may run through the 12-28 04:59Z settlement.

## 5. P4-05 (PAUSED since tick 228 by the trader; replayed un-paused), `05_frames_p405.txt`, `06_sensitivity_p405.txt`
Field read: **bars `mid`** (`ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)`, default field), never ref. Live book = 13 YES >4.92 @0.44 on KXDIESELW-26DEC28.

| tick | Z | diesel open | bar mid (read) | mid-ref (c) | bar age (min) | D-25 anchor | W-28 cross | centre | gap (c) | usable | >4.92 fair/bid | order/exit |
|--|--|--|--|--|--|--|--|--|--|--|--|--|
| 225 | 18:17 | 1 | 3.17550 | +0.08 | 18 | 4.9673 | 4.9239 | 4.9506 | +2.66 | True | 0.848/0.56 | none |
| 226 | 18:48 | 0 | 3.17855 | +0.01 | 18 | 4.9673 | 4.9223 | 4.9506 | +2.84 | True | 0.849/0.49 | none |
| 227 | 19:18 | 0 | 3.17855 | +0.01 | 19 | 4.9673 | 4.9247 | 4.9506 | +2.58 | True | 0.848/0.60 | none |
| 228 | 19:49 | 0 | 3.17855 | +0.01 | 20 | 4.9687 | 4.9259 | 4.9516 | +2.56 | True | 0.856/0.62 | none |
| 229 | 20:19 | 0 | 3.17855 | +0.01 | 20 | 4.9694 | 4.9261 | 4.9520 | +2.60 | True | 0.860/0.62 | none |
| 230 | 20:51 | 0 | 3.17855 | +0.01 | 21 | 4.9691 | 4.9254 | 4.9517 | +2.63 | True | 0.857/0.61 | none |
| 231 | 21:22 | 0 | 3.17855 | +0.01 | 22 | 4.9684 | 4.9265 | 4.9512 | +2.47 | True | 0.853/0.64 | none |
| 232 | 21:52 | 0 | 3.17855 | +0.01 | 23 | 4.9676 | 4.9253 | 4.9504 | +2.52 | True | 0.847/0.63 | none |
| 233 | 22:23 | 0 | 3.17855 | +0.01 | 23 | 4.9676 | 4.9253 | 4.9504 | +2.51 | True | 0.847/0.63 | none |
| 234 | 22:53 | 0 | 3.17855 | +0.01 | 23 | 4.9680 | 4.9250 | 4.9506 | +2.56 | True | 0.849/0.61 | none |
| 235 | 23:24 | 0 | 3.17855 | +0.01 | 24 | none | 4.9257 | 4.9663 | +4.07 | True | 0.912/0.57 | none |
| 236 | 23:54 | 0 | 3.17855 | +0.01 | 25 | none | 4.9258 | 4.9663 | +4.05 | True | 0.911/0.63 | none |
| 237 | 00:26 | 0 | 3.17855 | +0.01 | 26 | none | 4.9258 | 4.9663 | +4.05 | True | 0.911/0.63 | none |
| 238 | 00:57 | 0 | 3.17855 | +0.01 | 27 | none | 4.9264 | 4.9662 | +3.98 | True | 0.911/0.65 | none |
| 239 | 01:27 | 0 | 3.17855 | +0.01 | 28 | none | 4.9258 | 4.9662 | +4.04 | True | 0.911/0.63 | none |

- Live book: **0 orders, 0 exits** in all 15 frames (exit rule `fair <= bid + 0.01`: held fair 0.85-0.91 vs bid 0.49-0.65, margin to exit -20c .. -35c). The D-25 anchor disappears at tick 235 (no crossing), so the walk restarts from the last print and the centre jumps +1.6c (4.9506 -> 4.9663), gap +2.5 -> +4.0c, still inside `max_gap` 5c: a ladder effect, not the perp.
- Flat book (if it held nothing and were un-paused): one order (524-638 YES >4.92 at 0.61-0.75, fair 0.85-0.91) in 13 of the 14 closed frames **and the same order at the open tick 225** (618 @0.63): the ladder opens it, the closure does not. In practice it is paused (`runner.py`: paused -> `cancel_buys; continue`), so ticks 228..239 ran no `on_tick`.
- Code: `:216` `if not ctx.perp(...)` is True for a closed quote; no `open`/stale/age test; the bar age (<= 28 min) can never exceed one 30-min slot because the engine writes flat bars through a closure. A closed book's **mid enters the EMA unfiltered**: diesel's own mid-ref is +0.015c (0 effect), but an RBOB-style closed-bid collapse on diesel (what-if, bid 14.7c lower from 12-25 00:00Z) would move the centre by **-0.237c** (gap +4.04 -> +3.80c); 30c lower -0.485c; 60c -0.971c. No order/exit flips at any of them.
- Hidden move of the diesel level at the close (what-if, bars+tape+quote): **0.117c of centre per 1%** (1% = 3.18c) at tick 239 (0.165c per 1% when the D-25 anchor was present, 12-24 note). First flips: live-book exit at -29%; flat-book entries blocked at +5% (gap > 5c); a -13.2% move leaves no pick. The RBOB gap does not touch P4-05 (it reads only KXDIESELFUTURE).

## 6. Proposal (not applied) and the lineage rule
`p4-holiday-gap-2026-12-25-proposal-p406-m1.diff` (full file as text `p4-holiday-gap-2026-12-25-p4_gas_ladder_drift_m1.py.txt`): in `on_tick` measure the freshness guard on the newest **open, non-stale** engine bar instead of the curve stamp (2 lines in the guard condition):
```
-        if curve[0] and ctx.now - curve[0][-1] <= p.max_bar_age_h * 3600.0:
+        fresh = ctx.perp_hist(WHOLESALE, res="bars", open_only=True)
+        if curve[0] and fresh and ctx.now - fresh[-1][0] <= p.max_bar_age_h * 3600.0:
```
The curve (every lookup) is unchanged. Replay of every frame 95..239 (`08_proposal_and_replay.txt`): live and flat book, margin schedule and 0.93 from 12-24: the only differing ticks are **237, 238, 239** (gate `shift_small`/`held`/`sized_ok` -> `no_bars`); orders 0 -> 0 on the live book; on the flat book 0.93 two orders per tick -> 0. Cost: while the perp has been closed more than 6 h (about 6.5 h after the last open slot) the whole bot, **including thesis-flip exits of held legs, stands aside until the reopen**; with Christmas plus the weekend that may be until after the 12-28 print, and the held legs have no perp-driven exit anyway (section 4). It also stands aside on an open perp frozen for 6 h (the engine's `stale` flag).
- **One-change mutant: yes.** One condition inside the EVOLVE-BLOCK, same file otherwise (0.997 similar). `scripts/admit.py --parent P4-06` takes a same-desk bot id (P4-06 has no roster parent; the declared parent is exempt: "lineage exemption ... exempt (the declared --parent)").
- **Gate (`09_gate_in_scratch.txt`, scratch copy of the repo; admit.py needs the candidate inside `strategies/<desk>/` and writes `research/gate/<stem>.json` unless `--quick`, so it was NOT run in the real repo; the real repo is unchanged):** `p4_gas_ladder_drift_m1.py --parent P4-06` full run = **SHIP** (3 synthetic worlds 0 errors, deterministic, 0.6 ms/tick, 7 episode replays 0 exceptions; warning "never traded in three synthetic worlds": the sim has no perps, so it proves plumbing only). Control without `--parent` = REWORK (near-duplicate 0.997). Optional P4-05 `p4_diesel_passthrough_m3.py --parent P4-05` (one clause `and ctx.perp("KXDIESELFUTURE").open` on `usable`, entries only; lineage exempts P4-05 and P4-04) = **SHIP**. Replay: live book no change; flat book removes the one order at 13 of 14 closed frames. Low value: P4-05 is paused and slated for retirement after 12-28.
- Whether to seat anything is the PM's call and moves lots only if P4-06 is retired; before the 12-28 print the proposed guard would add nothing (the held legs cannot be moved by the perp).

## Not shown / unverified
- Whether NYMEX RBOB/ULSD moved while the perps are shut (the frozen ref 2.4257 / 3.1784 may be right for a closed exchange or stale); the reopen time (`next_open`/`next_close`/`ref_ts` are None in all 239 frames, so `perp_ref_age` could not be tested; a guard based on it needs frames after `2042db86`).
- Why the RBOB closed bid dropped at 00:00:38Z (no cause in the ledger); whether it persists or recovers at the reopen.
- D-26 and W-04JAN listings (unrecorded; the 12-25 04:59Z D-25 close and anchor roll are not in the frames yet): P4-06's behaviour at those is replayed only by shock what-ifs.
- Live `ids` counter (42 live vs 24 replay, snaps filter), margin schedule from trader notes, pause tick 228 inferred from memory; shocks and bid drops are what-ifs, not data; no fills, P&L or edge were measured or claimed.
