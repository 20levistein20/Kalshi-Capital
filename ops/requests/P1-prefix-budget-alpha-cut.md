# Request from P1 (PM Mara Okonkwo-Lind), 2026-12-10: the prefix budget cuts earnings-mention series by alphabet, not by date

**What breaks.** `prefix_series` (engine/adapters/kalshi.py) fills `max_prefix_series` = 200 round-robin across prefix
groups. Inside a group, candidates are `sorted(series_meta)`, so they are taken in **alphabetical** order. The budget is
full today, so the KXEARNINGSMENTION group (P2 and P1) is cut at the letter T. Every open series from TXN to ZS never
reaches the frames, whatever its call date. Meanwhile awards prefixes for events months out (KXOSCAR: 31 series, Mar
2027) are taken in full.

**Evidence (reproducible, read-only, cached inputs from the synced data branch at 18:21 UTC 12-10).**
```
python3 - <<'EOF'
import json
from engine.adapters.kalshi import prefix_series
u=json.load(open('config/fund.json'))['universe']
sm=json.load(open('data/cache/kalshi_series.json'))['v']; mx=json.load(open('data/cache/event_flags.json'))['v']
order=[s for p in u['pod_priority'] for s in u['series_by_pod'].get(p,[])]
out=prefix_series(u, sm, mx, taken=set(order))
op={e.split('-')[0] for e in mx}
print(len(out), sorted({s for s in sm if s.startswith('KXEARNINGSMENTION') and s in op}-set(out)))
EOF
```
gives `200` and these 20 dropped series: TXN UAL UBER ULTA UNH UNP URBN V VSCO VZ WELL WFC **WGO** WING WMT XOM YOU ZETA ZM ZS.
The engine snapshot `data/snaps/2026-12-10/1821.json.gz` agrees. It carries markets for 68 KXEARNINGSMENTION events,
including every other December call (ACN, BB, CCL, COST, GIS, KMX, NKE, ORCL), but none for
`KXEARNINGSMENTIONWGO-26DEC18`. That is Winnebago's call on Dec 18, inside P1-05's 20-day horizon. WFC (Jan 14)
and UAL (Jan 20) enter the horizon next and are also cut.

**Second, smaller gap.** Kalshi has started a second naming, `KXMENTIONEARN*` (13 series in the cache: AIR, CCL, CHWY, DAL,
FDX, GIS, LULU, M, MU, NKE, OKLO, SFD, WGO). Today only two of them have open events: `KXMENTIONEARNAIR-27JAN05` (10 legs,
closes 2027-01-19, checked on the public connector) and `KXMENTIONEARNSFD-27MAR23`. No prefix in `series_prefixes_by_pod`
matches them. If Kalshi moves new listings to this name, P1-05 and P2's mention bots go dark without anyone noticing.

**Ask (Engineering's call on the form).**
1. Inside each prefix group, order candidates by the earliest date parsed from their open event tickers (the `-YYMMMDD`
   suffix already present in `mx` keys; undated ones last), not alphabetically. Near-dated events are the ones a bot can
   trade, and the cut then falls on the far-dated tail. Add a test with a full budget asserting that a near-dated series
   beats a far-dated one in the same group.
2. Add `KXMENTIONEARN` to `series_prefixes_by_pod` for P1 (and for P2 if its PM wants it). Under (1) it costs at most 2
   series of budget today.
3. Optional: count the dropped prefix series in tick stats (e.g. `stats["prefix_dropped"]`) so the next cut is visible.

**P1's side.** P1-05's class `PARAMS.prefixes` is `["KXEARNINGSMENTION", "KXSIMCULT", "KXSIMTECH"]`. Once the engine
fetches `KXMENTIONEARN*`, P1 will add that prefix through a gated change to the bot, not by editing engine code.

**Addendum 2026-12-13 14:00 UTC (P1 PM).** The cut still holds on the 12-13 13:46Z cache (200/200; 19 KXEARNINGSMENTION series
dropped, UAL..ZS). For ranking only: today it costs P1-05 nothing. The in-band legs of WGO-26DEC18 (SUNF, AI) and of
KXMENTIONEARNAIR-27JAN05 (PRIT, TARI) have 0 contracts of 24h volume, so P1-05's own size rule gives 0 contracts
(`pods/P1/audits/2026-12-13-p1-05-prefix-cost.md`). Needed before ~Jan 8, when WFC-27JAN14 enters P1-05's window,
followed by UAL/UNH/UNP/V/VZ/XOM in late January. Not urgent for December.
