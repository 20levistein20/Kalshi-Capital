# P8 out-of-sample replication of the two ladder nulls — 2026-12-22 (research, read-only)

Author: researcher, desk P8. Every number below is printed in `research/notes/p8-null-replication-2026-12-22.out.txt`, produced by `research/notes/p8-null-replication-2026-12-22.py` (stdlib wrapper) running the two earlier scripts **unchanged**. Nothing in `data/` was edited, no network, no Kalshi tool was called, no order placed. Nothing committed.

## 1. Verdict
**(A) Passive quotes one tick inside the touch (markout): NOT TESTABLE on the new frames. The old null is neither replicated nor contradicted.** The ledger gained only **4 new frames** (03:26Z to 04:57Z on 2026-12-22) and they hold **0 fills, 0 clusters** (182 quote-sides posted, all in the >12h bucket; the recorder listed only 20 prints on the six daily series across the 3 intervals). That is below the desk's 30-cluster pass bar, so I report counts only and make no significance claim. The original result stands as it was: 208 fills, 125 clusters, 9 ladder-events, pooled M_mid -2.88c (raw 95% CI -4.48 to -1.49), M_bid -4.05c (-5.61 to -2.70); >12h -0.54c, 3-12h -3.09c, <3h -11.59c. Re-running A unchanged on the whole ledger (105 frames) returns exactly those numbers, because the new frames add no fills.

**(B) 'greater'-pair crossings: CONSISTENT with the null, counts only (below the bar).** On the 9 frames after B's original last frame (00:21Z): **12 crossings, 0 net positive after fees**. Whole ledger (105 frames): 75 crossings, 0 net positive (original: 63 crossings over 96 frames, 0 net positive). 10 of the 12 new crossings are locked (hi bid exactly equals lo ask, gross 0, net = -fees); 2 are strictly crossed (NATGASD, 2c gross) but show 0.01 contracts at the top of book each and are net negative (-1.45c and -1.14c per contract). Best net per contract in the new rows: -1.03c. 12 crossings come from 3 events, so this is a tiny sample, not a confirmation.

Nothing new appeared in either test. The new sample is also not independent of the old: the new frames are the same six 22-Dec ladder events that were already in the old frames (see section 3), and no new settled day was added.

## 2. What was run, and what was and was not changed
- Scripts: `p8-ladder-flow-markout-2026-12-22.py` (A) and `p8-ladder-crossing-scan-2026-12-22.py` (B). Copied to `/tmp/p8repl/`, sha256 identical to the repo copies (printed in the .out.txt header). **Not edited.** Run with `python3 -I`, cwd = a sub-ledger directory.
- Neither script has a frame-range constant or an end bound: each reads every `data/snaps/*/*.json.gz` (A also every episode `steps.jsonl.gz`) under its cwd. So **no code was changed and no range was extended**. Frame bounds are applied by the wrapper by building sub-ledgers (symlinked snapshot files plus rewritten step lines for the frames in range, all other `data/` entries symlinked) under `/tmp/p8repl/sub/`.
- The ledger was frozen first: `cp -a data /tmp/p8repl/ledger_full/data` (105 frames, **last frame used 2026-12-22 04:57:19Z**, ts 1797915439.4410512). The live `data/` still had 105 frames when I finished, so the copy is current. Input sha256 (snaps + steps + settled.json + series table) `66ae0968...9b3`.
- Bounds, from the notes themselves: A original last frame **2026-12-22 02:55Z** (101 frames; stated in A's out.txt and md; the brief said about 03:55Z, which is the second new frame, not the original end). B's out.txt does not state its end. I identified it as **2026-12-22 00:21Z (96 frames)** because the script on frames up to that file reproduces B's committed out.txt byte for byte (the 'greater' count 33544 and the 63 crossings match). "Old" = frames up to the bound, "new" = frames strictly after. The interval from the last old frame to the first new frame (1837 s for A) is in neither sample.
- Fidelity checks, printed in the .out.txt: **A on the old frames is byte-identical to the committed A out.txt; B on the old frames is byte-identical to the committed B out.txt.** So the current `settled.json` and everything else read from `data/` do not change the old results.
- Determinism: the wrapper was run twice on the frozen ledger, output byte-identical (sha256 `bf273745...e639e`).
- Side effects of subsetting that do not touch the verdicts: A's flat/moving regime threshold (2/3-quantile of perp moves) is recomputed on the frames it is given, so the new-only run uses a different threshold; those regime splits are descriptive and empty here anyway.

## 3. New-sample sizes and data checks
| | old | new |
|---|---|---|
| A frames (bound 02:55Z) | 101 | **4** (03:26, 03:56, 04:26, 04:57Z), 3 intervals, gaps 1788 to 1839 s |
| A quote-sides posted / fills / clusters | 9,180 / 208 / 125 | 182 / **0 / 0** |
| B frames (bound 00:21Z) | 96 | **9** (00:52Z to 04:57Z), gaps 1788 to 1854 s |
| B crossings / net positive | 63 / 0 | **12 / 0** |

- **New ladder-events (settled days): 0.** `data/meta/settled.json` still holds 17 rungs (14 in the six series), all from the 21-Dec ladders; the 22-Dec ladders close at 22:00Z (WTI 23:30Z) and are not settled yet. The 7 six-series events that appear in the new frames are the six 22-Dec daily ladders plus `KXWTI-26DEC2318`; **none was first seen in the new frames**. All new quote-sides are >12h from close, so the new frames cannot speak to the 3-12h and <3h buckets, where the old loss was concentrated.
- Why no fills: it is a quiet stretch (about 22:30 to 00:00 US Eastern). Prints on the six series in the 3 windows: gold 7, WTI 1, Brent 12, silver/copper/gas 0, against a mean of 47 six-series prints per step in the old sample (9 of 101 old steps had none). This is thin flow, not a recorder fault: prints are present in every new step (all-series 48 to 234 per step in the last 14 steps).
- **No new data problems.** No frame gap above 2,700 s in the new frames (the one gap in the ledger, 2,797 s ending 2026-12-21 01:03Z, was already in the original runs; A skips that interval); every frame `ok`; no six-series absent from any new frame; no stale rows; all rows `active`; all six perps present and open in all 4 new frames (in the old sample the WTI/Brent/copper/gas perps were open in 53 to 55 of 101); frame, market and perp-row key sets identical between old and new (no schema change); episode steps and snap frames align one to one (105 and 105, timestamps equal).
- Notes of care: (1) the new A sample is below the 30-cluster bar by construction (0 clusters); (2) B's crossings include non-daily ladders (KXSILVERMON 8, KXNATGASD 3, KXHORMUZWEEKLY 1 in the new rows); B scans every commodities event, not only the six daily ladders; (3) the B script prints only the first 40 crossing rows, so the strict/locked split is computed for the new sample (12 of 12 printed) but not for the 63-row and 75-row runs.

## 4. What this means, and what to do
INFERENCE: the replication did not test the A null at all; it added 4 quiet overnight frames. A real out-of-sample test of A needs the 22-Dec ladders to pass through their 3-12h and <3h windows (after about 10:00Z today) and settle (22:00Z), then a re-run with the same wrapper and a start bound at 04:57:19Z (the last frame used here). Until then the P8 position on A is unchanged: one-tick-inside passive quotes on the six daily ladders earned negative markout in the only sample that has fills. For B the null holds in the 12 new crossings, but locked quotes (gross 0) are the bulk of what the scan finds, so the test has little power to find an arbitrage even if one existed in the strictly-crossed few.

## 5. Files
- `research/notes/p8-null-replication-2026-12-22.py` (wrapper, stdlib only, bounds documented in its docstring)
- `research/notes/p8-null-replication-2026-12-22.out.txt` (header, data checks, fidelity checks, key numbers, then the verbatim output of the unchanged scripts for A_new, B_new, A_full, B_full)
- Working files, not for the repo: `/tmp/p8repl/` (script copies, frozen ledger, sub-ledgers, run1/run2 outputs)
