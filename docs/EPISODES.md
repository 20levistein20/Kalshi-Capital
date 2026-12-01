# Episode format (recorder output and admission-gate replay set)

Adapted from PredictionMarketBench (Oddpool, MIT): metadata + order book + trades + settlement.
The engine is standard-library only, so episodes are gzip JSON lines, never parquet.

```
episodes/<source>/<name>/
  metadata.json       {"name", "source", "license", "step_s": 60, "start_ts", "end_ts",
                       "markets": {TICKER: {"title", "event", "series", "close", "strike":
                                   {"type", "floor", "cap"} | null, "fee": ["k", mult, maker01]}},
                       "notes"}
  steps.jsonl.gz      one JSON object per step, oldest first:
                      {"ts": unix_s,
                       "books": {TICKER: {"yes": [[px, sz], ...], "no": [[px, sz], ...]}},
                       "trades": [{"t": TICKER, "ts": unix_s, "yp": yes_price, "n": count,
                                   "side": "yes"|"no"}]}
  settlement.json     {TICKER: yes_payout}      1.0, 0.0, or a fractional settlement value
```

- `books.yes` = resting YES bids, best (highest) first; `books.no` = resting NO bids, best first.
  Top 5 levels each. Prices in dollars (0–1), sizes in contracts. A YES ask at p is a NO bid at 1−p.
- `trades[].side` = Kalshi `taker_side`. `yp` = YES price of the print (NO price = 1 − yp).
- `trades` in a step are the prints since the previous step (exclusive) up to `ts` (inclusive).
- A strategy replaying an episode sees only steps with `ts` ≤ now and settlement only after the
  market's close (the look-ahead guard enforces it).
- Total committed size for `episodes/pmb/` must stay under 20 MB.
