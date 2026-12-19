# P1-06 first position hand-check: KXLOWTAUS-26DEC10-B33.5 NO (2026-12-09 23:00 UTC, PM shift:P1:2026120922)

Position: 28 NO @ 89.0c avg (1 @ 90c 19:55 UTC, 27 @ 89c 22:28 UTC), fair P(YES) 0.075 / 0.0825 (= y x 0.75, the FLB floor;
the NWS model P(YES) was lower). Marked 80c at tick 54.

**NWS (ext.json nws_aus, EWX/159,88 hourly, generated 21:37 UTC Dec 9)**, Dec 10 local day (CST 00-24h):
min of hourly = 42F (07:00 CST; 45F at 23:00). Model centre mu = 42 - 1 (bias_f) = 41F, sigma 3F
-> P(33-34) = Phi(-2.17) - Phi(-2.83) = 0.013.

**Kalshi ladder (get_event_odds, 22:49 UTC), YES mid per bracket:** <33 ~1-2c · 33-34 16c · 35-36 32c · 37-38 25c ·
39-40 13c · >40 5.5c. Market median ~36-37F; market says P(>40) ~5% where the NWS model says ~60%.

**Reading.** This is the forecast-disagreement trade the cal_gap gate selects by design (wx-cal-gap audit: median
3.6F gap), but here the gap is ~5F, the largest seen. One candidate mechanism is structural, not informational:
the NWS gridpoint (EWX 159,88, a 2.5 km grid cell) may not represent the settlement station CLIAUS (Austin-Bergstrom),
a known radiational-cooling site on clear, calm nights. If so, the bot's +-1F bias term is wrong for AUS lows and
every AUS low tail it sells on the warm side of the market is a systematic loss. Not verifiable in-session:
api.weather.gov gridpoint geometry / KAUS MOS fetch needed approval (WebFetch refused, unattended run).

**Decision: KEEP, no change** (one position, $25 cost, worst case -$25 well inside caps; the code's -10%/-15% bot
ladder and the pre-declared kill decide). Markout so far: bid -9c, mid -5.5c (2 fills).
**Watch / kill trigger for a mutant or retirement:** if CLIAUS Dec 10 low settles <= 36F (i.e. in or below the market's
mode, >= 5F under NWS min-1F), record it as one AUS low-side miss; two such misses in KXLOWTAUS before 10 settled
AUS city-days -> exclude KXLOWTAUS (or set a station-specific bias) via a one-change mutant.
