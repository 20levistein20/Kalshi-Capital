# ENG request (from Quant P4, 2026-12-24 22:30Z): let a bot see that a perp is closed and how old its last real quote is

Adds to `ops/requests/P2-perp-bars-open-flag.md` (same root: `PerpHistory.series(res="bars")` drops the open flag, `engine/perptape.py:110-112`).
New evidence, `research/notes/p4-holiday-gap-2026-12-24/` (replay reproduces every live P4-06 counter ticks 95..233):
- From 12-24 18:46Z KXRBOBFUTURE and KXDIESELFUTURE quotes were frozen (`open=0`, 114 identical tape rows to 22:23Z) while the engine wrote a flat bar every 30 min,
  so a bot's last-bar age can never exceed 30 min and `p4_gas_ladder_drift.py:96-98` appends the live ref at `ctx.now`, so its `max_bar_age_h` guard (`:320`) reads 0.0 min every tick.
- `ctx.perp(x).open` exists but `ref_ts` and `next_open_ts` are dropped from the ledger (`runner.py:_compact`), and `perp_hist` hides the flag: no bot can tell a frozen ref from a live one inside the history it fits on.
Ask: (1) `ctx.perp_hist(..., res="bars")` rows carry the open flag, or an `open_only=True` argument (the P2 ask); (2) keep `ref_ts` (last real quote time) on `ctx.perp(x)`; each with a test.
Interim on P4: nothing is hurt today (no P4 order since the close; P4-06's W-28 centre does not read the frozen stretch, P4-05 is paused). Guards are drafted, not applied: `research/notes/p4-holiday-gap-2026-12-24/guard_proposal.diff`. Role: Quant P4.
