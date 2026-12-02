# P7 forecaster beat: film and music awards season (nominations and winners)

Idea: EVENTS-002, which lists KXGRAMAOTY and award markets, split out as its own beat. Method:
`research/notes/forecaster-method.md`. This brief was written on 2026-12-01 by the P7 developer. It
uses public Kalshi reads only.

## Beat
Voting-body awards with published calendars and long precursor histories:
- Golden Globe nominations and winners;
- Grammy winners, including per-artist win counts;
- Oscar nominations.

These are designator-history questions with a fixed number of slots, not political horse races.

**Season calendar:**

| Event | Date | Source |
|---|---|---|
| Golden Globe nominations | Monday Dec 7, 2026 | Kalshi rules |
| 69th Grammys | Sunday Feb 7, 2027 | |
| Oscar nominations voting | Jan 11-15, 2027 | |
| Oscar nominations announced | Thursday Jan 21, 2027 | |
| Oscar ceremony | Mar 14, 2027 | |

## Method
1. **Slots and rules first.** The number of winners is fixed by the rules, so the probabilities across
   legs must sum to at most K:
   - Oscars: 5 nominees per category, 10 for Best Picture.
   - Golden Globes (84th rules): 6 nominees per film and TV category, 8 for Cinematic and Box Office
     Achievement. Nomination ties are broken by ranked-ballot points. A tie in the final vote can
     produce **two winners**.
   - Grammys: 8 nominees in Album, Record and Song of the Year and Best New Artist.

   **Count slots, not legs.** A co-directing (or co-writing) team shares ONE nomination slot, but Kalshi
   may list its members as separate legs: on KXOSCARNOMDIR-27, Phil Lord (-PHI) and Christopher Miller
   (-CHR) are two legs for one slot, and if the team is nominated both legs resolve YES. So:
   - give both members of a team the same p (they are nominated together or not at all);
   - when checking the slot count, count the team once: sum over slots = sum of p over legs, minus
     p of every extra member of a team;
   - a team listed as ONE leg (KXGGNOM-DIR26-JAMB, "Javier Ambrossi and Javier Calvo") is already one slot.

   Check the slot-counted sum of your published p across an event against K before submitting.
2. **Precursor reference class.**
   - For a nomination leg, find the historical hit rate of candidates with the same precursor profile:
     Globe nomination to Oscar nomination, guild nominations, festival prizes.
   - For a winner leg, find the hit rate of the precursor leader.
   - Name the class and its n in `why`.
3. **Inside view.**
   - Use only official shortlists, eligibility lists and dates. Examples are the Academy's shortlists
     and the Golden Globes' qualifying window of Jan 1 to Dec 31, 2026.
   - Do not use pundit buzz. The market already prices it.
4. **Search budget, clamp and conf.**
   - Use 4-7 searches.
   - Clamp p to [0.03, 0.97].
   - Set conf at 0.6 or above only with a precursor class of n >= 20.
   - Apply the yes-lean check.

## Market selection filter
- **Early in its life.**
  - Progress must be at most 0.25, measured to min(`close`, `exp`), which here is `exp`.
  - These markets have far `close` dates (2027-12-31) but near `exp` dates, for example 2027-01-21 for
    Oscar nominations and 2026-12-09 for Globe nominations.
  - The engine's ForecastTrader uses `exp` first and falls back to `close` only when `exp` is missing
    (`end = m.exp or m.close`), but its own cut-off is only 24 h before `exp`: the 72 h rule below is
    yours.
- **Mid between 0.20 and 0.80.** The 1-10c tail is excluded. It is P1's and the P7 de-vig bot's
  territory, and TimeSeek's easy tier is negative.
- **At least 72 h before the announcement or ceremony.** Nomination lists leak through trades in the
  final hours.
- **The leg must appear in the engine frame.** KXOSCAR* series are scanned through P7's
  `series_prefixes_by_pod` ("KXOSCAR", "KXGOLDENGLOBE", "KXGRAMMY"). **KXGGNOM, KXGGWINNER and KXGRAMAOTY
  match none of those prefixes**, so their legs enter only through daily discovery (24 h volume >= 150,
  top 400); check the frame before forecasting them. Engineering has been asked to add "KXGG" and
  "KXGRAMAOTY".
- **Overlap with the quant bot.** `p7_slot_devig` has been withdrawn (its overround was bid-ask width).
  Its replacement, `p7_nom_win_coherence`, trades locked YES-nominee + NO-winner pairs on these same
  events only when a winner leg is bid above its nominee leg's ask. The pod-level subject cap is shared,
  and one event is one subject. Keep to at most 3 legs per event per shift.

## Live series and tickers (verified 2026-12-01 ~22:53-22:55Z)
- **KXOSCARNOMDIR-27.** Not mutually exclusive, 27 legs, expected expiration 2027-01-21.
  - YES mids summed to about 5.43 for 5 slots, but that "overround" is bid-ask width on illiquid
    longshots: re-read 2026-12-02 03:37Z, the YES **bids** summed to 5.00, and 4.93 once the Lord/Miller
    team is counted as one slot. Do not treat the field as overpriced.
  - In-band legs: Fielder 0.63/0.64, Villeneuve 0.59/0.65, Wilde 0.49/0.51, McDonagh 0.49/0.50,
    Hamaguchi 0.34/0.35.
- **Sibling series seen:** KXOSCARNOMPIC (10 slots), KXOSCARNOMACTR, KXOSCARNOMSUPACTO,
  KXOSCARNOMSBANIMATEDF, KXOSCARNOMDOCU, KXOSCARNOMINTERFILM, KXOSCARNOMCIN.
- **KXGGNOM-SACTO26.** 11 legs, expected expiration 2026-12-09, nominations expected Dec 7.
  - YES mids sum to about 4.78 for 6 slots (the listed field is not exhaustive).
  - Only Domingo 0.24/0.26 is in band.
  - **Inside 72 h from Dec 4 onward: excluded then.**
  - Other events seen: KXGGNOM-COM26; KXGGWINNER-DACTR27, -DACTO27, -ANI27 and -SACTO27 (winners,
    Jan 2027).
- **Grammys.**
  - Winner events: KXGRAMAOTY-69 and KXGRAMMY-* (for example -ROTY69, -SOTY69, -POTYNC69).
  - Win-count ladders: KXGRAMMYCOUNT-07FEB27RAYE and KXGRAMMYCOUNT-07FEB27ROS, which close
    2027-02-14. RAYE leads with 11 nominations.

## Forecast JSON (every shift, via `python3 scripts/submit_forecast.py <BOT> <file>`)
```json
{"forecasts": [
 {"id": "K:KXOSCARNOMDIR-27-RYU", "p": 0.30, "conf": 0.45,
  "why": "RULES: 5 Director slots (Academy), Lord/Miller = 1 slot; bid sum 4.93. RC: directors of Cannes-competition winners nominated, n=<n>, rate <r>; base 0.28; +0.1 logit: <fact>; mkt mid 0.345; progress <p> to exp Jan 21; sum of my p in event <= 5",
  "src": ["https://press.oscars.org/news/98th-oscarsr-nominations-announced"]}
]}
```
The numbers are illustrative. The 6 h expiry applies: refresh every shift. An expired forecast is
**held**, not sold (engine/forecast_trader.py): the ForecastTrader stops buying and keeps the position;
it sells only on a fresh forecast whose side probability is more than 1c below the bid (`edge gone`) or
that flips. These positions settle 51-68 days out (Globe nominations Dec 9 aside), beyond the 21-day
maturity window, so plan exits with fresh forecasts rather than leaving positions to expire.

## Sources (URLs opened for this brief)
- Academy press release for the 98th Oscars nominations (5 nominees per category, 10 for Best Picture;
  announced Jan 22, 2026): https://press.oscars.org/news/98th-oscarsr-nominations-announced
- ABC, dates for the 99th Oscars (voting Jan 11-15, nominations Jan 21, ceremony Mar 14, 2027):
  https://abc.com/news/0346fd99-0415-425f-a09e-4bd26cb324d4/category/3590738
- Final rules for the 84th Golden Globes (six nominees; tie rules):
  https://goldenglobes.com/wp-content/uploads/2026/08/FINAL_84th-ANNUAL-GOLDEN-GLOBES-ELIGIBILITY-AND-CONSIDERATION-RULES_8_3_2026.pdf
- 6abc, 2027 Grammy nominations (ceremony Feb 7, 2027; RAYE 11; eight nominees in the general field):
  https://6abc.com/story/2027-grammy-nominations-announced-live-updates/20038587
- Kalshi public reads:
  - KXOSCARNOMDIR-27 and KXGGNOM-SACTO26, via `get_event_odds`;
  - Grammy, Golden Globe and Oscar searches.

## Kill condition (pre-declared)
- **(a)** Retire the bot if, after 30 resolved forecasts, its Brier score is no better than the market's.
- **(b)** Retire it if, by 2027-03-31 or after 30 fills, net P&L is below 0 or the edge at fill is below
  +1c per contract.
- **(c)** Pause it if the slot-counted sum of its published p across one event (a co-directing team
  counted once) ever exceeds the slot count K. That is a hygiene breach; fix it and restart the sample.
