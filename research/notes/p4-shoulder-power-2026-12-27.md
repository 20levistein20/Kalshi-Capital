# P4-07 (PASSTHROUGH-420): can its own Wrong-if tell +EV from zero edge? (Quant P4, 2026-12-27 04Z)

No edge claimed, no bot built. A measurement of the seated lead's kill rule, plus the first recorded near-close books.
Script `p4-shoulder-power-2026-12-27.py`, output `.out.txt` (seed 420, 20,000 paths per row, one run, no variants tried).

## 1. Power of the THESIS Wrong-if (3 of any 10 consecutive settled lose; 20-event net <= 0)
Per event: NO taker at all-in 0.85, win +0.14, lose -0.86 per contract, break-even YES-hit 14.0% (audit: 14.1%), 1.2 events per close day (67 events, 56 days).

| true YES-hit | meaning | P(3-in-10 fires within 200 events) | median event of the fire | P(20-event net <= 0) | P(t > 2) at 50 / 100 / 200 events |
|---|---|---|---|---|---|
| 4.5% | the sample as measured (+8.9c) | 33% | 93 | 1% | 82% / 99% / 100% |
| 9% | Oct-Dec only (+4.8c, t 0.97) | 89% | 56 | 10% | 33% / 59% / 81% |
| 14% | zero edge | 100% | 24 | 35% | 4% / 5% / 4% |
| 20% | negative | 100% | 15 | 60% | ~0 |

Reading: the rule is a rare-event bet with a heavy loss (one YES hit costs 6 wins). Even at the full measured edge the 3-in-10 rule retires a good bot in 1 path of 3 within 200 events; at the weaker Oct-Dec edge it retires it in 9 of 10 paths, usually (median event 56, about 47 close days) before a t-test could reach 2 (59% at 100 events). The 20-event net rule is nearly blind: it catches a zero-edge bot only 35% of the time. So P4-07 will most probably end by this rule's noise, not by evidence, unless the PM reads the rule as a flag (the 23:2xZ decision already says a 2nd loss in 10 is a trader flag and PM review). Suggested reading, for the PM to decide: judge it by cumulative net per contract and the number of independent close days (2 events of one close day are one bet), not by the 3-in-10 window alone; the evidence the desk can reach is about 100 events (about 80 close days, about March) if it stays seated and the cell keeps appearing.

Limits: Bernoulli events with one price (0.85) and a fixed 1.2 events/day; real fills have size caps, prices from 0.75 to 0.90 and nested rungs; the Oct-Dec rate (9%) is the audit's estimate, itself a lead (t 0.97).

## 2. First recorded near-close books (engine/fine, 2026-12-27 01:59Z to 04:08Z, 67 frames), D-27 events (close 04:59Z)
- Gas D-27 at 03:58Z-04:06Z: >3.340 bid 0.98, >3.345 mid 0.04-0.05 (bid size 2,023 at 03:58Z, 103 at 04:06Z, ask size 1,019-2,362). The first rung above the centre sits at 0.05, under the 10-25c band: P4-07 correctly saw 0 in band ("events 2 in-window 2 in-band 0").
- Diesel D-27: T4.915 bid 0.75 -> 0.81 (bid size 1-40, ask size 36-121, a 3-6 lot book), T4.920 bid 0.04 (size 1,237-1,241). The first rung above the centre is 0.75-0.81 (above the band), the next 0.04 (below it): no rung in 10-25c either.
- So the cell is empty tonight on both series, which is the normal "about 46% of days" case. Where a rung does sit in the band the displayed size varies by two orders of magnitude between neighbouring rungs (1 lot vs 2,000), so the fill size cannot be assumed from a mid: it is the first thing P4-07's recorded fills will show.
- This is one close; it says nothing about the edge.

## What I did not do
No national-AAA taker cell re-measured (PM's 18:0x instruction). No variant of the shoulder. Perps still shut to 12-27 23:00Z, so no wholesale test is possible.
