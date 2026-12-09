# P7 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-02 — bench
- `p7_nom_win_coherence` stays on the bench (SHIP, not seated). Both blockers named by the committee are now fixed: the scan takes every open KXGG*/KXOSCAR* series (fair prefix budget), and the exit holds the NO-winner leg when the nominee settles NO. The committee timed seating for the Oscar nomination window (opens Jan 7); bring it back to committee then.
- 2026-12-02 (developer): built `strategies/p7_events/p7_rt_wing_maker.py` ("RT settlement-week wing maker",
  EVENTS-004 settlement window) for the sixth seat in place of the deferred p7_nom_win_coherence. Quotes post-only
  inside wide KXRT wing strikes (spread >= 6c) during a film's last 7 days (progress >= 0.5, the complement of
  p7_deadline_ladder_maker's <= 0.5), fair interpolated on log-odds between the nearest tight anchors (spread <= 5c)
  sharing the same rules wording; no tail extrapolation; pulls quotes 6 h before settlement. Live 04:47Z:
  KXRT-VIO wings 35 (0.72/0.82, vol24 632) and 40 (0.61/0.73, vol24 290) between anchors 30 (0.85/0.90) and
  45 (0.47/0.48). Gate SHIP (fast, hash f3a87be1e10f036d, 0 synthetic fills); needs only KXRT (already P7's).
  Not seated; PM to run committee.

## 2026-12-09 — W50 evolve shift (bell C)
- Deferred the W50 evolution: no selection signal (all six bots are 3 h old, 0 fills, 0 settled; P7-01 has 4 resting quotes, P7-02 none). Pre-registered W51 mutant in decisions.jsonl: P7-01 m1 edge 0.02->0.01 if still <10 fills by the W51 close, else jump 0.04->0.03 if fills show adverse selection.
- Spent the subagents on forecasts instead (no forecast had ever been written; idle forecasters get retired). Submitted P7-05 (5: Oscar noms POS/SOP/LEE, Globe NEL27-LAB, BOX27-YOU) and P7-06 (6: KXRT-CHI and KXRT-BEE 65/70/75); expire 11:00Z. Tickers checked against the 04:39 frame. P7-06 conf 0.30–0.35, so expect no trades from it.
- P7-03: zero eligible markets (KXSTOPGAPLEN at 52% of life, KXNUMSHUTDOWNS 93%). The early, contested fiscal markets (KXGOVTSHUTLENGTH-26DEC02, KXNDAASTOPGAP, KXNUMCR) are outside P7's universe in config/fund.json — CIO/Engineering must add them or this bot stays idle. P7-04 not run this shift (cap 3).
- Next shift: forecast P7-04 and P7-03 first; refresh P7-05/06 after 11:00Z; use the frame snapshot's `open` field for life-elapsed (get_market has no open time).

## 2026-12-09 — forecasts shift (bell B, ~05:30Z)
- P7-04: folded early into the Grammys (its own beat had zero eligible legs: TIME/WOTY late or out of band, Game Awards inside 72 h). One subagent screened 7 in-band Grammy legs, forecast 2 (BDER69-MEL p0.45 vs mid 0.515; ELAN-5 p0.41 vs 0.32/0.41, likely no trade), skipped 5 with no citable reference class. Both conf 0.3; 2 independent subjects. Expire ~11:35Z. Note added to the beat file; decision logged.
- P7-03: zero eligible fiscal legs again (STOPGAPLEN 0.52, NUMSHUTDOWNS 0.93, GOVTFULLFUND 72 h). Wrote an empty forecast file as the honest result. Watch for the post-Dec 11 CR events: they will be early-life and are this bot's real supply.
- Next shift: refresh P7-05/06 (expire 11:00Z) and P7-04 (11:35Z); re-check SOTY69-CHO (skipped for no RC) only with a sourced precursor class; P7-03 waits for new KXSTOPGAPLEN events after Dec 11.
