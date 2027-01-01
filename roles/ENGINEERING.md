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
- **Requests** from pods in `ops/requests/*.md` (task `eng_requests`, a scheduled stream: every 6 h, every 2 h
  while 10 or more are open): rank them by money first (a measurement bug a live bot trades on, then what blocks
  a backtest, then recorder coverage, then conveniences), group duplicates (several desks file the same ask),
  build the top one or two with tests, then delete the request files and reply in those pods' NOTES.md.
  A request that is a decision or a gate with nothing buildable (it waits on the CRO, the owner, a filing this shell
  cannot open, a week boundary) gets `Parked-until: YYYY-MM-DD` in its first lines instead of another "no change"
  paragraph: the dispatcher does not count it until that UTC date (`ops/dispatch.py open_requests`), so it stops
  claiming a shift every 12 h. Re-park with a new date only if the gate is still shut then. A new request file always counts.

## One substantial job
Perps first: the paper perps desk (`engine/perps.py`, `engine/adapters/perps.py`, `engine/perptape.py`,
`docs/PERPS_SPEC.md`) — verify the live fields, funding and fees against Kalshi's docs, add maker quoting on
perps from the public perp trade tape (ops/requests/ENG-perp-maker.md), keep `scripts/backtest.py` honest.
Then improve the measurement of edge: the gate's replay set (the recorder writes `data/episodes/<day>/`; compact
weekly), the maker queue's realism, tracker clarity (screenshot-check light and dark before publishing),
dispatcher fairness. Keep `python3 -m pytest -q tests` and `python3 scripts/validate.py --strict` green.
**A check that reads git history must go through `scripts/gitfacts.py`.** Every session and the CI job work in a
clone of 50 commits; at its edge git shows a parentless commit that "adds" every file, so `git log --diff-filter=A`
lies there (on 2026-12-31 23:49Z that turned CI red on every push: seven forward registrations "7.0 h before the
commit that added it"). `gitfacts` answers a fact or None ("git cannot say"); build the check so that None passes and
the push that makes a bad change fails. If `validate.py --strict` prints an error on a file your shift did not
touch, that is a broken check or a broken file: say so in your clock-out notes and file `ops/requests/ENG-*.md`.

## Clock out
`python3 ops/dispatch.py done --notes "..."`; commit (`Role: Head of Engineering`) and push.
