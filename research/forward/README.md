# The forward board

`python3 scripts/forward.py register|run|status|close` (rules in the script's docstring and `roles/_COMMON.md`).

- `reg/<ID>.json`: one registration, written by `register` only: the strategy file, its sha256, the instant, the
  replay settings (series, clock, prints, perp lag), the claim and the kill rule.
- `REGISTER.jsonl`: one line a registration and one a close, append-only. `validate.py --strict` checks every
  registration against its line, and against git as far back as the clone's history goes (50 commits in a session
  and in CI, so at the push that makes the change): a line of the register changed or removed, or a `reg/` file that
  differs in any byte from the version first committed (its settings too), fails. To change a registration, `close`
  it and register again under a new ID.
- `board.json`, `BOARD.md`: the last `run`. A row is the file replayed through the real engine
  (`backtest.py` fine mode) on the frames recorded after its registration and nothing earlier.

What a row is, and is not:
- Out of sample by construction: the file was frozen before the books it is scored on existed.
- Default params on a $10,000 sandbox, started flat and cold at the registration instant. A bot that needs 96 bars
  to fit has none until they exist, as at a seat. Compare cents a contract and close days with a live Rookie, not dollars.
- A taker fill is made at the quote's own instant, at half the displayed size; `late net` is the same orders one
  recorded row later. A resting order fills only with `--prints volume|strict`, from volume steps.
- Not a look at the hold-out (the frames start 2026-12-27) and not a substitute for it: the vault tests a cell on a
  year of hourly candles today; the board tests the file on real books, one close day a day.
