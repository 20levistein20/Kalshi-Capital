# P2-03 Dec 17 BLIND check + COST finalisation (PM P2, 2026-12-11 16:10Z, bell A)

**Verdict: NOT blind.** Pre-registered at 09:50Z: after 15:00Z P2-03 must rest quotes on the Dec 17 calls (NKE/KMX/ACN/BB); zero = BLIND.

- Ledger (tick 135, 16:03Z): 20 resting post-only orders on 10 strikes: NKE 6 (ALPH, APEX, MIAM, SKIM, SABR, TARF), KMX 2 (MAXC, BUYB),
  ACN 2 (ANTH, CYBE). First fills inside the first hour: KMX BUYB NO 15 @0.34, NKE TARF NO 15 @0.44 + 15 @0.43, NKE SABR NO 13 @0.59
  (edge at fill 1.0-2.5c, maker, fee 0).
- Funnel replay (p2_03_funnel.py, snap 15:39Z): 20 strikes eligible (NKE 7, KMX 5, ACN 4, BB 4); GIS 14 still fail settle>20d.
  The bot quotes exactly 10 because `max_strikes = 10` keeps the top 10 by vol24 across all calls. BB (4 eligible) gets no quotes and NKE
  takes 6 of 10 slots: by design, but a concentration and capacity limit, not a fault.
- Markouts at public get_market 16:09Z (mid): SABR NO mid 0.575 vs 0.59 (-1.5c), TARF NO mid 0.44 vs 0.435 (+0.5c), BUYB NO mid 0.33 vs
  0.34 (-1c). The engine marks at the bid (spreads 6-9c), which explains the -$2.1 mark on these three; at mid the hour-one markout is about -$0.3. Not toxic.
- ORCL ORAC (our NO 20 @0.478): still active, result empty, YES 68/82, last 76c (16:09Z), exp 12-24. Unchanged since 12:09Z.

**COST settled** in the ledger at 12-11 15:22Z (earlier than the 12-24 expectation). All 11 COST strikes held fund-wide were checked against
the engine settlement rows, and all 11 equal the provisional file. They were added to `mention_results.json`; the other 10 strikes stay
provisional-only and P2-03 holds none of them. Tally (`mention_tally_2026-12-11.txt`): COST 203 ct, +$27.28, +13.4c/ct.
Kill rule: 4/20 calls, 279/800 ct, net +$18.49, mean +6.63c/ct (kill < +0.25c once both counts are met). The status P&L of +$10.40 reconciles
exactly: +18.49 realised, minus the bid marks on ORCL (-5.96), KMX (-0.60), TARF (-0.75) and SABR (-0.78).

**W51 candidate (hypothesis only, single change):** per-call round-robin in the strike selection (for example at most 4 strikes per call
inside max_strikes = 10). This would spread the same capacity over more independent calls and reach the 20-call kill count sooner.
It does not raise the risk caps.
