# OVERREACT-828 connector reads (Kalshi public `get_market` / `get_event_odds` / `search_markets`, 2026-12-22, fetched_at 12:20-12:31Z)

| call | field | value |
|---|---|---|
| get_event_odds KXAAAGASCDRI-26DEC21 | markets | empty (settled events return no open outcomes; only per-ticker get_market gives results) |
| get_market KXAAAGASCDRI-26DEC22-SD | status / close_time / expected_expiration / result / last | closed / 2026-12-22T08:43:38Z / 2026-12-22T15:00:00Z / "" / 0.99 |
| get_market KXAAAGASCDRI-26DEC21-SD | status / close_time / result / last | finalized / 2026-12-21T09:08:08Z / no / 0.01 |
| get_market KXAAAGASCDVA-26DEC21-MC | close_time / result / last | 2026-12-21T08:53:54Z / yes / 0.99 |
| get_market KXAAAGASCDNC-26DEC21-SD | close_time / result / last | 2026-12-21T08:53:51Z / yes / 0.99 |
| get_market KXAAAGASCDCA-26DEC21-MC | close_time / result / last | 2026-12-21T08:53:42Z / yes / 0.99 |
| get_market KXAAAGASCDGA-26DEC21-SD | close_time / result / last | 2026-12-21T08:53:45Z / yes / 0.99 |
| get_market KXAAAGASCDOH-26DEC21-LD | close_time / result / last | 2026-12-21T08:53:43Z / yes / 0.99 |
| get_market KXAAAGASCDMD-26DEC21-SD | close_time / result / last | 2026-12-21T08:53:48Z / yes / 0.99 |

Rules text (all CD markets): "If the change in the average regular gasoline price for <state> from the previous calendar day to <date> is greater than -1.5 and less than or equal to -0.5 cents per gallon according to AAA ... Use the first published price for each date at the source's full published precision, without rounding either price or the calculated change." Buckets LD (<= -1.5), SD (-1.5, -0.5], MC (-0.5, 0.5), SI [0.5, 1.5), LI (>= 1.5).
The six 12-21 results (VA MC, NC SD, CA MC, GA SD, OH LD, MD SD) are the bucket with the highest last trade in the final recorded frame in 6 of 6 cases.
Blocked: WebFetch https://gasprices.aaa.com/?state=TX returned PROVENANCE_REQUIRED (not retried).
