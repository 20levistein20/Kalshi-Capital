# P4 12-28 scorer (desk P4, 2026-12-24) - how the next quant uses it

`score_1228.py` is a deterministic, **read-only** scorer for the AAA 2026-12-28 gas and diesel prints. Stdlib only, no network, writes nothing (stdout only), no look-ahead (it reads only the print you give it, the recorded numbers in the notes, `data/fills` and `data/snaps`). Run with `python3 -I` from any directory. It is **not** a trading tool and claims no edge.

## What it scores (all numbers are read from the files below; `--verify` greps every one in its source)
- (i) **Thresholds**: PASSTHROUGH-405 (S falsified iff x <= 3.380, supported iff x >= 3.405, S beats L iff x > 3.393; rockets r = ((x - p22)/6)/1.11c with p22 = 3.3525; ex-ante exclusions |S-L| < 1c, RBOB lag-window < 5c; sign-test floor), PASSTHROUGH-406 (EB supported iff x <= 3.320, falsified iff x >= 3.350, beats the ladder iff x < 3.328; exclusion |EB-L| < 2c; the 12-22 miss already counted), diesel (print <= 4.90 supports persistence once, > 4.95 falsifies once; `p4-aaa-history-momentum-2026-12-22.md`).
- (ii) **Predictors** vs the gas print, error = forecast - x in cents: S 3.4229, E (m 1.014 / 0.93 / 0.75: 3.3833 / 3.3579 / 3.3237), R 3.3424, L 3.3633, 405 rockets/full pass-through 3.4974, EB 3.2929, P4 prior 3.3176, EA 3.3878, SA 3.4079, RW 3.3403, P 3.295, plus the **ladder crossing at its last recorded frame before close** (W-28 and D-28, computed from `data/snaps`, with its age in minutes). A second table lists the 12-23 re-originated models from `p4-prints-1222-1223-scoring-2026-12-23.md` labelled **NEW, not pre-registered** (information only).
- (iii) **P4-06 P&L**: cash flows of its 12-28 fills (`data/fills/*.jsonl`, bot P4-06, read like `01_ledger_scenarios.py`) plus settlement value of the open legs (YES pays 1 iff print > strike; no settlement fee, as `engine/broker.py settle()`), at the print and over the grid 3.300..3.450 step 0.005.
- (iv) **Diesel W-28 check**: print vs registered ladder 4.8918, the last-frame ladder, RW from 12-21 (5.0225), and two rows marked DERIVED (7-day pace -18.91c from the momentum note; RW from the 12-23 print) - these two are not registered point forecasts.

## After the print posts (about 12-28 14:00Z)
1. `git pull` and `bash scripts/sync_data.sh` (the ladder frames and fills come from `data/`; without the sync it says "no usable frame").
2. Read the **finalized** result by exact ticker on the public connector (`get_market` only; `result` yes/no, status finalized): D-28 rungs around the print (`KXAAAGASD-26DEC28-3.xxxx`, `KXDIESELD-26DEC28-T4.xxx`). The print lies in (largest strike with yes, smallest strike with no]. Do not use any account tool.
3. Record it: append one row per fuel to `prints_1228.csv` (`gas,2026-12-28,LO,HI,,<source and fetch time>,<who>`), or put the rung results in a JSON `{ticker: "yes"/"no"}` and pass `--results-json FILE`, or pass `--gas-bin LO HI --final`. If you know the exact AAA figure add it in the `print` column / `--gas X --final`.
4. Run `python3 -I research/notes/p4-1228-scorer-2026-12-24/score_1228.py > research/notes/<your-dir>/score_1228.out.txt` and commit the output with your note. Check `--verify` still says ALL OK first (it flags drift in the notes or in P4-06's book).
5. Re-check the one-line labels: output says `FINAL` only for CSV/results-json/`--final` prints; anything else is `*** HYPOTHETICAL ... ***`.

## Conventions and the traps it flags
- **x is the bracket midpoint** (405: "Outcome x = the settled bracket midpoint"). A print exactly on a strike is in the bracket below (YES iff strictly greater). A 0.5c bracket (3.400, 3.405] has x = 3.4025, which is **not** >= 3.405: an exact print of 3.405 is "S supported" on the exact reading but **UNDECIDED** on the registered one. The script prints the registered verdict and flags `<-- BOUNDARY` when the exact print would differ. Follow the registered reading and say so.
- Ladder crossing = probit-linear 0.5 crossing of two-sided rung mids (reproduces 3.3633, 3.3736, 3.3617, 3.3338, 4.8918, 4.9197, 4.9233 and the D-22 / D-23 last frames 3.3524 / 3.3584 exactly). The desk note's diesel 4.9154 (12-23 17:16Z) is the **linear-in-probability** variant of the same frame (probit gives 4.9166); the script prints both for the live ladder.
- The last frame before close can be stale (12-23: 28 min); the output flags frames older than 10 min. Rungs with only one side quoted are dropped (repo convention).
- The diesel zone "<= 4.90" already contained the registered ladder (4.8918): "supports persistence" is the ladder's own zone, so read the error vs the ladder, not only the zone. 12-28 is also a **mixed** rockets/feathers test (RBOB fell on 12-23, entering at lag 5-7 on 12-28..12-30).
- P&L: if `data/fills` no longer match the 12-23 audit baseline (6 fills, realised 114.06) the script warns that the audit's scenario numbers no longer apply; after settlement `data/accounts/P4-06.json` changes and the account cross-check is skipped.

## What NOT to conclude
- **One Monday = one cluster (n = 1).** 12-28 is the first of at most four independent weekly events (Jan 4, 11, 18; 12-31 is the same path). The best possible sign test is 4/4 against 50%, **p = 0.0625 >= 0.05**; 5 events (Jan 25) give 0.031. The verdict cannot reach significance inside 30 days, so no outcome supports an edge, a seat, a sizing change or a P4-06 upsize.
- A falsified S or EB is "dropped / not rejected", not "the ladder is efficient"; a supported one is "survives one datum" (405: even > 3.405 would re-open S on one datum, not seat it).
- A P&L figure for P4-06 is a mark-to-settlement of one subject on one print; it says nothing about the model (the logged edges were the 0.15 fair cap, and the book flipped on a margin prior).
- Never copy a HYPOTHETICAL figure into `prints_1228.csv`, a note or the ledger.

## Dry-run check (2026-12-24, HYPOTHETICAL prints, not results; produced by running the script, not stored anywhere)
| print | x (bracket mid) | S (405 kill 1) | S beats L | EB (406) | P4-06 P&L |
|---|---|---|---|---|---|
| 3.334 | 3.3325 | falsified | no | undecided | +$45.32 |
| 3.358 | 3.3575 | falsified | no | falsified | +$163.32 |
| 3.363 | 3.3625 | falsified | no | falsified | +$177.32 |
| 3.380 | 3.3775 | falsified | no | falsified | +$177.32 |
| 3.393 | 3.3925 | undecided | no | falsified | +$177.32 |
| 3.405 | 3.4025 | undecided (exact print would say supported: BOUNDARY flag) | yes | falsified | +$177.32 |

The P&L is a step function: print <= 3.340 gives +$45.32 (the closed round trips are banked), 3.340 < print <= 3.360 gives +$163.32, print > 3.360 gives +$177.32. `--verify` reproduces all six scenarios of `p4-live-bot-audit-2026-12-23.md` section 1 (3.3338 -> 45.32, 3.3629 -> 177.32, 3.3433 -> 163.32, 3.3575 -> 163.32, 3.2954 -> 45.32, 3.3480 -> 163.32) and the baseline 6 fills / realised 114.06 / closed net 116.26, with no mismatch.

## Sources
`research/ideas/PASSTHROUGH-405.md`, `PASSTHROUGH-406.md`, `research/notes/p4-aaa-history-momentum-2026-12-22.md`, `p4-prints-1222-1223-scoring-2026-12-23.md` (+ its `ladder_zones.out.txt`, `score_prints.py` crossing), `p4-live-bot-audit-2026-12-23.md` (+ `01_ledger_scenarios.py`, `common.py`), `pods/P4/desk/2026-12-23.md`, `engine/broker.py` (settlement), `data/fills`, `data/snaps`, `data/cache/perp_candles.json` (RBOB window, 12-15 2.3276 -> 12-22 2.5074 = +17.98c).
