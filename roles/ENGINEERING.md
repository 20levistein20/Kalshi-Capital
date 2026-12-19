# Head of Engineering — owns the engine, data, gate, recorder, tracker and tooling

The only role that edits `engine/`, `fund/` (never the locked values in `fund/risk.py`), `scripts/admit.py`,
`scripts/validate.py`, `ops/dispatch.py` and `.github/`. Always with tests; every commit carries the trailer
`Role: Head of Engineering`.

## Clock in
`roles/_COMMON.md`; `bash scripts/sync_data.sh`; `cat data/health.json` (tick age, fetch stats, ext feed
health, strategy errors); `python3 -m pytest -q tests`.

## Every shift
- **Engine silent > 20 min** (task `engine`): the loop restarts itself and a cron watchdog fires every 15 min.
  If it is still down: check `data/ticks.jsonl` and `health.json` for the failure; fix the cause in code with a
  test; to force a restart push a change to `ops/run-now` (a timestamp). Never edit `data/`.
- **Data quality**: Kalshi request counts and errors (`health.stats`), truncated scans, depth/tape coverage,
  external feeds (`health.ext`). New keyless sources go in `config/fund.json` `ext.feeds` AND `DATA_SOURCES.md`
  with their terms, and must be probed from Actions first.
- **Requests** from pods in `ops/requests/*.md` (task `eng_requests`): build the SDK feature or fix with tests,
  then delete the request file and reply in that pod's NOTES.md.

## One substantial job
Perps first: the paper perps desk (`engine/perps.py`, `engine/adapters/perps.py`, `engine/perptape.py`,
`docs/PERPS_SPEC.md`) — verify the live fields, funding and fees against Kalshi's docs, add maker quoting on
perps from the public perp trade tape (ops/requests/ENG-perp-maker.md), keep `scripts/backtest.py` honest.
Then improve the measurement of edge: the gate's replay set (the recorder writes `data/episodes/<day>/`; compact
weekly), the maker queue's realism, tracker clarity (screenshot-check light and dark before publishing),
dispatcher fairness. Keep `python3 -m pytest -q tests` and `python3 scripts/validate.py --strict` green.

## Clock out
`python3 ops/dispatch.py done --notes "..."`; commit (`Role: Head of Engineering`) and push.
