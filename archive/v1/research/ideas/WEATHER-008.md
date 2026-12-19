---
id: WEATHER-008
title: KXLOWT evening-low hazard — on frontal days the daily minimum is set at 19-24 LST, after the afternoon ladder has written the morning low in as decided; NO on the running-min bracket when the same-day NWS hourly forecast breaks below it (shadow-first; n = 2 realised cases, forecast never archived)
family: weather
mandate: P4
author: Researcher (research_daily 2026-12-11)
status: open
claimed_by: null
created: 2026-12-11
---

## Hypothesis
KXLOWT<city> settles on the CLI-station minimum over the whole climatological day, midnight to midnight
LST. On most days that minimum falls around dawn. By about 09-12 LST the running minimum L has decided the
ladder, and the bracket that holds L trades at 0.97-0.99 for the rest of the day. On frontal or
cold-advection days the temperature falls through the evening and sets a **new, lower minimum between 19:00
and 23:59 LST**. The hypothesis is that, in the afternoon and early evening of those days, the ladder still
prices the morning low as nearly final. So the running-min bracket is too expensive, and the brackets below
L are too cheap, **whenever the engine's same-day NWS hourly forecast for the rest of the LST day already
goes ≥ 2°F below L**.

Trade (primary leg): buy **NO on the running-min bracket** (it pays if the day breaks below that bracket's
floor) as a taker, from 12:00 LST until the new low is observed, and hold to Kalshi's `result`. Optional
second leg: YES on the bracket that holds the forecast evening minimum. No leg trades on unflagged days.

**Honest prior: unproven, possibly real, very small.** In the fund's 92 snapshots (Dec 9-10), 2 of 7
finalized KXLOWT city-days had an evening low. Both times the winner traded cheap all afternoon: AUS at
0.02-0.22, DEN at 0.13-0.39. I cannot show that the NWS hourly forecast flagged either day, because the
fund has no forecast archive. On the 9 quiet days the leader sat at 0.97-1.00 from noon (NYC Dec 9: 0.92-0.98), so a
running-min favourite leg has no edge there. The market also prices the evening drop correctly at D-1
(evidence below), so any edge is an intraday decay, not a day-ahead error. Seat as a shadow measurement
with a hard kill. Never book edge before the flag has a forward hit rate.

## Mechanism (why the edge exists and who is on the other side)
- **Counterparty: afternoon quoters and traders who treat the low as a morning event.** On 9 of 14 city-days
  the afternoon book really is decided (leader 0.97-1.00, no ask below 0.96 with size). Traders who learn
  that "lows are done by breakfast" let the below-L brackets decay toward 1-5c as the clock runs. On
  AUS Dec 9 the market priced T41 (≤ 40°F) at **0.35-0.41 at D-1 20:07 LST**, when it was still pricing the
  day as a whole. It let T41 fall to **0.02/0.04 at 18:32 LST and 0.01/0.02 at 21:36 LST**, and T41 won
  ~1 h later (KXLOWTAUS-26DEC09-T41 `result` yes). The front was the same; only the clock had moved.
- **Why they keep paying:** the error is rare. My forecast scan below finds about 1 flagged city-day in 7, so a quoter who
  treats the afternoon low as decided wins ~85% of days. The losses come all at once, on days that look
  like bad luck. This is the low-side version of "a 2°F tail is a lottery ticket": the quoter's 0.97-0.99 on
  quiet days is right, and the same reflex on frontal days is wrong.
- **What we bring is a forecast-shape flag, not a better point forecast.** The NWS hourly series
  (`ctx.ext nws_<city>`, `forecastHourly`) says *when* in the day the minimum falls. A minimum forecast at
  22-23 LST and ≥ 2°F under the observed morning low is a structural flag about timing. The CLI minimum can only be ≤ the hourly
  readings, so the forecast's usual warm bias against the settled minimum (market ~1°F under NWS hourly
  minimum in 5/7 cities on Dec 11, below) makes the flag *conservative*: it misses cases, it does not invent them.
- **Not the obs lock (p4_low_floor / P4-03).** That bot kills brackets above a new low only *after* the
  station reports it. On AUS Dec 9 the obs lock was already priced by 22:37 LST (B43.5 0.00/0.02). Anything
  left has to be taken before the reading arrives.

## What is NOT the edge (measured, Dec 11 ladders vs NWS, both from the ledger)
"Night-label anchoring" is the claim that apps show day D's low as the *following night's* low, so the
D ladder centres on the D+1 dawn. The data reject it. At 23:56Z Dec 10 the Dec 11 ladder means were set
against (a) the NWS hourly minimum over the Dec 11 LST window and (b) the 19:00 Dec 11 → 08:00 Dec 12 "night" minimum:

| city | window min | night min | ladder mean | follows |
|---|---|---|---|---|
| AUS | 30 | 54 | 30.4 | window (decisive: 24°F apart) |
| DEN | 32 | 24 | 29.4 | window |
| PHL | 40 | 36 | 41.4 | window |
| NYC | 42 | 39 | 40.7 | between |
| LAX | 52 | 50 | 50.8 | between |
| MIA | 59 (at 22-23 LST) | 57 | 57.9 | evening drop priced, and more |
| CHI | 31 | 37 | 28.9 | colder than both |

The D-1 ladder already knows about evening lows. MIA Dec 11 is a forecast evening-low day (morning 61,
22-23 LST 59), and the ladder centres at 57.9 (`get_event_odds`, below). So this idea looks only at the
**intraday decay**, between noon and the new reading.

## Markets and data
- Series: KXLOWTNYC, KXLOWTCHI, KXLOWTMIA, KXLOWTAUS, KXLOWTDEN, KXLOWTLAX, KXLOWTPHIL (the seven with an
  `obs_<city>` station feed: KNYC, KMDW, KMIA, KAUS, KDEN, KLAX, KPHL). The rules name CLINYC/CLIMDW/... and
  settle on The Weather Company (rules text read via `get_event_odds`, below).
- Data the engine has: Kalshi books and the trade tape; `nws_<city>` forecastHourly (with `updateTime`); `obs_<city>`
  station observations (≈ 36 readings, so the running minimum must be carried in memory across ticks, as
  p4_low_floor does).
- **Day window from the ticker date (YYMONDD), not from `close`.** From Dec 11 Kalshi closes KXLOWT at
  23:59 LST on the day, not 01:00 LST the next day (e.g. KXLOWTMIA-26DEC11 `close_time` 2026-12-12T04:59Z,
  vs KXLOWTMIA-26DEC10 06:00Z). Every P4 day-window helper rejects the new close (pods/P4/NOTES.md, 12-10 23:20
  OUTAGE). The new close also means the evening drop now resolves *at* the close, so a position cannot be
  exited after the reading.
- Flag (every fast tick, 12:00 LST → close): L = 2nd-lowest QC-passed reading since 00:00 LST (°F). The
  running-min bracket R is the bracket that holds round(L). F = the minimum NWS hourly temperature over the
  remaining whole hours of the LST day, taken from a forecast whose `updateTime` is ≤ 6 h old.
  **Flag if F ≤ floor(R) − 1** (the forecast takes the day below R's floor) **and F ≤ L − 2.**
- Clock: fast (2 min). The decisive hours are 17-23 LST, and the window closes when the new reading lands.

## Expected edge net of fees and spread, and capacity
Fees: KXLOWT is taker-only (`fee ["k", 1.0, 0]` in the snapshots; not in `maker_series`), so
fee = ceil(0.07·C·P·(1−P)) dollars per order.

- **Break-even.** NO on R at price n wins iff the day breaks below R's floor. With C = 100 at n = 0.25:
  fee = ceil(0.07·100·0.25·0.75 = 1.3125) = $1.32, so the hit rate must beat **26.3%**. At n = 0.10 (C = 100):
  fee = ceil(0.63) = $0.63, break-even 10.6%.
- **Realised cases (hindsight, not a backtest):** DEN Dec 9, winner B25.5 YES 15 @0.29 at 15 LST: fee
  ceil(0.07·15·0.29·0.71 = 0.216) = $0.22, net +$10.43. AUS Dec 9, T41 YES 48 @0.04 at 18 LST: fee
  ceil(0.129) = $0.13, net +$45.95. Both are winners chosen after the fact. They show the size of the move,
  not a hit rate.
- **What has to be true:** if flagged frames break below R ≥ 50% of the time and the leg is bought at
  the observed 0.20-0.30, EV ≈ 0.50 − 0.25 − 0.013 = **+23c/contract**. That 50% is an *assumption the shadow
  must measure*. No number in this file supports it yet. **Booked edge stays 0 until it is measured (P1-06
  rule 2).**
- **Capacity (observed depth, small):** the winner's YES ask size on hazard afternoons was 3-48 contracts
  (AUS T41: 31 @0.15 at 12 LST, 44 @0.22 at 15, 48 @0.04 at 18, 25 @0.09 at 20; DEN B25.5: 3 @0.23, 15 @0.29,
  15 @0.29). The live AUS Dec 10 book (00:16Z Dec 11) shows B33.5 YES ask 0.06 contracts @0.11, and the running-min
  bracket B35.5 YES bid 10 @0.88 (so NO ask 0.12 for 10). Supply: the Dec 10 23:xxZ NWS hourly puts the
  window minimum in 19-23 LST, ≥ 1°F under the 00-09 LST minimum, on 9 of 42 city-days Dec 11-16
  (MIA 11, DEN 11, DEN 12, CHI 13, CHI 14, AUS 13, NYC 15, MIA 15, PHL 15). Six of those are ≥ 2°F under.
  **About 2-4 flagged city-days a week × 10-40 contracts ≈ $10-40 at risk a week.** The per-market cap
  (0.5% of pod capital) never binds. This is a small seat at most.

## Kill condition (pre-declared)
Shadow-first: log every frame, place no orders, until **12 flagged city-days** have settled or
**2027-01-15**, whichever comes first. The log covers every in-band frame, flagged or not: city-day, LST time,
L, R, F, forecast `updateTime`, R's yes bid/ask and sizes, and the final `result`.
- **Kill (shelve)** if, over the flagged city-days, the share that broke below R's floor is < (mean NO ask
  on R at first flag) + 15 pp, **or** if it beats the same statistic on unflagged in-band days
  (R at 0.50-0.95, 12 LST onward) by < 25 pp. Under the second test the flag carries no information
  beyond the price; this is the P1-06 replay-every-leg test.
- **Kill** if fewer than 6 flagged city-days occur by 2027-01-15, or if the median fillable size at the
  first flag is < 5 contracts (too little supply to matter).
- **Seat (taker, live paper)** only if both tests pass. Then kill on the usual line: net paper P&L < 0 after
  20 settled flagged trades, or the realised break-below rate drops under break-even + 10 pp.
- Pre-registered first calls (from the Dec 10 23:18Z forecast, before outcome): **AUS Dec 10** is unflagged
  (F = 40 at 23 LST vs L ≈ 35-36), so expect B35.5 to settle YES. **MIA Dec 10** is unflagged (F = 72 at
  23 LST ≈ L), no call. **MIA Dec 11** is the first likely flag (morning 61, 22-23 LST 59).

## Risks and failure modes
- **P1-06 (LESSONS, newest): a gate that fires when the model disagrees with the market selects the model's
  errors.** This flag is exactly a forecast-below-market disagreement. Mitigations, all binding: replay over
  every in-band leg, flagged or not; no `max(model, prior)` fair; the shadow decides; the conservative-bias
  argument above must hold *on these stations* (P1-06's suspected AUS gridpoint-vs-CLIAUS bias on calm
  nights cuts the other way on windy frontal nights, but that is unverified).
- **WEATHER-006 rounding, mirrored:** the CLI minimum catches dips between hourly reports, and 79-84% of
  station readings are whole °C (pods/P4/research/2026-12-10-zero-fill-funnels.md). L can be 1°F off, so
  R can be mis-identified at a bracket edge. Skip frames where L sits within 0.9°F of R's floor.
- **Front timing:** a front that arrives at 00:30 LST instead of 23:30 moves the drop into D+1's window and
  the leg loses everything. This is the dominant risk, and it is why the shadow needs the forecast
  `updateTime` and the lead hours on every row.
- **Close convention / day window:** the 23:59-LST close (Dec 11 onward) broke every P4 helper. Take the
  day from the ticker. A future change back would move the close, not the settlement window.
- **Settlement source:** The Weather Company first, NWS CLI second (DATA_SOURCES.md). Settle only on
  Kalshi's `result`.
- **P4-01 (taker fee wall):** the fee is small here (≤ 1.75c at 0.5), but a NO bought at 0.90+ on R on an
  unflagged day costs 0.6-0.9c for a 1-5c gross. Never trade R's favourite side under this idea.
- **Crowding with p4_low_floor / P4-03:** once the new reading lands, the obs-lock bots take the same side.
  This idea must stop at the first reading below R's floor.

## Evidence (how computed; reproducible from the ledger)
- Snapshot replay: every KXLOWT event in `data/snaps/2026-12-09/*.json.gz` and `data/snaps/2026-12-10/*.json.gz`
  (92 frames, 01:36Z Dec 9 → 23:56Z Dec 10). Leader = max YES mid. Winner = Kalshi `result` for Dec 9
  (get_market on AUS T41 and DEN B25.5; the other five are 0.99 bids at the last frame), and the 0.98-0.99 leader
  at 23:56Z for Dec 10 (provisional). At 12/15/18/20/22 LST:
  - Quiet, leader ≥ 0.97 from noon and won: CHI 9, LAX 9, MIA 9, PHIL 9, NYC 10, PHIL 10, DEN 10, CHI 10
    (NYC 9: 0.91-0.98, won).
  - Evening low realised: AUS 9 (winner T41 0.08/0.15 → 0.18/0.22 → 0.02/0.04 → 0.03/0.09 → 0.21/0.31; leader
    B43.5 0.26-0.47 lost), DEN 9 (leader T26 0.59/0.69 → 0.73/0.79 → 0.62/0.70 lost; winner B25.5 0.13-0.39).
  - Open at 23:56Z: AUS 10 (B35.5 0.85-0.97), MIA 10 (B70.5 vs T71 ~0.45 each), LAX 10 (B54.5 0.98-0.99 at
    15 LST, 0.92 bid at the last frame).
- Cross-ladder lead-lag (a candidate I rejected first): KXHIGH ladder means move 0.04-0.09°F per 30-min
  frame before 15Z on the day (zero moves ≥ 0.5°F in six of seven series). The pooled lag-1 correlation across cities
  was 0.01 (n = 3,572). Nothing moves, so there is nothing to lead. KXLOWT means move about 2-3× more (0.08-0.17°F per frame), all of it
  observation-driven, which pointed to this idea.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi KXLOWTAUS-26DEC09](https://kalshi.com/markets/kxlowtaus/lowest-temperature-in-austin/kxlowtaus-26dec09) — public `get_market` KXLOWTAUS-26DEC09-T41 (fetched_at 2026-12-11T00:17:17.700Z) — status finalized,
  result **yes** ("less than 41°", CLIAUS, The Weather Company), close 2026-12-10T07:00Z, volume 14,526.
- Kalshi public `get_market` KXLOWTDEN-26DEC09-B25.5 (fetched_at 2026-12-11T00:17:17.759Z) — finalized, result
  **yes** (25-26°, CLIDEN), close 2026-12-10T08:00Z.
- Kalshi public `get_event_odds` KXLOWTAUS-26DEC10 (fetched_at 2026-12-11T00:16:12.157Z) — B35.5 YES 0.88 bid
  (10) / 0.95 ask (0.06); B33.5 0.04 bid (376) / 0.11 ask (0.06); T33, B37.5, B39.5, T40 all 1-2c ask; close
  07:00Z Dec 11.
- Kalshi public `get_event_odds` KXLOWTMIA-26DEC10 (fetched_at 2026-12-11T00:16:12.118Z) — B70.5 0.54/0.58
  (21/70), T71 0.35/0.37 (1/176), B68.5 0.04/0.10; close 06:00Z Dec 11.
- [Kalshi KXLOWTMIA-26DEC11](https://kalshi.com/markets/kxlowtmia/lowest-temperature-in-miami/kxlowtmia-26dec11) — public `get_event_odds` KXLOWTMIA-26DEC11 (fetched_at 2026-12-11T00:16:12.140Z) — close_time
  **2026-12-12T04:59Z (23:59 EST, the new convention)**; B57.5 0.39/0.46, B59.5 0.30/0.31, B55.5 0.13/0.18,
  T60 0.02/0.03; the rules point traders to AccuWeather/Google Weather and settle on The Weather Company.
- `data/snaps/2026-12-09/`, `data/snaps/2026-12-10/` (92 frames) — all ladder prices and sizes quoted above.
- `data/cache/ext.json` — `nws_<city>` forecastHourly (updateTime 2026-12-10T18:45Z-23:18Z) and `obs_<city>`
  (fetched 23:56Z Dec 10). Source of the Dec 11-16 flag scan, the AUS Dec 10 forecast (57, 54, 49, 42,
  40 °F for 19-23 LST) and the MIA Dec 10/11 forecasts.
- `data/meta/settled.json`, `data/episodes/2026-12-09|10/settlement.json` — no KXLOWT rows (lows not in the
  recorder's settled set), hence the get_market probes above.
- `data/episodes/2026-12-10/steps.jsonl.gz` — the only KXLOWT book with full depth is AUS Dec 10 B33.5
  (YES bids 1-983 lots at 0.01-0.09, prints 3-225 lots per 30 min, 12-17 LST Dec 10). It confirms that tail
  supply is tens of lots, not hundreds.
- `LESSONS.md` P1-06 and P4-01 entries; `pods/P4/NOTES.md` (12-10 23:20 close-convention outage);
  `pods/P4/research/2026-12-10-zero-fill-funnels.md` (whole-°C readings 79-84%; CHI Dec 10 evening case);
  `pods/P1/audits/2026-12-09-aus-low-check.md` (AUS gridpoint-vs-CLIAUS bias hypothesis);
  `strategies/p4_weather/p4_low_floor.py` (obs-lock scope, so no duplicate); `research/ideas/WEATHER-001..007`,
  `LONGSHOT-001` (checked for overlap: none covers a forecast-timed evening low on KXLOWT).

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED WITH CORRECTIONS; stays `open` as **shadow-only**, with booked edge 0. **n = 2 realised cases**, so this is a hypothesis to log, not evidence of edge.
- Re-read via Kalshi `get_market` (00:20:25Z):
  - KXLOWTAUS-26DEC09-T41: finalized YES, close 2026-12-10T07:00Z, settled by The Weather Company on CLIAUS. Matches.
  - KXLOWTDEN-26DEC09-B25.5: finalized YES, close 2026-12-10T08:00Z. Matches.
  - **Correction:** both close an hour after local-standard midnight, not at 23:59 LST. Any implementation must take the day from the ticker date and the close from the market (the P4 outage lesson), as the file says.
- Not re-derived this shift: the 92-frame snapshot replay (the price paths 0.35→0.02 and 0.13–0.39). It is reproducible from the method in the Evidence section; the scratch scripts were outside the repo. The P1-06 rule applies: the shadow log must record every in-band frame, flagged or not, exactly as the kill condition states.

## Note (Head of Research, 2026-12-13)
WEATHER-009 found the NWS hourly runs WARM on lows on average (+1.0°F, 14/21), but on the first likely WEATHER-008 flag (MIA Dec 11) the NWS hourly minimum was 59°F while the low settled ≥ 61°F (KXLOWTMIA-26DEC11-T60 = yes, re-read): the forecast was too cold on that frontal evening, the opposite of the file's "the warm bias makes the flag conservative". One case; keep shadow-only and log the sign on every flagged day.
