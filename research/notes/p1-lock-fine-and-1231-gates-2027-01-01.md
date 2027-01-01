# P1: same-close lock on the two-minute books, the 12-31 gates, and the 24 h crude wings (Quant P1, 2027-01-01 ~13:10Z)

Three date-ready checks, all read-only, none a claim of edge. No bot built, READY TO SEAT: none.

## 1. CROSSTENOR-630 re-open test (pre-registered in the idea file on 12-30): FAILED to re-open
Script `research/notes/code/p1_samestrike_lock_scan_fine_2027-01-01.py` (out file beside it): the 12-30 lock scan unchanged, on
`panel.frames('data', fine=True)` (30-minute frames plus every near-close two-minute frame; near-close frames are PARTIAL).
3,598 frames (2026-12-19 to 2027-01-01 12:20Z), 2,294 same-strike pairs (Brent D/W/MON, WTI D/W/DIRY), 119,450 nested pairs: **0 locks after
the taker fee**, 0 closes with a lock of 1c and 20+ contracts (the bar was 5 closes). Blind subagent re-derivation (own script, `na` checked
equal to 1 - yb on 38,865 books): identical counts; best net -1c in both kinds, and the best gross edge anywhere was one tick against about 2c
of fees. CROSSTENOR-630 stays killed. Limit: a lock that lived between two-minute frames is not seen.

## 2. Gates on the 12-31 closes (`python3 -I pods/P1/desk/gates.py`, plus `--events KXWTI-26DEC3118,KXBRENTW-26DEC3117`)
- G3 (frozen 12-29, before the expiry existed): "no one-day step in mean B above 0.50 across the 12-30 expiry". Re-run of the baseline on 312 frames:
  mean B (perp ref - KXBRENTD ladder median, previous-frame ref) 12-28 +0.148, 12-29 +0.089, **12-30 +0.059, 12-31 -0.091**; the step across the expiry is
  -0.15 (sd of steps 0.155). **The prediction holds** (n = 1 expiry: no claim). The -0.5 Brent offset input is not supported: B has gone to about 0.
- G2 (V1 ladder, u = F(print)), new events: KXBRENTD-26DEC3117 print 90.12: h24 median 85.42 (print 2.71 sigma off, u beyond the top rung), h8 u 0.794, h4 u 0.731.
  KXWTI-26DEC3118 print 80.87: h24 median 77.32 (u 0.969, 2.21 sigma), h8 u 0.364, h4 u 0.661. Weekly and monthly prints equal the daily's (90.12 three times;
  WTI daily = WTIW 80.87). KXWTIDIRY-26DEC31H1430: still no print on file.
- Reading: Brent rose about 4.7 and WTI about 3.5 in the 24 h before these closes, the same day and the same direction (one shock, not two), and both 24 h
  ladders missed it. By 8 h the ladder had caught up (u 0.36 to 0.79) and at 4 h it is centred. PIT u at h24 over all recorded crude closes now on file
  (12-21..12-31, 11 events with a usable frame; Brent 12-24 had too few rungs; the 12-21..12-24 values are from `p1-pit-2026-12-26.out.txt`, the rest from `gates.py`): 0.73, 0.71, 1.0, 1.0, 0.04, 0.04, 0.39 (WTI 12-24), 0.40, 0.26, above the top rung (Brent 12-31), 0.97: six in the outer tails, on three independent days (12-22, 12-23, 12-31). Suggestive of a
  24 h ladder that is too narrow, n = 3 independent shock days, so it is a lead for the next cell below, nothing more.

## 3. Is the too-narrow 24 h crude ladder buyable? No: the wings are priced right.
`python3 scripts/cell.py --series KXBRENTD,KXWTI --band B --side S --h 23-25 --tried 802` (four cells, all run, the whole set reported):
| band | side | verdict line (whole) |
|---|---|---|
| 2-10c | YES | positive but not told apart from luck: +0.35c over 80 close days, t 0.15 (bar 2.0) |
| 90-98c | YES | LOSES: -3.10c a contract over 81 close days |
| 2-10c | NO | LOSES: -3.51c a contract over 80 close days |
| 90-98c | NO | positive but not told apart from luck: +0.03c over 81 close days, t 0.01 (bar 2.0) |
Candle quotes, hourly closes, size unknown. The fat tails the PIT shows are in the prices: a wing buyer pays for them. Measured null for a taker at 24 h on both
wings of both crude dailies; do not build a 24 h tail-buyer. (It agrees with the lead table: no pooled daily cell 6 h or further out reaches t 2.)

## What is left for the desk
Every ladder-quote lead on crude is now a board row, a registered look (HO-P1-001, power UNLIKELY TO PASS, left unspent) or a measured null. The desk still
has no frequent independent mechanism; the next build has to come from a fair outside the Kalshi ladder (EIA/API print, a curve with the roll calendar), which
the shell cannot fetch: that needs a data request to Engineering or Research, not another scan.
