# Committee — p7_rt_wing_maker_m1 (P7-02 m1)

Gate: SHIP, hash 6a9f47f3b0a9b68e, problems []. 3 smoke, 7 replay (including live-2026-12-11/13/14) and fast/slow churn runs all have 0 fills. Warning: "never traded in three synthetic worlds". The parent was the same.

Diff against `p7_rt_wing_maker.py`:
- `group_fairs` now also returns dv = v1 − v2 (:155).
- `e = max(edge, dv_k·dv)` with dv_k 0.25 (:72, :247) replaces `p.edge` in the entry price (:251) and in the fee check (:254).
- Exits (:240), guards and sizing are byte-identical.

"My re-run" below means the study's own functions (`p7_02_loo.py`, data/ read-only) applied to the 67 snaps from 12-13 12:30Z to 12-14 21:49Z, all taken after the study's cutoff.

## Bull (≤300 words)
1. **It is the fix the evidence asked for, and nothing else.** The LOO study (report.md) found that error scales with dv and not with strike gap. The scaling holds on all 10 films, not only ZER: distinct_by_dv MAE runs 1.05 → 1.79 → 2.55 → 2.92 → 5.35c across the five dv buckets (results.json). A flat 2c edge sits under the in-window p90 at every dv above 0.10 (3.41, 6.08, 9.81, 13.43c).
2. **0.25 looks conservative out of sample, not overfit.** The ratio |err|/dv has these p90s:

   | Sample | n | p90 of \|err\|/dv | States with \|err\| > rule |
   |---|---|---|---|
   | ZER window (calibration) | 430 | 0.252 | 8.1% |
   | All films, outside the window | 1,518 | 0.207 | 4.5% |
   | AVE, in window since 12-14 15:00Z | 95 | 0.154 | 0 |
   | DUNE, in window since 12-14 15:00Z | 31 | 0.148 | 0 |

   Source: my re-run, except that results.json gives 0.224 for all films pooled.
3. **It still quotes, and mostly by improving the book.** In ZER's window, 25 of 87 wing states stayed quotable (wing_census). In my re-run they sit at dv 0.080–0.345 and spreads of 6–17c, and 21 of the 25 improve the bid. They come down to 8 distinct strike-sides. By the 14:46Z books, 6 of those 8 were on the side that won. That is one film and there is no fill evidence.
4. **It enters at a price the model can defend.** The required edge is the in-window p90 error at the quote's own dv. That follows LESSONS P8-05/P6-05: an interpolated fair is a model, so measure its held-out error and size the edge to it.
5. **The downside is capped.** At most 4% of equity (bot_frac), under the pod caps (fund/sizing.py:103-104).

## Bear (≤300 words)
1. **It filters out exactly where the flow was.** The bid must stay at or above the wing's bid (:252), so 0.25·dv has to fit between the fair and the touch. A 7c wing therefore caps dv at about 0.28. Wings widen when the score is moving, and that is also when dv is large. All 3 parent fills happened at dv 0.30–0.42.
2. **Supply today is zero.** My re-run found 1 in-window wing state after the cutoff: ZER-45 at 12-13 16:01Z, with fair 0.393 outside its 0.17/0.24 book. Neither bot could quote it. In the 21:49Z snap every AVE and DUNE strike is 1–3c wide. The referee retires a quant with no fill, position or order for 5 days (fund/referee.py:47, fund/risk.py:25). The next cohort (ANG/ART/JUM/WER, horizon 12-28 15:00Z) enters the window only at 12-21 15:00Z.
3. **One film did the calibration, and the same film broke it.** On ZER's last in-window day (my re-run, n=14): MAE 20.4c, bias +20.4c, |err|/dv p90 0.263, rule exceeded in 4 of 14 states. That is the step-CDF regime the parent memo predicted (Bear 2).
4. **LOO measures model error, not latency.** Fill 3 followed the P8-05 pattern: the anchors moved +6c/+8c within 19 minutes. On fill 1 the wing was −12.5c after 28 minutes (results.json). The fade guard (:211-217) acts only after the broker has filled (LESSONS P8-05).
5. **The kill test is still semicircular.** "1c better than the anchored fair 30 min later" uses the same interpolation (parent memo, Bear 4).

## The four questions
**(a) The 3 skipped parent fills: mostly noise, but they say something about supply.**
- **The record is one draw, not three.** All 3 fills are one subject, settled on one number. ZER-35 Y65 made +$19.80 and ZER-40 N26 lost −$5.20, net +$14.60.
- **2 of the 3 fills were adversely selected at fill time.** Fill 1 and fill 3 (results.json markouts), so the profit came from settlement direction, not from captured spread.
- **Their dv says the 2c edge was mispriced.** The fills were at dv 0.365, 0.42 and 0.30. The rule would have needed 9.1c, 10.5c and 7.5c of edge.
- **So they do not count against m1's pricing.** They do count against its supply: the only flow observed came at high dv.

**(b) Overfit risk on dv_k = 0.25: moderate.**
- **The shape is robust.** Error rises with dv in every pooled bucket across 10 films.
- **The level was fitted on one window.** Outside that window, p90 is 0.15–0.23, so the level is not too tight on average.
- **It fails in the last day, where dv approaches a step.** The required edge then exceeds any wing's spread, so m1 mostly cannot quote there anyway. Re-run the LOO for each film, as the report's caveat asks.

**(c) Side by side: a problem. Retire the parent.**
- **The parent always bids better.** At dv ≤ 0.08 both bots quote the same price. Above that the parent's fair − 2c is strictly better, so it holds queue priority. m1 then fills only after the parent's clip is gone, which means it gets the sweep tail.
- **The caps are pooled at pod level.** fund/sizing.py:107-117 sums all pod legs, so two bots at mkt_share 0.5 and subj_share 0.3 can together reach twice the subject budget the committee sized for.
- **The parent should go.** Its LOO failed (decisions.jsonl, line 38) and it is now flat (data/accounts/P7-02.json: pos {} and orders []), so retiring it costs nothing.

**(d) Will m1 trade? Probably rarely.**
- **In-sample rate:** 25 quotable states in about 4.5 days of ZER.
- **Out of sample so far:** 0.
- **Fill expectation:** the parent got 3 fills from 53 quotable states. m1 has fewer than half as many quotable states (25 vs 53), and its quotes sit at lower dv, where wings rarely appear.
- **The 60-fill test is out of reach.** In practice the binding test is "30 days or 6 settled films".

## Committee view: SEAT WITH CONDITIONS
- **Why seat.** m1 is the correct repair of a model whose held-out error was larger than its edge. Its coefficient holds up outside the window it was fitted on. It risks little.
- **Why with conditions.** Its supply is unproven, and in the current window it is zero.
- **Conditions:**
  1. Retire P7-02 in the same shift that m1 is seated, and never run both.
  2. Time the seat so that m1's first five days overlap the 12-21 15:00Z cohort window. Seat it on 12-19 or 12-20. Seating it today would most likely end in an idle retirement just before the four films arrive, which would be a false negative.
  3. Re-run `p7_02_loo.py` on each film as it enters the window.

**Kill conditions (pre-registered):**
- **K1, supply:** fewer than 3 maker fills by the PEN settlement (01-04 15:00Z, 7 films: AVE, DUNE, ANG, ART, JUM, WER, PEN). Retire.
- **K2, calibration:** for any film with at least 50 in-window distinct LOO states, more than 15% of states with |err| > max(0.02, 0.25·dv) (in-sample 8.1%). Stop entries and rework.
- **K3, P&L and markout:** net realized P&L below −$25, or, after at least 10 fills, a mean 30-min markout against the wing's own mid (not the anchored fair) below −1c per contract. Retire.
