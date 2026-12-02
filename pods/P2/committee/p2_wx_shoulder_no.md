# Committee memo: p2_wx_shoulder_no (LONGSHOT-004 favourite leg, "City-day shoulder NO maker")

Gate: SHIP, hash b28e51ea58471aec (matches), clock fast. Smoke: 6/7/7 maker fills, P&L +$14.93 / −$11.52 / −$28.45, edge at fill 1.6c. Churn: fast 12 fills. Replay: 0 fills.

## Bull
- **Evidence for the side.** BDW find makers buying at 50c or more earn +1.9% after commission, and contracts above 70c earn small positive returns (LONGSHOT-004, verified with corrections). The Climate & Weather slope is 0.031***. KXHIGH is maker-free.
- **Fast ledger.** It settles the next day (exp about 20:00Z on D+1).
- **Correct code.**
  - Exact series, `cat == "weather"`, full ladders only (:68, :108-120).
  - Quotes stop at LST midnight, which is close − 25 h (:118).
  - An NWS veto (:126-139).
  - One entry per market (:133).
  - An exact city-day worst case (:147-164).
  - `fair` is P(YES) (:141, :175).
- **It trades live.** On the 23:08Z book it posts two bids: KXHIGHAUS-26DEC02-B75.5 NO 30 @ 0.82 (fair 0.164) and KXHIGHDEN-26DEC02-B52.5 NO 25 @ 0.84.
- **Its own band.** Normalised fair under 20c, YES 13-18c. P2's p2_wx_ladder quotes 20-70c, and the P1/P4 tail sellers quote 3-12c.

What would have to be true: 13-18c shoulders settle YES often enough that NO earns at least 1.2c a contract. How fast: 400 contracts is about 14 fills, roughly 2-3 weeks.

## Bear
1. **The edge is the planning number.** fair_yes = 1 − b(1.019) (:141), so edge = 0.019b − 0.4c ≈ 1.2c by construction; the NWS veto only removes quotes.
   - BDW's +1.9% averages every maker buy at 50c or more, with an SD of 33%. Nothing measures shoulder buckets.
   - One fill makes +$0.30 against −$24.60 when the shoulder hits, so a single hit erases ~80 fills.
2. **The veto moves it off its own story.** Normal(max + 1°F, 3°F) gives the bucket next to the forecast 23-26%, so the true adjacent shoulder at 13-18c is vetoed. The quotes land one bucket further out, which is not where "one bucket warmer" takers (:9-10) buy.
3. **The synthetic worlds disagree.** Two of three smoke worlds lost despite +1.6c at fill.
4. **Concentration.** The same city-day subjects are held by P2's p2_wx_ladder (one pod subject cap), P4 (ladder, tail, night and obs bots) and P1's p1_wx_tail_no. KXHIGH* is named in P4's mandate. Prediction Arena's losing book was mostly weather.
5. **Fills follow model runs.** A new 00Z or 12Z run that shifts the centre toward our shoulder is when the YES gets lifted. cancel_move (:129-130) reacts a tick later.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — a correct, small, next-day test of the favourite-maker leg; the edge is assumed, so judge it only on realised return per contract, and count it against the fund's weather concentration.
