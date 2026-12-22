# Public-data storage forecast: can it beat the print? (STORAGE-306, researcher, arm `storage`, desk P3, 2026-12-22)

Read-only research. Wrote only `research/ideas/STORAGE-306.md` and `research/notes/storage_forecast_2026-12-22.{py,data.py,out.txt,md}`. No orders, no account tools, no scheduled tasks. Connector reads were public (`search_perps_markets`, `search_markets`, `get_market`). Everything below is reproducible with `python3 -I research/notes/storage_forecast_2026-12-22.py data/cache/perp_candles.json` (output saved in `storage_forecast_2026-12-22.out.txt`).

## 1. Verdict
**Rejected as a trade.** A keyless forecast built from EIA stock history and CPC heating degree days has an out-of-sample error of 16.7 to 30 Bcf per week against a consensus surprise sd of 8.39 Bcf (Bloomberg median, 725 weeks, 2003-2017). The model is 2 to 3.6 times worse than the consensus it would have to beat, so it cannot tell which side of the HH ladders or the perp is mispriced going into a print. Pre-registered forecasts for Dec 23 and Dec 31 are in section 6 so the ledger can score the rejection.

## 2. What I could and could not open (provenance)
| need | source | result |
|---|---|---|
| Weekly Lower 48 stocks 2010 to 2026-10-16 | `https://www.eia.gov/dnav/ng/hist/nw2_epg0_swo_r48_bcfw.htm` (WebFetch, stored copy retrieved 2026-10-25 21:32 UTC) | opened; I transcribed 2014 to 2026 (676 weeks, no 7-day gaps; script asserts it) |
| Weeks ending Oct 23 to Dec 11 2026 | `https://natgaschart.com/storage-reports` (stored copy 2026-12-21 12:34 UTC); the two sources overlap only through Oct 16 (stock 3,644 and the net changes +67 and +77 agree); weeks after that rest on this one third-party page | opened; third-party copy, label n |
| Heating degree days | CPC `https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/2026/Population.Heating.txt` (population-weighted CONUS row, daily 2026-01-01 to 12-18; stored copy 2026-12-21 00:42 UTC) | opened for 2026 only. The 2025 and 2024 files in the same directory were REFUSED (PROVENANCE_REQUIRED), so **HDD exists for one winter (Jan 9 to Apr 24, n = 16 weeks) plus fall 2026 (Oct 9 to Dec 11, n = 10)**, not two winters |
| EIA release page `ir.eia.gov/ngs/ngs.html`, schedule page | refused when typed; `https://ir.eia.gov//ngs//ngs.html` (from a search result) opened but it is an old stored copy (week ending Dec 5 2025: -177, stocks 3,746) | its 12/05/2025 stock (3,746) differs from the dnav table (3,735) by 11 Bcf and its year-ago figure (3,774) differs from the table (3,747) by 27 Bcf, net change differs by 1. Copies differ; the error is small against 26 Bcf but I flag it |
| Halova, Kurov and Kucher 2013 (STORAGE-305's elasticity) | `https://www.skidmore.edu/economics/documents/NoisyInventoryAnnouncementsAndEnergyPrices.pdf` | **NOT re-opened: refused twice**. I use its -2.4% per +1% only as cited in STORAGE-305 and label it so |
| Consensus error and elasticity | OU Energy Institute `https://www.ou.edu/content/dam/price/energy%20institute/news/PriceReactions-August%202018.pdf` (opened, two reads) | Table 1 (natural gas): Bloomberg median consensus, 2003-07-16 to 2017-06-30, mean raw surprise +0.36 Bcf, **mean absolute 6.35, sd 8.39**, 22.3 analysts; Table 2: coefficient -1.005 (t = -15.51, n = 725, R2 0.31) per standardised surprise, return units not stated; p.15 quotes Gay et al. 2009: +1% storage surprise gives about -1.3% futures |
| Dec 17 consensus and price reaction | Energy Edge `https://energyedge.com/natural-gas-weekly-storage-report-12-17-2026/` (estimates -41, -42, -43, -43; actual -55), Company Chronicle `https://thecompanychronicle.com/story/natural-gas-storage-55-bcf-draw-futures-fall-december-17-2026` (expected -42; January NYMEX 3.897 to 3.637 at 10:45 ET, -26c; selling began before the number; the cited drivers were record output 115.44 Bcf/d, milder forecasts, full storage) | opened |
| A public forecast for the Dec 23 week | NGI `https://naturalgasintel.com/news/winter-finds-another-gear-but-natural-gas-storage-surpluses-keep-growing/` (2026-12-21 13:13 ET): **-101 Bcf**, five-year average -109, year-ago -166; release noon ET Wednesday | opened; NGI's own forecast, not a poll |
| Price Group 12-21 blog | January NG $3.520; the report moves to Wed Dec 23 noon ET; no HDD or estimate | opened |
| Ladder quote | connector `get_market` KXNATGASW-26DEC2417-T3.199 at 2026-12-22T07:41Z: active, yes bid 0.49 x211, ask 0.52 x500; `get_event_odds` returned HTTP 429 (rate limit) three times so no full ladder read. KXNATGASD-26DEC2317 returned 404 (not yet listed) | partial |
| HH level | connector `search_perps_markets` 07:38Z: KXHHGASFUTURE bid 0.3297, ask 0.3298, reference 0.3316 (contract size 0.1, so $3.316 per MMBtu); 24h notional $1.51M | opened |

## 3. Result A: naive forecasts over seven winters (this is the full-history test)
Weeks ending Nov to Mar, 2019-02 to 2026-12 (n = 166; actual net change rms 124.4 Bcf):
| forecast | rms error (Bcf) | mean abs |
|---|---|---|
| N1 same week last year | 81.1 | 62.2 |
| N2 five-year average change (my calendar-aligned version) | 62.5 | 48.5 |
| N3 N2 plus the last two weeks' miss | 73.5 | 55.1 |
Per-winter N2 rms ranges from 50.1 (2019-20) to 73.7 (2025-26). Check on my N2: it gives -96.8 for the week ending Dec 11 against EIA's published -105, and -98 for Dec 18 against NGI's -109, so my five-year average sits 8 to 11 Bcf less negative than the official one (week alignment). Using the official average would not change the conclusion.

## 4. Result B: HDD model (n small, one winter)
HDD = CPC population-weighted CONUS, summed Saturday to Friday to match the EIA week. Models fit on the 26 complete weeks:
- H1: net change = 176.10 - 1.826 x HDD (sign right: more HDD, bigger draw). Leave-one-out rms **26.3 Bcf**, expanding-window (first 10 weeks as training) **30.2** (n = 16). In-sample 23.2.
- H2: H1 plus the five-year average (weight -0.19, the wrong sign, a sign of overfit): LOO 24.9, expanding 29.7.
- H3 (H1 plus the last two weeks' miss; added after I saw the Nov-Dec residuals, a forking path): expanding 32.2.
- H1 on HDD >= 80 weeks only (post-hoc, n = 16, the regime of the Dec 23 and 31 releases): slope -2.078, intercept 218.13, LOO **16.7 Bcf**. A draw occurred in 14 of those 16 weeks, so sign is trivial in December; the two exceptions sit at HDD 84 and 86.
- Naive baselines on the same 16 expanding-window weeks (mostly mild weeks): N2 32.9, N3 31.3, N1 56.8. So on the like-for-like weeks the HDD model is no better than a five-year average plus persistence (30.2 vs 31.3 to 32.9); it only wins in the cold winter weeks where N2 misses by 60 to 100 Bcf.
- Late 2026 bias: H1's LOO errors for the weeks ending Nov 20, Nov 27, Dec 4 are +19.8, +35.0, +22.7 (actual draws smaller than the weather implies; holiday demand, record production 115 Bcf/d, LNG 19.9 to 21.9 Bcf/d are all outside the model). A regime that shifts by 20 to 35 Bcf in a month is the same size as the whole edge one would need.

Against the benchmark: 16.7 to 26.3 Bcf is **2.0x to 3.1x the 8.39 Bcf consensus sd** (3.6x expanding). Even the best case (HDD >= 80 subset, post-hoc) is twice the consensus error.

## 5. Result C: do the HH level and the ladders follow the surprise? (n = 1 usable)
- Dec 17: surprise -13 Bcf (draw larger than the 42 expected), bullish. Implied move +1.5c / +2.8c / +5.2c with the three elasticities (Gay, Halova-as-cited, OU-assumed-percent), per Bcf 0.115 / 0.212 / 0.397 c at $3.316. Observed: January futures -26c (3.897 to 3.637). The surprise explains 6% to 20% of the size and had the opposite sign; the selling began before the print (Company Chronicle). Ledger perp: 15:00Z open 0.3357, 21:00Z close 0.3326 (-0.93%), next-day 21:00Z close 0.3254 (-3.12% from pre-release).
- Dec 3 and Dec 10: perp +4.8% and +4.7% on the day with a bearish model-residual proxy (+36, +23 Bcf smaller draw than H1 expected), again no sign agreement; these proxies are not consensus surprises, so they are descriptive only.
- Conclusion: the day-after level is dominated by weather revisions and production; a 6-to-20% share of one move does not support trading the surprise, and no consensus history exists in the ledger to measure it (n = 1).

## 6. Pre-registered forecasts for the ledger (made 2026-12-22 from stocks with week-ending <= 2026-12-11 and HDD through 2026-12-18)
Error = actual - forecast; actual = EIA first release.
| release | week | HDD input | H1 (primary, frozen) | H1hw | H2 | H3 | N2 | N1 | N3 | NGI public |
|---|---|---|---|---|---|---|---|---|---|---|
| Wed 2026-12-23 12:00 ET | Dec 12-18 | observed 160 (22,22,20,20,25,26,25) | **-116** | -114 | -118 | -106 | -98 | -168 | -32 | -101 |
| Thu 2026-12-31 (date and time UNVERIFIED: the EIA schedule I opened lists only Dec 23) | Dec 19-25 | not yet observed | 176.0982 - 1.8258 x HDD | 218.1308 - 2.0778 x HDD | | | -118 | -37 | n/a | not published yet |
Dec 31 scenarios (ASSUMED HDD 130 / 160 / 190): H1 -61 / -116 / -171. The week contains Christmas; the seven Christmas-slot weeks in the sample drew -37 to -213 (mean -109), and holiday demand is not in the model. Score Dec 31 twice: ex-ante with HDD 160 and ex-post with the CPC HDD of Dec 19-25 (posted in the same directory).
Frozen coefficients: H1 intercept 176.0982, slope -1.8258; H1hw 218.1308, -2.0778 (do not refit).

## 7. Cents and the ladder's cost
- Cents per Bcf at $3.316 and stocks 3,756: Halova as cited 0.064%/Bcf = 0.212c; Gay 0.035% = 0.115c; OU Table 2 read as percent per sd 0.120% = 0.397c (units ASSUMED). Spread of 3.5x between sources.
- Model error in price: H1 LOO 26.3 Bcf = 3.0c to 10.4c; consensus sd 8.39 Bcf = 1.0c to 3.3c.
- Ladder (KXNATGASW-26DEC2417, close Dec 24 22:00Z, ladder median about 3.18 to 3.20): sigma to the close 16.7c at the STORAGE-305 vol 0.62 (ASSUMED), density 0.0238 per cent. Cost per contract held to close: half-spread 1.5c (0.49/0.52 live; recorder's near-the-money median spread 1c on W, n = 68, and 3c on D, n = 672, 2026-12-20 to 22) plus taker fee 1.75c = **3.25c**, so a trade needs an unpriced move of at least **1.36c per MMBtu**, 6.4 Bcf at 0.212c/Bcf (3.4 at 0.397, 11.8 at 0.115).
- Signal arithmetic: my H1 (-116) minus NGI (-101) = -15 Bcf. If a fraction kappa of that gap is real information about the surprise, expected net edge per contract on the long side is: Halova-as-cited -2.49c / -0.97c / +0.55c at kappa 0.1 / 0.3 / 0.5; Gay -2.84 / -2.02 / -1.19; OU-assumed -1.83 / +1.02 / +3.87. Break-even kappa 0.43 / 0.79 / 0.23. With my error at 2 to 3 times the consensus sd, an efficient consensus implies kappa near 0 and every column is -3c (cost) or worse.
- Capacity if it were real: the 500-lot ask at 0.52 is $260 of premium; STORAGE-305 cites P3-01's $400 per market cap; irrelevant because kappa is not shown.

## 8. What would change my mind (pre-declared)
Reopen only if, over the eight releases Dec 23 to Feb 11 (dates to be re-checked on the EIA schedule), the frozen H1 or H1hw, scored with realised HDD, has rms error <= 10 Bcf AND a lower rms than the NGI published forecast on the same releases, and I can attach a poll consensus for each release so kappa can be estimated (slope of actual minus consensus on forecast minus consensus; n = 8 gives a standard error of roughly 0.4 at best, so even a pass only licenses a probe-size paper trial, not seating).

## 9. Not verified
Halova et al. 2013 (refused); EIA schedule for Dec 31 and January (STORAGE-305 says only Dec 23 is listed); 2024 and 2025 CPC HDD files (refused); a poll consensus for any 2026 release except Dec 17 (one release, two sources); ladder-implied vol 0.62 (carried from STORAGE-305, not re-measured); the full KXNATGASW and KXNATGASD ladders (connector rate-limited; recorder frame 06:59Z used instead).
