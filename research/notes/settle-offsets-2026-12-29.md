# Settle offsets: which ladders are decided before their stated close (Engineering, bell A, 2026-12-29)

Request: `ops/requests/P1-fine-window-wti-settle-time.md` (Quant P1). Built: `engine/fine.py` (`offsets`, `settle_of`, `stamp`),
config `fine.settle_offset_s` / `fine.settle_offset_since`, `st` on market records, `Market.hours_to_settle`, `scripts/cell.py`
and `scripts/backtest.py --mode fine` key on it. Tests: `tests/test_fine.py` (8 new).

## Measurement (blind subagent, re-checked by the Head of Engineering on the KXWTI rows)
"Live" = at least one rung with two-sided YES mid in [0.10, 0.90] and spread <= 0.15. Gap = close minus the last live frame.
Recorded full frames are 30 min apart, near-close frames ~2 min (last 3 h only, since 12-27); candle frames are hourly closing quotes.

| series | n | gap (h) | verdict |
|---|---|---|---|
| KXWTI (close 23:30Z since 12-18) | 5 recorded | median 4.29, 4.18-4.41 on ordinary days, 5.20 on 12-24 (early session) | **offset 14400 s** |
| KXWTI (19:30Z closes, 08-24 to 12-17) | 82 candle events | 0.5 (1 h resolution) | no offset: the venue moved the close from 19:30Z to 23:30Z on 12-18 |
| KXBRENTD, KXNATGASD, KXGOLDD, KXSILVERD, KXCOPPERD | 5 recorded, 57-67 candle each | 0.1-1.25 recorded | no offset |
| KXPLATINUMH/PALLADIUMH, KXPLATINUM15M/PALLADIUM15M | 31-86 recorded (2 min) | 0.05-0.09 | no offset |
| KXWTIW | 1 recorded, 17 candle | 0.5 in 16 of 17 | likely none |
| KXTTFD/W, KXDIESELD/W, KXAAAGASD/W, KXBRENTW, KXNATGASW, KXGOLDW, KXSILVERW | 1-9 recorded | no clock pattern | cannot tell yet |

`exp` equals `close` for every KXWTI, KXBRENT, KXNATGAS, KXGOLD, KXSILVER, KXCOPPER and KXTTF record: the venue does not say.

## What changed
- KXWTI: window = 3 h to `close - 14400 s` (16:30-19:30Z), only for closes from 2026-12-18 23:30Z (`settle_offset_since` 1797636600).
- Records of such a series carry `st` (frames, near-close frames). `ctx`/`Market.hours_to_settle(now)` uses it; `hours_left` is unchanged.
- `cell.py` and `--mode fine` read `st`, else config offset: old frames are keyed correctly too. The 12-26 note's "WTI shows nothing"
  measured a decided market. Re-run on the ledger (31 close days, band 10-25c, 0.5-1.5 h): NO side +1.55c (t 0.26) keyed on the close,
  +2.09c (t 0.37) keyed on the settle instant; YES side -5.11c / -5.68c. Same verdicts: no edge, but now the right hour. The candles before
  12-18 were never affected (their close WAS the settle).

## Caveats
- The 4 h offset is 14:30 ET against an 18:30 ET close, so it should hold in EDT too: untested until the March 2027 DST change.
- Early-session days (12-24: decided 5.2 h before the close) settle about 1.2 h before the nominal settle instant, so the last hour of the
  window is recorded as a decided market on those days. Not fixed (a holiday calendar is not built).
- Near-close frames recorded before this change hold KXWTI only after 20:30Z (decided); the pre-settle hour exists only at 30-minute frames
  for 12-27 and 12-28. The two-minute WTI hour starts accumulating with the first 19:30Z settle after this lands (12-29 16:30Z).
