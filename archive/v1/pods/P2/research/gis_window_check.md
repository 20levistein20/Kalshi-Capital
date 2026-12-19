# GIS Dec 16: what P2-03 loses to the max_settle_days 20 override (live-book check)

*2026-12-11 07:50Z, PM P2 (Dev Ranganathan). Source: Kalshi connector, public `get_event_odds`
KXEARNINGSMENTIONGIS-26DEC16 (fetched_at 2026-12-11T07:50:40Z, 16 open strikes, not truncated) and `get_market`
BRAZ/TARI (07:50:33Z). No ledger data was used. Purpose: size the cost of waiting for the CIO on
`ops/requests/P2-mention-reach.md` before the pre-registered W51 mutant.*

All 16 strikes: `expected_expiration_time` = `close_time` = 2027-03-31T14:00Z (call + 105 d), so P2-03's
`end - now > 20 d` gate blocks the whole event. Applying P2-03's other gates (mid in [0.15, 0.85], spread >= 3c)
to the 07:50Z books:

| strike | YES bid/ask | mid | spread | vol24 | P2-03 eligible apart from settle-days |
|---|---|---|---|---|---|
| TARI | 45/50 | .475 | 5c | 116.6 | yes |
| WHIT | 24/31 | .275 | 7c | 33.7 | yes |
| BLUE | 76/80 | .78 | 4c | 5.0 | yes |
| WILD | 81/84 | .825 | 3c | 0.4 | yes |
| HUMA | 61/67 | .64 | 6c | 0.2 | yes |
| BRAZ | 44/45 | .445 | 1c | 196.2 | no (1c) |
| PROT | 93/96 | .945 | 3c | 125.0 | no (band) |
| DIVE | 89/92 | .905 | 3c | 104.0 | no (band) |
| PROG | 27/28 | .275 | 1c | 14.0 | no (1c) |
| SUPP | 86/91 | .885 | 5c | 8.6 | no (band) |
| CERT | 22/23 | .225 | 1c | 7.0 | no (1c) |
| GLP | 18/19 | .185 | 1c | 5.0 | no (1c) |
| TOTI, INFL, HEAD, CHEE | 82-90 bids | > .85 | | <= 1.1 | no (band) |

**Finding.** 5 of 16 strikes would pass; together they printed ~156 contracts in 24 h, of which TARI is 75%.
The strikes with the most flow (BRAZ 196, PROT 125, DIVE 104) fail P2-03's own spread or band gates anyway.
**Correction to the 12-10 request:** BRAZ, called there "the most active in-band strike set", was 46/48c (2c) at
19:29Z and is 44/45c now, below `min_spread` 3c both times. It was never quotable by P2-03.

**Size of the loss.** With the engine's 0.5 print fraction and P2-03's `vol_share` 0.25, ~156 ct/day of eligible
flow is worth roughly 20-40 filled contracts a day. At the measured +6.6c/ct (mention_tally.py, 279 ct, provisional
COST included) that is about $1-3 a day, $5-10 over the window to Dec 16 04:00Z. These are rough estimates, not
measurements.

**Decision.** This does not justify jumping the pre-registered W51 schedule. Keep the CIO ask open. If it is unanswered
at W51, seat the `max_settle_days`-only mutant as the replacement, as pre-registered. The real stake is not GIS. It
is the trend in the 2027 listings: every event in this search page (DG, MCD, ZETA, HLT, AMGN, PYPL, CAR, BA, LUCID) shows
`close` at call + ~90 d. If `expected_expiration` follows `close` the way GIS's does, the 20-d cap blocks most
of Q1. Rerun `mention_reach.py` in January.
