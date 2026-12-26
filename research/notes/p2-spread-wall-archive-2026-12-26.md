# P2: Brent-WTI reversion on the full archive, and why more days will not flip the 12-25 verdict (2026-12-26, quant bell C)

Verdict: **measured null, no bot** (idea SPREADMR-223, rejected). Harness: `p2_spread_wall_harness_2026_12_26.py`, output `p2_spread_wall_harness_2026_12_26.out.txt` (deterministic, `python3 -I`, repo root).

- Same pre-registered signal, drops and 9-cell grid as 12-25, now on `panel.perp_candles` (632 joint bars, 11-16..12-24). Decision cell k=2,h=8 is identical to 12-25: n=22, 4 day clusters, mean 15.0 bp, SE 7.2 (with G/(G-1)), lo80 5.9. The extra days cannot help it: the 168-bar warm-up eats 11-16..11-26 and k=2 signals exist only on 12-09, 12-10, 12-14, 12-15.
- Power: a cluster bootstrap of those 4 days gives P(lo80 >= 30 bp) = 0.000 at 8, 12 and 20 clusters. The rule fails because the mean is about 15 bp, not because the sample is short. The 01-09 re-test promised on 12-25 is withdrawn as a calendar item.
- Broader cells: k=1,h=8 14.1 bp on 18 clusters, both halves positive (13.6 / 14.3), lo80 8.3; h=24 cells 21-32 bp on 7-15 clusters, lo80 12.6-21.1 after cleaning. Best gross is below the 34 bp maker-in/taker-out wall and about at the 20 bp maker-both-ways wall before the measured -1.6 to -11 bp maker markout. Gross reversion exists; none of it is capturable.
- Blind replication (spec only, own code) matches the grid and bootstrap; 12 alternative readings of the gap margin and spike rule leave (2,8) at 15.0 and best lo80 at 17.5-24.7. Audit: no look-ahead; fixed the bad Brent print (11-24 22:00Z) in the rolling window (clean-window grid added: k=2,h=8 becomes n=37, 7 clusters, mean 15.9, lo80 9.1) and the SE correction.
- Reopen only on a >= 30 bp (2,8) mean or on recorded maker prints with markout >= 0.
