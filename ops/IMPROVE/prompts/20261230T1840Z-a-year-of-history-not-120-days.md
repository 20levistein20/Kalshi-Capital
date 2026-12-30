# A year of Kalshi's own history, not 120 days (Fable improvement run, 2026-12-30 18:40Z)

Role: Head of Engineering. One improvement, engine + config + tests + docs. No strategy, no `data/`, no locked value.

## Goal and why
Every open question in this fund is waiting on the calendar. The verdicts on file today:
- WEEKFAV-701 (weekly favourites, YES 75-90c, 1-2 h before the close): "not evidence yet: 13 close days, 20 needed",
  +14.15c a day, no loss; re-run this hour on nine weekly ladders, still 13 days. Seven more Fridays to wait.
- EIA crude weekly favourites: +15.32c, no loss, 5 close days. Month-end ladders: four month-ends each.
- Pooled deep favourites on the nine daily ladders (NO on 0-10c, 0-2 h): +1.27c, t 1.48 on 119 close days, 4 losing
  days, worst -96.3c: "not told apart from luck". Natgas shoulder: 35 to 61 events.
- `markout.py`: every cell TOO FEW DAYS. The last 8 quant shifts: all nulls or "date-gated"; no seat in 6 h; 5 bots
  at $1,250; AUM +$185 in 11 days.

And the sample is short by a setting, not by the venue. In `data/meta/panel/history/markets.jsonl` the first filed
market of EVERY long-lived series sits on the edge of the window (`state.t0` = 2026-08-21 23:36Z): KXAAAGASD and
KXDIESELD 08-22 (120 events each), KXWTI, KXBRENTD, KXNATGASD, KXGOLDD, KXSILVERD, KXCOPPERD 08-24 (the first
weekday), the weeklies 08-24 / 08-28 (17 events each, the first full week), the month-ends 08-31. Twenty series do not
start on the same weekend by chance: the archive (`/historical/markets`, boundary 2026-11-11) served 81 of the 120 days
without a refusal (KXNATGASD 2,940 markets, KXWTI 1,510) and the candle route answered for August closes (0 dropped
of 21,867). `history.days` is 120 because the module was written expecting "about eight weeks".

A year of it turns 17 weekly closes into up to 52, 4 month-ends into 12, 85 daily closes into about 250, and gives the
fund what it has never had: months nobody has looked at (a hold-out for every cell found on Aug-Dec).

## Exact behaviour
1. `config/fund.json` `history.days` 120 -> 365. `perps.candle_archive.days` 130 -> 380 (a test asserts it is at least
   the ladder window; every perp's walk already ended `done`, why "empty", so this asks the venue nothing).
2. `engine/history.py`: the window start was fixed when the state was born, so a larger `days` did nothing. New
   `extend(st, c, now)`, called by `step` before the "done" early return:
   - `want = t1 - days * DAY`; if `want > t0 - DAY` return False (same or shorter window: nothing is un-filed).
   - else `t0 = want`, `grown` gets `[old t0, now]`, `done = 0`, and for every series the archive pass is re-opened
     from its first page (`done 0, cursor "", pages 0, fails 0, tried 0`, `n` moved into `n0` and set 0). The live
     pass is re-opened only when the archive boundary is unknown (`cutoff` None) or older than the old start; with
     the boundary inside the old window (today's case) the live listing has nothing older and is not read again.
   - `n` must restart at 0: the "page wholly older than the window" stop needs "something filed in THIS pass", or an
     archive that lists oldest-first would stop on its first page.
   - the state is written at once when the window grew, so a tick skipped for its deadline or a cool-down keeps it.
3. Guard: `markets.jsonl` is one file on the data branch and the host refuses a file over 100 MB (15.9 MB today, up
   to about 48 MB at a year). `max_file_mb` (default 70): past it no more markets are listed, the candles of those
   listed are still fetched, the state ends done, health shows `full: 1`. Checked from the file each tick.
4. `stats.history.from` (the window's first day) in health.json, on every return that has the summary.
5. Docs: config `_doc`, DATA_SOURCES.md, one paragraph in roles/_COMMON.md (re-run "not evidence yet" results when
   `todo` is 0; the months before 08-22 are a hold-out: pre-register before running there; the fill is newest first).

## Contracts to respect
- Public GETs only, the same four routes as before (`/markets`, `/historical/cutoff`, `/historical/markets`, the
  candle routes); never `/historical/orders` or `/historical/fills`. Budget unchanged (24 calls, 15 s, fast ticks).
- `seen` drops every market already filed: nothing is filed twice. Readers (`engine.panel`) unchanged.
- Candle queue order is newest close first, so the months nearest the old window arrive first.
- FUND.md section 1; no locked value; only the engine writes `data/`.

## Plan
1. `extend` + the call in `step` + `from` + the size guard. 2. Tests in `tests/test_history.py`. 3. Config, docs.
4. `pytest`, `validate.py --strict`, `drill.py`. 5. LOG, commit (trailer `Role: Head of Engineering`), push.

## Edge cases
- Series with no archive rows (`bad` already holds "historical"): re-opened pass ends at once, no call.
- A series younger than a year (Hormuz, TTF): the cursor ends; it has what it has.
- Archive listed oldest-first; a tick skipped right after the change; `days` lowered later; the cap raised later.
- Cost: about 150 list calls, then one call a traded archived market (about 40,000): about three days of fast ticks.
  A 429 cools the module 600 s as before. Data branch: about +120 MB of candle files (0.5 MB a close day).
- Runs of `cell.py` / `calibration.py --history` take about three times longer (19 s -> about a minute).

## Acceptance checks
- A finished 30-day state given `days` 60: files exactly the markets in [t1-60d, t1-30d), none twice, their candles
  become frames, the live listing and the cutoff are not asked again, the next tick makes no call; `days` 10 after
  that changes nothing.
- Unknown boundary, and boundary older than the old start: the live listing is read too.
- Oldest-first archive and a skipped tick: the new start survives and both pages are read.
- Full file: no listing, candles still fetched, `full: 1`, and listing resumes when the cap is raised.
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- Live (not checkable from a session; next run): `stats.history.from` = 2025-12-19, `markets` above 31,055, no `halt`.
