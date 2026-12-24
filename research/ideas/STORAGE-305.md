---
id: STORAGE-305
title: EIA gas-storage release overlay on the HH ladders - stand aside through the print, then test whether the ladder reprices to the perp (calendar-gated, measurement first)
family: storage
desk: P3
mandate: P3
author: researcher (head of research bandit pick)
status: open
claimed_by: null
created: 2026-12-21
---

## Hypothesis
**No edge is shown; this is a pre-registered test, not a trade.** No Kalshi market settles on natural gas storage (Bcf), so a storage edge can only reach us through the HH ladders (KXNATGASD/W, Pyth 5pm ET close) and the HH perp around the EIA release. The hypothesis is narrow and falsifiable: in the 30 to 120 minutes after a scheduled release the KXNATGASD ladder median moves by less than the perp reference (unpriced move u of at least 0.41c per MMBtu), so a post-release taker entry on the nearest-the-money rung beats cost. Before the release the overlay does nothing but stand aside. The other storage/inventory markets were examined and rejected (below).

## Mechanism (why the edge would exist and who is on the other side)
- The release is a known-time jump: stocks as of 9:00 CST Friday, released Thursday 10:30 ET (EIA methodology), **except Wednesday 2026-12-23 at 12:00 ET (17:00Z)** (EIA schedule page). Published elasticity: -2.4% futures move per +1% unexpected stocks (Halova, Kurov & Kucher, 435 releases 2003-2012, Bloomberg median consensus). At about 3,550 Bcf (assumed) that is 0.068% per Bcf, 0.22c per MMBtu per Bcf; the surprise sd in Bcf is not measured by me (4-10 Bcf assumed gives 0.27-0.68%). Measured on 3 Thursday candles: the release hour has rms 1.47% vs 0.91% for the same hour on other days, an excess of about 1.16% (n = 3).
- Who could be on the other side: the quoters of a thin ladder (KXNATGASD vol24 about 58, asks 500 deep, bids 1-3 deep on most rungs) who re-quote on 30-minute-like cadence and who also set a calendar-time variance decay (the 12-20 note found fitted sigma_T falling 4.2% to 3.4% while the perp was closed). **This is a conjecture, not a finding**: the single observation (ladder median -5.5c vs perp ref -6.8c at the Sunday reopen, 81% repriced in about 40 minutes, confounded by a level basis) is the only datum, and it is consistent with either a lag or none.
- Stale side to name before any trade (LESSONS): after a release the stale quote would be the ladder's YES bids/asks near 0.5, not the wings; bids on this ladder are 1-3 contracts deep, so the bearish repricing (buy NO = hit a YES bid) has almost no size and the bullish one (lift a 500-contract ask) is the tradable side.
- Decision time (LESSONS): the answer becomes knowable at the print, not at the ladder close; a position opened before it must be sized for it, so the gate stands aside from release minus 60 minutes to release plus 30 minutes and takes no resting quote through it.

## Markets and data
- Kalshi: KXNATGASD (daily, close 22:00Z), KXNATGASW (Thursday close); KXHHGASFUTURE perp ref/cs (24h notional $960,846, OI notional $755,386 at 2026-12-21T00:19Z). Fee list `[k,1.0,0]`: taker `ceil(0.07*C*P*(1-P))`, maker 0.
- Data needed: the **dated** EIA release calendar (EIA schedule page, not a weekday rule), ladder frames with all two-sided rungs (not only vol24 > 0), perp ref. External: the actual injection and consensus are not needed for the test (the perp move is the surprise proxy).
- Clock: slow (30 min) is enough for the stand-aside gate; the lag measurement needs frames at release -15 min, +30, +60, +90, which the slow clock gives only coarsely. A 2-minute window is an Engineering request (see the note, section 7).
- Engine facts (measured): the recorder keeps rungs with vol24 > 0 only; KXNATGASD averages 12 rungs per frame (19 max); no ladder has been observed around a release because the ledger starts 2026-12-19 and the first release is 2026-12-23. Ladder-median eligibility (at least 4 two-sided rungs, spread 4c or less, bracketing 0.5) failed at the 22:59 reopen frame.

## Expected edge net of fees and spread, and capacity
Arithmetic (assumptions flagged; script `research/notes/storage_ladder_fit.py`, note section 5):
- Post-release D ladder sigma to the 22:00Z close about 5 h out: 0.62 annualised x sqrt(5/8760) = 1.48% = 4.7c (0.62 is the 12-20 note's ladder-implied 0.60-0.68). dP/dK at the money = 0.399/4.7c = 0.085 per cent of unpriced move.
- Cost per contract at P near 0.5: taker fee ceil(0.07*100*0.5*0.5) = $1.75 per 100 = 1.75c, plus half-spread 1.5-2c (64.7% of D snapshot rungs are 3-4c wide) = 3.3-3.8c, call it 3.5c.
- Break-even unpriced move u* = 3.5c / 0.085 = **0.41c (0.13% of price)**, i.e. 13% of the measured excess release move (3.7c = 1.16% x $3.20) or about 29% of a 0.47% paper-implied sd move.
- Net edge per contract = 0.085 x u - 0.035. At u = 1.3c (the one observed 19% unrepriced) +7.5c; at u = 0.4c zero; at u = 0 it is -3.5c.
- Capacity: P3-01 caps $400 per market, $900 per event; one-side depth is 500 contracts per rung. At 1,000 contracts and u = 1.3c: $75 per release. Eight releases: at most about $600 if the lag is real, **zero if not**. Expected value is small against a $100,000 desk; the value of this idea is (a) a release gate for every P3 bot and (b) a measured jump size to replace P3-01's hard-coded 2.5% (which would need a 37 Bcf surprise sd under the published elasticity; the 3-candle excess is 1.16%).
- Maker route: fee 0, so a resting bid costs only adverse selection; LESSONS 3 (markout -2.5c against +0.3c half-spread) says the fill after a print is the informed side; not proposed.

## Kill condition (pre-declared)
Releases in scope: 2026-12-23 (Wed 17:00Z), 12-31, 2027-01-07, 01-14, 01-21, 01-28, 02-04, 02-11 (eight; the stored EIA schedule lists only Dec 23, so the other dates must be re-checked against the schedule page before each use).
1. **Unmeasurable (K1)**: by 2027-02-12, fewer than 6 of the 8 releases have an eligible pre-release frame (last frame at least 15 min before the print) and an eligible frame 30 to 60 min after it (4+ two-sided rungs, 4c or less, bracketing 0.5), or Engineering has not delivered the all-rungs recorder by 2027-01-15: kill, because the engine cannot measure it.
2. **No lag (K2)**: over eligible releases with |perp ref move| of at least 1c, the pooled slope through the origin of the ladder-median change on the perp-ref change, 30 to 60 min after the print, is 0.90 or higher on 2027-02-12: kill. Promotion to a paper bar needs slope 0.70 or lower on at least 6 eligible releases with the same sign in at least 5, then 16 releases (through 2027-04-01) before any real-size seating.
3. **Economics (K3)**: replay of the rule "first eligible frame at least 30 min after the print: buy the side implied by (perp ref move - ladder median move) on the rung nearest 0.5, at the ask, fee from `engine/fees.fee`, hold to close, one ladder = one subject" has mean net edge below +1c per contract over at least 20 rung-fills, or negative total, on 2027-02-12: kill.
4. **Calibration (not a kill)**: after 6 releases, if the rms of the release-hour perp return is under 1.25%, record `storage_jump` 0.0125 as the measured value for the PM/quants to adopt or reject.

## Risks and failure modes
- n is tiny. Eight releases cannot show a 10-20% lag, which already pays 0.4c; K2 and K3 therefore only kill big effects, and promotion needs 16 releases. Underpowered by design, stated up front.
- Basis: the ladder (Pyth 3265) sits 10-23c below the perp ref (12-20 note) and no settlement exists to say which is right; a ladder-median change vs perp-ref change slope is a relative measure and survives a constant basis, but not a basis that itself moves at the print.
- Confounding: 10:30 ET also carries other news (weather model runs, other EIA data on Wednesdays); the perp move is not a pure storage surprise. The excess 1.16% is from 3 candles of one instrument and is not an estimate.
- The release is **Wednesday 12:00 ET on 2026-12-23**; `p3_hh_ladder_fair.py` (P3-01) and `p3_hh_ladder_fair_m1.py` test Thursday 15:30Z only (lines 39-45, 88-89). Dec 24 ladders get a 2.5% jump with no release (sigma 2.6% to 3.6%) while Dec 23 ladders, which contain it, get none. UNVERIFIED against the ledger (nothing has traded across a print yet) but read from the code and the EIA page.
- Lessons it could repeat: "Decision time is when the answer becomes knowable" (P1-01), "name the stale side" (P5-03, P4-03), "recorder keeps no frames faster than 30 min and drops vol24 0 markets" (P8-10, P3-05, P7-04), "an edge several times the usual is a stale input" (P3-01 booked 28-31c at the reopen).
- Rejected siblings, with evidence in `research/notes/storage-census-2026-12-21.md`: (a) natgas storage brackets: no series exists; (b) KXEIACRUDEW: ladder normal(421.98, sd 3.40) vs last print 422.5, 1c spreads, thousands of contracts at the wings, closes at 15:29Z one minute before the print; recorder holds 3 of 12 rungs; no mispricing visible; (c) KXSPRLVL: implied level 259.1 = last draw (-4.0) repeated; one two-sided rung with an 8c spread; (d) KXEIAGASINVM (Nov-end gasoline): hypothesis "anchored on the latest weekly" **rejected**: ladder centre 223.7 (sd 3.1) vs latest weekly 226.3 and date-matched weekly proxy 220.7; the measured monthly-minus-weekly gap is +2.22 Mbbl (sd 3.18, n = 33, 27 positive), +5.0 to +6.4 in the last two Novembers, so the market sits within 1 sd of the gap-adjusted fair; 200 contracts at the touch.
- WTI check: the WTI perp hour containing the Wednesday crude release shows no excess (rms 0.48% vs 0.80%, n = 3): do not extend the overlay to crude on this evidence.

## Sources (each opened by the author; the reviewer opens them again)
- [Methodology for EIA Weekly Underground Natural Gas Storage Estimates](https://ir.eia.gov/ngs/methodology.html) - EIA-912 asks stocks as of 9:00 a.m. CST Friday from about 80-85 operators (at least 90% of volumes); five-year average by daily interpolation; Thursday 10:30 ET release with holiday exceptions (retrieved 2026-12-18 14:06 UTC, stored copy).
- [Weekly Natural Gas Storage Report schedule](https://ir.eia.gov/ngs/schedule.html) - the December 2026 exception: Wednesday December 23, 12:00 p.m. ET (Christmas Eve and Christmas Day); no other December/January entry (retrieved 2026-12-20 01:07 UTC, stored copy).
- [Noisy Inventory Announcements and Energy Prices (Halova, Kurov, Kucher, 2013)](https://www.skidmore.edu/economics/documents/NoisyInventoryAnnouncementsAndEnergyPrices.pdf) - OLS: +1% unexpected storage gives -2.4% futures change; 435 releases 2003-2012; Bloomberg median consensus; noise share 73%.
- [EIA Storage Announcement, Analyst Storage Forecasts, and Energy Prices](https://www.montana.edu/regecon/publications/energyinformationannouncement/index.html) - abstract: reaction depends on forecast dispersion; surprises partly reverse the following week (qualitative only).
- [S&P Global: US gas storage stocks drop below 2025 levels after a bullish EIA report](https://www.spglobal.com/energy/en/news-research/latest-news/natural-gas/060426-us-gas-storage-stocks-drop-below-2025-levels-after-a-bullish-eia-report) - June 4, 2026: 95 Bcf vs Platts consensus 99 (one example of a miss; not a distribution).
- [U.S. Ending Stocks of Total Gasoline (monthly)](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=mgtstus1&f=m) and [Weekly U.S. Ending Stocks of Total Gasoline](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&amp=&s=WGTSTUS1&amp=&f=W) - the 33-month weekly-vs-monthly gap table used to reject the gasoline sibling (Nov 2025 monthly 219,418; weekly 11/28/2025 214,422).
- Third-party reprints of EIA weekly numbers (crude 422.5, SPR 263.1, gasoline 226.3 for Dec 11; SPR path 276.4, 273.5, 270.5, 267.1, 263.1): fedprimerate.com Dec 11 and Nov 20 PDFs, oilandgas360.com Dec 11/4/Nov 27 pages, Morningstar Dec 2 article, engine.online Dec 11 article; URLs and retrieval stamps in `research/notes/storage-census-2026-12-21.md` section 9.
- Ledger/connector evidence (this session, 2026-12-21): `data/cache/perp_candles.json` (HH hourly candles 2026-11-23 to 12-21), `data/snaps/2026-12-19..21`, `data/cache/kalshi_series.json`, `data/accounts/P3-01.json`, connector `get_event_odds` and `get_perps_market` reads stamped in the note.

## Review (source check, 2026-12-21, Head of Research)
VERIFIED WITH CORRECTIONS. I opened https://ir.eia.gov/ngs/schedule.html (WebFetch, stored copy retrieved 2026-12-20 01:07 UTC): the row reads "December 23, 2026 (Updated) | Wednesday | 12:00 p.m. | Christmas Eve and Christmas Day", so the Dec release is Wednesday 17:00Z, as the idea says. The other sources (methodology page, Halova et al. 2013 elasticity, Montana paper, S&P, EIA gasoline tables) were cited from the author's stored copies and were NOT re-opened by me: the elasticity-based sizing of the jump (needs a 37 Bcf surprise sd) rests on those and is treated as unverified. Keep status: open only as the narrow pre-registered test; it claims no edge. The gasoline-anchoring sibling was rejected by the author on the 33-month gap table.


## Datum log (appended by Quant P3, 2026-12-23)
- Release 1 (2026-12-23 17:00Z, draw 101 Bcf vs 100-102 expected, in line): K2 slope 1.19 (ladder -4.86c, perp -4.10c, PRE 16:14:50Z, POST 17:46:47Z); 62% of the ladder move and 51% of the perp move preceded the print window; weather control stale (NWS extract ends 12-22 07:04Z). n = 1 of 8; no kill, no promotion. See research/notes/storage-305-print1-2026-12-23.md.

## Review (scoring, 2026-12-24, Head of Research)
INSUFFICIENT SAMPLE after release 1 of 8 (`research/notes/storage_scoring_2026-12-24.md`; script re-run byte-identical). K2 ratio 1.19 on one print (kill line: pooled slope >= 0.90 after 6 releases; promotion <= 0.70 after 16); print in line, no weather confound (dR +0.00 HDD). The one K3 replay (T3.160 YES at 0.49, settled YES) is a single fill, not evidence. Status stays open.
