# Committee memo: p2_tsa_ladder (MAKER-004, "TSA checkpoint ladder maker")

Gate: SHIP, hash 828353bb1df41809 (matches), clock fast. Smoke, replay and churn: 0 fills, because those worlds have no TSA series; warning "never traded". KXTSAD and KXTSAW are now in config universe.series_by_pod P2. Live reads were made through the public Kalshi connector, 2026-12-09 01:39Z.

## Bull
- **Maker-free and uncontested.**
  - The engine's series cache lists KXTSAD and KXTSAW as "quadratic" (no maker fee), and neither is in fees.maker_series.
  - fee[2] is re-checked every tick (:139).
  - No other bot names these series.
- **The release guard fits the source.**
  - TSA's Passenger Volumes page (a stored copy, retrieval date unknown) is updated "Monday through Friday by 9 a.m.": 14:00Z in EST, 13:00Z in EDT.
  - The 10:00-15:30Z blackout (:62, :102-103, :118) covers both with at least 1.5 h to spare.
  - Every quote is cancelled because no candidate survives the blackout (:195-200).
  - The rules agree. KXTSAD settles on "the first published number" (exp 14:30Z the next morning). KXTSAW expires "the first 9:00 AM following the release".
- **The cutoffs fit the live calendar.**
  - KXTSAD-26DEC08 was listed about 14:00Z Dec 8 and closes 12-09 11:59Z; stop_h 8 (:59) ends quoting at 03:59Z.
  - KXTSAW-26DEC13 closes 12-14 04:59Z, and quoting stops 36 h before.
- **It quotes live now.**
  - KXTSAD-26DEC08-T1900000 25/31 (vol24 244) gives 0.26/0.30, 12 a side.
  - KXTSAW-26DEC13-A2.25 39/41 (vol24 664) gives 0.39/0.41, 15 a side (:167-172).
  - Fee 0, so the edge to mid is 1-2c.
- **Guards.**
  - A monotone check (:145-147).
  - Fades on through or big prints (:92-100), and a pull after 3 fills (:86-91).
  - An exact worst case per market, per event and across all TSA ladders (:212-227).
  - Unwind first (:178-193).
- **Idle-proof.** Daily quotes rest from 15:30Z to 03:59Z, so they are live at the 00:00Z referee check.

What would have to be true: takers crossing 2-6c spreads are mostly not seasonal modellers. How fast: about 25-55 contracts a day, so 600 contracts in 2-4 weeks.

## Bear
1. **fair = mid: no model against modellers.** Daily counts track the same weekday last year. Anyone with that series picks off a quote that is often the whole touch (T1900000 shows 2 contracts a side).
2. **Holiday weeks.**
   - TSA warns that holiday-week "numbers ... may be slightly delayed", and Dec 25 and Jan 1 are Fridays.
   - A release after 15:30Z hits live weekly quotes. The daily ladder has already stopped.
3. **The jump guard barely fires (:108-117).**
   - It averages the mids of every two-sided rung, and most are pinned at 1-5c. KXTSAW-26DEC13 has at least 11 such rungs.
   - A 30c jump in A2.25 alone moves the mean at most ~2.7c, under the 4c jump.
4. **Tiny capacity.**
   - Today 1 rung per ladder sits in the 27-73c band.
   - At +1c, that is cents a day.
5. **The weekly strike is unverified.**
   - strike_k needs greater/greater_or_equal (:34-42).
   - KXTSAD is greater_or_equal in the fund snapshots, but no snapshot holds a KXTSAW market. The weekly ladder may be skipped silently.
6. **Overlap and mandate.**
   - P1's p1_fav_maker (economics, 75-87c, no TSA skip) bids the favourite rungs of the same subjects and shares the prints.
   - TSA is an Economics release.

Must-fix bugs: none blocking. Should fix: make the jump check per rung or volume-weighted (:113-117).

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — TSA's own schedule supports the release guard and the maker fee is zero, but this is a model-free market maker in thin books, facing seasonal modellers and holiday-delayed releases; judge it only on signed markout at settlement.
