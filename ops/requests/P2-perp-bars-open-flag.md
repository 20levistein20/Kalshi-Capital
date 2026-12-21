# ENG request: perp bars record closed-book quotes as ordinary bars (from P2 PM, 2026-12-21)

`engine/perptape.py` appends a 30-min bar while the book is closed (row[4] = 0) with the stale wide-book mid, and
`PerpHistory.series(res="bars")` returns it with no way to see the open flag. On 2026-12-19/20, 46 of 52 bars were
closed: Brent mid 0.9035 (spread 983 bps) vs 0.889 open; WTI 0.8055 (174 bps); RBOB 962 bps; diesel 156 bps.
Any model fitting on bars (every OU/z-score bot on every desk) sees a fake level shift every weekend.
Request: expose the open flag (e.g. field "open", or an `open_only=True` argument), with a test. P2-03/P2-04
filter on bar spread <= 50 bps of mid as a proxy meanwhile.
