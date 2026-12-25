---
id: INVENTORY-112
title: KXEIAREFUTILM-27JAN29 (Nov-2026 US refinery utilization, EIA first print) - November is fully published (weekly proxy 96.80), the ladder centres 97.05 halfway between the 2026 preliminary-print gap (about 0, n=9) and the 35-year revised-history gap (+0.78); first print vs final revision is the open question; buy NO on >97 only if the 2026-12-31 October print confirms the small gap (probe now, one event, unproven)
family: inventory
desk: P1
mandate: P1
author: Head of Research subagent
status: open
claimed_by: null
created: 2026-12-25
---

## Hypothesis
KXEIAREFUTILM-27JAN29 pays on the first published EIA monthly "U.S. Percent Utilization of Refinery Operable Capacity" (MOPUEUS2) for November 2026, "including if designated preliminary". All November weekly data are public: the EIA 4-week average prints 96.5 (week to 11/27) and 97.2 (12/04), a **96.80 proxy interpolated to Nov 30**. The only unknown is the monthly-minus-weekly gap, and two measurements disagree. Over 35 Novembers (1991-2025, current vintage) the monthly figure sat above the proxy by **+0.78 (sd 0.69)**, positive in 29 of 35. Over the nine months of 2026 whose monthly figures are still preliminary (Jan-Sep; Sep-26 is a first print, release 11/30) the gap is **-0.03 (sd 0.50)**, against +1.28 (sd 1.16, n = 12) for the 2025 months now in final form (Welch t -3.5). EIA says PSM data are "Preliminary ... final data appears in Petroleum Supply Annual". So the history measures the FINAL vintage, the contract pays the FIRST print, and the first print may sit near the weekly. If so, P(first print >97) is about 0.32; the book is at 0.50-0.52 (live 12-25 09:32Z) because it splits the two stories (implied centre 97.05, i.e. gap +0.25). One side, NO on >97, wins if the gap is below about +0.28. No first-print history exists in anything the fund holds, so this is unproven.

## Mechanism (why the edge exists and who is on the other side)
The other side is a thin, anchored book (408 open interest on >97, 189 and 426 contracts at the touch, 816 lifetime volume): holders and posters price from the long, easy-to-read EIA history page (a revised series, +0.8 gap) or from the weekly 4-week average with no gap, and quote the midpoint of the two. Nobody in a 400-lot book is paid to separate preliminary from final vintage, and the settlement rule ("first published monthly figure... revisions do not affect settlement") makes the vintage the whole question. This is a revision-basis mispricing, not a forecast of refinery runs. It is a one-event bet and the counterparty may simply be right: the regime story (B) is as consistent with n = 9 as the vintage story (A).

## Markets and data
- Kalshi: KXEIAREFUTILM-27JAN29-T96 / T97 / T98 (nested rungs of ONE event = one bet), close 2027-01-29T17:59Z, expected expiry 2027-02-05T15:00Z. Fee type quadratic, m 1.0 (`data/cache/kalshi_series.json`): taker ceil(0.07*C*P*(1-P)), maker 0. **The engine does not record this series** (vol24 filter; 0 rows in `data/snaps`), the same Engineering request as INVENTORY-705: record every two-sided rung of KXEIAREFUTILM*.
- Live book 2026-12-25 09:32Z (connector `get_market`; saved in `research/notes/inventory-refutilm-quotes-2026-12-25.json`): >96 YES .84/.92 (113 / 100), >97 YES .50/.52 (189 / 426), >98 YES .07/.17 (100 / 100). The 12-22 read (INVENTORY-705 note) was .85/.92, .44/.51, .07/.17.
- Data: EIA MOPUEUS2 monthly (1985-Jul 2026 table; Apr-Sep 2026 page with gross inputs and operable capacity), EIA WPULEUS3 4-week average history (Nov/Dec rows 1991-2026 and all of 2025-2026). Script `research/notes/inventory-refutilm-gap-2026-12-25.py`, output `.out.txt`, summary `inventory-refutilm-gap-2026-12-25.md`.
- Clock: slow; scored by three dated EIA prints (12-31, about 01-29).

## Expected edge net of fees and spread, and capacity
Inputs: proxy 96.80; fair P(YES >97) with a cut at 97.05 (one-decimal print) and a normal gap:
| scenario | centre | P(>96) | P(>97) | P(>98) |
|---|---|---|---|---|
| A: 2026 preliminary gap -0.03, sd 0.60 (sd 0.80) | 96.77 | .885 (.82) | **.32 (.36)** | .017 (.055) |
| market-implied | 97.05 | .95 | .50 | .05 |
| B: 35-yr November gap +0.78, sd 0.69 | 97.58 | .99 | **.78** | .25 |
| B: 2015-25 gap +0.64, sd 0.73 | 97.44 | .97 | .70 | .20 |

Trade: buy NO on >97 at NO ask .50 (= 1 - YES bid .50), C = 100: fee ceil(0.07*100*.5*.5) = $1.75, break-even P(YES) .4825. EV per contract: A **+0.16** (+0.12 at sd 0.8), B **-0.30** (-0.22 on 2015-25). Break-even true first-print gap +0.28; with a mixture the idea needs P(A) above 0.65 (the n = 9 vs 35 evidence is a t of about -4, but that does not tell vintage from regime). Other rungs do not clear fee plus model error: YES >96 at .92 (fee $0.52/100) EV -0.04 (A) / +0.06 (B); NO >98 at .93 (fee $0.46/100) EV +0.05 (A) / -0.18 (B). Capacity: 189 contracts at the touch = $94.50 at risk, A-case gain about $30; probe 100 lots ($50 at risk, +$16 A, -$30 B). Not a scalable desk strategy: one event per month, a 400-lot book.

## Kill condition (pre-declared)
- **Test 1 (decisive, 2026-12-31 PSM print for October 2026):** the proxy at 10/31 is 93.66. Gap = Oct monthly - 93.66. A predicts 93.6 +/- 0.5 (gap about 0); B predicts 94.4 +/- 0.7 (gap +0.8). **Rule: do not add size beyond the 100-lot probe unless the October print is <= 93.9 (gap <= +0.25); KILL (close or sell the probe, status killed) if it is >= 94.3 (gap >= +0.65); between, hold the probe and wait for Test 2.** Order matters: this rule is fixed before the print.
- **Test 2 (2027-01-29 first print, one subject):** the November print is one binary event; a NO win (print <= 97.0) is expected 68% under A and 22% under B, so it is scored as a revision-basis datapoint (Nov gap = print - 96.80) and cannot validate the idea alone. After Nov, record the gap and compare with the +0.28 break-even.
- **Standing:** the Dec-2026 first print (late Feb 2027) and Jan-2027 first print (late March) extend the preliminary-vs-weekly sample; seat only if 3 consecutive first-print gaps (Oct, Nov, Dec) average below +0.3 with none above +1.0. If the sample reaches n = 12 first-print months with a mean above +0.4, kill.

## Risks and failure modes
- Vintage vs regime (A vs B): n = 9 preliminary months cannot separate them; the three negative gaps are Jan-Mar 2026 and the six later gaps are +0.0 to +0.6 (mean +0.27, sd 0.2), which sits at the break-even +0.28 - the NO edge is much thinner if the drift upward through 2026 continues (a gap +0.27 gives P(YES >97) about .52, EV about -0.03).
- Proxy error: the 4-week average is interpolated to the month end with a 3-4 day mismatch and weekly (non-averaged) history was unreadable (f=W SERVER_ERROR), so sd 0.5-0.6 includes proxy noise only partly; Sep-26 alone has a 4-week average that fell 1.3 in a week.
- Capacity basis: EIA's monthly operable capacity moves (18,012-18,044 kb/d in 2026); the November figure's capacity is unknown, and a refinery closure or restart between weekly and monthly bases moves the gap. PSM explanatory notes not opened.
- Winner's curse: I screened about 12 series (ERCOT, PJM, PortWatch, AAA state ladders, CPI gasoline, state oil) and kept this one; LESSONS' rule that a claimed edge several times the usual is more likely a mismeasurement applies (+16c on a 400-lot book).
- Settlement: only the first print counts; EIA's January release could be delayed (schedule says 12/31 for October data and about 1/29 for November).
- Overlap: INVENTORY-705 (side note: n = 9 mixed vintages, "rejected, no side clears fee") and INVENTORY-716 (gasoline stocks, same gap method). This idea differs by splitting the gap by data vintage and pre-registering the 12-31 October discriminator; it does not repeat 705's trade claim.

## Sources (each opened by the author with WebFetch on 2026-12-25; the reviewer opens them again)
- [EIA monthly U.S. refinery utilization, MOPUEUS2](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=MOPUEUS2&f=M) - release 10/30/2026 (stored copy retrieved 2026-10-25); Nov column 1991-2025 used in the script (e.g. Nov-2025 93.4, Nov-2024 91.6, Nov-2023 89.9, Nov-2022 94.1); 2025 Jan-Dec 87.1, 85.2, 89.5, 90.8, 94.3, 95.6, 95.8, 95.4, 93.2, 88.1, 93.4, 95.7; 2026 Jan-Jul 91.4, 89.0, 91.6, 90.1, 94.0, 96.5, 96.5.
- [EIA 4-week average weekly utilization, WPULEUS3](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WPULEUS3&f=4) - release 12/23/2026, next 12/30/2026; 1990 to week ending 12/18/2026 (97.6); 2026-Nov 11/06 94.0, 11/13 94.5, 11/20 95.7, 11/27 96.5; Dec 12/04 97.2, 12/11 97.5, 12/18 97.6; 2026-Oct 10/30 93.6; Nov/Dec rows for 1991-2025 as typed in the script (read through the fetch tool's own transcription; 2025 and 2026 read twice).
- [EIA U.S. Refinery Utilization and Capacity, monthly](https://www.eia.gov/dnav/pet/pet_pnp_unc_dcu_nus_m.htm) - release 11/30/2026, next 12/31/2026; utilization Apr-26 90.1, May 94.0, Jun 96.5, Jul 96.5, Aug 97.6, Sep 94.5; operable capacity 18,015 / 18,027 / 18,027 / 18,044 / 18,012 / 18,012 kb/d; gross inputs 16,230 ... 17,020 kb/d; the page gives no formula for utilization.
- [EIA Petroleum Supply Monthly](https://www.eia.gov/petroleum/supply/monthly) - September 2026 data released 11/30/2026, next release 12/31/2026; states "Preliminary data; final data appears in Petroleum Supply Annual, Vol 2" and that Volume 2 "replaces Petroleum Supply Monthly data"; says nothing on how or when prior months are revised.
- [EIA Today in Energy, "U.S. refineries have been running at very high rates in 2026"](https://www.eia.gov/TodayinEnergy/detail.php?id=68344) - 2026-10-22; May-Sep 2026 weekly utilization averaged above 95%, the highest for those months since 1998; capacity down 4% since 2019; no methodology change mentioned.
- Kalshi connector (public `get_market`, not a web page): rules_secondary for T96/T97/T98 read 2026-12-25T09:32Z, quotes above.

## Review (source check, 2026-12-25, Head of Research)
**VERIFIED WITH CORRECTIONS (partial).** Opened myself: EIA Petroleum Supply Monthly page: "Preliminary data; final data appears in Petroleum Supply Annual, Vol 2"; Vol 2 "Final monthly data; replaces Petroleum Supply Monthly data"; latest month September 2026, next release December 31, 2026. All as cited. NOT re-opened (time): MOPUEUS2, WPULEUS3 and the Today in Energy article, so the 35/12/9-point gap statistics are unverified by me and came through a summariser's table transcription. The core inference (2026 months are still first-print/preliminary and sit on the weekly, while the 1991-2025 history is revised) is the author's own and n = 9 cannot separate it from a regime shift. One independent event; the idea is rightly gated on the 12-31 October print (≤ 93.9 to add size; ≥ 94.3 kills). Treat as a probe-size idea at most.
