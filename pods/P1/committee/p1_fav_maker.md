# Committee memo: p1_fav_maker (LONGSHOT-004, "Short-dated favourite maker")

Gate: SHIP, hash fd9ed0ed20141531 (matches), clock slow. Smoke: 1-2 maker fills per world, +$0 to +$1.77, none settled. Replay: 0 fills.

## Bull

This bot is the mandate's favourite clause made concrete:
- **Evidence:** BDW find small positive post-fee returns above 70c, and makers at ≥50c earn +1.9% including commission (UCD version; the GWU version reports 2.6% after commission, per the review). Page & Clemen explain why the edge persists: capital lock-up deters favourite buyers, and a ≤7-day horizon (p1_fav_maker.py:43, :91) keeps that cost low for us.
- **Execution:** post-only, so the bot pays no taker fee and no spread. It takes one entry per market and never averages down. A 4c move against a resting bid cancels it for good (:76-80). There are no stops on filled favourites, as LESSONS advises.
- **Scope:** weather, crypto and index underlyings are excluded so it does not stack on the other bots (:86).
- **Fair value:** stated as P(YES) correctly for both sides (:139).
- **Capacity:** many markets are eligible daily, so it should reach the 20 fills needed to rank quickly.

What has to be true: the 75-87c side earns at least ~1c over the bid at fill, net of adverse selection, in 2026 markets with maker fees.

How fast the ledger shows it: fills accumulate quickly (tens per week). But SD is 35.7c per contract at 85c, so confirming +1.6c needs about 1,950 fills. Within 21 days only a clear failure is visible.

## Bear

- **The edge is double-counted, and the ranking rewards bad markets.** `fair_s = mid × 1.019` (:100), yet BDW's 1.9% is a maker's return measured from the price makers buy at, the bid. The spread is counted twice. Picks are then sorted by this edge (:105), so the widest, least liquid books (up to the 6c `max_spread`) are posted first: those carry the most adverse selection.
- **The cancel is too slow.** The idea specifies a 2-minute cancel-on-move, but the bot is slow-cadence, so a resting bid sits unchecked for up to 30 minutes while fills are processed every fast tick.
- **Stale quotes on underlying-driven markets.** The `m.und` exclusion misses KXWTI, KXGOLD, KXUSD, KXEUR and KXTNOTE (no underlying is set in engine/adapters/kalshi.py:19). Those are daily markets driven by futures prices, where a slow bid is picked off.
- **"other" is the adapter's catch-all,** not BDW's "Other" category (adapter `_cat` returns "other" for any category it does not recognise).
- **No cluster cap.** One macro day moves many "different" finance subjects together.
- **Overlap.** It overlaps macro_tail_no on economics releases, and bucket_tail_no on 13-15c legs.
- **Weak evidence by the idea's own account.** Not consistently significant, 2025 weakening, and the review issued corrections.
- **Loss asymmetry:** one loss at 80c wipes out about four wins.

Committee view: DO NOT SEAT — rework, then re-gate: price fair from the bid, not the mid; drop "other" and the underlying-driven finance series; cancel on the fast tick; and keep it off LONGSHOT-003's series, then reconsider at $5,000.
