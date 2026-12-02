# Committee memo: p3_fav_maker (LONGSHOT-004 favourite leg on P3 ladders, Ladder favourite maker)

Gate: SHIP, hash 8e902187c17f3587 (matches), clock fast. Smoke 67/56/63 maker fills, P&L -209.16 / -58.44 / -89.74, edge at fill +2.6c to +2.8c. Replay: 0 fills. Churn: fast +84.19 vs slow -8.48. One-tick probe on the 03:13Z ledger snapshot: 6 post-only bids at 0.85-0.87 on KXBTCD/KXETHD (e.g. KXBTCD-26DEC0217-T61249.99 NO at 0.87).

## Bull
The evidence base:
- BDW's crypto favourite-longshot slope is the largest of any category (0.058***), and financials is significant.
- Contracts above 70c earn small positive returns after fees, and makers buying at 50c or more earned +1.9%.

The design follows the idea:
- Maker-only, joining the touch. The maker fee is 0 on all four series (KXINXU and KXNASDAQ100U are not on the maker list).
- One entry per market (:89-90, :167) and never averaging down (:92, :103).
- Cancels on a 4c adverse mid move (:165) and withdraws 3 h before close (:161), so it stays out of the settlement-average zone.
- Holds 7 days at most (:183).
- The Coinbase + max(DVOL, realized, 20%) lognormal can only veto (:172, :209), which respects KA-008.
- `fair` is converted to P(YES) for NO bids (:214).
- Index strikes add exposure that is not crypto.

What would have to be true: favourite fills settle YES more often than their fill price (z > 0). At about +1.2c and 35c SD per contract, proving it at 2 SE takes about 2,000 fills. Within 21 days the ledger can only show clear failure, which is what the kill rule targets.

## Bear
1. **Mandate and duplication.** LONGSHOT-004 is P1's idea (docstring :18). P1's reworked p1_crypto_fav_taker does the same thing: maker, 75-87c, KXBTCD/KXETHD, 2-30 h, spot veto. P1's committee advised DO NOT SEAT on it in favour of this bot, but if both are seated they bid the same markets, and the paper broker fills each from the same prints, so liquidity is counted twice. P2 also has uncommitted drafts (p2_crypto_tail_no, p2_index_tail_no) that bid 88-97c favourites on the same KXBTCD/KXETHD/KXINXU subjects.
2. **Fair is inflated.** fair = mid + 0.058·(mid − 0.5) (:207) adds about 1.8c at 81c on top of buying at the bid. Every candidate therefore clears min_edge 0.008 (:77), so that threshold never binds, and the logged +2.6c overstates the idea's own +1.2c planning net. A regression slope is not a probability shift.
3. **It loses even in a world with a planted bias.** The synthetic world plants a favourite-longshot bias, yet all three runs lose. I reran seed 11: 30 settlements, 37 open positions marked $62 under cost, and the rest of the loss realised on favourites that fell through the bid. That is adverse selection.
4. **Same bet as p3_tail_maker.** Favourite NO on far strikes and tail NO are both short-tail bets on U:BTC@close (and P1's bot makes the same bet). One fast 5% move hits all three.
5. **No veto for indices** (:13, :139-141). Overnight index books are thin: KXINX at 03:38Z showed 20-50c spreads.
6. The evidence is weakening: BDW's slope was 0.048*** in 2024 and 0.021* in 2025.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — a plausible mechanism on P3's own series, and P1's committee has deferred its twin to P3, but evidence is weak and it is the same short-tail bet as p3_tail_maker; confirm with P1 that only one pod bids these favourites (if P1 seats its bot anyway, restrict this one to KXINXU/KXNASDAQ100U at :70), and log an honest fair (bid × 1.019 − 0.004, as the idea plans) at :207.
