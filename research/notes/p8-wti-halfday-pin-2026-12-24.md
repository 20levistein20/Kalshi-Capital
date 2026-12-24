# P8 quant, 2026-12-24 19:2xZ: the WTI ladders were pinned to the print about an hour before the 19:30Z "settle clock"

Script and output: `p8-wti-halfday-pin-2026-12-24.{py,out.txt}` (read-only on `data/snaps/2026-12-24/*.json.gz` and
`data/meta/perp_tape.json`; no look-ahead, no result used). Measured by me from the frames; not a subagent claim.

## What the frames show
| Frame (UTC) | live daily rungs (two-sided, mid in 0.05-0.95) | WTI perp ref |
|---|---|---|
| 15:13 | 5 of 18 | 80.57 |
| 17:17 / 17:47 | 3 of 18 | 80.97 / 80.71 |
| **18:17** | **1 of 18** (T80.49 0.54/0.58; T80.99 0.03/0.07; weekly B80.50 0.92/0.95) | 80.42 (open) |
| **18:48** | **0 of 18** (T80.49 0.98/0.99; T80.99 none/0.02; B80.50 0.98/none) | 80.54 (perps closed 18:45Z) |
| 19:18 | 0 of 18 | 80.54 |

The 12-24 print therefore became known between 18:17Z and 18:48Z, 42-73 minutes before the weekly's `close` of
19:30Z and the registered "settle = close - 4 h" clock of LADDERFAIR-104/106/107/108. The perp tape puts WTI at
80.65 at 18:30:29Z and 80.55-80.56 at 18:40-18:44Z, inside the bracket the books imply (80.50 to 80.99; weekly
B80.50 = 80.00-80.99 at 0.98). Reading: on a CME early-close day the settle comes earlier and the books know it.
Frames are 30 minutes apart, so the pin time is bracketed, not located; I do not claim 18:30Z.

## Probit centre vs perp at 18:17Z (13 min before the likely early settle)
Two rungs in the 0.05-0.95 window (80.49 at 0.56, 80.99 at 0.05): centre 80.53, sd 0.28, perp ref 80.42, basis
**+0.11**. Same sign and size as the +0.12 on the 12-28 ladder at the 18:17Z frame (MAKER-818 observation). n = 1,
two rungs: one more point, not a result.

## Result still unpublished
Connector `get_market` at 19:30:54Z on `KXWTIW-26DEC2414-B80.50` and `-B81.50`: status closed, `result` empty,
last prints 0.99 and 0.02. The bracket the books imply is NOT scored here; a last print is not a result.

## Consequences (decisions for the desks that own them; none taken here)
1. Any bot that sets time-to-expiry from `close - 4 h` (P1-03 m1, the LADDERFAIR scorecards) is about an hour wrong
   on an early-close day: it would still see an hour of "live" ladder after the print was known. I have not checked
   which later dates are early closes (12-31 is likely a normal CME day, not verified); this is a calendar guard,
   not a live loss. A P8 bot must treat a ladder whose perp is closed with all rungs pinned as settled, never as a
   quoting opportunity.
2. LADDERFAIR-108's WTI last-hours windows on 12-24 end at about 18:30Z, not 19:30Z; frames after the pin carry no
   information about the print.
3. CROSSTENOR-615's K1 window ("some frame between 00:24Z and 19:00Z") includes about 30-40 minutes of pinned
   books (18:30Z-19:00Z); a frame in that stretch cannot count as a live 3-leg set. Left to the Head of Research
   when K1 is read.

## Wrong if
The weekly result is not B80.50 (80.00-80.99), or the perp tape at 18:30Z sits outside the bracket by more than
the 0.12 basis (the books would then have pinned to something other than the print).
