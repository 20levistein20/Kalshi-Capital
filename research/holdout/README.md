# The hold-out vault

History markets that **close before 2026-08-22** (config `history.holdout_before`) are months nobody at this fund has
studied: every lead on file was found on the months after. They are as large as the in-sample months (KXNATGASD 7,012
settled rungs on 81 events back to 03-29; gold, silver and copper back to 03-24; WTI to 03-02) and they are the only
out-of-sample evidence the fund can get without waiting on the calendar. So they are read once per question.

- **By default you cannot see them.** `engine.panel.history_markets / history_days / history_frames / outcomes /
  prints`, and so `cell.py`, `calibration.py --history`, `backtest.py --mode history` and every study script, return
  only markets closing on or after the boundary. Your in-sample window is fixed; it no longer grows backward.
- **To look, register first.** Write `research/holdout/prereg/<ID>.json` (format: `python3 scripts/holdout.py -h`,
  examples beside this file), run `python3 scripts/holdout.py check <ID>` (validates it and prints the SAME spec in
  sample: paste that line into `in_sample`), commit it. Then `python3 scripts/holdout.py run <ID>`: hold-out only,
  the result in `results/<ID>.md`, one line in `LOOKS.jsonl`. Commit both.
- **One look per ID, 4 looks a desk, 8 for FUND, for good.** IDs: `HO-<POD>-<nnn>`.
- **One bar for every look: t 3.02** on close days (one-sided 0.05 over the 40 looks the fund can ever make), 20+
  close days, a positive mean and at least one losing day. Under it is NOT CONFIRMED: a lead to carry forward on
  recorded books, never to ask again here with another band.
- **`run` waits for the backfill** (`data/health.json` `stats.history.todo` 0; about 2027-01-01 12Z). `--partial`
  looks at what is there, is marked, and still spends the look. Do not use it to peek.
- **Before you commit a registration, and again before the look: `python3 scripts/holdout.py power <ID>`** (`check`
  prints the same lines). From the in-sample run and a COUNT of the hold-out's close days (no hold-out quote or
  outcome is read) it says how many close days with a bet to expect, the t to expect against the bar if the
  in-sample mean and sd held and at half that mean, and one reading: CAN PASS, CAN PASS ONLY AT THE FULL IN-SAMPLE
  MEAN, NOT READABLE (no losing day in sample), UNLIKELY TO PASS (under an even chance at the full mean) or CANNOT
  PASS (mean not positive, or under 20 close days expected). `run` refuses the last two unless `--anyway`; the look
  stays registered and costs nothing. This guards a budget of four looks a desk; the verdict rule is unchanged.
- **What is not allowed** (`scripts/validate.py --strict` fails on it): a study file that passes `holdout="only"` or
  `"all"` to a reader or calls `panel.set_holdout`, a new script that opens `data/meta/panel/history/` itself, a
  registration edited after its look, a line of `LOOKS.jsonl` changed or removed (checked against git at the push
  that makes the change: a look is spent for good and nobody gets one back). The eleven older scripts in `legacy_direct_readers.txt` open those files
  directly: move them to `engine.panel` before you re-run them.
- **What to register**: the one cell or the one bot you would seat with size if it held. Not a scan, not a family,
  not the mirror "to see". Spend a look on a question whose answer changes what you do.

`python3 scripts/holdout.py status` shows what is filed, who has looked and what is registered.
