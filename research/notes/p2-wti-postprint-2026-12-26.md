# KXWTI daily after the print (P2, 2026-12-26 bell E) - null

Idea: SPREADMR-222 (rejected). Script: `python3 -I -W ignore research/notes/p2-wti-postprint-2026-12-26.py` (recorded frames + `panel.outcomes`, read-only, byte-reproducible on the same data; run it again after 12-28 23:40Z, after 12-29 and weekly).

Sample: 4 resolved KXWTI events with the 23:30Z close (12-21, 12-22, 12-23, 12-24; 12-28 and 12-29 not resolved yet, not counted as zeros), 636 rung-frames from 19:45Z to the close, 30.5-minute frames.

| event | print | first frame after 19:30Z | winning-side asks shown | asks <= 0.98 | net >= 1c |
|---|---|---|---|---|---|
| 12-21 | 81.67 | +44 min (recorded; a 19:43 frame exists, 13 min) | 8 | 5 | 5 rung-frames, 1 with >= 100 shown |
| 12-22 | 84.34 | +20 min | 2 | 0 | 0 |
| 12-23 | 81.29 | +19 min | 0 | 0 | 0 |
| 12-24 | 80.93 | +19 min | 0 | 0 | 0 |

626 of 636 rung-frames have no seller on the winning side. Best cell: 12-21 20:14Z T81.49 YES 0.98, 264 shown, +1c net. Blind subagent replication matches every count. Limits: one clustered positive event, 30-minute frames cannot show the first 15 minutes after the print (the 12-21 19:43Z frame shows 0.95-0.96 asks at small size), fine frames start at 20:30Z.
