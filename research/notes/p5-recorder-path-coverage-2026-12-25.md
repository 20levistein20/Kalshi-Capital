# P5: are the path/touch markets in the pre-close frames? (2026-12-25, Quant P5 research subagent)

Script `p5-recorder-path-coverage-2026-12-25.py`, output `p5-recorder-path-coverage-2026-12-25.out.txt` (run with `python3 -I`; read-only on data/). Connector numbers come from `get_event_odds` (public, limit 50, `more_available` false in all 27 events, fetched ~13:00Z) embedded in the script as `CONNECTOR`; calls that hit HTTP 429 were repeated. Not queried: platinum/palladium events and per-state AAA events (they are in sections 1-2 from the engine side only).

## 1. Coverage per series and day (out.txt section 1)
261 frames, 12-19 23:36Z .. 12-25 12:38Z, 30-min cadence (median 31 min, one 47-min gap). Rows per frame: 281-732 (median 528) in the last 48 h. Full per-series per-day table is in the output; examples (frames with a row / frames that day, 12-20 .. 12-25): KXWTIMAX 47/47 every day, 10 ids; KXAAAGASMAXM 47/47, 12 ids; KXWTILOWM 0,27,44,47,12,23/25 (12-20..12-25, flickering); KXCOPPERHIGHM 0 in every frame, 0 ids ever; KXWHENWTIHIT 47,47,47,47,18,0; KXWTIHIT 47,29,0,0,0,0 (1 id, settled 12-21); KXGOLDHIT 25/25 on 12-25; KXSILVERHIT 25/25 on 12-25 but 10/47 and 9/47 earlier; KXWHENGOLDHIT last row 12-22.

## 2. Open markets now (connector) and zero frames in 48 h
231 open rungs closing before 2027-01-03 in the 27 queried events (P5 charter series 143, related series 88). Stable in frames (>= 50 % of 95 frames): 63. Flicker: 54. vol24 == 0 and no frame in 48 h: 114 (P5 charter 70, related 44). Per event table: out.txt section 6 and 10. (The engine-side list of ids, built from `meta/outcomes_pending.json`, is longer, 173 ids, because it also covers state AAA series; section 2.)
Limits: connector vol24 is a snapshot at one instant; the 95-frame window is 48 h only; "open" per event_odds `scope: open outcomes`.

## 3. Can a later scorer join them?
`settled.json` will contain every rung in `outcomes_pending.json` (226 of the 231; `meta/settled.json` key `K:<ticker>`, same format as the frame `id`; give-up 14 days after close; touch markets resolve early and are asked once they leave the open universe). The 5 no-quote rungs (KXBRENTHIGHM x3, KXBRENTLOWM x2) are never queued, so no result either. The join also needs a frame (or episode step) row before close: 113 of the 114 dark rungs have neither. Historical check: the one settled scope market (KXWTIHIT 73V81) has 77 frames, join works. Frames expire after 7 days (`engine/store.py:241`): 12-31 frames deleted from 01-08 00:00Z, so the scorer must copy them or retention must be raised.

## 4. The rule that drops or keeps a thin market (file:line, found at run time)
- `engine/adapters/kalshi.py:306` drops a market with no yes bid and no yes ask (never reaches frames or the outcomes queue). Series in `universe.series_by_pod` are `priority`, so the `min_vol24` (0) and `max_spread` filter at 308-313 and the `max_markets` 1500 cap at 319 do not apply to them.
- `engine/runner.py:134` (`_compact`) drops stale rows; **`engine/runner.py:558` keeps a frame row only if `vol24 > 0` or the id is held/resting/watched** (`keep_ids`, 555-556). This is the loss. `record and is_slow` (554) so one frame per 30 min.
- The 180-slot recorder (`engine/fetch.py:94 plan_recorder`, `config recorder.max_markets 180 / reserve_max 150`, `engine/recorder.py:47`) only feeds trade-print GETs and `data/episodes`; it never filters frames. Reservation (`fetch.py:53,56`) covers pods P1,P3,P4,P6,P7,P8, not P5, and needs a two-sided rung with mid in 0.03..0.97 (`fetch.py:83-91`).
Check: all 69 vol24>0 connector rungs are in the last frame; 0 of the vol24==0 rungs are.

## 5. Verdict for settlements 12-31 .. 01-01 (events closing within 8 days)
Scorable (>= 80 % of rungs framed in the last 48 h, >= 3 stable): KXWTIMAX 10/10 (close 12-31 19:30Z), KXWTIDIRY 10/11 (12-31 19:30Z), KXAAAGASMAXM 12/12 and KXAAAGASMINM 10/11 (12-31 04:59Z), KXNGASMAX 7/7 (01-01 04:59Z).
Partial: KXWTIMIN 9/12 (3 stable), KXWTIHIGHM 5/7, KXWTILOWM 7/8 (0 stable), KXGOLDDIRY 12/24, KXGOLDLOWM 5/8, KXGOLDHIGHM 3/8, KXNATGASHIGHM 3/8, KXBRENTHIGHM 3/8, KXAAAGASMAX 7/13, KXDIESELMINY 4/8, KXNGASMIN 2/5, KXWHENWTIHIT Jan rung 1/1 (flickering).
Lost: KXCOPPERHIGHM 0/8, KXCOPPERLOWM 0/8, KXDIESELMAXY 0/13, KXWHENGOLDHIT Jan rung 0/1, KXWHENSILVERHIT Jan rung 0/1, KXAAAGASMIN 2/7, KXBRENTLOWM 1/8, KXNATGASLOWM 1/8, KXSILVERHIGHM 2/8, KXSILVERLOWM 1/8.
Most of what is lost is far-out-of-the-money (96 of 114 dark rungs are ask-only <= 0.05 / bid-only >= 0.95 / no quote), but 18 carry a real price and the copper path events are lost entirely. KXGOLDHIT / KXSILVERHIT / KXWTIHIT are single one-off markets closing in 2027: they are in frames while they trade, and resolve only if the barrier is touched. Whether the engine's pending queue has caught every early resolution is not checked here.
Request filed: `ops/requests/P5-recorder-path-markets.md`.
