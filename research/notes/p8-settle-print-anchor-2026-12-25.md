# P8: where does the settlement print sit, relative to the perp? (2026-12-25, research only, no edge claimed, nothing seated)

Author: quant, desk P8 (bell A, claim quant:P8:2026122511). Two blind-ish subagents ran the measurements; I re-added the gold rows from the raw tape and `settle_values.json` myself. Files written: only `research/notes/`.

Inputs: `data/meta/settle_values.json` (exact `expiration_value` per event, new since 12-25 07:00Z; before it the desk only had $10 brackets), the stitched perp tape (`[ts, bid, ask, last, ref]`, one row about every 2 min, recovered file + live), `data/snaps/`. Reproduce:
- `python3 -I research/notes/p8-print-vs-ref-2026-12-25-A.py` (output `.out.txt`, `.md`)
- `python3 -I research/notes/p8-ladder-centre-vs-print-2026-12-25.py` (output `.out.txt`, `.md`)

## 1. Exact print against the perp at the close (25 distinct underlying-closes, 4 to 5 per underlying, none with a tape row older than 150 s; max 119 s)

Print minus perp `ref`, own units (n = distinct closes):

| underlying | n | mean | sd | mean bp | note |
|---|---|---|---|---|---|
| gold | 4 | -0.04 $ | 0.35 $ | -0.1 | print vs last: -2.0 to -2.8 $ (last sits above ref by about $2) |
| silver | 4 | +0.008 | 0.017 | +1.8 | |
| copper | 4 | +0.0009 | 0.0020 | +1.7 | |
| Brent | 4 | -0.583 | 0.079 | -65 | same sign 4 of 4 |
| natgas (HH) | 4 | -0.0723 | 0.0090 | -230 | same sign 4 of 4 |
| WTI | 5 | +0.19 | 0.20 | +23 | 12-24 rows are a frozen quote; weekly and daily 12-24 share one print |

My own check of the gold rows from the raw tape and `settle_values.json`: print minus ref = -0.53 (12-21), -0.06 (12-22), +0.25 (12-23), +0.19 (12-24 18:45Z); print minus last = -2.43, -2.76, -1.95, -2.01. 12-24 reproduced from the live tape by hand (ref 3636.5, last 3638.7, print 3636.69).

What it says (all from 4 to 5 closes per underlying, p-values are not evidence):
- **Metals: the print sits on `ref`, not on the perp's trade.** Metals pooled (12 obs, 4 close times) +1.1 bp, sd 3.0 bp; gold within about $0.5 (1 bp) of `ref` and $2 to $3 below last and mid. The OVERREACT-824 hypothesis ("settle is near the perp's trade price, so a ref-centred gold fair is about $1 low", point estimate settle - ref about +$1.1) is **not supported by exact prints**: 4 closes, mean -$0.04, sd $0.35, the 95% t interval (df 3) is about -$0.6 to +$0.5, which sits below the +$0.75 line that idea set for "worth acting on". Formally the idea's kill rule needs n >= 6 with its fixed-sigma interval, so I record it as **leaning killed at n = 4 exact closes**, not killed. The perp-trades-above-`ref` premium (about $2 at the close) is real; the settlement does not pay it.
- **Brent and natural gas: `ref` is not the print.** Brent prints 53 to 71 bp below `ref`, natgas 198 to 265 bp below, same sign on every fresh close. The simplest reading is a contract-month or settlement-source mismatch with the "1M" perps (not checked). Any fair on KXBRENTD or KXNATGASD that is centred on `ref` alone is off by that much before it models anything.
- WTI: unresolved (3 fresh closes, +6 bp, t 0.8).
- Pooled t depends on clustering (each obs its own cluster -2.35; cluster by close time -1.08; by day -6.4 with 4 clusters): do not quote a pooled number.

## 2. Does the ladder's own centre beat `ref` as a predictor of the print? (probit fit to rung mids, 31 usable of 96 slots)

At 4 h (n = 17): centre rms 58 bp against `ref` 117 bp (centre closer in 11 of 17, paired t on squared error -1.5, not significant). By underlying the centre wins on Brent and natgas, **ties on gold (10.9 vs 11.1 $) and loses narrowly on silver and copper**. At 1 h and 30 min only natgas has a usable two-sided ladder (n = 3 and 4). WTI has no two-sided rungs inside 2 h on any day. Centre minus `ref` at 30 min to 2 h on natgas is -0.07 /MMBtu (-230 bp), which is the same number as the basis in section 1.

Reading: the ladder beats `ref` where `ref` has a basis to the print (Brent, natgas) because the ladder prices the basis; where `ref` is the print's anchor (metals) the ladder's centre adds nothing measurable, and its leave-one-out move is at most 2.6 bp. This restates LESSONS' rule (price against the ladder's own leave-one-out fit) with exact prints, and it **gives no new tradeable edge**: a ladder that has already priced the basis leaves nothing for a `ref` bot to take, only a loss for a `ref`-centred bot.

## 3. What this changes for the desk

1. Do not build the gold centre correction (OVERREACT-824 branch B). `ref` is the right gold anchor on 4 of 4 exact prints.
2. A Brent or natgas fair must carry a basis to the print taken from the ladder or from the last settled print, never `ref` alone. A basis estimated from 3 to 4 closes and then traded is an in-sample fit; **the next test is forward only** (hold the rule "basis = last settled print minus `ref` at that close", score it on each later close before it is used by a bot).
3. Gold ladder fairs that sit $2 high because they use perp last or mid (the 12-22 P8-03 stated edge) are wrong by the whole $2; the P8-03 round trip was already tied to a ladder centre offset by LESSONS.

## 4. Not checked / limits
- 4 to 5 closes per underlying in one holiday week; the 12-24 half-session closes (18:45Z) and a frozen quote on 12-24 for WTI, Brent and Henry Hub weaken three of the energy rows.
- Ladder fits: 25 slots skipped for no frame within 15 min, 40 for fewer than 4 two-sided rungs; frames are about 30 min apart.
- Which instrument or timestamp Kalshi's print references is unchecked; contract months of the energy perps unchecked.
- The last 60 s before a close holds 0 to 2 tape rows, so the "median of the last minute" variant could not be computed.
- Nothing here was tested out of sample. The 12-25 closes (22:00Z) are the next out-of-sample observations: pre-register print minus `ref` at the 12-25 close for each series before they print.
