# KXHORMUZMAX structure: partition locks, calibration, weekday view (P7, 2027-01-01)

Code `research/notes/code/p7_hormuzmax_structure.py`; output `research/notes/p7-hormuzmax-structure-2027-01-01.out.txt`
(md5 1efbefcdb8581b92ca46e2544fa88bf5, identical on two runs, one of them `python3 -I`). Paper only, panel readers with the default
hold-out (nothing before 2026-08-22 was read), frames cut at 2027-01-01 06:00Z so a re-run prints the same bytes. Tried cells: **57**
(24 lock cells, 6 Q3 snapshots, 6 weekday averages, 9 weekly-vs-MAX horizon readings, 12 WEEKLY/PEAK bound cells). Every number below is in the .out.txt.

**Verdict: NO LEAD on the partition or on the weekly/peak bounds; CANNOT TELL on any weekday view.** Nothing to seat, nothing for the board.

## 1. Settlement rule (and a correction to the brief)
- `data/meta/rules.json` holds rules_primary for 14 MAX rungs (26DEC27 and 27JAN03; **none for 26DEC20**), e.g. "If Dec 27, 2026 is the date with the highest
  number of transit calls through the Strait of Hormuz as reported by the IMF PortWatch in the listed week, then the market resolves to Yes." It says nothing about ties.
- The tie rule is in **rules_secondary**, which rules.json does not keep. I read it from the Kalshi public `get_market` tool (KXHORMUZMAX-27JAN03-JAN03, 2027-01-01):
  "Daily counts will be evaluated from Dec 28, 2026 to Jan 3, 2027. If multiple days tie for the highest number of transit calls, the market for each tied day will resolve to 1/N, where N is the number of tied days."
  So ties give **several fractional YES** (1/N each), never none; seven YES pay exactly 1 and seven NO exactly 6 in every case. I checked one rung of one event only; the 26DEC20 and 26DEC27 rungs' secondary text is not on file, so that they share it is an assumption.
- **The week is Monday to Sunday, not Sun-Sat** (titles "12/14 - 12/20", "12/21 - 12/27", "12/28 - 1/3"; the script prints the weekdays). Close is the Tuesday 15:00Z after the week.
- Both settled weeks paid exactly one YES (payout 1.0, no fraction seen). No tie has been observed, so the 1/N branch is untested on the ledger (n=2).

## 2. Partition sums and locks (every frame, 30-min cadence; 124 / 420 / 256 frames hold a rung, 123 / 232 / 144 have all 7 YES asks)
Fee: `engine/fees.py` (ceil-to-cent of 0.07*qty*p*(1-p) per leg). Four variants (raw, 100-lot, lot of the tightest leg, 1 contract rounded up per leg). **Size = the smallest displayed leg of the seven.**
- Medians: sum of YES asks 1.12 / 1.059 / 1.07, sum of YES bids 1.005 / 0.9525 / 0.985 (26DEC20 / 26DEC27 / 27JAN03). Recorded NO ask equals 1 - YES bid on 3462 of 3462 rung-quotes.
- **28 of 3,924 frame-tests show a fee-inclusive lock, all from the unrounded fee, all dust.** They are 2 frames (26DEC27, 12-25 22:51Z and 12-26 00:23Z) and 12 (27JAN03, 12-29 09:29Z..15:06Z) of YES x7, e.g. prices .070 .074 .160 .160 .160 .160 .150 (sum 0.934 + fees 0.0559 = 0.9899 < 1), where one leg (Tue 0.074) displays **0.01 contracts**, worth $0.0001 at the edge of 1.0c. With any per-leg cent rounding (lot of the smallest leg, or 1 contract) **0 frames lock**. NO x7: 0 locks in every variant.
- Tightest executable miss (smallest leg >= 1 contract, raw fee): YES x7 cost **1.0048 at 9 contracts** (27JAN03, 12-29 04:19Z; 1.0432 at 1 contract for 26DEC27; 1.1159 for 26DEC20); with smallest leg >= 10: 1.0069 (629 contracts, 27JAN03), 1.0602 (16), 1.1252. NO x7 (payout 6): 6.0062 at 196.97 contracts (26DEC20, 12-21 06:57Z), 6.0132 at 103 (26DEC27, 12-28 15:29Z), 6.0103 at 1.00 (27JAN03, 12-31 00:56Z), 6.0238 at 570 for smallest leg >= 10. So the best real-size shortfall is 0.6c a set (NO x7, 26DEC20): fee-free locks exist (sum of bids above 1 in 53 of 106 frames of 26DEC20, 26 of 232, 53 of 144), the fee (about 3-5c for seven legs) eats them.
- Late frames are one-sided: the last recorded frame of each settled event (0.3 h and 0.4 h before close) has no bid on the losers and no ask on the winner (winner last trade .99/.998), so no mid exists there.

## 3. Settled events vs the result (n = 2 events)
Winners: **26DEC20 Thursday Dec 17**, **26DEC27 Friday Dec 25**. Normalised mids (mid / sum of mids, sums 1.006-1.08) of the winner; the 1/7 uniform baseline: Brier 0.1224 per rung, -ln p 1.946.

| event | last 2-sided frame | ~24 h out | ~6 h out |
|---|---|---|---|
| 26DEC20 winner mid / norm. / Brier (norm.) | .555 / .519 / .047 (9.5 h out) | .490 / .454 / .062 | same frame as last (9.5 h out, 3.5 h off target) |
| 26DEC27 winner mid / norm. / Brier (norm.) | .685 / .646 / .025 (1.4 h out) | .745 / .720 / .015 | .670 / .666 / .021 |

The winner was the market's first favourite at every snapshot (rank 1 of 7, six of six). Pooled raw mids: 9 rungs at mid <0.10 (mean 0.026): 0 wins; 2 rungs at 0.10-0.25 (mean 0.175): 0 wins; 3 rungs at 0.25+ (mean 0.515): 2 wins. **That is two independent outcomes; it is a description, not calibration evidence.** The result became public before the close: the winner's last trade reached 0.90 at 12-22 14:42Z and 12-29 14:05Z (0.3 h and 0.9 h before close, about 1-1.5 h before settle), so frames from then on are resolved, not forecasts. What the market knew at 24 h out (the day after the week ended, before the result showed in prices) is unknown to this repo.

## 4. Weekday view and the weekly ladder
- Time-average normalised mid, all frames: 26DEC20 favoured **Thu** (0.463) then Mon (0.316); 26DEC27 **Fri** (0.483) then Sun (0.209); live 27JAN03 **Fri Jan 1 (0.228)**, Thu 0.194, Sat/Sun 0.171 (latest frame: Thu Dec 31 0.255, Fri 0.218). Pooled over 3 events the mid-week days (Thu 0.234, Fri 0.245) lead, Tue/Wed sit near 0.06, but that is 3 weeks, one of them Christmas Friday; the winner was favoured only after day-end prints or trades moved it (26DEC27 timeline: Fri 0.22 at Thursday's end, 0.46 at Friday's end), so the market mostly tracks news of the week, not a weekday habit.
- Weekly-ladder implied total (own implied-mean code, same method as `p7_hormuz_weekly_implied.py`): 26DEC20 25.98 at 24 h (print 26), 26DEC27 17.76 at 24 h (print 17), live 27JAN03 14.51. That is 3.7, 2.5 and 2.1 calls a day.
- Consistency check that needs no invented data: the prints give total N and highest day M (PEAK): 26DEC20 N=26, M=7; 26DEC27 N=17, M=4. With the MAX winner unique, N <= 7M-6 holds (26 <= 43, 17 <= 22) and the other six days sum to 19 and 13. Under a weekday-blind model (7 iid Poisson days of mean N/7, a **model**, not data) P(unique max) would be 0.74 and 0.69, so two unique maxima are unremarkable, and ties should be common (26-33%) in such low-count weeks: the 1/N branch matters and has not yet been seen.
- **What is missing:** the seven daily counts of each week (PortWatch daily series; not a feed here, licence forbids bulk automated fetch, so I did not fetch it). The WEEKLY and PEAK ladders are invariant to permuting the days, so they cannot confirm or refute a weekday favourite. The MAX ladder's concentration (effective days 1/sum q^2 = 3.1 to 2.7 for 26DEC20, 6.1 falling to 1.8 for 26DEC27, 5.5 live) moves with news through the week.

## 5. Relative-value link
- **Partition arbitrage: no lead** (Q2).
- **WEEKLY vs PEAK payoff bounds** (W>K implies M > ceil((K+1)/7)-1; M>k implies W>k; 9,655 rung-pair quotes): 0 locks. Cheapest: 1.012 raw (W>14 / P>2, 26DEC20, 12-20 00:06Z, 8,631 displayed) and 1.0982, 1.0653 for the other weeks; the M>k-implies-W>k family never below 1.139. Consistent with the earlier P5 barrier-bounds null.
- **MAX rung vs what the weekly/peak ladders imply: cannot tell.** No payoff identity connects one weekday's rung to them (they are day-symmetric). The only link is the iid-Poisson model, and whether a MAX tilt is right needs daily counts we do not have. Any rung edge test needs weeks: at p=1/7 (sd 0.35 a contract) and the fund bar t 3.02 with 80% power, a net edge of 10c needs about **182 weeks**, 5c about **730**, 2c about **4,561**. We have 2 settled weeks (1 more closes 2027-01-05), so the test cannot be run for years; no backfill exists (the filed history has no MAX events: `history_markets` holds 0 KXHORMUZMAX).

## Caveats
- n = 2 settled events (one live); the 1/N tie branch is untested; only one rung's rules_secondary was read (from the connector, not the repo).
- 26DEC20 frames start 63 h before close (recording began 12-19), so no 120 h/72 h reading exists for it; 26DEC20 ~6 h out reuses the 9.5 h frame.
- Sizes are displayed at the frame instant; 30-minute frames, a two-minute book not used (no `fine=True`), so a short-lived lock between frames cannot be excluded.
- Some JAN03 early frames show placeholder-looking quotes (0.15/0.16 at sizes of 10k+ on four rungs); their mids are not information.
- The PEAK ladder's implied mean runs above the iid-Poisson max at every reading (e.g. 7.30 vs 6.57; print 7 and 4) but the ladder's wings are cut (lowest rung P taken as 1, nothing above the highest rung); treat as descriptive.
- Mid-based Brier uses one frame per horizon; the mid is undefined once books go one-sided.
