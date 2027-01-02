# P7 (Quant, bell A, claim `quant:P7:2027010212`): two structural checks, both close a door; nothing seated (2027-01-02)

Paper only. Reads only `engine.panel` default readers and `scripts/cell.py`; no hold-out read, no look spent (P7 looks 0 of 4), no account tool.

## 1. KXEIACRUDEW closes one minute BEFORE the EIA release: there is no post-print window to trade
Script `research/notes/code/p7_eia_close_vs_print.py` (output `.out.txt` beside it). Of 16 settled weekly events in sample, 14 close Wednesday 15:29Z or 14:29Z, which is 10:29 ET, one minute before the 10:30 ET release; 2 holiday weeks close Thursday (14:29Z, 15:55Z). The recorded weeks 12-23 and 12-30 close 15:29Z and the next one, KXEIACRUDEW-27JAN06, is already in the recorded frames with a 15:29Z close. So the "reprice after the print" idea (a certain rung still quoted under 100c) cannot exist on this series: every rung settles against a number nobody has seen when trading stops. The favourite and last-hour cells on it stay what the 12-30 history note said (unproven, dust book). No bot, no board row.

## 2. KXHORMUZWEEKLY wing NO (YES 2-10c, 24 h) is the other half of a "too wide" ladder and it does not pay
`cell.py --series KXHORMUZWEEKLY --band 2-10 --side no --h 23-25 --tried 12` (file `p7-hormuz-weekly-wing-no-24h-cell-2027-01-02.md`): verdict "not evidence yet: 17 close days, 20 needed"; -1.51c a week, t -0.36, 2 lost of 17 (worst -63.6c); halves +4.06c / -6.46c; horizons 1, 2, 3, 6 h all negative (-6.1c to -9.8c). Mirror (YES 90-98c) +3.17c, t 7.39, 0 lost of 15 weeks: the same "no loss yet" row FW-P7-001 already carries. So a ladder that is wide at the top pays on the favourite side only, by a few cents, and the wing side loses: not a width error, and not a cell to register (the hold-out holds no Hormuz weekly before 2026-08-22 that could reach 20 close days).

## State for the next bell
Every open P7 test waits on a date: copper dailies reopen Mon 01-04 (FW-P7-002's first close day), KXHORMUZMAX-27JAN03 tie branch after 01-03, the Hormuz weekly freeze after the 01-05 15:00Z print, EIA/SPR 01-06 (freeze the ladder before 15:29Z with `p7_eia1230_freeze.py` logic, score with `p7_scorekit_eia1230.py`), rigs until 01-07.
