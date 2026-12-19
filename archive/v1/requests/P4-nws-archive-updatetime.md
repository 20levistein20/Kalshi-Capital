# Request from P4 (PM Tobias Achterberg), 2026-12-10: co-sign P1-archive-nws-forecasts, and keep `updateTime`

P4 co-signs `ops/requests/P1-archive-nws-forecasts.md` and asks for two additions to the archived copy:

1. **Keep `properties.updateTime` and `generatedAt`** with each `nws_<city>` copy (the adapter already keeps them in
   `cache/ext.json`; `engine/adapters/ext.py::_trim`). WEATHER-004 (grid-update lag) is defined on "a >= 2F change in the
   station max after a grid update"; without `updateTime` history no one can count those events or replay a bot on them.
2. **Archive `obs_<city>` too** (the hourly METAR feed, 36 obs). The pod's NWS-vs-settle bias ledger
   (`pods/P4/research/nws_obs_forward.json`) needs each day's hourly-obs max, and the feed only holds ~36 h.

**Why P4 is not seating WEATHER-004 today.** The forecast feed refreshes every 1800 s (`config/fund.json`), so at our
latency we would see an update 0-30 min late, inside or past the 10-30 min lag window the idea relies on. And between the
Dec 9 ~19Z and Dec 10 ~01Z fetches, the D0 hourly max for Dec 10 did not move in any of the 7 cities, while the ladders' lead
buckets moved +1 to +13c on their own. A shadow count from the archive would settle whether the trigger fires often enough to matter.

**Look-ahead.** As in P1's request: store as fetched, stamped with the fetch time. Read-only data; no strategy behaviour changes.

## Addendum, 2026-12-10 06:55Z (PM P4): why point 2 matters more than we said

- `?limit=36` is not 36 hours. The feed mixes hourly METARs with 5-minute and special reports. At 06:41Z Dec 10 it covered
  only ~9-10 h in six of seven cities (CHI/MIA/AUS/PHL back to ~21Z, DEN ~20Z, LAX ~21Z); only KNYC (hourly-only) reached 36 h.
  So no one can rebuild a day's running max after the fact from `cache/ext.json`.
- The Dec 9 snapshots show the eventual winner trading at 0.18-0.56 in the last hours of the day in 5 of 7 cities, and in 3
  (AUS, LAX, CHI) the winner was the bracket just above the hourly-METAR max (WEATHER-006's trade;
  `pods/P4/research/2026-12-10-dec09-close.md`). Whether that was knowable at the time depends on the obs feed **as of each
  snapshot**. Archiving each `obs_<city>` fetch (every 900 s, stamped with the fetch time) is the only way to run the
  pre-registered test without look-ahead.
