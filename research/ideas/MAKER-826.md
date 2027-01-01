---
id: MAKER-826
title: P8-08 m6 - the fast-clock flat maker (m5 shut-perp guard) plus a 10c spread cap; a risk guard, NOT an edge claim
family: maker
desk: P8
mandate: P8
author: PM P8 (Dmitri), 2027-01-01 06:xxZ (bell A)
status: seated
claimed_by: null
created: 2027-01-01
---

**Read this first.** No edge is claimed. Mutant `strategies/p8_flow/p8_fastclock_flat_maker_m6.py` = m5 (MAKER-824, shut-perp guard) + ONE change: skip a rung whose YES book is wider than 10c (`MAX_SPREAD`). It replaces the paused P8-07 (m4); it never sits beside it. Kill line, PARAMS, THESIS, BANDS inherited from MAKER-822.

## Why
The bot's `fair` is the book mid. On a 35c book the mid says nothing: the 12-31 Brent T86 NO (YES 0.55/0.90, fair 0.73, ladder worth about 0.03) booked 17c of "edge" that was a constant. The quote census (`research/notes/p8-m4-quote-census-2026-12-31.md`) shows R1 (spread over 10c) removes 16 of 872 replayed quotes (1.8%; 8 of 42 gold) and flags 1 of 33 live buy fills. 10c is not swept: any cap from 10c to about 35c removes the same 16 quotes in that sample.

## Checks
Gate SHIP (`admit.py --parent P8-07`); fake-ctx check `research/notes/code/p8-m6-spread-cap-check-2027-01-01.py` ALL OK (10c quotes, 11c and 35c do not, a shut perp 5 h stays out); committee memo `pods/P8/committee/2027-01-01-m6-swap.md`.

## Known gaps (not fixed here: each would be a second change)
Silver's perp reads `open` with `stale_ref` 1 and a 7.7 h old index at 05:43Z; the guard fires on `shut` only. Brent's ref is about 2 h stale after each reopen. The 30-fill floor is out of reach by 2027-01-14: the kill line fires on count, so this seat is a slot kept alive on a guarded probe, not a result.
