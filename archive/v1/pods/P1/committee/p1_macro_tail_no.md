# Committee memo: p1_macro_tail_no (LONGSHOT-003, "Macro-release tail NO (fee-aware)")

Gate: SHIP, hash 37fae2d081c0e1b8 (matches), clock fast (churn cleared). Smoke: 2-3 maker fills per world, +$0.52 to +$1.36, none settled. Replay: 0 fills.

## Bull

The mechanism is structural, not a forecast. These ladders close before the print: KXPAYROLLS closes at 8:29 ET, verified exactly in the review. So a resting NO bid never meets the release, only pre-release flow. BDW give a significant Economics slope (0.034***). Bartlett & O'Hara find that VPIN does not predict maker losses in broad-based markets (t = 0.56).

What the code gets right:
- **Maker fee:** included at the actual order size, with a 25-lot minimum so cent rounding cannot eat the edge (p1_macro_tail_no.py:105, :147).
- **Release subjects:** one release is one cluster, matching the fund's `RELEASES` map (:79-80).
- **Correlated pre-releases:** ADP and claims are blacked out; I checked that the timezone arithmetic in `blacked_out` is correct (:57-69).
- **Late flow:** no entries in the final 12 h (:98).
- **Adverse moves:** a 3c move freezes the cluster for 12 h with no adding (:86-90), so the KA-014 lesson is respected.
- **Horizon and fair:** it settles hours after close, well inside 14 days, and the fair is P(YES) (:104).

What has to be true: m ≥ 0.2 on 4-15c macro tails after 2025's weaker bias (BDW 2025 slope 0.021*).

How fast the ledger shows it: very slowly. Releases in window are the Dec 4 jobs report, CPI, the Dec FOMC and GDP, so about 4 releases and perhaps 30-60 fills in 21 days. The ledger will show "it trades and has not been run over", not the edge. Proving it needs ≥150 fills across ≥10 releases, about 2-3 months.

## Bear

- **Sizing sits on a knife edge.** The per-market cap is 0.5% × bot equity, which is $25 at Rookie equity, so q ≈ 26 at L = 0.96 against `min_qty` 25 (:49, :133, :144). At $4,800 equity the 4c tails stop trading; at $4,500 the 8c tails stop too. Seated at $5,000 (Rookie $2,500) **it would never trade**: q ≈ 13. Do not seat below $10,000.
- **One direction only.** On "greater" ladders (KXCPI, KXPAYROLLS, KXU3, KXFED) the 4-15c YES strikes are all on the upper side. The book is therefore always short hot CPI, strong payrolls, high unemployment and hawkish Fed tails, and CPI and FOMC fall in the same December week.
- **Overlaps fav_maker.** fav_maker trades the same KXFED/KXCPI/KXPAYROLLS subjects (category "economics"), and its NO on mid-high strikes loses alongside this bot's NO on high strikes.
- **Cannot prove anything in time.** Edge is about 1c × ~78 contracts per release, roughly $1, against a $25 loss when a tail hits.

Committee view: SEAT — structurally the soundest NO-tail mechanism in the pod, with a small and capped loss, but only at the standard $10,000 allocation (anything lower blocks every order through min_qty), and the PM should tell fav_maker to stay off these series.
