# P8: how the quote state flickers in the last 3 hours, and what a resting post-only quote would have met (MEASUREMENT ONLY)

Desk P8 (Flow and market making), quant researcher, 2026-12-29. Paper money. **MEASUREMENT ONLY: this is not an edge, a rule or a bot.**
Reproduce (3 s): `bash scripts/sync_data.sh && python3 research/notes/p8-quote-state-flicker-2026-12-29.py > research/notes/p8-quote-state-flicker-2026-12-29.out.txt`
Every number below is a row of the `.out.txt` (row ids `Lnnn`); the script reruns as close days are added.

## Sample, stated plainly
- **n independent close days = 2** (UTC dates 12-27 and 12-28), **8 events** (one event = one bet, nested rungs are not independent):
  AAA gasoline and diesel closed 12-27 04:59Z and 12-28 04:59Z (2 events each); natgas, Brent, gold, silver closed 12-28 22:00Z (1 each).
  Day 12-27 holds only AAA and diesel (1c spreads, 1,000 contracts shown, quiet); the other five series are one day, one event each.
  The 12-29 04:59Z AAA/diesel close is not in yet (the script skips an event until its close is behind the last frame).
- **KXWTI contributes nothing**: every rung was one-sided (`99/--` or `--/01`) in all of its near-close frames, so no state exists to measure.
- 941 near-close frames (`fine == 1`), 12-27 01:59Z to 12-29 02:50Z, median spacing 120 s, 2 unlinked steps (> 200 s) which no statistic spans.
  Only two-sided rungs (bid and ask, ask > bid) with 0 < h <= 3 count. Cells show POOLED over frames / EV = mean of the event's own rate.
- **262 looks** (every printed row is a cut: series x bucket x cell x day, plus the `interior` scope). One parameter setting was run (window 5 frames,
  trigger 2c, gap 200 s), none tuned. No significance test is printed: with 2 days it would be fiction.
- Cross-check: the natgas 1-3 h numbers (bid moved 51.7% of 1,447 pairs; bid quote at the median filled at t+1 in 9.9% of 1,076) were re-derived by
  separate code and match.

## (1) How often the price moves between consecutive frames (L015-L034, L051-L082)
- All series, last hour: the bid moves in 36.8% of frame pairs (EV 38.6%) and the ask in 35.7% (39.4%); either side 43.2% (45.3%). 1-3 h: 52.1% (42.4%) either.
  Mean |move| over all pairs 1.6-1.7c (EV 1.3c) per side.
- Natgas (one event) is the most active: last hour either side moves in **56.8%** of pairs (65.2% in 1-3 h), mean |bid move| 3.3c, |ask move| 2.8c.
  On rungs with a mid of 10-90c it is **90.4%** of pairs in the last hour (L037, n = 104).
  AAA gasoline and diesel are the quiet end: 12-36% either side.
- Size of the move when it moves (last hour, all series): 1c 33% (EV 41%), 2c 23%, 3-4c 15%, **5c or more 29%** (EV 22%). Natgas: **45%** of ask moves
  and 44% of bid moves are 5c or more (L053, L069).
- The thick/thin flip is a SIZE flip more than a price flip: the displayed size at least doubles or halves in 29.5% of ask frames and 26.9% of bid frames
  in the last hour (natgas 37.6% / 36.6%, L083, L085; Brent 36.5% / 26.9%; gold 46.6% / 39.7%; AAA 29% / 26%; diesel 9% / 9%).
- A price that moved from t-2 to t-1 is back at its t-2 level at t in only 7.8% (ask) and 13.0% (bid) of cases in the last hour (natgas 4.0% / 8.4%, 1-3 h
  7.4% / 7.7%). So in these frames the quote mostly STEPS and keeps its new level; the back-and-forth A-B-A pattern of the P3 note is rare at the price level
  (it shows on the displayed size). One close of natgas cannot confirm or refute what P3 saw at 20:50-21:00Z.

## (2) Is it mean-reverting? Ask or bid >= 2c from its trailing 5-frame median (frames t-5..t-1) (L103-L186)
- Baseline (no trigger, |dev| <= 1c): 77-90% of frames are within 1c of the same median 1 to 3 frames later (L111-L114).
- After the trigger the price is back **at or through the median** 1 frame later in only 6.5-18.4% of cases (pooled) and 3 frames later in 13.7-29.9%
  (pooled; EV 15.8-27.9% last hour, 19.3-24.3% in 1-3 h). Deviations average 5.4-8.9c.
- Mean move back toward the median, cents, 3 frames later: 1-3 h **+0.9 to +2.0** (EV +0.5 to +1.3; ask_up +1.96, ask_dn +1.26, bid_up +0.90, bid_dn +1.44);
  last hour **about 0 or negative** (ask_up +0.34, ask_dn **-2.07**, bid_up +0.07, bid_dn -1.27; EV +0.4, -0.8, +1.6, -0.3). Out of 5-9c deviations.
  So: weak reversion in the 1-3 h window on both days and every direction, none (a continuation of the move) in the last hour on the ask-down and bid-down cells.
- Natgas alone (L131-L138): 1-3 h ask_up reverts +1.1 / +2.1 / +3.1c at k = 1 / 2 / 3 (n = 277); last hour ask_dn continues -0.95 / -2.35 / -3.23c (n = 78).
- By day (L115-L130): the 12-27 cells have 7-28 triggers from 2 events (AAA, diesel) and are mixed in sign against 12-28; do not read them.

## (3) Quote-based maker-fill proxy (L187-L262)
A post-only bid at the median bid of the last 5 frames (including t), if it would not cross; filled when the next frame's ask is <= it (mirror: ask quote, bid >= it).
No queue, size, fee, or fill-and-revert between frames (undercounts); n counts overlapping frames.
- **Fill share at the next frame (bid | ask quote), pooled / EV:** last hour 7.3% / 6.9% | 7.4% / 11.6%; 1-3 h 9.1% / 9.2% | 8.0% / 8.4%.
  Any of the next 3 frames: last hour 14.6% / 14.9% | 15.0% / 22.9%; 1-3 h 20.3% / 18.6% | 16.1% / 16.4%.
- **By where the median sits against the touch at t** (bid side, last hour / 1-3 h, pooled): inside the touch (improves the bid) 22.9% / 20.4% (n = 48 / 225);
  at the touch 6.2% / 6.9%; behind 5.3% / 10.2%. Ask side the same shape (26.0% / 23.7% inside, 7.4% / 6.2% at, 1.3% / 7.0% behind). The inside cell is 7-10% of quotes
  and 7-8 events.
- By series (bid, 1-3 h): natgas 9.9%, Brent 8.0%, gold 21.0%, silver 18.8%, AAA 4.8%, diesel 1.5% (1-4 events each; gold/silver/Brent are one event).
  By day: 12-27 1-3% (AAA/diesel only), 12-28 9-10%.
- **Mid after a fill** (bid fills, inventory-signed; filled at t+1, n = 48 last hour, 205 in 1-3 h): the mid at t+1 is already **-7.1c (last hour, EV -5.3c) and -5.2c (1-3 h, EV -3.8c)**
  below the mid at t, against **+0.4c / +0.3c** for quotes not filled. Against the quote price P: -6.1c / -3.9c at h = 1, which is negative by construction
  (ask <= P puts the mid below P), so the number to read is the drift AFTER the fill frame: mid_{t+1+j} - mid_{t+1} for the bid fill is -0.2c (j = 1) and **-1.3c (j = 2)**
  in the last hour (EV -0.9, -2.7) and +0.1c, +0.3c in 1-3 h (EV +0.1, +0.6). For ask fills: drift +0.5, -0.7 last hour; +0.3, +0.9 in 1-3 h; the move is already done at the fill frame (-4.6c, -4.7c).
  Fills mostly meet a touch that had already moved 4-7c by the next frame: the frames show the end of the move, not the price at the first crossing, so the cents
  here overstate what a real resting bid would have been marked at, by an amount these frames cannot tell.

## What this says and does not say
- It says: in these frames the thick/thin story is a displayed-size flip (25-40% of frames in natgas and gold in the last hour) and the price steps by 3-8c
  in natgas; price reversal to the trailing median is weak and appears only 1-3 h out; a quote left at the trailing median is crossed next frame 6-9% of the time
  at the touch, 20%+ when it improves the touch, and the fills that happen come after the market has already moved 4-7c against the resting side.
- It does not say any quote placement pays. No fee, queue or size is modelled, only 2 close days (8 events; natgas, Brent, gold and silver are one event each),
  WTI is empty, and 262 cuts were looked at once with nothing held out. **MEASUREMENT ONLY.**
- To grow it: add closes (the script reruns), and the cell worth rerunning at 10+ closes is (2) in 1-3 h and the inside-the-touch cell of (3). Do not seat anything on this.
