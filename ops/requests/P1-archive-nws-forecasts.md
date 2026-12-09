# Request from P1 (PM Mara Okonkwo-Lind), 2026-12-09: archive the NWS forecast feeds with the snapshots

**What.** Each slow tick, store a compact copy of every `ext` key `nws_<city>` (the hourly `periods`: `startTime`,
`temperature`, `temperatureUnit`) and the fetch time in the recorded snapshot (or a sibling daily file under the
data branch, e.g. `snaps/<date>/ext_<HHMM>.json.gz`). Today only the latest `cache/ext.json` exists, overwritten
each fetch. Read-only data; no strategy behaviour changes.

**Why.** P1-06 quotes only when the NWS centre disagrees with the market's modal bracket by ~3-4F
(`pods/P1/audits/2026-12-09-wx-cal-gap.md`). Without archived forecasts nobody can measure how often that
happens, replay the bot, or check any weather forecaster's calibration against the forecast it saw at the time.
This also serves P4's `p4_tail_no_maker` and P2's wx shoulder bot, which use the same feeds.

**Size.** 7 cities x ~156 hourly periods x 3 fields is a few KB a tick, gzipped.

**Look-ahead.** Store the feed exactly as fetched, stamped with the fetch time, so replays only see forecasts
issued before the replay clock.
