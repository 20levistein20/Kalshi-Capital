# P2 audit: the engine's `open_only` still admits the Thursday freeze bars (quant P2, bell F, 2026-12-25)

**Claim (measured, no edge claimed):** `ctx.perp_hist(..., open_only=True)` (Engineering, 12-25) drops closed and "stale" bars, but during the weekly Thursday maintenance window the books freeze wide with `open = 1` while `ref` keeps moving, so the tuple (mid, ref, spread) changes every bar and the engine marks the frozen bars fresh. On the one Thursday in the ledger (12-24 08:00-09:30Z) all 11 perps have 3-4 open, non-stale bars at 8x-800x their median spread.
Script `p2-open-filter-audit-2026-12-25.py`, output `.out.txt` (`python3 -I`, reads `data/meta/perp_bars.json` only). Two blind Sonnet subagents reproduced the numbers from the raw bars; their one correction (the engine's stale test is the tuple, not mid alone) is in the script.

## Numbers (crack = 42 x product - WTI $/bbl, joint bars of the two legs, OLS ds = a + b s, 12-19 to 12-25)
| RBOB crack, bar rule | joint bars | b | t | half-life (bars) | mean | sd |
|---|---|---|---|---|---|---|
| P2-04 own filter (bar spread <= 50 bp) | 176 | -0.0213 | **-1.27** | 32 | 21.45 | 0.84 |
| engine `open_only` (open, tuple-not-stale) | 176 | -0.0733 | **-2.51** | 9.1 | 21.86 | 0.95 |
| open, mid-only-not-stale | 170 | -0.0988 | -2.89 | 6.7 | 21.84 | 0.84 |
| both rules | 172 | -0.0220 | -1.27 | 31 | 21.46 | 0.84 |
Diesel crack: b > 0 (t +1.84 to +1.87) under every rule, so no reversion either way.
- The 12-24 08:00Z RBOB bar: spread 605 bp (neighbours 5-6 bp), mid 314 bp above ref, crack 22.50 -> 25.41, back to 22.29 at 10:00Z; WTI 69 bp, diesel 76 bp. A quote artefact (ref stays 2.45-2.46), not a market move. Leave-one-out (mid-only rule): dropping only that bar moves t from -2.89 to -1.28; dropping any other single bar leaves it at -2.97..-2.82.
- Consequence for the desk: **the "valid RBOB fit" that `open_only` would hand a crack bot is created by a spike and snap-back of a frozen book.** P2-04's own 50 bp spread filter drops all four window bars on diesel, RBOB and WTI (76 / 605 / 69 bp), but only because 50 happens to sit under 69-76: the margin on WTI is 19 bp.
- Vol side effect (subagent, formula from `engine/sdk.py realized_vol_bars`): RBOB 96-bar realised vol at 12-24 12:00Z is 65.2% with the four window bars in and 32.1% without (x2.03); two returns (+299 bp, -292 bp) are 75% of the sum of squares. Dropping only the first bar changes it 1.3%.
- Reopen bars after the weekend and nightly breaks are clean (15 of 15: median spread 1.8x, none stale). The contamination is specific to the Thursday window.

## What this means (and does not)
- NOT an edge and NOT a seat request. Under the bot's own filter RBOB t = -1.27 (invalid, gate -1.5) and diesel has no reversion: the desk's standing null stands.
- **Do not "upgrade" P2-04 or any OU/crack bot to `open_only=True` alone**: it would turn an invalid RBOB fit into a valid one on a quote artefact and the bot would trade it. Keep a spread filter or skip Thu 07:55-10:10Z. No mutant built (the one-line change is harmful).
- Seated bots exposed through `open_only`/`perp_realized_vol`: none (the only users, `p5_when_touch` and `p6_triggered_barrier`, are unseated). Unfiltered bar readers still active per the subagent's roster read (P4-05 paused, P6-04, P4-06, P5-02) were not examined by me.
- Sample: one Thursday. Recurrence is not tested here (OVERREACT-844 and the 12-24 halt notes document the weekly window). Next Thursday 12-31 08:00Z is the replication: re-run the script on the new bars; expected, per the hypothesis, the same 3-4 open non-stale bars per ticker.
