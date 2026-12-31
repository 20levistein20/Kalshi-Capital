# P5 running-extrema scorer - venue outcomes

protocol sha256 `82bfcd8192f4c4d530a3a83c631733572cc28f132d8d7a46f5b834010c7886f0`; scorer `2b51a530320c`; asof 12-31 20:11Z; settled events scored 6, skipped (unsettled) 19

**VERDICT: NOT SEATED (insufficient events, N=0 < 6)**

Events with headline rows 0 (0 underlyings); model beats the mid on 0; clearing rows 0, net P&L sum 0.000; chance a coin-flip model gets >= 6 wins on this N: nan.

## Headline (two-sided, seeded, fresh reference, not yet touched)

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all horizons | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| T-48h | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| T-24h | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| T-6h | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| T-1h | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| perp open at t | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| perp closed at t | 0 | 0 | - | - | - | - | - | - | - | - | - | - |

## By series

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

## By underlying

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

## Row strata (all scored events)

| stratum | rows |
|---|---|
| no_model | 256 |

## Touched rows (perp record already crossed the barrier; model = 1)

rows 0, events 0, share that resolved YES nan, rows that resolved NO (perp-vs-venue basis events) 0, mean market mid nan

## Secondary strata (never in the decision)

| slice | rows | events | Brier model | Brier mid | d = model-mid [90% CI] | bias model/mid/(model-mid) | clearing rows (frac of rows) | robust | net P&L sum | mean/row | mean 90% CI | Brier @0.75/1.25 vol |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_sided | 0 | 0 | - | - | - | - | - | - | - | - | - | - |
| window_unseeded | 0 | 0 | - | - | - | - | - | - | - | - | - | - |

(one_sided uses the quoted bound as the market price; window_unseeded is a forward-only model value)

## Series with no model (market mid vs outcome only)

rows 5, events 2, Brier of the mid 0.0031; by series {"KXAAAGASMINM": {"n": 2, "brier_mid": 0.0011250000000000001}, "KXDIESELMINY": {"n": 3, "brier_mid": 0.0043583333333333295}}

