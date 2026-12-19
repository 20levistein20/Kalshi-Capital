---
id: SETTLELAG-003
title: Observed-quantity lock, earthquake class — buy YES on KXBIGGESTQUAKE strikes that a USGS-posted magnitude has already reached, in the ~10-minute gap before Kalshi's early close (shadow-first; honest prior is weak)
family: settlelag
mandate: P8
author: Researcher (research_daily 2026-12-10)
status: open
claimed_by: null
created: 2026-12-10
---

## Verdict first
**One narrow, unmeasured window. File it as a shadow (measurement-only) bot. Do not seat a trading bot until the
kill test below passes. If it fails, shelve the observed-lock direction.**

I surveyed the sub-direction "outcome fixed by observable data mid-period, before determination". Most classes are closed
already, and the reasons are below. One class is left: Kalshi's daily worldwide earthquake ladder
(KXBIGGESTQUAKE-<date>). It meets (a) and (c), and has a plausible but unproven (b):
- (a) The lock comes from the USGS real-time feed, which is keyless.
- (c) No pod trades any quake series.
- (b) The open question is how long the gap lasts. It runs from the moment USGS posts a qualifying magnitude to the
  moment Kalshi closes the strike early.
  - On Dec 9 that close came **23.5 and 26.5 minutes after the quakes' origin times**.
  - The one quake whose review time I could see (an M5.3) was marked "reviewed" 11 min after origin, and Kalshi closed
    its strike 12 min after that.

So a 2-minute engine has at most about 10–15 minutes, and it is racing anyone else who polls USGS. The 0.98/0.99
last prints on every early-closed strike show that someone already buys the lock before Kalshi closes it.

### Why not the other sub-classes (evidence, all from today's reads)
| Sub-class | Finding | Disposition |
|---|---|---|
| Crypto one-touch (KXBTCMAXMON/MINMON, …MAXY) | Kalshi closes the strike at the crossing. KXBTCMINMON-BTC-26DEC31-5000000 closed 2026-12-04T18:04:51Z and -4500000 closed 23:14:57Z, both with expected expiration Jan 1. Settlement is a cumulative trimmed mean of minute BRTI, which Coinbase spot cannot reproduce. | No window: drop |
| Resort snow (KXMAMMOTHSNOW etc.) | KXMAMMOTHSNOW-24DEC26-GT65 closed 2026-12-04T16:10:00Z, 20 days early. The source is the resort's Mountain Report page, not a keyless API. | Kalshi closes it, and the source is not keyless: drop |
| City monthly snow (KX<CITY>SNOWM) | No strike is locked this month. NWS BOU shows DIA at 0.9" for December. Books are <1–232 lots at the touch, 3–14c wide (CHI >2" 0.55/0.58, DEN >2" 0.83/0.94). The rules carry no early-close clause, but Mammoth shows Kalshi closes cumulative snow strikes early anyway. | No live case to measure: revisit after the first locks |
| Monthly rain (KXRAIN<CITY>M) | Already filed as WEATHER-005's secondary instrument (closes early on the CLI). | Duplicate |
| KXHIGH ">X" YES once the running max exceeds X | P4 trades the complement: `p4_obs_floor` (dead brackets) and `p4_low_floor` (lows, both legs). At 00:11Z KXHIGHNY-26DEC09 was already 0.99/0.01 on every leg, with 30k–63k lots at the extremes. | Duplicate of P4 and crowded: drop |
| Mention markets | No keyless live transcript feed. In the ledger at 16:55Z Dec 9, KXEARNINGSMENTIONCHWY-26DEC09 legs sat at a 0.99 YES bid with 5,548–52,500 lots. | Crowded, no feed: drop |
| TSA weekly/daily (KXTSAW, KXTSAD) | Both close before TSA publishes the last day (KXTSAW-26DEC13 closes 2026-12-14T04:59Z, KXTSAD-26DEC09 closes 2026-12-10T11:59Z), so no logical lock exists before close. P2 already makes the ladder. | No lock: drop |

## Hypothesis
KXBIGGESTQUAKE-<date> ("biggest earthquake worldwide on <UTC day>") lists strikes "magnitude of at least" 5.2, 5.4, …,
7.0. Its rules say a strike "may resolve Yes early if a **USGS-reviewed** earthquake … reaches a primary magnitude of X or
higher". At midnight ET the remaining strikes settle on "the highest primary magnitude shown in a USGS event header …
Both reviewed and automatic earthquakes count … Ignore later magnitude revisions and exclude earthquakes USGS deletes or
withdraws before expiration". So once USGS posts an event with magnitude M, every strike ≤ M − margin is
YES, apart from revision or deletion risk. The market keeps trading until Kalshi's operator closes it.

**Hypothesis:** in some fast ticks after the first USGS posting, the strikes below M still show YES asks well below 0.98.
These are resting NO bids left by tail sellers, for example at 00:19Z on the 5.6 strike for Dec 10: NO bids 0.37×6, 0.35×50,
0.33×60, 0.32×100, …, 0.09×500. Buy YES at those asks and hold to Kalshi's result.

## Mechanism (why the edge exists and who is on the other side)
- **Counterparty:** resting NO bids on the quake ladder. They are round, static sizes (100, 500, 350, 50) of the kind a
  longshot-NO seller posts at listing. The event is created about 3 hours before the UTC day starts (KXBIGGESTQUAKE-10DEC26
  metadata 2026-12-09T21:00Z). When a qualifying quake hits, the seller's order becomes a free option for whoever sees USGS first.
  They keep paying because pulling quotes on a USGS trigger takes a feed integration, and on most days the tail NO
  earns its premium.
- **Why the window might exist:** Kalshi's own close is manual or semi-manual and lags review. On Dec 9 the M5.3
  (origin 11:07:18Z, last USGS update and review 11:18:29Z) closed the 5.2 strike at 11:30:47Z, 12 min after
  review. The M5.9 (origin 14:49:05Z) closed 5.4/5.6/5.8 at 15:15:31–35Z.
- **Why it probably does not (the likely case):** every early-closed Dec 9 strike last printed at 0.98–0.99 (5.2: 0.98,
  5.4: 0.99, 5.6: 0.98, 5.8: 0.99). Lock buyers were therefore active before the close. The 5.8 strike traded 1,312 of its
  1,370 lifetime contracts in its last 24 h. Some of that is surely post-lock buying by faster participants. Our
  latency is the 2-minute fast tick plus GitHub Actions scheduling plus USGS posting. That makes us the slowest
  participant in a race, as WEATHER-005 found for rain.
- Not a forecast. We never price "a quake will happen later today". The NO side and the strikes above M are out of scope.

## Markets and data
- **Kalshi:** series `KXBIGGESTQUAKE` (daily, UTC day, strikes 5.2–7.0 in 0.2 steps; close 23:59:59Z; expected expiration
  05:00Z next day). Optionally `KXBIGGESTQUAKEMONTH` (strikes 6.6–8.2, close 2026-12-31T23:59:59Z, settles on the header
  magnitude at 10 AM ET Jan 1). `KXBIGGESTQUAKEH` exists in the series cache but I did not inspect it. All quake series are
  `fee_type: quadratic`, multiplier 1.0 in `data/cache/kalshi_series.json`. There are no quake fills in data/fills and no
  strategy references them.
- **External (keyless), NOT yet in DATA_SOURCES.md:** the USGS earthquake GeoJSON (FDSN event query or the summary feeds).
  It gives per event `mag`, `magType`, `time`, `updated`, `status` (automatic/reviewed), `id`. Adding it needs the Head of
  Engineering: an `ext` adapter (e.g. `usgs_4.5_day`), a probe from GitHub Actions, and a DATA_SOURCES row (USGS
  data is US-government public domain; confirm terms on probe). It cannot be tested from a session shell, because the proxy blocks
  government hosts here (api.weather.gov returned 403 today).
- **Lock rule (pre-declared):**
  - Strike X is locked when a USGS event with origin time inside the UTC day has `mag ≥ X + 0.2`.
  - The event must also satisfy `status == reviewed`, OR `status == automatic` and the magnitude has been unchanged across 2
    consecutive feed reads at least 4 minutes apart.
  - The +0.2 margin and the stability check are the revision guard.
  - Readings stamped after `ctx.now` are never used.
- **Clock:** fast (2 min). The window is minutes long. The slow clock is useless here.
- **Size:** at most half the displayed ask size (the paper broker's fill share), YES asks only, never above 0.97. Strikes of
  one UTC day are one subject (one measured quantity: that day's maximum header magnitude).

## Expected edge net of fees and spread, and capacity
Buy YES at ask A. Payoff is $1 if the lock holds. Taker fee for C contracts is `ceil(0.07·C·A·(1−A))` dollars, rounded up to the cent.

| C | A | Fee | Fee/contract | Net if locked |
|---|---|---|---|---|
| 100 | 0.63 | $1.64 | 1.64c | **+35.4c** |
| 50 | 0.65 | $0.80 | 1.60c | **+33.4c** |
| 100 | 0.88 | $0.74 | 0.74c | **+11.3c** |
| 100 | 0.94 | $0.40 | 0.40c | **+5.6c** |
| 1 | 0.94 | $0.01 | 1.00c | +5.0c |
| 100 | 0.97 | $0.21 | 0.21c | +2.8c |
| 100 | 0.98 | $0.14 | 0.14c | +1.9c |
| 100 | 0.99 | $0.07 | 0.07c | +0.9c (below the 1c floor: never pay 0.99) |

**Revision risk eats edge.** If p_rev is the chance the settled header magnitude falls below X after our margin rule, then
EV = (1 − A) − fee − p_rev. At A = 0.88 the trade needs p_rev < ~11%; at A = 0.97, p_rev < ~2.8%. I have no
measured p_rev. The shadow phase must log, for every locked strike, the first-seen USGS magnitude against Kalshi's result.

**Capacity is small.** On the Dec 10 ladder at ~00:19Z, the 5.6 strike showed about 870 lots of NO bids between 0.06 and 0.37,
i.e. YES asks 0.63–0.94. The 5.2 strike showed only about 466 lots, at YES asks 0.94–0.99. With half of the displayed size,
and only if the quotes survive into our tick, a good event is worth roughly $50–$150 of edge. That is about
$10–$40/day averaged, before we count how often we are too late. Per-market worst case is capped at 0.5% of pod capital
($500 at $100k).

## Kill condition (pre-declared)
1. **Shadow phase (no orders), until 30 lock events or 2027-01-31, whichever is first.** For each lock event (a strike that
   meets the lock rule while the market is still active), log:
   - the first USGS read time;
   - the YES ask and size at each of the next fast ticks until the close;
   - Kalshi's close time and result.

   **Kill (shelve the direction)** if fewer than 5 of the 30 show a YES ask ≤ 0.96 with ≥ 10 lots at the first fast tick
   after our first USGS read, or if the median gap from our first read to Kalshi's close is under 4 minutes.
2. **Hard stop.** Any shadow-locked strike that Kalshi resolves NO voids the lock rule. Stop and review the margin and
   status guard before any seat.
3. **Performance kill (if seated).** After 25 executed trades, kill if realised net is < +1c/contract or any position
   settles NO. Otherwise kill at 30 days live if net P&L < 0.

## Risks and failure modes
- **Crowded lock (likely).** The same failure as WEATHER-005 (147k lots at 0.99 on a decided rain market) and SETTLELAG-001
  (0 qualifying windows in 192 results). The 0.98/0.99 last prints on Dec 9 point the same way. The shadow test exists
  to measure this cheaply.
- **"A lock is a bug until both rules texts are opened" (LESSONS P8-02).** The settlement quantity is the header magnitude
  at the midnight-ET cutoff, not the first automatic magnitude, and not the reviewed status that Kalshi's early close keys on.
  The margin and stability rule exist because these differ. USGS can also delete or withdraw an event, which the rules
  exclude.
- **Guard that never fires (LESSONS P8-06).** At gate time, assert on a real recorded event that the status/margin filter
  rejected at least one strike and accepted at least one. Print which.
- **Idle rule (SETTLELAG-001 kill note).** A pure event-driven taker may sit idle for days between M5.6+ events and trip
  the locked idle rule. Run it as a shadow logger first, or pair it with another entry under one bot.
- **Early exit costs more than the edge (LESSONS P1-01).** Hold to Kalshi's result only. Never liquidate into a 5–10c spread.
- **Data dependency.** A new external feed is an engineering change (Head of Engineering only, with tests). If the USGS probe
  from GitHub Actions fails or the terms forbid automated polling, shelve.
- **Time-zone edge.** The quake must have its origin inside the UTC day of the event. A quake at 23:58Z counts for that day,
  and Kalshi may never close the strike early (the day closes at 23:59:59Z). That case settles on the automatic header at
  05:00Z, so it carries more revision risk. Skip events with origin after 23:30Z.

## Sources (each opened by the author; the reviewer opens them again)
- [USGS FDSN event query, GeoJSON](https://earthquake.usgs.gov/fdsnws/event/1/query.geojson). I opened a stored copy
  generated about 2026-12-09 16:56 UTC, and only its first 100k characters were read. It lists:
  - M5.1, 25 km SSW of Lae, PNG: origin 09:08:54Z, reviewed, updated 09:27:38Z.
  - M5.3, 268 km SSE of Tabiauan, Philippines: origin 11:07:18Z, reviewed, updated 11:18:29Z.
  - M5.9, western Indian-Antarctic Ridge: origin 14:49:05Z, reviewed, updated 16:55:54Z.

  These are the Dec 9 events behind the early closes below.
- [NWS Boulder seasonal snowfall](https://www.weather.gov/bou/SeasonalSnowfall?lv=true). Denver International Airport shows 0.9"
  for December 2026 and season to date (T in November). The page was created Dec 6 2026 8:01 PM, stored copy. So no Denver
  monthly-snow strike (lowest 2") is locked.
- [Ecoticias: Denver first snow Dec 3](https://www.ecoticias.com/en/denver-first-snow-december-3-second-latest-nws/54804/).
  Denver's official station recorded 0.1" on Dec 3 2026, per the NWS daily climate report.
- Tried and NOT opened, so not relied on: the USGS 4.5_week summary feed (permission not granted in session) and
  denverite.com/2026/12/03 (site client error).
- **Kalshi connector (public reads only), 2026-12-10, `fetched_at` UTC:**
  - `search_markets` "how high will bitcoin get in December" 00:11:02Z. Lists KXBTCMAXMON/KXBTCMINMON/KXBTCMAXY/KXBTCMINY December events.
  - `get_event_odds` KXBTCMINMON-BTC-26DEC31 00:11:04Z. Open strikes are only ≤ $40k. The rules settle on the cumulative trimmed mean of minute CF BRTI.
  - `get_market` KXBTCMINMON-BTC-26DEC31-5000000 00:11:09Z. Finalized yes, close 2026-12-04T18:04:51Z, last 0.99.
  - `get_market` KXBTCMINMON-BTC-26DEC31-4500000 00:11:09Z. Finalized yes, close 2026-12-04T23:14:57Z.
  - `get_event_odds` KXHIGHNY-26DEC09 00:11:13Z. B50.5 YES bid 0.99×30,593. Every other leg has YES ask 0.01 with 30,637–63,402 lots.
  - `search_markets` "snowfall December 2026" 00:11:27Z.
  - `get_event_odds` KXCHISNOWM-26DEC and KXDENSNOWM-26DEC 00:11:29Z; KXMSPSNOWM-26DEC and KXDETSNOWM-26DEC 00:11:56Z. Strikes ≥ 2", no early-close clause, TWC source, books <1–232 lots at the touch.
  - `get_event_odds` KXMAMMOTHSNOW-24DEC26 00:12:02Z. Mountain Report "Main Lodge Season Total" source.
  - `get_market` KXMAMMOTHSNOW-24DEC26-GT65 00:12:05Z. Finalized yes, close 2026-12-04T16:10:00Z.
  - `search_markets` "TSA average daily check-ins this week" 00:13:16Z. KXTSAW-26DEC13 closes 2026-12-14T04:59Z; KXTSAD-26DEC09 closes 2026-12-10T11:59Z.
  - `search_markets` "earthquake magnitude" 00:13:39Z.
  - `get_event_odds` KXBIGGESTQUAKEMONTH-31DEC26 00:13:43Z. Strikes 6.6–8.2; 6.6 is 0.81/0.90.
  - `get_event_odds` KXBIGGESTQUAKE-10DEC26 00:13:48Z. Rules text quoted above; 5.2 is 0.86/0.92, 5.6 is 0.54/0.63.
  - `get_event_odds` KXBIGGESTQUAKE-09DEC26 00:14:00Z. No open outcomes.
  - `get_market` KXBIGGESTQUAKE-09DEC26-5.2 00:14:03Z. Close 11:30:47Z, yes, last 0.98.
  - `get_market` KXBIGGESTQUAKE-09DEC26-5.6 00:14:03Z. Close 15:15:34Z, yes, last 0.98, vol 1,062, OI 807.
  - `get_market` KXBIGGESTQUAKE-09DEC26-6.0 00:14:03Z. Closed 23:59:59Z, last 0.11, result pending.
  - `get_market` KXBIGGESTQUAKE-09DEC26-5.8 and -5.4 00:14:07Z. Closes 15:15:35Z / 15:15:31Z, yes, last 0.99 / 0.99.
  - `get_market_orderbook` KXBIGGESTQUAKE-10DEC26-5.6 and -5.2, about 00:19Z (the connector returns no timestamp). Depth as quoted above.
  - `search_markets` "biggest earthquake this hour" 00:20:05Z.
- **Ledger (read-only):**
  - `data/snaps/2026-12-09..10`: 45 snapshots, 01:36Z Dec 9 to 00:01Z Dec 10. They contain only one quake market (KXBIGGESTQUAKE-09DEC26-6.0, 21:59–23:31Z, yb 0.01–0.03, ya 0.06–0.12), so the recorder cannot measure this window yet. It would need the quake series on the watch list.
  - The same snapshots show KXEARNINGSMENTIONCHWY-26DEC09 legs at a 0.99 bid with 5,548–52,500 lots at 16:55Z.
  - No market in the snapshots had its `close` moved earlier.

## Review (source check, 2026-12-10)
- verdict: PENDING. The Head of Research (bell A) did not open the cited sources: the shift overran its 25 minutes while the researchers worked, and the claim expired. The next research_daily must source-check this file before any PM claims it. See research/REVIEW-2026-12-10-bellA.md.

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED WITH CORRECTIONS; stays `open` as **shadow-only**. No PM can claim it for live use until a USGS feed is probed and added to DATA_SOURCES.md, which Engineering must do.
- Re-read via Kalshi `get_market` KXBIGGESTQUAKE-09DEC26-5.6 (fetched_at 2026-12-11T00:20:45Z): close 2026-12-09T15:15:34Z, result yes, last 0.98, volume 1,062.45, OI 807.05. Matches.
- From the same read's rules_secondary: "may resolve Yes early if a USGS-reviewed earthquake ... reaches a primary magnitude of X". **Correction:** the early close keys on a *reviewed* event, so the window runs from USGS review (not origin) to Kalshi's close. In the cited Lae M5.1 case, review took ~19 min.
- Not re-opened: the USGS FDSN query (a stored copy only), NWS Boulder and Ecoticias. All UNVERIFIED; only the USGS timings are load-bearing.
