# P7 forecaster beat: film reception (Rotten Tomatoes score ladders)

**Idea:** no dedicated Bazaar idea exists. This beat follows the EVENTS family's selection rules (TimeSeek
early-lifecycle / toss-up cells) and `research/notes/forecaster-method.md`. The PM should file it as an
EVENTS idea before seating; see the report.
**Written:** 2026-12-01 by the P7 developer. Public Kalshi reads only.

## Beat
Tomatometer ladders on upcoming wide releases (series KXRT). Each event is one film, with "Above N" strikes. The rules settle on the Tomatometer at 10:00 AM ET on the Monday after wide release. The score must be strictly above the strike: a 75 resolves "Above 75" NO.

This beat is rules-driven and calendar-driven, and it is not politics. The edge is only **before the review embargo lifts**. After the first reviews post, the score is largely known, and the beat must stop.

## Method
1. **Reference class first.** Use the film's franchise, director and studio-slate Tomatometer history. Fit a distribution (mean, spread) and read the P(score > N) curve off it.
   - Example class: the 12 post-Endgame MCU films listed by /Film score 46, 47, 62, 63, 74, 78, 79, 82, 84, 91, 91 and 93.
   - That list gives 5 of 12 above 80, 4 of 12 above 82, and 7 of 12 above 75.
   - Name the class, its n and its date range in `why`. Add newer franchise entries only from an opened source.
2. **Inside view.** Allowed adjustments are:
   - the official release date and review-embargo date;
   - festival or premiere reception, but only if published before the embargo;
   - director track record.

   Never adjust on trailer buzz.
3. **Forecast the whole ladder consistently.** Your p must be non-increasing in N across the event. Forecast at most 3 strikes per event, chosen near the 0.5 point.
4. **Search, clamp and confidence.**
   - Search budget: 4-7 searches.
   - Clamp p to [0.03, 0.97].
   - Set conf ≤ 0.5. Franchise classes are small (n ≈ 10-30) and drift over time.

## Market selection filter
- **Lifecycle.** Progress ≤ 0.25 of the market's life to `exp`.
- **Embargo.** No reviews published yet. Check the embargo date. If reviews are out, the market is near-resolved: do not forecast.
- **Price.** Mid between 0.20 and 0.80, and at least 72 h to `exp`.
- **Volume.** KXRT ladders on tentpoles are liquid (thousands of contracts at the touch) and close within weeks. They usually pass the engine universe's 24 h volume filter, but check the synced frame anyway.
- **Subject.** One film is one subject. The quant bot `p7_deadline_ladder_maker` also quotes KXRT ladders when their spread is ≥ 4c. The subject cap is shared.

## Live series and tickers (verified 2026-12-01 ~22:54Z)
- **KXRT-AVE** (Avengers: Doomsday). Close and exp 2026-12-21 15:00Z. 15 strikes, 45-95.
  - Selected strikes: 77 at 0.60/0.61, 80 at 0.45/0.48, 82 at 0.40/0.42, 85 at 0.29/0.32.
  - Quotes are 1-3c wide with very deep books (open interest up to ~234k on "Above 95").
  - The ladder was monotone at read time.
- Other KXRT events seen: KXRT-VIO (closes Dec 7, so inside the window soon), KXRT-ZER (Dec 14), KXRT-DUNE (Dec 21), KXRT-WER (Dec 28) and KXRT-ANG (Dec 28).
- The event tickers carry no dates. Select markets by series in the engine; never select them by name.

## Forecast JSON (every shift, via `python3 scripts/submit_forecast.py <BOT> <file>`)
```json
{"forecasts": [
 {"id": "K:KXRT-AVE-80", "p": 0.42, "conf": 0.35,
  "why": "RULES: Tomatometer strictly >80 at 10:00 ET Monday after wide release. RC: post-Endgame MCU n=12 (/Film), 5/12 >80; base 0.42; 0 logit adj (embargo not lifted, no festival reviews); mkt mid 0.465; progress <p>; ladder p non-increasing",
  "src": ["https://slashfilm.com/1657286/mcu-movies-after-endgame-ranked-rotten-tomatoes"]}
]}
```
The numbers are illustrative. The 6 h expiry applies, so refresh every shift. If the embargo lifts mid-season, stop publishing; the expired forecast is then sold at the bid.

## Sources (URLs opened for this brief)
- /Film, post-Endgame MCU movies ranked by Rotten Tomatoes: https://slashfilm.com/1657286/mcu-movies-after-endgame-ranked-rotten-tomatoes
- Kalshi public reads: KXRT-AVE (`get_event_odds`, including rules_primary/secondary) and a "Rotten Tomatoes score" search.
- **Not opened** (blocked by the fetch permission prompt): https://www.rottentomatoes.com/m/avengers_doomsday, the settlement source. Open it on the first shift to confirm whether reviews are out.

## Kill condition (pre-declared)
- **(a)** After 30 resolved forecasts, Brier is no better than the market mid's at forecast time.
- **(b)** After 40 fills or 45 days, edge at fill is below +1c per contract net of fees, or net P&L is below 0.
- **(c)** Any forecast published after the film's first reviews posted is a hygiene breach. Fix the process and restart the sample.
- **Independence.** Strikes of one film are one outcome. Report independent films beside the forecast count.
