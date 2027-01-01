# P5 running-extrema scorer - venue outcomes

protocol sha256 `82bfcd8192f4c4d530a3a83c631733572cc28f132d8d7a46f5b834010c7886f0`; scorer `2b51a530320c`; asof 01-01 07:50Z; settled events scored 19, skipped (unsettled) 12

**VERDICT: SEAT**

Events with headline rows 7 (5 underlyings); model beats the mid on 6; clearing rows 11, net P&L sum 0.773; chance a coin-flip model gets >= 6 wins on this N: 0.062.

## Headline (two-sided, seeded, fresh reference, not yet touched)

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all horizons | 20 | 7 | 0.0051 | 0.0224 | -0.0173 [-0.0231, -0.0013] | 0.029 / 0.115 / -0.086 | 11 (0Y/11N) 55.0% | 8 | 0.773 | 0.0702 | [0.0186, 0.1423] | 0.0010/0.0126 |
| T-48h | 6 | 5 | 0.0138 | 0.0273 | -0.0135 [-0.0276, -0.0013] | 0.070 / 0.118 / -0.048 | 2 (0Y/2N) 33.3% | 0 | 0.333 | 0.1666 | [0.0186, 0.3145] | 0.0031/0.0318 |
| T-24h | 6 | 5 | 0.0032 | 0.0084 | -0.0052 [-0.0112, 0.0016] | 0.028 / 0.086 / -0.058 | 4 (0Y/4N) 66.7% | 3 | 0.168 | 0.0421 | [0.0233, 0.0687] | 0.0003/0.0103 |
| T-6h | 6 | 1 | 0.0000 | 0.0080 | -0.0080 [nan, nan] | 0.000 / 0.077 / -0.077 | 3 (0Y/3N) 50.0% | 3 | 0.178 | 0.0593 | [nan, nan] | 0.0000/0.0000 |
| T-1h | 2 | 1 | 0.0000 | 0.0931 | -0.0931 [nan, nan] | 0.000 / 0.305 / -0.305 | 2 (0Y/2N) 100.0% | 2 | 0.093 | 0.0467 | [nan, nan] | 0.0000/0.0000 |
| perp open at t | 12 | 7 | 0.0085 | 0.0179 | -0.0094 [-0.0189, -0.0002] | 0.049 / 0.102 / -0.053 | 6 (0Y/6N) 50.0% | 3 | 0.501 | 0.0836 | [0.0186, 0.1601] | 0.0017/0.0210 |
| perp closed at t | 8 | 1 | 0.0000 | 0.0292 | -0.0292 [nan, nan] | 0.000 / 0.134 / -0.134 | 5 (0Y/5N) 62.5% | 5 | 0.271 | 0.0542 | [nan, nan] | 0.0000/0.0000 |

## By series

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTHIGHM | 10 | 1 | 0.0000 | 0.0247 | -0.0247 [nan, nan] | 0.000 / 0.123 / -0.123 | 7 (0Y/7N) 70.0% | 7 | 0.327 | 0.0467 | [nan, nan] | 0.0000/0.0000 |
| KXBRENTLOWM | 2 | 1 | 0.0000 | 0.0032 | -0.0032 [nan, nan] | 0.000 / 0.055 / -0.055 | 1 (0Y/1N) 50.0% | 1 | 0.019 | 0.0186 | [nan, nan] | 0.0000/0.0000 |
| KXGOLDLOWM | 3 | 1 | 0.0226 | 0.0540 | -0.0314 [nan, nan] | 0.098 / 0.190 / -0.092 | 2 (0Y/2N) 66.7% | 0 | 0.408 | 0.2041 | [nan, nan] | 0.0057/0.0475 |
| KXNATGASLOWM | 2 | 1 | 0.0165 | 0.0113 | 0.0053 [nan, nan] | 0.128 / 0.105 / 0.023 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0018/0.0509 |
| KXSILVERLOWM | 1 | 1 | 0.0009 | 0.0036 | -0.0027 [nan, nan] | 0.030 / 0.060 / -0.030 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0000/0.0070 |
| KXWTIHIGHM | 1 | 1 | 0.0000 | 0.0020 | -0.0020 [nan, nan] | 0.000 / 0.045 / -0.045 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0000/0.0000 |
| KXWTILOWM | 1 | 1 | 0.0001 | 0.0049 | -0.0048 [nan, nan] | 0.008 / 0.070 / -0.062 | 1 (0Y/1N) 100.0% | 0 | 0.019 | 0.0186 | [nan, nan] | 0.0000/0.0011 |

## By underlying

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BRENT | 12 | 2 | 0.0000 | 0.0211 | -0.0211 [-0.0247, -0.0032] | 0.000 / 0.112 / -0.112 | 8 (0Y/8N) 66.7% | 8 | 0.346 | 0.0432 | [0.0186, 0.0467] | 0.0000/0.0000 |
| GOLD | 3 | 1 | 0.0226 | 0.0540 | -0.0314 [nan, nan] | 0.098 / 0.190 / -0.092 | 2 (0Y/2N) 66.7% | 0 | 0.408 | 0.2041 | [nan, nan] | 0.0057/0.0475 |
| NATGAS | 2 | 1 | 0.0165 | 0.0113 | 0.0053 [nan, nan] | 0.128 / 0.105 / 0.023 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0018/0.0509 |
| SILVER | 1 | 1 | 0.0009 | 0.0036 | -0.0027 [nan, nan] | 0.030 / 0.060 / -0.030 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0000/0.0070 |
| WTI | 2 | 2 | 0.0000 | 0.0035 | -0.0034 [-0.0048, -0.0020] | 0.004 / 0.057 / -0.054 | 1 (0Y/1N) 50.0% | 0 | 0.019 | 0.0186 | [nan, nan] | 0.0000/0.0006 |

## Row strata (all scored events)

| stratum | rows |
|---|---|
| headline | 20 |
| no_model | 256 |
| one_sided | 159 |
| stale_ref | 27 |
| touched | 153 |

## Touched rows (perp record already crossed the barrier; model = 1)

rows 153, events 10, share that resolved YES 0.830, rows that resolved NO (perp-vs-venue basis events) 26, mean market mid 0.777

## Secondary strata (never in the decision)

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_sided | 159 | 13 | 0.0377 | 0.0557 | -0.0180 [-0.0475, 0.0011] | -0.038 / 0.037 / -0.075 | 0 (0Y/0N) 0.0% | 0 | 0.000 | - | - | 0.0377/0.0376 |
| window_unseeded | 0 | 0 | - | - | - | - | - | - | - | - | - | - |

(one_sided uses the quoted bound as the market price; window_unseeded is a forward-only model value)

## Series with no model (market mid vs outcome only)

rows 5, events 2, Brier of the mid 0.0031; by series {"KXAAAGASMINM": {"n": 2, "brier_mid": 0.0011250000000000001}, "KXDIESELMINY": {"n": 3, "brier_mid": 0.0043583333333333295}}

