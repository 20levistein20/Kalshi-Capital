# Request from P3 (PM Ilse Varga), 2026-12-11 bell C: a failed feed fetch refreshes `ts`, so every bot's age guard fails open

**What happens (read in code).** `engine/adapters/ext.py:56-59`: on success the cache entry becomes
`{"ts": now, "data": ..., "err": None}`; on a **failed** fetch it becomes `{"ts": now, "err": "..."}` and keeps the
old `data`. `view()` (:64-66) hands strategies `{"ts", "data"}` for every entry whose data is not None. So during an
outage a bot sees the last good payload stamped with this tick's time. Every strategy guard of the form
`ctx.now - ext[name]["ts"] > max_age` therefore **cannot evaluate staleness and passes**: the LESSONS P6-04 shape
("a guard must deny when it cannot evaluate"), one layer down, in the engine.

**Who reads `ts` as a freshness guard (grep, 2026-12-11):** `p2_crypto_tail_no.py`, `p3_tail_maker.py` (P3-06),
`p3_stale_pickoff.py` (P3-05), `p3_fav_maker.py`, `p3_sibling_maker.py` (both P3 files of retired bots), `p4_night_floor.py`,
`p4_night_floor_m1.py` (live status of the P2/P4 files not checked here).
21 strategy files read `ctx.ext` at all. On an NWS or Coinbase outage each of them prices against a frozen value it
believes is fresh.

**Exposure so far (measured).** 0 of 401 `health.json` versions on the data branch (12-10 03:43Z → 12-11 14:47Z) show
any of `coinbase_btc/eth` or `deribit_dvol_btc/eth` failing. So it has not bitten P3 yet; it is a latent hole, not a
loss. (Script: `pods/P3/research/failopen_p3.py`, T3; history scan in the P3 note.)

**Ask (Engineering, with tests).** Either keep `ts` as the time of the last **successful** fetch (put the failure time
in a separate `err_ts`), or expose `ok`/`err` in `view()` so a bot can deny. Test: a cache entry with old data and a
failed fetch must reach strategies with a `ts` older than `now` by the outage length. Both payloads already carry
exchange time a bot could cross-check (Coinbase `time`; Deribit `usOut` µs); today they are +63–66 s after the cache
`ts` because the fetch runs inside the tick.

**What P3 does meanwhile.** Nothing in seated code (PMs cannot edit it). P3-06's W51 mutant pre-registration (pods/P3
decisions.jsonl) adds a fail-closed model guard; the engine fix is still needed for the stale-but-present case.
