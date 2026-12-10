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
