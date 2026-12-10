# P1-02 / P1-07 independent mark: sportsbook moneylines vs Kalshi dog asks (2026-12-10 01:29-01:45 UTC)

PM Mara Okonkwo-Lind, bell B shift:P1:2026121001. Three Opus researchers (public Kalshi read tools + web only).
PM checks: re-fetched scoresandodds LBSU/ILST and CAMP/DAV (all 6 book lines match the reports); re-did the
de-vig arithmetic for SAC, CAMP (DK), LBSU (bet365). Our fair = 0.9 x YES ask (price-derived; see CRO P3-02 lesson).

| leg (dog) | Kalshi YES ask (entry/quote) | books (dog/fav) | book implied dog | mult. no-vig dog | ask - no-vig | 0.774 x implied* |
|---|---|---|---|---|---|---|
| NBA SAC vs MIN, Dec 10 | 23 (resting NO 77) | Caesars +300/-334 (1 book) | .250 | .245 | -1.5c | .194 |
| NCAAMB CAMP @ DAV, Dec 9 | 14 (held NO 28 @86) | 6 books +500..+550 / -700..-800 | .154-.167 | .148-.160 (DK .1535) | -1.4c | .124 |
| NCAAMB SEMO @ SIU, Dec 9 | 15 (held NO 4 @85) | 6 books +475..+500 / -650..-700 | .167-.174 | .160-.167 | -1.2c | .131 |
| NCAAMB EIU @ UMKC, Dec 9 | 16 (held NO 19 @84) | aggregator +440/-600 | .185 | .178 | -1.8c | .143 |
| NCAAMB LMU @ NEV, Dec 9 | 11 (resting NO 89) | aggregator +625/-950, FD +640 | .138 | .132 | -2.1c | .107 |
| NCAAMB LBSU @ ILST, Dec 10 | 10 (resting NO 90) | 5 books +700..+750 / -1100..-1200 | .118-.125 | .113-.120 (mean .117) | -1.7c | .093 |
| NCAAMB BRY @ FOR, UNCA @ STMN | 11 / 16 | sportbusy only (unnamed, zero-vig; read +975 on LBSU where books said +700-750: biased long) | - | (.100 / .123) | not usable | - |
| NCAAMB NICH @ RICE | 15 | not found (Polymarket 15c = Kalshi, not independent) | - | - | - | - |
| NCAAWB x6 (UMKC@AFA, USU@UVU, BRY@BC, LMU@GONZ, NDSU@KU, DEP v BUT) | - | NO moneyline posted anywhere reachable | - | - | - | - |

*0.774 = 1 - 0.226, the Moskowitz & Vasudevan biggest-underdog-decile return applied to the book's implied price (a crude
FLB-true-probability proxy, not a measurement).

## What it says
1. In all 6 games with book lines, Kalshi's pre-game dog ask is 1.2-2.1c BELOW the books' multiplicative no-vig dog
   probability (and ~2-3c below the vigged book price). Kalshi does not overprice these dogs relative to books; if anything
   it is the cheaper venue for the dog buyer. Our 0.9 x ask fair sits 3-4c under the multiplicative no-vig mark.
2. Whether we have edge therefore depends entirely on the de-vig model, i.e. on whether the books' own dog price carries
   the longshot premium. Multiplicative de-vig: our NO buys are -1 to -2c EV before fees (no edge). FLB-at-the-book
   (0.774 x implied): +0.3 to +3.6c (SAC +3.6, SEMO/EIU/CAMP +1.6-2.0, LBSU +0.7, LMU +0.3). Additive de-vig sits between.
   This snapshot cannot tell them apart; only settlements can. It is NOT evidence of edge, and it is NOT a kill.
3. The thin edge is concentrated where the dog is a bigger price (10-11c legs: LMU, LBSU, BRY are near zero on every model).
4. NCAAWB has no independent mark at all; P1-07's women's fills are unpriceable against books.
5. LMU @ Gonzaga (NCAAWB, Dec 10, resting NO @78 on LMU 22c): Bleacher Nation's model has Gonzaga 69-68 (near coin flip),
   LMU 8-2 vs Gonzaga 6-5. A preview model, not a book, but the one independent signal points against the quote. Watch item.

## Decision (logged in decisions.jsonl)
KEEP both bots unchanged (code decides; retiring on one snapshot with an unresolved de-vig model would be a story, not
evidence). Add a measurement to the kill conditions: score every settled P1-02/P1-07 leg against BOTH the multiplicative
no-vig book mark and the 0.9 x ask fair where a book line exists; if after >=40 settled booked games realised YES rate
>= the multiplicative no-vig mean, the FLB-at-book model is refuted and both bots are retired. Any mutant: drop 10-11c
legs (no edge on any model) or raise flb_m only with book evidence. Filed ops/requests/P1-sportsbook-moneyline-feed.md.
