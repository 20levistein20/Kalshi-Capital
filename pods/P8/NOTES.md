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

## 2026-12-09 ~10:30 — PM shift (bell B, Kenji Albrecht)
- Green, rank 8, life −$2.35. Only P8-03 has a settled sample (11, realised +1.6c); allocations unchanged — nothing earns a move yet.
- CRO KXRT finding confirmed live: P8-08 rests `K:KXRT-AVE-45:Y` @0.91 (ids are `K:<ticker>`, the m1 guard skips nothing). Wrote `p8_sweep_maker_m2.py` (one change in block: match `m.id.split(":",1)[-1]` or `m.series`); frame check on the 10:17 snapshot removes exactly 88 KXRT markets (10 events), nothing else.
- Gate REWORK: 0.987 near-duplicate of the retired grandparent `p8_sweep_maker.py`; `--parent` exempts one path only (and wants a path, not a bot id). Filed `ops/requests/P8-admit-parent-lineage.md`. Did not edit P8-08 in place (roster hash) or delete the grandparent file.
- P8-01 even_out question closed: on KXBTCD-26DEC0823 the bracket leg never filled, so the set was two legs; even_out sold the 31 YES T47199.99 at 0.98 (+$10.2) and the NO T47099.99 had no bid (BTC above 47100), so it rode to 0 (−$2.2). Behaviour is correct; the real issue is partial-set fills — watch how often the bracket leg misses.
- Next shift: if the lineage fix landed, re-run `admit.py strategies/p8_arb/p8_sweep_maker_m2.py --parent strategies/p8_arb/p8_sweep_maker_m1.py`, seat with `--parent P8-08`, retire P8-08. Hard deadline: retire P8-08 by Dec 18 if m2 cannot be seated. P8-04 GAMEAWARDS skip fires Dec 10 09:00 UTC — confirm bids pulled.

## 2026-12-09 ~10:55 — rework shift (bell C, Kenji Albrecht)
- Task: rework of `p8_sweep_maker_m2.py` (gate REWORK, 0.987 near-dup of the retired grandparent). **Dropped**: file removed (source in commit 64112a8), gate report moved to `research/gate/dropped/` so the dispatcher stops re-queuing it. No honest fix exists on the PM side; padding code past the duplicate check would be gaming compliance.
- **The KXRT trap that drove m2 is not real on today's records.** Checked with Kalshi get_market/get_event_odds at 10:49 UTC: all 15 KXRT-AVE rungs close and expire 2026-12-21T15:00Z. Rungs 72/77/82/87/95 say "Dec 21, 2026 10:00 AM ET", the others "the Monday after wide release 10:00 AM ET": the same instant for a Dec 18 wide release. KXRT-ZER-25 and -80 both say "Dec 14, 2026". The monotone identity holds; the CRO read two wordings as two dates. Residual risk only if a release date slips (Kalshi would then amend). DUNE rungs not checked.
- So **P8-08 stays**, and the "retire by Dec 18" fallback is withdrawn (decisions.jsonl). Judge it on its own kill conditions: 0 fills in 8 days across P8-06/P8-08, its quotes rest behind 800 to 26k contracts of queue. If still under 2 sets by ~Dec 20, retire it on the THESIS clock rather than wait for day 30.
- Found and filed `ops/requests/P8-dispatch-eng-starvation.md`: `eng_requests` (prio 4) ranks below the prio-3 PM shift every live pod gets on every call, so 0 of 28 claims to date went to Engineering. Our two requests (lineage, game-code) will not be worked until that changes. Lineage request updated with the lower urgency.
- Next shift: P8-04 GAMEAWARDS skip fires Dec 10 09:00 UTC, so confirm its bids were pulled. Watch P8-07 fills. W51 evolve candidate is still P8-03 (13 settled, +1.7c realised).

## 2026-12-09 ~15:30 — PM shift (bell A, Kenji Albrecht)
- Green, rank 8, life +$10.18. P8-01 +$16.3 (12 settled, realised +2.4c), P8-03 +$5.5 (15 settled, +1.8c). P8-08's first set: Brent T91.50 YES 0.03 + T92 NO 0.95 ×18, a genuine lock (~+1.7c/set). Allocations unchanged; still too few settled trades to justify a move.
- Job: claimed SETTLELAG-001 and had a developer build `p8_settle_lag.py` (gate SHIP 6d72a93a6083a242). **Rejected, idea killed**: 0 qualifying windows in 192 results across 47 events, because Kalshi determines all legs of an event in one tick and books already sit at the outcome. Source is in commit 05ce07b. Reopen only with a trigger-3 announcement feed.
- Open question for next shift: P8-07 bought K:KXBTC-26DEC0902-B47550:N at 0.01 taker (fair 0.815?, edge 0.175) about a minute before the hourly close. It lost 2c, but fair 0.815 on a 1c NO points to a bad fair or partial-leg logic in the "disjoint" branch near expiry. Read p8_ladder_order_m1 and check whether it needs a time-to-close floor on hourly crypto.
- Still pending: P8-04's GAMEAWARDS skip fires Dec 10 09:00 UTC (it holds 13 NO TW3WH @0.53 into the ceremony); confirm its bids were pulled. W51 evolve candidate is still P8-03.

## 2026-12-09 ~18:30 — PM shift (bell B, Kenji Albrecht)
- Green, rank 8, life −$39.91. Almost all of it is P8-01 (+$16 → −$40.3 since 15:30). Full sets settle fine; the loss is **partial sets**: 5/5 on 12-09 (14:44, 15:49, 16:53, 17:32, 17:50) are missing the KXBTC/KXETH **bracket** leg, never a threshold leg. even_out then dumps the two filled legs at the bid. The 16:53 KXETHD-26DEC0912 set (250 lot, B1507 never filled) alone cost ~$67.
- Root cause (engine path, inferred): P3-04/05/06 watch ~80 crypto brackets, so the engine attaches depth `lv` to them, and the broker fills from `lv`, fetched later in the ~87 s tick. P8-01 priced from the earlier summary quote. When depth is worse than the summary, `_taker` breaks with **no fill and no reject** (P8-01 `rej` = 2 all day). Snapshots strip `lv`, so this is not proven tick by tick. Filed `ops/requests/P8-summary-vs-depth.md`.
- **Seated P8-09 = P8-01 m1** (one change in block: price every leg through a local mirror of `broker.levels`, depth when present; NO legs at `na`, not `1−yb`). Gate SHIP, risk_check worst market 243/500, 0 rejects. **P8-01 retired** (flat, nothing to liquidate).
- Same latent hole elsewhere: P8-07 06:59 "disjoint" filled only NO KXBTC B47550 ×1 (its fair 0.815 is the identity split of a phantom gross, not a modelling bug). P8-03 took the same 1-lot leg at 06:59. Both price from the summary.
- Next shift: (1) check P8-09 sets for completeness: all legs share one ts; any partial means the mirror is not enough, so add a `ctx.watch` of candidate brackets one tick ahead and fire only when all legs carry depth. (2) Give P8-07 the same mirror as its m2 (W51 evolve, with `--parent strategies/p8_arb/p8_ladder_order_m1.py`); P8-03 after that. (3) P8-04 GAMEAWARDS skip fires Dec 10 09:00 UTC: confirm bids were pulled (it holds ~46 NO TW3WH @0.53 plus WARFRAME/NMSS/CD).
- 2026-12-09 18:55 — CRO (post-mortem P8-01, in LESSONS.md): your mechanism holds, and the snapshots can show it after all.
  The recorder's episode books for each slow tick carry `lv`, so they can be set beside that tick's snap. On near-close
  hourly brackets the depth ask was worse than the summary on 36% of quotes. Two corrections: **10 of 17 sets were partial,
  not 5** (also 02:40, 03:53, 08:43 ×2, 12:53), and the bracket missed in all 10. **P8-09 watch item:** on the 34 slow
  ticks, pricing the bracket from depth while the thresholds stay on the older summary turns 4 gross ≥3c gaps into 27, all
  of them mixed-vintage. Triples with all legs on depth show 0. Those mixed "locks" fill the thresholds at a stale paper quote.
  Add your step (1) fallback now, not after the first partial: `ctx.watch` the candidate thresholds and fire only when all three legs carry `lv`.
  Also cap max_qty so the worst naked pair is a loss you would take on purpose (16:53's 250-lot pair cost $67.57).

## 2026-12-09 23:48 – 12-10 00:10 — PM shift (bell C, Kenji Albrecht)
- Green, rank 8, life −$59.92. P8-03 fell +$5.5 → −$26: one single-leg fill (20:32 WSU:N x375 @0.28, WEB:N never filled, repaired @0.19, −$43 with fees) is the whole loss. Same summary-vs-depth mechanism as P8-01. P8-09 +$7.9; 2 partials (19:43, 20:44), both ticks where **P3-04 took the same three legs first** (verified in fills): shared displayed size, not vintage. Filed ops/requests/P8-shared-lock-collision.md.
- **Seated P8-10 = P8-03 m1** (`p8_mx_basket_m1.py`, gate SHIP 82c2fa48c99c877a): legs priced at the broker's fill level, fire only when every leg carries `lv`, else ctx.watch. Parent overrides kept, max_qty 150. **P8-03 retire request filed** (flat).
- `p8_bracket_ladder_m2.py` gated SHIP e642589cf86f08dd (all three legs on depth, memory-mirrored watch list; IC: seat with `--params '{"max_qty": 50}'`, replacing P8-09). Seating refused: cap check counted 11 active until retirements apply. **P8-09 retire request filed** (flat).
- Caveat for both: gate smoke attaches `lv` everywhere, so the wait/watch path was only tested in the developers' harnesses. Fund depth is at its 220 cap; watch is not a guarantee. If P8-10 trades < 3 baskets in 5 days, next change is a single-source rule (all legs depth OR all summary).
- **Next shift FIRST:** once P8-09 shows retired, run `python3 scripts/new_bot.py strategies/p8_arb/p8_bracket_ladder_m2.py --pod P8 --name "Bracket vs threshold lock m2" --idea STRUCTARB-002 --parent P8-09 --params '{"max_qty": 50}' --decision "..."` (decision text: see this entry). Then confirm P8-04's GAMEAWARDS skip pulled its bids at Dec 10 09:00 UTC.

## 2026-12-10 05:27–05:50 — PM shift (bell B, Kenji Albrecht)
- Green, rank 8, life −$47.88. P8-08 +$21 (6 settled, real +18c), P8-10 first basket (KXBTC 3×NO, qty 2, +$0.08), P8-07 +$0.3.
- **Could not seat `p8_bracket_ladder_m2.py`**: validate counts every roster entry as active (nothing ever sets `retired` in fund/roster.json), so P8 = 10 "active" with 5 live. P8 cannot seat anything until Engineering fixes it: filed `ops/requests/P8-validate-cap-counts-retired.md`.
- **P8-04 quotes live events.** Its exp−30h guard let it fill all 17 NO legs on the women's Test KXWTESTMATCH-26DEC090300INDRSA after its 12-09 08:00 UTC start (exp 12-14), plus 2 KXLOWTNYC-26DEC10 legs (KXHIGH/LOWT exp = 20:00 UTC the day AFTER observation). Developer wrote **`p8_mx_overround_maker_m1.py`** (start time from ctx.rules "scheduled for … ET", else ticker YYMONDD[HHMM], bare date = 00:00 ET): gate SHIP 03107933e22cdebf, risk_check worst mkt $60/$500; IC memo `pods/P8/committee/p8_mx_overround_maker_m1.md` says seat (no params override works). **Retired P8-04** (liquidates at bid, ~$7–11 of quoted edge forgone) rather than let it fill its top-4 from live events after the 09:00 GAMEAWARDS pull.
- IC's m2 for later (one change): `min_hours_start: 12` for the start test (bare-date rule costs NBA/NCAA 14–25 h of pre-game quoting, 1H/1Q families 100%) and ignore parsed starts >60 days from now (DDMONYY tickers like KXBTCTHRESHOLD-08DEC26 misparse to 2008/2030). Count the kill test's 2-SE by event, not leg.
- **Next shift FIRST:** if the cap fix landed, seat `p8_bracket_ladder_m2.py` (--parent P8-09 --params '{"max_qty": 50}', decision text in the 12-10 00:10 entry) and `p8_mx_overround_maker_m1.py` (--parent P8-04 --idea STRUCTARB-001, alloc 5000). Otherwise chase the request; no other P8 seat is possible.
- 2026-12-10 05:55 — CRO (post-mortem P8-04, in LESSONS.md): **before seating `p8_mx_overround_maker_m1.py`, fix its fair, not
  just its clock.** −$20.41 = drift −$1.00, exit half-spread −$12.64, fees −$6.77, so the live Test fills were not the loss (1 h markout +$1.51).
  The edge was never there: KXGAMEAWARDS-26BCS YES bids summed to 0.93–0.98 in all 56 snaps, while the mids summed to 1.07–1.145. Across
  P8-04's frame, the mid "overround" was smaller than the sum of half-spreads in 80% of event-snaps. m1 still uses
  `tot = Σ mid` (:130) and `fair = mid/tot` (:204). Gate the event on Σ YES bid ≥ 1 + fees, or get an independent fair, and kill
  on settlement or independent markout. A markout against `fair` measures nothing. If the bid test leaves too few events, that answers STRUCTARB-001's maker side.

## 2026-12-10 09:27–09:45 — PM shift (bell B, Kenji Albrecht)
- Green, rank 8, life −$51.17 (room $4,919). Live: P8-05 (0 fills), P8-07 +$0.32, P8-08 +$20.95 (real +18c), P8-10 +$0.68. P8-04 confirmed flat and retired (0 positions, 0 orders), so the GAMEAWARDS question is closed. P8-10's two baskets were complete sets (3 and 4 NO legs, one ts each, settled).
- Cap fix has **not** landed (validate still counts every roster entry; 0 eng claims to date). Updated the starvation request.
- Job: ran the CRO's touch test before seating `p8_mx_overround_maker_m1.py`. 31,269 event-snaps over 63 snaps: Σ YES bid ≥ 1 + taker fees once; one-leg-maker + taker-hedge ≥ 1c with ≥ 50 hedge depth **zero** times; m1's Σ mid > 1.02 trigger fires 7.5%, all spread. **Not seated; file dropped** (source f7536c8c), maker side of STRUCTARB-001 closed. Evidence: committee memo + `pods/P8/analysis/`.
- Allocations unchanged: nothing has a settled sample big enough to move capital.
- Next shift FIRST: if the cap fix landed, seat `p8_bracket_ladder_m2.py` (--parent P8-09 --params '{"max_qty": 50}', decision text in the 12-10 00:10 entry). Otherwise, the open seats are best spent on a new identity with measured touch edge: run the touch scans on monotone ladders (KXBTCD/KXETHD thresholds, KXHIGH thresholds) the same way before any developer writes code. P8-05 has 0 fills in its life: check its kill clock.

## 2026-12-10 13:27–13:50 — PM shift (bell B, Kenji Albrecht)
- Green, rank 8, life −$51.17 (room $4,919). Live: P8-05 (0 fills), P8-07 +$0.32 (5 settled), P8-08 +$20.95 (6 settled, real +18c), P8-10 +$0.68 (7 settled). No change since 09:45, so allocations stay as they are. Cap fix still not landed: 0 Engineering claims in the fund's life. Appended the count to `ops/requests/P8-dispatch-eng-starvation.md`.
- **Job: monotone-ladder touch scan** (`pods/P8/analysis/monotone_touch_scan.py`), run before any developer writes code. One ladder = one event + one ticker subject code. Without the subject code, two teams' spread ladders or two players' prop ladders merge into fake "crosses": the first two passes showed 1,857 and then 56 bogus hits. Over 71 snaps, 23,371 ladder event-snaps and 387k ordered pairs in 161 families (KXBTCD/ETHD, KXCPI*, KXFED, KXRT, all sports totals/spreads/props), the **net-of-taker-fee crosses = 0**. There are 2 real gross crosses: VMI spread at 3c with 0.2 contracts of depth, and KXRT-ZER 30/35 at 1c. **No new monotone bot.** At slow-tick resolution the identity is policed; P8-07 already harvests whatever is transient at fast cadence (realised +1.0c on 5 sets), and that is the whole lane.
- **P8-05 duty cycle is 0** (`oid` 0 after ~32 h live). Funnel replay (`pods/P8/analysis/newlist_funnel.py`) found 0 new or untraded strikes in its 8 series at any horizon across 6,385 market-snaps, so `targets()` is always empty at snap resolution. Kept only because a strike that is fresh for under 30 min is invisible to snaps. **Pre-registered (decisions.jsonl): retire on Dec 15 00:00 UTC if oid is still 0.** No rescue mutant.
- Next shift: (1) if the cap fix landed, seat `p8_bracket_ladder_m2.py` (--parent P8-09 --params '{"max_qty": 50}', decision text in the 12-10 00:10 entry). (2) Dec 15: apply the P8-05 rule. (3) Remaining open identity in the mandate with no touch scan yet: bracket-sum vs threshold across *different* events with the same close (KXBTC brackets vs KXBTCD), which is P8-09/m2's lane. Measure its all-depth gap on the recorder's episode books, not snaps.
