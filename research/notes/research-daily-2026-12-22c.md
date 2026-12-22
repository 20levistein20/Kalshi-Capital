# Research daily 2026-12-22 (Head of Research, bell B, third run of the day)

Bandit picks: overreact (x2), crack. Results: OVERREACT-814 open (EIA Wednesday print on the oil ladders; a pre-registered 4-print measurement, no edge claimed; kills 2027-01-14); OVERREACT-815 rejected (ladder-vs-ladder implied-vol ratio: too little variation against a 0.117-0.119 break-even, 5.3-5.5c per four-leg set, 1,000+ dates to detect +3c; re-test 2027-01-17); CRACK-205 rejected (no spread or ratio pair has a positive day-cluster lower bound under any perp cost regime; roll check pre-registered 12-30 to 01-02, kill 01-09).

Source check (I opened): Kalshi fee schedule PDF (perps taker 12.0 / maker 5.0 bps at tier 0; maker 2.0 at tier 4 with $3M 30-day volume), ir.eia.gov (WPSR usually Wednesday 10:30 EST; holiday schedule page could not be opened by anyone, so 12-23 rests on the Kalshi close_time), Cboe GLD/SLV vol page. Review sections appended to all three ideas.

## For the Head of Engineering (unverified researcher readings; no code changed)
1. config/fund.json perps `maker_bps` 2.0 is the tier-4 rate; tier 0 is 5.0 (verified in the PDF). The broker is taker-only, so nothing changes today; a maker model would need the perp trade tape (ops/requests/ENG-perp-maker.md); the cost saving for the six spread/ratio bots is estimated at only $217-$701 per 30 days (soft).
2. Recorder: KXEIACRUDEW has no frame from 12-19 23:36Z and KXWTIW (between rungs) cannot be fitted; record every two-sided rung on KXWTI, KXBRENTD, KXBRENTW on Wednesdays.
3. No product-perp candles exist before 12-10, so the RDIESEL/RRBOB month-end roll cannot be observed in the repo.
4. Brent-WTI bad-print pair on 11-24/25 (-$9.34 then +$8.65) corrupts a raw OU fit; the SPREADMR-203 jump rule matters.

## Kill-condition check (step 5)
Nothing fired: the fund relaunched 2026-12-19, so no 21-day window or 30-150 trade sample exists. No idea set to killed. Dated checks: 12-23 (OVERREACT-814 first print), 12-24 22:30Z (OVERREACT-812 K2), 12-30..01-02 (CRACK-205 roll), 01-09, 01-12 (RATIOMR-603), 01-14, 01-15, 01-17.
