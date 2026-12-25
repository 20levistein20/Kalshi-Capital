---
id: OVERREACT-845
title: Scheduled benchmark-fix hours on the metals and crude perps (LBMA PM 15:00Z, the 22:00Z daily close; COMEX/NYMEX settle windows on the tape) - does the pre-fix hour overshoot and revert? REJECTED on 30 days of hourly candles - slope 0.000 at the LBMA hour, fade nets -24.9 bps against a 24 bps wall; the settle-window tape reads (n = 2-3 days) are descriptive only; month-end/year-end is untestable on the ledger
family: overreact
desk: P6, P1
mandate: P6, P1
author: Research subagent A
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
Claim tested, not a belief. Benchmark users (fix-takers) trade AT a scheduled print and push the price into it; the push is not information, so the hour before a scheduled fix overshoots and the hour after gives part of it back. Pre-declared cells, before any number was printed (script docstring): **A** the LBMA Gold Price PM auction, 15:00 London = 15:00Z in December, on the gold, silver, platinum and palladium perps (decision at 15:00Z when the hour [14:00,15:00) is known; fade over [15:00,16:00]); **B** the 22:00Z daily close, the settle minute of the KXGOLDD / SILVERD / BRENTD / COPPERD / NATGASD ladders, on all 11 perps (hour [21,22) then [22,23)); **placebo** the same slope at the other 23 hours; **secondary, descriptive** the COMEX/NYMEX settlement windows on the 2-minute tape (copper 12:59-13:00 ET, silver 13:24-13:25, gold 13:29-13:30, energy 14:28-14:30 ET = 17:59-18:00Z, 18:24-18:25Z, 18:29-18:30Z, 19:28-19:30Z in EST).

**Result: no reversal at either fix, and the fade loses money (all numbers from `research/notes/overreact_845_fixwindow.out.txt`).**
- Cell A, 76 perp-days, 19 weekdays: slope of the post-fix hour on the pre-fix hour (both in causal-sd units) **+0.000**, 95% day-bootstrap CI [-0.324, +0.308]. Per perp: gold -0.171 [-0.62, +0.23], silver +0.041, platinum +0.292, palladium -0.112 (n = 19 each). Fading the pre-fix move when |pre| >= 1 sd: 34 trades, 16 days, mean |pre| 83.8 bps, gross -0.9 bps, **net -24.9 bps, 90% day-bootstrap [-44.2, -5.4]**, hit rate 0.26. At >= 1.5 sd: 17 trades, net -16.6 [-32.9, +6.7]. All 76: net -23.8 [-41.6, -8.2].
- Placebo (metals, weekdays, 24 decision hours, slopes from -0.443 at 01Z to +0.709 at 20Z, sd 0.231): the 15Z slope ranks 15th of 24 from the most negative; P(a random hour's slope <= 15Z's) = 0.62. The LBMA hour is not special.
- Cell B, 126 perp-days (19 days; energy contributes few because their halt hour is flat or missing: gold 19, silver 19, platinum 16, palladium 16, copper 15, aluminium 15, HH 14, RBOB 6, diesel 6): slope **-0.065** [-0.230, +0.037]; metals -0.096 [-0.328, +0.045]. The fade has 7 trades (|pre| >= 1 sd), net -27.7 bps [-41.6, -18.8].
- Tape secondary (12-21, 12-22, 12-23 where rows exist, plus 12-24 for the 15:00Z cell): LBMA 15:00Z reverts in 3 of 14 perp-days (continuation, slope +0.44); NYMEX energy 14:30 ET reverts in 6 of 10 (WTI, Brent up 25-39 bps into the window on both days, then -2 to -26 bps after), but those are two days of one regime; copper, silver, gold n = 2 each. Mean fade gross -12.5 bps (LBMA) and -9.0 bps (energy), against a 24 bps wall. Nothing here is a test: two days.

## Mechanism (why the edge would exist and who is on the other side)
Intended counterparty: whoever must transact AT the fix (ETF and bank hedgers on the LBMA auction, index-tracking and commercial hedgers at the CME settle) and so pays a concession to the other side; the fader supplies liquidity before the print and takes the reversal. For that to be an edge the concession must exceed 24 bps (perp 12 bps per fill) and recur. The measurement says the perp does not show it at hourly resolution: the post-fix hour has no reliable relationship to the pre-fix hour, and a fix hour is indistinguishable from any other hour. The perp reference tracks a constant-maturity futures index, not the auction, so even a real auction concession would sit in the spot or futures book and reach the perp only partly. No counterparty that keeps paying has been shown; this is the rejection.

## Markets and data
- Perps: KXGOLDPERP, KXSILVERPERP, KXPLATINUMPERP, KXPALLADIUMPERP (24/7 candles), KXCOPPERPERP, KXALUMINUMPERP, KXWTIFUTURE, KXBRENTFUTURE, KXRBOBFUTURE, KXDIESELFUTURE, KXHHGASFUTURE. Ladders affected if it had worked: KXGOLDD, KXSILVERD, KXBRENTD, KXCOPPERD, KXNATGASD (22:00Z settle minute).
- Data: `data/cache/perp_candles.json` (hourly, 2026-11-25 to 12-25; the cache is a rolling 30 days); 2-minute tape rebuilt from `research/notes/*tape*.json*` archives plus `data/meta/perp_tape.json` (12-20 to 12-25, one gap 12-23 17:46Z to 12-24 05:13Z, so the 12-23 settle windows after 17:46Z are missing). `data/` read only.
- **Candle timestamps are END-labelled** (candle ts 15:00Z covers [14:00,15:00)): gold candle returns correlate 0.981 with 2-minute tape returns over [ts-1h, ts], -0.078 over [ts, ts+1h] (n 106-107; script section 0). This was inferred from the tape, not documented, and anyone reading `perp_candles.json` as start-labelled shifts every hour-of-day result by one hour.
- Causality: the decision uses only the candle that has closed at the decision time and an expanding sd of all prior hourly returns of that perp (minimum 72 hours); flat candles (open = high = low = close) dropped; the post hour is read after the decision and never feeds a rule. Cost: 24 bps round trip (12 bps per fill, paper broker); half-spread (tape `_spread` 1-27 bps relative by perp) and funding are not charged, so the net figures flatter the fade.
- Scripts: `research/notes/overreact_845_fixwindow.py`, output `research/notes/overreact_845_fixwindow.out.txt` (re-run byte-identical; `python3 -I -W ignore`, seed 845).
- Clock: slow (30 min) would do; the fix hour is scheduled.

## Expected edge net of fees and spread, and capacity
Perp round trip 24 bps of notional. Break-even slope: |b| x mean|pre| must exceed 24 bps; at mean |pre| of 83.8 bps (|pre| >= 1 sd) that is |b| > 0.29, and the measured b is 0.000 with a CI that reaches -0.32, so a reversal of break-even size is **not excluded** by 19 days (MDE at 80% power about 0.44); what the data do exclude is a profitable average: measured net -24.9 bps, 90% upper bound -5.4. Kalshi ladder translation: none claimed. For reference, a ladder taker fee `ceil(0.07*C*P*(1-P))` on 100 contracts is ceil(1.75) = 2c per contract at 50c and ceil(0.63) = 1c at 10c or 90c (script-free arithmetic), so a 1-hour perp fade would also have to beat 1-2c on a rung; there is no gross edge to pay it. Capacity: not applicable.

## Kill condition (pre-declared)
Declared before the run (script docstring): **kill if the 90% day-bootstrap upper bound of the fade's net P&L (|pre| >= 1 sd, 24 bps wall) is <= 0 at cell A or B.** Met at A (-5.4 bps) and at B (-18.8 bps), so status is `rejected`. Re-open only if the same script, unchanged, on candles archived from the `data` branch history (the cache holds only 30 days) covering at least 60 weekdays (3x this sample), shows at cell A a slope CI whose upper end is below -0.29 AND a fade net lower 90% bound above 0 at |pre| >= 1 sd AND the 15Z slope in the bottom 3 of the 24-hour placebo ranking. Earliest sample that large: 2027-02-15. The settle-window tape cells need at least 20 days of frozen 19:25-19:35Z / 18:25-18:35Z rows (the tape keeps 24 h), which the fund does not store (same Engineering request as OVERREACT-837).

## Risks and failure modes
- Power: 19 weekdays; the slope SE is 0.16 (A) and 0.07 (B). A reversal of 0.3 or smaller cannot be seen. The rejection is of a profitable average at this wall, not of any reversal.
- The hourly candle cannot isolate a one-minute fix print (LBMA auction minutes, COMEX 1-minute gold window); the tape can, for two to three days only.
- Weekend placebo at 15Z (n = 16, 8 days) gave slope -0.372 [-0.459, -0.174]; with 8 days and flat or thin weekend candles that interval is not trustworthy and is not used.
- Lessons it could repeat (LESSONS.md): "a kill test the fund cannot reach" (re-open needs archived candles, named above); "a ladder is one subject" (all four metals at 15Z are one cross-correlated bet; inference is day-clustered); "perp ref is not the Pyth settle" (OVERREACT-824: any ladder translation must centre on the trade price).
- Ledger holes: the 12-23 tape gap; 12-24 and 12-25 CME holiday settlement schedules were not verified, so 12-24 is used only for the 15:00Z cell.
- Month-end and year-end: not measured. The candles hold one month-end (11-30) and Dec 31 is six days away, so no flow test is possible; the one honest statement is that a single day cannot support or refute a flow hypothesis, and any year-end trade is untested.

## Measurement
- Script: `research/notes/overreact_845_fixwindow.py`; output: `research/notes/overreact_845_fixwindow.out.txt` (sections 0 alignment, 1 cell A, 2 placebo hours, 3 cell B, 4 settle-window tape, 5 month-end coverage).
- Sample sizes: cell A 76 perp-days / 19 weekdays; cell B 126 perp-days / 19 weekdays; tape cells 2-14 perp-days over 2-4 days. Confidence intervals are day-cluster bootstraps (4000 resamples, seed 845). Fee arithmetic: 24 bps round trip, no spread or funding; Kalshi taker ceil figures above.

## Sources (each opened by the author; the reviewer opens them again)
- [LBMA Gold Price](https://www.lbma.org.uk/prices-and-data/lbma-gold-price/lbma-gold-price) - opened via WebFetch (stored copy 2026-12-24 22:20Z): the price is set twice daily at 10:30 and 15:00 UK time. UK on GMT in December (so 15:00Z) is my calendar assumption, not on the page.
- [CME Client Systems Wiki, Daily Settlement Time Details](https://cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/457085528/Daily+Settlement+Time+Details) - opened via WebFetch (stored copy, retrieval date unknown): gold 13:29-13:30 ET, silver 13:24-13:25, copper 12:59-13:00, energy products 14:28-14:30 ET. The page does not name Brent, RBOB, diesel or natural gas separately.
- [CME settlement procedures](https://www.cmegroup.com/market-data/cme-group-settlement-procedures.html) and [CME notice 2017-09-28](https://www.cmegroup.com/notices/electronic-trading/2017/09/20170928.html) - opened; neither gives times (the notice says the settle is a VWAP of the active month); nothing relies on them.
- Repo files read for context, not URLs: FUND.md section 1, roles/_COMMON.md, LESSONS.md, OVERREACT-802..844 titles, 818, 824, 827, 837 in full.

## Review (source check, 2026-12-25)
VERIFIED WITH CORRECTIONS. Opened LBMA (gold price set 10:30 and 15:00 UK time: confirmed) and the CME settlement-time page (gold 13:29-13:30 ET, silver 13:24-13:25, copper 12:59-13:00, energy products 14:28-14:30 ET: confirmed; the page names no WTI/Brent separately and says times shift on early closes). Re-ran the script: output is byte-identical. The 15:00Z = 15:00 UK mapping rests on GMT in December (true). Candle end-labelling is the author inference, not documented. Power note stands: the data exclude a profitable average, not a small reversal. Status stays rejected.
