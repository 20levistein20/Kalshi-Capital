# P8 intra-frame lead-lag probe, 2026-12-22 (pre-registered before any poll was read)
Question: does a daily ladder (gold, Brent, WTI, silver) re-centre within ~30-60 s of a perp move, or is it stale for
minutes (a fast-clock, ctx.watch, taker or maker could then be paid)? The earlier lead-lag note used 30-min frames
and could not see inside one.
Data: ~24 raw polls per series, ~25 s apart, public connector reads only (perp orderbook + ladder event odds).
Primary statistic (frozen): for each series, ladder centre c_t = YES-mid 0.50 crossing (linear interpolation over
two-sided rungs, same function as research/notes/p8-leadlag-2026-12-22.py if it has one, else defined in the analysis
script). Perp move dP_t = perp mid_t - perp mid_{t-1}. Regress dc_t on dP_t, dP_{t-1}, dP_{t-2}, dP_{t-3}
(centre in $; each lag ~25 s). Report coefficients, number of polls where |dP| >= 1 tick-equivalent of a rung (c moves by
at least 1c at the ATM rung), and the share of the cumulative perp move that is in c after k polls.
Pass bar for "ladder is stale at fast clock": cumulative lag-1..lag-3 coefficients >= 0.25 of the contemporaneous
total AND >= 6 independent perp moves worth >= 3c at the ATM rung in the series. Otherwise: NOT ESTABLISHED / ladder
re-centres inside one poll. No edge is claimed whatever the result: this is a latency measurement only; a trade
needs fees (0.07 p (1-p)) + half-spread (1-3c) on top.
