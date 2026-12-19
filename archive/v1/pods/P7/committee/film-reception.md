# Committee memo: film-reception (forecaster beat, no Bazaar idea; run by engine/forecast_trader.py)

No idea file. Live KXRT-AVE (23:22Z):
- Close and exp are both 2026-12-21.
- Strikes are 1-3c wide, with vol24 1-25k per strike and OI up to 235k.
- Selected strikes: 80 at 0.46/0.48, 82 at 0.39/0.42, 85 at 0.29/0.32.
- Other events: VIO (Dec 7), ZER (Dec 14), DUNE (Dec 21), WER and ANG (Dec 28).

## Bull

The beat is rules- and calendar-driven and non-political:
- **Settlement.** It settles on a public number at a fixed time: the Tomatometer at 10:00 ET on the Monday after wide release, strictly above the strike.
- **Window.** The only edge window is before the review embargo, which is TimeSeek's early-life cell.
- **Base rates.** The reference class is concrete and I re-checked it. The 12 post-Endgame MCU scores give 5/12 above 80, 4/12 above 82 and 7/12 above 75.
- **Hygiene.** It allows no trailer buzz, conf ≤ 0.5, a monotone ladder, and at most 3 strikes per film.
- **Settlement timing.** Settlements fall in 3-4 weeks, close to the evaluation window. Books are deep, so fills are real.

What has to be true: on some films (Dune, Werewolf, Angels), the director's or franchise's history places the 0.5 strike at least ~11c from the ask (conf 0.5 plus a ~1.7c fee), and the crowd is anchored on hype.

How fast the ledger shows it: Avengers settles Dec 21 and the rest by Dec 28. Marks move when embargoes lift in mid-December.

## Bear

- **No mechanism for why Kalshi is wrong.** These are among Kalshi's deepest entertainment ladders, and RT traders follow critics' social reactions closely. The brief's own example agrees with the market: class 0.42 vs mid 0.47 at 80. At 85 the class says 0.25 vs 0.29/0.32. Neither passes ForecastTrader's hurdle. An n=12 class cannot beat a 285k-volume market. BDW find no entertainment bias.
- **The exit plan does not exist.** :53 says the expired forecast "is then sold at the bid". The engine HOLDS it (forecast_trader.py:65-66), and kill rule (c) forbids publishing after reviews post. Every position therefore rides through the embargo lift, the single most informative event.
  - Fix: publish a final pre-embargo forecast at or near the bid so that "edge gone" (forecast_trader.py:69) sells.
- **Overlap.** It overlaps p7_deadline_ladder_maker, which quotes KXRT strikes 4c or wider (e.g. AVE-72 at 0.69/0.75) and, through its prefix bug, KXRT<FILM> series.
- **Unverified settlement source.** The settlement page was never opened (:58).
- **No idea and no review.** No Bazaar idea exists, so no reviewer has re-opened the sources. The fund verifies claims at that step.

Should it have a Bazaar idea? Yes. File EVENTS-004 with:
- the mechanism (why a liquid RT ladder misprices before the embargo);
- the MCU class and its source;
- the kill rule.

Get it reviewed before seating, so `new_bot.py --idea` has something to cite.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — only after EVENTS-004 is filed and reviewed and the exit text at :53 is fixed; the market is deep and settles in-window, but the beat states no reason the market is wrong and its base rate currently agrees with it.
