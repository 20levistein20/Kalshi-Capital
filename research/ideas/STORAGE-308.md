---
id: STORAGE-308
title: A keyless EIA-history plus CPC-HDD forecast of the weekly storage change does not beat the consensus, so it cannot pick a side of the HH ladders or perp into a print (rejected, with a frozen forecast the ledger can score on Dec 23 and Dec 31)
family: storage
desk: P3
mandate: P3
author: researcher (Head of Research bandit pick, direction "storage")
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Tested and **rejected**: a forecast of the weekly Lower 48 storage change built only from keyless public data (EIA weekly stocks since 2014, the five-year average, CPC population-weighted heating degree days) predicts the surprise well enough to say which side of KXNATGASD/W or the HH perp is mispriced going into an EIA print, and the HH level after the print reflects the surprise. The falsification target was: forecast rms error at or below the Bloomberg-consensus surprise sd of 8.39 Bcf. Measured: 16.7 to 30.2 Bcf for the HDD model, 62.5 Bcf for the five-year-average baseline. Full numbers in `research/notes/storage-forecast-2026-12-22.md`.

## Mechanism (why the edge would exist and who is on the other side)
The only conceivable counterparty is a ladder quoter who prices the print at consensus or not at all. A public-data model can only win against them if it carries information the poll lacks. The poll (22 analysts, Bloomberg median) already uses the same weather and EIA history plus pipeline-flow data, and its measured error is 8.39 Bcf (mean absolute 6.35, 725 weeks, 2003-2017; OU Energy Institute report, Table 1). My model's error is 2 to 3.6 times that, so its gap to consensus is mostly my own noise, not information. Dec 17 gives the one consensus-measured release: draw 55 against 42 expected (surprise -13 Bcf, bullish), yet January futures fell 26c (3.897 to 3.637) on record output and milder forecasts; the surprise implies +1.5c to +5.2c at the published elasticities, i.e. 6% to 20% of the move's size and the wrong sign. The level after a print is set by weather and production news, not the storage surprise, which is exactly what makes a surprise-based trade uneconomic.

## Markets and data
- Kalshi: KXNATGASW-26DEC2417 (open, active; T3.199 live at 2026-12-22T07:41Z: yes bid 0.49 x211 / ask 0.52 x500, spread 3c), KXNATGASD (recorder: near-the-money median spread 3c, n = 672 rung-observations, 2026-12-20 to 22; W median 1c, n = 68), HH perp KXHHGASFUTURE (bid 0.3297 / ask 0.3298, reference 0.3316, 24h notional $1.51M). No Kalshi market settles on a storage number (STORAGE-305 census).
- Data: EIA weekly stocks 2014 to 2026-10-16 (dnav table, opened), weeks Oct 23 to Dec 11 (natgaschart.com, third-party), CPC population-weighted CONUS daily HDD for 2026 only (2024 and 2025 files refused), n = 26 weeks with HDD (16 in winter 2025-26, 10 in fall 2026), 166 winter weeks for the naive baselines over seven winters.
- Clock: slow (30 min) is enough; the forecast is made the day before a print.

## Expected edge net of fees and spread, and capacity
- Forecast quality (Bcf rms vs actual): same week last year 81.1; five-year average 62.5 (winters 2019-20 to 2025-26, n = 166); five-year average plus last-two-week miss 73.5; HDD model H1 leave-one-out 26.3, expanding-window 30.2; HDD >= 80 subset (post-hoc) LOO 16.7. Consensus sd 8.39. Ratio 2.0x to 3.6x.
- Cents per Bcf at $3.316 (stocks 3,756): Halova as cited in STORAGE-305 (not re-opened; refused) 0.212c; Gay et al 2009 as quoted in the OU report 0.115c; OU Table 2 coefficient -1.005 per sd read as percent (units not stated, ASSUMED) 0.397c.
- Ladder cost: taker fee 0.07 x 0.52 x 0.48 = 1.75c plus half-spread 1.5c = 3.25c per contract held to close; ladder density 0.0238 per cent at sigma 16.7c (vol 0.62 ASSUMED from STORAGE-305). Break-even unpriced move 1.36c per MMBtu = 6.4 Bcf (3.4 to 11.8 across the three elasticities).
- Net edge if a fraction kappa of my forecast minus the public forecast (-116 vs NGI -101 = -15 Bcf) is real information: kappa 0.1 / 0.3 / 0.5 gives -2.5 / -1.0 / +0.6c (Halova), -2.8 / -2.0 / -1.2c (Gay), -1.8 / +1.0 / +3.9c (OU-assumed). Break-even kappa 0.43 / 0.79 / 0.23. A forecast with 2 to 3.6 times the consensus error cannot carry kappa that high against an efficient poll (kappa near 0): expected net edge about -3c per contract. Capacity: $0; nothing to trade.

## Pre-registered forecasts and kill condition (dates and sample size)
Made 2026-12-22 from stocks through the week ending 2026-12-11 and CPC HDD through 2026-12-18. Error = EIA first release minus forecast. Coefficients frozen (do not refit): H1 = 176.0982 - 1.8258 x HDD_week (primary), H1hw = 218.1308 - 2.0778 x HDD_week, HDD = CPC population-weighted CONUS, Saturday to Friday sum.
- **Wed 2026-12-23 12:00 ET (17:00Z), week ending Dec 18, HDD observed 160: H1 -116, H1hw -114, H3 -106, N2 -98, N1 -168; public NGI forecast -101.**
- **Thu 2026-12-31 (date and time UNVERIFIED), week ending Dec 25: H1 = 176.0982 - 1.8258 x HDD; ex-ante with ASSUMED HDD 160: -116 (130: -61, 190: -171); N2 -118, N1 -37.** Score it again with the realised CPC HDD for Dec 19-25.
- Rejection stands unless, over the eight scored releases Dec 23 to Feb 11 2027 (EIA dates to be checked on the schedule page), frozen H1 or H1hw with realised HDD has rms error <= 10 Bcf AND beats the NGI published forecast on the same releases AND a poll consensus is attached to each release so kappa can be estimated. Even then only a probe-size paper trial, not seating (n = 8 cannot show kappa below 0.4). If rms after 8 releases is >= 15 Bcf, close the storage-forecast direction for good.

## Risks and failure modes
- Sample: HDD exists for one winter plus fall 2026 (26 weeks); the 2024 and 2025 CPC files could not be opened, so "two winters" holds only for the naive baselines (seven winters), not the HDD model. The 16.7 figure is a post-hoc subset and the H3 variant was added after seeing residuals (forking paths, flagged).
- Data: the EIA table copy and the `ir.eia.gov` copy disagree in levels by 11 to 27 Bcf for Dec 2025; weeks after Oct 16 2026 come from one third-party page; my five-year average is 8 to 11 Bcf less negative than EIA's and NGI's published one.
- The consensus 8.39 Bcf is 2003-2017 all-season; winter consensus error may be larger (Dec 17: 13 Bcf), which would narrow but not close a 17 to 30 Bcf gap.
- Lessons it could repeat: "an edge several times the usual is a stale input" (P3-01): the signal here is the gap between two noisy forecasts, not a measured edge; "decision time is when the answer becomes knowable" (P1-01): the Dec 23 print is Wednesday noon ET, not Thursday 15:30Z (the P3-01 gate code still keys Thursday); "outside evidence" lesson: takers lose on Kalshi on average, so a taker entry needs a measured edge, not a conjecture.

## Sources (each opened by the author; the reviewer opens them again)
- [EIA Lower 48 working gas weekly table](https://www.eia.gov/dnav/ng/hist/nw2_epg0_swo_r48_bcfw.htm) - 2010 to 2026-10-16 weekly stocks; e.g. 2025-12-26 3,364, 2026-10-16 3,644 (stored copy 2026-10-25).
- [natgaschart.com storage reports](https://natgaschart.com/storage-reports) - weeks ending Oct 23 to Dec 11 2026: +80, +77, +61, +20, -24, -24, -23, -55; stocks 3,756 on Dec 11 (stored copy 2026-12-21 12:34 UTC); [Dec 17 report page](https://natgaschart.com/storage-reports/2026-12-17-weekly-natural-gas-storage): five-year-average change -105, stocks 219 Bcf above the five-year average.
- [CPC population-weighted daily HDD 2026](https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/2026/Population.Heating.txt) - CONUS row; Dec 12 to 18 values 22, 22, 20, 20, 25, 26, 25 (stored copy 2026-12-21 00:42 UTC).
- [OU Energy Institute, Price Reactions report](https://www.ou.edu/content/dam/price/energy%20institute/news/PriceReactions-August%202018.pdf) - Bloomberg consensus 2003-2017: surprise sd 8.39 Bcf, mean absolute 6.35, 22.3 analysts; Table 2 coefficient -1.005 (t -15.51, n 725); quotes Gay et al.: +1% surprise, about -1.3% futures.
- [Energy Edge, 12-17-2026 storage report](https://energyedge.com/natural-gas-weekly-storage-report-12-17-2026/) - estimates -41, -42, -43, -43 vs actual -55; January futures 3.897 to about 3.63.
- [The Company Chronicle, Dec 17 2026](https://thecompanychronicle.com/story/natural-gas-storage-55-bcf-draw-futures-fall-december-17-2026) - expected -42; futures -26c (-6.7%) by 10:45 ET, selling began before the print; record output 115.44 Bcf/d, warm forecasts to Jan 1.
- [NGI, Winter finds another gear (2026-12-21)](https://naturalgasintel.com/news/winter-finds-another-gear-but-natural-gas-storage-surpluses-keep-growing/) - NGI forecast -101 Bcf for the week ended Dec 18, five-year average -109, year-ago -166; release Wednesday noon ET.
- [Price Group energy report (2026-12-21)](https://blog.pricegroup.com/2026/12/21/have-yourself-a-little-bit-of-oil-the-energy-report-12-18-2026-2) - January NG $3.520; report moves to Dec 23 noon ET.
- Not re-opened (refused twice): Halova, Kurov and Kucher 2013 at skidmore.edu, used only as cited by STORAGE-305. Not opened: CPC 2024 and 2025 HDD files, EIA schedule and report pages (refused when typed).
- Ledger and connector: `data/snaps/2026-12-20..22` (108 frames, KXNATGASD/W rung spreads), `data/cache/perp_candles.json` (Dec 3/10/17 HH candles), connector `get_market` KXNATGASW-26DEC2417-T3.199 and `search_perps_markets` KXHHGASFUTURE at 2026-12-22T07:38-07:41Z.

## Review (source check, 2026-12-22, Head of Research)
REJECTION UPHELD; sources VERIFIED WITH CORRECTIONS. I opened https://www.eia.gov/dnav/ng/hist/nw2_epg0_swo_r48_bcfw.htm (stored copy retrieved 2026-10-25): the series ends at 10/16/2026 (3,644 Bcf) and Dec 2025 weeks read 3,735 / 3,569 / 3,401 / 3,364 (draws 166, 168, 37), consistent with the author's use of it for the naive baselines; it cannot confirm the Nov-Dec 2026 weeks, which the author took from natgaschart.com (not re-opened by me). Not re-opened: CPC HDD file, OU Energy Institute PDF, NGI, Price Group, Energy Edge pages, so the -116 / -114 pre-registered forecasts and the 2-3.6x error ratio rest on the author's script (research/notes/storage_forecast_2026-12-22.py); I did not re-run it. The conclusion (no edge from a public-data storage forecast against a consensus sd of about 8 Bcf) is conservative and kills nothing that is seated. Status stays rejected; the Dec 23 and Dec 31 forecasts are logged for scoring only.
