# P8 pre-registered 12-22 settlement test: RESULT (2026-12-23 15:20-16:02Z, quant, bell D)

Harness `p8-prereg-settle-2026-12-22.py` run unmodified (sha256 d02cc3f4... matches the registered value). `data/meta/settled.json` held only 16 rungs of the six ladder events (Brent 12 YES, copper 3, WTI 1, gold/silver/natgas 0), so the brackets were lower-only or missing. Rungs around each boundary were fetched with the public `get_market` by six subagents (one per series; every call listed in their reports, none failed except 429/404 probes) and written to `p8-prereg-settle-2026-12-22.connector-rungs.json`. The harness was then run from an overlay root whose `settled.json` = the ledger's plus those rungs (rest of `data/` symlinked; the harness file is a byte copy, hash printed in the output). Output: `p8-prereg-settle-2026-12-22.run-1222.out.txt`. Rules, thresholds and decisions were not touched.
**Caveat:** I did not re-fetch any rung myself; the six reports are consistent (monotone, no NO below a YES), and 0 strike mismatches against snapshot floors, but they are subagent fetches, unverified by a second reader.

## Brackets (settle in (lo, hi]) and levels
| series | bracket | P0 ref/cs | P1 ref/cs+median 8 offsets | P2 ladder fit (benchmark) | verdict |
|---|---|---|---|---|---|
| Brent (basis) | (91.5, 92] | 92.160 MISS +0.160 | 91.550 HIT | 91.030 MISS -0.470 (161 min old) | UNDECIDED (P0 miss 0.16 < 0.30) |
| natgas (basis) | (3.160, 3.165] | 3.239 MISS +0.074 | 3.1555 MISS -0.0045 | 3.1774 MISS +0.012 (38 min old) | UNDECIDED (both miss) |
| copper (basis) | (5.46, 5.48] | 5.4807 MISS +0.0007 | 5.4756 HIT | n/a | UNDECIDED (miss 0.0007 < 0.003) |
| WTI (null) | (83.99, 84.49] | 84.240 HIT | 84.267 HIT | n/a | UNDECIDED |
| gold (null) | (3590, 3600] | 3599.5 HIT | 3599.8 HIT | 3596.4 HIT | UNDECIDED |
| silver (null) | (41.5, 41.75] | 41.582 HIT | 41.586 HIT | n/a | UNDECIDED |

All six UNDECIDED under the fixed rule; 12-22 alone C 0 / R 0 / U 3 on the basis series; two-day pooled MIXED/UNDECIDED (audit row: C1 R0 U4 X1; re-score row: C0 R0 U5 X1). Per the pre-declared table nothing is built or dropped on this claim.

## What the numbers say (descriptive, no p-values; one day per series)
- Basis series direction held on all three: the raw ref/cs sat above the bracket (Brent +0.16, natgas +0.074, copper +0.0007) and the offset-corrected P1 was closer in every case (Brent inside, natgas 0.45c under the bracket vs 7.4c over, copper inside). Natgas is the large one: ref/cs overstated the settle by about 7.4-7.9c, the trailing offset (-0.0835) removed all but 0.45c. This repeats the six-day natgas table; it is still a single settlement day for this registration.
- The thresholds (fixed in advance) were set at about half the audited offset, so Brent's 0.16 and copper's 0.0007 misses are too small to count. Null series (WTI, gold, silver): both levels inside the bracket, consistent with a ~0 basis, and not informative (brackets 0.5, 10, 0.25 wide).
- No tradeable edge is claimed. A basis-corrected fair is a fair, not an edge: the ladder's own price already embeds it (P2 for natgas, 38 min out, was 1.2c high; for Brent 161 min out it was 0.47 low, i.e. stale). Brier tables in the output are descriptive only.

## EIA crude (KXEIACRUDEW-26DEC23) print, 12-23 15:30Z
Frames: `p8-eia-print-frames-2026-12-23.jsonl` (51 raw lines; some small responses were retyped by the subagent, so treat as nearly raw). The ladder CLOSED at 15:29:00Z, one minute before the 15:30 print, so there is no post-print reprice on this ladder to measure; the pre-registered "lag after the print" idea cannot be answered with an EIA-rung ladder (note for OVERREACT-814: use KXWTI/KXBRENTD daily rungs). Settled: 417-423 YES, 424-428 NO, i.e. headline in (423, 424]; a secondary source (TokenPost, not EIA) says 423.3M. Last pre-close prices: T423 0.57, T422 0.98, T424 0.27, T425 0.21: the ladder sat close to the outcome, with the older fit centre (422.0) 1.3M low. WTI perp mid +0.0023 (about +$0.23 if the 0.01 scale holds) 9 min after the print; Brent daily 88.00 rung mid 0.53 -> 0.50 -> 0.60 across 15:21/15:31/15:40. Too sparse (429s) to read as a lag.
