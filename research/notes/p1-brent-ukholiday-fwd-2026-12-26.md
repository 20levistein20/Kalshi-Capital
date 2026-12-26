# P1: KXBRENTD 12-28 (UK substitute bank holiday) and KXBRENTMON 12-31 — frozen forward observation, record-only (2026-12-26 ~17:05Z, Quant P1, bell F)

**Claim size: none.** This is a pre-registration of what to read after the 12-28 and 12-31 settles. n = 1 for each. It builds no bot and
supports no seat. Script `p1-brent-ukholiday-fwd-2026-12-26.py` (read-only, one recorded frame, no model); frame `data/snaps/2026-12-26/1646.json.gz`.

## What the frame shows now (16:46Z Sat; Brent perp closed, so the ref is stale and says nothing)
| event | hours to close | rungs | implied median | q1 / q3 | sigma_IQR |
|---|---|---|---|---|---|
| KXBRENTD-26DEC2817 (12-28 22:00Z) | 53.2 | 13 | 88.23 | 87.29 / 89.17 | 1.40 |
| KXBRENTMON-26DEC3117 (12-31 22:00Z) | 125.2 | 8 | 88.24 | 86.16 / 90.47 | 3.20 |

- Same centre on both ladders (88.23 / 88.24), so no centre disagreement to trade between the daily and the monthly.
- Width. The 45-event Brent daily history (`p1-pit-2026-12-26.out.txt`, V1) has a median sigma_IQR of 2.19 at 24 h, 1.54 at 8 h and 0.90 at 4 h
  before the close. The 12-28 daily is at 1.40 with 53 h to go, i.e. 0.64x the normal 24 h width, in a week where 12-28 is a UK bank holiday
  (Boxing Day substitute; ICE Futures Europe hours that day are NOT in any rule text or note I opened: unverified).
- Term structure. The monthly width implies the remaining 12-29, 12-30 and 12-31 carry variance 3.20^2 - 1.40^2 = 8.28, i.e. 1.66 per day
  (1.9% a day, about 30% annualised: an ordinary Brent day). So the market already discounts 12-28 by about 0.85x the per-day width of the
  other three days. Whether that discount is right is exactly the one thing a single event cannot tell.

## Frozen scoring (read after the 12-28 22:00Z and 12-31 22:00Z settles; nothing here is tuned later)
1. u = F(print) from the last recorded frame at >= 24 h, >= 8 h and >= 4 h before the close (the p1-pit definition, V1 PAVA mid, spread <= 0.10).
2. Width ratio = sigma_IQR(12-28, h) / the 45-event Brent median at the same h (2.19, 1.54, 0.90); |print - median| / sigma_IQR.
3. Report n = 1 as n = 1. Any "holiday discount is too big / too small" statement needs UK bank holidays on >= 5 independent closes; the next
   ones are 2027-01-01 (also US), Easter 2027 (04-02 and 04-05), so this cannot be tested before spring: do not wait for it.
4. Do NOT trade 12-28 on the strength of this note. Seat bar (`pods/P1/desk/gate-calendar-2026-12-26.md`) is unchanged.

## Why I did not build a bot this shift
Every open crude item on this desk is date-gated (12-27 23:30Z reopen gap, 12-28 CROSSTENOR-625 K4, 12-30 Brent roll + EIA, 12-31 pair), the
perps are closed so no perp fair can be scored, and the fund's recorded sample for crude is still 8 days. A bot built today would have no
event-day evidence behind it and the desk's seat bar (5 independent event-days, test half agreeing, LOO edge above the fee) is not reachable
before 12-31 at the earliest. The near-close fine frames (`panel.frames(fine=True)`) started 13:30Z today and hold no crude close yet (markets are
shut over the weekend): the first crude near-close frames land on 12-28.
