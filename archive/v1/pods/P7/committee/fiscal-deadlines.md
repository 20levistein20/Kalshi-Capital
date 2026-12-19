# Committee memo: fiscal-deadlines (forecaster beat, EVENTS-001; run by engine/forecast_trader.py)

Idea review: VERIFIED. Live markets (public reads, 23:21Z):

| Event | Quotes | Liquidity / settlement |
|---|---|---|
| KXSTOPGAPLEN-27JAN01 | AL80 0.69/0.79, AL110 0.43/0.53 | 200-lot DLP quotes; close 2027-01-01, exp 2027-04-01 |
| KXNUMSHUTDOWNS-27DEC31 | AL2 0.49/0.59, AL3 0.22/0.32 | vol24 0; close 2028-01-01, exp 2028-03-31 |

## Bull

This is the narrowest, most rules-driven politics beat available:
- **Settlement.** The outcomes settle on statutory text and the CRS status table. The rules traps are written into the checklist (fiscal-deadlines.md:26-31): 0 days if no CR passes, the earliest end date, the 7-of-12 coverage test, and days counted after Dec 11. I re-read them against the live rules_secondary and all match.
- **Base rates.** The reference classes are sourced and verified: RL32614 recomputes, and first-CR-of-FY is correctly split out.
- **Counterparty.** The other side is a presence-paid DLP quoting every strike 10c wide. AL14 and AL30 have never traded, and nothing suggests the DLP prices the tail from base rates.
- **Hygiene.** It excludes horse races, caps search at 4-7 queries, caps conf at 0.5 or 0.3, and clamps p to [0.03, 0.97]. The engine adds expiry, once-per-forecast buying and no averaging down.

What has to be true: CRS base rates plus the official calendar put the AL80/AL110 probability at least ~17c from the mid, beyond what the DLP shows. At conf 0.5, ForecastTrader needs 10c net over the ask plus a 1.75c fee (forecast_trader.py:92). That is p ≥ 0.65 or ≤ 0.31 on AL110.

How fast the ledger shows it: fast. P.L. 119-103 expires Dec 11, so marks converge within about 2 weeks. But it is one independent subject.

## Bear

- **Politics is the worst cell.** TimeSeek politics BSS was −0.379, and search hurt it. A CR's length is decided by a leadership bargain, which is the horse race the brief says to exclude.
- **Progress is measured against the wrong time.** Progress to `exp` (:38-39, :60) measures to Apr 1, 2027, but the information arrives Dec 11. A market that is "early" by `exp` is late by the information clock. Use min(close, exp), as both quant bots do.
- **It holds for 16 months.** The brief says expired forecasts are sold at the bid (:75-76). In fact the engine HOLDS them (forecast_trader.py:65-66). So any KXNUMSHUTDOWNS-27DEC31 fill (:58) is held until 2028-03-31.
- **Wrong engine claim.** :43 says the engine checks only `close`. It uses exp first (forecast_trader.py:77).
- **Few trades.** 10c spreads plus a 10c conf-scaled hurdle mean very few trades, and a 30-forecast Brier sample is about one outcome.
- **Overlap.** It overlaps p7_deadline_ladder_maker on the same E:KXSTOPGAPLEN subject, within the $1,500 pod cap.

Must fix (brief):
- **:58** drop KXNUMSHUTDOWNS-27DEC31.
- **:38** use min(close, exp).
- **:43, :75-76** correct the engine description.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the brief fixes at :38, :43, :58 and :75-76 it is a narrow, rules-driven test that resolves within two weeks, but it sits in TimeSeek's worst category on effectively one subject.
