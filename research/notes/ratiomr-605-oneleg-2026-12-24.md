# RATIOMR-606 note (2026-12-24): one-leg expression of a ratio view - null

Idea file: `research/ideas/RATIOMR-606.md` (status rejected). Scripts, run from the repo root with `python3 -I`:
- `ratiomr_605_oneleg.py` -> `ratiomr_605_oneleg.out.txt`: pre-declared walk-forward (240 open-hour z, |z| >= 2, one-hour fill lag, 6/12/18 h holds) of 6 one-leg expressions, 3 two-leg pairs and 6 own-price placebos on aluminium/copper, Brent/WTI, platinum/palladium; walls 26.5-31.5 bps one-leg vs 55.0-58.3 two-leg; 2-4 independent signal days per pair; 18 one-leg cells, best (platinum alone, h = 12) +135.8 bps gross, p 0.07, Bonferroni 0.54.
- `ratiomr_605_attrib.py` -> `.out.txt`: in-sample reversion shares (copper 0.86, Brent 1.02, palladium 0.80) and zero-lag predicted one-leg gross at |z| = 2 over 12 h (63, 103, 92 bps), which clear 1.5x the one-leg wall; the walk-forward realises -34.5, -149.4, -247.0 on 4, 2, 4 days.
- `ratiomr_605_603update.py` -> `.out.txt`: RATIOMR-603's Al/Cu AR(1) on the 603 window (b -0.0556, t -3.37), on the 48 fresh consecutive steps since 12-22 00:00Z (b -0.0342, t -0.67, half-life 19.9 h) and on all 30 days (t -2.18, half-life 24.6 h).
- `ratiomr_605_candles_2026-12-24.json.gz`: frozen copy of the six perps' hourly candles (the candle file keeps 30 days).
Conclusion: the one cost-cut lever left (drop the hedge) halves the wall but the ratio signal adds nothing over the leg's own stretch, and confirming a +40 bps net needs 28-261 episodes against about 5 per month.
