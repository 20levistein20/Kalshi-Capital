# P2 gate-count audit: patient, blind or broken? (2026-12-11 10:00Z, PM Dev Ranganathan)

**Why.** LESSONS 12-11 (P4-04 rule): a bot whose normal state is "no orders" must show what its gates let through. All four live
P2 makers `ctx.log` only when they emit orders (p2_mention_noskew.py:160, p2_tsa_ladder.py:214, p2_wx_ladder.py:248,
p2_wx_shoulder_no.py:179), and the engine keeps only the last tick's logs (engine/runner.py:397). Right now P2-03, P2-05 and
P2-06 have **0 resting orders** and empty notes, so the ledger cannot tell patient from blind. P1 and P6 ran the same check this morning.

**Method.** `p2_gate_count_audit.py` replays all 111 ok snaps (12-09 01:36Z .. 12-11 09:34Z) through each bot's own `on_tick`,
roster params applied, stub rookie-half account, `mem` carried, orders captured, never executed (harness pattern from P6).
`p2_03_funnel.py` counts P2-03's `eligible()` gate by gate on two snaps. Output: `*.out.txt` next to this file.
Not modelled: snaps carry no `ext` (NWS forecasts) and no `trades`, so the weather bots' forecast gates and P2-03's flow guard
are not exercised; positions and resting orders (live) are not in the stub; 2-min fast ticks between snaps.

| bot | universe mkts med/min/max | snaps quoting (replay) | quotes | last replay quote | live now |
|---|---|---|---|---|---|
| P2-03 mention NO-skew | 246 / 182 / 333 | 52/111 | 1,038 on 37 mkts | 12-10 03:36Z | 0 orders, 10 pos |
| P2-04 TSA ladder | 11 / 5 / 14 | 24/111 | 54 on 3 mkts | 12-10 03:36Z | 2 orders (KXTSAW-26DEC13-A2.25 NO 0.49 x15, 0.52 x1) |
| P2-05 city-day ladder | 35 / 18 / 36 | 28/111 | 86 on 14 mkts | 12-10 16:20Z | 0 orders, 5 pos |
| P2-06 shoulder NO | 83 / 42 / 84 | 0/111 (no forecast in snaps) | 0 | n/a | 0 orders, 3 pos, 4 fills lifetime |

0 crashes in 444 bot-snaps; no snap has an empty universe for any bot.

## Verdicts
- **P2-03: PATIENT, window opens 12-11 15:00Z.** Funnel at 09:34Z, 208 series markets: 117 call > 6 d out, 55 settle > 20 d,
  14 past the call-day cutoff, 22 not two-sided, **0 eligible**. The 55 are the Dec 17 calls (NKE 14, KMX 10, ACN 8, BB 9; exp
  **12-31 15:00Z**) and GIS Dec 16 (14; exp 2027-03-31). `max_settle_days` 20 admits the Dec 17 events at exactly
  **12-11 15:00Z** (12-31 15:00Z - 20 d), the same opening P1 found for P1-05. At 12-10 02:34Z the funnel had 17 eligible
  (COST 9, CIEN 4, ORCL 4), which matches the live fills. The 30 h silence since 12-10 04:00Z is the gap between the Dec 10 calls'
  cutoff and the Dec 17 settle window, not an outage. **Check at the next shift after 15:00Z: P2-03 must hold resting quotes on
  NKE/KMX/ACN/BB strikes inside mid 15-85c with spread >= 3c (NKE alone shows ~8 such at 09:34Z: TARF, ALPH, APEX, SABR, SKIM,
  MIAM, DTC, HYBR). Zero orders then = BLIND, investigate.**
- **P2-04: NOT BLIND live; replay gap open.** Live holds two NO bids on KXTSAW-26DEC13-A2.25 and logged rung-move pulls on
  KXTSAD-26DEC10 at 01:58/02:29/06:00Z. The replay quotes nothing after 12-10 03:36Z although A2.25 (48/50, ~67 h to close, inside
  lead 192 h / stop 36 h) is in window. The stub has no positions, `hold`/`fills` mem and no trades, so the replay is the
  suspect, not the bot. Not resolved this shift.
- **P2-05: PATIENT by construction, forecast gate not replayable.** Quotes from mids/pulls in replay until 12-10 16:20Z;
  later ladders need the NWS `ext` the snaps lack. The live bot filled AUS-26DEC11 NO at 03:14/03:28Z, so it is alive.
- **P2-06: not judgeable from snaps** (forecast_max is None in every replayed tick). Alive live (4 lifetime fills); its gate
  counts can be checked only from a live log line.

## What changes
- The m1 rewrites of P2-05/P2-06 (unseated, `decisions.jsonl` 12-11 05:36Z) already add the in-window log the rule asks for.
  P2-03 and P2-04 still log only on orders. **Rule for the next code change to either:** log the funnel every tick
  (`ctx.log(f"universe {n}, eligible {k}, quoted {q}")`) so the last-tick notes show the gate count, not an empty string.
  No change to live bots now (a log-only mutant is a new seat with no new edge; bundle it with the next real change).
