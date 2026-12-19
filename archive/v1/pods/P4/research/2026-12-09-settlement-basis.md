# P4 settlement basis check — 2026-12-09 (researcher)

**Result: basis question UNANSWERED.** 0 city-days have both a Kalshi winner and an NWS CLI max; 0 mismatches can be claimed either way.

## Rules (get_market, Dec 8 markets, all seven series identical apart from station)
- `rules_primary`: "If the maximum temperature recorded at New York City (CLINYC) for Dec 8, 2026, is between 49-50° fahrenheit according to The Weather Company, then the market resolves to Yes."
- Stations named: NY = CLINYC, CHI = CLIMDW (Midway), MIA = CLIMIA, AUS = CLIAUS, DEN = CLIDEN, LAX = CLILAX, PHIL = CLIPHL. This matches the brief's list.
- Source: `rules_secondary`: "the official and final value used to determine this market is the maximum/minimum temperature as reported by the Weather Company". It also says "a status of 'Final' on weather.com/kalshi is provided for convenience only". Event `settlement_sources` = The Weather Company, https://weather.com/kalshi.
- Timing: the rules state no day window. The markets close at 01:00 local standard time: NY/MIA/PHIL 06:00Z, CHI/AUS 07:00Z, DEN 08:00Z, LAX 09:00Z. Expected expiration is 20:00Z the next day. This is consistent with a midnight-to-midnight LST day, but it does not prove one.

## Ledger (`settle_ledger.json`)
I have Dec 8 winners for all 7 cities, each read from a `result:"yes"` market:
- NY 49–50
- CHI 45–46
- MIA 87–88
- AUS ≤55 (T56)
- DEN 38–39
- LAX 68–69
- PHIL 49–50

Dec 1–7 are not done because I ran out of time. Settled events are missing from `search_markets` and from `get_event_odds` (it lists only open outcomes), so winners must be found by probing tickers one at a time. Bracket parity varies by city and day: AUS and DEN used even `.5` floors on Dec 8, the others odd. A 404 means the ticker does not exist. The `get_market` response has no settlement-value field, so the exact settled temperature is not available from Kalshi.

## CLI values: none obtained
- WebFetch of `forecast.weather.gov/product.php?site=OKX&issuedby=NYC&product=CLI&format=txt&version=1` and `mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?pil=CLINYC&limit=10&fmt=text` was blocked: the permission request timed out.
- From the shell, the egress proxy refused (HTTP 403) mesonet.agron.iastate.edu, forecast.weather.gov, api.weather.gov and tgftp.nws.noaa.gov.
- One tgftp RTP file was reachable (`tgftp.nws.noaa.gov/data/raw/as/asus61.kokx.rtp.okx.txt`), but it is from May 2026 and useless here.
- So `cli_max_f`, `cli_source`, `cli_final` and `in_bracket` are null for every row.

**Needed to finish:** a session where NWS or IEM hosts are allowed. Then fill the CLI columns and probe Dec 1–7 tickers.
