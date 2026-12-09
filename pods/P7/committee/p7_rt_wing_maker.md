# Committee memo: p7_rt_wing_maker (EVENTS-004 settlement-window half, "RT settlement-week wing maker")

Gate: SHIP, hash f3a87be1e10f036d (matches), clock fast. Smoke, replay and churn: 0 fills, because those worlds have no KXRT ladders; warning "never traded". Live reads were made through the public Kalshi connector, 2026-12-09 01:41-01:43Z.

## Bull
- **One CDF, tightly scoped.**
  - Exact series KXRT, not the per-film KXRT* series (:173-174).
  - "Above N" strikes only (:81-88); the fund snapshots record KXRT strike type `greater`.
  - Interpolates strictly between two anchors of ≤5c spread, never extrapolating (:138-141).
  - Stays out when the anchors are not monotone (:131-133).
- **The wording split works on the live rules.**
  - ABOVE matches the live text "a Tomatometer score of above 82 on Dec 21, 2026 at 10:00 AM ET".
  - KXRT-AVE splits into {72, 77, 82, 87} ("on Dec 21") and 11 strikes worded "Monday after wide release" (:90-104).
  - A contradicting text fails closed.
- **No overlap.**
  - p7_deadline_ladder_maker uses the same horizon (:130-132) and quotes only at progress ≤0.5 (:72, :176-178). This bot quotes only at ≥0.5 (:153-159).
  - P8's p8_sweep_maker skips KXRT (:70, :136).
  - KXRT is maker-free ("quadratic").
- **It finds wings live.**
  - KXRT-ZER closes 12-14 15:00Z, is ≥0.59 through its life, and is in window now.
  - Its 45 strike is 0.60/0.66, between anchors 40 (0.76/0.78) and 50 (0.55/0.56). Fair 0.671, so it bids YES at 0.65.
- **A film nearly every week.** Last weeks:
  - ZER to Dec 14.
  - AVE and DUNE, Dec 14-21.
  - ANG, JUM and WER, Dec 21-28.
  - PEN, Dec 28-Jan 4.
  - ART, Jan 4-11.
- **Small.**
  - Positions plus resting buys stay ≤4% of equity (:169, :235).
  - Pulls on 500-lot prints or a 5c fair jump (:202-208), when a book side vanishes (:215-219), and 6 h before close (:222).

What would have to be true: wing takers cross wide spreads without information that the tight neighbours lack. How fast: about 6 films in 4 weeks.

## Bear
1. **Price is set by the model, not the book (:239-241).**
   - px = min(fair − 2c, ask − 1 tick). Both live wings have their fair outside their own spread:
     - ZER-45: 0.671 > 0.66 ask, so YES 0.65.
     - DUNE-82, 0.34/0.40: fair 0.321 < bid, so NO 0.65.
   - Each quote improves the book to one tick under the far side. Only someone who disagrees with the interpolation fills it.
2. **The interpolation is weakest in settlement week.**
   - With the score visible, P(score > N) is close to a step, so log-odds-linear across 5-10 points misprices.
   - The split widens the gaps. AVE-77 is anchored at 72 and 82, though 75 and 80 settle the same Monday (EVENTS-004 review, correction 2).
3. **The window holds the news.**
   - AVE and DUNE (released Dec 18) are quoted from Dec 14 15:00Z, through the embargo lift and the first review bursts.
   - Fades come a tick late (:202-208), while takers read the RT page live.
4. **A semi-circular kill test.** "≥1c better than the anchored fair 30 min later" uses the same interpolation.
5. **Wings are scarce.** KXRT-AVE has 15 strikes, all 1-3c wide, so no wings today. A tight week with no fills means idle retirement in 5 days.
6. **BDW** finds no significant slope in Entertainment.

Must-fix bugs:
- strategies/p7_events/p7_rt_wing_maker.py:239-241 — quote only when the interpolated fair lies inside the wing's own [yb, ya] (or cap the price at the wing's mid).
- Should fix, :142: skip interpolation over anchor gaps wider than one strike step.

Committee view: DO NOT SEAT — rework, not kill: as written, every live wing quote is priced through the wing's own market by an interpolation that is least reliable in the settlement week; after the :239-241 fix and a fresh SHIP, it is a reasonable $2,500 seat.
