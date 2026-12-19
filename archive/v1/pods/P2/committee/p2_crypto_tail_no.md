# Committee memo: p2_crypto_tail_no (LONGSHOT-001 mechanism, "Crypto threshold tail maker")

Gate: SHIP, hash 797ed83fda20451a (matches), clock fast (churn: fast 13 fills +$14.71 vs slow 2 fills). Smoke: 16/11/10 maker fills, P&L −$21.10 / +$2.31 / +$16.78, edge at fill 1.2-1.5c. Two worlds logged "no averaging down" rejects. Replay: 0 fills.

## Bull
- **The strongest slope.** BDW's Crypto slope is 0.058***, the largest of any category. KXBTCD and KXETHD are `quadratic` (maker-free).
- **It trades live.** On the 23:08Z book (spot $59,595, DVOL 48.2) it posts 10 bids, e.g. KXBTCD-26DEC0119-T59999.99 NO 27 @ 0.90 with fair 0.078. Edge = 1 − 0.078 − 0.90 − 0.005 = 1.7c.
- **Correct mechanics.**
  - Token sides are right (:230-235).
  - `fair` is P(YES) on both branches (:265).
  - A model veto where p_cheap > y (:260-261); DVOL overstates hourly vol, so the veto is conservative.
  - A jump guard sized to the strike spacing (:159-164).
  - Fades (:124-133, :241-242) and a fill pull (:120-122).
  - Exact worst case per subject, per market and per underlying (:184-197).
  - Nothing within 20 minutes of the close (:152).
- **The fastest ledger in the pod.** Hourly and daily settlement. 1,500 contracts is about 55 fills of 27, so 2-3 weeks at a few fills a day.

What would have to be true: tails at least 1.25σ and 2 spacings out settle YES at no more than ~75% of their price.

## Bear
1. **Latency.** Coinbase refreshes every 120 s (config ext coinbase_btc) and the bot ticks every 2 minutes. A 90c NO bid fills when someone lifts the 10c YES, typically a fast trader reacting to a BRTI move the guard (:162) has not sampled yet.
2. **The guard is nearly always on.** sp_min is the hourly $100 spacing, so a $50 move per 2 minutes pulls quotes (:162). BTC's 2-minute σ at DVOL 48% is about $56. Roughly one tick in three pulls the underlying for 10 ticks (:75), so quotes are mostly up in calm markets, where takers are fewest.
3. **Averaging down through a mechanical fair.** `fair` follows the price and spot (:259). After a 10c adverse move it "refreshes", so the gate's check passes (fund/sizing.py:83-86). Only fill_pull and max_pos (:78) stop adding to a losing tail; the smoke rejects show it tried.
4. **Mandate creep.** KXBTCD/KXETHD are in P3's mandate, and one-sided NO-tail selling is P1's mechanism. The predecessor p2_bracket_anchor was bounced as P3's idea. It shares subject U:BTC@close with P3's bots and P8's p8_bracket_ladder.
5. **Skew.** About $0.46 per 27-lot fill against $24 per hit; one hit erases ~50 fills. Smoke world 1 lost $21.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — a correctly-sided, fast-settling test of the crypto favourite-longshot bias with exact caps; P2 and P3 should agree in writing that KXBTCD/KXETHD tails are P2's.
