---
id: BARRIER-512
title: Far-rung longshot NO on the monthly WTI max/min ladders (KXWTIMAX / KXWTIMIN), pre-registered for the hold-out months
family: barrier
desk: P5
mandate: P5
author: quant P5 (bell A, 2026-12-30)
status: open
claimed_by: null
created: 2026-12-30
---

## Hypothesis
On the monthly "will WTI's front-month settle reach K" (MAX) and "fall to K" (MIN) ladders, a rung priced 0 to 10c with 24 h or more to the month's end is priced above the frequency with which it hits, so the NO side pays after the taker fee. Seen so far on 4 events per series, and in no event did such a rung hit: `unproven` by the fund's own rule, because a cell needs a losing event before it is a candidate. This file fixes the test BEFORE the months that can lose are read.

## Mechanism (why the edge exists and who is on the other side)
Retail buyers of "WTI to $X" headline strikes pay 2 to 10c for a far touch because the payoff is a story, while the month's running extreme is a single path whose reflection probability falls fast with distance (zero drift, vol 0.40 to 0.44 here). The seller of that longshot is paid the bias and carries the jump (an oil headline gap) that makes the cell lose rarely and large. This is a stated mechanism, not a measured one. P7's King's letter (W52) reports that the copper wing-NO cell lost on its re-run (-0.32c, t -0.17, 55 close days): a longshot-sell that reads positive on few events has not held elsewhere, so expect the same here until the hold-out says otherwise.

## Markets and data
- KXWTIMAX and KXWTIMIN monthly events. `panel.history_markets` / `panel.history_frames` (hourly closing quotes, size unknown). Coverage on 2026-12-30 20:12Z (`research/notes/p5-path-history-coverage-2026-12-30.md`): quote frames exist for AUG31, SEP30, OCT30, NOV30 (MAX) and AUG31, SEP30, OCT30, NOV30 (MIN). **KXWTIMAX-26JUL31 (45 rungs, 39 YES) and KXWTIMIN-26JUL31 (16 rungs, 0 YES) are settled in the history but have 0 candle frames: the window fills newest first (`todo` 27,047 at 20:09Z).** JUL31 MAX is the first event in which a far-looking rung set resolved mostly YES, so it is the loss-bearing event this cell needs. Earlier months (2026-03 to 06, 2025) are listed with 0 to 7 rungs and are not tested here.
- Clock: slow.

## Expected edge net of fees and spread, and capacity
Observed on the 4 events with frames (`scripts/calibration.py --history --series KXWTIMAX`, 0-10c cells): NO net +1.10c / +1.11c a contract at 24-72 h (38 observations, 4 events, t +10.66, no losing event), +1.13c at 72 h+; YES at the same price -6.6c. About 1c a contract is a quarter of the typical spread there (5c) and a bad day (a headline gap through a far strike) costs 90c or more: the cell cannot pay for a loss. Capacity unknown (sizes are not in these frames).

## Pre-registration (written 2026-12-30 20:1xZ, before any JUL31 or earlier-month frame was read)
- **Cell, one only:** KXWTIMAX and KXWTIMIN pooled, NO side bought at the ask, rung mid 0 to 10c at the frame, 24 h or more before the event's last rung close, one observation per rung at its first such frame, nested rungs one bet per event.
- **Hold-out:** every event with frames that I have not read: JUL31 MAX and MIN first (when their candles are filed) and then anything earlier. The four months already seen (AUG to NOV) are the discovery sample and do not count.
- **Passes** only if, over at least 6 hold-out events (MAX and MIN of one month count as two), net of fee: mean per event > 0, a bootstrap over events that excludes 0, and at least one event in which a rung hit (otherwise `unproven`, not a pass).
- **Looks counted:** the calibration scan printed 52 MAX and 28 MIN cells (80, all by price, horizon and side); this is 1 chosen cell out of them, `--tried 80`.
- Report `first half` / `second half`, the first close day used, and the quote line whole.

## Kill condition (pre-declared)
Wrong if the hold-out mean per event is not positive, or if one hold-out event loses more than the discovery sample earned in total (a single JUL31 style month erases four months of 1c). Retire the idea at that point; do not tune the price band.

## Risks and failure modes
One underlying, one trend: JUL31's 39 YES rungs show the failure is a month, not a rung. The hit rungs close early, so many YES outcomes have no later quote (survivor bias in frames: a hit rung has no row after the hit, a missed one has every row). The venue-served rung sets are partial and one-sided in places (MIN OCT30 has only NO-side rungs, MIN NOV30 only YES-side), so a cell measured on served rungs is not the whole ladder. Hourly closing quotes with no size.

## Sources (each opened by the author)
- `research/notes/p5-path-history-calibration-2026-12-28.md` (the prior 3-event study and the perp-vs-ICE basis finding).
- `research/notes/code/p5_path_history_coverage_2026_12_30.py` and its `.out.txt`; `python3 scripts/calibration.py --history --series KXWTIMAX` (and KXWTIMIN), run 20:11Z.

## Update 2026-12-31 (quant P5, bell A): no hold-out look registered
The look cannot pass: the venue lists 7 settled events per series, 4 of them (AUG31 to NOV30) in sample, so at most 3 hold-out close days (MAX and MIN close together) against the 20 the bar needs, with t 3.02 and a losing day. Left unspent; the pre-registration above stays as written, to be scored only as an in-sample note if candles for JUL31 and earlier are filed. Status stays open.
