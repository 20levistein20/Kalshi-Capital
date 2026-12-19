# Committee memo: p8_mx_overround_maker (STRUCTARB-001 maker side, ME overround NO maker)

Gate: SHIP, hash e2ab51f11f8a46c9 (matches), clock fast. Smoke 68/52/60 maker fills, P&L +23.12 / -50.55 / -88.05, fees $0. Replay: 0 fills. One-tick probe on the 03:13Z ledger snapshot: no quotes. Only KXBTC events carried the mx flag there, and they have more than 20 legs.

## Bull
It is the maker side of the overround. It rests NO bids below 1 − mid_i/Σmid (:143-147). That fair is conservative when legs are missing, because a smaller Σ raises each leg's fair.

Risk is bounded at the event level:
- The NO legs of one event hedge each other.
- The event's worst case, resting orders included, is capped with the engine's own worst_loss (:131-169).

Execution is sensible:
- Unchanged quotes are kept, so queue priority survives (:155-159).
- An event pauses for 30 min after a 5c mid jump or a 100-lot YES print (:116-125).
- `fair` is P(YES) on the NO bids (:170).
- It holds 14 days at most.

If every leg fills, the NO set locks in the overround.

What would have to be true: single-leg YES takers in mutually exclusive events are uninformed longshot buyers. Then 60 maker fills at +1c markout or better would come in 2-3 weeks.

## Bear
1. **It quotes into informed flow.** any_series=True (:38) lets in the KXNBAGAME/KXNHLGAME and KXHIGH/KXLOW series it also lists (:36). horizon_ok uses m.exp (:20-22), which is game end, or the morning after for weather, and there is no cutoff at game start or on the observation day. So NO bids rest on live games and on observation-day temperature buckets, where YES takers are informed. LONGSHOT-001 withdraws at local midnight for exactly this reason. The 5c-jump / 100-lot guard (:48-49) fires only after the first fill.
2. **Adverse selection in smoke.** It loses in 2 of 3 smoke worlds with zero fees.
3. **The real population is someone else's book.** Every leg must be two-sided (:108). Live FED (C25 and C26 have no bid) and KXGAMEAWARDS (5 legs with no bid) are skipped. What remains is games, weather and 2-leg events: P6's and P4's books, and the same mechanism as P1's bucket_tail_no, which rests NO on cheap mx legs at an overround-stripped fair (p1_bucket_tail_no.py:5-6).
4. **Proportional stripping misprices favourites.** It assigns overround to every leg in proportion. Under the favourite-longshot bias the overround sits in the longshots, so the favourite's NO looks cheaper than it is. With FED-like numbers: 0.93/1.02 gives a NO fair of 0.088 against a true value of about 0.07.
5. **It needs the mx flag.** In the 03:13Z snapshot most events lacked it.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after one small must-fix: stop quoting any leg within 30 h of its expected expiration (add `or (m.exp or m.close) - ctx.now < 108000` to the skip at :100), which keeps it out of live games and observation days; without that fix, DO NOT SEAT.
