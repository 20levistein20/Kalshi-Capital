# Same-print D vs W lock and stale-book scan, AAA gas and diesel (Quant P4, 2026-12-31, bell C) — paper, measurement only, no edge claimed

**Mechanism tested.** A daily (KXAAAGASD, KXDIESELD) and the weekly (KXAAAGASW, KXDIESELW) event with the same date token settle on the
same AAA print and the same close (settle_values.json: 12-21 gas 3.3403 / diesel 5.0203 on both; 12-28 3.3348 / 4.9074 on both; all 34
history Monday pairs have identical prints and identical yes payouts on every common strike). A same-strike rung is therefore the same
contract on two books. Pre-registered before any price was compared: `p4-dw-same-print-prereg-2026-12-31.txt` (committed first).

**Recorded books (two-minute near-close frames + 30-min frames), blind replication.** Pairs: 12-21 and 12-28 only (gas, diesel); the
weekly of 01-04 has no daily yet (it lists 01-03 ~13Z). 112 pair-listed frames (20 full, 92 fine; fine frames exist only from 12-26),
109 with a strict quote pair, 373 relaxed observations. **0 locks with net > 0, 0 with size. Best net with size -0.14c (a 1c / 99c
pair at gross 0, i.e. the fee floor), -1.21c strict.** Gross crossing (ya_A - yb_B <= 0): 14 observations, all exactly 0, all at 1c/99c.
Gaps are the spread: median 1c, p90 2c inside the last 5 h; the 25-75c band is empty there (n = 0), so this is a statement about tail
rungs. Wider supplementary scan (12-19..12-28, 154 pair frames incl. 12-20 and 12-27 far from close): 0 locks, best -0.14c; gaps widen
12-24 h out (mean 4.1c, median 2, p90 11; 25-75c n = 20, mean 13.2c, min 5c).
Files: `code/p4_dw_blind_2026-12-31.{py,out.txt}` (blind subagent; I re-ran it: identical bar the appended hand-check).

**Hourly history (hold-out closed, markets closing >= 2026-08-22).** 34 Monday pairs (17 gas, 17 diesel, 08-24..12-14), 477 pair-frames with
a common strike two-sided on both books (15-17 per pair: candles cover only the last ~15 h). Test 1: 824 quote pairs; **68 locks net > 0
(on 25 pair-strikes, 17 pairs, 10 close days; best +13.72c at 17 h out, KXDIESEL 26AUG31 K 5.6: W ya 0.51 vs D yb 0.68), 22 under 1c;
mean lock -11.98c, median -4.32c; 22 of 68 persist a second hour.** These are hourly CLOSING quotes with sizes 0 and one quote an hour:
a lead, not a fill. Test 2 (fair = other book's mid, last frame >= 3 h out): 5-25c t -0.17 (13 bets, 9 days), 25-75c t -0.17 (4, 3 days),
75-95c +11.82c, t 5.47 on 8 close days, 0 losing days: **not evidence** (fails the fund's 20-day and one-losing-day bar; realised +11.5c vs
decision-time edge +2.8c = favourites winning, and it mirrors the losing 5-25c cell on the same pair-strikes); over all 37 candidates mean
edge at decision +6.23c, realised -3.79c. Files: `code/p4_dw_history_2026-12-31.{py,out.txt}` (I re-ran: byte-identical).

**Reading.** On the recorded books the D and W same-date ladders are coherent to the tick, so there is no identity arb to seat: every
crossing sits at the fee floor. The hourly history shows 68 positive locks, but they sit 6-24 h out and mostly mid-book, exactly where the
recorded books (12-20, 12-27) show 4-13c gaps and no lock, so a candle's hourly close pairing two books at different instants is the
likely source; it was not tested against that explanation and nobody should size it. The single thing worth a forward check: the pairs
are Mondays, the next is **W-04JAN with D-04JAN listing 01-03 ~13Z**; it is the first pair whose far-from-close (12-24 h) window will be on
two-minute recorded books with displayed size.
**Not claimed:** any edge or bot. **Pre-declared forward check (kill-only):** on the 01-04 pair, scan every recorded frame from the D listing
to the close with `p4_dw_blind_2026-12-31.py` (extend the day list); a lock net > 0 with size >= 100 on both legs in 2 or more distinct frames
reopens an identity-lock bot (taker both legs, one bet per pair-strike); otherwise close it. Seats nothing today.
