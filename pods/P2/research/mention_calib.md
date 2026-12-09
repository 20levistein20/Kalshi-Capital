# P2-03 mention calibration: early read (2026-12-09)

`mention_calib.py` (read-only); results `mention_results.json` (get_market, 17:51Z). Pre-call = last
snapshot before call_day + 4h UTC (or the actual close, if earlier).

**Coverage.** Used 6 events with 52 settled strikes: CRM, DOLLARGENERAL, DOCUSIGN, CBRL, AZO, CHWY.
Excluded ADBE, AVGO, MTN (26DEC09): not yet settled (probed strikes active). No snapshots exist from Dec 2 04:45Z to Dec 9 01:36Z, so Dec 3/8 prices are 24-144h old. CBRL closed
Dec 2 18:52Z, not Dec 8 as its ticker says; its Dec 2 04:14Z price is still pre-call.

**Calibration** (gap = mid - YES rate; + favours the thesis)

| set | n | ev | mid | YES | gap | SE iid/clust |
|---|---|---|---|---|---|---|
| all | 52 | 6 | .619 | .654 | -3.5c | 5.4/4.3 |
| band | 20 | 6 | .599 | .650 | **-5.1c** | 11.2/**9.3** |
| band ex-CHWY | 17 | 5 | .581 | .588 | -0.7c | 12.9/10.0 |
| full eligible() | 11 | 4 | .615 | .727 | -11.2c | 13.3/18.2 |
| mid .15-.35 | 1 | 1 | .270 | 1.00 | -73c | - |
| mid .35-.65 | 10 | 6 | .482 | .600 | -11.8c | 14.5/15.0 |
| mid .65-.85 | 9 | 6 | .764 | .667 | +9.8c | 17.3/13.6 |

Band strikes per event (n / mid / YES): AZO 4/.489/.75, CBRL 4/.611/.50, CHWY 3/.695/1.00,
CRM 2/.655/.50, DOCU 4/.600/.75, DG 3/.592/.33.

**Settlement markout**, would-be quotes, band, per contract (fills not modelled):
- NO side: -4.85c (clustered SE 9.34c).
- YES side: +7.85c (9.34c).
- Pooled: +1.50c (SE 0), uninformative: per strike the two sides sum to ask - bid = 3c.
- NO side without CHWY: -0.41c (10.1c).

**Caveats.** 13/20 band books had < 5 contracts at the top of one side; 5-9c spreads were common. AZO and
CBRL fail eligible() (exp 2027-03-31 > max_settle_days 20).

**Verdict.** CHWY 4/4 fits the market's prices. Its four NO-held strikes had pre-call mids of .45,
.535, .735 and .815, so P(all four YES) = 0.144. Unremarkable for one correlated call. The
band sample leans slightly *against* the thesis: -5.1c ± 9.3c (t = -0.55). Without CHWY it is
-0.7c. Both are noise. Twenty strikes in six clusters cannot resolve a few-cent edge. The
pre-registered kill rule decides, not this read: after 20 calls and 800 filled contracts, mean signed
settlement markout < +0.25c, or net P&L < -$300.
