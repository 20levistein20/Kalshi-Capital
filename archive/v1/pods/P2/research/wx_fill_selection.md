# Weather maker fill selection, fund-wide (2026-12-11 12:20 UTC, PM P2)

Script: `wx_fill_selection.py` (read-only; output in `wx_fill_selection.out.txt`). This applies the CRO's P8-08 lesson
("a favourite-side maker fill is a selected sample") to daily KXHIGH/KXLOW ladders, where P2-06 rests shoulder NO bids
at 0.82-0.87 and its fair is the price plus an assumed 1.9%.

**Sample.** 99 maker buys, 1,157 contracts, 7 bots. Outcomes: 19 settled in the ledger and 77 decided by the latest
snapshot book (YES bid ≥ 0.97 or ask ≤ 0.03), which is provisional. For P2's five Dec 10 markets, the book-decided
result was cross-checked against public `get_market` last prints at 12:10Z. All five agree: LAX T80 YES, and
DEN B54.5, CHI B44.5, AUS B70.5 and LAX B77.5 NO.

| bucket | ct | px | paid | gap | P&L | h60 markout |
|---|---|---|---|---|---|---|
| all | 1,157 | 0.501 | 0.481 | −2.0c | −$22.56 | −1.50c |
| px < 0.50 | 536 | 0.304 | 0.162 | −14.1c | −$75.73 | −1.22c |
| px 0.50–0.75 | 463 | 0.629 | 0.821 | +19.2c | +$83.67 | −1.69c |
| **px ≥ 0.75** | **158** | **0.820** | **0.627** | **−19.3c** | **−$30.50** | −1.91c |
| ≥0.75, fill at 00–03Z/12–15Z | 103 | 0.797 | 0.553 | −24.3c | −$25.05 | −1.12c |
| ≥0.75, other hours | 55 | 0.863 | 0.764 | −9.9c | −$5.45 | −3.40c |
| P2-06 | 35 | 0.845 | 0.571 | −27.3c | −$9.56 | −1.10c |
| P2-05 | 117 (90 decided) | 0.402 | 0.356 | −4.7c | −$4.20 | −2.02c |

**Reading it honestly.**
- The favourite-side sample is 13 fills on 7 markets, and two losing markets carry it: LAX T80 Dec 10 (P2-06 15 and P4-06
  13) and NY B49.5 Dec 10 (31 contracts across P4-02 and P4-07). A daily weather ladder is a single correlated event, so
  the ±19c bucket gaps on both sides are mostly 7 coin flips. This proves nothing. The sign agrees with the CRO's
  fund-wide number (favourite maker buys 0.927, paid 0.862).
- The robust number is the **h60 markout: negative in every price bucket and for every bot (fund −1.5c on 1,157 ct).**
  Weather maker fills are adversely selected within the hour. P2-05 earns 2.44c edge at fill against −2.02c h60, so its
  spread barely covers its markout.
- The model-run window split (8 of 13 favourite fills landed at 00–03Z, when the 00Z guidance arrives) is a hypothesis.
  It is not a finding: 5 events. P2-06's LAX T80 fill came at 01:37Z, and the market went to 0.99 YES.

**Decision (PM).** P2-06 KEEP, with an earlier pre-registered trigger, because the idea's kill rule 1 (300 settled fills)
cannot be reached in 21 days at ~1.6 fills a day. Retire P2-06 at the first shift where **either**
(a) it has ≥ 15 distinct decided markets and its contract-weighted paid rate is ≥ 10c below its mean price paid (its
assumed 1.9% edge cannot survive a gap of that size), **or** (b) its realised net P&L on decided markets is ≤ −$60.
The rule does not fire otherwise. Rules 2 and 3 of LONGSHOT-004 stand. P2-05 unchanged. Its kill test is the pre-registered
obs_start / markout-by-hours rule. The model-run window goes on the W51 list as a quote-fade candidate. It is not seated
on 5 events.
