# P4: AAA ladder centres across expiries, one frame (2026-12-26 13:42Z) — measurement, no edge claimed

Paper only, read-only. Script `p4-ladder-term-structure-2026-12-26.py`, output `.out.txt` (`python3 -I`, deterministic). A blind subagent recomputed all six centres from the same frame without reading the script: identical to 4 decimals, and the same dominance arithmetic (the check on my own number, not a second data source).

| event | close (UTC) | rungs used | ladder centre $/gal |
|---|---|---|---|
| KXAAAGASD-26DEC27 | 12-27 04:59 | 15 | 3.3422 |
| KXAAAGASW-26DEC28 | 12-28 04:59 | 24 | 3.3395 |
| KXAAAGASM-26DEC31 | 12-31 04:59 | 11 | 3.3268 |
| KXDIESELD-26DEC27 | 12-27 04:59 | 20 | 4.9293 |
| KXDIESELW-26DEC28 | 12-28 04:59 | 21 | 4.9087 |
| KXDIESELMON-26DEC31 | 12-31 04:59 | 4 | 4.8517 (coarse: 4 rungs, 10c apart) |

Last exact print (12-25): gas 3.3492, diesel 4.9726. The curve is internally consistent: gas implies about -0.4 to -0.7c a day (D-27 against 12-25: -0.7c in two days; D-27 to M-31: -0.4c a day), diesel about -1.5 to -2c a day, which is the recent trend (diesel -1.55c a day over the last four prints). No term-structure kink to trade. W-28 3.34 is quoted 0.46/0.77 on a 0.01-lot bid and D-27 3.34 and 3.345 show 0.5 lots, so those rungs were skipped as unquoted; the centres do not depend on them.

**Dominance check (path contract against terminal contract).** KXAAAGASM-26DEC31 3.30 YES (print > 3.30) plus KXAAAGASMINM-26DEC31 3.30 YES (December minimum below 3.30) pays at least $1 unless a print lands exactly on 3.300 with no lower print all month (both legs NO). Asks 0.87 + 0.12 = 0.99, 38 lots shown on the MINM leg, fees 1.58c a contract: **net -0.58c a contract before the tie risk**. No arbitrage; this is the same family as the 11 path-dominance rows in `p4-same-print-duplicates-2026-12-23.md`.

**Forward scoring set (registered now, from this frame):** score the six centres against the 12-27 and 12-28 prints (known 12-27 and 12-28 morning ET) and the 12-31 print. It adds three points to the ladder-centre RMSE already measured (gas 0.16-0.41c, diesel 0.17-0.63c); expect the ladder to win again. It is not a seat.

**Housekeeping:** `pods/P4/decisions.jsonl` held three stray merge-marker lines (`<<<<<<<`, `=======`, `>>>>>>>`) around the two PASSTHROUGH-416 rows, which broke JSON parsing of the file and which `validate.py --strict` does not catch; removed, both rows kept, every line now parses. Engineering note: the validator should parse the jsonl files under `pods/`.

**Why no bot.** Every cell tried on the desk (PASSTHROUGH-401 to 416, 48+80 history cells, favourites, rung premium, state CD, path tails, term structure now) is a measured null or unproven, and the ladder centre beats every forecast the desk could write. Building a seat without a named counterparty would repeat the P7-01 pattern (LESSONS batch 9).
