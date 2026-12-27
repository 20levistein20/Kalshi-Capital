# P3: how much of the natgas D and W ladders the recorder keeps (2026-12-27, quant P3, bell E)

Outcome-free measurement (no result read). Script `p3-recorder-coverage-2026-12-27.py`, output `.out.txt`; run `python3 -I research/notes/p3-recorder-coverage-2026-12-27.py`.

- **KXNATGASD is recorded whole**: 47 to 59 rungs per event on 12-21..12-24 (candle history median 48). The 10-25c cell rungs at 0.5-1.5 h exist on every recorded close (2, 4, 2, 3 rungs); the candle history has 1.86 per event on 49 events. P3-03's forward test is not starved by the recorder. (12-28 shows 0 cell rungs so far only because the window has not opened.)
- **KXNATGASW is not**: the listing is 40-59 rungs (history, Sep-Oct), the recorder holds 13 (12-24) and 5 (12-31). Cell rungs (YES mid 10-25c, spread <= 5c, 23.5-24.5 h): 1 on 12-24, 0 on 12-31, against 1.0 per event and 11 of 17 events on candles. So the W scorer's recorded days fire at a fraction of the candle rate.
- Cause (engine/recorder.py `frame_keeps`): a rung is kept only if vol24 > 0 or held/resting/watched; KXNATGASW is not in `frame_keep_series`.
- Filed `ops/requests/P3-natgasw-whole-ladder.md` (one config entry, the switch P4 got on 12-25).
- No bot, no seat, no new ladder cell: the D/W shoulder cells stay at the counts in `p3-natgasw-pooled-scorer-2026-12-26.md`. Caveat: candle-history rung counts only include traded rungs, so 40-59 comes from the settled-market list, not quotes.
