---
id: MAKER-824
title: P8-07 shut-perp guard (m5) - the fast-clock flat maker stops quoting a series whose perp has been shut over 4 h; a risk guard, NOT an edge claim
family: maker
desk: P8
mandate: P8
author: Quant P8, 2026-12-31 (bell C)
status: ready-to-seat
claimed_by: null
created: 2026-12-31
---

**Read this first.** Mutant `strategies/p8_flow/p8_fastclock_flat_maker_m5.py` of the seated P8-07 (m4, MAKER-822), ONE change, built on the PM's pre-declared plan (pods/P8/decisions.jsonl, 12-31 05:3xZ, item 3). No edge is claimed. Nothing is seated by this file: the PM decides, and m5 would replace P8-07, never sit beside it.

## Hypothesis
m4's gate treats a shut perp as the safest state, so on a holiday it quoted 85% of ticks (normal days 23-26%) on 4-tick-wide frozen books against an index 54 to 76 h old (`research/notes/p8-holiday-wti-2026-12-31.md`). A frozen reference is not information, and one reopen jump cannot be seen by a 2-minute signal before the quote is hit. m5 stays out of such a ladder. Whether holiday fills lose more than normal ones is NOT measured (1 holiday close day, 4 fills).

## The change (the only one)
Inside the EVOLVE-BLOCK: class constant `SHUT_MAX_H = 4.0` and, after `st = self.perp_state(...)`, if `st == "shut"` and `ctx.perp_ref_age(perp)` is None or above 4 h: reset the flat counter, skip the series. Everything else (PARAMS, THESIS, BANDS, kill line, rung selection, sizes) is byte-identical to m4.

## Evidence (all in-sample, ledger to 2026-12-31 05:47Z)
- Gate: `admit.py --parent P8-07` SHIP. Fake-ctx check `research/notes/code/p8-m5-guard-check-2026-12-31.py`: all cases pass (shut 1 h quotes as m4, shut 5 h none, no ref_ts none, open flat/moving identical to m4, exactly 4 h quotes).
- Orders that differ (`research/notes/p8-m5-order-differ-2026-12-31.md`): m5 skips 288 of m4's 822 new/changed orders = **35.0%** (lag 1: 35.4%), m5 places 0 that m4 does not (with `--prints volume`, 24 extra WTI orders because m4's fills used up ladder_cap room). All 288 on 12-27 (96.6% of that day's orders: KXWTI 122, KXNATGASD 116, KXBRENTD 50); 0% from 12-28. The share is a holiday-window figure and falls under 10% once m4 has about 2,900 orders without another shutdown.
- Replays (`research/notes/p8-m5-replays-2026-12-31.md`, `--mode fine`, volume and strict, lag 0 and 1, window 12-27 00:29Z to 12-31 05:47Z): m4 4 fills / 15 contracts, -4.53 (lag 1: 3 fills, -5.22), 1 close day, verdict "LOSES ... over 1 close day"; m5 0 fills, "no closed bet: nothing shown". m5's 0 only shows the guard removed what m4 did there; it says nothing about open-perp quoting. One close day: no t.

## Gaps found by review (NOT fixed here, one change only)
1. Silver's perp stayed `open=1` with a frozen `ref_ts` 30-76 h old on the holiday (136 replay frames); m5 does not see it (guard reads `open == 0`). Proposed m6: also skip when `ctx.perp_ref_age` > 4 h whatever `open` says (diff checked in a scratch copy, not run through backtest).
2. Brent stays open with a stale ref about 2 h after each daily reopen, past `near_reopen` (23:30Z).
3. The first 4 h of any shut perp are still quoted outside 20:00-23:30Z (holiday close 12-24 18:45Z).
4. A shut perp with no `ref_ts` counts as long-shut, so m5 never quotes in modes that lack it (snaps, history, candles).

## Variants tried
One (4.0 h), tried once, chosen from the PM's pre-declaration, no outcome read to choose it. No `--params` variants.

## Kill condition
Inherited from the parent verbatim (100 fills or 2027-01-14: bid-marked markout below +0.3c, lower bound below -1.0c, fewer than 30 fills, or the freeze reopen costs more than the half-spread). Fills taken while a perp is shut are excluded from the 30-fill count (PM item 2); under m5 there should be none.

## Risks
Fewer fills (fewer than 30 by 2027-01-14 is already in the kill line); the fill clock and Rookie period would restart on a swap; the 12-27 sample is the only one that shows the guard acting.
