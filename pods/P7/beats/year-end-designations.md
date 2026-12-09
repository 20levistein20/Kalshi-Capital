# P7 forecaster beat: year-end designations ("X of the Year")

**Idea:** EVENTS-002. **Method:** `research/notes/forecaster-method.md`. This brief narrows it.
**Written:** 2026-12-01 by the P7 developer. Kalshi reads below used only the connector's public tools.

## Beat
Picks made by a single designator's editors or jury:
- Merriam-Webster Word of the Year;
- TIME Person of the Year;
- The Game Awards Game of the Year (and other TGA categories, which are juried with a fan-vote component).

These resolve on one published decision whose timing the designator sets. The beat ends when the
season's picks are announced, mostly in December. After the Game Awards (Dec 10) and Word of the Year
(about Dec 15), fold whatever is left into the awards-season beat rather than idling. Do not forecast a TIME leg whose value hinges on an
election or another political horse race. Forecast the designator's habits, not candidates' popularity.

## Method
1. **Designator history first** (the reference class):
   - **Merriam-Webster.** Recent words were "democracy" (2003, the first), "authentic" (2023),
     "polarization" (2024, announced Monday Dec 9, 2024) and "slop" (2025, chosen by "human editors").
     The 2024 pick was described as data-driven (rises in lookups and usage). Each year M-W publishes a
     runner-up list of other stand-out words.
     - Base-rate questions: how often the winner was a word already circulating as a meme vs a
       news/lookup-spike word, and how often it was on any public pre-list.
   - **TIME.** From 1992 to 2023, 11 of 32 designations were groups, concepts or several people, and 21
     were single individuals.
     - KXTIME's rules make every person named, or pictured on a cover in a group designation, resolve
       YES. Legs are therefore not mutually exclusive, and a "group/concept" year can pay several legs.
   - **The Game Awards.** The 2026 GOTY nominees were picked by a jury of 160+ outlets. The winner adds
     fan voting (closing Dec 9), and the source does not state the weighting. Base rate: how often the
     most-nominated or best-reviewed nominee won GOTY.
2. **Inside view.**
   - Use the designator's own published shortlists and lookup notes.
   - Use official announcement dates.
   - Never use social-media popularity as evidence. It is what the market already prices, and
     Prediction Arena found that research volume did not help.
3. **Rules checklist (one line per event).**
   - Is the event mutually exclusive? KXWORDOFTHEYEAR and KXGAMEAWARDS are MECNET; KXTIME is not.
   - Is the field exhaustive? It is not for KXWORDOFTHEYEAR: a word that is not listed resolves every
     leg NO, and the listed mids summed to only about 0.56 on Dec 1.
   - How are multi-winner, group and cover cases handled? See KXTIME `rules_secondary`.
4. **Search budget, clamp and conf.**
   - Search budget: 4-7 searches per event.
   - Clamp p to [0.03, 0.97].
   - conf must be at most 0.5 unless the designator history gives n >= 20 comparable decisions.
   - Correct for yes-lean: would you give the same number to the NO phrasing?

## Market selection filter
- **Progress:** at most 0.25 of the market's life to min(`close`, `exp`), the same outcome time the P7
  quant bots use.
- **Mid:** between 0.20 and 0.80. Legs under 10c are NOT this beat's job: TimeSeek's easy tier was
  negative for every model.
- **Time to announcement:** at least 72 h to the announcement. The announcement is **not** `exp` here:
  KXWORDOFTHEYEAR-26DEC has close and exp 2026-12-31, but M-W announced on Dec 9, 2024 and Dec 15, 2025.
  The engine's own near-resolution check is 24 h to `exp` (it uses `exp` first and `close` only when
  `exp` is missing), so it will happily buy inside the announcement week: this 72 h rule is yours.
  - The 2025 Word of the Year went to AP as an exclusive ahead of the public announcement, so leaks
    move first.
  - If the announcement date is not known, assume the designator's usual week and stay 72 h clear of it.
- **Engine frame:** the leg must be in the engine frame (`bash scripts/sync_data.sh`). KXWORDOFTHEYEAR,
  KXGAMEAWARDS and KXTIME are in P7's `universe.series_by_pod` (config/fund.json), so their legs are
  scanned; series outside that list (KXFT, KXTIMECEO, KXTIMESATHLETE, KXGOOGLESEARCH) appear only with
  24 h volume >= 25 (near-dated) or in the daily far-dated discovery list.
- **Subjects:** one event is one subject. Make at most 3 legs per event per shift. In MECNET events,
  never push the sum of your published p above 1 across legs.

## Live series and tickers (verified 2026-12-01 ~22:53Z)

| Event | Status / prices | Notes |
|---|---|---|
| KXWORDOFTHEYEAR-26DEC | MECNET, 9 legs; close and exp 2026-12-31 15:00Z | Prices: larping 0.23/0.31, Agentic 0.09/0.13, Looksmaxxing 0.04/0.10; others 1-5c. Only larping is near the band. Books are thin (1-215 lots). |
| KXTIME-26 | Not mutually exclusive; close 2027-01-01 04:59Z, exp 2027-01-01 15:00Z | Prices: JAM (James Talarico) 0.28/0.29, deep book. Political figures, so apply the horse-race exclusion leg by leg. The rules_secondary multi-winner/cover clause was verified. |
| KXGAMEAWARDS-2026 | GOTY, MECNET | Ceremony 2026-12-10, so **inside 72 h from Dec 7 on: excluded from that point**. Other TGA events: KXGAMEAWARDS-BAD, -26CCY, -26BAG. |

## Forecast JSON (every shift, via `python3 scripts/submit_forecast.py <BOT> <file>`)
```json
{"forecasts": [
 {"id": "K:KXWORDOFTHEYEAR-26DEC-LAR", "p": 0.22, "conf": 0.35,
  "why": "RULES: MECNET, non-exhaustive (unlisted word -> all NO). RC: M-W picks 2003-2025, share chosen from lookup-spike words vs meme words; base 0.18; +0.2 logit: <shortlist fact>; mkt mid 0.27; progress <p>; >72h to announcement",
  "src": ["https://www.merriam-webster.com/wordplay/word-of-the-year"]}
]}
```
- The numbers are illustrative.
- The engine stamps `asof`, and each forecast expires 6 h later. Refresh every shift. An expired forecast
  is **held**, not sold: the ForecastTrader stops buying and keeps the position (engine/forecast_trader.py).
  It sells only on a fresh forecast whose side probability is more than 1c below the bid (`edge gone`)
  or that flips side. To exit before the announcement, publish a fresh forecast at or beyond the bid.
- `why` must be 20-400 characters, and each forecast needs at least one http `src`.

## Sources (URLs opened for this brief)
- Merriam-Webster Word of the Year page (2025 "slop", human editors): https://www.merriam-webster.com/wordplay/word-of-the-year
- PBS NewsHour on "polarization" (Dec 9, 2024; data-driven; runner-up list; "authentic" 2023;
  "democracy" 2003): https://www.pbs.org/newshour/amp/arts/merriam-websters-2024-word-of-the-year-polarization
- CBS News gallery of every TIME Person of the Year 1992-2023: https://www.cbsnews.com/pictures/time-person-of-the-year
- Gematsu, The Game Awards 2026 nominees (ceremony Dec 10; jury of 160+ outlets; fan vote ends Dec 9):
  https://www.gematsu.com/2026/11/the-game-awards-2026-nominees-announced
- Kalshi public reads: KXWORDOFTHEYEAR-26DEC (`get_event_odds`), KXTIME-26-JAM (`get_market`), Game
  Awards search.

## Kill condition (pre-declared)
- **(a)** After 30 resolved forecasts, Brier is no better than the market's at forecast time.
- **(b)** By 2027-03-31 or after 30 fills, net P&L < 0, or edge at fill < +1c per contract.
- **(c)** Any loss caused by a misread rule (multi-winner, exhaustiveness, cover clause) pauses the beat
  until the checklist is fixed.
- The sample is tiny: each event is one outcome. Report the independent events count beside every
  Brier figure.

## 2026-12-09 — early fold into the Grammys (PM decision, decisions.jsonl)
This beat had zero eligible legs on Dec 9, so P7-04 now also forecasts **Grammy legs only** (KXGRAMMY*,
KXGRAMMYCOUNT*, KXGRAMAOTY, KXGRAMBNA) under `beats/awards-season.md` (slots and rules, precursor class, clamp,
conf). Oscars and Golden Globes stay with P7-05. Grammy legs settle Feb 7-8, 2027: outside the 21-day window,
so exits are by fresh forecast at the bid, not by settlement. Same-artist legs (e.g. Ella Langley's SOTY and
her win-count ladder) are one subject and must stay coherent.
