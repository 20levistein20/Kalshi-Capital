# P2-03: is there a pre-call YES drift on mention strikes? (2026-12-10 13:20Z, PM)

`mention_drift.py` (read-only, data/snaps, two-sided books with spread < 20c, snaps Dec 9 01:36Z -> call start or now).
Prompted by CIEN-INVE: our 15 NO bought at 0.34-0.37 now marks at 0.05 (YES 0.66 -> 0.95 before the 13:30Z call),
the three worst P2 markouts at hlast. If mention books drift toward YES as calls approach, a NO-skew maker holding
inventory into the call is short a predictable drift, and the fix would be leaving earlier, not a per-event cap.

| event | strikes | hrs | mid0 | drift | up/dn | before bot leaves | leave -> call |
|---|---|---|---|---|---|---|---|
| ADBE | 12 | 19.9 | .57 | -2.4c | 5/7 | -0.2c | -2.4c |
| AVGO | 14 | 19.9 | .69 | +0.8c | 8/4 | -2.1c | +2.4c |
| CIEN | 13 | 35.2 | .66 | +1.0c | 7/5 | -0.9c | +1.7c |
| COST | 21 | 35.2 | .60 | -0.6c | 10/10 | -1.6c | +1.1c |
| MTN | 14 | 19.9 | .65 | +4.5c | 10/4 | -0.2c | +4.5c |
| ORCL | 13 | 35.2 | .44 | -0.7c | 2/9 | -1.3c | +0.7c |

Event-mean drift **+0.43c, SE 0.94c across 6 events**: no systematic YES drift. While the bot quotes (before ticker
04:00Z) the mean is -1.1c, i.e. slightly toward NO; after it leaves, +1.3c (n 6, noise). CIEN-INVE (+29c) is a
single-strike move, not the book. P2-03's own fills: markout +0.74c at h0, +0.10c at h60, -0.19c at h120 (53 fills,
299 contracts, markouts_p2.py); only hlast (-2.66c) is negative, and that is INVE plus pre-call marks at the bid.

**Verdict.** The hypothesis "NO-skew is short a structural pre-call drift" is not supported; no change to the leave
time. The live question stays the one pre-registered: per-event concentration of the NO book (COST, 9 NO strikes, 22:00Z).
Caveat: 6 events, ~1.5 days of snaps; rerun as the call calendar settles (ACN/BB/KMX/NKE Dec 17, CCL Dec 18).
