---
id: SPREADMR-226
title: Passive maker at the touch on the energy perps, measured on 78k real recorded prints - REJECTED, net -3.8 bp round trip (lo80 -6.5), 0 of 5 tickers positive
family: spreadmr
desk: P2
mandate: P2
author: "Quant P2 (bell C 2026-12-29)"
status: rejected
claimed_by: null
created: 2026-12-29
---

## Hypothesis
A post-only maker quoting the touch on Brent, WTI, RBOB, diesel and HH gas perps earns the half spread plus a small favourable drift, enough to clear the 5 bp maker fee, alone or as the entry leg of a Brent-WTI or crack reversion.

## Mechanism (why the edge would exist and who is on the other side)
None confirmed. Takers cross a 2.5-7 bp spread; the maker keeps it unless informed flow follows. Measured: gross markout +6 bp at 15 min (capture 4.7, drift +1.5), a round trip pays 10 bp of fees, so the payer is the maker's own fee line, not a counterparty.

## Markets and data
KXBRENTFUTURE, KXWTIFUTURE, KXRBOBFUTURE, KXDIESELFUTURE, KXHHGASFUTURE: `panel.perp_prints` (78,194 prints, 12-27 23:00Z to 12-29 13:46Z) against the 2-minute tape archive. Prereg `research/notes/p2-maker-markout-real-prints-2026-12-29.prereg.txt`; note `research/notes/p2-maker-markout-real-prints-2026-12-29.md`; script and output in `research/notes/code/`.

## Expected edge net of fees and spread, and capacity
Primary cell (pooled, 15 min, round trip, 5 bp each way): mean -3.81 bp, SE 2.07, lo80 -6.46, 39 hour clusters, 3 UTC days, 0/5 tickers positive, halves +1.13 / -8.74, notional-weighted -9.95. Upper bound: no queue position modelled. Blind replication matches.

## Kill condition (pre-declared)
Stays rejected. Re-run the script unchanged once the recorder holds 8 UTC trading days of energy prints (about 2027-01-05); re-open only if the pooled 15-minute round-trip lo80 > 0 with both halves positive and >= 3 tickers positive.

## Risks and failure modes
Two-minute tape is flat 43-69% of rows (pre-mid lag); reopen-hour stale quotes (trimmed run unchanged); fills assumed with no queue; first and last UTC days partial; a quote-update-aware maker (cancelling on adverse moves) is not modelled.
