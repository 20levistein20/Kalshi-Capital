# One file for the pooled daily shoulder: the fund's one lead becomes something a PM can seat

Fable improvement run, 2027-01-01 12:45Z. Kind: a strategy (the first of this loop since 12-26; the eight runs
between were measurement, data and process). Roles: the strategy file, its gate, replays, idea, note and board
registration as "Fable improver for P8" (no seat, no roster change); one test file and this log as Head of
Engineering. No engine, fund, scripts, data or locked value changes.

## Goal, and why (audit evidence)
- Day 14: AUM $1,000,263 (+$263), five Rookie bots, 0.07% of AUM at work. Engine clean (tick 588, 0 errors), CI green
  on the last 12 runs. Since 06:45Z: 12 bell jobs, none failed, and the lead table did change what a quant shift
  does: P4, P8, P2 and P7 each gated a file for a LEADS row and put it on the board (FW-P4-002, FW-P8-002, FW-P2-001,
  FW-P7-003) after seven shifts in a row that built nothing.
- The fund's one lead that is not a natgas effect is the POOLED cell: NO on rungs with a YES mid of 10-25c, 0.5 to
  1.5 h before the settle, on the daily ladders (without natgas: +6.93c, t 3.44, 12 losing of 88 close days, both
  halves positive, mirror flat, gone by 2 h). HO-FUND-005 asks the hold-out exactly that, and can be run from about
  15Z today (`todo` 1,415 at 12:42Z).
- No file trades it. The board holds four files that each trade a PART: FW-P1-001 Brent ("4 of 18 recent events had
  a rung in the cell"), FW-P4-001 AAA, FW-P6-001 gold and silver ($10 an event), FW-P3-001/002 natgas. Each needs 20
  close days WITH A BET on its own series: at 0.7 to 2.3 a week that is 9 to 28 weeks, and the desks' three
  part-looks read UNLIKELY TO PASS (20, 48, 7 in 100). WTI, the series with the most recorded rungs in the cell (6
  of 12 events since 12-21), and diesel at 1 h have no file at all.
- So if HO-FUND-005 reads CONFIRMED this afternoon (79 in 100 at the full in-sample mean), there is nothing gated to
  seat, and the first forward close day of the pooled claim would not exist either. Every earlier confirmed step in
  this fund (P3-03) took the file's existence as given. This run writes it before the look, so the look decides a
  seat and not a week of building.

## Exact behaviour
New file `strategies/p8_flow/p8_daily_shoulder_pool.py` (POD P8, CADENCE slow, declared mutant of P8's own
`p8_dieseld_shoulder_no.py` through `admit.py --parent`; never edit the parent).
1. Series: the six daily ladders of P8's universe that HO-FUND-005 pools: KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD,
   KXSILVERD, KXWTI. Not KXNATGASD (P3 trades it live with two seats; the claim here is that the effect is not
   natgas's), not KXCOPPERD and KXTTFD (P7's and P3's series, outside P8's list).
2. Clock: hours are counted to the SETTLE instant, not the stated close: `settle_lag_s` {"KXWTI": 14400} applied to
   closes at or after `settle_lag_since` {"KXWTI": 1797636600} (config `fine.settle_offset_s` / `_since`, as
   `cell.py` reads it; a bot cannot read config, so the two values are params and a test pins them to the config).
3. Cell: only `greater` rungs, two-sided, spread at most 5c, YES mid in [0.10, 0.25), 0.5 <= h <= 1.5.
4. Order: buy NO at the ask (1 - YES bid), taker, held to settlement, never sold, never added to (a rung already
   held is skipped). Fair P(YES) = shrink x mid (0.55: the sample's hit rate is 7% on a 16c mid, so 0.55 claims
   less than was seen). An order needs edge after the fee of at least 1c and a NO ask of at most 0.93.
5. Size: at most 2 rungs an event (the two with the most edge), the event's cap split equally; `event_cap_usd` 150,
   `group_cap_usd` 200 across an event's correlated group (crude: WTI and Brent; fuel: AAA and diesel; metals: gold
   and silver), `open_cap_usd` 450 across everything open; each scaled by `size_mult` capped at 1; then the engine's
   `market_loss` and `subject_loss`; at most `fill_frac` 0.5 of the displayed size. Worst case all three groups lose
   on one day: 4.5% of a $10,000 slot, inside the bot ladder's 10%.
6. Nothing else: no exits, no view of the level, no read of settled results, no perp.

## Contracts to respect
- FUND.md 1 in full. `scripts/admit.py` SHIP before anything else; `research/gate/<stem>.json` committed.
- Replays once each at default params, no variants: `backtest.py --mode history --series ...` (20 lots ASSUMED) and
  `--mode fine` (recorded books, displayed size). Report close days, t, losing days; no parameter is changed after
  seeing them. If the history replay LOSES or the gate says anything but SHIP: stop, ship nothing, log why.
- `forward.py register` as **FW-FUND-001**, pod FUND (the pool is the fund's claim; the CIO says who seats it),
  `--series` the six, slow clock. `forward.py run` after it. Never write a registration by hand.
- No seat, no `new_bot.py`, no roster edit: a seat is the P8 PM's, after HO-FUND-005 is read.
- `research/ideas/` entry (status gated) and a short note in `research/notes/`; one line in `pods/P8/NOTES.md`.
- A test (`tests/test_pooled_shoulder.py`): the params' settle lag equals the config's; only the six series trade;
  the window is counted to the settle instant for KXWTI; the three caps hold; a held rung is not bought twice.

## Plan
1. `cell.py` on the six series (in-sample claim for exactly this pool) -> note.
2. Write the file; `admit.py --parent strategies/p8_flow/p8_dieseld_shoulder_no.py`.
3. History and fine replays; compare the history replay's per-day sign with the cell.
4. Test file; `pytest`, `validate.py --strict`, `drill.py`.
5. Register, run the board, write the idea and the desk note, LOG, commit, push.

## Edge cases
- WTI closes before 2026-12-18 23:30Z had no lag: the `since` param keeps the history replay on the same clock as
  the cell. An early-session day (12-24) settles earlier than close minus 4 h: the bot would be inside a decided
  ladder; the 5c spread test and the band are the only guard, stated as a known gap.
- Two events of one group closing on different days are still one group for the cap while both are open.
- `size_mult` above 1 (a King's bonus) must not lift the caps.
- A position whose market has left the universe: its event is read from the token.

## Acceptance
- Gate SHIP; history replay positive by close day with a losing day seen; fine replay has fills on the recorded
  days where `cell.py` shows rungs, at a fraction of the displayed size.
- FW-FUND-001 on the board with the file's sha256; `validate.py --strict` valid; all tests pass; drill green.
