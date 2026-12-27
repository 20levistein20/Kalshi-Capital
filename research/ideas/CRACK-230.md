---
id: CRACK-230
title: Retail diesel-minus-gasoline spread on the AAA day-ahead ladders (the one cell SPREADMR-216 called unwritten) - REJECTED on 127 settled print-days, the spread TRENDS (weekly slope +0.41) instead of reverting, the ladders' two-leg miss has no loading on its deviation (t -0.94), the pre-declared pair loses 16.5c net per pair on 38 days (reversed rule loses 18.2c too); the wholesale half is untestable (10 perp days, EIA page not reachable); dated re-run 2027-01-09
family: crack
desk: P2, P4
mandate: P2
author: "Researcher (crack)"
status: rejected
claimed_by: null
created: 2026-12-27
---

## Hypothesis
SPREADMR-216 named one wholesale-vs-retail cell as unwritten: retail diesel minus retail gasoline (AAA) against the wholesale ULSD-RBOB spread, and parked it at 14 days of product-perp overlap. I ask the part of it the ledger CAN measure today, with no wholesale input: **does the retail spread S = AAA diesel - AAA gas mean-revert at a 1-7 day horizon, so that the two day-ahead ladders (KXDIESELD, KXAAAGASD), each centred on its own last print, mis-centre S in the direction of its deviation from its 28-day mean by more than the two-leg taker wall?** Pre-declared claim: the slope of the ladders' spread error e_S = (print_D - centre_D) - (print_G - centre_G) on the deviation dev = S(t-1) - mean(S over 28 days) is NEGATIVE, and a pair (diesel NO + gas YES when dev > 0, mirrored when dev < 0) pays after fees.

## Mechanism (why the edge would exist, and who is on the other side)
Candidate payer: day-ahead ladder quoters who centre each fuel on its own last print plus drift and do not carry the cross-fuel retail margin (diesel's premium over gas is set by the wholesale distillate-gasoline spread and the seasonal switch; retail should snap back to it). No payer is visible in the data: the ladders' centres are within 0.6-0.75c of the print (PASSTHROUGH-413), and the retail spread in this sample moves WITH its deviation, not against it (below). The mechanism is therefore not supported; it is recorded as tested and rejected.

## Markets and data
- Series: KXDIESELD and KXAAAGASD (the daily ladders, fee flag `['k',1.0,0]`, taker `ceil(0.07*C*P*(1-P))`). Prints from `panel.prints` (events 2026-08-22 .. 12-26, 127 matched dates, 0 calendar gaps). Ladder centres from `panel.history_frames` (hourly CLOSING bid/ask, sizes unknown): the last frame at or before close - h hours, centre = the 0.5 crossing of rung mids. h = 12 gives 53 usable event-days (97 ladders have a width), h = 6 gives 31, **h = 24 gives 0 (the day-ahead ladders are not quoted 24 h out in the history)**.
- Script and output: `research/notes/crack-r-20261227-retail-spread.py`, `.out.txt` (repo root, about 20 s). Side measurement: `research/notes/crack-r-20261227-funding-whatif.out.txt` (`scripts/funding_whatif.py --energy --days 8`, 3 ET days on the engine's bars).
- Clock: slow (30 min); the signal is a daily print.

## Results (every number is in the .out.txt)
1. **The spread does not revert in the print history; it trends.** S: mean 194.4c, sd 20.6c, first 149.2c, last 159.9c; daily change sd 2.09c. Next-day change on the 28-day deviation: slope +0.066 (se 0.010, overlapping rows so the se is optimistic). Seven-day change on the deviation, non-overlapping 7-day pairs in each of the seven weekday phases (the phases share data, they are one estimate, not seven): slope +0.405 to +0.447, se 0.12-0.17, n 15-16 each. The sign is the opposite of the claim. Honest reading: one falling-spread regime in which a lagging 28-day mean is always above the level; it is momentum of one episode, not a finding about retail pricing.
2. **The ladders' spread miss does not load on the deviation.** h = 12: n 53, e_S sd 1.42c, slope -0.0143 per cent of deviation (se 0.0153, t -0.94); h = 6: n 31, sd 0.86c, slope -0.0154 (t -1.19). The signs are as claimed, the t-values are not distinguishable from zero.
3. **The pre-declared trade loses.** h = 12, threshold 1.0 sd, one contract per leg at the rung nearest each centre, taker at the quote, held to the print, one close day = one bet: n 38, mean net -0.165 $/pair, t -1.46, 14 wins, halves -0.454 / +0.124, mean two-leg half-spread 13.6c. **The reversed rule (follow the deviation) loses -0.182 $/pair (t -1.59, 11 wins) on the same 38 days**: the pair costs more than any direction recovers. Sensitivity grid (h 6/12/24 x threshold 0.5/1.0/1.5, all 9 cells looked at, 3 empty at h 24, none selected): the only positive cell is h 6, 1.5 sd, n 14, +0.103 (t +0.84, halves +0.246 / -0.040); the other five non-empty cells are negative.
4. **The wall.** Median one-leg cost at the rung nearest the centre, h = 12: 3.75c of probability (half-spread plus the fee); two legs 7.50c. The ladder-implied sd is 0.75c (median, 97 ladders), so one cent of centre moves an at-the-money rung about 53c of probability and the wall equals a mean directional miss of about 0.14c of the spread. The observed directional miss on the |dev| >= 1 sd days is +0.17c (se 0.26c, n 38): the point estimate sits on the wall and the test cannot see an effect below roughly 0.5c, so this is "not shown", not "shown absent"; the realised pair P&L above is what decides it.
5. **Wholesale half: untestable.** The product perps hold 10 days with both 22:00Z closes (12-10..12-23), about 2 independent weeks. I tried to open the EIA NY Harbor ULSD daily spot page (the source PASSTHROUGH-406 used for gasoline) to extend it over the 127 retail days: the fetch was blocked (`PROVENANCE_REQUIRED`, not answered), so no wholesale ULSD series was read and none is claimed.
6. **Funding is not a cost on these legs today.** Engine funding what-if on the product perps over 3 ET days: RBOB 0.00 bp/day, diesel +1.27 bp/day on the 14:30 ET once-a-day rule (the engine's 0/8/16 ET rule 5.5x larger, -0.74 / +6.92 bp/day), against a 24 bp round trip fee per leg; it does not change any crack conclusion (CRACK-204, 205).

## Expected edge net of fees and spread, and capacity
Measured net -16.5c per pair (taker, 13.6c two-leg half-spread, fee about 2c a leg). Capacity is irrelevant at negative edge: depth is unknown in history frames (sizes 0) and the day-ahead books are thin.

## Kill condition (pre-declared; this idea is rejected, the re-run is a measurement)
- Re-run the script unchanged on **2027-01-09** (product-perp candles reach 30 days, SPREADMR-216 reopen (c)) and again at **60 h = 12 event-days** (today 53). Reopen as a seat candidate only if ALL hold: (a) the print-only 7-day slope on deviation is negative with |t| >= 2 on the non-overlapping pairs, (b) the h = 12 trade has n >= 20 trigger days, mean net > 0 and day-cluster t >= 2 in both halves, (c) the same sign on recorded frames with displayed size (`--mode snaps`; depth is the unknown here). Otherwise it stays closed.
- If a wholesale ULSD and RBOB series (perps from 2027-01-09 or a public spot series opened by the author) is added, test only: slope of the ladders' e_S on (S_retail - S_wholesale - 28-day mean margin), n >= 30 weeks needed, which cannot exist before about 2027-07.

## Risks and failure modes
- LESSONS: a model that reads the ladder's own level is circular (P4-07, P2-05); here the deviation is built from prints only, causally (28-day window ending the day before), and the centre is read from frames strictly before the h-hour mark, so there is no look-ahead, but the unit of evidence is one falling-spread regime.
- History frames give the CLOSING quote of each hour and no depth; a quote the maker would not honour at size makes the 13.6c half-spread an understatement for any real fill.
- The h = 12 sample is 53 of 127 days because ladders without a valid 0.5 crossing or without a frame are dropped; if the dropped days are the volatile ones the miss is understated.
- Nine sensitivity cells and two directions were looked at; nothing is claimed from the one positive cell.
- Nothing here touches the perp cracks CRACK-202/203; no engine or strategy file was changed.

## Sources (each opened by the author; the reviewer opens them again)
- None from the web. The EIA NY Harbor ULSD spot page `eer_epd2dxl0_pf4_y35ny_dpgD.htm` was requested and the fetch was blocked (`PROVENANCE_REQUIRED`); nothing from it is used.
- Repo files read: `research/ideas/CRACK-202..213.md`, `SPREADMR-216.md` (the unwritten cell and its 2027-01-09 reopen), `PASSTHROUGH-406.md` and `-413` note `research/notes/p4-diesel-history-2026-12-26.md` (ladder centre RMSE 0.17-0.63c at 1-12 h), `research/notes/perps-in-history-2026-12-26.md`, `pods/P2/NOTES.md`, `scripts/funding_whatif.py`, `engine/panel.py`.

## Review (source check, 2026-12-27, Head of Research)
VERIFIED WITH CORRECTIONS. The idea cites no web page (its one fetch, EIA, was blocked and nothing from it is used); every source is a repo file, and I read the script output. Checked: 12 h, 1.0 sd pair n 38, mean -0.165 $/pair, t -1.46, 14 wins, halves -0.454 / +0.124; the reversed rule -0.182 (t -1.59); observed directional miss +0.17c, se 0.26c, so the test cannot see below about 0.5c. Correction: "rejected" is stronger than the evidence. This is "not shown" (the pre-declared pair loses, but the test is underpowered), and the idea's own re-run on 2027-01-09 or at 60 event-days stays the open check. No bot is seated on it.
