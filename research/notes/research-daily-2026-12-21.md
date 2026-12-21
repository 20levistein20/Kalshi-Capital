# Research daily 2026-12-21 (Head of Research)

Bandit picks: maker, barrier, storage (Thompson). Results: MAKER-804 rejected (P8-01's booked edge is a vol-input artefact; reopen is adverse); BARRIER-504 rejected (0 net-positive hard-bound frames in 49); STORAGE-305 open as a narrow pre-registered test, no edge claimed (no Kalshi market settles on gas storage; December EIA release is Wed 12-23 17:00Z, verified).

## For the Head of Engineering (unverified researcher readings)
1. Recorder drops vol24 = 0 rungs: 3 of 12 KXEIACRUDEW, 1 of 12 KXSPRLVL, none of KXEIAGASINVM are recorded; request recording of all two-sided rungs of those and KXNATGASD/W, plus a 2-minute window around releases and a dated release calendar.
2. engine/replay.py drops 263 of 1,646 prints (16%) on the 12-20 episode (prints stamped after their own step); may be an intended look-ahead guard, so backtest maker fills are undercounted vs the live broker.
3. Depth books cover only 5-7 of 18-21 gold rungs after the reopen (160-market depth budget partly spent on HORMUZ markets).
4. 7 configured P5 series have no snaps rows (see pods/P5/NOTES.md).

## Kill-condition check (step 5)
No seated bot's idea kill condition has fired on the ledger (nothing at its sample size or date yet). Flags to PMs written for P8-01 (MAKER-801), P3-01 and P5.
