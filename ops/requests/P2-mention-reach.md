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
