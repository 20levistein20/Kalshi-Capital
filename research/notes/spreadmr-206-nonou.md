# SPREADMR-206: non-OU relative value on the perp universe (Kalman hedge, rolling-cointegration regime filter, one-day trend)

Date 2026-12-22. Script `research/notes/spreadmr-206-nonou.py` (run `python3 -I research/notes/spreadmr-206-nonou.py`, about 2 min, reads the archived input), raw output `spreadmr-206-nonou.out.txt`, pre-registration `spreadmr-206-prereg.txt` (written 12:34-12:35 UTC before any strategy outcome was computed; its sha256 is printed in the output header). Input archived verbatim in `spreadmr-206-input-20261222.json.gz` because the candle cache keeps only 30 days. Nothing under `data/` was written.

## Verdict
**Null on all three pre-registered non-OU methods.** No cell of 111 primary cells meets the pre-registered bar (P1 at least 10 trades and 8 episodes, P2 episode-cluster lower bound above 0 after costs, P3 positive in both halves, P4 family-wise p at most 0.10). The idea is filed `rejected` with a re-test date. Only about 18 trading days are evaluable, so this is "unproven and underpowered", not "proven absent".

| pooled over 36 pairs (L = 1) | trades | day-clusters | gross | cost | net | 95% cluster CI | LB5 | family p |
|---|---|---|---|---|---|---|---|---|
| M1 Kalman dynamic hedge, z >= 2 | 65 | 12 | +45.2 | 27.9 | **+17.4** | [-14.7, +36.8] | -8.8 | 0.31 |
| M2 rolling cointegration filter (t <= -2.5), z >= 2 | 55 | 15 | +22.3 | 27.6 | **-5.4** | [-28.5, +19.3] | -24.6 | 1.00 |
| M3 one-day trend continuation | 398 | 17 | -38.4 | 27.8 | **-66.2** | [-96.3, -36.3] | -90.8 | 1.00 |

bps of gross notional per round trip (x(1+beta), about x2, for bps of one leg). Costs: 12 bps taker per fill, entry and exit, so 24 bps per unit of gross, plus the weighted full tape spread (1.1 to 8.2 bps per perp); the wall is 25.4 to 31.2 per gross, 51 to 62 per leg, the same wall CRACK-205 and SPREADMR-205 used. The paper broker is taker-only on perps, so maker is not available.

## What was tested (N)
- Universe: nine perps (gold, silver, platinum, palladium, copper, aluminium, WTI, Brent, HH) = 36 pairs on one weekday master grid of 470 hourly rows (11-23 .. 12-22 00:00), plus RBOB/DIESEL (#37, 173 rows, 0 or 1 trade per method, descriptive only). Cracks were not re-run.
- 3 methods x {primary, one alternative parameter, fill lag 0} x 37 pairs = 333 cells, plus 9 pooled cells: **N = 342** for Bonferroni and the Deflated Sharpe. The max-T family is the 111 primary cells (36 pairs x 3 + 3 pooled). Add 72 ordered-pair lead-lag tests (D1) and 7 post-hoc looks (section 8): about 420 looks in all.
- Walk-forward: the Kalman state and every rolling fit use rows up to the decision row only; first decision row 96 (Fri 11-27 10:00); the evaluation window is 18 trading days. Fill lag 1 hour (the decision is known at the bar close, the fill is the next bar's close); lag 0 is a sensitivity. Friday flat rules as SPREADMR-205.
- Inference: bootstrap over episode clusters (new episode when entry is more than 24 h after the previous exit; pooled cells cluster by entry day), family-wise p from a common-sign wild bootstrap of the nine perps' row returns (200 draws, same pipeline on every draw).

## Results in more detail
1. **Per-pair cells are tiny.** 45 of 111 primary cells have n >= 5; 20 of 108 pair cells have a positive mean net but fewer than 10 trades/8 episodes (unpowered, cannot pass by pre-registration). The largest t is M1 silver/aluminium (n 5, 3 episodes, mean +92, LB5 +83, t 2.31); against the null maximum (95th percentile 3.19) its family-wise p is 0.204, Bonferroni x111 is 1.0, DSR probability 0.000 (SR0 0.995 at N = 342, T = 18 days).
2. **The best cells are one set of events, not independent evidence.** The audit lists (section 7b) show silver/aluminium, platinum/aluminium and palladium/aluminium entering on the same hours (Mon 11-30 02:00, Thu 12-03 04:00 and 13:00, Wed 12-09 23:00): silver or copper jumped 100 to 260 bps in an hour while the thin aluminium perp (median 8.2 bps spread, hourly volume median 415 contracts) did not move. That is about five distinct events in 18 days. Gross is recomputed from raw closes by a second code path and agrees to 0.00 bps.
3. **Continuation (M3) is rejected, in the wrong direction for a trend bot.** Pooled gross -38.4 bps per trade, two-sided p 0.020 against the null (0.06 after the three pooled cells). That says daily ratio moves retrace, not that the retracement pays: flipping the sign (post-hoc, section 8) gives gross +38.4, cost 27.8, **net +10.6, 95% CI [-19.0, +39.9]**, 8 of 17 days positive, day-mean se 16 bps, energy-energy pairs -79. The independent variance-ratio check does not confirm it: mean VR(23 rows) 0.932, sign-flip null p 0.42 (and that null is too generous). No claim.
4. **Hourly lead-lag (D1) is null**: largest |corr| 0.131 (aluminium leading Brent, negative), family-wise p 0.49; the conditional gross of every top pair is below the 26-32 bps single-leg wall and its CI contains 0.
5. **Cost sensitivity**: at the tape p90 spread M1 pooled is +16.0; with fill lag 0 (not reachable in practice) +24.1 with LB5 -0.5; fast Kalman +12.8 (n 28, LB5 -1.3). No variant crosses zero at the lower bound.
6. **Funding is not in any P&L.** The engine charges the premium of mid over ref at 00/08/16 ET with a 1 bp deadband; Kalshi's own help page says metals fund once a day at 10:00 ET with a 0.002% hard deadband and energy at 2:30 pm ET (page opened; the engine's 3-per-day schedule is the crypto schedule). Section 7 prints the engine-rule cost for the best M3 cells: 13 to 22 bps per trade on HH pairs (the HH -37 bps premium is the BASISMR-304 artefact), about 0 on metals. Not applied elsewhere.

## Power (state plainly)
- Per-trade net sd 77 bps (M1 pooled), 82 (M2), 133 (M3); 12 to 17 day-clusters. Minimum detectable effect at 12 clusters, one-sided 5%, 80% power: **55 bps net**, more than twice any plausible edge. The test could not have seen +20.
- To see +20 bps net with 80% power on M1 pooled needs about 92 day-clusters at 0.67 clusters per trading day: **about 137 trading days, 2027-07-01**; to see +30 bps about 41 clusters, **2027-03-17**. Frozen-parameter forward test: `python3 -I research/notes/spreadmr-206-nonou.py --fresh-from 2026-12-22T00:00` (reads live data). **The 30-day candle cache will start dropping the fresh window about 2027-01-21**, so the candle file must be archived at least weekly from now on (a plain dated copy of `data/cache/perp_candles.json` into `research/notes/`; I did not touch `data/`).

## Limits and artefacts (be candid)
- 18 evaluation days, about 4 weekends, one month, one regime (Thanksgiving week, a crude/metals shock on 12-10 and 12-11). Pair cells are not independent: every pair shares the same nine return series, so 36 pairs are far fewer than 36 independent tests.
- Bad prints removed by the pre-registered rule: Brent 11-24 22:00 (-31 MAD-sigma, reversed within two hours) and copper 11-23 15:00 (9.2 MAD-sigma, reversed); weekends are dropped from every grid and hour 23 UTC is absent for crude, so no weekend gap or closed-book bar enters a signal. Candle closes are last-trade prints; the fill uses the close plus half the median tape spread, not the book at the instant, and the tape covers only 24 hours (12-21 12:23 to 12-22 12:22), so spreads for other days are an assumption.
- The Kalman z has sd 0.76 and |z| >= 2 on 1.7% of rows (Gaussian 4.6%): the pre-registered z_in = 2 is an empirically strict bar, which is why M1 fires 67 times in 36 pairs. M2's filter passes 30% of rows.
- The max-T null (sign flips) removes autocorrelation and volatility clustering; p-values are indicative. The Deflated Sharpe uses 18 daily observations and is shown for completeness; it cannot be passed at that length. I implemented the DSR formula from the Bailey and Lopez de Prado definition; the SSRN page opened gives only the abstract, so the exact formula is not verified against the paper.
- Disclosure: before pre-registering I had read the SPREADMR-205 / CRACK-205 / RATIOMR-603 results, including the 36-pair Engle-Granger table. The 36 pairs were all run regardless; the orientation rule and the parameters were fixed from principle before outcomes, not tuned.

## Sources opened
- Kalshi help, "How funding works" https://help.kalshi.com/en/articles/15357613-how-funding-works (funding times by category, deadbands, 2% cap, longs pay when the rate is positive).
- SSRN, Bailey and Lopez de Prado, The Deflated Sharpe Ratio https://papers.ssrn.com/abstract=2460551 (abstract only: corrects for number of trials and non-normality).
