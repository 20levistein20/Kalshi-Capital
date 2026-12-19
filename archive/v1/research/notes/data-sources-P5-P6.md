# Data sources for P5 (Macro) and P6 (Sports structure)

Compiled 2026-12-01 by the senior researcher seeding the Research Bazaar. Each endpoint below was
opened (or its documentation was) in this session unless marked otherwise. "Keyless" means no
account, key or credential is needed. Terms must be re-checked before the engine polls anything.
The engine user-agent is generic (engine/util.py `UA`). Do not put personal emails in headers.

## 1. Keyless external endpoints worth fetching

| Source | URL | Fields | Cadence | Keyless / machine-readable | Terms |
|---|---|---|---|---|---|
| Cleveland Fed inflation nowcast | https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting | CPI, core CPI, PCE, core PCE: MoM (SA, non-annualised) and YoY for current and next month, plus quarterly | Each business day about 10:00 ET | Keyless HTML. The page offers no CSV/JSON export (only PDFs: user guide, FAQ, methodology note). An internal JSON behind the chart probably exists but was not located or verified; the shell proxy refused clevelandfed.org (403 CONNECT) | Page has no ToU section; © FRB Cleveland; contact public.information@clev.frb.org. Cite as "Inflation Nowcasting, Federal Reserve Bank of Cleveland" |
| Atlanta Fed GDPNow | https://www.atlantafed.org/cqer/research/gdpnow | Current-quarter real GDP SAAR nowcast; Excel history (tabs ReadMe, TrackingArchives, TrackRecord) | 6-7 updates a month, 2-3.5h after major releases | Keyless HTML and Excel (download URL not shown in the fetched text). The copy I saw was stale (May 2026) | "Permission is granted to reproduce for personal and educational use only"; not an official Atlanta Fed forecast |
| FRED GDPNOW series | https://fred.stlouisfed.org/data/GDPNOW and https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPNOW | Quarterly GDPNow final values (last obs 2026-10-01 = 2.9019, updated 2026-11-25) | Follows Atlanta Fed | fredgraph.csv?id=<SERIES> works without a key (per American U. FRED appendix). The FRED API needs a key | FRED legal page: no scraping, caching or archiving into a database; no use for AI/ML training; commercial use needs consent. **Treat FRED as human reference only. Do not poll it from the engine.** |
| CME FedWatch | https://www.cmegroup.com/market-data/market-data-api/fedwatch-api.html | Meeting probabilities | EOD or 60s intraday | **Not keyless: paid** (EOD tier listed at $25/month) | CME data terms |
| Keyless substitute for market-implied Fed odds | Kalshi itself: KXFEDDECISION-<mtg> and the KXFED-<mtg> ladder (public /markets) | Bucket and ladder probabilities | Live | Keyless JSON (Kalshi public API, already in the engine) | Kalshi API terms. Diercks et al. show Kalshi's FOMC-day median/mode had zero MAE vs 0.010 for fed funds futures |
| NY Fed reference rates (EFFR, SOFR) | https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD | refRates[].effectiveDate, percentRate | Daily, prior business day; SOFR about 08:00 ET, EFFR about 09:00 ET | Keyless JSON. Endpoint taken from open-source code (curvekit effr.rs), not from NY Fed docs; verify. SOFR path assumed analogous (/secured/sofr/), unverified | NY Fed terms (not opened). Use only as an "has the range changed?" sanity check (MACRO-001) |
| US Treasury daily bill rates | https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_bill_rates&field_tdr_date_value_month=YYYYMM | Bill discount and coupon-equivalent rates by tenor | Daily (business days) | Keyless XML via GET (by year, all-paginated, or month) | US government public data. Bill-implied policy odds are crude for one meeting; secondary use only |
| EIA weekly retail gasoline | https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm (HTML) and https://www.eia.gov/dnav/pet/xls/PET_PRI_GND_DCUS_NUS_W.xls | U.S. regular, midgrade, premium, diesel weekly averages (latest 11/30/26 regular 3.505) | Weekly, released Monday/Tuesday (latest 12/1/26, next 12/8/26) | Keyless HTML/XLS. The EIA API (v2) needs a key, so it is not used | EIA data are public domain (US gov) |
| EIA daily wholesale prices | https://www.eia.gov/TODAYinENERGY/prices.php | RBOB spot NY Harbor, Gulf Coast, LA; WTI, Brent; also shows AAA retail | Weekdays 07:30-08:30 | Keyless HTML (the copy I fetched was dated 10/23/26, so check freshness). /dnav/pet/pet_pri_spt_s1_d.htm is JS-rendered and returned no data | Public domain |
| AAA national average (settles KXAAAGAS*) | https://gasprices.aaa.com/ (homepage fetch was refused in this session) and https://gasprices.aaa.com/news (worked) | "Today's AAA National Average $X", "Price as of M/D/YY" (12/1/26 = $3.4889) | Daily; publish time not documented | HTML only, no API | No ToU found on the page; "© AAA Fuel Prices, All Rights Reserved". **Compliance sign-off needed before automated polling** |
| BLS release calendar | https://www.bls.gov/schedule/news_release/bls.ics; https://www.bls.gov/schedule/2026/12_sched.htm; https://www.bls.gov/schedule/news_release/empSit.htm | Release name, date, time (ET), reference month | Annual schedule, occasionally revised | Keyless ICS and HTML. BLS often answers 403 to scripted requests without a descriptive User-Agent (BLSloadR changelog). Use the generic fund UA and cache the ICS daily | BLS public domain. Public Data API v1 is keyless: 25 queries/day, 25 series/query, 10 years; v2 needs registration |
| FOMC statements and calendar | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (KXFED settlement source) and press releases e.g. https://federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm | Target range, vote, dissents | 8 meetings a year | Keyless HTML | Public |

Key dates (from the sources above): Employment Situation for Nov 2026, Fri Dec 4 08:30 ET; CPI for Nov
2026, Thu Dec 10 08:30 ET; PPI Tue Dec 15; FOMC decision Wed Dec 9 (KXFED closes 18:55Z, statement at
19:00Z). Next jobs report: Jan 8 2027.

## 2. Kalshi structures observed (public MCP read tools, 2026-12-01 22:30-22:41Z)

### Macro
- **Fed ladder**: `KXFED-26DEC-T{2.75..5.25}`. "Upper bound ... greater than X% following the Dec 9 2026
  meeting". mutually_exclusive=false, collateral DIRECNET, close 2026-12-09T18:55Z. Settlement
  source is the federalreserve.gov FOMC calendar. Snapshot: T4.00 98/99, T4.25 4/5, T4.50 ask 1.
- **Fed decision buckets**: `KXFEDDECISION-26DEC-{C26,C25,H0,H25,H26}`. mutually_exclusive=true,
  MECNET, close 18:59Z. Snapshot: H25 93/94, H26 5/6, H0 1/2. OI about 7.87M on H0 and 6.20M on H26.
  A cancelled meeting resolves to "maintains".
- **Fed combo**: `KXFEDCOMBO-26DEC-<rate>-<dissent>`, e.g. `-25H-0`, `-25H-T0`, `-0-T0`, `-25C-0`.
- Also `KXFEDMENTION-26DEC-<WORD>` (press-conference mentions; out of P5 scope) and `KXDOTPLOTPUB-DEC26`.
- Current range 3.75-4.00% (Oct 28 2026 statement, 10-2, two dissents for a hike), which gives the map
  T4.25 = H26, T4.00 = H25 + H26, T3.75 = 1 - C25 - C26.
- **CPI headline MoM**: `KXCPI-26NOV-T{-0.3..0.5}` ("more than x%", single decimal), close 2026-12-10T13:29Z,
  shutdown-delay extension clause. Snapshot: T-0.2 75/76, T-0.1 28/29, T0.0 5/6.
- **Core CPI MoM**: `KXCPICORE-26NOV-T{0.0..1.0}`, close 13:25Z. Snapshot: T0.1 86/87, T0.2 46/47, T0.3 9/10.
- **CPI YoY**: `KXCPIYOY-26NOV-T{3.4..3.8...}`; **Core YoY**: `KXCPICOREYOY-26NOV-T{2.7..3.1...}`.
- **CPI combo**: `KXCPICOMBO-26NOV-<HH><CC><E|A|B>`, 16 mutually exclusive cells (MECNET), close 13:25Z, uses
  the first official value. E = exactly, A = or above, B = or below. E.g. `0102E` = headline <=0.1 and core exactly 0.2.
  Thin: lifetime volume 38-1,154, spreads 7-10c.
- **Jobs**: `KXJOBREVISIONS-26DEC04-T{-100000..100000}` (close 13:29Z Dec 4). Payrolls (KXPAYROLLS) and U3 (KXU3)
  are on the fee schedule; tickers not pulled this session.
- **Gas**: `KXAAAGASW-26DEC07-{3.4400..3.6600}` (2c strikes, "strictly greater than $x on Dec 7 according to
  AAA"), close 2026-12-07T04:59Z, expected expiration 15:00Z. Also `KXAAAGASM-26DEC31-*`,
  `KXAAAGASMAXM-26DEC31-{3.55..}` ("above"), `KXAAAGASMINM-26DEC31-{3.25..}` ("below"),
  `KXAAAGASMAX-26DEC31-*` (yearly high).
- Cross-asset "after event" series exist (`KXUSDMXNEVENT-09DEC261500`, `KXEURUSDEVENT-04DEC260930`, ...). Not P5 scope.

### Sports (NBA example, game code `26DEC01TORHOU`)
- **Moneyline**: `KXNBAGAME-26DEC01TORHOU-{TOR,HOU}`. 2 outcomes, mutually_exclusive=true, MECNET.
  TOR 32/33, HOU 67/68.
- **Spread**: `KXNBASPREAD-26DEC01TORHOU-{TOR2,TOR3,TOR5,...,TOR19, HOU8, HOU9, ...}`. "<Team> wins by over k-0.5
  points". mutually_exclusive=false. Strike suffix is the integer k for "over k-0.5" (TOR9 = over 8.5).
- **Total**: `KXNBATOTAL-26DEC01TORHOU-{...,239,241,...,249}` ("over t-0.5"). Abandoned-game rule: totals
  already reached resolve YES.
- **Player points**: `KXNBAPTS-26DEC01TORHOU-<TEAM><PLAYERCODE><NUM>-<k>`, e.g. `-HOUKDURANT7-25` = "Kevin
  Durant: 25+". One event holds every player's ladder (40+ markets), so the **subject key is the ticker minus
  "-<k>"**, cross-checked against the yes_sub_title name prefix. Inactive or DNP players settle "to a fair price".
- **Timing trap**: `close_time` = 2026-12-04T01:30Z for all of these (scheduled start + about 48h postponement
  window), while `expected_expiration_time` = 2026-12-02T04:30Z (game, spread, total) or 04:30Z/07:30Z
  (props, varies by player). The engine's normalised `close` uses close_time, so it is unusable for game-time logic.
- Season and specials series also exist (KXNBASTATAVG, KXNBAGAMESPECIALS, KXNFLTSPEC, KXNHLSEASONPTS).
  They are not game-structure arbitrage.

## 3. Fees (Kalshi fee schedule PDF, effective 2026-07-07)
- Taker fee is round-up of M x 0.07 x C x P x (1-P). Maker fee is round-up of M x 0.0175 x C x P x (1-P), and
  only on listed series (default maker multiplier 0). Maker fee is charged only on execution.
- The schedule text says rounding makes "fee + positionCost ... rounded to a centicent". The ideas use
  whole-cent ceilings, which is the conservative choice.
- Maker-fee series relevant here: KXCPI, KXCPIYOY, KXFED, KXFEDDECISION, KXGDP, KXPAYROLLS, KXRATECUTCOUNT,
  KXU3, KXAAAGASM, KXNFLGAME, KXNCAAFGAME, KXMLBGAME, KXWNBAGAME, KXUCLGAME, KXATPMATCH, KXWTAMATCH,
  KXNBA (futures), KXMVE (maker x2).
- Not on the list (maker expected free): KXCPICORE, KXCPICOMBO, KXAAAGASW, KXNBAGAME, KXNBASPREAD, KXNBATOTAL,
  KXNBAPTS. **Always trust the per-series `fee` field from /series at runtime over this list.**
- Two-leg taker arb minimum violation (cents/contract, C=100): legs 0.05/0.95 0.68; 0.10/0.90 1.26;
  0.20/0.80 2.24; 0.30/0.70 2.94; 0.50/0.50 3.50. With 1c ticks, a violation must be >= the next
  whole cent plus a 1c safety margin.

## 4. Blocked or unverified in this session
- gasprices.aaa.com homepage, arxiv.org/html/2604.07355 (full text) and ivo-welch.org: fetch refused
  (permission not granted in time).
- Shell egress to clevelandfed.org is blocked (proxy 403). The engine host may differ.
- Cleveland nowcast JSON endpoint: not found. GDPNow Excel URL: not shown. NY Fed SOFR path: unverified.
