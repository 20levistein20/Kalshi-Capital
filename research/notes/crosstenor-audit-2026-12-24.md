# Crosstenor audit, 2026-12-24 (Researcher, crosstenor) — report only, no idea file edited

Script: `research/notes/crosstenor-audit-2026-12-24.py` (run `python3 -I`), output `research/notes/crosstenor-audit-2026-12-24.out.txt`.
Data: 199 frames, 12-19 23:36Z → 12-24 05:01Z (one `scripts/sync_data.sh` run at the start). Every rule below is the one the idea file pre-declared; nothing re-tuned.

| Idea | Anything due today? | Result |
|---|---|---|
| 603 | test 1 (window 12-21 00:00Z–12-24 00:00Z) | **KILL by criterion (a)** |
| 605 | K0 (12-23 12:00Z) met; K5 date 1 (12-23) | K0 MET; K5 pattern absent on 12-23, 1 of 10 dates |
| 607 | K0 standing-quote check; K2 due 12-26 | quote intact in all 94 frames; nothing decided |
| 615 | K1 window not closed (to 12-24 19:00Z) | interim only: 0 sets ≥ +1.0c net at size ≥ 20 |
| 616 | no | first checkpoint 12-28 |
| 617 | no | K1/K2 2027-02-03 |

## 603 — test 1 is due and fails
Pre-declared pair: MON > 3606.99 YES + DIRY > 3600 NO, taker fees, C = min(displayed sizes, 30). Window frames 141; both legs quoted 139; executable (C ≥ 10 both legs) 86 = 0.610 of window frames.
- Median net edge **+1.40c** (min −8.60, max +11.11; gross median +5.00c; 49 frames ≥ +3c). Kill (a) "median net < +3c" is TRUE.
- (b) executable share < 0.5: not triggered (0.610). (c) median DIRY−MON(interp) mid gap at 3600 < 3c: not triggered (133 frames, median +5.75c).
- By UTC day the gap is not stationary: 12-21 median net +7.00c (gap +12.08c, 34/47 executable); 12-22 median net −1.52c (gap +2.58c); 12-23 median net −0.55c (gap +3.01c). The edge sat on the first day and looks like a step on 12-22, not a decay. Only 3 days, so 3 clusters at best; the gold perp moved 3672 → 3575 → 3685 → 3618 inside the window.
- Verdict under the idea's own rule: KILL (a). The gap in the interpolated mids persists (median +5.75c) but the executable pair does not net +3c. I did not test why 12-22 changed.
- Tests 2 (12-31 settled consistency) and 4 (2027-03-31) are not due.

## 605
- K0 MET: KXWTI-26DEC2418 first appears in the 12-23 01:26Z frame (deadline 12-23 12:00Z); held in 55 frames.
- K4 not triggered: weekly KXWTIW-26DEC2414 closes 12-24 19:30Z, daily KXWTI-26DEC2418 closes 23:30Z (daily after weekly). A KXWTI-26DEC2818 daily is listed, with no 12-28 weekly in the frame.
- K5, date 12-23: print 19:30Z; settle bracket (80.99, 81.49] (connector `get_market`, 05:31Z: T80.99 result yes, T81.49 result no). First post-print trade 19:45:46Z (episode tape). Frames ≥ +30 min (20:20Z → 23:23Z, 7 frames): decided-side asks displayed 0 in every frame; qualifying (≥ 100 ct, net ≥ +1c) 0 of 7 → **pattern ABSENT on 12-23**. Earlier note: 12-21 present (81.99 NO 0.96 × 500, +3.73c), 12-22 only two 0.99 asks, net +0.93c (< +1c). Running count: 1 date after 12-22, absent; undecidable until 10 dates. 12-24 is date 2.
- K1/K2/K3 for the 12-24 event need the 19:30Z print: not due.

## 607
Standing quote (K0 entry: AVG-A60 yes bid − NORM-B270101 ask ≥ 0.005, ≥ 200 displayed each): both legs quoted in 94 frames, 0 fail. Last frame: NORM ask 0.003 × 10,469; AVG bid 0.01 × 3,610 (ask 0.02) → gross +0.0070. K2 (12-26: AVG bid gone or gap < 0.005 with no fill) not yet due; K1 settlement window 2027-01-06 → 04-06 not due. Nothing is evidence of edge yet; the quote is simply still there.

## 615 — interim only
Window frames so far 12-24 00:24Z → 05:01Z: 10 frames, 120 complete 3-leg sets; gross > 0 in 14, net > 0 in 1, net ≥ +1.0c at size ≥ 20 in 0. Best per frame net −0.64c to 0.00c (e.g. 00:55Z L2 bucket 81 gross +4.0 net −0.64 size 100; 04:30Z L2 bucket 83 net 0.00 gross +1.0 size 5). K1 final reading needs frames to 19:00Z → run on/after 12-25 00:30Z. K2 stop 2027-01-16.

## 616 / 617
616: checkpoints 12-28, 12-29 12:00Z, 12-30 12:00Z; K2 from first KXAAAGASD-26DEC31 frame (~12-30 14:42Z; none in last frame); K3 12-31. None due. 617: K1/K2 2027-02-03 (12 finalised weeks wanted; 6 exist, plus the 12-27 week printing 12-29). None due.

## Not verified
- 603: why the gap closed on 12-22 (no look at the MON/DIRY books or flow); only 3 day-clusters.
- 605 K5: first-trade time comes from the episode tape, settle bracket from the connector; I did not open an ICE/EIA page.
- Nothing here used a source outside the repo ledger and the public Kalshi read tools.
