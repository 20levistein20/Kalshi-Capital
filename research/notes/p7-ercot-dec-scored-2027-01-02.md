# P7 ERCOT December 2026: the frozen calls scored against the venue's settlement (2027-01-02, Quant, bell C)

Paper only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/` edited. Scorer: `research/notes/code/p7_scorekit_ercot_dec.py` (unchanged, `python3 -I`), output `p7-ercot-dec-scored-2027-01-02.out.txt`. Frozen inputs: Houston `p7-ercot-dec-mtd-freeze-2026-12-27.md` (sha-checked by the kit: unchanged), North and West `p7-ercot-nw-freeze-2026-12-30.frozen.json` (restored from git after a re-run of the freeze script rewrote it on 01-02; the committed 12-30 file is the one scored; the re-run copy was not used).

## Settlement prints (`settle_values.json`) against the recorder
| hub | venue print | recorder mean (2,968 of 2,976) | recorder - print |
|---|---|---|---|
| Houston KXERCOTHOUM-01DEC26 | 24.48 | 24.4966 | +0.0166 |
| North KXERCOTNORTHM-01DEC26 | 20.26 | 20.2613 | +0.0013 |
| West KXERCOTWESTM-01DEC26 | 19.56 | 19.5653 | +0.0053 |
November ran the other way (recorder 0.03 low at all three hubs), so the gap has no stable sign; the kit cannot say why (8 intervals missing, first-published vs revised prices). No strike was within 0.2 of a print, so no rung depended on it.

## Score of the frozen point calls (rungs the venue listed and settled)
| hub | calls scored | hits | misses | rungs not scored |
|---|---|---|---|---|
| Houston | T20 YES; T30 T35 T40 T50 T65 T100 NO (7) | 7 | 0 | T25 NO CALL (settled NO; the 12-31 state note leaned NO); T10 T15 T45 T60 never listed |
| North | T10 T15 YES; T25 T30 T35 T45 T60 T100 NO (8) | 8 | 0 | T20 NO CALL (settled YES; the 12-31 state note leaned YES); T40 T50 T65 not listed |
| West | T15 YES; T25 T30 T40 T60 T100 NO (6) | 6 | 0 | T20 NO CALL (not listed); T10 T35 T45 T50 T65 not listed |
21 of 21 hits, 0 misses. The three NO CALL rungs are reported as not scored; their post-freeze leans are observations, not calls. Houston's expected final mean 22-25 was inside (24.48). Frozen probabilities (T30 1%, T35 0.5%, T40 0.3%): Brier 0.0000, log loss 0.0101, against the last two-sided mid 0.0019 / 0.0427 and the last trade 0.0044 / 0.0656 (3 rungs, n_eff 1).

## What this is worth
- **n_eff is 1 (maybe 1.5).** The three hubs correlate 0.70-0.90 and every call was "decided at the recorded extreme" from day 30 on, so 21 hits are one month-end with the outcome nearly fixed when the calls were written. It is a calibration record of a rule (need = (K*2976 - sum)/missing against the windows of filed intervals), not an edge.
- **No money was on the table:** the decided rungs traded at 0.94-0.99 (Houston T20 ask none, bid 0.94; NO on T30 to T100 paid 1 to 3c on books that were one-sided or 24 h old; West had no YES bid on any rung). Paying the fee on a 1-3c payoff is a loss, so the rule is a correct map and a non-trade.
- INVENTORY-717 is not killed by reading 1 (all hit) and cannot be tested by reading 2 (the 12-month hub history is not in the ledger: `power_spp.json` starts 2026-10-18). The next month-end ladders (January, if listed) are the second observation; it would need 20 to be a board row, so this stays a scored freeze, no seat, no board file.
