---
id: CROSSTENOR-622
title: Brent tenor term structure of the ladder-minus-perp gap and the calendar-known roll collapse (D vs W vs month-end on one fixed contract; month-end strip + short perp to 12-31) - the roll slope replicates out of sample (+0.068 $/day), D and W gaps are equal to 7 bp, but the month-end strip supports 1-2 bbl and the best package is +6.2 bp; REJECTED on capacity, with a dated roll check
family: crosstenor
desk: P1
mandate: P1
author: "Head of Research subagent (crosstenor energy, bell A, 2026-12-24)"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
OVERREACT-812 (Claim R) says the Brent perp tracks a constant one-month index that rolls continuously while every Brent ladder (D, W, MON) sits on ONE fixed contract, so (a) at one instant the gap `ladder centre - perp ref` must be the same for every tenor (flat term structure), and (b) it collapses on a known calendar (+0.074 $/day, to about 0 on 12-30). CROSSTENOR-621 rejected the strip-plus-perp identity assuming the gap persists to expiry ("about 0"); if (b) holds, the MONTH-END package (long strip, short perp, hold to 12-31) instead earns `-gap_0 + roll_T`, a calendar-known number, hedged against the oil price. Three falsifiable pieces, pre-declared in the script docstring before the first run: H1 flat term structure (|median MON-D| < 15 bp on at least 3 UTC days); H2 package net > 0 bp after fees at depth >= 50 bbl-equivalents on at least 3 UTC-day clusters, at roll_T in {0, +0.069 $}; H3 the engine's funding replay on a held short costs < 10 bp.
**Result: H1 fails for the month-end (holds for the weekly), H2 fails on capacity (1-2 bbl) not on edge sign, H3 fails (-7.2 bp/day on open-flag instants) and exposes a closed-book funding artifact. The roll slope itself replicates out of sample. No trade; the only live piece is a dated roll check on 12-30.**

## Mechanism (why the edge would exist and who is on the other side)
Candidate counterparty: perp longs who hold a decaying constant-maturity index (backwardation) while a premium-based funding rule does not charge for it, and a month-end quoter whose strip is centred on the fixed contract. Observed instead: the D and W ladders are the same number to within 1.9-7.2 bp (daily medians of W-D: +4.3, +1.9, -2.5, +3.1, +7.2 bp, 12-20..12-24), i.e. one quoter and one index, so there is nobody to pick off between D and W. The month-end book is centred 62, 25, 58 bp above the daily on 12-21, 12-22, 12-23 (the CROSSTENOR-610 "premium") but only -2.7 bp on 12-24 and -5.8 bp (median, n=31) on every frame after 12-23 18:00Z; the lag-behind-the-perp explanation I tried is weak (R2 0.12 / 0.04 / 0.14 at 6 / 12 / 24 h, slope changes sign), so I cannot say why it was there or why it left. The strip leg is where the counterparty would have to be, and it is not there: the thinnest ask leg of a 7-11 rung month-end strip supports 1-2 barrel-equivalents (about $90-180 of perp notional). Nobody on the other side has size (LESSONS: "name the stale side and check it has size").

## Markets and data
- Series: KXBRENTD, KXBRENTW (12-24 22:00Z), KXBRENTMON (12-31) greater-type rungs vs perp `P:KXBRENTFUTURE` (`ref`/`cs`, level in $/bbl). 212 frames of `data/snaps` (12-19 23:36Z to 12-24 11:39Z); fitted event-frames: D 259, W 203, MON 212 (probit fit of mids with 3-97% prices, at least 3 rungs). All `fee = ["k", 1.0, 0]`.
- Funding: `engine/perps.py` `funding_rate`/`funding_instants` imported read-only, config `config/fund.json` perps section (deadband 0.0001, cap 0.02, instants 00/08/16 ET = 05/13/21Z), applied to the last frame at or before each instant.
- Script / output: `research/notes/crosstenor_622_roll_tenor_gap.py` / `.out.txt` (`python3 -I` from the repo root; md5 of two runs identical, 49d4cb24...).
- Clock: slow (30 min).
- Not available to me: ICE Brent F1/F2/F3 settlements (no official page opened), so roll_T = +0.069 is OVERREACT-812's stored-copy hand value (Mar 87.80 minus Apr 85.73 over 30 days), unverified; I run the package at roll_T = 0, +0.069, +0.15.

## Expected edge net of fees and spread, and capacity
Package per barrel (621 arithmetic, linear taker fee = best case): `perp_bid*(1-0.0012) - (K_1 + sum w_k*ask_k) - sum w_k*0.07*ask_k*(1-ask_k) - 0.0012*S + roll_T`, w_k = (K_{k+1}-K_{k-1})/2 contracts per barrel; the real fee `ceil(0.07*C*P*(1-P))` rounds up per order, so it is worse at small C. Perp 12 bps per fill = 24 bp round trip.
- 206 month-end frames pass the strip filter (>= 6 rungs, ends at >= 0.90 and <= 0.10, spacing), 6 UTC days. Median net -54.0 bp (roll_T 0), -46.5 bp (+0.069), -37.6 bp (+0.15). Frames with net > 0: 4, 8, 17. **Best frame +6.2 bp (+13.9 bp at roll_T +0.069) at 2 bbl depth; frames with depth >= 50 bbl: 0 at every roll_T; clusters 0.** The 12-24 11:39Z best frame is +2.3 bp at 1 bbl.
- Capacity: 1-2 bbl x $88 = $90-180 notional. Expected P&L at best: +6 to +14 bp x $180 = about $0.1-0.25.
- Perp-only roll carry (short Brent perp 12-24 to 12-31): roll +53 bp (slope 0.0679 $/day x 7 / ref), fees -24 bp, engine funding on open-flag instants -7.2 bp/day x 7 = about -50 bp, net -21 bp as printed (script last line), against a 7-day sd of 415 bp at 30% annual vol. Not an edge: negative after the engine's own funding and unmeasurable in one window.
- Funding artifact (not alpha): on 12-20 the closed Brent book (`open` = 0, bid 0.8591 / ask 0.9479 vs ref 0.8919, mid +130 bp over ref) gives a funding rate of 130.1 bp at each of the three 12-20 instants, so a SHORT held across that weekend would have been credited 390 bp by the broker (357.7 bp over the whole window). That is BASISMR-304's closed-book artifact; it must never be counted as edge, and any bot holding perps over Christmas/weekend closed books is exposed to it in either sign.

## Kill condition (pre-declared)
Status is rejected. Dated checks, run from frames only, script unchanged:
- **K1 (roll, 2026-12-30 22:30Z):** the D-ladder gap (centre - ref) daily median for 12-28..12-30 must continue the measured line (+0.068 $/day; straight line gives -0.076 on 12-30). If the 12-30 median is below -0.30 or above +0.15, the constant-index roll model is wrong for Brent and CROSSTENOR-621's "gap persists" reading is the right one (close the note for good). If it is inside, the model stands, which still gives no seat.
- **K2 (month-end term structure, 2026-12-31 18:00Z):** median MON-D over the last 20 frames before 12-31 12:00Z within +-15 bp: flat term structure holds; otherwise 610's premium is real again.
- **K3 (capacity, standing):** re-open only if some frame shows a month-end strip with depth >= 50 bbl-equivalents AND net > 0 after fees on at least 3 UTC days (today 0 of 206 frames). With 1-2 bbl, the package cannot exceed cents.
- Independent episodes: one roll (12-30/31). Fewer than 10 = unproven in every direction; a second roll sample only arrives with the Jan-29 month-end (Brent Mar-27 last trade) and cannot be reached before 2027-01-30.

## Risks and failure modes
- LESSONS "a booked edge is a basis flag": the whole package is the perp-index basis (P3-01 pattern); I measured the gap and its slope, not an outcome. The settlement identity at 12-31 (Pyth BRENT vs the perp ref at 22:00Z, and whether the ladder index freezes at ICE's 15:00 ET close, OVERREACT-812 Claim H) is untested; no settled month-end exists.
- LESSONS "a kill test the fund cannot reach": K1/K2 are reachable from frames; K3 is reachable only if depth appears.
- Roll_T rests on an unverified stored-copy spread; the Brent Feb/Mar/Apr numbers are not mine. The roll slope is fitted on four daily medians (R2 0.95), not four independent draws of a slope.
- Four days of one down-then-flat perp path; the MON premium and its disappearance are one episode. The lag regression is weak and I do not claim it.
- The fee linear approximation understates small-clip cost; the engine funding replay uses the last frame, so a closed-book frame is charged as the broker would, which is the artifact above.
- Multiplicity: this adds 3 tests (H1-H3) to about 14 relationship classes already scanned in CROSSTENOR-603..621; the one positive-looking quantity (best package +6.2/+13.9 bp) is a 2-bbl frame.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi Help: perpetual futures, indexes and funding (article 19008072)](https://help.kalshi.com/en/articles/19008072) - WebFetch 2026-12-24: WTI, Brent and Henry Hub track "the futures price one month ahead, not the spot price", a window that "rolls forward continuously, which is called a constant one-month futures index"; no roll dates or weights for those three (the five-step weighted roll "between the 5th and 9th business days" is stated only for RBOB and diesel); energy funding limits "set in dollar amounts, not percentages"; no funding formula on the page.
- Repo, read only: `data/snaps/*` (212 frames used: Brent D 259 / W 203 / MON 212 fitted event-frames; best package +6.2 bp at 2 bbl; median -54.0 bp), `engine/perps.py` (funding rule), `config/fund.json` (deadband 0.0001, cap 0.02), `research/ideas/OVERREACT-812.md` (hand roll values -0.666/-0.592/-0.518/-0.444 and +0.074 $/day), `CROSSTENOR-610`, `-621`, `BASISMR-304`, LESSONS.md.
- Not opened: any ICE/CME settlement page for Brent Feb/Mar/Apr (so roll_T is unverified).

## Review (source check, 2026-12-24, Head of Research bell A)
**VERIFIED WITH CORRECTIONS, status `rejected` stands.** Opened https://help.kalshi.com/en/articles/19008072 (stored copy 2026-12-24 02:12Z): WTI, Brent and Henry Hub track "the futures price one month ahead" on a continuously rolling window; no discrete roll dates or weights for those three; no funding formula (the five-step weighted roll is stated for RBOB and diesel only). That matches the author's reading. The +0.069 $ roll remaining at 12-31 is OVERREACT-812's hand value and was not independently checked here. The script reproduces its .out.txt byte for byte. Best package +6.2 bp on 2 bbl with 0 of 206 frames at depth >= 50 bbl: there is nothing to trade; kill dates K1 (12-30 22:30Z) and K2 (12-31) remain as free measurements.
