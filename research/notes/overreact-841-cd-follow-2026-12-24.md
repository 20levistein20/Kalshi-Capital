# OVERREACT-842 note: follow-the-flow taker on the state AAA daily-change books (null, 2026-12-24)

Scripts and outputs (all `python3 -I -W ignore`, repo root, read-only on `data/`):
- `research/notes/overreact-841-cd-follow.py` / `.out.txt` - rule R1 (buy YES at the next frame's ask after buy-side volume), mirror R2, sell-side S1/S2, no-flow baselines B1/B2, 14 descriptive cuts.
- `research/notes/overreact-841-cd-follow-tight.py` / `.out.txt` - the spread < 10c cell vs a no-flow placebo, price mix, dates, hours, capacity block.
- `research/notes/overreact-841-cd-follow-firstentry.py` / `.out.txt` - one entry per (state-day, rung) at its first qualifying frame, size = displayed ask capped at 25, fee `ceil(0.07*q*P*(1-P))` per entry.

Sample: 207 frames (12-19 23:36Z to 12-24 09:06Z); 225 state-day events, 152 labelled (12-20 28, 12-21 32, 12-22 45, 12-23 27, 12-24 20); outcome from the final frame's `last >= 0.90` (MAKER-813's rule).

Headline: the all-frames follower is break-even (+0.58c, 150 state-days); the first-entry, size-weighted follower loses 7.80c per contract (388 entries, 4,723 contracts, -$368.60, 0 of 5 dates positive, date interval [-13.8, -5.8]). The no-flow baseline of buying the ask on these books is -8.00c (YES) and -6.81c (NO): the book's overround is a 7-8c tax and flow recovers it only to about zero. The cell that looked positive (spread < 10c, ask 0.30-0.70, +14.62c, 109 rung-frames) displays about 2 contracts at the ask and is -16.16c at first-entry size.

Why a null here is informative for the family: it shows that the "taker earns 6-8c against the maker" figure in MAKER-813 is the informed taker's own price, which a follower at the next ask cannot reach; the follower pays the half-spread (about 6-9c on these books) and the information is already in the ask (mean ask 0.551 vs YES rate 0.566 after buy-flow).

Where the other angles in the brief stand (not re-run; owners): calibration by bucket (LADDERFAIR-109, OVERREACT-813: only 18 ladder-days of the six perp dailies and 41 closed events in `data/snaps`), settlement-print quirks (OVERREACT-824, 831, 807, CROSSTENOR-605, OVERREACT-837), stale/crossed books after a gap (OVERREACT-808, 816), fee-free maker (OVERREACT-833, MAKER-813).

Re-open rule: 2027-01-08 or later, at least 15 labelled dates, date-cluster lower bound > 0 and >= +1.0c for R1 any spread first-entry, with 10 of 15 dates positive.
