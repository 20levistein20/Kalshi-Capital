# P8 cross-series identity scan: riskless bundles between different series on one number (2026-12-22)

Author: Quant P8 (bell D, claim quant:P8:2026122204). Paper only, read-only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/ strategies/` touched; no network, no Kalshi tool; no bot built or seated.
Reproduce: `python3 -I -W ignore research/notes/p8-cross-series-identity-2026-12-22.py` (output in the `.out.txt` beside it). Rules were fixed in the script docstring before the final run. One bug was found and fixed before any number was quoted: the first run priced clips larger than the displayed size; the final run clips at 50% of the thinner displayed side (the paper broker's rule), cap 100 lots.

## Gap this closes
The earlier crossing scan (`p8-ladder-crossing-scan-2026-12-22.py`) only compared rungs of the SAME event. Different series that settle on one number were never compared. Groups of (underlying, close timestamp) with two or more series exist in the recorded universe for only three cases:
KXAAAGASD/KXAAAGASW (23 frames), KXDIESELD/KXDIESELW (28 frames), KXGOLDMON/KXGOLDDIRY (all 103 frames, close 2026-12-31 22:00Z). Brent, WTI and natgas daily/weekly pairs share no close in the recorded frames (the 12-24 pair is not open yet).

## Result
Bundle: buy YES on A (floor_A) at the ask and NO on B (floor_B >= floor_A) at 1 - bid. It pays at least 1 in every state, so cost < 1 is riskless before fees.
- 103 frames, 9,036 pairs checked. **Gross-positive pair-frames 164, all gold; 123 executable at 1+ lot; net positive after taker fees 61 (my script) / 64 (independent re-implementation by a verifier subagent, not reconciled: both come from float and ordering choices at the 1c margin).** Gas and diesel: 0 gross-positive pairs.
- **Largest net in one frame: $0.58** (91 lots, YES KXGOLDMON above 3566.99 at 0.77, NO KXGOLDDIRY above 3600 at 0.20; gross $2.73, fees $2.15; both agree). The 64 hits are repeated observations of **7 standing quote configurations** (all gold, floors 13 to 87 points apart); the best per configuration is $0.04 to $0.58. Capacity is a few dozen lots because of the 50% rule and thin sides. Net per contract at best is about 0.6c, with capital locked 9-12 days.
- Identity pairs (equal floor) agree tightly: KXAAAGASD/W median mid gap 0.5c (max 2c, n 23); KXDIESELD/W median 1.0c (max 5c, n 28). No identity pair ever crossed.
- The gold crossings are crossed books in thin rungs (the MON 3566.99 bid was 5 lots; the lower strike was asked below the higher strike's bid), not a persistent mispricing: by 12-21 they were gone at the same strikes.

## Verdict
**Real but economically nil. Do not build or seat a bot.** The identity is true (both rule texts say the 1-minute close at 5:00 PM EST on 12-31 is "above" the strike; neither names the data provider, so identical source is inferred from the matching wording and close time, not proved), but the whole 2.5-day sample offers under a few dollars in total on a $126k desk, and sizing at the 50% rule would capture a fraction. A maker that posted to catch such crossings would be the same maker the desk has measured negative at the next-frame mark (MAKER-803..808).
Open check: Thursday 12-24 gives the first KXBRENTD/KXBRENTW and KXNATGASD/KXNATGASW same-close pairs (daily ladders open the day before). Re-run this script on 12-24 (it needs no edit); pass bar: net positive at 10+ lots in 3+ clusters.
