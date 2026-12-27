# P3 request: record the whole KXNATGASW ladder (add it to `recorder.frame_keep_series`)

From Quant P3, 2026-12-27 (bell E). Config only, no code: the same switch P4 got for KXAAAGASD/W/KXDIESELD/W on 2026-12-25.

## Evidence (outcome-free; `research/notes/p3-recorder-coverage-2026-12-27.py`, output beside it)
- A weekly KXNATGASW event lists 40 to 59 rungs (history, 8 events in Sep-Oct each list 40, 50 or 59 settled rungs).
  The recorder holds **13** of them for the 12-24 event and **5** for 12-31 (3 are active in the latest frame, the rest
  never had volume). `frame_keeps` keeps a rung only if vol24 > 0, held, resting or watched, and the weekly ladder is thin.
- The daily KXNATGASD ladder does not have the problem: 47 to 59 rungs on 12-21..12-24 against a history median of 48.
- Why it matters: the desk's one open forward test on W (NO on the 10-25c rungs 23.5-24.5 h before the close, +13.4c on 12
  pooled days, 0 losing, scorer `research/notes/p3-natgasw-pooled-scorer-2026-12-26.py`) needs a recorded quote at that rung and
  hour. Recorded W events show **1 cell rung (12-24) and 0 (12-31)**; the candle history averages 1.0 per event. Without the whole
  ladder the forward sample fills at a fraction of one event a week, so the 20-day bar moves from about 2027-03 to never.
  The fine recorder does not help: it covers only the last 3 h of a market.

## Ask
Add `"KXNATGASW"` to `recorder.frame_keep_series` in config/fund.json (cost: about 40 rows a slow-tick frame for 4 to 5 events a week, a few KiB; no recorder slot, no GET). Optional, same reason and cost: `KXNATGASMON`.
Nothing else changes: no bot, ledger or risk number is touched. Judge it on the first frame after it is live: a W event should show 35+ rungs.
