---
id: CROSSTENOR-618
title: Hormuz-normal x AAA-gas COMBO partition (KXHORMUZGASCOMBO-27AUG, 8 exclusive legs) vs KXHORMUZNORM-26MAR17-B270701 - the 4 BACK legs and the 4 NOT legs are the same sentence as the NORM rung and must sum to 1 exactly, but the 5-leg lock sits 5.4c of taker fee above a 3.0c gross edge and shows 5 contracts - documented near-miss null, ledger records 1 of 8 legs
family: crosstenor
desk: P7, P8
mandate: P7, P8
author: "Researcher (crosstenor)"
status: open
claimed_by: null
created: 2026-12-24
---

## Hypothesis
`KXHORMUZGASCOMBO-27AUG` lists eight legs: {Back to normal, Not back} x AAA national average on 2027-07-31 {<3.40, 3.40-3.79, 3.80-4.19, >=4.20}. By its rule text the eight are mutually exclusive and exhaustive, so the eight YES legs pay exactly $1 in total. The "Back to normal" half is the same sentence as `KXHORMUZNORM-26MAR17-B270701` (IMF PortWatch 7-day moving average above 60 at any time before 2027-07-01). Three exact consequences: (i) sum of the four BACK legs = P(NORM-B270701); (ii) sum of the four NOT legs = 1 - P(NORM-B270701); (iii) BACK-LT3.40 <= NORM-B270701. The only mispricing the identity can produce is a 5-leg lock: buy the four NOT YES legs plus NORM-B270701 YES, which pays exactly $1. At the quotes I read on 2026-12-24 ~05:36Z it costs 0.970, a gross +3.0c. Taker fees on the five legs are 5.4c per contract (sum of 0.07*p*(1-p)), so the net is **-2.4c per contract**, and the thinnest displayed ask is 5-7 contracts. I am filing a near-miss null with a dated re-measurement, not a trade. The specific claim that can still be falsified: the NOT-leg asks plus the NORM ask will compress to <= 0.936 with >= 10 contracts on every leg before 2027-01-28.

## Mechanism (why the edge exists and who is on the other side)
Who pays: a lock buyer would be lifting the asks of the combo's market makers. The combo is a thin eight-leg product (only BACK-LT3.40 trades at all in the ledger, vol24 20) and each leg is quoted 7-10c wide (e.g. NOT <3.40 0.20/0.27 at 5 x 5; NOT 3.40-3.79 0.13/0.20 at 100 x 7). A maker pricing one leg of an eight-leg partition cannot hedge it except in the other seven legs and NORM, so the asks carry a premium for that. That premium is exactly what the lock would have to harvest, and today it is smaller than the fee. The bid side is tight to the identity: sum of the four BACK bids 0.144 vs the NORM ask 0.150 (gross -0.6c), i.e. somebody does price (i). I did not identify who posts those quotes; "wide asks cover un-hedgeable inventory" is my hypothesis, not an observation. The edge, if it ever opens, would be a one-off at a leg that a retail taker lifted without the others moving; it is not a recurring flow. Mechanism standard is therefore only partly met: the counterparty is named by role, not observed.

## Markets and data
- Kalshi: `KXHORMUZGASCOMBO-27AUG-BACK-{LT3.40, 3.40-3.79, 3.80-4.19, GE4.20}` and `-NOT-{...}` (8 legs); `KXHORMUZNORM-26MAR17-B270701`. Fees: taker `ceil(0.07*C*P*(1-P))`; maker 0 on these series (`fee ["k",1.0,0]`).
- Ledger coverage (the binding problem): `data/snaps` holds NORM-B270701 in 185 of 199 frames but only ONE combo leg, BACK-LT3.40, in 47 frames (the recorder drops markets with vol24 = 0, so the other seven legs never appear and no frame holds the set). The engine therefore cannot measure the set today. `research/notes/crosstenor-618-gascombo-lock-2026-12-24.out.txt` prints this census.
- What the ledger CAN test: bound (iii). In the 41 frames with both quotes, yb(BACK-LT3.40) - ya(NORM-B270701) = -0.087 in every frame (BACK bid 0.083 vs NORM ask 0.170 in the last frame); 0 violations of >= 1c with >= 10 shown. That is a bound with 8.7c of slack, so it is uninformative.
- Needs for a real test: all eight legs kept in every frame (ops request; I cannot edit `config/`), or dated connector pulls of the eight legs plus NORM-B270701 (public `get_market`).
- Clock: slow (30 min). The lock either exists for hours or is dust.
- Independent clusters: ONE expiry (27AUG) and one NORM rung. Successive pulls are the same book, so even eight weekly pulls are about one cluster of quotes, not eight. No settlement test is possible before 2027-07-31.

## Expected edge net of fees and spread, and capacity
Quotes (YES bid/ask, connector 2026-12-24 ~05:36Z): BACK <3.40 0.083/0.160; BACK 3.40-3.79 0.035/0.100; BACK 3.80-4.19 0.016/0.100; BACK >=4.20 0.010/0.077; NOT <3.40 0.20/0.27; NOT 3.40-3.79 0.13/0.20; NOT 3.80-4.19 0.086/0.17; NOT >=4.20 0.096/0.18; NORM-B270701 0.14/0.15.
- Lock A: asks 0.27 + 0.20 + 0.17 + 0.18 + 0.15 = 0.970 -> gross +0.030. Linear fee wall 0.07*sum p(1-p) = 0.0541 -> net -0.0241 per contract.
- Per-order ceil (what the engine charges): C=5 fees $0.29 vs gross $0.15 (net -$0.14); C=10 $0.56 vs $0.30 (-$0.26); C=100 $5.43 vs $3.00 (-$2.43). Negative at every size.
- Lock B (sum of BACK bids vs the NORM ask): 0.144 - 0.150 = -0.6c gross. Nothing.
- Reopen threshold: lock A is positive net +1c only if the five asks sum to <= 0.936 (today 0.970), i.e. 3.4c of compression, with >= 10 contracts shown on all five legs. Displayed ask sizes I recorded: NOT <3.40 5, NOT 3.40-3.79 7; the other two NOT legs' sizes I did not record.
- Capacity if it opened: bounded by the thinnest leg, about 5-10 contracts per lock, so tens of cents to a few dollars of edge per event. Not a seat-sized strategy even if it works; the value is in the identity being usable as a cross-check for P7/P8 on the NORM ladder.
- Caveat on fees: the docs say fees accumulate per fill and round by rebate, so ceil-per-order overstates the fee at small C; at C=100 the linear wall (5.4c) is the right number and it still exceeds the gross 3.0c.

## Kill condition (pre-declared)
- K0 (data): by 2027-01-07 the recorder keeps all eight combo legs in >= 90% of frames (needs a P6-style ops request from the Head of Research; I have not filed one). If not, the engine-side test is unreachable and the idea stays a dated manual-pull measurement only (K1); it is NOT seated.
- K1 (manual pulls, public `get_market`, 8 legs + NORM-B270701): pulls on 2026-12-31, 2027-01-07, 01-14, 01-21 and 01-28 (five pulls after today's, same hour of day, ~05:30Z). KILL if on none of the five does lock A show net >= +1c per contract at C >= 10 on every leg (ask sum <= 0.936, linear fee wall as above).
- K2: if on any pull the lock A ask sum is <= 0.936 with >= 10 shown, record the quote and re-pull within 30 minutes; only a reproduced quote counts. Then the idea can ask for a paper seat with C = min displayed size; one expiry means no settlement-based claim.
- K3 (identity break): if any pull shows the sum of the eight YES bids above 1.000, or the sum of the four BACK bids above the NORM-B270701 ask by more than the fee wall, check the rule text first (vintage: the combo resolves 2027-07-31 with "revisions after expiration not considered", NORM resolves near 2027-07-01); a PortWatch revision between those dates would make (i) inexact and the idea is withdrawn.
- Re-pull of the rule text is needed if Kalshi relists the combo for a different month; the identity is per-listing.

## Risks and failure modes
- Identity risk: same sentence, but two resolution dates and two possible vintage views of PortWatch. I did not open the PortWatch methodology page; the revision policy is unverified.
- Leg risk: the lock needs five fills in thin books; filling the first leg moves the others (partial-fill leg risk). On a $1-payoff lock, one unfilled leg leaves a directional position.
- Stale quotes: most of the leg quotes could be resting orders from days ago; last prices on the legs (0.098, 0.17, 0.23, 0.09, 0.27, 0.18, 0.12, 0.012) sum far above the quote midpoints, which says the legs trade rarely and at wide levels. The apparent 3.0c is smaller than the typical spread of any single leg.
- Recorder bias (LESSONS pattern): any ledger-only reading of this idea would be a survivorship artefact, since only vol24 > 0 legs are kept; today the ledger holds the one leg that traded, which is the least informative.
- One cluster: five pulls of the same book are not five independent tests; I count one.
- Lessons repeated: "the thin leg shows size you cannot take" (dust sizes 5-7) and "the identity holds but the fee wall exceeds it". I have not mapped these to LESSONS entries by number; the Head of Research should.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector, public reads only, fetched 2026-12-24 ~05:30-05:43Z: `get_market` on the eight `KXHORMUZGASCOMBO-27AUG-{BACK,NOT}-{LT3.40, 3.40-3.79, 3.80-4.19, GE4.20}` legs (quotes in the table above; rules text "Back to normal" = IMF PortWatch 7-day MA above 60 at any time after issuance and before 2027-07-01; resolves 2027-07-31, revisions after expiration not considered) and on `KXHORMUZNORM-26MAR17-B270701` (0.14/0.15, sizes 3,970 / 7,713, same Back-to-normal sentence). Quote sizes for BACK 3.40-3.79 / 3.80-4.19 / >=4.20 and NOT 3.80-4.19 / >=4.20 were not recorded by me. `search_markets` listings used only to find the legs.
- Repo (read-only): `data/snaps/*/*.json.gz` (199 frames to 2026-12-24 05:01Z; census and bound (iii) in `research/notes/crosstenor-618-gascombo-lock-2026-12-24.py` / `.out.txt`), `research/ideas/CROSSTENOR-607.md` and `-617.md` (NORM ladder and PortWatch context), `research/notes/crosstenor-audit-2026-12-24.md`.
- No external web page was opened for this idea.

## Review (source check, 2026-12-24, Head of Research)
VERIFIED WITH CORRECTIONS. The idea cites only Kalshi connector public reads (combo legs, NORM-B270701) and repo files; no web page is cited, so there was no URL to open. The reviewer did not re-read the combo quotes (they are hard-coded in the script from the connector, the ledger has no frames for them): treat the 0.970 ask sum and 5-7 lot sizes as the researcher's observation at about 05:30-05:43Z. Corrections: (1) a documented near-miss null (gross +3.0c vs a 5.4c fee wall, net -2.4c), not a trade; (2) the identity between the combo's "Back to normal" half and the NORM market rests on the rule text, and PortWatch vintage/resolution dates differ (07-31 vs about 07-01), so it may not be exact; (3) the counterparty is a hypothesis; (4) the recorder drops legs with vol24 = 0, so the engine cannot measure the set (7 of 8 legs absent): an Engineering matter, no request filed here. No seat requested.

## Result (2026-12-28)
Status stays `open`; the lock is not measurable from the ledger and its dated tests have not started. From `research/notes/crosstenor-open-results-2026-12-28.py` / `.out.txt` / `.md`.
- **Recorder coverage today:** frames with 0 combo legs recorded 378, with 1 leg (BACK-LT3.40) 47 (12-21 05:55Z to 12-22 05:27Z, none since); `KXHORMUZNORM-26MAR17-B270701` is in 385 of 425 frames. No frame ever held the set, so bound (i)/(ii) and lock A cannot be re-measured from `data/`.
- **Due:** K0 (recorder keeps all 8 legs in >= 90% of frames) 2027-01-07; K1 manual pulls (public `get_market`) 12-31, 01-07, 01-14, 01-21, 01-28 at about 05:30Z; the 07-31 settlement is the only identity check. I made no pull today (the first K1 pull is dated 12-31 and a pull on another date does not count).
