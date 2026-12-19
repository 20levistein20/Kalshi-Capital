# Committee memo: p4_obs_floor (WEATHER-001, "P4 station floor (dead brackets)")

Gate: SHIP, hash 018d88fc635355f9 (matches the file), clock fast (churn: fast +$6.28 vs slow +$6.38, no churn). Smoke: 9-13 taker fills per world, all settled, +$4 to +$38, edge at fill ~13c. That edge is synthetic: the sim's quotes ignore its own obs feed. Replay: 0 fills in all four episodes, including KXHIGHNY-26JAN20, because replay has no obs feed.

## Bull
This is the only P4 candidate whose edge is a physical identity rather than a forecast. The daily max cannot fall inside the LST day, so a bracket topping out at or below M−2 cannot settle YES.

The code follows the rulebook:
- **Window from `close`, DST-proof** (:36-44). Live KXHIGHNY-26DEC02 closes 2026-12-03T06:00Z, so the window is 05:00Z to 05:00Z.
- **Measurement guards.** It uses the 2nd-highest reading (:164) plus a 1F buffer (:111, :167). That absorbs a sensor spike and the °C→°F/TWC rounding: 0.1°C ≈ 0.18F, and even a whole-°C METAR is off by at most 0.9F, still inside M−2.
- **Data hygiene.** QC-failed readings are dropped (:66), and nothing after `ctx.now` is used (:88).
- **Conflict guard.** A "dead" bracket that still has a YES bid above 25c is treated as a data conflict and skipped (:175-177).
- **Scope and budget.** Series match exactly (:154). It keeps its own per-market and per-subject budget, including resting orders (:137-145).

Fee check: a NO at 97c pays a 0.21c fee, so edge = 0.99 − 0.9721 = 1.79c. At 90c the fee is 0.63c and edge is 8.4c. Breakeven "dead-but-YES" rate at 97c is ≈2.9%; the buffer should keep failures far below that. Loss is capped at 1.5% of bot equity per city-day ($75 as a Rookie).

What must be true: stale YES bids of 3c or more survive on brackets the station has already killed, long enough for a 15-minute observation poll to see them.

How fast the ledger shows it: every trade settles ~20:00Z the next day. One week shows the fill frequency. Any YES settlement on a "dead" bracket is an immediate kill.

## Bear
- **Latency.** We see a reading 30-75 minutes after traders on 1-minute ASOS/TWC data:
  - obs refresh every 900 s (config/fund.json obs_*);
  - NWS observations arrive up to ~20 min late, and are mostly hourly METARs;
  - the 2nd-highest rule (:164) waits for a second confirming reading.

  At 03:39Z, every decided bracket of live KXHIGHCHI-26DEC01 sat at a 1c YES ask with **no YES bid**, so `na` is None and there is nothing to buy (:172-173). The stale window may close before we see it.
- **Tiny size.** mkt_frac 0.5% of bot equity (:118) means ~25 contracts as a Rookie, or $0.50-2 per trade.
- **Idle rule.** Rare fills put it at risk of the 5-day idle retirement.
- **Station not checked against the rules.** The station map (:24-25; e.g. KAUS for CLIAUS) is inferred, and the bot never calls `ctx.rules(m.id)`, which now names the CLI site.
- **Sizing quirk.** `int(0.5*nas) or max_qty` (:183) orders 400 contracts when the displayed size is 0-1. Harmless (the broker fills at most 50% of displayed size), but sloppy.
- **Shared subject.** It shares the city-day subject with night_floor and tail_no_maker.

Committee view: SEAT — a real identity with fees checked, fail-safe guards and small losses; add a one-line check at :159 that the rules text for ms[0] names the expected CLI code (skip the ladder otherwise) at the first evolution, and judge it on fill count by day 7.
