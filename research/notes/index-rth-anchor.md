# Index sibling anchors in US cash hours: neither direction beats the book (P3, 2026-12-09)

Follow-up to research/notes/index-sibling-identity.md, which had only overnight data. Two P3 researchers pulled live
Kalshi public books (get_event_odds / get_market / get_market_orderbook) in the first ~15 min of RTH on 2026-12-09
(S&P 14:28–14:45Z, 5 RTH rounds; NDX 14:28–14:42Z, 3 RTH rounds). Every quote is transcribed in
`pods/P3/research/index_rth_spx.py` and `pods/P3/research/index_rth_ndx.py` (no network; the PM re-ran both).
A 15-minute, one-day snapshot right after the open: not evidence about midday or the run into the close.

## Findings
- **Rungs tighten sharply in RTH.** KXINXU: a ~150–300-lot quoter shows 1–2c rungs within roughly ±60 pt of the
  money, with a 100k-lot 5c ladder behind it on every rung. KXNASDAQ100U: 5c wide at ~100k lots both sides
  (vs ~20c overnight). CRYPTOVOL-004's premise ("30–50c spreads, a tight quote would be the only one") is an
  off-hours fact only, exactly when quotes get picked off by futures.
- **Forward anchor (bracket = T_lo − T_hi).** S&P, n=30: median band 4.0c vs bracket spread 3.5c; anchor tighter
  8, tied 4, wider 18. When both rungs sat in the 1–2c window (n=15) the band was 2c vs 3c (tighter 8/15) — about
  1c of help. NDX, n=28: band 10c vs bracket 3c, tighter 0/28 (bracket touch often <10 lots; at the 100k level the
  bracket is 5c, still tighter than 10c). Bracket mid − sibling mid: S&P median 0.5c (max 2c), NDX 0.0c (−2..+2.5c).
- **Reverse anchor (T(>K) = Σ brackets above K, incl. tail).** S&P n=32: fewer-leg band median 26.5c (intersection
  20c) vs rung spread 2c; tighter 0/32. NDX n=31: 31c vs 5c; tighter 0/31. 9–17 legs, many one-sided tails, so
  spreads add up. **The CRYPTOVOL-004 "reverse identity" lead is falsified.**
- **Locks:** 0 forward and 0 reverse gross > 0 in any round on either index.
- **Flow (volume_fp deltas):** S&P brackets ~148 contracts in 15 min, 147 in one B7237 print at 0.15 vs sibling
  band 0.10–0.14 (side unknown); S&P rungs ~370. NDX brackets ~15, rungs ~126 in 11 min. `volume_24h_fp` lags
  `volume_fp`.
- **Rules (verbatim, live)** confirm both partitions are exact: S&P 30 markets "below 6850", 25-pt brackets
  6850–7549.9999, "above 7549.9999"; NDX "below 25000", 100-pt brackets 25000–27799.99, "above 27799.9900"; all
  close 21:00Z with the shared "modified the Source Agency and Underlying" note.

## Decision
No index bot and no CRYPTOVOL-005. In RTH, the forward anchor is at best a ~1c fair-value check on S&P inside the
rung quoter's window, and is worse than the book on NDX; the reverse anchor is 10× worse than the rungs. A maker would
be joining tight, professionally made books with no informational edge. The only path left for CRYPTOVOL-004 is an
external index/futures feed (its original prerequisite), and even then the RTH books are 1–5c wide, not 30–50c.

## Not verified
Anything after ~14:45Z or on other days; taker sides; whether the 1–2c S&P quoter persists into the close; fee
rounding to the centicent (immaterial here).
