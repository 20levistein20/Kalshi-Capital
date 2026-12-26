---
id: SPREADMR-221
title: WTI and Brent daily ladders as lead-lag pair (Brent hour move -> WTI print miss; WTI print surprise -> Brent print miss) on 44 history days (REJECTED: no signal, t 0.04 and -0.66, blind replication identical)
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-26 bell B)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
The WTI and Brent daily ladders price each other's news with a lag, so the move in one ladder's centre predicts the other's miss against its settlement print. Event-contract fees (1-3c) replace the 25-31 bp perp wall. Pre-registered before any number was computed: `research/notes/p2-ladder-leadlag-2026-12-26.prereg.txt` (two primary tests, |t| >= 2.5, same sign in both halves, n >= 40 days, no variants).

## Result
- T1 (Brent centre move minus WTI centre move over the hour before t1 = WTI settle - 2h, against ln(print/centre) of WTI): 44 days, slope +0.016, t +0.04, R2 0.00003; half slopes -0.27 / +1.51. The 2h and 3h lags: t +0.34, +0.44.
- T2 (WTI print surprise against its own ladder, against Brent's miss after the WTI print): 44 days, slope -0.066, t -0.66, R2 0.009; half slopes +0.03 / -0.13.
- Trade test not run (gated on a primary signal). A blind replication (different code, same prereg) matched on every slope and t.
- Data problems: from the 12-18 event KXWTI closes 23:30Z (18:30 ET), after Brent, so the 4 recorded pair-days could not be used and the sample is history only (2026-09-28 to 12-17, one regime); 12-18 WTI print equals the weekly KXWTIW 14:30 ET print (unconfirmed: the print may be public before the late close, worth a P1 check); duplicate KXWTI events on 11-03; no KXBRENTD on Fridays; ladders at the decision frame have only 4 to 15 two-sided rungs.

## Wrong if / next
Rejected. Re-test only when recorded frames hold 40+ pair-days with the new WTI clock (not before about February), or with a design that uses the early public WTI print against the Brent ladder (the WTI 23:30Z close is later than Brent's, so a WTI-first lead no longer exists in the ladders).
