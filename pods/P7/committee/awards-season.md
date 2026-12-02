# Committee memo: awards-season (forecaster beat, EVENTS-002 split; run by engine/forecast_trader.py)

Idea review (EVENTS-002): VERIFIED WITH CORRECTIONS. Live KXOSCARNOMDIR-27 (23:21Z): 27 legs, not mutually exclusive, exp 2027-01-21, close 2027-12-31.

| Leg | Quote |
|---|---|
| Fielder | 0.63/0.64 |
| Villeneuve | 0.59/0.64 |
| Wilde | 0.49/0.52 |
| McDonagh | 0.49/0.50 |
| Hamaguchi | 0.34/0.35 |

## Bull

This is the best-specified forecaster beat:
- **Rules and calendar drive the outcome.** Slot counts are fixed: 5 per Oscar category, 10 for Best Picture, 6 or 8 for the Globes. Dates are official: Globe nominations Dec 7, Oscar nominations Jan 21, Grammys Feb 7.
- **Strong outside view.** Precursor reference classes such as Globe/guild → Oscar nomination and the precursor leader → winner give n ≥ 20. That is the only case where the beat allows conf ≥ 0.6.
- **Hygiene.** No pundit buzz. Mid 0.20-0.80. 72h before announcement. Progress to `exp`, which is right here because `exp` is the announcement date.
- **Non-political.** Unlike fiscal deadlines, none of these markets is political, so TimeSeek's politics penalty does not apply.
- **Coverage and books.** The engine scans every KXOSCAR* series (`series_prefixes_by_pod`), and contested legs trade at 1c spreads, so taker cost is mostly the fee.

What has to be true: at least one precursor fact that arrives inside the window (critics' awards, Globe nominations Dec 7, DGA in January) is underweighted on legs that are a toss-up. At conf 0.6 the bot needs about 8.3c net of fee over the ask.

How fast the ledger shows it: Globe nominations settle Dec 9 (tradable only until Dec 4). Oscar nominations settle Jan 21. A Brier verdict comes by late January.

## Bear

- **Thin, efficient books.** McDonagh has 4.8 lots at the ask and Wilde 5. ForecastTrader takes at most 50% of the displayed size, so 2-3 contracts a fill. BDW find no entertainment favourite-longshot bias. These legs are followed by professional awards handicappers.
- **Slow settlement.** Positions settle 51-68 days out. Expired forecasts are HELD (forecast_trader.py:65-66), so capital sits past the 21-day maturity window.
- **Wrong slot rule.** The rule "sum ≤ K" (:26-34, kill (c) :111-112) breaks for co-directors. Phil Lord and Christopher Miller are separate legs that share one slot. The rule as written would force mispricing or a false hygiene pause.
- **Wrong engine claim.** :55 says the engine looks only at `close`. It uses `exp` first (forecast_trader.py:77).
- **Coverage gaps.** KXGGNOM, KXGGWINNER and KXGRAMAOTY match none of P7's scan prefixes ("KXGOLDENGLOBE" and "KXGRAMMY"). Those legs appear only through daily discovery (vol24 ≥ 150), so check the frame.
- **Overlap.** It shares subjects with p7_slot_devig (same events) and p7_deadline_ladder_maker (KXGRAMMYCOUNT).

Fixes (brief):
- **:26-34 and :111-112:** count a co-directing pair as one slot.
- **:55:** correct the engine claim.
- **Config:** ask Engineering to add the "KXGG" and "KXGRAMAOTY" prefixes.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the cleanest non-political, rules-and-precursor beat in the pod, but thin books cap capacity and settlements fall 7-10 weeks out; fix the co-director slot rule at :26-34/:111-112 before the first shift.
