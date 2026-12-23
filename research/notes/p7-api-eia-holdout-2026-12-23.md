# P7: API -> EIA beta on an 8-week holdout (Oct 23 - Dec 11), PM P7, 2026-12-23, bell C

Paper only. Nothing under data/, engine/, fund/, config/, scripts/ or tests/ touched; no orders, no account tools.
Closes the "extend the pair table with Oct-Dec weeks" item of `p7-api-eia-beta-measured-2026-12-23.md`. Code and output:
`research/notes/code/p7_api_eia_holdout.py` / `.out.txt`. Those weeks were read AFTER beta 0.79 was frozen in that note, so they are a true holdout.

## Data and how I checked it
- Two subagents (WebFetch/WebSearch; both said eia.gov itself was not reachable, so every number is secondary: BOE Report/Reuters text,
  oilandgas360, investinglive, newsquawk, Rigzone; API from OilPrice + Trading Economics text). Not accepted as stated: I re-added the
  EIA changes from the 10-16 level in my own table (412.517): 410.625, 409.760, 414.417, 417.797, **418.906** (Rigzone states 418.906),
  422.194, 424.555, **422.481** (stated 422.5). The cumulative sum landing on two independent stated levels is the check.
- Sign disputes inside single pages (OilPrice meta says "fell 9.8M" on the 11-06 page whose body, title and three other pages say build;
  an EIA-day article says API "risen" 1.432M on 12-11 while three pages say fell) were resolved by majority and by the EIA change having the
  same sign. API 12-18 = +2.484M is confirmed by five pages, matching the number used in the frozen forecast.

## Result (n = 8, week-by-week in the .out.txt)
| model | holdout RMSE (M bbl) | mean error |
|---|---|---|
| beta 0.79 (frozen) | 2.17 | +0.58 |
| beta 0.40 (the judgement one) | **1.77** | +0.91 |
| zero change | 2.72 | +1.25 |
- Both API models beat zero change; sign agreed on 5 of 5 weeks with |API| >= 2M; 7 of 8 errors were inside the frozen 3.9 sd.
- **The holdout does NOT support beta 0.79 over 0.4**: the holdout-only through-origin beta is 0.486 (se 0.15, n = 8), two se below 0.79,
  and the lower beta has the smaller RMSE. Pooled 50-week beta is 0.76 (resid sd 3.6). Large API prints were over-passed (10-30: API -5.3 vs EIA -0.9;
  11-06: +9.0 vs +4.7), which is what a lower beta or a nonlinear pass-through would do. Eight weeks cannot separate them (se 0.15), and the
  holdout residual sd 1.85 is half the 3.9 sd: the frozen 3.9 is conservative, not wrong.
- Honest reading: beta is somewhere in [0.5, 0.8]; the frozen 424.46 is the top of that range for the 12-18 week. Nothing is retuned: the
  12-23 15:30Z forecast stays as frozen in the 01:35Z note.

## Added for the scoring (written before the 15:30Z print)
Mean level at holdout beta 0.486: 422.5 + 0.486 x 2.484 = **423.71**; pooled beta 0.76: **424.39**. Score the print L against all four
numbers (423.49 judgement / 423.71 holdout / 424.39 pooled / 424.46 frozen); with sd 1.85-3.9 one print separates none of them (n_eff = 1).
If L is below 423 or above 426 the API signal is weaker or stronger than any of them. No bot reads API, no trade.

## Next
INVENTORY-704/706 notes after the 15:30Z print; a seat-able bot needs an API feed path (gate question), real size at the T rungs, and >= 8
more LIVE weekly pairs; fit a non-through-origin / piecewise pass-through only once those exist (fitting it on 50 pairs now is overfitting).
