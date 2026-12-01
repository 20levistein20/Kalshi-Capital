# PredictionMarketBench episodes (converted)

- **Source:** https://github.com/Oddpool/PredictionMarketBench, commit `611d66941717310858683278940df21c33c406f2`
  (2026-01-25), folder `episodes/`. The parquet files were real bytes in the clone (no Git LFS).
- **License:** MIT (declared upstream in `pyproject.toml` and `README.md`; the repo has no LICENSE file). See `LICENSE`.
- **Converter:** `scripts/dev/convert_pmb.py` (dev only; pandas + pyarrow are dev tools, never fund runtime deps).
  Command: `python3 -I scripts/dev/convert_pmb.py <pmb>/episodes episodes/pmb --source-commit 611d669...`
- **Format:** `docs/EPISODES.md` (metadata.json, steps.jsonl.gz, settlement.json).

| Episode | Steps (60 s) | Markets | Trades kept | Prints dropped (early / late) | YES markets |
|---|---|---|---|---|---|
| KXBTCD-26JAN2017 | 1276 | 23 | 6,276 | 7 / 0 | T85249.99, T88249.99, T88749.99, T89249.99 |
| KXHIGHNY-26JAN20 | 1695 | 6 | 8,019 | 25 / 0 | B26.5 |
| KXNCAAF-26 | 215 | 2 | 165,487 | 6,299 / 0 | IND |
| KXNFLGAME-26JAN11BUFJAC | 4046 | 2 | 110,793 | 0 / 367 | BUF |

Total size about 2.2 MB (limit 20 MB).

## How it was converted

- Step grid: every 60 s from the first book snapshot (rounded up to the minute) to the last settlement (rounded up).
- Books: for each market, the last PMB snapshot with ts <= step ts. Top 5 levels per side, best first, dollars.
  A market is absent from a step before its first snapshot and after its settlement.
- Trades: prints with previous step < ts <= step. `yp` is PMB `price_cents / 100`. That column is the **YES price
  for both taker sides**: about 90% of prints match the touch on that reading and about 0% on the mirrored one
  (see `docs/KIT_NOTES.md`). `side` = PMB `taker_side` (Kalshi's taker side). `ts` is unix seconds to the millisecond.
- Settlement: PMB `"YES"`/`"NO"` becomes 1.0/0.0. These are Kalshi's official results as recorded by PMB.

## What was dropped or is approximate

- Book levels below the top 5, PMB's sub-minute snapshot cadence (books are sampled once a minute), and PMB
  `sequence_id`.
- Prints before the first step window (PMB recorded trades about 10 minutes before its first book snapshot) and
  prints after PMB's `settled_ts`. Those NFL prints are timestamped up to about 50 s after PMB's settled_ts.
- Trade ids and PMB's redundant `side` column, which is always `yes`.
- PMB's own run settings (`initial_bankroll_cents`, `fee_model_version` `kalshi_oct_2025`, `execution_mode`,
  `observation_depth`).
- **Market metadata is partly reconstructed.** PMB carries none. Event title, series and mutually_exclusive come from
  the official read-only Kalshi connector; the individual settled markets returned 404. Market `title` = event
  title + ticker suffix. `close` = event strike_date (KXBTCD, KXHIGHNY), otherwise PMB settled_ts as a proxy (NFL,
  NCAAF). **`strike` is null** because strike_type was not retrievable; do not infer it from the ticker. `fee` follows
  the Kalshi fee schedule effective 7 July 2026, which is the current schedule rather than the January 2026 one:
  KXNFLGAME and KXNCAAF `["k", 1.0, 1]`, KXBTCD and KXHIGHNY `["k", 1.0, 0]`.
