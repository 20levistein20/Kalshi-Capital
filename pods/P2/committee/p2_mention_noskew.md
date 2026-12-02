# Committee memo: p2_mention_noskew (MAKER-003, Mention NO-skew maker)

Gate: SHIP, hash 0165d0df1629e40b (matches), clock fast. Smoke 187/208/312 maker fills, P&L +40.59 / +34.51 / +120.77, with 15-22 rejects from the no-averaging-down rule. Replay: 0 fills. Churn: fast +249.52 vs slow -60.01.

## Bull
This has the best-supported per-contract edge in the pod. Bartlett & O'Hara (review VERIFIED) report that single-name makers earn 1.91c per contract, that takers buy YES 60% of the time while only 31% of markets settle YES, and that in-call trading is where makers get hurt. The bot quotes only before the call: it is off from 04:00 UTC on the call date, about 23:00 ET the night before (line 79). It has a VPIN-style flow pull (lines 87-96), and it caps long YES at 30 contracts per strike.

All 216 KXEARNINGSMENTION* series are `quadratic` (no maker fee) on live GET /series. The 1c lean means we sit at the mid on the NO side and are first in the queue. `fair` is P(YES) on the NO buys too (line 153). One call is one subject, E:<event>.

What would have to be true: the YES-optimism premium survives in pre-call books. Settlement markout would then run at about +1c over the first 8-10 December calls (ADBE, AVGO, AZO and AVAV are listed for Dec 8-9). The ledger would show this inside about 3 weeks, because each call settles within about 14 days of the call.

## Bear
1. All the evidence is synthetic. Every smoke fill is in the KXSIM* stand-ins that line 50 adds; the replay episodes have no mention markets. The churn test shows fast +$250 against slow -$60 in the same synthetic world, which is a property of the simulator, not of Kalshi.
2. Capacity is very small. Size is min(15, 0.25 x vol24) (line 132). Most live strikes show vol24 = 0: in the 23:08Z snapshot, ACN, AVAV and AVGO were mostly 0, with 5-10c spreads. Those strikes get size 0.
3. Coverage is cut alphabetically. The engine scans at most max_prefix_series = 80 of the 216 mention series (config/fund.json:197). The snapshot held only A-B tickers (26 events), so December calls later in the alphabet are probably invisible.
4. The kill test is slow. It needs 20 calls and 800 contracts, which December cannot supply in 14 days, so the first real verdict comes in late January.
5. Overlap and the averaging-down rule. P1's p1_mention_no is long NO on the same events. Because fair = mid - 1c follows the book, any 1c move refreshes `fair` (fund/sizing.py _note_fair), so the no-averaging-down rule does not bind. Only the $25-per-strike and $75-per-call caps limit adding into a leak.
6. Horizon. max_settle_days is 21 (line 53) against a 14-day review. Tighten it to 14.

No code bug found. `exp` is now carried (engine commit 95dd5e4; the 23:08Z snapshot predates it). Without `exp`, line 81 would see close dates about 3 months out and quote nothing.

Committee view: SEAT ($10,000) — the mechanism is real and documented and the risk is capped at $75 per call; set max_settle_days to 14 (line 53) and treat the first 3 weeks as a fill-rate test, not an edge test.
