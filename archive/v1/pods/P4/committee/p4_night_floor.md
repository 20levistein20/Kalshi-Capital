# Committee memo: p4_night_floor (WEATHER-002, "P4 pre-dawn window floor")

Gate: SHIP, hash 9f39674ad9d0c491 (matches), clock slow. Smoke: **0 fills in all three worlds**. Replay: 0 fills. Gate warning: "never traded in three synthetic worlds".

## Bull
The definitional mismatch is real and was verified in review: NDFD MaxT covers 07-19 LST, while the CLI day runs 00-24 LST. The bound the bot uses is valid: the settled max is at least any single hour's temperature. So P(YES) ≤ Φ((u+0.5−T)/σ) (:346) is a conservative fair, made more conservative by:
- a 1F bias haircut (:284, :339);
- σ = 2.5F at ≤8 h lead (:283, :336);
- trading only on flagged window days (:301-306, :333-335);
- trading only brackets at least 0.5F below the floor (:344).

Other strengths:
- **Forecast hygiene.** One entry per forecast refresh (:344, :360).
- **DST-proof window.** Fixed offsets.
- **Small size.** $20 per market as a Rookie (:288).
- **Fees.** At an 80c NO, the fee is 1.12c against min_edge 4c.

What must be true: on cold-advection nights the ladder still prices brackets ~3F below the pre-dawn forecast at ≥20c YES. Example: u + 0.5 = floor − 2.5 gives a fair of 0.16, so the NO ask must be ≤ 0.80. In addition, the short-lead hourly forecast must be calibrated to σ ≤ 2.5F.

How fast the ledger shows it: each trade settles within ~1.5 days. But the 25 traded city-days its kill test needs will likely take months.

## Bear
- **The mechanism drifted from the idea.** WEATHER-002 promises "no model contest" and an *observed* floor, acting from 00:00 LST on observations. The code never reads `obs_<city>`; its floor is a forecast (:336-339). After 00:00 LST, forecastHourly omits past hours, so the observed pre-dawn maximum the idea relies on is invisible to it (:332).
- **The observed case is already covered.** obs_floor's window starts at 00:00 LST. This bot's unique part is therefore a forecast-vs-ladder bet, the KA-008 pattern.
- **Calibration is assumed.** σ = 2.5 and bias = 1 are unmeasured; there is no archive.
- **Frequency.** It has never traded anywhere. Window days need cold advection, and Kalshi's own guide says weather traders use hourly forecasts, so the "anchored on the daytime High" counterparty is unproven. The 5-day idle rule will probably retire it before it trades.
- **Overlap.** Same NO, same low brackets, same city-day subject as obs_floor and tail_no_maker.
- **No conflict guard.** Unlike obs_floor (:175), it has no check on a high YES bid.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — the bound is sound and losses are tiny, but it is an unmeasured forecast bet that may never trade; seat it as measurement and let the idle rule or its kill test decide, or fold its window-day flag into obs_floor.
