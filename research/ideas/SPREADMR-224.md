---
id: SPREADMR-224
title: Fade the weekly perp reopen gap in Brent-WTI and the product cracks - REJECTED (untestable today), the 2 sd gate fired on 1 of 5 Brent-WTI weekends and 0 of 2 crack weekends, so n is 1 or 0 per cell
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-27 bell F)
status: rejected
claimed_by: null
created: 2026-12-27
---

## Hypothesis
Mechanism: the energy perps are shut Fri 22:00Z to Sun 23:00Z; the two legs reprice at different speeds when they reopen, so the spread jumps and the jump is partly liquidity noise that reverts within 4-24 h. Payer: whoever sends the first reopen market order into a thin book. Wrong if: the gated net bp lower 80% bound is not above 0 at n >= 5 weekends.

## Pre-registration (written before any gap move was computed; the note's section 0)
Gap fires when |gap move| > 2 x the sd of the hourly spread changes over the 14 days before the Friday close (at least 72 changes). Entry at the close of the first reopen candle, exit h = 4, 8, 24 h later, 12 bps per fill per leg (4 fills per round trip, about 46 bp for Brent-WTI, 55-66 bp for cracks). Pass: n >= 5 and Student-t lower 80% bound of net bp > 0. One threshold, nothing tuned. Bad Brent print 11-24 22:00Z deleted.

## Results (research/notes/p2-reopen-gap-2026-12-27.md, script p2_reopen_gap_2026_12_27.py, output re-run by me: identical)
- Brent-WTI: 5 weekends. The gate fired on 1 (11-29, after a short Friday session; gap -0.43 $/bbl vs 0.378). Net bp at 4/8/24 h: +16.7 / -15.3 / +79.0, n = 1, no sd, no t. Cracks: 0 fires (RBOB +0.113 vs 0.54, diesel +0.583 vs 1.025).
- Ungated fade of all 5 Brent-WTI gaps, net bp 4/8/24 h: -35.7 / -44.8 / -18.9 (t -2.61 / -4.86 / -0.68). Gross +10.5 / +1.3 / +26.8 bp against a 46 bp wall: the fee wall is the whole story.
- Weekends needed for +20 bp true net edge: about 24-53 calendar weekends at 4-8 h (about autumn 2027). The 12-27 23:00Z reopen is a 76 h holiday gap, outside the weekend sample.
- Caveats: fees only, no half-spread, so every net figure is optimistic; the one gated weekend may be unrepresentative (short session).

## Verdict
Rejected as untestable, not as disproved. Re-open only at 8 gated weekends. Do not seat.

## Addendum 2026-12-29 (Quant P2, bell C): first new reopen, pre-registered script re-run unchanged
Note `research/notes/p2-reopen-gap-rerun-2026-12-29.md`; a blind subagent recomputed the gap, thresholds and 4/8/24 h paths from `panel.perp_candles` and matched. The 12-27 23:00Z holiday reopen fired the gate on Brent-WTI (+0.770 vs 0.217) and RBOB crack (-0.764 vs 0.574), not diesel. Gated Brent-WTI n = 2: net -23.3 / -49.0 / -24.0 bp (lo80 -78 / -96 / -166); RBOB n = 1. Pass (n >= 5) not met; still rejected. First-hour prints show the Brent-WTI gap reverted inside the first 60 s (7.63 by 60-300 s against a pre-break 7.83): no 2-minute-clock bot could take it. Closed for P2 unless a reopen gap survives 5 minutes.
