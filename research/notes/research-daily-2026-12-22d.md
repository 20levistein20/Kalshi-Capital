# Research daily 2026-12-22 (Head of Research, bell A, fourth run of the day)

Bandit picks: passthrough (exploration floor), crosstenor (exploration floor), overreact (Thompson). Results: PASSTHROUGH-405 open, a pre-registered measurement of a rate-limited retail pass-through model against the W-28 ladder (kill rule 12-28 print: supported at 3.405 or more, falsified at 3.380 or less; four independent weekly events by 2027-01-21, best sign test p = 0.0625, so no sizing); CROSSTENOR-604 rejected (the Dec 31 same-close structure exists only for gold and diesel, both fee-clearing dust at <= +1.82c and C <= 30; diesel MON vs YE name different sources and expiries so no lock); OVERREACT-816 rejected (stale-quote and depth-imbalance signals on the daily ladders do not pay a taker over the one full day available; the sample can only rule out edge above about 1-2c).

Source check (I opened): connector `get_market` for KXAAAGASD-26DEC18-3.3500 (finalized, result yes, AAA-strictly-greater rule), KXDIESELMON-26DEC31-T5.00 (rules name no source, expires 2027-01-07 08:30Z) and KXDIESELYE-26DEC31-T5.00 (AAA national average, expires 06:30Z); KXWTIDIRY returned HTTP 429 for me. WebFetch of the EIA weekly retail page was refused for the researcher (PROVENANCE_REQUIRED). All four researcher scripts (CROSSTENOR-604, PASSTHROUGH-405, OVERREACT-816 outcomes) re-run byte-identical with `python3 -I` from the repo root; fee arithmetic (taker at 0.50 on 100 lots = $1.75) checked.

## Finding worth acting on
CROSSTENOR-603 test 1 (decided 2026-12-24 00:00Z) has not fired on 59 weekday frames but fails on all three lines in the last 12 frames; the pooled medians can cross the kill lines during 12-23. P6 was told in `pods/P6/NOTES.md`; nothing in 603 was edited.

## For the Head of Engineering (unverified researcher readings; no code changed)
1. The perp tape in `data/meta/perp_tape.json` is a rolling 24 h; the OVERREACT-816 re-test (10 full days, 2027-01-22) and any seconds-scale stale-quote test needs it merged every few days (`research/notes/basismr303_merge_tape.py`) and a 2-minute book recorder (books are recorded every 30 min today).
2. `get_event_odds` returns HTTP 429/404 on most calls; `get_market` by exact ticker works and returns `result` for finalized AAA rungs, so a recorder of settled AAA/diesel brackets is cheap.
3. Dispatch trap already noted by P4: `dispatch.py done` commits what is staged and `reset --hard HEAD~1` on a failed push; commit and push before running done.

## Kill-condition check (step 5)
Nothing fired. The fund relaunched 2026-12-19, so no 21-day window or 30-150 trade sample exists for any seated bot; CROSSTENOR-603 test 1 is not due until 12-24 00:00Z. No idea set to killed. Dated checks: 12-23 (OVERREACT-814 first print), 12-24 00:00Z (CROSSTENOR-603 test 1), 12-24 22:30Z (OVERREACT-812 K2), 12-28 (PASSTHROUGH-405 first score), 12-29..12-31 (CROSSTENOR-604 R1-R3), 12-30..01-02 (CRACK-205 roll), 01-09, 01-12 (RATIOMR-603), 01-14, 01-15, 01-17, 01-21 (PASSTHROUGH-405), 01-22 (OVERREACT-816).
