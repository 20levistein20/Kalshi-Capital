# P5: what the year-long history added to the path markets (2026-12-30, quant bell A)

Script `research/notes/code/p5_path_history_coverage_2026_12_30.py`, output `...out.txt` (read-only: `engine.panel` only; no Kalshi tool called; nothing under `data/` touched). Numbers are lines of that output and of `python3 scripts/calibration.py --history --series KXWTIMAX|KXWTIMIN` run at 20:11Z (outputs in the scratchpad, not filed: reproduce with those commands).

## Coverage (history filed 20:09Z: `todo` 27,047 candled markets still to do)
- Path series settled in the history: KXWTIMAX 7 events (was 4 on 12-28), KXWTIMIN 7 (4), KXAAAGASMAXM 3, KXAAAGASMINM 4 (the DEC31 one is live), KXNGASMIN 2 (one in 2025), KXWTIHIGHM 1 (live). KXHORMUZPEAK 22 events is not on this desk's list (Hormuz is P7's).
- **Quote frames exist for 12 of them** (WTI MAX and MIN: AUG31, SEP30, OCT30, NOV30; AAA MAX: SEP30, OCT30; AAA MIN: SEP30, OCT31, NOV30). The newly listed **KXWTIMAX-26JUL31 (45 rungs, 39 YES), KXWTIMIN-26JUL31 (16 rungs, 0 YES), the 2026-03..06 DEC31 rungs and the 2025 events have 0 two-sided frames**: the window fills newest first, so the earlier months are still to come. Nothing about them can be scored today.
- The perp archive starts 10-14, so a perp-priced model still has only OCT30 and NOV30 (WTI) to use, as on 12-28; a ladder-only test (quotes and outcomes) can use all 8 WTI months once they are filed.

## What the calibration scan says now (4 events per series; none of it evidence)
KXWTIMAX, 0 to 10c: NO net +1.10c a contract at 24-72 h (38 obs, 4 events), +1.13c at 72 h+, +1.07c at 6-24 h; YES at the same prices -6.6c, -6.6c, -5.4c. Every such cell is marked `insufficient !`: no event has lost on the NO side, so by the fund's rule it is `unproven`, and the Bonferroni count is m = 0 (needs 10 events). KXWTIMIN's 0-10c NO cells read +1.1c to +1.9c on 2 to 3 events. About 1c against a 5c spread and a loss of 90c on any hit: no bot.

## Decision
Nothing to seat. The one cell that reads positive is filed with its test fixed before the months that can lose it are read: `research/ideas/BARRIER-512.md` (hold-out = JUL31 MAX/MIN first). Re-run this script when `data/health.json` `stats.history.todo` is 0, then run the idea's cell only on events not in the discovery sample.
