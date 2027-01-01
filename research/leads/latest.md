# The lead table: one declared grid, by close day, ranked by when the board could read it

Generated 2027-01-01 06:55Z by `scripts/leads.py`. In-sample history only (close days 2026-08-22 to 2026-12-19; the hold-out is not opened). Grid: 7 windows x 6 bands x 2 sides x every pool = 3360 cells looked at, **798 with 20+ close days counted**. The scan's own bar: t 3.84 (one-sided 0.05 over 798). The forward board's bar: t 3.12, 20 close days at least.

**This is a list of proposals, not evidence.** Hourly closing quotes, no size, the ask assumed takeable, 798 cells looked at. A row's next step is `cell.py` with `--tried 798` (mirror, horizons, recorded size), then `forward.py register` for a gated file and a hold-out registration only for a cell you would seat with size. A short-tail book (wins a few cents, loses 90) flatters t: read `losing days` first. `readable by` assumes the in-sample mean and spread hold forward; the figure in brackets assumes half the mean.

Counts: SURVIVES THE SCAN 6, LEAD UNDER THE SCAN'S BAR 24, UNPROVEN (no losing day) 8, ONE HALF ONLY 0, NOT TOLD APART FROM LUCK 244, LOSES 99, MEASURED NULL 417.

## SURVIVES THE SCAN (holds by close day, both halves positive, a losing day seen, t over the scan's bar)

| # | pool | desk | side, YES mid | h to settle | close days (a week) | net / day | t | losing days | worst | halves | days to the board's bar (at half the mean) | readable by (at half) | a group without its strongest series |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | KXNATGASD | P3,P8 | NO 10-25c | 1h | 49 (3.0) | +10.85c | +4.98 | 2 | -86.8c | +9.42 / +12.21 | 20 (78) | 2027-02-17 (2027-07-05) | - |
| 2 | DAILY | - | NO 10-25c | 1h | 90 (5.2) | +7.85c | +4.54 | 12 | -81.1c | +8.26 / +7.43 | 43 (171) | 2027-02-27 (2027-08-17) | +5.92c, t +2.52 on 81 days (no KXAAAGASD) |
| 3 | KXDIESELD | P2,P4,P8 | NO 10-25c | 2h | 40 (2.3) | +10.38c | +4.08 | 1 | -85.9c | +12.79 / +7.97 | 24 (94) | 2027-03-14 (2027-10-10) | - |
| 4 | ALL | - | NO 2-10c | 1h | 114 (6.6) | +1.90c | +4.01 | 8 | -36.8c | +2.20 / +1.60 | 70 (277) | 2027-03-15 (2027-10-19) | +1.54c, t +2.84 on 101 days (no KXAAAGASD) |
| 5 | KXCOPPERD | P7 | NO 2-10c | 12h | 45 (2.7) | +2.11c | +3.93 | 2 | -17.8c | +1.41 / +2.77 | 29 (114) | 2027-03-17 (2027-10-22) | - |
| 6 | DAILY | - | NO 2-10c | 1h | 114 (6.6) | +2.09c | +3.95 | 6 | -46.7c | +2.11 / +2.07 | 72 (286) | 2027-03-18 (2027-10-29) | +1.53c, t +1.54 on 109 days (no KXWTI) |

Next command for each row (paste, add `--out research/notes/<name>.md`):

1. `python3 scripts/cell.py --series KXNATGASD --band 10-25 --side no --h 0.5-1.5 --tried 798`
2. `python3 scripts/cell.py --series KXAAAGASD,KXBRENTD,KXCOPPERD,KXDIESELD,KXGOLDD,KXNATGASD,KXSILVERD,KXTTFD,KXWTI --band 10-25 --side no --h 0.5-1.5 --tried 798`
3. `python3 scripts/cell.py --series KXDIESELD --band 10-25 --side no --h 1.5-2.5 --tried 798`
4. `python3 scripts/cell.py --series KXAAAGASD,KXAAAGASM,KXAAAGASMAXM,KXAAAGASW,KXBRENTD,KXBRENTMON,KXBRENTW,KXCOPPERD,KXCOPPERMON,KXCOPPERW,KXDIESELD,KXDIESELMON,KXDIESELW,KXEIACRUDEW,KXERCOTHOUM,KXERCOTNORTHM,KXGOLDD,KXGOLDMON,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASD,KXNATGASMON,KXNATGASW,KXSILVERD,KXSILVERMON,KXSILVERW,KXSPRLVL,KXTTFD,KXTTFMON,KXTTFW,KXUSGASCPI,KXWTI,KXWTIHIGHM,KXWTIMAX,KXWTIW --band 2-10 --side no --h 0.5-1.5 --tried 798`
5. `python3 scripts/cell.py --series KXCOPPERD --band 2-10 --side no --h 11.5-12.5 --tried 798`
6. `python3 scripts/cell.py --series KXAAAGASD,KXBRENTD,KXCOPPERD,KXDIESELD,KXGOLDD,KXNATGASD,KXSILVERD,KXTTFD,KXWTI --band 2-10 --side no --h 0.5-1.5 --tried 798`

## LEAD UNDER THE SCAN'S BAR (holds at t 2, not at the scan's bar: most of these are what 798 looks produce by luck)

| # | pool | desk | side, YES mid | h to settle | close days (a week) | net / day | t | losing days | worst | halves | days to the board's bar (at half the mean) | readable by (at half) | a group without its strongest series |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | KXAAAGASD | P2,P4,P8 | YES 90-98c | 3h | 64 (3.7) | +3.01c | +3.65 | 1 | -46.7c | +2.01 / +4.02 | 47 (188) | 2027-03-30 (2027-12-19) | - |
| 2 | KXSILVERD | P6,P8 | NO 2-10c | 12h | 51 (3.1) | +2.28c | +3.53 | 2 | -22.8c | +1.83 / +2.70 | 40 (160) | 2027-04-02 (2027-12-31) | - |
| 3 | ALL | - | NO 2-10c | 2h | 114 (6.6) | +1.56c | +3.37 | 12 | -30.7c | +2.20 / +0.91 | 98 (391) | 2027-04-14 (2028-02-17) | +1.33c, t +2.60 on 102 days (no KXAAAGASD) |
| 4 | ALL | - | NO 10-25c | 1h | 95 (5.5) | +6.24c | +3.19 | 16 | -84.9c | +7.77 / +4.75 | 91 (364) | 2027-04-26 (2028-04-05) | +4.37c, t +1.77 on 86 days (no KXAAAGASD) |
| 5 | KXGOLDD | P6,P8 | NO 10-25c | 6h | 66 (4.0) | +8.24c | +2.88 | 6 | -85.9c | +10.55 / +5.93 | 78 (311) | 2027-05-18 (2028-07-01) | - |
| 6 | WEEKLY | - | YES 75-90c | 3h | 33 (2.0) | +9.46c | +2.89 | 2 | -83.0c | +7.14 / +11.65 | 39 (154) | 2027-05-19 (2028-06-30) | +8.55c, t +2.32 on 29 days (no KXEIACRUDEW) |
| 7 | KXCOPPERD | P7 | NO 2-10c | 6h | 65 (3.9) | +1.69c | +2.78 | 2 | -30.5c | +1.57 / +1.81 | 82 (328) | 2027-05-27 (2028-08-08) | - |
| 8 | KXNATGASD | P3,P8 | YES 90-98c | 12h | 23 (1.4) | +3.23c | +2.70 | 1 | -21.1c | +2.88 / +3.56 | 31 (123) | 2027-06-06 (2028-09-12) | - |
| 9 | KXDIESELD | P2,P4,P8 | YES 50-75c | 3h | 23 (1.3) | +18.62c | +2.75 | 3 | -69.5c | +12.54 / +24.21 | 30 (119) | 2027-06-06 (2028-09-13) | - |
| 10 | WEEKLY | - | YES 50-75c | 2h | 21 (1.3) | +16.90c | +2.68 | 4 | -64.5c | +18.69 / +15.27 | 29 (114) | 2027-06-11 (2028-09-27) | +13.65c, t +1.78 on 21 days (no KXNATGASW) |
| 11 | WEEKLY | - | YES 75-90c | 2h | 31 (1.9) | +10.09c | +2.67 | 2 | -91.6c | +3.72 / +16.06 | 43 (171) | 2027-06-12 (2028-10-07) | +9.09c, t +2.02 on 26 days (no KXEIACRUDEW) |
| 12 | KXNATGASD | P3,P8 | YES 90-98c | 1h | 54 (3.3) | +1.73c | +2.59 | 2 | -23.0c | +1.76 / +1.71 | 79 (314) | 2027-06-20 (2028-11-06) | - |
| 13 | KXDIESELD | P2,P4,P8 | NO 10-25c | 1h | 27 (1.6) | +9.16c | +2.57 | 1 | -81.1c | +13.13 / +5.48 | 40 (160) | 2027-06-28 (2028-12-12) | - |
| 14 | KXAAAGASD | P2,P4,P8 | NO 10-25c | 1h | 39 (2.3) | +9.10c | +2.56 | 2 | -86.8c | +13.99 / +4.45 | 58 (232) | 2027-06-28 (2028-12-15) | - |
| 15 | DAILY | - | NO 2-10c | 2h | 114 (6.6) | +1.58c | +2.53 | 9 | -47.0c | +2.22 / +0.95 | 174 (695) | 2027-07-03 (2029-01-02) | +0.97c, t +0.91 on 109 days (no KXWTI) |
| 16 | WEEKLY | - | YES 50-75c | 6h | 28 (1.7) | +14.57c | +2.51 | 5 | -69.5c | +21.92 / +7.22 | 44 (174) | 2027-07-04 (2028-12-28) | +10.05c, t +1.50 on 23 days (no KXAAAGASW) |
| 17 | KXBRENTD | P1,P2,P8 | NO 10-25c | 2h | 50 (3.0) | +8.22c | +2.44 | 3 | -86.8c | +10.71 / +5.73 | 82 (327) | 2027-07-10 (2029-01-29) | - |
| 18 | KXCOPPERD | P7 | NO 75-90c | 24h | 53 (3.2) | +14.28c | +2.25 | 34 | -27.4c | +13.73 / +14.81 | 103 (410) | 2027-08-14 (2029-06-16) | - |
| 19 | KXWTI | P1,P2,P8 | NO 50-75c | 48h | 37 (2.3) | +17.30c | +2.22 | 15 | -48.7c | +2.49 / +31.34 | 74 (293) | 2027-08-17 (2029-06-22) | - |
| 20 | ALL | - | YES 90-98c | 1h | 102 (5.9) | +1.30c | +2.24 | 14 | -28.4c | +2.29 / +0.31 | 199 (794) | 2027-08-23 (2029-07-23) | +0.92c, t +1.38 on 95 days (no KXDIESELD) |

4 more in `latest.json`.

Next command for each row (paste, add `--out research/notes/<name>.md`):

1. `python3 scripts/cell.py --series KXAAAGASD --band 90-98 --side yes --h 2.5-3.5 --tried 798`
2. `python3 scripts/cell.py --series KXSILVERD --band 2-10 --side no --h 11.5-12.5 --tried 798`
3. `python3 scripts/cell.py --series KXAAAGASD,KXAAAGASM,KXAAAGASMAXM,KXAAAGASW,KXBRENTD,KXBRENTMON,KXBRENTW,KXCOPPERD,KXCOPPERMON,KXCOPPERW,KXDIESELD,KXDIESELMON,KXDIESELW,KXEIACRUDEW,KXERCOTHOUM,KXERCOTNORTHM,KXGOLDD,KXGOLDMON,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASD,KXNATGASMON,KXNATGASW,KXSILVERD,KXSILVERMON,KXSILVERW,KXSPRLVL,KXTTFD,KXTTFMON,KXTTFW,KXUSGASCPI,KXWTI,KXWTIHIGHM,KXWTIMAX,KXWTIW --band 2-10 --side no --h 1.5-2.5 --tried 798`
4. `python3 scripts/cell.py --series KXAAAGASD,KXAAAGASM,KXAAAGASMAXM,KXAAAGASW,KXBRENTD,KXBRENTMON,KXBRENTW,KXCOPPERD,KXCOPPERMON,KXCOPPERW,KXDIESELD,KXDIESELMON,KXDIESELW,KXEIACRUDEW,KXERCOTHOUM,KXERCOTNORTHM,KXGOLDD,KXGOLDMON,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASD,KXNATGASMON,KXNATGASW,KXSILVERD,KXSILVERMON,KXSILVERW,KXSPRLVL,KXTTFD,KXTTFMON,KXTTFW,KXUSGASCPI,KXWTI,KXWTIHIGHM,KXWTIMAX,KXWTIW --band 10-25 --side no --h 0.5-1.5 --tried 798`
5. `python3 scripts/cell.py --series KXGOLDD --band 10-25 --side no --h 5.5-6.5 --tried 798`
6. `python3 scripts/cell.py --series KXAAAGASMAXM,KXAAAGASW,KXBRENTW,KXCOPPERW,KXDIESELW,KXEIACRUDEW,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASW,KXSILVERW,KXSPRLVL,KXTTFW,KXWTIMAX,KXWTIW --band 75-90 --side yes --h 2.5-3.5 --tried 798`
7. `python3 scripts/cell.py --series KXCOPPERD --band 2-10 --side no --h 5.5-6.5 --tried 798`
8. `python3 scripts/cell.py --series KXNATGASD --band 90-98 --side yes --h 11.5-12.5 --tried 798`
9. `python3 scripts/cell.py --series KXDIESELD --band 50-75 --side yes --h 2.5-3.5 --tried 798`
10. `python3 scripts/cell.py --series KXAAAGASMAXM,KXAAAGASW,KXBRENTW,KXCOPPERW,KXDIESELW,KXEIACRUDEW,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASW,KXSILVERW,KXSPRLVL,KXTTFW,KXWTIMAX,KXWTIW --band 50-75 --side yes --h 1.5-2.5 --tried 798`
11. `python3 scripts/cell.py --series KXAAAGASMAXM,KXAAAGASW,KXBRENTW,KXCOPPERW,KXDIESELW,KXEIACRUDEW,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASW,KXSILVERW,KXSPRLVL,KXTTFW,KXWTIMAX,KXWTIW --band 75-90 --side yes --h 1.5-2.5 --tried 798`
12. `python3 scripts/cell.py --series KXNATGASD --band 90-98 --side yes --h 0.5-1.5 --tried 798`
13. `python3 scripts/cell.py --series KXDIESELD --band 10-25 --side no --h 0.5-1.5 --tried 798`
14. `python3 scripts/cell.py --series KXAAAGASD --band 10-25 --side no --h 0.5-1.5 --tried 798`
15. `python3 scripts/cell.py --series KXAAAGASD,KXBRENTD,KXCOPPERD,KXDIESELD,KXGOLDD,KXNATGASD,KXSILVERD,KXTTFD,KXWTI --band 2-10 --side no --h 1.5-2.5 --tried 798`
16. `python3 scripts/cell.py --series KXAAAGASMAXM,KXAAAGASW,KXBRENTW,KXCOPPERW,KXDIESELW,KXEIACRUDEW,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASW,KXSILVERW,KXSPRLVL,KXTTFW,KXWTIMAX,KXWTIW --band 50-75 --side yes --h 5.5-6.5 --tried 798`
17. `python3 scripts/cell.py --series KXBRENTD --band 10-25 --side no --h 1.5-2.5 --tried 798`
18. `python3 scripts/cell.py --series KXCOPPERD --band 75-90 --side no --h 23.5-24.5 --tried 798`
19. `python3 scripts/cell.py --series KXWTI --band 50-75 --side no --h 47.5-48.5 --tried 798`
20. `python3 scripts/cell.py --series KXAAAGASD,KXAAAGASM,KXAAAGASMAXM,KXAAAGASW,KXBRENTD,KXBRENTMON,KXBRENTW,KXCOPPERD,KXCOPPERMON,KXCOPPERW,KXDIESELD,KXDIESELMON,KXDIESELW,KXEIACRUDEW,KXERCOTHOUM,KXERCOTNORTHM,KXGOLDD,KXGOLDMON,KXGOLDW,KXHORMUZPEAK,KXHORMUZWEEKLY,KXNATGASD,KXNATGASMON,KXNATGASW,KXSILVERD,KXSILVERMON,KXSILVERW,KXSPRLVL,KXTTFD,KXTTFMON,KXTTFW,KXUSGASCPI,KXWTI,KXWTIHIGHM,KXWTIMAX,KXWTIW --band 90-98 --side yes --h 0.5-1.5 --tried 798`

## The map: the pooled grids whole (what the rows above were picked from)

**DAILY** (cents a contract by close day, t in brackets; `.` = under 20 close days)

| YES mid | 1h NO / YES | 2h NO / YES | 3h NO / YES | 6h NO / YES | 12h NO / YES | 24h NO / YES | 48h NO / YES |
|---|---|---|---|---|---|---|---|
| 2-10c | +2.1 (+3.9) / -4.7 (-8.9) | +1.6 (+2.5) / -4.2 (-6.7) | -0.2 (-0.2) / -2.3 (-2.4) | +0.6 (+0.7) / -3.1 (-3.5) | -0.1 (-0.1) / -2.4 (-2.3) | -0.7 (-0.7) / -2.9 (-2.7) | -0.7 (-0.2) / -3.3 (-1.0) |
| 10-25c | +7.8 (+4.5) / -12.0 (-6.9) | +3.3 (+1.7) / -7.4 (-3.7) | +2.1 (+1.1) / -6.0 (-3.0) | +2.3 (+1.1) / -6.3 (-3.2) | -2.7 (-1.1) / -1.5 (-0.6) | -4.7 (-1.8) / -0.1 (-0.0) | -4.7 (-0.9) / -0.6 (-0.1) |
| 25-50c | +2.3 (+0.6) / -8.1 (-2.2) | -1.8 (-0.5) / -3.9 (-1.2) | -3.5 (-1.1) / -2.1 (-0.6) | -5.4 (-1.8) / -0.2 (-0.1) | +0.5 (+0.2) / -6.2 (-2.2) | +0.1 (+0.0) / -6.2 (-1.9) | +0.7 (+0.1) / -7.2 (-1.1) |
| 50-75c | -10.3 (-3.3) / +4.5 (+1.5) | -7.3 (-2.4) / +1.7 (+0.6) | -7.2 (-2.4) / +1.8 (+0.6) | -8.0 (-2.8) / +2.3 (+0.8) | -5.9 (-2.0) / +0.3 (+0.1) | +0.5 (+0.1) / -6.5 (-2.0) | +10.1 (+1.5) / -16.6 (-2.5) |
| 75-90c | -5.5 (-2.0) / +1.3 (+0.5) | -6.0 (-3.1) / +1.9 (+1.0) | -5.9 (-3.2) / +1.9 (+1.0) | -6.7 (-3.4) / +2.6 (+1.4) | -4.3 (-2.0) / +0.2 (+0.1) | +3.6 (+1.2) / -8.4 (-2.8) | +6.0 (+1.1) / -11.5 (-2.0) |
| 90-98c | -3.9 (-5.9) / +1.3 (+1.9) | -3.4 (-3.8) / +0.8 (+0.9) | -3.7 (-6.0) / +1.1 (+1.9) | -3.5 (-3.4) / +1.0 (+0.9) | -1.4 (-1.0) / -1.2 (-0.9) | +0.9 (+0.5) / -4.6 (-2.5) | +1.6 (+0.4) / -5.6 (-1.5) |

**WEEKLY** (cents a contract by close day, t in brackets; `.` = under 20 close days)

| YES mid | 1h NO / YES | 2h NO / YES | 3h NO / YES | 6h NO / YES | 12h NO / YES | 24h NO / YES | 48h NO / YES |
|---|---|---|---|---|---|---|---|
| 2-10c | -1.0 (-0.4) / -1.8 (-0.8) | -0.9 (-0.4) / -1.8 (-0.8) | -1.1 (-0.5) / -1.5 (-0.7) | -3.2 (-1.1) / +0.5 (+0.2) | -1.0 (-0.5) / -1.6 (-0.7) | -1.4 (-0.6) / -1.1 (-0.5) | -0.8 (-0.4) / -1.8 (-0.9) |
| 10-25c | -3.7 (-0.5) / -0.7 (-0.1) | -4.6 (-0.6) / +0.4 (+0.1) | -5.0 (-0.8) / +0.5 (+0.1) | -6.9 (-1.2) / +2.7 (+0.5) | -2.1 (-0.4) / -2.0 (-0.4) | -4.5 (-0.8) / +0.2 (+0.0) | -5.5 (-1.0) / +1.1 (+0.2) |
| 25-50c | -21.0 (-2.1) / +14.8 (+1.5) | -12.0 (-1.6) / +6.2 (+0.8) | +8.1 (+1.1) / -13.7 (-1.9) | -1.7 (-0.2) / -4.4 (-0.6) | -2.2 (-0.3) / -3.6 (-0.6) | -3.4 (-0.6) / -2.3 (-0.4) | -1.3 (-0.2) / -4.5 (-0.7) |
| 50-75c | . / . | -22.7 (-3.6) / +16.9 (+2.7) | -19.0 (-3.1) / +12.8 (+2.1) | -20.5 (-3.5) / +14.6 (+2.5) | -11.0 (-1.9) / +5.0 (+0.9) | +1.7 (+0.3) / -7.4 (-1.2) | -4.4 (-0.7) / -1.2 (-0.2) |
| 75-90c | -8.5 (-1.4) / +3.9 (+0.7) | -14.4 (-3.8) / +10.1 (+2.7) | -14.0 (-4.3) / +9.5 (+2.9) | -8.7 (-2.1) / +4.5 (+1.1) | -4.6 (-1.0) / +0.3 (+0.1) | -3.6 (-0.8) / -0.6 (-0.1) | +1.3 (+0.3) / -5.8 (-1.2) |
| 90-98c | -5.6 (-5.2) / +2.2 (+2.1) | -4.6 (-3.2) / +1.4 (+1.0) | -3.4 (-1.8) / +0.6 (+0.3) | -2.4 (-1.2) / -0.2 (-0.1) | -2.8 (-1.5) / +0.2 (+0.1) | -2.1 (-1.2) / -0.5 (-0.3) | -1.8 (-0.9) / -1.0 (-0.5) |

## MEASURED NULL on both sides: no taker pays there (100 of the grid's places; 417 cells lose over 40+ close days in all). The 20 largest samples

| pool | YES mid | h to settle | NO: days, net / day (t) | YES: days, net / day (t) |
|---|---|---|---|---|
| DAILY | 2-10c | 12h | 117, -0.15c (-0.14) | 117, -2.43c (-2.34) |
| ALL | 90-98c | 12h | 113, -1.78c (-1.55) | 113, -0.84c (-0.73) |
| DAILY | 90-98c | 12h | 113, -1.37c (-0.97) | 113, -1.21c (-0.86) |
| DAILY | 2-10c | 3h | 108, -0.17c (-0.18) | 108, -2.32c (-2.37) |
| ALL | 10-25c | 12h | 107, -2.96c (-1.27) | 107, -1.25c (-0.54) |
| DAILY | 10-25c | 12h | 107, -2.65c (-1.07) | 107, -1.48c (-0.60) |
| ALL | 75-90c | 12h | 101, -3.27c (-1.55) | 101, -0.86c (-0.41) |
| ALL | 25-50c | 3h | 101, -1.08c (-0.38) | 101, -4.54c (-1.61) |
| DAILY | 25-50c | 3h | 100, -3.54c (-1.09) | 100, -2.07c (-0.64) |
| ALL | 50-75c | 12h | 99, -5.61c (-2.03) | 99, -0.12c (-0.04) |
| ALL | 25-50c | 6h | 97, -4.35c (-1.61) | 97, -1.31c (-0.49) |
| DAILY | 25-50c | 6h | 97, -5.39c (-1.81) | 97, -0.16c (-0.05) |
| ALL | 25-50c | 2h | 94, -2.06c (-0.69) | 94, -3.63c (-1.21) |
| ALL | 25-50c | 1h | 91, -1.06c (-0.30) | 91, -4.81c (-1.36) |
| DAILY | 25-50c | 2h | 90, -1.76c (-0.52) | 90, -3.91c (-1.15) |
| ALL | 2-10c | 24h | 85, -0.87c (-0.98) | 85, -2.62c (-2.95) |
| ALL | 50-75c | 24h | 85, -0.41c (-0.16) | 85, -5.70c (-2.19) |
| ALL | 25-50c | 24h | 84, -1.94c (-0.73) | 84, -4.24c (-1.59) |
| DAILY | 10-25c | 24h | 84, -4.66c (-1.77) | 84, -0.09c (-0.03) |
| DAILY | 2-10c | 24h | 83, -0.73c (-0.67) | 83, -2.91c (-2.69) |

## Pools

- **DAILY** (9): KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXNATGASD, KXSILVERD, KXTTFD, KXWTI
- **WEEKLY** (15): KXAAAGASMAXM, KXAAAGASW, KXBRENTW, KXCOPPERW, KXDIESELW, KXEIACRUDEW, KXGOLDW, KXHORMUZPEAK, KXHORMUZWEEKLY, KXNATGASW, KXSILVERW, KXSPRLVL, KXTTFW, KXWTIMAX, KXWTIW
- **MONTHLY** (8): KXAAAGASM, KXBRENTMON, KXCOPPERMON, KXDIESELMON, KXGOLDMON, KXNATGASMON, KXSILVERMON, KXUSGASCPI
- **ALL** (36): KXAAAGASD, KXAAAGASM, KXAAAGASMAXM, KXAAAGASW, KXBRENTD, KXBRENTMON, KXBRENTW, KXCOPPERD, KXCOPPERMON, KXCOPPERW, KXDIESELD, KXDIESELMON, KXDIESELW, KXEIACRUDEW, KXERCOTHOUM, KXERCOTNORTHM, KXGOLDD, KXGOLDMON, KXGOLDW, KXHORMUZPEAK, KXHORMUZWEEKLY, KXNATGASD, KXNATGASMON, KXNATGASW, KXSILVERD, KXSILVERMON, KXSILVERW, KXSPRLVL, KXTTFD, KXTTFMON, KXTTFW, KXUSGASCPI, KXWTI, KXWTIHIGHM, KXWTIMAX, KXWTIW

Unproven cells (no losing day yet): 8; one half only: 0; positive, not told apart from luck: 244. All counted cells: `latest.json`.
