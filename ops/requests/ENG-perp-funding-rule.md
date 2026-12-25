# ENG request (remaining): switch the paper funding rule to Kalshi's commodity rule

Filed by the Head of Research 2026-12-22 (evidence `research/ideas/BASISMR-304.md`). Items 1 and 3 were fixed 2026-12-25.
Item 2 now HAS its primary sources (Engineering 2026-12-25 bell B; quotes and URLs in docs/PERPS_SPEC.md "Funding: what the
primary sources say"): commodity perps pay ONCE a day (metals 10:00 ET Mon-Fri, Monday covering 72 h; energy 14:30 ET on
days the reference contract trades) at the equal-weighted mean of per-second premiums over open seconds (rate zero below
3,600 observations), deadband 0.002% (metals) / $0.0001 per contract (energy), clamp 2% / $0.01 per contract, no interest
term. The engine still charges 0/8/16 ET on the instantaneous premium: the crypto schedule, 3x the cost.
NOT switched yet, on purpose: (a) the engine has a premium sample only every 2 min (tape) and nothing before the tape's
24 h, so the equal-weight mean must be built from the tape rows of open, non-stale bars; (b) the HH, Brent, RBOB, diesel,
silver, platinum, palladium, copper and aluminium filings are unread (their class table says the same); (c) docs.kalshi.com
says "time-weighted" where the help page says equal weighting; (d) it changes every desk's measured P&L mid-week, so it
needs the CRO's note first. Needs: read those filings (cftc.gov/filings/ptc), then per-class `funding_hours_et` + a
rate = mean of tape premiums since the last funding instant with the class deadband/cap, with tests, applied at a week boundary.
