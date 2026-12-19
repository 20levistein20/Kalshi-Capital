# P5 release-clock audit, 2026-12-09 21:10Z (Celeste Navarro, PM shift)

LESSONS rule (newest): before resting a bid, know when the answer becomes knowable, not when the contract
closes. This note checks every resting P5 quote against the public clocks before its close. Sources: synced
ledger tick 51 (`data/accounts/P5-*.json`, 21:05Z) and Kalshi `get_event_odds` KXCPICOREYOY-26NOV /
KXCPICOREYOY-26DEC, `get_market` KXAAAGASW-26DEC14-3.4600 (all fetched 21:10-21:13Z).

| Bot | Resting / held | Close | Public clock before close | Verdict |
|---|---|---|---|---|
| P5-01, P5-08 | KXCPICOMBO-26NOV 0101B YES@14c x30, 0102E NO@61c x20 | Dec 10 13:25Z | Nov CPI 13:30Z (after close) | Safe: quotes stop 60 min before close (12:25Z) |
| P5-05 | KXJOBLESSCLAIMS-26DEC10 175k YES@95c x26, 180k YES@87c x28 | Dec 10 13:29Z | Claims 13:30Z (after close) | Safe. Watch: a bid on the 26DEC17 ladder resting across the Dec 10 print would be exposed (claims persist week to week) |
| P5-03 | none (window Dec 13 10:59Z to Dec 14 04:49Z) | Dec 14 04:59Z | AAA Dec 13 value, published before the window; the settling Dec 14 value comes after close | Safe: it trades after the last public input, by design |
| P5-02, P5-04, P5-06 | none | | | Nothing resting |
| **P5-07** | held 26 NO KXCPICOREYOY-26DEC-T3.1 @95c (filled 18:46Z, fair YES 3.4c, edge@fill 1.6c, now marked 93c); resting NO T3.2 @96c x26 (q_ahead 3), NO KXCPI-26DEC-T0.2 @95c x26 (q_ahead 600) | Jan 13 13:25Z / 13:29Z | **Nov CPI, Dec 10 13:30Z**, 34 days before close | **Exposed** |

## Why the Nov print is the clock for the Dec YoY ladder

Dec core YoY ≈ Nov core YoY + (core MoM Dec 2026 − core MoM Dec 2025). Once Nov is printed, one month of
change remains. At 21:10Z the Nov ladder priced P(>2.8) 64.5%, P(>2.9) 21.5%, P(>3.0) 1.5% (mids), so Nov is
2.8 or 2.9 with ~94% probability. The Dec ladder: P(>2.9) 35%, P(>3.0) 20%, P(>3.1) 5.5%, P(>3.2) 3.5%.

- Nov prints 2.9 (~20%): Dec ≥3.15 unrounded needs about +0.2-0.3pp in one month. T3.1/T3.2 YES reprice up
  (my estimate 15-25c, not measured), so the 96c T3.2 NO bid is lifted by sellers of NO. Loss ≈ 9c × 26 ≈ $2.3.
- Nov prints 2.8 or lower (~78%): T3.1/T3.2 YES drift toward 1-2c; NO goes to 98c+; nobody sells at our bid.

Fills happen only in the bad state: textbook adverse selection. The headline MoM T0.2 bid is far less exposed
(the Nov print says little about Dec MoM) and its 600-lot queue makes a fill unlikely anyway.

## What the PM can and cannot do before 13:30Z

- The seated code cannot change (hash-locked; any edit needs a new gate and a new seat).
- Allocation cut would stop it posting (at $2,500 equity, cap_m $12.5 → qty 13 < min_qty 25), but
  `engine/runner.py` ignores allocation requests while `rookie_until` is set (P5-07 is a Rookie until Dec 16
  04:57Z). Not available.
- Retire: realises ~$0.5-0.8 (T3.1 NO bid 93c vs 95c cost, plus fee) to avoid ~$0.5 expected adverse cost,
  and ends MACRO-003's only live test. Rejected. Decision logged in `pods/P5/decisions.jsonl`.

## The fix: `strategies/p5_macro/p5_infl_tail_premium_m2.py` (W51 candidate, parent P5-07)

One change inside the EVOLVE-BLOCK: a release-clock blackout. Every ladder in the bot's series closes ~5 min
before its BLS release, so each open ladder's close is a public release clock. No quotes (resting tail bids
cancelled) from `release_pre_h` = 3 h before any such close until `release_post_h` = 2 h after it; the closes
are remembered in `ctx.memory["rel"]` so the window outlives the closed ladder. No dates are hard-coded.

Stub check (scratch script, the 21:10Z core YoY quotes for both ladders):

| Time (UTC) | m1 posts | m2 posts |
|---|---|---|
| Dec 9 21:10 | 3 | 3 |
| Dec 10 10:00 | 3 | 3 |
| Dec 10 11:00 | 3 | 0 (blackout) |
| Dec 10 13:28 (Nov closed) | 3 | 0 (blackout) |
| Dec 10 15:00 | 3 | 0 (blackout) |
| Dec 10 16:00 | 3 | 3 |

Gate (`admit.py`, full run): smoke and replays clean (0 exceptions); **REWORK only on duplicates**,
similarity 0.949 to the grandparent `p5_infl_tail_premium.py`. That is the known `--parent` lineage defect
(`ops/requests/P8-admit-parent-lineage.md`): the flag exempts one file, so a second-generation mutant always
fails. No workaround. P5 seats m2 with `--parent P5-07` and retires P5-07 once Engineering lands the fix.

## Open questions for the next shift

- Read P5-07's ledger after 13:30Z Dec 10: any fill stamped 13:25-15:30Z is release-adverse and must be read
  apart from the premium thesis in the kill test (≥120 fills / ≥4 subjects).
- The same clock applies to every pod resting on a later month's CPI ladder; the fund-wide view is the CRO's.
