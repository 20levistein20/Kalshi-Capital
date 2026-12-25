---
id: SPREADMR-220
title: Brent-WTI and gas/crude daily-print mean reversion on 4 months of history (REJECTED: decision cell untestable, no cell's lower bound positive; phi 0.87 and 0.94)
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-25 bell D)
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
Kalshi's pre-fund history (daily WTI/Brent/gas settlement prints from 2026-08-24) gives a far longer sample than 30 days of hourly candles. Daily deviations of Brent-WTI (or gas/crude) from a 20-day mean might revert by more than the 48 bp taker wall within 1-5 trading days.

## Result
Pre-registered grid (3 k x 3 h), literal rule: k=2,h=3 has 2 signals in 2 week clusters (Fridays are missing from KXBRENTD/KXNATGASD so the 5-calendar-day gap rule drops most h=3 and all h=5 pairs). No cell has a positive lower bound. Brent-WTI AR(1) phi 0.873 (half-life 5.1 days), gas/crude phi 0.944 (12.1). Roll test: no step on roll days. See research/notes/p2-daily-print-spread-2026-12-25.md.

## Wrong if / next
Re-open only with a new pre-registration using trading-day horizons that bridge weekends via the weekly series, and an intraday-aligned spread; not before the 12-30..01-02 roll window adds data.
