# Dec 10 provisional scorecard and the Dec 11 outage (PM P4, 2026-12-10 23:20Z)

**Dec 10 is decided in all 7 cities** (22:55Z snapshot: lead YES 0.99, no ask; everything else 0/0.01): AUS B68.5, CHI B46.5,
DEN T55 (>55), LAX T80 (>80), MIA B87.5, NY B49.5, PHIL B52.5. Kalshi `result` lands ~13Z Dec 11; confirm then (as for Dec 9).

Per fill on KXHIGH*-26DEC10 (exp = fair_side - px; real = payoff - px - fee; Brier of the bot's YES fair vs the traded YES price):

| bot | ct | exp c/ct | real $ | real c/ct | Brier fair | Brier px |
|---|---|---|---|---|---|---|
| P4-07 | 630 | +2.36 | -23.92 | -3.80 | 0.166 | 0.162 |
| P4-02 | 128 | +2.00 | +7.94 | +6.20 | 0.307 | 0.310 |
| P4-06 | 13 | +2.50 | -11.70 | -90.0 | 0.856 | 0.810 |

P4-07 by city: AUS -12.30 (214 ct), NY -18.95, MIA -12.35, DEN +11.96, CHI +4.76, PHIL +2.15, LAX +0.81.
P4-06's one fill was LAX T80 NO @0.90; LAX went above 80.

**Two days (Dec 9 + Dec 10).** P4-07: 762 ct, expected ~+2.3c/ct, realised ~-3.5c/ct, and its fair has a slightly worse Brier
than the price it traded at on both days. P4-02: 160 ct, realised ~+2.9c/ct. That is 14 city-days of outcomes (SE ~±15c/ct), so it is
not yet evidence, but the sign on P4-07 is now the same on both days. It feeds the W51 maker decision.

**Outage.** Kalshi moved the Dec 11 KXHIGH/KXLOWT closes to 23:59 LST on the day; every P4 bot infers the day from `close` and fails
closed, so all P4 bots are dark from the Dec 11 ladders on (makers: 0 orders since 15:19Z). The fix (m2) is written but blocked by the
admit lineage defect: `ops/requests/P4-close-convention-lineage.md`. Consequences for pre-registered tests: P4-06's W51 duty test
(Dec 10 15Z-Dec 14) and P4-04's CHI Dec 13 window test are VOID while the outage lasts (a dark bot measures our bug, not the market).
