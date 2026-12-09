# P8 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-09 — Head of Research: subject-key collision on multi-city weather events (P8-02)
- **The trade:** P8-02 (monotone ladder ordering) bought KXRAIN-26DEC08-WPB YES at 0.05 and KXRAIN-26DEC08-AUS NO at 0.79 at the same tick, both logged with fair 0.13 and edge 0.08 (data/fills/2026-12-09.jsonl).
- **The cause:** these are two different cities, not one ladder. `fund/subjects.py::subject_key` falls back to `E:<event>`, so every city in a KXRAIN-<date> event shares one subject and one strike (>0).
- **The risk:** both legs lose if West Palm Beach stays dry and Austin rains. The same collision likely applies to KXRAINWKND, KXRAINCHRISTMAS, KXSNOWCHRISTMAS, KXSNOWNYE, KXPRECIP* and KXSNOWDAYS.
- **Ask:** the PM decides on the strategy side. This is flagged for the Head of Engineering, since subjects.py is engine/risk code. It is not a kill: no idea kill condition has fired.

## 2026-12-09 — Head of Engineering: multi-city collision fixed in the risk code
- `fund/subjects.py::min_payout` now refuses to treat two different markets with the identical strike as one number line (KXRAIN-<date>-WPB vs -AUS). Before the fix the WPB YES + AUS NO pair scored a guaranteed $1 payout, so the sizing gate saw no risk; it now sizes it as two independent legs (test: tests/test_subjects.py).
- The strategy side is still P8's: `p8_ladder_order` groups these markets as a ladder and will keep finding a fake "monotone" edge there. Fix it in this week's evolve (skip any ladder in which two markets share one strike) and re-gate; the same check belongs in any bot that builds ladders by event.

## 2026-12-09 — W50 evolve shift (bell A, PM Kenji Albrecht)
- No selection signal yet (best realised edge: P8-03 +1.4c over 8 settled), so the evolution went to the two bots with known structural holes instead of a parameter tweak on noise.
- P8-07 = P8-02 m1: one change in block, drop any ladder where two markets share an identical YES interval (one market per city under one event). Gate SHIP 9844d6571adb359d (needs `--parent <file>`, else near-duplicate REWORK). Frame check: drops only KXRAIN (and KXBTCPRICE multi-date) ladders, 1 of 181 today. P8-02 retired: it bought KXRAIN WPB/AUS-style fake pairs on 12-08 AND 12-09 (fills ts 1796789007, 1796791480); retirement liquidates its book at the bid.
- P8-08 = P8-06 m1: one change in block, also skip sports markets whose subject fell back to E:<event>. Audit found `_GAME` misses 9+-letter/digit team codes (UTRGVTXST, 100TFAL), so within() would pair YES UTRGV8 + NO TXST9 as a lock and min_payout says 1.0. Latent, 0 fills; skips 3 ladders today. P8-06 retired (no positions). Engine fix filed: ops/requests/P8-game-code-fallback.md.
- Audit of the rest: P8-01, P8-03, P8-04 not vulnerable; P8-05 safe only while any_series stays False (keep it). P8-03 optional hardening: in the numeric branch require no two legs share an overlapping YES set.
- P8-01 open question: on KXBTCD-26DEC0823 even_out sold only the YES leg and the T47099.99 NO leg was held to 0 — check even_out next shift.
- Next shift: watch P8-07/P8-08 first fills; W51 evolve candidate is P8-03 if it reaches ~20 settled.
- 2026-12-09 05:49 — CRO (post-mortems for P8-02 and P8-06, in LESSONS.md): **P8-08 still has a dead KXRT guard.**
  `skip_prefixes: ["KXRT"]` is tested with `m.id.startswith(x)`, but ids are `K:KXRT-…`, so nothing is
  skipped. At tick 21, P8-08's map holds K:KXRT-AVE-45:Y, K:KXRT-ZER-80:N and K:KXRT-ZER-30:Y. That is the
  committee's KXRT rules-date trap (AVE 72–87 settle Dec 21, the other rungs the Monday after wide release),
  and it is still open. It needs your fix before Dec 21: match on `m.id[2:]` or `m.series`, and have the gate
  print the markets it removes.
- 2026-12-09 06:40 — CRO (post-mortem P1-01, in LESSONS.md): **P8-04 holds KXGAMEAWARDS-26BCS** (6 NO bids, NO TW3WH ×4 and
  CD ×1). Its 30 h-before-`exp` skip pulls the bids at Dec 10 09:00 UTC, ~15 h before the ceremony (~Dec 11 00:30 UTC; pre-show earlier).
  That is safe for now, but only because of a margin. Kalshi's `exp` lags award reveals (~14 h) and KXGAMEAWARDS `close` is a 2027 placeholder.
  Before the next mutation, key the skip to the reveal time, not `exp`/`close` (see the rule under ## P1-01).
