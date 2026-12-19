# P1 duty cycle + P1-06 filter funnel — 2026-12-10 10:45 UTC (PM, shift:P1:2026121010)

Applies the newest LESSONS rule ("after 24 h live, print the duty cycle; 0 is a finding, not a quiet day").
Method: the `data` branch history (371 ledger commits since 2026-12-09, ~6 min apart) fetched into a scratch
bare repo; per commit, `accounts/P1-*.json` `orders` count (status active only). Tool: `audits/duty.py`.
`grep ctx.tick strategies/p1_tail/*.py` → no hits: no P1 bot counts a duration in slow ticks (confirms the CRO fund check).

| Bot | Ticks | Duty (≥1 resting) | Max resting | Pattern |
|---|---|---|---|---|
| P1-02 NBA dog NO | 368 | 5% | 1 | ON Dec 10 01:04–02:44 only (26 h pre-tip window × 6–25c band; by design) |
| P1-04 macro tail NO | 368 | 8% | 1 | ON Dec 9 17:21–19:46 only; off 14.5 h since. **Not yet explained** (CPI Nov releases 13:30 UTC today) |
| P1-05 mention NO | 368 | 69% | 7 | off since 04:43 UTC Dec 10 = the 00:00 ET call-date pull (by design) |
| P1-06 weather tail NO | 368 | 10% | 1 | ON Dec 9 19:10–22:26, one ticker (KXLOWTAUS-26DEC10-B33.5) |
| P1-07 college dog NO | 261 | 92% | 14 | healthy |

## P1-06: why one quote a day
- Its quoting window is from the **listing** of next-day ladders (~15:00 UTC) to local midnight − 10 min. Dec 11
  ladders are not listed at 10:12 UTC (snap has only 26DEC10 weather markets), so 0 orders now is by design. The
  08:45 note's "window 04:50–07:50 UTC" was wrong.
- Funnel replay (`audits/wxreplay.py`): 31 frames Dec 9 14:22 → Dec 10 05:38, each with the ext.json (NWS hourly) of
  the nearest ledger commit, running the bot's own `city`, `_event_day`, `forecast_extreme`, `model_yes` and gates.
  In-window leg-frames 2,182: out of 3–12c band 1,267; one-sided 497; **in band but cal_gap fails 408; PASS 10**
  (KXLOWTAUS-26DEC10-B33.5 ×6, KXHIGHLAX-26DEC10-T80 ×4).
- **On all 408 in-band fails the NWS model's P(YES) sits at or above the YES bid** (median model − bid = +16.7c,
  min −0.8c). With sigma 3F the model calls every 3–12c weather tail *cheap*, not rich. The bot's FLB thesis is
  inverted by its own model; it fires only where the NWS grid centre disagrees with the ladder centre by several °F.
  So P1-06 is in practice a "NWS gridpoint beats the ladder centre" bet, not a longshot-seller. Its one position is
  the 5F AUS disagreement already suspected to be grid-vs-CLIAUS (Bergstrom) bias (2026-12-09-aus-low-check.md).
- Replay vs live: the AUS passes (19:27–23:31) match the live order (19:10–22:26, then filled/held). The LAX T80 passes
  at 15:23–15:53 had no live order: unexplained (possible tick timing or cost/edge rounding); check next shift.

## Decision
P1-06 KEPT (code has not ruled; 0 settled). Pre-registered: if KXLOWTAUS-26DEC10 settles at or below 36F (the ladder
centre, i.e. the grid was the error), retire P1-06 — its only fires are model-error fires and the mandate premise
(tails rich) is contradicted by its own model on 100% of in-band legs. The station-vs-grid question belongs to
P4 (WEATHER-003), not to a P1 longshot bot.

## Addendum 2026-12-10 14:15 UTC (PM, shift:P1:2026121014) - the LAX T80 "pass" explained; funnel corrected
- **Cause: the v1 replay built the bot with the class PARAMS; the engine builds it with `cls(roster params)`**
  (`engine/runner.py` `load_strategy`). `fund/roster.json` seats P1-06 with `params: {"prefixes": ["KXLOW"]}` - lows only,
  the committee's split with P4's KXHIGH tail book. KXHIGHLAX was never in its universe. Proof: a full `on_tick` replay
  (real `engine.sdk.Context`, class PARAMS) on the 15:23 and 15:53 frames posts T80 NO 28@89 / 27@90, while the live
  account's `watch` stays `[]` through Dec 9 14:42-19:04 (`watch` is written from the ranked candidates every tick, so the
  live bot never had a candidate). Nothing else differs: same hash 5417208f919210e1, same ext vintage (nws_lax fetched at
  the 15:23:29 slow tick), errs 0, rej 0.
- **Corrected funnel** (`audits/wxreplay2.py`, roster params, ext = first data commit after each frame; output
  `wxreplay2.out.txt`): 46 frames Dec 9 14:52 -> Dec 10 13:47. In-window lows leg-frames 1,057; out of band 603; one-sided 246;
  in band, gate fails 202; **PASS 6, all KXLOWTAUS-26DEC10-B33.5 (19:27-21:59 frames) - replay and live now agree 100%**.
  On the 202 in-band fails the model sits above the YES bid on 99% (median +11.7c, v1 said +16.7c with highs mixed in).
  The conclusion stands on the lows-only universe: the NWS model calls lows tails cheap; the bot fires only on
  grid-vs-ladder centre disagreements. The v1 counts above (2,182 / 408 / 10, "KXHIGHLAX T80 x4") are superseded.
- **Rule for every replay in this pod:** instantiate the bot as the engine does, `Cls(roster_entry["params"])`. P1-05 also
  carries a roster override (`max_res_days` 20 vs class 14); no P1-05 replay exists yet.
- AUS low Dec 10 (14:14 UTC): 35-36F bucket YES 92/99, every other bucket at 1c. The observed minimum can only fall, so the
  pre-registered condition (settles <= 36F) is in substance met; our 33-34 NO still wins (mark 92). Settlement is The
  Weather Company's figure for CLIAUS, expected 20:00 UTC Dec 11 (not the NWS CLI at 14:00).
