---
id: STORAGE-309
title: Inventory and term structure (COMEX/LME copper and aluminium stocks, Cushing, cash-3M) as a driver of the perp-vs-ladder gap or of post-print perp moves - rejected, no sizeable or measurable edge
family: storage
desk: P7, P1
mandate: P7, P1
author: researcher (Head of Research bandit pick, direction "storage")
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Tested two falsifiable claims. (a) Warehouse stocks or backwardation/contango in copper, aluminium and WTI predict the sign and size of the gap between a Kalshi perp reference and its daily/weekly ladder centre. (b) Copper and aluminium perp moves persist (or revert) after an inventory print in a way that pays more than 12 bps per fill. **Neither survives; no edge is claimed.** Evidence in `research/notes/storage-metals-2026-12-22.md`, script `research/notes/storage_metals_2026-12-22.py`, output `.out.txt`.

## Mechanism (why the edge would exist and who is on the other side)
Candidate counterparty: slow quoting of thin ladders and thin perps after an inventory number (LME cancelled-warrant jumps, COMEX stock changes, the EIA Cushing draw). No named payer survives: (a) the copper perp and the copper ladders share the Pyth copper feed (settlement-spec note: ref inside the settle bracket 3 of 4 days; ladder-ref median -5 to -12 bps), aluminium has no ladder at all (perp only, `Metal.AL3M/USD`), and WTI/Brent offsets are the constant-1M roll weights of OVERREACT-812, which are an accounting identity read straight off the curve, not something inventory adds to. (b) A daily COMEX change of -2,501 st is 0.31% of 812,256 st; nobody is shown paying for it.

## Markets and data
- Kalshi, connector 2026-12-22T07:29-07:35Z: KXCOPPERPERP bid 5.4526 (1,133) / ask 5.4545 (**7 contracts, about $38**), OI notional $251.6k; KXALUMINUMPERP 2.6902 (7,625) / 2.6925 (7,800), OI $96.9k, 24 h $317k; KXWTIFUTURE 0.8166 (84,004) / 0.8168 (22,039); KXBRENTFUTURE 0.8910 / 0.8913. Copper ladders KXCOPPERD/W/MON/EVENT are listed; their quotes were **not read** (get_event_odds HTTP 429 twice; none in the 06:59Z frame). No aluminium ladder; no Cushing or storage market for metals/crude beyond KXEIACRUDEW and the SPR ladders (other ideas).
- Ledger window: hourly candles 11-23 to 12-22 (about 478 consecutive hours, 4 Wednesday EIA prints), 30-min bars 112 per perp from 12-19 23:30Z, 2-min tape 748 points. **n = 0 stock prints in the 30-min bars, 4 in the hourly candles.**
- External: EIA Cushing weekly page (keyless; 24,234 kb on 12/11, six straight draws, next release 12/23); LME aluminium cash-3M +136.50 $/t (4.85% of 3M) on 12-08 and cancelled warrants 12,400 t from one alcircle article (no history opened); COMEX copper 812,256 st (registered 458,867) from metalcharts.org (no history, API refused); LME official stock file is paid and published 09:00 the next day.

## Expected edge net of fees and spread, and capacity
Round trip = 2 x 12 bps + spread (copper 15 bps in `_spread`, 2.9 in 30-min bars; aluminium 12 / 8.0; WTI 2; Brent 3) = copper 27-39, aluminium 32-36, WTI 26, Brent 27 bps. Hourly sd 44.0 / 36.7 / 45.2 / 66.9 bps. Break-even hit rate per directional call over a 6.5 h session (E|move| = 0.8 sd, i.i.d. scaling, ASSUMED): copper 71.8%, aluminium 74.1%, WTI 64.1%, Brent 59.9%; over one hour above 100% for the metals. Example: aluminium $2,000 leg at a 55% hit rate gives (2 x 0.55 - 1) x 75 bps = 7.5 bps gross against 36 bps cost = about -$5.7 per trade. Capacity: aluminium about $21k per touch side but $317k a day; copper ask side $38 at the touch. **Expected edge after fees: not positive at any hit rate a stock change can plausibly reach; no dollar edge claimed.**
Measured and not storage-specific: after the EIA print hour the WTI perp reversed over the next 2 h 4 of 4 Wednesdays (mean gross +90.1 bps, se 27.0) but the same fade on 17 control weekday 15:00Z hours is +38.1 bps (11/17, se 23.7); Wednesday excess about +52 bps, se about 36. It belongs to the overreact family, with the selection caveat that I looked at 4 symbols and 2 windows.

## Kill condition (pre-declared)
Status is rejected now. Re-open only if both hold by **2027-03-31**: (1) a keyless, dated daily series of COMEX copper registered stocks or LME cash-3M/cancelled warrants with at least 60 trading days of history is opened, and (2) a single pre-stated rule (sign of the change in the series predicts the next session's perp return) shows a hit rate of at least 72% (copper) / 74% (aluminium) on 30+ independent days (n for 80% power: 30 and 24). Score-only, no trade: the 10 EIA Wednesdays 12-23 to 2027-02-24, WTI 15:00Z-hour fade; drop it if the Wednesday mean gross minus the control-hour mean gross is not above 26 bps with a one-sided 90% bound above 0.

## Risks and failure modes
Lessons it would repeat if traded: "price-pattern takers pay full fee and spread with no structural reason to win" (first-36-hours review); "a kill test the fund cannot reach is no test" (P1-03, P8-08) - the Wednesday fade needs about 75 prints for WTI and 24-30 for the metals, 5-7 months at weekly cadence; "edge several times the usual is a stale input" (the +90 bps at n = 4 is that size). The recorder keeps only vol24 > 0 rungs on a 30-min cadence, so no frame sits inside a print window. Unverified: copper ladder quotes now; CME daily stocks file; stock publication time; fresh WTI/Brent F1-F2.

## Sources (each opened by the author; the reviewer opens them again)
- [EIA weekly stocks by type, Cushing](https://www.eia.gov/dnav/pet/pet_stoc_wstk_a_EPC0_SAX_mbbl_w.htm) - Cushing 27,356 / 26,147 / 25,613 / 25,023 / 24,491 / 24,234 kb for weeks ending 11/06-12/11/26; release 12/16, next 12/23 (stored copy).
- [alcircle, LME aluminium cash bid slips $11.50 as cancelled warrants jump 46.75%](https://www.alcircle.com/news/lme-aluminium-cash-bid-slips-11-50-as-cancelled-warrants-jump-46-75-122283) - 9 Dec 2026 for 12-08: cash bid 2,948.50, 3M bid 2,812, opening stocks 211,350 t, cancelled warrants 12,400 t (+3,950, +46.75%); the spread 136.50 is my subtraction.
- [The Vault Report, LME aluminum 2026-12-16](https://thevaultreport.com/charts/lme/aluminum/2026-12-16) - total stocks 218.4k mt, 30-day range 208.7k-226.2k; no cancelled warrants or spread.
- [metalcharts.org COMEX copper](https://metalcharts.org/comex/copper) - 12-21: total 812,256 st, registered 458,867, eligible 353,389, daily change -2,501 st (stored copy 2026-12-22 05:03Z); no CSV.
- [LME warehouse stock movements (PDF)](https://www.lme.com/-/media/files/data/accessing-market-data/historical-data/lme-warehouse--stock-movements.pdf) - daily report 09:00 next day; data via paid Online Licensing Portal, no redistribution.
- [CME base metals warehousing](https://www.cmegroup.com/trading/metals/base/base-metals-warehousing.html) - says inventory and warrant line-up reports are public; no URL or figures.
- Kalshi connector `search_perps_markets` (copper, aluminum, KXWTIFUTURE, KXBRENTFUTURE) 2026-12-22T07:29-07:35Z and `search_markets` ("copper price", "aluminum price") 07:29Z - quotes, sizes, OI, underlyings and listed series above.
- Repo: `research/notes/overreact-812-calendar-2026-12-22.out.txt` (offsets copper -9.5/-12.5/-9.6 bps, WTI -3.0/+0.4 bps), `research/notes/settlement-spec-2026-12-22.md` (copper ref inside bracket 3/4 days), `research/notes/ratiomr_603` outputs (spreads 8.0 and 2.9 bps); not re-opened by me beyond the lines quoted.
- Blocked, not read: thevaultreport 2026-12-15 and metalcharts.org/comex-inventory-api (PROVENANCE_REQUIRED, not retried).

## Review (source check, 2026-12-22, Head of Research)
REJECTION UPHELD; sources VERIFIED WITH CORRECTIONS. I opened https://www.eia.gov/dnav/pet/pet_stoc_wstk_a_EPC0_SAX_mbbl_w.htm (stored copy): Cushing 27,356 / 26,147 / 25,613 / 25,023 / 24,491 / 24,234 kb for 11/06-12/11/2026 (six straight draws), release 12/16, next 12/23 - matches. Not re-opened: alcircle, thevaultreport, metalcharts, the LME PDF, the CME warehousing page, and the connector copper/aluminium book depths (the copper ask of 7 contracts, about $38, is unverified by me and is the author's number). The aluminium LME cash-3M spread of 136.50 is the author's subtraction. The side finding (WTI 15:00Z reversal on EIA Wednesdays, +52 bps excess, se about 36, post hoc) is not an edge and is not carried forward as one. Status stays rejected.
