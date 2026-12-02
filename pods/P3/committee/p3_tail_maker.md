# Committee memo: p3_tail_maker (LONGSHOT-001 mechanism on P3 brackets, Bracket tail NO maker)

Gate: SHIP, hash cde4ac279182dcdc (matches), clock fast. Smoke 18/19/20 maker fills, P&L +19.06 / +17.63 / -18.55, fees $0. Replay: 0 fills. One-tick probe on the 03:13Z ledger snapshot (no feeds, trimmed ladder): 8 NO bids at 0.90-0.95 on KXETH/KXBTC/KXINX buckets.

## Bull
This is the best-evidenced mechanism in the pod. BDW find that buyers of contracts at 10c or less lose over 60%, and the crypto and financials slopes are significant.

How the bot uses it:
- It only bids NO at the touch (:206-208), so it fills only when a taker lifts the YES ask. It trades against the population that loses most, and the maker fee is 0.
- It enters each market once (:160).
- It fades when YES reprices 3c up or prints through (:152-156).
- It withdraws 4 h before close (:149) and holds 7 days at most (:168).

It uses the mandate's distribution correctly, as a do-not-quote filter. A bucket must be at least 1 sd from Coinbase spot, and the model can only raise the fair (:194-202). Indices use Kalshi's own ladder mass instead. The `fair` passed is P(YES) for every NO buy (:115, :193). Worst case is exact across the mutually exclusive buckets of one close.

P1's tail bots exclude crypto and indices (p1_bucket_tail_no.py:15-16, :36), so no seated rival works these bracket buckets.

What would have to be true: the overpricing m on taker-lifted tails is about 0.16 or more. At 6c and 23.7c SD per contract, the 400 fills over 60 subjects in the kill rule should come in 2-3 weeks of hourly and daily events.

## Bear
1. **Tail share is computed on a partial ladder.** :174 drops every bucket without both a bid and an ask, and :180-188 compute the tail share over what is left. Live, KXINX-26DEC02H1600 at 03:38Z had YES bids on only 6 of 30 buckets, so a "tail of Kalshi's ladder" can be a central bucket of the quoted subset. Indices have no model veto, so the 3-12c band (:71) is the only guard.
2. **One spot path.** Hourly and daily BTC closes are separate subjects but follow one spot path. A fast 4-5% move fills, and then loses, lower-tail NOs across many closes at once. This is the same short-tail bet as p3_fav_maker and P1's crypto favourites, and as P2's uncommitted drafts p2_crypto_tail_no and p2_index_tail_no (LONGSHOT-001 on KXBTCD/KXETHD/KXINXU thresholds), which would be mandate creep into P3.
3. **Adverse selection.** Takers who lift a 5c bucket 4-24 h out may be reacting to spot. The 3c fade (:152) only acts after the fill. Smoke world 3 lost $18.55.
4. **Overstated fair.** m = 0.25 (:72) is the idea's weather planning value; Becker's 5c calibration gives about 0.16. The logged fair overstates the edge.
5. **Volume may be low.** Daily KXBTC brackets are $250-500 wide, and few buckets sit at 3-12c beyond 1 sd. Fill count, not risk, may bind.

Committee view: SEAT — the cleanest, best-evidenced mechanism in the pod: maker-only, in mandate, and no seated rival on these buckets; recommended fix: count one-sided buckets in the ladder mass (use ya/2 when yb is missing) at :174 and :180.
