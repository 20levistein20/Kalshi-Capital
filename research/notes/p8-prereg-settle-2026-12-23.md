# P8 pre-registration, day 2: the 12-23 ladder settlements vs "the ladder centre, not the perp ref/cs, is the settlement level" (registered 2026-12-23 21:3xZ, research, read-only)

**Author:** quant, desk P8 (bell B, claim `quant:P8:2026122321`). A measurement protocol, not a trading claim. Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched. The script reads `data/snaps`, `data/meta/{settled,rules,perp_tape}.json` only, writes nothing, uses no network and no Kalshi tool.

## 1. Why this file exists

The 12-22 registered run (`p8-prereg-settle-2026-12-22.result.md`) came back UNDECIDED on all six series: the basis claim (Brent about -0.6, natgas about -0.09, others about 0) was directionally right on all three basis series but every miss was under its pre-declared threshold or both predictors missed. One settlement day per series is one cluster, so the claim stays at "not contradicted". The 12-22 notes said any further settlement day needs a fresh registration made **before** that day's outcomes exist. This is that registration, for event day **26DEC23** (Brent, gold, silver, copper, natgas close 12-23 22:00Z; WTI 23:30Z).

## 2. What is frozen (and what changed)

`p8-prereg-settle-2026-12-23.py` is the 12-22 harness (`p8-prereg-settle-2026-12-22.py`, sha256 d02cc3f4...) with **no change to any rule, threshold, gate, window or cutoff**. I diffed lines 48-100 of the old file against the new rule block: the only differences are `REGISTERED_ON`, `SEED` (20261223), `DAYS` (adds 26DEC23), a new `RESULT_1222` dict (the 12-22 verdicts, read from the result note: Brent, copper, natgas all UNDECIDED), and the day tokens and print strings. Section 7 now pools **three days** (12-21 audit row, 12-22 registered-run row, 12-23 this run) instead of re-scoring 12-21. Pool rule unchanged: SUPPORTED needs C >= 3 and R = 0; REFUTED needs R >= 2 and R > C; else MIXED/UNDECIDED. Per the 12-22 table nothing is built or dropped on this claim unless a day is CONFIRMED/REFUTED by the fixed rule.

| Item | Value |
|---|---|
| Thresholds ("P0 misses by at least", $ of the underlying) | Brent 0.30, natgas 0.04, copper 0.003, WTI 0.08, gold 1.2, silver 0.04 (unchanged) |
| P0 / P1 / P2 | exactly as 12-22: P0 = last open tape row <= close; P1 = P0 + median of the last 8 offsets from open-ok frames in [12:00Z, 20:00Z) of the event day; P2 = ladder fit at the last frame in [close-3h, close-10min] (benchmark only) |
| Decision | CONFIRMED = P1 hits and P0 misses by >= threshold; REFUTED = P0 hits and P1 misses by >= threshold; else UNDECIDED |
| Harness sha256 | `cd2c10c650eca9ec7196b5b696cb7a58105554c1e975c1c0fe6fe3497aad3d0b` (the script prints its own hash; a different hash means it was edited after registration) |

## 3. State of the repo at registration (printed by the script, `p8-prereg-settle-2026-12-23.notyet.out.txt`)

Ledger tick 184 at 21:21:36Z. `settled.json` holds 55 ids; the only ids dated 26DEC23 are `KXDIESELD` (non-ladder, not scored). **Ladder ids of 26DEC23 settled: 0 of 145 listed** (Brent 15 rungs, copper 16, gold 21, natgas 58, silver 19, WTI 16). Events close 22:00Z (WTI 23:30Z); the registered file and this note are committed before the Brent close. Normal mode exits 2 with "NOT YET SETTLED"; `--dry-run` (event day 12-22, plumbing only, not evidence) completes (`...dry-run.out.txt`).

## 4. How the next shift runs it (procedure, fixed now)

1. After 23:40Z on 12-23: `bash scripts/sync_data.sh && python3 -I research/notes/p8-prereg-settle-2026-12-23.py`.
2. If `settled.json` holds only part of the rungs (as on 12-22: lower-only brackets), fetch **only** the rungs adjacent to the boundary with the public `get_market` (the `result` field), one subagent per series, bisecting from the ledger's highest YES rung upward until the first NO; record every call in a `...connector-rungs.json` as on 12-22 and run the **unmodified** harness from an overlay root whose `settled.json` = ledger + those rungs. Never touch `data/`. Print the harness sha256 and compare it to section 2.
3. Write `p8-prereg-settle-2026-12-23.result.md` with the verdict table and the three-day pooled count. No p-values (three clusters at most per series).

## 5. What would change a decision

- Brent CONFIRMED (P1 inside, P0 off by >= 0.30) or natgas CONFIRMED (P0 off by >= 0.04, P1 inside): a second confirming day on a basis series. A basis-aware fair (P8-04 repair) is still a fair, not an edge; it only answers *which anchor* a P8 bot may use. Edge needs the ladder to misprice relative to that anchor, which is what OVERREACT-806/808/809 test.
- Any REFUTED on Brent/natgas/copper: the basis is not stable day to day; P8 bots must keep the ladder fit as anchor (P8-04 stays retired/paused), and the 12-23 WTI basis-vs-ref gap note (trader, request 3) closes as noise.
- All UNDECIDED again: the claim stays unproven after three days; stop spending quant shifts on settlement-day registrations until a day with a wide ladder move produces separation.
