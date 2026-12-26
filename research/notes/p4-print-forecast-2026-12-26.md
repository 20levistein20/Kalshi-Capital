# PASSTHROUGH-414: next daily AAA gas print vs the ladder (P4)

Target: print(D)-print(D-1) in cents, information at 13:00Z on D-1. **Verdict: null.** The one model that could be scored (AR on past changes) is far worse than the day-ahead ladder; RBOB could not be tested.

**Data.** 126 contiguous prints (08-22 to 12-25), n=120 usable days, 60 training, 60 out-of-sample (OOS, 10-27 to 12-25). The RBOB candle file has **238 hourly candles from 12-10 (14 days, not 69)**. Only 4 days have all five RBOB windows, so models (b) RBOB and (c) AR+RBOB were **not scored OOS** (rule: at least 30 days). Descriptive RBOB correlations: r=+0.26 (1d, n=13) to +0.10 (10d, n=4); none significant. The 406 fixture (unverified provenance) was only a cross-check: 65 of 66 shared dates match.

**Models (all):** (a) AR on the last 1-5 changes, order by BIC on training rows (always 1); (b), (c) unscored. Sun/Mon dummies: in-sample diagnostic only.

**Amendments after the first run** (in the docstring): the ladder baseline treats a missing bid as 0 and a missing ask as 1, and uses the nearest frame to 13:00Z. Winter ladders open at 14:00Z, so 49 of 72 "13Z" frames are up to 1h later. The strict rule leaves 6 OOS days, same direction.

| OOS vs ladder at | n | RMSE AR | ladder | zero | R² AR vs zero | sign AR / ladder |
|---|---|---|---|---|---|---|
| 13Z | 54 | 1.03c | 0.41c | 2.05c | +0.75 | 0.91 / 0.96 (base 0.91) |
| close-1h | 60 | 1.04c | 0.16c | 1.97c | +0.72 | 0.86 / 0.98 |

AR beats zero-change (p<0.001). It loses to the ladder: paired squared-error t=+5.7 at 13Z (AR better on 9/54 days) and t=+6.6 at close-1h (4/60); R² vs ladder -5.4 and -39.7. AR skill is only downtrend persistence (lag-1 ACF 0.73).

**Day of week.** Raw weekday means do not differ (ANOVA p=0.43, Kruskal p=0.39). Against neighbouring days, Saturday is -0.71c (t=-5.1; ANOVA p=0.011; descriptive, uses future days, 7 comparisons); the 13Z ladder's Saturday error is only -0.14c (n=10). Sun+Mon dummies add nothing: F(2,112)=1.45, p=0.24, R² +0.011. Five holiday prints average -1.0c against neighbours.

**Wall.** Ladder slope at the median: 0.85 (13Z) and 1.84 (close-1h) probability per cent of print. AR's gain over the ladder is -0.62c and -0.88c of print, i.e. -52c and -162c per contract: nothing to net the 2.1-2.8c wall from. Break-even needs a centre shift of 0.025-0.033c (13Z) or 0.011-0.015c (close-1h). One lead, **not an edge claim**: at close-1h, regressing ladder error on (AR-ladder) gives lambda=+0.027 (t=+1.85, in sample), about what any independent noisy forecast earns (0.024) (3% MSE cut), implying +4.3c per contract at the mean gap. At 13Z lambda is -0.055. Trading the AR direction at mid on near-money rungs gave -10.4c per contract gross at 13Z (45 days, t=-1.55) and only 8 usable days at close-1h. Confirming lambda needs about 145 days.

**Caveats.** History quotes are hourly closes, size unknown. 25 prints settled on Kalshi after 13:00Z.
