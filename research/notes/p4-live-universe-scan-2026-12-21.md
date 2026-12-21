# P4 live universe scan: what is listed, how deep, what is not recorded (2026-12-21 22:53-23:08Z)

Role: Quant P4. Read-only. Public Kalshi connector tools only (`search_markets`, `get_market`, `get_market_orderbook`,
`get_event_odds`); no account tools, no repo file other than this note and `ops/requests/P4-recorder-series.md` was written.
Scratch scripts are outside the repo. Snapshot time is Monday 2026-12-21 ~23:00Z (6pm ET), one pass, so depth is a single
evening frame, not an average. Everything below is either a tool result (cited in the call log) or labelled INFERENCE / DOUBT.

## 0. Headline facts

1. **Only one D event is listed per series: `KXAAAGASD-26DEC22` and `KXDIESELD-26DEC22`.** No D event for Dec 23, 24, 25 or 26
   exists (search by series returns 1 event each; `get_market` for `KXAAAGASD-26DEC23/24/25/26-3.3500` and
   `KXDIESELD-26DEC23-T5.000` all returned HTTP 404). Whether D events will be listed for the holiday dates cannot be seen
   from live books (section 4).
2. **A later-dated W event IS listed next to the nearest D**: `KXAAAGASW-26DEC28` and `KXDIESELW-26DEC28` (event
   `last_updated_ts` 2026-12-21T15:03Z gas, 11:02Z diesel; gas W-28 market `metadata_updated_at` 15:15:00Z). The P4-audit
   note could not see W-28 (404 at 02:33Z); it now exists. So the diesel M2 anchor condition ("a W event dated later than
   the nearest D") is met today.
3. **Two listed AAA series are in neither `series_by_pod` nor any recorder prefix**: `KXAAAGASWNJ` (New Jersey weekly, new)
   and `KXDIESELMONAK` (Alaska diesel monthly). Both are thin (section 3). Neither appears in the latest recorded snapshot
   (`data/snaps/2026-12-21/2217.json.gz`, ts 22:17:59Z). The state series that ARE recorded come only via prefix budget (section 3).
4. **Best deployable books for a $400 ticket: the weekly ladders** (`KXAAAGASW-26DEC28`, `KXDIESELW-26DEC28`), then the
   monthly gas ladder and the monthly diesel ladder. D ladders have the most 24h volume (gas 375,914) but at 22:55-23:01Z
   only the tail rungs are deep; the near-money rungs (gas 3.3500, diesel 5.010/5.015) have 1-24 contracts at the touch.
5. **No cross-ladder arbitrage and no ask-sum under 1 in any book read.** Smallest YES-ask + NO-ask on any two-sided rung: 1.01
   (that is the 1c spread). One monotonicity-style gap, MON vs YE diesel 4.80, is crossed by 1c on <= 2.43 contracts and is
   negative after fees (section 5.2).
6. **Rules text from the connector contains no hour, no missing-print rule and no revised-print rule for the national D/W/M
   series** (`rules_secondary` is the empty string on every national AAA market read). The only "first published price" sentence is in the
   state daily-change (CD) series (section 4).
7. **`get_event_odds` returned HTTP 429 on roughly two dozen of about 39 attempts** (my recount from the transcript: 24 failures; sleeping 15-60 s did not help reliably; `search_markets`,
   `get_market`, `get_market_orderbook` never 429'd). I retried each event; I did not loop per item. See DOUBTS.

## 1. What is listed right now

Series-level reconciliation from `search_markets` with the series ticker as the query (it prefix-matches):
`KXAAAGAS` -> 68 events = 1 D + 2 under `KXAAAGASW` (W and WNJ) + 14 under `KXAAAGASM` + 1 `KXAAAGASEOY` + 50 `KXAAAGASCD`
(1+2+14+1+50 = 68, checks). `KXDIESEL` -> 7 events (D, W, YE, MON, MAXY, MINY, MONAK). The 14 `KXAAAGASM*` events: M, MAXM, MINM, MAX,
MIN, and state yearly/monthly MAXCA, MINCA, MAXTX, MINTX, MAXFL, MINFL, MAXNY, MINNY, MTX (names seen in the two result pages; the
second page cursor was rejected as invalid, so 4 of the 14 were identified through targeted searches: MINFL, MTX, MAXNY, MINNY).
Every series searched showed exactly one open event (the CD series: one each, 50 series).

| Series | Event | Close (UTC) | Expected expiration | Rungs / spacing | vol24 (sum) | OI (sum) |
|---|---|---|---|---|---|---|
| KXAAAGASD | KXAAAGASD-26DEC22 | 2026-12-22T04:59 | 2026-12-22T15:00 | 17: 3.300-3.380 step 0.005 | 375,914 | 159,505 |
| KXAAAGASW | KXAAAGASW-26DEC28 | 2026-12-28T04:59 | 2026-12-28T15:00 | 21: 3.16-3.56 step 0.02 | 48,068 | 35,204 |
| KXAAAGASM | KXAAAGASM-26DEC31 | 2026-12-31T04:59 | 2026-12-31T15:00 | 14: 2.50-4.00, step 0.20 up to 2.90 then 0.10 | 45,835 | 325,829 |
| KXAAAGASMAXM | KXAAAGASMAXM-26DEC31 | 2026-12-31T04:59 | 2027-01-01T05:15 | 12: 3.55-4.10 step 0.05 | 230 | 28,613 |
| KXAAAGASMINM | KXAAAGASMINM-26DEC31 | 2026-12-31T04:59 | 2027-01-01T05:15 | 11: 2.80-3.30 step 0.05 | 28,865 | 78,077 |
| KXAAAGASMAX | KXAAAGASMAX-26DEC31 | 2026-12-31T06:25 | 2027-01-01T06:45 | 13: 4.60-7.00 step 0.20 | 6,301 | 930,737 |
| KXAAAGASMIN | KXAAAGASMIN-26DEC31 | 2026-12-31T06:25 | 2027-01-01T06:45 | 7: 2.00-3.20 step 0.20 | 6,199 | 41,103 |
| KXDIESELD | KXDIESELD-26DEC22 | 2026-12-22T04:59 | **2026-12-29T08:30** | 21: 4.970-5.070 step 0.005 | 98,973 | 65,555 |
| KXDIESELW | KXDIESELW-26DEC28 | 2026-12-28T04:59 | **2027-01-04T08:30** | 21: 4.82-5.22 step 0.02 | 74,426 | 62,202 |
| KXDIESELMON | KXDIESELMON-26DEC31 | 2026-12-31T04:59 | **2027-01-07T08:30** | 21: 4.60-6.60 step 0.10 | 8,890 | 231,846 |
| KXDIESELYE | KXDIESELYE-26DEC31 | 2026-12-31T04:59 | 2027-01-07T06:30 | 19: 4.00-7.60 step 0.20 | 28,294 | 570,824 |
| KXDIESELMAXY | KXDIESELMAXY-26DEC31 | 2026-12-31T04:59 | 2027-01-07T06:30 | 13: 6.60-9.00 step 0.20 | 6,871 | 288,184 |
| KXDIESELMINY | KXDIESELMINY-26DEC31 | 2026-12-31T04:59 | 2027-01-07T06:30 | 8: 3.50-4.90 step 0.20 | 51,590 | 179,776 |
| KXAAAGASWNJ | KXAAAGASWNJ-26DEC28 | 2026-12-28T04:59 | 2026-12-28T15:00 | 20: 3.22-3.60 step 0.02 | 155 | 105 |
| KXAAAGASMTX | KXAAAGASMTX-26DEC31 | 2026-12-31T04:59 | 2026-12-31T15:00 | 18: 2.50-3.35 step 0.05 | 0 | 4,012 |
| KXAAAGASEOYNJ | KXAAAGASEOYNJ-26DEC31 | 2026-12-31T04:59 | 2026-12-31T15:00 | one rung read (3.4000): 0.56/0.62, vol24 150, OI 1,540 | n/r | n/r |
| KXAAAGASCDTX (50 CD events, one sampled) | KXAAAGASCDTX-26DEC22 | **2026-12-29T15:00** | 2026-12-22T15:00 | 5 change buckets; MC rung 0.04/0.05, vol24 286, OI 259 | n/r | n/r |
| KXDIESELMONAK | KXDIESELMONAK-26DEC31 | 2026-12-31T04:59 | 2027-01-07T06:30 | one rung read (5.4000): 0.19/0.38, vol24 0, OI 5.9 | n/r | n/r |
| KXAAAGASMINFL | KXAAAGASMINFL-26DEC31 | 2026-12-31T14:55 | 2027-01-01T15:15 | one rung read (2.60): no YES bid, ask 0.02, vol24 0, OI 7,452 | n/r | n/r |

Sums are over the rungs `get_event_odds` returned (`more_available` false for every event read, so complete). n/r = not read (events not pulled).
Not pulled event-by-event: MAXCA, MINCA, MAXTX, MINTX, MAXFL, MAXNY, MINNY and 49 of the 50 CD events (their existence and
titles come from search results; their liquidity was not measured today).
Other retail-fuel-adjacent listings seen: `KXUSGASCPI-27JAN13` (close 2027-01-13T13:29Z), `KXEIAGASINVM-27JAN29` (close 2027-01-29T17:59Z), both in
config but monthly release markets (quotes not pulled); `KXHORMUZGASCOMBO-27AUG` (close 2027-07-31T03:59Z; recorded under P7's prefix).
`KXGAS` prefix returned only Georgia legislature/home-value series, not fuel.

Two facts worth a bot author's attention:
- **Diesel expected expiration is 7-14 days after the event date** (D-22 -> Dec 29; W-28 -> Jan 4; MON -> Jan 7), gas is same-day 15:00Z. The ledger result can
  only be inferred as soon as `result` is set; the audit note saw the Dec 20 diesel twin finalised 15:15Z the same day, so the expiration field looks like an upper bound.
- **CD (state daily change) markets have `close_time` 7 days AFTER the event date** (Dec 29 15:00Z for a Dec 22 change; expected expiration Dec 22 15:00Z).
  DOUBT: whether trading really continues after the Dec 22 print is published is not visible from the connector.

## 2. Order-book depth near the money (six most liquid events)

All books are `get_market_orderbook` (ten levels per side max; `truncated:true, more_available:true` on every call, and the endpoint returns **no
fetched_at**, so times are bracketed by neighbouring calls, see call log). Bids shown best first. YES ask = 1 - best NO bid, so "ask side" levels
below are the NO bids converted. Where I read depth from the event listing instead of a book, the row is marked †.

### 2.1 KXAAAGASD-26DEC22 (gas daily; vol24 375,914; OI 159,505)
| rung (above) | YES bid top 3 (price x size) | YES ask top 3 | spread | rung vol24 / OI (22:55Z) |
|---|---|---|---|---|
| 3.3450 | .97x1108, .96x3065, .94x50 | .98x3166, .99x9013 | 1c | 73,129 / 24,452 |
| 3.3500 | .29x4, .28x4, .21x1 | .34x24, .36x4, .42x11 | 5c | 56,442 / 20,877 |
| 3.3550 | .05x2126, .04x2017, .03x182 | .06x2093, .07x2068, .09x2 | 1c | 64,331 / 16,072 |
Note: this is a "known number" ladder at 23:00Z the evening before: all mass sits between 3.345 and 3.350. At 22:55:41Z the 3.3500 rung read .22 (126) / .41 (4); five minutes later the book read .29 (4) / .34 (24): a 7c move on a 4-lot touch.

### 2.2 KXAAAGASW-26DEC28 (gas weekly; vol24 48,068; OI 35,204; listed since ~15:15Z)
| rung | YES bid top 3 | YES ask top 3 | spread | rung vol24 / OI (22:57Z) |
|---|---|---|---|---|
| 3.3400 | .79x2044, .76x2000, .74x499 | .80x2000, .82x15, .83x2023 | 1c | 8,479 / 5,522 |
| 3.3600 | .60x2044, .57x2000, .40x25 | .61x2000, .64x1027, .66x25 | 1c | 7,291 / 4,294 |
| 3.3800 | .35x1027, .34x1020, .32x2000 | .36x2000, .37x8, .38x1020 | 1c | 3,848 / 1,302 |
| 3.4000† | .19x1011 | .20x2000 | 1c | 1,284 / 848 |
The 3.3600 rung moved from .58/.59 (22:57:32Z) to .60/.61 (23:00:3xZ, confirmed .60/.61 by `get_market` at 23:05:31Z): 2c in four minutes on 2000-lot size.

### 2.3 KXAAAGASM-26DEC31 (gas monthly; vol24 45,835; OI 325,829)
| rung | YES bid top 3 | YES ask top 3 | spread | rung vol24 / OI |
|---|---|---|---|---|
| 3.30 | .85x3000, .84x2083, .81x64 | .88x3354, .89x2000, .92x264 | 3c | 8,130 / 26,518 |
| 3.40 | .31x2102, .30x300, .29x2000 | .33x3503, .35x2019, .37x150 | 2c | 17,936 / 39,473 |
| 3.50† | .04x5598 | .05x1490 | 1c | 2,960 / 15,114 |

### 2.4 KXDIESELD-26DEC22 (diesel daily; vol24 98,973; OI 65,555)
| rung | YES bid top 3 | YES ask top 3 | spread | rung vol24 / OI (23:00Z) |
|---|---|---|---|---|
| 5.010 | .77x1, .76x9.6, .75x510 | .83x1, .84x12, .85x50 | 6c | 35,114 / 20,591 |
| 5.015 | .02x325, .01x2094 | .08x10, .09x9, .13x7 | 6c | 21,774 / 19,487 |
| 5.020 | .01x3000 | .02x2372, .03x3007, .07x50 | 1c | 11,459 / 6,543 |
The Dec 22 diesel number is bracketed between 5.010 and 5.015 by the ladder; depth exists only in the tails.

### 2.5 KXDIESELW-26DEC28 (diesel weekly; vol24 74,426; OI 62,202)
| rung | YES bid top 3 | YES ask top 3 | spread | rung vol24 / OI (23:01Z) |
|---|---|---|---|---|
| 4.88 | .65x2001, .62x2000, .61x25 | .66x2000, .69x2000, .70x100 | 1c | 3,330 / 2,021 |
| 4.90 | .46x2050, .45x50, .43x2000 | .47x2000, .50x2001, .61x100 | 1c | **485 / 306** |
| 4.92 | .25x1000, .23x159, .22x2000 | .26x2000, .29x2000, .60x5 | 1c | 26,014 / 21,645 |
| 4.94† | .17x2000 | .18x2000 | 1c | 3,631 / 3,531 |
Displayed depth is far larger than traded volume: rung 4.90 shows 2,000-lot quotes both sides but only 485 contracts traded in 24h. Identical 2000.00 sizes across rungs look like one automated quoter (INFERENCE; the connector shows no account ids). It can disappear.

### 2.6 KXDIESELMON-26DEC31 (diesel monthly; vol24 8,890; OI 231,846)
| rung | YES bid top 3 | YES ask top 3 | spread | rung vol24 / OI |
|---|---|---|---|---|
| 4.80 | .93x2001, .92x2000, .91x10 | .94x2060, .95x2122, .96x710 | 1c | 4,016 / 26,255 |
| 4.90 | .38x2000, .36x1086, .35x2610 | .39x2075, .41x50, .42x2000 | 1c | 1,270 / 28,234 |
| 5.00† | .05x325 | .06x4000 | 1c | 409 / 29,370 |

### 2.7 Also read (not top-six): KXDIESELYE, KXAAAGASMINM, KXDIESELMINY, MAXM, MAX, MIN
- KXDIESELYE 4.80: bid .91x86 / ask .92x2.4 (book: .90x2080, .88x57; asks .93x503, .94x1577); 5.00: .05x26 / .07x1032. 4.60 and 4.40 are 1c wide with 10k-100k lots (tail).
- KXAAAGASMINM 3.25: .03x2083 / .05x8028 (2c); 3.30: .19x5 / .22x29 (thin); 3.20: .01x1100 / .02x3716.
- KXDIESELMINY (touch market): 4.90 .74x5 / .81x0.41 (thin); 4.70 .04x4704 / .06x1543; 4.50 .01x165,165 / .02x19,241.
- KXAAAGASMAXM: every rung .01x(33k-340k) / .02x(2.7k-137k); vol24 230 in total; nothing priced near the money (lowest strike 3.55 is already a 1-3c rung).
- KXAAAGASMAX and KXAAAGASMIN, KXDIESELMAXY: **no YES bids on any rung** (ask-only .01-.03). OI is large (MAX 930,737, DIESELMAXY 288,184) but the books are dead.

## 3. Listed AAA markets that are not in `config/fund.json` for P4

Config facts (read from `config/fund.json`): `universe.series_by_pod.P4` = KXAAAGASD, KXAAAGASW, KXAAAGASM, KXAAAGASMAXM, KXAAAGASMINM, KXAAAGASMAX, KXAAAGASMIN,
KXDIESELD, KXDIESELW, KXDIESELMON, KXDIESELYE, KXDIESELMAXY, KXDIESELMINY, KXEIAGASINVM, KXUSGASCPI. `universe.series_prefixes_by_pod.P4` = KXAAAGASM, KXAAAGASMAX,
KXAAAGASMIN, KXAAAGASEOY, KXAAAGASCD. `max_prefix_series` = 60. `engine/adapters/kalshi.py::prefix_series` matches with `startswith`.

| Listed series | In explicit `series_by_pod`? | Matched by a P4 prefix? | In 22:17:59Z snapshot? | Note |
|---|---|---|---|---|
| KXAAAGASWNJ (NJ weekly, listed today; vol24 155) | no | **no** (`KXAAAGASW` is not a prefix; WNJ does not start with any listed prefix) | **absent** | uncovered |
| KXDIESELMONAK (Alaska diesel monthly; vol24 0) | no | **no** (no `KXDIESEL` prefix) | **absent** | uncovered |
| KXAAAGASMTX, KXAAAGASMINFL | no | yes (`KXAAAGASM`) | absent | both vol24 = 0 today (MTX 0, MINFL rung 0): consistent with the recorder's vol24 filter; DOUBT, not proven |
| KXAAAGASMAXCA/FL/NY/TX, MINCA/NY/TX | no | yes | present | |
| KXAAAGASEOYNJ | no | yes (`KXAAAGASEOY`) | present | |
| KXAAAGASCD<ST> (50 listed) | no | yes (`KXAAAGASCD`) | 45 series present | 5 listed CD series absent; cause not determined |
| KXUSGASCPI-27JAN13, KXEIAGASINVM-27JAN29 | yes | n/a | **absent** | both listed; not pulled for volume; DOUBT whether the recorder's vol24 filter explains it |

**Prefix budget (INFERENCE, needs Engineering):** prefix candidates for all pods are about 9 (M-state) + 1 (EOYNJ) + 50 (CD) + P7's `KXHORMUZ*` series
(7 recorded in the snapshot) = at least 67, against `max_prefix_series` 60, taken round-robin. At least 7 series are therefore dropped per scan, which ones I cannot tell.
The same snapshot shows 45 CD series, which is also what a vol24-0 filter on a handful of states would give, so the two causes are not separable here.

The recorded per-rung snapshots also trim rungs (snapshot KXAAAGASD has 14 rungs vs 17 listed at 22:55Z; KXAAAGASW 16 vs 21).

## 4. Holiday calendar and rules text

**Listed D events for Dec 23, 24, 25, 26: none.**
- `search_markets` query `KXAAAGASD` (22:56:50Z): 1 event, `KXAAAGASD-26DEC22`. Same for `KXDIESELD`: 1 event, `-26DEC22`.
- `search_markets` query "US gas prices tomorrow Dec 24 2026" (23:02:03Z) returned the D-22 event, M, MAXM, MINM and MAX events; no D-24.
- `get_market` `KXAAAGASD-26DEC23-3.3500`, `-26DEC24-3.3500`, `-26DEC25-3.3500`, `-26DEC26-3.3500`, `KXDIESELD-26DEC23-T5.000`: all HTTP 404. (A 404 at a guessed strike could also mean the strike is absent; the series searches are the stronger evidence.)
- Listing cadence seen: D-22 event `last_updated_ts` 2026-12-21T11:01:28Z (diesel D-22 11:01:26Z), market `metadata_updated_at` 13:00:00Z; the audit note saw D-21 appear ~12-20 12:49Z. INFERENCE: D-23 will appear
  ~11:00-13:00Z Dec 22 if the daily cadence continues. **Nothing in the live data says whether D events are listed for Dec 24-26 (Christmas week); the first possible evidence is Dec 23 ~11-13Z.**
- The only multi-day coverage visible: gas W-28 (Mon Dec 28) and diesel W-28, plus the Dec 31 monthly/year-end events.

**Settlement source (event-level field `settlement_sources`):** `[{name: "AAA", url: "https://gasprices.aaa.com/"}]` for national gas and diesel D/W/M/YE/MAXY/MINY/MAX/MIN/MAXM/MINM;
`https://gasprices.aaa.com/?state=NJ` for WNJ/EOYNJ and `?state=TX` for MTX. Event `strike_date`: D `2026-12-22T04:59:00Z`, W `2026-12-28T04:59:00Z`, M `2026-12-31T15:00:00Z`, MAX/MIN `06:30:00Z`, MAXM/MINM `05:00:00Z`; no `strike_date` on diesel events.

**Exact rules text (copied from `rules_primary`; `rules_secondary` was `""` on every national market read):**
- Gas D (`KXAAAGASD-26DEC22-3.3500`, `get_market` 22:55:36Z): "If average regular gas prices for United States are strictly greater than $3.3500 on Dec 22, 2026 according to AAA, then the market resolves to Yes."
- Gas W (`KXAAAGASW-26DEC28-3.3600`, `get_market` 23:05:31Z): "If average regular gas prices for United States are strictly greater than $3.3600 on Dec 28, 2026 according to AAA, then the market resolves to Yes."
- Gas M (`KXAAAGASM-26DEC31-3.30`, 22:58:42Z): "If average regular gas prices for United States are strictly greater than $3.30 on Dec 31, 2026 according to AAA, then the market resolves to Yes."
- Diesel D (`KXDIESELD-26DEC22-T5.020`, 22:58:51Z): "If the Diesel Price on December 22, 2026 is above $5.020, then the market resolves to Yes." (**no source named in the sentence**)
- Diesel W (`KXDIESELW-26DEC28-T4.90`, 23:05:31Z): "If the Diesel Price on December 28, 2026 is above $4.90, then the market resolves to Yes." (**no source named**; MON uses the same wording; YE says "If the AAA national average price for diesel on December 31, 2026 is above $X")
- Gas MAXM: "If AAA reports that the maximum price of national average regular gas for the US is greater than $4.10 at any time from December 1, 2026 through December 31, 2026, inclusive, then the market resolves to Yes." MINM: same with "lower than" and "the price of".
- Gas MIN: "...less than $3.20 at any time from Issuance through Dec 31, 2026, inclusive, then the market resolves to Yes." and "Please note: This market only considers AAA prices posted from Issuance (March 23, 2026) through December 31, 2026, inclusive; prices reported earlier in 2026 do not count."
- Diesel MINY/MAXY: "This is a touch market. If AAA publishes a qualifying value at any point during the measurement period, the applicable market may close and resolve to Yes early."
- State daily change (`KXAAAGASCDTX-26DEC22-MC`, `rules_secondary`, 23:05:18Z): "Use the first published price for each date at the source's full published precision, without rounding either price or the calculated change. The numerical condition determines the outcome; labels such as “small” and “large” are descriptive."

**Not answerable from the connector (stated, not guessed):** which AAA page element (the national average on gasprices.aaa.com is only inferred from the settlement-source URL), the hour of the published value, what happens if the print is missing, and what happens if it is later revised. For the national D/W/M series there is no sentence on any of these. The D event closes 04:59Z (11:59pm ET the night before) and expected expiration is 15:00Z, which implies the value is read after AAA's morning posting (INFERENCE).

## 5. Cross-checks from live books only

### 5.1 0.5 crossings (linear interpolation of bid/ask mids between the two rungs straddling 0.5)
There is **no same-close-date D/W/M triple today** (D = Dec 22, W = Dec 28, M = Dec 31; no D for Dec 28 or Dec 31), so "do they agree" is untestable as asked. Term structure for the record:
| ladder | date | 0.5 crossing | rungs used, mids | time |
|---|---|---|---|---|
| gas D | Dec 22 | **3.3486** | 3.345 (.975) / 3.350 (.315) | 23:00Z books |
| gas W | Dec 28 | **3.3684** (3.3669 at 22:57Z) | 3.36 (.605) / 3.38 (.355) | 23:00Z books |
| gas M | Dec 31 | **3.3670** (3.3664 from the event listing) | 3.30 (.865) / 3.40 (.320) | 23:02-23:04Z books |
| diesel D | Dec 22 | **5.0120** | 5.010 (.80) / 5.015 (.05) | 23:00:46Z |
| diesel W | Dec 28 | **4.8963** | 4.88 (.655) / 4.90 (.465) | 23:01:04Z |
| diesel MON | Dec 31 | **4.8791** (4.80/4.90 grid); 4.8989 on the 4.80/5.00 grid | 4.80 (.935) / 4.90 (.385) | 23:01:14Z |
| diesel YE | Dec 31 | **4.8971** (4.80/5.00 grid) | 4.80 (.915) / 5.00 (.060) | 23:01:30Z |
Gas: D to W +1.98c, W to M -0.14c (the M figure uses a 10c grid, so its interpolation error is of order 1c). Diesel: D to W **-11.57c in 6 days**, W to MON -1.7c (4.80/4.90 grid). These are different dates, so differences are
priced drift, not errors. Only MON vs YE share a date and an underlying (both AAA diesel on Dec 31): on a common 4.80/5.00 grid they differ by 0.18c (4.8989 vs 4.8971).

### 5.2 Ask sums and monotonicity
- YES-ask + NO-ask: minimum on any two-sided rung is **1.01** in every event read (D-22 3.345; W-28 3.30; M-31 3.50; diesel D 5.02; diesel W 4.82; MON 4.70; YE 4.40; MINM 3.20; MAXM 3.60). Buying both sides costs >= 1.01 plus
  fees (taker fee is about 1.7c a side at p=0.5: `0.07*p*(1-p)`, rounded up per order, `engine/fees.py`), so no rung can be under 1 minus fees.
- Monotone ladder checks (a lower strike's YES ask below a higher strike's YES bid on an "above" ladder, mirrored for "below" ladders): **0 violations** across D/W/M gas, WNJ, MTX, MAXM, MINM, MIN, diesel D/W/MON/YE/MINY.
- Cross-event bounds: MAXM >= M at 3.60/3.70/3.80 (M bid .01 <= MAXM ask .02: ok); MINM(3.30) ask .22 vs M(3.30) NO bid .12: ok; diesel MINY(4.90) .74/.81 vs diesel MON P(<=4.90) = .615 and W-28 P(<4.90) = .53: ok (touch >= terminal).
- **One crossed pair:** diesel MON 4.80 YES bid .93 (size 2000) vs YE 4.80 YES ask .92 (size **2.43**): buy YE YES @ .92, sell MON YES @ .93 (= buy MON NO @ .07). Gross 1c on <= 2.43 contracts; fees about 0.03 on a 2-lot (.02 + .01) against gross 0.02: **negative after fees**.
  DOUBT: MON's rules sentence does not name AAA or "national"; settlement-source field says AAA for both; expected expirations differ (Jan 7 08:30Z vs 06:30Z), so equivalence is not proven.

## 6. Where a 3-5c edge can deploy $400 per trade without moving the book

Rules of thumb used: ticket = $400 / ask price contracts (buy YES) or $400 / (1 - bid) (buy NO, hitting the YES bid). "Without moving the book" = ticket under the touch size (I also show it as a % of touch). Round-trip cost for a taker at p~0.5 is the 1c spread plus a taker fee near 1.7c per contract
(config fee 0.07; it is 1.67c at .61 and 1.75c at .47), so a 3c edge leaves about 1c and a 5c edge about 3c after taking at the ask. † = depth from the event listing, not a book.

| rung | bid (size) | ask (size) | spread c | $400 buy-YES = ctr (% of ask size) | $400 buy-NO = ctr (% of bid size) |
|---|---|---|---|---|---|
| GAS W-28 3.32† | 0.90 (2107) | 0.91 (2000) | 1 | 440 (22%) | 4000 (190%) |
| GAS W-28 3.34 | 0.79 (2044) | 0.80 (2000) | 1 | 500 (25%) | 1905 (93%) |
| GAS W-28 3.36 | 0.60 (2044) | 0.61 (2000) | 1 | 656 (33%) | 1000 (49%) |
| GAS W-28 3.38 | 0.35 (1027) | 0.36 (2000) | 1 | 1111 (56%) | 615 (60%) |
| GAS W-28 3.40† | 0.19 (1011) | 0.20 (2000) | 1 | 2000 (100%) | 494 (49%) |
| DSL W-28 4.86† | 0.84 (1000) | 0.85 (3100) | 1 | 471 (15%) | 2500 (250%) |
| DSL W-28 4.88 | 0.65 (2001) | 0.66 (2000) | 1 | 606 (30%) | 1143 (57%) |
| DSL W-28 4.90 | 0.46 (2050) | 0.47 (2000) | 1 | 851 (43%) | 741 (36%) |
| DSL W-28 4.92 | 0.25 (1000) | 0.26 (2000) | 1 | 1538 (77%) | 533 (53%) |
| DSL W-28 4.94† | 0.17 (2000) | 0.18 (2000) | 1 | 2222 (111%) | 482 (24%) |
| GAS M-31 3.30 | 0.85 (3000) | 0.88 (3354) | 3 | 455 (14%) | 2667 (89%) |
| GAS M-31 3.40 | 0.31 (2102) | 0.33 (3503) | 2 | 1212 (35%) | 580 (28%) |
| DSL MON-31 4.80 | 0.93 (2001) | 0.94 (2060) | 1 | 426 (21%) | 5714 (286%) |
| DSL MON-31 4.90 | 0.38 (2000) | 0.39 (2075) | 1 | 1026 (49%) | 645 (32%) |
| GAS D-22 3.355 | 0.05 (2126) | 0.06 (2093) | 1 | 6667 (319%) | 421 (20%) |
| GAS D-22 3.350 | 0.29 (4) | 0.34 (24) | 5 | not deployable | not deployable |
| DSL D-22 5.010 | 0.77 (1) | 0.83 (1) | 6 | not deployable | not deployable |
| DSL D-22 5.015 | 0.02 (325) | 0.08 (10) | 6 | not deployable | $400 NO fits (408 ctr = 126% of bid size: needs 2 levels) |
| MINM 3.25 | 0.03 (2083) | 0.05 (8028) | 2 | 8000 (100%) | 412 (20%) |

Sweep check on the ten-level books (`$400` walked up the far side): **zero slippage vs the touch** on GAS W-28 3.34/3.36/3.38, DSL W-28 4.88/4.90/4.92, GAS M-31 3.30/3.40, DSL MON 4.90. Slippage appears on D-22 3.3550 buy-YES (VWAP .0688, +0.88c, only $296 available in ten levels),
DSL MON 4.80 buy-NO (+1.30c), DSL YE 4.80 buy-NO (+3.03c, $330 available), GAS D-22 3.3500 (buy-YES VWAP .535 vs touch .34, +19.5c). **Capacity per rung is small compared to displayed size only if the quoter stays**: the same 2000-lot sizes sit on many rungs (see 2.5).
Deployable zone (mid between 0.15 and 0.85, spread <= 2c, both touches >= 1,000): **GAS W-28 3.34-3.40 (4 rungs), DSL W-28 4.86-4.94 (5 rungs), DSL MON 4.90 (1 rung), GAS M-31 3.40 (1 rung, 2c)**. Gas D-22 and diesel D-22 have no rung in the zone at 23:00Z.

## 7. Recommended additions to the P4 recorder universe (series names exactly as listed)

1. `KXAAAGASWNJ` (listed today, uncovered; thin but the only weekly state ladder and a direct W-28 national comparison; one-line cost).
2. `KXDIESELMONAK` (listed, uncovered; vol24 0 on the one rung read; completeness only, lowest priority).
3. Optional, to stop this class of gap: prefixes `KXAAAGASW` and `KXDIESEL` (they would catch a weekly state series appearing later and any new diesel series), **but** the prefix budget is already at or over its cap (section 3), so adding prefixes without raising `max_prefix_series`
   or dropping dead series could push out live ones. Engineering decides.
4. Confirm that `KXUSGASCPI` and `KXEIAGASINVM`, which are in config and listed, are being recorded (absent from the 22:17Z snapshot). Not an addition; a check.
(Request file: `ops/requests/P4-recorder-series.md`.)

## 8. Recommended next bot targets, ranked by liquidity

1. **KXAAAGASW (next weekly event, today W-28)**: 3.32-3.42 all 1c wide, 1,000-3,000 lots both sides, $400 = 22-56% of touch on the YES side across 3.32-3.38, vol24 48k. Best fit for a model that can say "weekly gas is above/below its crossing 3.368".
2. **KXDIESELW (W-28)**: 4.84-4.96 all 1c, 1,000-3,100 lots, but traded volume is concentrated on 4.92 (26k) and thin elsewhere (4.90 only 485). The ladder prices diesel down 11.6c from D-22 to W-28; the diesel M2 bot can now price it.
3. **KXAAAGASM (Dec 31)**: 3.30 and 3.40 are 3c/2c wide with 2,000-3,500 lots, vol24 45.8k and the largest near-money OI (3.40: 39k). Coarse 10c grid limits what a ladder-anchored model can resolve.
4. **KXDIESELMON (Dec 31)**: 4.80/4.90/5.00 are 1c, 2,000+ lots, but vol24 only 8.9k and OI 232k; a model targets 4.90 (.38/.39).
5. **KXAAAGASD / KXDIESELD (next D event)**: highest volume (376k, 99k) yet at 23:00Z only tail rungs are deep. Not a $400 venue near the money in the evening; the daytime D books were not measured.
6. **Path markets (KXAAAGASMINM 3.25, KXDIESELMINY 4.70, KXDIESELYE 4.80/5.00)**: deep at the tails (2c spreads, 2k-8k lots) but few rungs with price between 0.15 and 0.85; useful as consistency hedges, not as primary targets.
7. Not targets: KXAAAGASMAX, KXAAAGASMIN, KXDIESELMAXY, KXAAAGASMAXM (no bids or priced 1-3c), state series (TX monthly vol24 0, NJ weekly vol24 155, CD sample rung 286).

## DOUBTS (every one I know of)

- Single snapshot at 23:00Z Monday; D-ladder depth in the afternoon, and any other weekday, is unmeasured. Weekend and holiday books were not seen.
- `get_event_odds` 429s (about 24 of 39 attempts, counted by hand): the 7-21 rung events I read are complete (`more_available:false`), but I never got CD, EOYNJ, MAXCA/MINCA/MAXTX/MINTX/MAXFL/MAXNY/MINNY, KXUSGASCPI or KXEIAGASINVM event pulls; their liquidity is unmeasured.
- Orderbook responses have no `fetched_at`; ten levels per side only and always `more_available:true`, so sweeps beyond ten levels are unknown and "$X available in ten levels" is a floor.
- Books move: gas W-28 3.36 +2c in 4 minutes; gas D-22 3.3500 -7c on a 4-lot touch; my 0.5 crossings blend event-listing prices (22:55-23:05Z) and books (23:00-23:04Z).
- Linear interpolation of mids on a 0.02-0.20 grid is not a distribution fit; M-31 and MON use 10c grids (error order 1c). Crossing differences below that are not evidence of anything.
- Displayed 2000.00-lot sizes repeat across rungs (and the 2000.61/2050.21 remainders look like partially filled orders); I infer a resting quoter but cannot see its identity or whether it refreshes. Volume per rung is a fraction of displayed depth (diesel W-28 4.90: 485 traded vs 2,000 shown).
- The `search_markets` pagination cursor was rejected as "invalid, expired, or belongs to different credentials or filters" even when passed unchanged; the 50 CD states and 14 `KXAAAGASM*` events were counted from `upstream_total_results` and targeted searches, not enumerated page by page.
- Prefix-budget overflow (section 3) is arithmetic on config + search counts, not an observation of dropped series; the "absent from the snapshot" list also fits the recorder's vol24 filter.
- No hour / missing-print / revised-print text is visible through the connector for national D/W/M; the AAA page element is inferred from the settlement-source URL only.
- Diesel D/W/MON `rules_primary` do not name AAA; the event-level `settlement_sources` does. Treated as AAA national diesel, not proven for MON vs YE equivalence.
- Holiday D listings: the cadence inference rests on two data points (D-21 at ~12:49Z Dec 20 from the audit note, D-22 `last_updated_ts` 11:01Z Dec 21).
- The `get_market` 404s prove only that those tickers do not exist; they are not a statement about what Kalshi will list.
- I did not check the perps books (not asked) and no AAA print or RBOB/diesel perp level is used, so nothing here is an edge claim.

## Call log (tool, argument, fetched_at; UTC, 2026-12-21)

| # | tool | argument | fetched_at |
|---|---|---|---|
| 1 | search_markets | "AAA gas prices", limit 10 (first call with limit 50 was rejected: max 10) | 22:53:59.858Z |
| 2 | search_markets | "AAA diesel", limit 10 | 22:54:00.194Z |
| 3 | get_market | KXAAAGASD-26DEC22-3.3500 | 22:55:36.841Z |
| 4 | get_event_odds | KXAAAGASD-26DEC22, limit 50 (several 429s first) | 22:55:41.963Z |
| 5 | search_markets | "KXAAAGASD" | 22:56:50.172Z |
| 6 | search_markets | "KXAAAGASW"; "KXDIESELD" | 22:56:54.659Z; 22:56:54.662Z |
| 7 | search_markets | "KXDIESELW"; "KXDIESELMON" | 22:56:59.699Z; 22:56:59.719Z |
| 8 | search_markets | "KXDIESEL"; "KXAAAGASM" (cursor for page 2 rejected twice) | 22:57:02.474Z; 22:57:02.448Z |
| 9 | search_markets | "KXAAAGASEOY"; "KXAAAGASMAXNY"; "KXAAAGASMINNY" | 22:57:15.7Z |
| 10 | search_markets | "KXAAAGASCD" limit 1 (50 results); "KXAAAGAS" limit 1 (68); "gasoline price retail" (237 results, page 1 read) | 22:57:21.03Z; 22:57:21.02Z; 22:57:21.32Z |
| 11 | search_markets | "KXGAS"; "KXHORMUZGASCOMBO" | 22:57:28.31Z; 22:57:28.32Z |
| 12 | get_event_odds | KXAAAGASW-26DEC28 (several prior 429s) | 22:57:32.027Z |
| 13 | get_market | KXAAAGASM-26DEC31-3.30 | 22:58:42.155Z |
| 14 | get_event_odds | KXAAAGASM-26DEC31 (several prior 429s) | 22:58:45.237Z |
| 15 | get_market | KXDIESELD-26DEC22-T5.020 | 22:58:51.172Z |
| 16 | get_market | KXAAAGASD-26DEC23-3.3500 (404), -26DEC24 (404), -26DEC25 (404), -26DEC26 (404), KXDIESELD-26DEC23-T5.000 (404) | ~22:56Z and ~23:02Z, 404 carries no timestamp |
| 17 | search_markets | "KXAAAGASMAXM" limit 1 | 23:00:24.641Z |
| 18 | get_market_orderbook | KXAAAGASD-26DEC22-3.3500, -3.3450 | none returned; between 23:00:25Z and 23:00:46Z |
| 19 | get_market_orderbook | KXAAAGASW-26DEC28-3.3600, -3.3800, -3.3400 | none; 23:00:25Z-23:00:46Z |
| 20 | get_event_odds | KXDIESELD-26DEC22 (several prior 429s) | 23:00:46.932Z |
| 21 | get_market_orderbook | KXDIESELD-26DEC22-T5.010, T5.015, T5.020 | none; 23:00:47Z-23:01:04Z |
| 22 | get_event_odds | KXDIESELW-26DEC28 (prior 429s) | 23:01:04.325Z |
| 23 | get_event_odds | KXDIESELMON-26DEC31 | 23:01:14.928Z |
| 24 | get_event_odds | KXAAAGASMAXM-26DEC31 | 23:01:24.297Z |
| 25 | get_event_odds | KXDIESELYE-26DEC31 | 23:01:30.648Z |
| 26 | get_event_odds | KXAAAGASMINM-26DEC31 (1 prior 429) | 23:01:45.220Z |
| 27 | get_event_odds | KXAAAGASMAX-26DEC31 (1 prior 429) | 23:02:03.190Z |
| 28 | search_markets | "US gas prices tomorrow Dec 24 2026" limit 5 | 23:02:03.661Z |
| 29 | get_event_odds | KXAAAGASWNJ-26DEC28 | 23:02:16.123Z |
| 30 | get_event_odds | KXAAAGASMTX-26DEC31 | 23:02:39.062Z |
| 31 | get_market_orderbook | KXDIESELW-26DEC28-T4.90, T4.88, T4.92; KXAAAGASM-26DEC31-3.400, 3.30 | none; 23:02:40Z-23:04:30Z |
| 32 | get_market_orderbook | KXDIESELMON-26DEC31-T4.90, T4.80; KXAAAGASD-26DEC22-3.3550; KXAAAGASMINM-26DEC31-3.25; KXDIESELYE-26DEC31-T4.80 | none; 23:02:40Z-23:04:30Z |
| 33 | get_event_odds | KXDIESELMINY-26DEC31 (prior 429s) | 23:04:41.349Z |
| 34 | get_event_odds | KXAAAGASMIN-26DEC31 (several prior 429s) | 23:04:48.016Z |
| 35 | get_event_odds | KXDIESELMAXY-26DEC31 (1 prior 429) | 23:05:05.999Z |
| 36 | get_market | KXAAAGASCDTX-26DEC22-MC; KXAAAGASEOYNJ-26DEC31-3.4000 | 23:05:18.980Z; 23:05:18.948Z |
| 37 | get_market | KXAAAGASW-26DEC28-3.3600; KXDIESELW-26DEC28-T4.90 | 23:05:31.044Z; 23:05:31.031Z |
| 38 | search_markets | "KXUSGASCPI"; "KXEIAGASINVM"; get_market KXDIESELMONAK-26DEC31-T5.4000 | 23:06:01.586Z; 23:06:01.559Z; 23:06:01.551Z |
| 39 | get_market | KXAAAGASMINFL-26DEC31-2.60 | 23:07:27.303Z |
Failed `get_event_odds` attempts (HTTP 429, no data): about 24 in total; per-event tallies are not reliable, so the rows above say only "prior 429s". The 429 events never returned data for: KXAAAGASCDTX-26DEC22 (event pull abandoned; one market read through `get_market` instead).
Also read (repo, read-only): FUND.md §1, roles/_COMMON.md, pods/P4/CHARTER.md, NOTES.md, research/notes/commodity-universe-2026-12-19.md, DATA_SOURCES.md, config/fund.json, research/notes/p4-live-bot-audit-2026-12-21.md, engine/fees.py, engine/adapters/kalshi.py (prefix_series), data/snaps/2026-12-21/2217.json.gz (series list only).
