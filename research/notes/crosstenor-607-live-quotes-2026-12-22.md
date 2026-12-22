# crosstenor-607: live connector reads used by the idea (2026-12-22)

Public Kalshi connector read tools only (`get_market`, `get_event_odds`). No account, order, alert or perps-account tool was called. Prices are dollars; sizes are contracts. `fetched_at` is the retrieval time returned by the tool (the tool states it is not a quote timestamp: `quote_timestamp` null).

| ticker | fetched_at (UTC) | yes bid x size | yes ask x size | last | open interest | rule sentence |
|---|---|---|---|---|---|---|
| KXGOLDDIRY-26DEC31H1700-T3400 | 2026-12-22T08:44:45.96Z | 0.94 x 1,407.11 | 0.95 x 1,760.00 | 0.94 | 6,163.61 | "close price of the 1-minute candlestick for Gold on December 31, 2026 at 05:00 PM EST is above 3400 USD/t.oz"; `rules_secondary` empty |
| KXGOLDDIRY-26DEC31H1700-T3800 | 2026-12-22T08:44:45.95Z | 0.09 x 1.32 | 0.11 x 27.00 | 0.15 | 18,848.69 | same, above 3800 |
| KXGOLDMON-26DEC3117-T3446.99 | 2026-12-22T08:44:46.35Z | 0.82 x 6.00 | 0.88 x 201.00 | 0.88 | 65.52 | "close price of the 1-minute candlestick for gold on December 31, 2026 at 5:00 PM EST is above 3446.99 USD/t.oz"; `rules_secondary`: rounded to 2 dp; the 4:59 PM candle closes at 5:00:00 PM; "most recently available published data will be used" if none is published |
| KXGOLDMON-26DEC3117-T3766.99 | 2026-12-22T08:44:45.93Z | 0.11 x 201.00 | 0.14 x 1.00 | 0.25 | 2,043.10 | same, above 3766.99 |

`get_event_odds KXGOLDW-26DEC2413` (same session, about 08:50Z): returned the 12 FAR strikes only (3862.99 to 4082.99, `more_available` true), i.e. not the central rungs, so it was not used for any fit; its rule text for every strike reads "close price of the 1-minute candlestick for gold on December 24, 2026 at 1:45 PM EST is above X USD/t.oz", rounded to 2 dp. `get_event_odds KXGOLDDIRY-26DEC31H1700` and `KXGOLDMON-26DEC3117`: HTTP 429 (not retried).

Arithmetic reproduced in `crosstenor-607-varclock-2026-12-22.py` section 9: DIRY bracket (buy YES 3400 at 0.95, buy NO 3800 at 1 - 0.09 = 0.91): cost 0.95 + 0.91 - 1 = 0.86; taker fees on a 100-lot ceil(0.07 x 100 x 0.95 x 0.05) = $0.34 and ceil(0.07 x 100 x 0.91 x 0.09) = $0.58, i.e. 0.0092 per contract. MON bracket (YES 3446.99 at 0.88, NO 3766.99 at 1 - 0.11 = 0.89): cost 0.77; fees $0.74 + $0.69 per 100 = 0.0143 per contract. The size at the touch is the smaller of the YES-ask size of the low leg and the YES-bid size of the high leg (1.32 and 201).

## Brent month-end legs (same session, a second read)

| ticker | fetched_at (UTC) | yes bid x size | yes ask x size | last | open interest |
|---|---|---|---|---|---|
| KXBRENTMON-26DEC3117-T81.99 | 2026-12-22T08:49:47.69Z | 0.93 x 200.00 | 0.96 x 506.20 | 0.91 | 1,369.93 |
| KXBRENTMON-26DEC3117-T93.99 | 2026-12-22T08:49:47.69Z | 0.15 x 200.00 | 0.18 x 1,000.00 | 0.16 | 3,557.41 |

Rule sentence on both: "close price of the 1-minute candlestick for brent crude oil on December 31, 2026 at 5:00 PM EST is above X USD/Bbl", `rules_secondary` as for gold MON. Bracket: buy YES 81.99 at 0.96, buy NO 93.99 at 1 - 0.15 = 0.85: cost 0.96 + 0.85 - 1 = 0.810; fees ceil(0.07 x 100 x 0.96 x 0.04) = $0.27 and ceil(0.07 x 100 x 0.85 x 0.15) = $0.90, i.e. 0.0117 per contract. Size at the touch = min(506.20 YES-ask on the low leg, 200.00 YES-bid on the high leg) = 200.
