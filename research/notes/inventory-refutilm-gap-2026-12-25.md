# KXEIAREFUTILM-27JAN29 (Nov-2026 US refinery utilization, first print): which weekly-to-monthly gap applies? (Head of Research subagent, 2026-12-25)

Read-only. Nothing under data/, engine/, fund/, strategies/, tests/ touched. Public connector reads only (`get_market` on three rungs, 09:32Z). Script `inventory-refutilm-gap-2026-12-25.py`, output `.out.txt` (run `python3 -I`, stdlib, no network; the EIA numbers are typed in from pages opened with WebFetch today, see idea INVENTORY-112 Sources). Quotes: `inventory-refutilm-quotes-2026-12-25.json`.

## What is already determined
All November 2026 weekly utilization is published. The EIA 4-week average (WPULEUS3, f=4) prints 96.5 (week ending 11/27) and 97.2 (12/04); linear interpolation of that rolling average to the month end gives a **96.80 weekly proxy for Nov-30**. The contract settles on MOPUEUS2 for November, **first published figure including preliminary** (rules_secondary read live), due about 2027-01-29. The only unknown is the monthly-minus-weekly gap.

## Measured
| Sample | n | gap mean | sd |
|---|---|---|---|
| Novembers 1991-2025 (monthly = current, revised vintage) | 35 | +0.78 | 0.69 |
| Novembers 2015-2025 | 11 | +0.64 | 0.73 |
| all months 2025 (revised) | 12 | +1.28 | 1.16 |
| **all months Jan-Sep 2026 (preliminary prints; Sep is a first print, release 11/30)** | 9 | **-0.03** | 0.50 |

Welch t of 2026 against 2025: -3.50; against the 35-year November history: -3.96. Gap was positive in 29 of 35 Novembers (5 negative, 1 zero) and in 11 of 12 months of 2025, and about zero in 2026. EIA's own PSM page says the monthly figures are "Preliminary data; final data appears in Petroleum Supply Annual, Vol 2", "replaces Petroleum Supply Monthly data". So the long history (and 2025) is the FINAL vintage, while the contract pays the FIRST print. Two stories fit the data equally: (A) preliminary prints sit on the weekly (gap about 0), and the +0.8 is added by the later revision/capacity re-basing; (B) 2026's near-zero gap is a small-sample or temporary regime and the usual +0.8 returns. The ledger holds no first-print history, so I cannot separate A from B today.

## Pricing (live 2026-12-25 09:32Z)
YES bid/ask: >96 .84/.92, >97 .50/.52 (sizes 189 / 426), >98 .07/.17. The >97 mid has moved from .475 (12-22) to .51; it implies a centre at proxy +0.25, exactly halfway between A (96.77) and B (97.58).

Fair P(YES >97): A 0.32 (sd 0.6; 0.36 at sd 0.8), B 0.78 (2015-25: 0.70). Buy NO >97 at 0.50: fee ceil(0.07*100*.5*.5) = $1.75 per 100 (1.75c); break-even P(YES) 0.4825.
EV per contract of NO >97: A +0.16 (+0.12 at sd 0.8), B -0.30 (-0.22). Break-even first-print gap mean +0.28. Mixture needs weight on A above 0.65. YES >96 (.92) and NO >98 (.93) do not clear fee plus model error under A or B (+/-5c either way).

## n and power
One Kalshi event (the three rungs are one bet). Gap samples: 35 revised Novembers, 12 revised 2025 months, 9 preliminary 2026 months (overlapping 4-week windows, one gap per month). Settlement of this one event cannot separate A from B (binary outcome, centre 96.8 vs 97.6 = 0.8 pt vs sd 0.6). The Oct-2026 PSM print on 2026-12-31 is a second, cleaner discriminating observation: proxy at 10/31 is 93.66, so A predicts 93.6 +/- 0.5 and B predicts 94.4 +/- 0.7 (midpoint 94.0). Winner's-curse: I looked at about 12 series (ERCOT/PJM hubs, PortWatch, AAA state ladders, CPI gasoline, state oil) and kept this one.

## Not verified
- EIA weekly (non-averaged) utilization history (f=W returned SERVER_ERROR); the 4-week proxy is interpolated, with 3-4 days of mismatch to the calendar month. The fetch tool summarizes tables, so the 4-week history (1991-2025, Nov/Dec rows) and the monthly table were read through its transcription; the 2025-Nov, 2026 rows appeared identically in two fetches and match INVENTORY-705, other years are single-read.
- No first-print history exists in anything I opened (monthly page shows only the current vintage), so story A is an inference.
- The PSM explanatory notes (how monthly operable capacity is set; monthly capacity moves 18,012-18,044 kb/d in 2026) were not opened; weekly capacity basis unknown.
- Blocked leads, no idea written: ERCOT Houston Hub (KXERCOTHOUM) and PJM Western/AEP-Dayton (KXPJMWESTM, KXPJMAEPDAYM) December RT averages - the month is 80% published, but no keyless month-to-date price series exists (Vistra weekly page and PJM MC Dec-16 deck carry no hub values; ERCOT real_time_spp and PortWatch fetches were refused). IMF PortWatch (KXMAXSHIPSHORMUZ, KXHORMUZZERO) refused as in earlier ideas.
