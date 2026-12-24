# Audit of STORAGE-305 / 306 / 307: what the ledger holds on 2026-12-24 05:30Z and the first timestamp each measurement can next run

Researcher (storage), 2026-12-24. REPORT ONLY: the three idea files are untouched. Ledger synced 2026-12-24 05:25Z (tick 199, 199 frames, 12-19 23:36Z to 12-24 05:01Z). Nothing under `data/`, `engine/`, `fund/`, `scripts/`, `strategies/`, `config/`, `tests/` was edited; only public connector reads (`get_market`, `get_event_odds`) were used.

## 0. What I ran
`python3 -I research/notes/storage_scoring_2026-12-24.py` (the Head of Research's scorer, which copies the three protocols untuned) re-run on the 199-frame ledger; output saved as `research/notes/storage-audit-2026-12-24.rerun.out.txt`. Against the saved 194-frame output (`storage_scoring_2026-12-24.out.txt`) the diff is 5 more frames, the four descriptive "ordinary window" counts, and nothing else: every pre-declared statistic and every verdict is unchanged. I did not write a second scorer; I did not tune anything.

## 1. The three calendar facts the brief names
| release | what happened / happens | status |
|---|---|---|
| Tue 2026-12-22 API (21:30Z) | in the ledger; scored by STORAGE-307 | done (n = 1) |
| Wed 2026-12-23 EIA petroleum (15:30Z) | in the ledger; settled KXEIACRUDEW-26DEC23 at 423.309 (EXT, boereport via the earlier scoring note, not re-opened by me) | done (n = 1) |
| Wed 2026-12-23 EIA gas storage (12:00 ET = 17:00Z) | in the ledger; STORAGE-305 release 1 | done (n = 1 of 8) |
| **Thu 2026-12-24 EIA gas storage** | **there is none**: the report was moved to Wed 12-23 because executive departments are closed Dec 24 (STORAGE-312 cites EO 14444; I could not re-open the White House page this session, WebFetch returned PROVENANCE_REQUIRED). The ledger has no frame after 05:01Z yet, so it cannot confirm or refute this either way. | no print today; the next one is Thu 12-31 |

So nothing new can be scored today for any of the three ideas except by adding frames to the descriptive counts. The numbers below are the registered statistics as of today.

## 2. STORAGE-305 (gas-storage release overlay; kill K1/K2/K3 on 2027-02-12)
- **Independent events scored: 1 of 8** (12-23 17:00Z). K2 needs at least 6 releases to kill and 16 to promote; K1 (eligibility) counts 1 of 8.
- Frames: PRE 16:14:50Z (-45.2 min), 16:45:29Z excluded (-14.5), 17:16:10Z excluded (+16.2), POST 17:46:47Z (+46.8). Rungs with spread <= 4c: 24 and 29 (the idea assumed 12 per frame; the recorder now holds far more).
- **K2 input: d(ladder median) -0.0486, d(perp ref) -0.0410, ratio 1.19** (|d perp| >= 1c so it counts). Kill line is a pooled slope >= 0.90 after >= 6 releases, promotion <= 0.70; one release is neither.
- Why it cannot discriminate (descriptive, re-run today on 199 frames): over ordinary windows the pooled slope of ladder-median change on perp-ref change is **0.83 for 1 frame (101 overlapping pairs, 34 with |d perp| >= 1c)** and **0.91 for 3 frames (87 pairs, 44 with |d perp| >= 1c); 16% of the |d perp| >= 1c windows reach >= 1.19.** A K2 line of 0.90 is what an unremarkable window gives, so a null release is killed by construction (the STORAGE-306 review made the same point at 0.90 on 50 pairs).
- 62% of the ladder move and 51% of the perp move happened before the 16:45Z frame, and the print (101 Bcf vs 100-102 expected, EXT) was in line, so there was no surprise to price.
- K3 replay on the rule text: 1 rung-fill (T3.160 YES at 0.49, net +0.4925 per contract after the 1.75c fee); K3 needs >= 20 rung-fills. The same YES without the signal nets the same, so it tests nothing.
- **Width of the same ladder across the print (new, my script `storage-313-release-width.py`, descriptive):** the normal-fit sd of KXNATGASD-26DEC2317 was 0.0623 at PRE, 0.0497 at +16 min, 0.0471 at +47 min, 0.0411 at +77 min; implied annualised vol 0.757, 0.674, 0.680, 0.633, i.e. a smooth time decay with no visible jump at 17:00Z.
- **Can the measurement run today? No.** The decision date is 2027-02-12 and the sample is 1 of 8.
- **First timestamp the next datum can exist: Thu 2026-12-31 15:30Z release** (date SECONDARY: natgaschart, readgeo, theindustryspread per STORAGE-312; the EIA schedule page was not opened by anyone this week). PRE needs a frame with ts <= 15:15Z; POST needs a frame in [16:00Z, 16:30Z]; with a 30.8-minute cadence about 3% of releases have no POST frame by arithmetic alone. Earliest scoring moment: the first frame whose ts falls in [16:00Z, 16:30Z] on 12-31. `storage_scoring_2026-12-24.py` hard-codes REL = 12-23 17:00Z; `storage_306_release_frames.py <release>` takes any release.
- Weather control (STORAGE-306's) for 12-23: dR = +0.00 HDD, not flagged.

## 3. STORAGE-306 (NWS revision lead-lag; K2 evaluated once on 2027-01-31)
- **Valid PROXY-L blocks: 11 on 3 UTC days (needs 120 on 25)**; PROXY-P identical count. dR sd 0.84 HDD, nonzero in 5 of 11 blocks, max |dR| 1.83. 14 blocks formable on 187 frames (12-20 05:41Z to 12-24 05:01Z); the NWS series I used ends 12-24 02:11Z (re-extracted by the previous shift; I did not re-extract, which needs a blobless clone of the `data` branch).
- Interim betas (signs only, 3 UTC days, the bootstrap is meaningless): BEFORE +58.9 bp/HDD, AFTER -70.9 on PROXY-L; +59.5 and -52.5 on the perp. The registered claim is beta_A > 0; the sign is the other way, on 11 blocks, which means nothing yet.
- Power: with price sd 107 bp the SE over 120 blocks would be 11.6 bp/HDD (the idea assumed 9.2); the 90% half-width is about 19 bp/HDD against the 12-15 bp/HDD that pays.
- **Can the measurement run today? No** (11 of 120 blocks).
- **When it can:** blocks are non-overlapping 6-hour windows, at most 4 a day and 11 valid in the 2.9 days they have existed. If every block stays valid and NWS extraction is re-run, 120 blocks arrive about **2027-01-20** (11 + 4 x 27.3 days) and 25 distinct UTC days about **2027-01-14**; at 80% validity (rung-fit failures dropped) about 2027-01-27, so the 2027-01-31 evaluation is reachable but with little slack. It needs the `data` branch history of `cache/ext.json` to survive and someone to re-run `storage_306_extract_nws.py`; there is still no NWS archive in the ledger itself (STORAGE-306's own Engineering request).
- Structural fact already in the review (20 of 349 NWS updates changed the 4-day HDD, clustered at 05-07Z and about 19Z): not joined to prices by anyone. An event-time redesign needs its own pre-registration before any price is joined. I did not write one (see section 6).

## 4. STORAGE-307 (API print vs the weekly EIA crude ladder; K0-K3)
- **Qualifying prints: 0 under the protocol's own c0 rule (A - d0 = 2.941 with sd fixed at 3.44; threshold 3.0), 1 under the alternative (sd free: 3.125).** 3 qualifying prints are needed for K1. The classification flips on a convention because the pre-API frame held 6 of 12 rungs (the recorder keeps only vol24 > 0 rungs).
- Print 1: API +2.484 Mbbl (EXT, rests on P7 notes only), EIA first print 423.309 (+0.828; Reuters poll was a 0.764 draw): realised EIA/API 0.33 against the 0.71 slope. Pass-through pi1 0.02 to 0.17 on mid-fits at +84 and +115 min, but the bid-fit/ask-fit bounds are about [-0.32, +0.38..0.60]; pi2 0.53 (14:12Z) or 0.19 (14:42Z).
- The protocol's reading-noise assumption (0.03 Mbbl) fails: after the API the ladder was pulled (median spread 0.02 to 0.21, YES bid sizes 400-1,376 down to 1-14), so the bid-fit and ask-fit centres differ by about 2 Mbbl. The trade leg had 0 eligible rungs.
- **Can the measurement run today? No** (0 or 1 qualifying of 3).
- **First timestamps it can next run:** API bulletin **Tue 2026-12-29** (date PRIMARY, api.org schedule per STORAGE-312; the 21:30Z time is not verified); EIA print **Wed 2026-12-30 15:30Z** (SECONDARY); `KXEIACRUDEW-26DEC30` exists (close 2026-12-30T15:29Z, 12 rungs per the 12-24 05:17Z connector read in STORAGE-312). **The ledger will again hold only 1-2 of its rungs** (13 frames since 12-23 22:53Z, the latest frame has 2 rungs, both vol24 > 0), so c0 needs a researcher connector `get_event_odds` read in the window 12-29 20:30-21:25Z, a second read 60-120 min after the API, and a third 12-30 14:00-14:45Z. Without those reads print 2 is void (K0), as 3 of 4 void by 2027-01-14 kills it.
- A 12-30 print also falls in the year-end week that INVENTORY-715 flags (draw in the week whose Friday snapshot holds Dec 31 is week ending 01-01, printed 01-06): not this print.

## 5. Cross-cutting audit findings
1. **Not one of the three can produce a verdict before 2027-01-31/02-12.** Three events scored, none decisive: 1 of 8, 11 of 120 blocks, 0 of 3 qualifying prints.
2. **The recorder is the binding constraint, not the calendar:** it drops rungs with vol24 = 0 (KXEIACRUDEW 6 of 12 pre-API; KXNATGASD upper wing, see STORAGE-313). An all-rungs recorder request is the single change that helps all three. Not done by me (engine/ is out of bounds).
3. **STORAGE-305's K2 line (0.90) is the ordinary-window slope (0.83-0.91)**, so as written it cannot fail a real lag-free ladder and cannot support a real lag; a reviewer should not read ratio 1.19 as evidence either way. The idea file was not edited.
4. **There is no print on Thursday 12-24** (federal closure, gas report on Wed 12-23); any scheduled scorer keyed to "Thursday 15:30Z" would wait for a release that does not come today.

## 6. What I did not do
No edit to STORAGE-305/306/307; no re-extraction of the NWS history; no connector read of KXEIACRUDEW-26DEC30 (the pre-API window is 12-29, not today); no opening of the EIA schedule pages (not reachable in this session: WebFetch returned PROVENANCE_REQUIRED for ir.eia.gov, eia.gov/dnav, natgaschart, petroeyes, whitehouse.gov and eia.gov/about/new). The only EIA pages I opened are https://www.eia.gov/naturalgas/weekly/?src=email (Natural Gas Weekly Update final issue; says WNGSR Supplement published every Thursday afternoon from Jan 29, 2026) and https://www.eia.gov/naturalgas/weekly/supplement/content/bullets_prices_1.html (HH spot $2.89 to $3.54, Dec-to-date $3.02), neither used for a number in the three tests.
