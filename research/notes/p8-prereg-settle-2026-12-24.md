# P8 pre-registration, day 3: the 12-24 ladder settlements vs "the ladder centre, not the perp ref/cs, is the settlement level" (registered 2026-12-24 01:5xZ, research, read-only)

**Author:** developer subagent for the P8 quant shift (dispatch claim `quant:P8:2026122401`). A measurement protocol, not a trading claim. Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched. The script reads `data/snaps`, `data/meta/{settled,rules,perp_tape}.json` only, writes nothing, uses no network and no Kalshi tool.

**registered before any 12-24 ladder rung settled** (checked at registration: `data/meta/settled.json` holds 55 ids, 0 of them contain `26DEC24`, so 0 ladder ids of 26DEC24 on the six series; ledger tick 192 at 01:48:33Z).

## 1. Why this file exists

The 12-23 registered run (`p8-prereg-settle-2026-12-23.result.md`) gave natgas CONFIRMED (P0 off by 0.063 >= 0.04, P1 inside) and Brent, copper, gold, silver UNDECIDED (WTI not scored). Any further settlement day needs a fresh registration made **before** that day's outcomes exist. This is that registration, for event day **26DEC24**: Brent and natgas close 12-24 22:00Z, **gold, silver and copper close 12-24 18:45Z** (Christmas Eve early close, read from the snapshots), WTI 23:30Z.

## 2. What is frozen (and what changed)

`p8-prereg-settle-2026-12-24.py` is the 12-23 harness (`p8-prereg-settle-2026-12-23.py`, sha256 cd2c10c6...) with **no change to any rule, threshold, gate, window or cutoff** (`diff` of the two files: the only differing lines in the rules block are the `REGISTERED_ON`/`SEED`/`DAYS` tokens and two comments; nothing in the code that computes P0/P1/P2, brackets, decisions, Brier or the pooled thresholds differs). The only differences are: `REGISTERED_ON`, `SEED` (20261224), `DAYS` (adds 26DEC24), the event-day switch (`DAY` = 26DEC24; `--dry-run` stand-in = 26DEC23), the non-ladder date filter, a new `RESULT_1223` dict (the 12-23 verdicts, read from the result note: Brent UNDECIDED, copper UNDECIDED, natgas CONFIRMED), print/label strings (dates, close times, file names, self-hash note) and section 7, which now pools **four days** (12-21, 12-22, 12-23, 12-24) over 12 series-days. Pool rule unchanged: SUPPORTED needs C >= 3 and R = 0; REFUTED needs R >= 2 and R > C; else MIXED/UNDECIDED.

| Item | Value |
|---|---|
| Thresholds ("P0 misses by at least", $ of the underlying) | Brent 0.30, natgas 0.04, copper 0.003, WTI 0.08, gold 1.2, silver 0.04 (unchanged) |
| P0 / P1 / P2 | exactly as 12-22/12-23: P0 = last open tape row <= close; P1 = P0 + median of the last 8 offsets from open-ok frames in [12:00Z, 20:00Z) of the event day; P2 = ladder fit at the last frame in [close-3h, close-10min] (benchmark only) |
| Decision | CONFIRMED = P1 hits and P0 misses by >= threshold; REFUTED = P0 hits and P1 misses by >= threshold; else UNDECIDED |
| Harness sha256 | `48c8e592b1b909fd640ab8fd6979b7a22c3bd72f1955aeb864a6f6fabed4e648` (the script prints its own hash; a different hash means it was edited after registration) |

**Known consequence of the frozen window (not a rule change).** Events leave the snapshots at their close (checked on 12-23: the last frame listing each event is 6-8 min before its close). For gold, silver and copper on 12-24 the close (18:45Z) is before the fixed 20:00Z cutoff, so their 8 P1 offsets will be the last 8 open-ok frames in [12:00Z, 18:45Z), i.e. fresher (up to minutes before close) than on 12-22/12-23 (about 2 h before close). Nothing is read after the close, so there is no look-ahead, but those three series are not strictly like-for-like with earlier days; copper is the only basis series affected.

## 3. State of the repo at registration (printed by the script, `p8-prereg-settle-2026-12-24.notyet.out.txt`)

Ledger tick 192 at 01:48:33Z. `settled.json` holds 55 ids, none containing `26DEC24`. **Ladder ids of 26DEC24 settled: 0 of 86 listed** (Brent 11 rungs, copper 9, gold 18, natgas 16, silver 15, WTI 17). Normal mode exits 2 with "NOT YET SETTLED". `--dry-run` (event day 12-23) also exits 2 NOT YET SETTLED on the plain ledger, because the ledger holds no 12-23 ladder rung (the 12-23 result used connector-fetched boundary rungs): `...dry-run.out.txt`. Run from an overlay root whose `settled.json` = ledger + the 29 rungs of `p8-prereg-settle-2026-12-23.connector-rungs.json` (the same procedure as the 12-23 result), the dry-run reproduces the 12-23 verdicts exactly (Brent UNDECIDED, gold UNDECIDED, silver UNDECIDED, copper UNDECIDED, natgas CONFIRMED, WTI not settled; every P0/P1/P2 row identical to `p8-prereg-settle-2026-12-23.run-1223.out.txt`): `...dry-run.overlay.out.txt`. Its pooled line double-counts 12-23 by design and is code-path only.

## 4. How the next shift runs it (procedure, fixed now)

1. After 23:40Z on 12-24: `bash scripts/sync_data.sh && python3 -I research/notes/p8-prereg-settle-2026-12-24.py`.
2. If `settled.json` holds only part of the rungs (as on 12-22/12-23), fetch **only** the rungs adjacent to the boundary with the public `get_market` (the `result` field), one subagent per series, bisecting from the ledger's highest YES rung upward until the first NO; record every call in a `...connector-rungs.json` and run the **unmodified** harness from an overlay root whose `settled.json` = ledger + those rungs. Never touch `data/`. Print the harness sha256 and compare it to section 2.
3. Write `p8-prereg-settle-2026-12-24.result.md` with the verdict table and the four-day pooled count. No p-values (four clusters at most per series).

## 5. What would change a decision

- Brent CONFIRMED (P1 inside, P0 off by >= 0.30) or natgas CONFIRMED (P0 off by >= 0.04, P1 inside): a second confirming day on a basis series. A basis-aware fair (P8-04 repair) is still a fair, not an edge; it only answers *which anchor* a P8 bot may use. Edge needs the ladder to misprice relative to that anchor, which is what OVERREACT-806/808/809 test.
- Any REFUTED on Brent/natgas/copper: the basis is not stable day to day; P8 bots must keep the ladder fit as anchor (P8-04 stays retired/paused), and the 12-23 WTI basis-vs-ref gap note (trader, request 3) closes as noise.
- All UNDECIDED again: the claim stays unproven after three days; stop spending quant shifts on settlement-day registrations until a day with a wide ladder move produces separation.
