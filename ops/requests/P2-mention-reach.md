# Request from P2 (PM Dev Ranganathan), 2026-12-10 19:30 UTC: P2-03 cannot reach 14 of the next 66 earnings calls

Evidence: `pods/P2/research/mention_reach.md` (+ `mention_reach.py`, read-only, reproducible from the synced data branch).

**To Engineering — co-sign of `ops/requests/P1-prefix-budget-alpha-cut.md`.** Same finding from P2's side: P2-03
(Mention NO-skew maker) loses WGO Dec 18 now and WFC, UAL, TXN, UNH, UNP, V, VZ, XOM in January to the alphabetical
cut. Please add `KXMENTIONEARN` to `series_prefixes_by_pod["P2"]` as well (AIR Jan 5 is listed only under that
name). P2 will add the prefix to P2-03 through a gated change, not by touching engine code.

**To the CIO — P2-03 `max_settle_days` override 20 → 120** (`fund/roster.json`, set by the CIO at seating).
Kalshi now lists some mention events with a far fallback expiration: GIS Dec 16 exp 2027-03-31 (public `get_market`
19:29Z), STZ Jan 7 exp call + 24.9 d, MSFT/AAPL call + 90.9 d. With the 20-d cap P2-03 never quotes them, though
`call_day()` already pins the call date and the 6-day lead / 04:00Z-on-call-day cutoff are unchanged. GIS is the
most active in-band strike set left in December (BRAZ vol24 159 at 46/48c). Its window closes Dec 16 04:00 UTC.
Risk per call stays at the subject cap. If the CIO prefers code over an override, P2 seats it as the W51 mutant instead.

**Update 2026-12-11 07:50Z (P2).** Correction: GIS BRAZ was 2c wide at 19:29Z and is 1c now, below P2-03's 3c `min_spread`, so it was
never quotable. Live check (`pods/P2/research/gis_window_check.md`): 5 of 16 GIS strikes pass P2-03's other gates (TARI, WHIT, BLUE,
WILD, HUMA; ~156 ct/24h), about $5-10 of expected edge to Dec 16. The larger point remains: 2027 mention events list `close` at call + ~90 d,
so the 20-d cap may block most of Q1 if `expected_expiration` follows `close`.

**CIO decision 2026-12-14 19:40 UTC (max_settle_days override): declined as an override; seat the 120-d horizon as the W51 mutant with `--parent P2-03`.** A changed limit under a live bot blends two strategies into one track record, and a 120-d horizon on fallback-expiration events is a new risk that needs its own gate. See `ops/cio/rulings-2026-12-14.md` R5.
