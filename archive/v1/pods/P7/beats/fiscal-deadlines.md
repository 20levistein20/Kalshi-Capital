# P7 forecaster beat: US federal fiscal deadlines

Idea: EVENTS-001. Method: `research/notes/forecaster-method.md` (all of it applies; this brief only narrows it).
Written 2026-12-01 by the P7 developer. All Kalshi reads below came from the connector's public tools
(`search_markets`, `get_market`, `get_event_odds`); no account tools were used.

## Beat
Continuing-resolution (CR) length, shutdown occurrence and shutdown counts: markets that settle on a
law's text, an OMB/OPM operating status or the CRS appropriations status table. These outcomes follow
rules and official calendars. Do not forecast horse races, such as who wins a vote count or a leadership
fight, or any leg whose only driver is a political personality.

## Method
1. **Outside view first.** Name the reference class and cite it in `src`:
   - **CR length:** CRS RL32614, FY1999-FY2012: 86 CRs, median about 8 days, about 64% lasted 14 days or
     less, mean about 21 days. **The first CR of a fiscal year is a different class:** its median was
     31 days and only 4 of 14 lasted 14 days or less. There were two full-year CRs (FY2007 and FY2011).
   - **Funding gaps and shutdowns:** CRS RS20348 counts 21 funding gaps since FY1977. Six caused
     widespread shutdowns: FY1996 (twice), FY2014, FY2018, FY2019 and FY2026. The recent ones lasted
     16, 2, 34 and 42 days.
2. **Inside view second, from official calendars only.** Use the current CR's end date (the rules name
   P.L. 119-103, which funds the government through Dec 11, 2026), House and Senate floor schedules,
   scheduled cloture votes, and enacted text on congress.gov. Write each adjustment in log-odds in `why`.
3. **Search budget.** 4-7 searches per market. Stop once you have the calendar facts and the base rate,
   because search made politics forecasts worse in TimeSeek.
4. **Rules checklist.** Write this line before every forecast:
   - KXSTOPGAPLEN counts "no CR enacted before Jan 1" as **0 days**;
   - it uses the **earliest** end date across areas and ignores program-specific dates;
   - the law must cover at least 7 of the 12 areas;
   - days are counted after Dec 11, 2026, so a law running through Jan 30, 2027 is 50 days.
   - KXNUMSHUTDOWNS counts distinct shutdowns, with status checked at 10:00 AM ET daily, and a shutdown
     counts once.
5. **Clamp and conf.** Clamp p to [0.03, 0.97]. Set conf to at most 0.5 unless the base rate has
   n >= 20 and an official calendar confirms the timing. Set conf to at most 0.3 when the edge is
   inside-view only.

## Market selection filter (all must hold at `asof`, checked against the engine frame)
- **Early in its life:** `progress = (now - open) / (outcome_time - open) <= 0.25`, where outcome_time
  is **min(close, exp)** (exp = expected_expiration_time), as both P7 quant bots use. On these ladders
  `exp` is the settlement-paperwork date (KXSTOPGAPLEN-27JAN01: exp 2027-04-01) while the information
  arrives at `close` or earlier (the Dec 11 CR deadline), so progress measured to `exp` looks "early"
  when the market is already late. Up to 0.50 is allowed only for a toss-up with a sourced base rate.
- **Uncertain:** mid between 0.20 and 0.80.
- **Not near resolution:** at least 72 h to both `close` and `exp`. The engine's ForecastTrader checks
  `exp` first and falls back to `close` only when `exp` is missing (`end = m.exp or m.close`,
  engine/forecast_trader.py), at 24 h. On these ladders `close` comes before `exp`, so the engine does
  not see the real deadline: the 72 h check against `close` is the forecaster's job.
- **No news already priced in:** skip a market whose mid moved more than 15c toward an extreme in 24 h
  on more than 5x its average volume.
- **The market is in the engine universe.** The id must appear in the latest synced frame
  (`bash scripts/sync_data.sh`). KXSTOPGAPLEN and KXNUMSHUTDOWNS are in P7's `universe.series_by_pod`
  (config/fund.json); KXGOVTSHUTDOWN and KXGOVTSHUTLENGTH are not, so their zero-volume strikes may be
  missing. The ForecastTrader silently skips any id it cannot see.
- **Correlation.** All strikes of one CR, and all shutdown legs, are one subject. Forecast at most
  3 legs per subject per shift, and report the number of independent subjects next to the forecast
  count.

## Live series and tickers (verified 2026-12-01 ~22:52Z)

| Event | Quotes | Notes |
|---|---|---|
| KXSTOPGAPLEN-27JAN01 | AL7 0.79/0.89, AL14 0.78/0.88, AL30 0.77/0.87, AL50 0.75/0.85, AL80 0.69/0.79, AL110 0.43/0.53, AL140 0.05/0.14, AL293 0.01/0.07 | Not mutually exclusive (DIRECNET). Close 2027-01-01 13:59Z. Expected expiration 2027-04-01. Settlement source: the CRS status table. Mostly 200-lot DLP quotes. AL110 is the only toss-up. Settlement can wait for `exp` (Apr 1): plan the exit (a fresh forecast at the bid once the Dec 11 deadline has resolved the ladder) rather than relying on settlement. |
| KXNUMSHUTDOWNS-27JAN01 | T2-T5 | Seen in search (period "in 2026"). Read the rules first, because the T-ladder may mean "exactly", not "at least". |
| KXGOVTSHUTDOWN-26DEC12 | 0.22/0.23 | Rules: partial shutdown at 10:00 AM ET on Dec 12, 2026. **Currently excluded:** metadata dates to 2026-09-22, so progress to min(close, exp) is about 0.86 and it closes in under 14 days. |
| KXGOVTSHUTLENGTH-27JAN01 | not quoted here | Seen in search ("Government shutdown next year?"). Read it with `get_event_odds` before forecasting. |

**Excluded: KXNUMSHUTDOWNS-27DEC31** (close 2028-01-01, expected expiration 2028-03-31). The engine holds
an expired forecast's position (see below), so any fill there would sit for about 16 months, far outside
the 21-day evaluation window. Do not forecast it. Apply the same test to every new event: skip anything
whose min(close, exp) is more than about 30 days away.

## Forecast JSON (written every shift, through `python3 scripts/submit_forecast.py <BOT> <file>`)

Input file. At most 20 items. `why` is at least 20 and at most 400 characters. Every item needs at least
one http source. p is clamped to [0.03, 0.97].
```json
{"forecasts": [
 {"id": "K:KXSTOPGAPLEN-27JAN01-AL110", "p": 0.44, "conf": 0.4,
  "why": "RULES: >=110d after Dec 11 = through >=Mar 31 2027; 0 if no CR before Jan 1; earliest end date. RC: first-CR-of-FY durations FY1999-2012 (CRS RL32614) median 31d, 2/14 full-year; base 0.35; +0.4 logit: <cal fact>; mkt mid 0.48; progress <p>",
  "src": ["https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html"]}
]}
```
The numbers are illustrative, not a forecast. The engine stamps `asof` and sets `expires` to at most
asof + 6 h. **Refresh every shift.** An expired forecast does **not** sell anything: the ForecastTrader
HOLDS the position and stops buying (engine/forecast_trader.py, "expired: hold, never add"). The only
exits are a fresh forecast whose side probability is more than 1c below the bid (`edge gone`, sold at
the bid) or a fresh forecast that flips side (`view flipped`). To leave a position, publish a fresh
forecast at or beyond the bid; to keep it, refresh the forecast. Anything you stop covering is held to
settlement.

## Sources (URLs opened for this brief)
- CRS RL32614, Duration of Continuing Resolutions in Recent Years:
  https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html
- CRS RS20348, Federal Funding Gaps: A Brief Overview (2025-12-18):
  https://www.everycrsreport.com/files/2025-12-18_RS20348_5a6d658a2c85f7cce62d05d4655dc13bf3c5031f.html
- Kalshi public reads: KXSTOPGAPLEN-27JAN01 and KXNUMSHUTDOWNS-27DEC31 (`get_event_odds`; the latter is
  now excluded, see above),
  KXGOVTSHUTDOWN-26DEC12 (`get_market`), and a "government shutdown" search.
- **Not opened (blocked by the fetch permission prompt):** https://www.congress.gov/crs-appropriations-status-table/2027,
  which is the KXSTOPGAPLEN settlement source. Open it on the first shift.

## Kill condition (pre-declared)
- **(a) Brier.** After 30 resolved forecasts, the bot's Brier is no better than the market mid's Brier at
  forecast time. This is the fund rule.
- **(b) P&L.** After 40 fills or 45 days, whichever comes first, edge at fill vs outcome is below +1c per
  contract net of fees, or net P&L is below 0.
- **(c) Hygiene.** More than 20% of forecasts were made at progress above 0.5, or with mid outside
  0.20-0.80. Fix the process and restart the sample.
- **Independence.** Report independent subjects next to the forecast count. Thirty forecasts on one CR
  are one outcome.
