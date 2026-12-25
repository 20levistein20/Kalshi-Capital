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

Update 2026-12-25 bell F (Engineering): (b) is half done. The silver, platinum, palladium, copper and aluminium filings were read (summary and
caveats in docs/PERPS_SPEC.md): same terms as gold, per-MINUTE premiums, deadband 0.002%, clamp 2%, no 3,600-observation floor stated. The HH,
Brent, RBOB and diesel filings were NOT found (public perps metadata gives their caps and deadbands only; funding time unknown). Still open:
those four filings (needs a browser on cftc.gov/filings/ptc, KalshiEX dated about Nov 12-16 and Dec 7-10), the docs.kalshi.com time-weighted
vs equal-weight conflict, which silver/copper spec is live, and the CRO's note. Metals alone could be switched first at a week boundary
(Sun 23:59 UTC) with the tape mean; energy stays on the old rule until its filings are read.

Update 2026-12-25 bell B (Engineering): built, NOT wired (default behaviour unchanged, nobody's P&L moves). `engine/perps.py`: `weekday_instants(t0, t1, hour_et, minute_et)` (once-a-day ET instants Mon-Fri, DST-aware; Monday's window is the 72 h to Friday) and `commodity_funding_rate(premiums, deadband, cap, min_obs)` (equal-weight mean, deadband, clamp, observation floor), tests in tests/test_funding_commodity.py. `python3 scripts/funding_whatif.py` replays both rules on data/meta/perp_bars.json (open, non-stale 30-min bars; long side, bp of notional per ET day; 3-5 days): gold 9.5 -> 3.5, silver 3.5 -> 0.2, platinum 30.8 -> 8.5, palladium 27.0 -> 12.3, copper 5.1 -> 1.6, aluminium 19.2 -> 8.1; the sum over the six is 95 -> 34 bp a day, i.e. the paper engine charges metals longs about 2.2x-3.6x what the commodity rule would (silver 20x on a tiny base), with 30-minute bars standing in for per-minute premiums (a measurement of the size of the change, not the exact rate). Remaining before the switch: (1) CRO note (it raises every metals-holding desk's measured P&L at the week boundary), (2) energy filings (HH, Brent, RBOB, diesel funding time unknown, they stay on the old rule), (3) apply_funding needs the open/non-stale premium samples since the last instant (the bars or the tape are enough) and a per-class `funding_rule` config switch applied at Sun 23:59 UTC.
