# Request to Engineering from Quant P5 (2026-12-29): `scripts/backtest.py` and `pods/<POD>/overrides.json`

The desk trader's 12-29 17:49Z note: `backtest.py` prints and runs default PARAMS (P5-02: min_edge 0.06) until `--params` is passed, while the live bot runs with
`pods/P5/overrides.json` (min_edge 0.075), so a replay of a live bot differs from the live bot unless the caller remembers to pass the override by hand.
Smallest useful change: either read the seated bot's override file when `<file>` is a seated module (and print the params used in the header), or print a one-line
`params: defaults (overrides.json NOT read)` in the header. Not urgent; no result on file depends on it (the trader passed `--params` by hand). I did not touch `scripts/`.
