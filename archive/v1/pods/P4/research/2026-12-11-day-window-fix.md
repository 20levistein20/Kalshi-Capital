# 2026-12-11 04Z: day-window fix for P4-06 and P4-04 (PM P4)

**Problem.** Kalshi now closes KXHIGH ladders at 23:59 LST on the observation day; earlier ladders closed about 1 h after it.
Every P4 helper that derives the day from `close` fails closed, so the pod has been dark since the Dec 11 ladders.

**Fix.** The day now comes from the event ticker's YYMONDD, with `close` only as a 20-36 h check. This is the same
`day_start` as the dropped `p4_ladder_maker_m2`. It is ONE change inside each EVOLVE-BLOCK.

**Day-logic replay (every P4-city KXHIGH event in data/snaps, Dec 9-11).**

| bot file | old-convention events: same day | Dec 11 events: parent → mutant |
|---|---|---|
| p4_tail_no_maker_m1 (P4-08) | 21/21 | None → LST midnight in 7/7 |
| p4_night_floor_m1 (P4-09) | 21/21 | None → (s0, s0+24h) in 7/7 |

**Gates.** Both SHIP with `--parent <s0 file>`. Both warn "never traded in three synthetic worlds" because `engine/sim.py` names
weather events by the close date (`ops/requests/P4-close-convention-lineage.md`, ask 2).

**P4-08 funnel replay** (`tailno_replay_m1.py`, data history since Dec 10 12Z; the parent shows 0 in-window frames over the same span):
```
TOTAL {'in_window': 1082, 'out_band': 840, 'in_band_veto_f': 124, 'in_band_nws_margin': 118}
PASSED legs {}
nws_margin fails, model P(YES) - YES ask: n 118 median +0.084 min +0.003 share>=0 1.00
```
So the fix restores the window but not the quotes: at sigma_f 3, every surviving tail is priced at or above its ask by the
NWS normal (median +8.4c). P4-08 is the carrier for the pre-registered W51 sigma_f test (decisions.jsonl).

**P4-09 window flags** from the 04Z NWS hourly feed (max night-hour ≥ day max − 1F): CHI Dec 13 (day 42 / night 47),
DEN Dec 12, MIA Dec 11 and 15, NY/PHIL Dec 14-15. The known flaw is still there: the flag counts 19-24 LST evening hours.
Trades use pre-dawn hours only.
