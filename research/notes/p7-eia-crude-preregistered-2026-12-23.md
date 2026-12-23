# P7: KXEIACRUDEW-26DEC23 pre-registration before the 12-23 15:30Z EIA print (PM P7, 2026-12-23 01:15Z)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/ or tests/ touched; no orders, no account tools.

## Inputs (all public, all dated before the print)
- Last EIA commercial level (week ending Dec 11): 422.5M bbl (P7 note 2026-12-21 sec. 3).
- API estimate for the week ending Dec 18 (released Tue 12-22 ~21:30Z): **+2.484M bbl** build. Seen in four independent
  headlines from the 12-22/12-23 web search (econotimes "U.S. Crude Stockpiles Rose by 2.484 Million Barrels, API
  Estimates", tokenpost, finscans, seekingalpha "rose 2.5M barrels last week, API says"). Their page bodies were not
  opened; the figure rests on the headlines agreeing.
- Kalshi quote read 01:09Z (public get_market): KXEIACRUDEW-26DEC23-T422 yes bid 0.50 (1 lot) / ask 0.83 (15 lots), last 0.65,
  volume 18.55 lots. Stale and tiny: not a price anyone can trade size at.

## Forecast, frozen now
- Change = beta x API + noise. beta is NOT measured here (no API/EIA history in the repo); I use beta 0.4 and residual sd 4.0M as
  judgement, the last miss (EIA -2.07 vs API +1.43) being a 3.5M gap in this range.
- Mean level 422.5 + 0.4 x 2.484 = 423.5; sd 4.0. P(level > 422) = 0.65, P(> 424) = 0.45, P(> 420) = 0.80.
- Against the last trade 0.65 on T422 the model has zero edge, and the quote is a 33c-wide book. **No bot, no trade.**

## Scoring (12-23 15:30Z)
Record the first-published EIA commercial level. Falsified as a model only if the level is outside 423.5 +- 8 (2 sd), and then it
still proves nothing on one print. Needs >= 8 weeks of (API, EIA) pairs to estimate beta; INVENTORY-704 next step 2 stands.

## Side observation, not a claim
GazeWire headline of 12-22 puts the SPR at 259.4M, inside the 259-260 pre-registration of 2026-12-21. It is a headline of
unknown source; the EIA Table 1 print on 12-23 is the score, not this.

Sources: https://econotimes.com/U-S-Crude-Stockpiles-Rose-by-2-484-Million-Barrels-API-Estimates-1789029 ,
https://seekingalpha.com/news/4685984-u-s-crude-stockpiles-rose-2_5m-barrels-last-week-api-says ,
https://finscans.com/news/2026/12/22/wti-rallies-to-8391-as-geopolitical-risks-outweigh-248m ,
https://gazewire.com/energy-climate/oil-gas-petrochemicals/us-crude-stocks-jump-2-5-million-barrels-as-spr-nears-operational-floor
