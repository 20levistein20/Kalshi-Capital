# Committee memo: year-end-designations (forecaster beat, EVENTS-002; run by engine/forecast_trader.py)

Idea review: VERIFIED WITH CORRECTIONS. Live markets (public reads, 23:24Z):

| Event | State |
|---|---|
| KXWORDOFTHEYEAR-26DEC | MECNET, 9 legs. Only larping 0.23/0.31 is in band; the rest are 1-13c on 1-27-lot books. |
| KXTIME-26 | Top legs are all politicians: Talarico, El-Sayed, Mamdani, Colom, Andrews. |
| KXGAMEAWARDS-2026 | GTA VI 0.94. Ceremony Dec 10. |

## Bull

The beat matches the EVENTS-002 mechanism:
- **One decision-maker.** Each market resolves on a single editor's or jury's published decision, on a calendar the designator sets.
- **Rules traps.** The checklist (year-end-designations.md:36-40) catches the traps that misprice these markets:
  - Word of the Year is non-exhaustive, and its listed mids sum to only about 0.56.
  - KXTIME's group and cover clause lets several legs pay.
- **Designator history.** It uses designator habits, not popularity. Examples: Merriam-Webster's data-driven picks since 2024, and TIME's 11/32 group-or-concept years.

Hygiene is right for TimeSeek:
- mid 0.20-0.80;
- 72h clear of the announcement, which addresses the AP-exclusive leak;
- no legs under 10c;
- conf ≤ 0.5 unless n ≥ 20.

What has to be true: on the 2-4 in-band legs, designator history moves p at least ~11c away from the ask (conf 0.5 plus a 1.5c fee). Example: larping YES needs p ≥ 0.43.

How fast the ledger shows it: fastest of the four beats. Everything resolves by about Dec 15. Marks settle within 2 weeks.

## Bear

**Almost nothing is tradable.**
- Word of the Year has one in-band leg, quoted 8c wide on about 200 lots.
- Game of the Year is excluded from Dec 7. GTA at 0.94 is outside the consensus band anyway.
- KXTIME-26's leaders are election-driven politicians, which the beat's own horse-race exclusion removes (:13-14).

**Short life and idle risk.**
- Expect 0-3 trades before the season ends in mid-December.
- Six briefs without a fill retires the bot as idle (fund/referee.py:35).
- After that the beat is empty until next November.

**Brier sample.** 30 resolved forecasts is about 2-3 independent events.

**Wrong engine claims in the brief.**
- :79 says expired forecasts are sold at the bid. The engine holds them (forecast_trader.py:65-66).
- :55-56 says P7 series are not scanned. KXWORDOFTHEYEAR, KXGAMEAWARDS and KXTIME are now in P7's `series_by_pod` (config/fund.json).

**Overlap.**
- The same events are in p7_slot_devig (KXWORDOFTHEYEAR, KXGAMEAWARDS at K=1).
- They are also in P8's series list, so the fund-wide 3% subject cap is shared.

**Calendar unknown.** The announcement dates are not confirmed. M-W announced Dec 9, 2024 and Dec 15, 2025, so the 72h cutoff is a guess.

Fixes:
- Correct :55-56 and :79.
- After the Game Awards, fold the beat into awards-season rather than idling.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — rules-driven and quick to resolve, but live in-band supply is one or two legs for about two weeks, so it will likely produce little evidence and should be folded into awards-season after Dec 15.
