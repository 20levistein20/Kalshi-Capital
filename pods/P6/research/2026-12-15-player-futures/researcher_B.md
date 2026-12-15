# P6 — NBA 2026-27 season specials and threshold ladders: coherence screen (researcher B)

**Date:** 2026-12-15, reads 04:10:49Z–04:12:14Z (connector public read tools only: `get_event_odds`,
`search_markets`, `get_market_orderbook`). Paper research; no orders, no account tools.

## Result

**443 checks; 183 have both legs quoted; gross > 0 = 0; gross ≥ 0 = 0; gross > −2c = 0; net > 0 = 0.**
260 checks cannot be priced because a leg is one-sided (no YES bid on the subset or no YES ask on the superset).

Best (least negative) case: **−2c gross / −2.28c net**, five ties, all deep-in-the-money win-total rungs at the
0.97/0.99 corner:
- NO `KXNBAWINS-27SAS-45` (YES bid 0.97 × 60.01) + YES `KXNBAWINS-27SAS-40` (ask 0.99 × 25.87)
- NO `KXNBAWINS-27SAS-45` / NO `KXNBAWINS-27SAS-35` (bid 0.97 × 74) + YES `KXNBAWINS-27SAS-30` (ask 0.99 × 1.09)
- NO `KXNBAWINS-27BOS-25` / NO `KXNBAWINS-27BOS-35` (bid 0.97 × 5 each) + YES `KXNBAWINS-27BOS-20` (ask 0.99 × 28.66)

SAS legs fetched_at 2026-12-15T04:11:49.889Z, BOS legs 04:12:01.015Z. Order books re-read right after (the
orderbook tool returns no fetched_at) and matched the event reads level for level.

Best cross-series case: NO `KXNBAGAMESPECIALS-27-PTS80` (bid 0.05 × 5, 04:10:49.585Z) + YES
`KXNBAPLAYERHIGHSCORE-27ANY-79` (ask 0.11 × 5, 04:11:04.719Z) = **−6c gross / −7.03c net**. Both books were re-read
and confirmed.

**Verdict.** NBA season specials and threshold ladders are coherent like the other books P6 has screened. Within
each series the books sit a full spread apart: specials and the high-score books are 7–9c wide, so their rungs never
cross. Where the books are tight (SAS/BOS win totals, 1–2c wide), the subset and superset meet only at
0.97 vs 0.99. Across series, the matching rungs carry identical quotes (see "Odd" #1). No idea, no bot.

## Fees and arithmetic

Lock: A ⊂ B (A implies B by rules text). Buy YES B at ask_B and buy NO A at 1 − bid_A; the position pays at
least $1 in every state. Gross (c) = bid_A − ask_B. Taker fee per contract = ceil(700·p·(1−p))/100 cents (0.07·p·(1−p)
rounded up per 100 lots), charged on both legs (p = ask_B and p = bid_A; the NO leg's fee is symmetric).
Net = gross − fee(ask_B) − fee(bid_A). Planted control (bid 0.50 vs ask 0.45 → +1.51c net) fires.
Script: transcribed quotes + screen live in the session scratchpad (not committed); every number below is from
a tool result in this session.

## Events read (fetched_at, UTC)

| event | markets | fetched_at | notes |
|---|---|---|---|
| KXNBAGAMESPECIALS-27 | 19 | 04:10:49.585Z | PTS 55/60/65/70/80, STL 8/10, REB 25/30, 3PT 12/14, BLK10, OREB15, AST25, AST15TO0, STL5BLK5, STLBLK15, PTS503D, 5x5 |
| KXNBAGAMEHIGHSCORE-27 | 6 | 04:10:49.535Z | 300/305/310/315/320/325 |
| KXNBAPLAYERHIGHSCORE-27ANY | 11 | 04:11:04.719Z | 55–85 by 3 |
| KXNBAPLAYERHIGHSCORE-27 (per player) | 22 | 04:11:24.334Z | one rung per player, 38–55 |
| KXNBAWINSTREAK-27 | 7 | 04:11:04.751Z | 14–26 |
| KXNBA4D-27 | 1 | 04:11:04.781Z | quadruple double |
| KXNBAMOSTWINS-27 | 4 | 04:11:44.103Z | 65/67/70/72 |
| KXNBAWINS-27SAS | 10 | 04:11:49.889Z | 25–70 |
| KXNBAWINS-27OKC | 10 | 04:11:50.112Z | 25–70 |
| KXNBAWINS-27BOS | 10 | 04:12:01.015Z | 20–65 |
| KXNBAWINS-27LAL | 10 | 04:12:01.022Z | 20–65 |
| KXNBAWINS-27DET | 10 | 04:12:09.078Z | 20–65 |
| KXNBAWINS-27DEN | 9 | 04:12:09.050Z | 25–65 |

Also found but not screened. **KXNBAWINS for the other 24 teams.** I read the six teams with 65+/70+ rungs, the
ones that nest into MOSTWINS. The other 24 are within-team ladders only, and the six I read show the pattern.
**KXNBASTATAVG** (PPG/RPG/APG/3PG): search shows one threshold per player (e.g. `KXNBASTATAVG-27PPG-THERRO11-21P7`),
so there is no ladder to check, and no other series implies it. **KXNBASTATLEADER** and **KXNBARECORD** pick
winners; they are not thresholds. Search fetched_at 04:10:59Z–04:12:14Z.

## Implications and their rules quotes (by family)

| family | implication | rules text (quoted) | scope match |
|---|---|---|---|
| SPECIALS ladders (PTS, STL, REB, 3PT) | k_hi+ ⇒ k_lo+ | "If any player records 65+ points in any individual game during the 2026-27 Pro Basketball regular season, then the market resolves to Yes." (same template per rung; "The Pro Basketball Cup Championship Game does not count as a regular season game.") | same event, identical template |
| GAME HIGH SCORE ladder | ≥hi total ⇒ ≥lo total | "If there is a game (including overtime) with at least 305 total points scored in the 2026-27 Pro Basketball regular season…"; "Only regular season games count. Preseason, playoffs (including the Play-In Tournament), the All-Star Game, and the NBA Cup Championship game are excluded." | same event |
| PHS ANY ladder | ≥hi ⇒ ≥lo | "If any player in Pro Basketball scores at least 64 points in any game (including overtime) in the 2026-27 Pro Basketball regular season…" + same exclusions as above | same event |
| SPECIALS PTS × PHS ANY (cross) | specials a+ ⇒ PHS b+ for a ≥ b, and PHS b+ ⇒ specials a+ for b ≥ a | as quoted in the two rows above | Both are 2026-27 regular season with the Cup final excluded. Settlement sources are the same: NBA + ESPN. Caveat: the specials text does not say "including overtime". It says "any individual game", and its only OT carve-out is for quarter-specific markets. I count the pair, but the PM should note that wording difference. Close times differ (specials 2027-05-08, PHS 2027-07-07); the event window is the same. |
| WIN STREAK ladder | ≥hi ⇒ ≥lo | "If any team in Pro Basketball records a win streak of at least 18 consecutive games in the 2026-27 Pro Basketball regular season…" | same event |
| MOST WINS ladder | ≥hi ⇒ ≥lo | "If any Pro Basketball team wins at least 67 games in the 2026-27 Pro Basketball regular season…" | same event |
| team WINS ladders | ≥hi ⇒ ≥lo | "If the San Antonio Pro Basketball team wins at least 65 games in the 2026-27 regular season…" | same event |
| TEAM WINS × MOST WINS (cross) | team k+ ⇒ some team m+ for k ≥ m | the two quotes above | Both say "regular season". Neither mentions the Cup final (it does not count in standings). Sources are the same. Counted. |
| 5x5 ⊂ STL5BLK5 | "5+ points, 5+ rebounds, 5+ assists, 5+ steals, and 5+ blocks" ⇒ "5+ steals and 5+ blocks" | both specials templates | same event |
| Doncic 55+ ⊂ any 55+ (PHS ANY, SPECIALS PTS55) | "If Luka Dončić scores at least 55 points in any game (including overtime) in the 2026-27 Pro Basketball regular season…" | same as PHS | unquotable: neither superset has a YES ask |

Pairs looked for but not available:
- **PTS503D** ("50+ points and a triple-double") ⊂ "any player 50+": no any-player 50+ rung exists in any series.
  The per-player 50+ rungs (Maxey, Curry, Tatum, Edwards) are not supersets.
- **STL5BLK5** ⊂ "5+ steals" / "5+ blocks": neither market exists.
- **KXNBA4D** implies no listed market. 10 in four categories does not give 5 in the fifth, so 4D does not imply 5x5.
- **STLBLK15** is implied by no listed market. STL10 alone does not reach 15 combined, and STL5BLK5 reaches only 10.
- **OREB15** does not imply REB25.
- **GAME HIGH SCORE** has no other combined-points season rung in any series found.

## Decided / settle-lag rungs (listed, not ours)

- `KXNBAGAMESPECIALS-27-PTS55` YES bid 0.95 × 200, no ask, last 0.99 (04:10:49.585Z). `KXNBAPLAYERHIGHSCORE-27ANY-55`
  shows the same 0.95 × 200 with no ask (04:11:04.719Z). Both look decided: someone has apparently already had a 55+
  game, while 58+ still trades at 0.81/0.90. I have not checked that against a box score.
- Low win-total rungs bid 0.96–0.99 with no YES ask: SAS-25 0.99, SAS-30 0.98, OKC-25 0.98, LAL-20 0.98, and others
  at 0.97. These are near-certain but not decided this early in December, and they are one-sided, so they cannot be
  checked.

## Odd

1. **The cross-series twins carry identical quotes.** SPEC-PTS70 and PHSANY-70 are both 0.20 bid / 0.28 ask.
   SPEC-PTS55 and PHSANY-55 are both 0.95 bid with no ask. Cross-series rungs at nearly the same threshold
   (SPEC-80 vs PHSANY-79, SPEC-65 vs PHSANY-64, SPEC-60 vs PHSANY-61) sit 6–12c apart, a spread width. That looks
   like one maker quoting both series with 8–9c spreads. This is consistent with LESSONS 12-14, which says identity
   breaks across series only when the quoters differ; here they appear to be the same.
2. **Bid inversions that cannot be locked.** On several team ladders the higher rung bids above the lower one,
   and the lower rung has no YES ask:
   - BOS-35 0.97 > BOS-30 0.88; BOS-50 0.84 > BOS-45 0.80
   - LAL-35 0.96 > LAL-30 0.90
   - DET-35 0.96 > DET-30 0.88
   - DEN-35 0.93 > DEN-30 0.88
   - SAS-45 0.97 > SAS-40 0.94

   A taker lock needs the lower rung's ask, and there is none. A maker could post a YES bid on the lower rung below
   the higher rung's bid and then hit that bid. That is a resting-order idea with fill risk, not a lock, and the sizes
   are 5–74 contracts.
3. **Ask inversions on one-sided "NO-only" books.** MOSTWINS: 70+ ask 0.73 and 72+ ask 0.53 are both above 67+
   ask 0.20. WINSTREAK: 20+ ask 0.94, 22+ ask 0.89 and 26+ ask 0.96 are all above 18+ ask 0.24. None of these rungs
   has a YES bid, so these are stale NO bids (0.04–0.47), not tradable incoherence. A taker would have to sell the
   higher rung, which needs a bid.
4. **The SAS/BOS books share identical resting YES bid ladders**, the same price × size on different markets:
   0.35 × 1783, 0.49 × 1273, 0.20 × 3121, 0.12 × 500, 0.03 × 2500. They appear on SAS-45, SAS-35, SAS-30, BOS-25,
   BOS-20 and BOS-35, and the NO side of SPEC-PTS80 and PHSANY-79 carries 0.12 × 500 and 0.03 × 2500 as well.
   This looks like one participant's standing stub bids across many markets.
5. **Per-player high-score rungs are abandoned.** Most have YES bid 0.01, no ask, and last trades of 0.75–0.99
   (e.g. Curry 50+ last 0.99, Doncic 55+ last 0.75). Six have no quote at all (Jokić, Durant, Booker, Knueppel,
   Peterson, Dybantsa). The only one with an ask is LeBron 45+, at 0.71 × 500 with no bid.
6. **SAS-65 bids 0.26 while "any team 65+" (MW-65) bids 0.18.** The subset bids above the superset. The superset's
   0.38 ask still covers it, so gross is −12c.

## Counts by family (quotable checks)

| family | quotable | best gross c |
|---|---|---|
| SPECIALS PTS ladder | 6 | −23 |
| SPECIALS REB / 3PT / 5x5⊂STL5BLK5 | 1 / 1 / 1 | −89 / −54 / −39 |
| GAME HIGH SCORE | 10 | −16 |
| PHS ANY ladder | 36 | −9 |
| SPECIALS PTS → PHS ANY | 17 | −6 |
| PHS ANY → SPECIALS PTS | 20 | −8 |
| WINS SAS / BOS / DEN / OKC / DET / LAL | 24 / 20 / 15 / 6 / 10 / 10 | −2 / −2 / −11 / −13 / −18 / −19 |
| TEAM WINS → MOST WINS | 6 | −12 |
| WIN STREAK, MOST WINS ladder, SPECIALS STL, Doncic→ANY | 0 | one-sided |

## Every quotable check (183), best first

A is the subset (buy NO at 1 − bid A), B is the superset (buy YES at ask B). Sizes are the displayed size at that
best level from the event read; the top rows were confirmed by order book. Abbreviations: SPEC- = KXNBAGAMESPECIALS-27-,
PHSANY- = KXNBAPLAYERHIGHSCORE-27ANY-, GHS- = KXNBAGAMEHIGHSCORE-27-, MW- = KXNBAMOSTWINS-27-, W- = KXNBAWINS-27.
Fetched_at per leg is the event's, from the table above.

| # | family | A (subset: buy NO) | B (superset: buy YES) | bid A | ask B | gross c | net c | size bidA / askB |
|---|---|---|---|---|---|---|---|---|
| 1 | WINS BOS | W-BOS-25 | W-BOS-20 | 0.97 | 0.99 | -2 | -2.28 | 5 / 28.66 |
| 2 | WINS BOS | W-BOS-35 | W-BOS-20 | 0.97 | 0.99 | -2 | -2.28 | 5 / 28.66 |
| 3 | WINS SAS | W-SAS-35 | W-SAS-30 | 0.97 | 0.99 | -2 | -2.28 | 74 / 1.09 |
| 4 | WINS SAS | W-SAS-45 | W-SAS-30 | 0.97 | 0.99 | -2 | -2.28 | 60.01 / 1.09 |
| 5 | WINS SAS | W-SAS-45 | W-SAS-40 | 0.97 | 0.99 | -2 | -2.28 | 60.01 / 25.87 |
| 6 | WINS BOS | W-BOS-40 | W-BOS-20 | 0.94 | 0.99 | -5 | -5.47 | 125 / 28.66 |
| 7 | WINS SAS | W-SAS-40 | W-SAS-30 | 0.94 | 0.99 | -5 | -5.47 | 128.7 / 1.09 |
| 8 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-79 | 0.05 | 0.11 | -6 | -7.03 | 5 / 5 |
| 9 | WINS SAS | W-SAS-50 | W-SAS-30 | 0.93 | 0.99 | -6 | -6.53 | 125 / 1.09 |
| 10 | WINS SAS | W-SAS-50 | W-SAS-40 | 0.93 | 0.99 | -6 | -6.53 | 125 / 25.87 |
| 11 | SPECIALS PTS x PHS ANY | SPEC-PTS65 | PHSANY-64 | 0.44 | 0.51 | -7 | -10.48 | 5 / 5 |
| 12 | PHS ANY x SPECIALS PTS | PHSANY-70 | SPEC-PTS70 | 0.20 | 0.28 | -8 | -10.54 | 1 / 200 |
| 13 | SPECIALS PTS x PHS ANY | SPEC-PTS70 | PHSANY-70 | 0.20 | 0.28 | -8 | -10.54 | 5 / 5 |
| 14 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-79 | 0.02 | 0.11 | -9 | -9.83 | 5 / 5 |
| 15 | WINS SAS | W-SAS-55 | W-SAS-50 | 0.86 | 0.95 | -9 | -10.19 | 4.25 / 0.05 |
| 16 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-76 | 0.05 | 0.15 | -10 | -11.24 | 5 / 5 |
| 17 | PHS ANY x SPECIALS PTS | PHSANY-82 | SPEC-PTS80 | 0.02 | 0.13 | -11 | -11.94 | 5 / 200 |
| 18 | WINS BOS | W-BOS-30 | W-BOS-20 | 0.88 | 0.99 | -11 | -11.81 | 40 / 28.66 |
| 19 | WINS DEN | W-DEN-60 | W-DEN-55 | 0.02 | 0.13 | -11 | -11.94 | 1 / 3 |
| 20 | PHS ANY x SPECIALS PTS | PHSANY-61 | SPEC-PTS60 | 0.62 | 0.74 | -12 | -15.00 | 200 / 200 |
| 21 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-76 | 0.03 | 0.15 | -12 | -13.11 | 200 / 5 |
| 22 | TEAM WINS x MOST WINS | W-SAS-65 | MW-65 | 0.26 | 0.38 | -12 | -15.00 | 820.11 / 5 |
| 23 | TEAM WINS x MOST WINS | W-SAS-70 | MW-67 | 0.08 | 0.20 | -12 | -13.64 | 10 / 8 |
| 24 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-73 | 0.07 | 0.20 | -13 | -14.58 | 100 / 5 |
| 25 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-76 | 0.02 | 0.15 | -13 | -14.04 | 5 / 5 |
| 26 | WINS OKC | W-OKC-60 | W-OKC-55 | 0.01 | 0.14 | -13 | -13.92 | 222.79 / 12.32 |
| 27 | WINS SAS | W-SAS-55 | W-SAS-30 | 0.86 | 0.99 | -13 | -13.92 | 4.25 / 1.09 |
| 28 | WINS SAS | W-SAS-55 | W-SAS-40 | 0.86 | 0.99 | -13 | -13.92 | 4.25 / 25.87 |
| 29 | WINS BOS | W-BOS-50 | W-BOS-40 | 0.84 | 0.98 | -14 | -15.09 | 16.65 / 8.48 |
| 30 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-73 | 0.05 | 0.20 | -15 | -16.46 | 5 / 5 |
| 31 | WINS BOS | W-BOS-50 | W-BOS-20 | 0.84 | 0.99 | -15 | -16.02 | 16.65 / 28.66 |
| 32 | GAME HIGH SCORE | GHS-320 | GHS-315 | 0.04 | 0.20 | -16 | -17.39 | 200 / 200 |
| 33 | PHS ANY x SPECIALS PTS | PHSANY-73 | SPEC-PTS70 | 0.12 | 0.28 | -16 | -18.16 | 200 / 200 |
| 34 | PLAYER HIGH SCORE ANY | PHSANY-73 | PHSANY-70 | 0.12 | 0.28 | -16 | -18.16 | 200 / 5 |
| 35 | PLAYER HIGH SCORE ANY | PHSANY-70 | PHSANY-67 | 0.20 | 0.37 | -17 | -19.76 | 1 / 10 |
| 36 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-73 | 0.03 | 0.20 | -17 | -18.33 | 200 / 5 |
| 37 | SPECIALS PTS x PHS ANY | SPEC-PTS70 | PHSANY-67 | 0.20 | 0.37 | -17 | -19.76 | 5 / 10 |
| 38 | WINS BOS | W-BOS-65 | W-BOS-60 | 0.05 | 0.22 | -17 | -18.55 | 15.99 / 2 |
| 39 | WINS DEN | W-DEN-40 | W-DEN-35 | 0.79 | 0.96 | -17 | -18.44 | 142 / 5000 |
| 40 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-73 | 0.02 | 0.20 | -18 | -19.26 | 5 / 5 |
| 41 | WINS BOS | W-BOS-45 | W-BOS-40 | 0.80 | 0.98 | -18 | -19.26 | 40 / 8.48 |
| 42 | WINS DET | W-DET-45 | W-DET-40 | 0.78 | 0.96 | -18 | -19.48 | 7.36 / 5.15 |
| 43 | GAME HIGH SCORE | GHS-315 | GHS-310 | 0.11 | 0.30 | -19 | -21.16 | 200 / 200 |
| 44 | WINS BOS | W-BOS-45 | W-BOS-20 | 0.80 | 0.99 | -19 | -20.19 | 40 / 28.66 |
| 45 | WINS LAL | W-LAL-65 | W-LAL-60 | 0.01 | 0.20 | -19 | -20.19 | 20 / 250 |
| 46 | WINS DET | W-DET-60 | W-DET-55 | 0.09 | 0.29 | -20 | -22.03 | 1 / 19 |
| 47 | WINS SAS | W-SAS-70 | W-SAS-65 | 0.08 | 0.28 | -20 | -21.94 | 10 / 14 |
| 48 | PHS ANY x SPECIALS PTS | PHSANY-76 | SPEC-PTS70 | 0.07 | 0.28 | -21 | -22.88 | 100 / 200 |
| 49 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-70 | 0.07 | 0.28 | -21 | -22.88 | 100 / 5 |
| 50 | GAME HIGH SCORE | GHS-310 | GHS-305 | 0.21 | 0.43 | -22 | -24.89 | 200 / 200 |
| 51 | WINS SAS | W-SAS-60 | W-SAS-55 | 0.65 | 0.87 | -22 | -24.40 | 18.31 / 13.77 |
| 52 | PHS ANY x SPECIALS PTS | PHSANY-67 | SPEC-PTS65 | 0.28 | 0.51 | -23 | -26.17 | 100 / 10 |
| 53 | PLAYER HIGH SCORE ANY | PHSANY-67 | PHSANY-64 | 0.28 | 0.51 | -23 | -26.17 | 100 / 5 |
| 54 | SPECIALS PTS | SPEC-PTS80 | SPEC-PTS70 | 0.05 | 0.28 | -23 | -24.76 | 5 / 200 |
| 55 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-70 | 0.05 | 0.28 | -23 | -24.76 | 5 / 5 |
| 56 | SPECIALS PTS x PHS ANY | SPEC-PTS60 | PHSANY-58 | 0.66 | 0.90 | -24 | -26.21 | 5 / 100 |
| 57 | WINS LAL | W-LAL-60 | W-LAL-55 | 0.17 | 0.41 | -24 | -26.69 | 27.84 / 7 |
| 58 | PHS ANY x SPECIALS PTS | PHSANY-79 | SPEC-PTS70 | 0.03 | 0.28 | -25 | -26.63 | 200 / 200 |
| 59 | PLAYER HIGH SCORE ANY | PHSANY-73 | PHSANY-67 | 0.12 | 0.37 | -25 | -27.38 | 200 / 10 |
| 60 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-70 | 0.03 | 0.28 | -25 | -26.63 | 200 / 5 |
| 61 | WINS DEN | W-DEN-55 | W-DEN-50 | 0.08 | 0.33 | -25 | -27.07 | 16 / 131.36 |
| 62 | WINS LAL | W-LAL-50 | W-LAL-45 | 0.64 | 0.89 | -25 | -27.31 | 207.02 / 14 |
| 63 | GAME HIGH SCORE | GHS-320 | GHS-310 | 0.04 | 0.30 | -26 | -27.74 | 200 / 200 |
| 64 | PHS ANY x SPECIALS PTS | PHSANY-82 | SPEC-PTS70 | 0.02 | 0.28 | -26 | -27.56 | 5 / 200 |
| 65 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-70 | 0.02 | 0.28 | -26 | -27.56 | 5 / 5 |
| 66 | SPECIALS PTS x PHS ANY | SPEC-PTS65 | PHSANY-61 | 0.44 | 0.71 | -27 | -30.18 | 5 / 200 |
| 67 | WINS DET | W-DET-50 | W-DET-45 | 0.56 | 0.83 | -27 | -29.72 | 1.99 / 84.26 |
| 68 | GAME HIGH SCORE | GHS-305 | GHS-300 | 0.34 | 0.62 | -28 | -31.23 | 200 / 100 |
| 69 | PLAYER HIGH SCORE ANY | PHSANY-61 | PHSANY-58 | 0.62 | 0.90 | -28 | -30.28 | 200 / 100 |
| 70 | WINS DEN | W-DEN-45 | W-DEN-40 | 0.60 | 0.88 | -28 | -30.42 | 14 / 20 |
| 71 | PLAYER HIGH SCORE ANY | PHSANY-64 | PHSANY-61 | 0.42 | 0.71 | -29 | -32.16 | 200 / 200 |
| 72 | WINS BOS | W-BOS-55 | W-BOS-50 | 0.57 | 0.86 | -29 | -31.57 | 51.83 / 40 |
| 73 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-67 | 0.07 | 0.37 | -30 | -32.10 | 100 / 10 |
| 74 | SPECIALS PTS | SPEC-PTS65 | SPEC-PTS60 | 0.44 | 0.74 | -30 | -33.08 | 5 / 200 |
| 75 | TEAM WINS x MOST WINS | W-SAS-70 | MW-65 | 0.08 | 0.38 | -30 | -32.17 | 10 / 5 |
| 76 | WINS SAS | W-SAS-60 | W-SAS-50 | 0.65 | 0.95 | -30 | -31.94 | 18.31 / 0.05 |
| 77 | PHS ANY x SPECIALS PTS | PHSANY-70 | SPEC-PTS65 | 0.20 | 0.51 | -31 | -33.87 | 1 / 10 |
| 78 | PLAYER HIGH SCORE ANY | PHSANY-70 | PHSANY-64 | 0.20 | 0.51 | -31 | -33.87 | 1 / 5 |
| 79 | SPECIALS PTS | SPEC-PTS70 | SPEC-PTS65 | 0.20 | 0.51 | -31 | -33.87 | 5 / 10 |
| 80 | SPECIALS PTS x PHS ANY | SPEC-PTS70 | PHSANY-64 | 0.20 | 0.51 | -31 | -33.87 | 5 / 5 |
| 81 | WINS DEN | W-DEN-50 | W-DEN-45 | 0.30 | 0.61 | -31 | -34.14 | 14 / 46.39 |
| 82 | WINS DEN | W-DEN-60 | W-DEN-50 | 0.02 | 0.33 | -31 | -32.69 | 1 / 131.36 |
| 83 | WINS OKC | W-OKC-55 | W-OKC-50 | 0.13 | 0.44 | -31 | -33.53 | 6.82 / 452 |
| 84 | GAME HIGH SCORE | GHS-315 | GHS-305 | 0.11 | 0.43 | -32 | -34.41 | 200 / 200 |
| 85 | PHS ANY x SPECIALS PTS | PHSANY-64 | SPEC-PTS60 | 0.42 | 0.74 | -32 | -35.06 | 200 / 200 |
| 86 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-67 | 0.05 | 0.37 | -32 | -33.98 | 5 / 10 |
| 87 | TEAM WINS x MOST WINS | W-BOS-65 | MW-65 | 0.05 | 0.38 | -33 | -34.99 | 15.99 / 5 |
| 88 | WINS DET | W-DET-55 | W-DET-50 | 0.24 | 0.57 | -33 | -36.00 | 38.1 / 39 |
| 89 | WINS LAL | W-LAL-55 | W-LAL-50 | 0.36 | 0.69 | -33 | -36.12 | 14 / 114 |
| 90 | WINS OKC | W-OKC-50 | W-OKC-45 | 0.41 | 0.74 | -33 | -36.05 | 84 / 10.51 |
| 91 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-67 | 0.03 | 0.37 | -34 | -35.85 | 200 / 10 |
| 92 | WINS SAS | W-SAS-60 | W-SAS-30 | 0.65 | 0.99 | -34 | -35.67 | 18.31 / 1.09 |
| 93 | WINS SAS | W-SAS-60 | W-SAS-40 | 0.65 | 0.99 | -34 | -35.67 | 18.31 / 25.87 |
| 94 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-67 | 0.02 | 0.37 | -35 | -36.78 | 5 / 10 |
| 95 | WINS DEN | W-DEN-45 | W-DEN-35 | 0.60 | 0.96 | -36 | -37.95 | 14 / 5000 |
| 96 | TEAM WINS x MOST WINS | W-LAL-65 | MW-65 | 0.01 | 0.38 | -37 | -38.72 | 20 / 5 |
| 97 | GAME HIGH SCORE | GHS-320 | GHS-305 | 0.04 | 0.43 | -39 | -40.99 | 200 / 200 |
| 98 | PHS ANY x SPECIALS PTS | PHSANY-73 | SPEC-PTS65 | 0.12 | 0.51 | -39 | -41.49 | 200 / 10 |
| 99 | PLAYER HIGH SCORE ANY | PHSANY-73 | PHSANY-64 | 0.12 | 0.51 | -39 | -41.49 | 200 / 5 |
| 100 | SPECIALS 5x5 c STL5BLK5 | SPEC-PTS5REB5AST5STL5BLK5 | SPEC-STL5BLK5 | 0.16 | 0.55 | -39 | -41.69 | 5 / 200 |
| 101 | WINS DET | W-DET-50 | W-DET-40 | 0.56 | 0.96 | -40 | -42.00 | 1.99 / 5.15 |
| 102 | WINS LAL | W-LAL-65 | W-LAL-55 | 0.01 | 0.41 | -40 | -41.77 | 20 / 7 |
| 103 | WINS SAS | W-SAS-65 | W-SAS-60 | 0.26 | 0.66 | -40 | -42.93 | 820.11 / 1070.81 |
| 104 | GAME HIGH SCORE | GHS-310 | GHS-300 | 0.21 | 0.62 | -41 | -43.82 | 200 / 100 |
| 105 | WINS BOS | W-BOS-55 | W-BOS-40 | 0.57 | 0.98 | -41 | -42.86 | 51.83 / 8.48 |
| 106 | WINS BOS | W-BOS-55 | W-BOS-20 | 0.57 | 0.99 | -42 | -43.79 | 51.83 / 28.66 |
| 107 | PLAYER HIGH SCORE ANY | PHSANY-67 | PHSANY-61 | 0.28 | 0.71 | -43 | -45.87 | 100 / 200 |
| 108 | WINS BOS | W-BOS-60 | W-BOS-55 | 0.18 | 0.61 | -43 | -45.71 | 140.88 / 50 |
| 109 | WINS OKC | W-OKC-60 | W-OKC-50 | 0.01 | 0.44 | -43 | -44.80 | 222.79 / 452 |
| 110 | PHS ANY x SPECIALS PTS | PHSANY-76 | SPEC-PTS65 | 0.07 | 0.51 | -44 | -46.21 | 100 / 10 |
| 111 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-64 | 0.07 | 0.51 | -44 | -46.21 | 100 / 5 |
| 112 | PHS ANY x SPECIALS PTS | PHSANY-67 | SPEC-PTS60 | 0.28 | 0.74 | -46 | -48.77 | 100 / 200 |
| 113 | SPECIALS PTS | SPEC-PTS80 | SPEC-PTS65 | 0.05 | 0.51 | -46 | -48.09 | 5 / 10 |
| 114 | SPECIALS PTS x PHS ANY | SPEC-PTS65 | PHSANY-58 | 0.44 | 0.90 | -46 | -48.36 | 5 / 100 |
| 115 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-64 | 0.05 | 0.51 | -46 | -48.09 | 5 / 5 |
| 116 | PHS ANY x SPECIALS PTS | PHSANY-79 | SPEC-PTS65 | 0.03 | 0.51 | -48 | -49.96 | 200 / 10 |
| 117 | PLAYER HIGH SCORE ANY | PHSANY-64 | PHSANY-58 | 0.42 | 0.90 | -48 | -50.34 | 200 / 100 |
| 118 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-64 | 0.03 | 0.51 | -48 | -49.96 | 200 / 5 |
| 119 | WINS DET | W-DET-60 | W-DET-50 | 0.09 | 0.57 | -48 | -50.30 | 1 / 39 |
| 120 | PHS ANY x SPECIALS PTS | PHSANY-82 | SPEC-PTS65 | 0.02 | 0.51 | -49 | -50.89 | 5 / 10 |
| 121 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-64 | 0.02 | 0.51 | -49 | -50.89 | 5 / 5 |
| 122 | GAME HIGH SCORE | GHS-315 | GHS-300 | 0.11 | 0.62 | -51 | -53.34 | 200 / 100 |
| 123 | PLAYER HIGH SCORE ANY | PHSANY-70 | PHSANY-61 | 0.20 | 0.71 | -51 | -53.57 | 1 / 200 |
| 124 | SPECIALS PTS x PHS ANY | SPEC-PTS70 | PHSANY-61 | 0.20 | 0.71 | -51 | -53.57 | 5 / 200 |
| 125 | WINS LAL | W-LAL-60 | W-LAL-50 | 0.17 | 0.69 | -52 | -54.49 | 27.84 / 114 |
| 126 | WINS DEN | W-DEN-55 | W-DEN-45 | 0.08 | 0.61 | -53 | -55.19 | 16 / 46.39 |
| 127 | WINS LAL | W-LAL-55 | W-LAL-45 | 0.36 | 0.89 | -53 | -55.31 | 14 / 14 |
| 128 | PHS ANY x SPECIALS PTS | PHSANY-70 | SPEC-PTS60 | 0.20 | 0.74 | -54 | -56.47 | 1 / 200 |
| 129 | SPECIALS 3PT | SPEC-3PT14 | SPEC-3PT12 | 0.07 | 0.61 | -54 | -56.13 | 5 / 5 |
| 130 | SPECIALS PTS | SPEC-PTS70 | SPEC-PTS60 | 0.20 | 0.74 | -54 | -56.47 | 5 / 200 |
| 131 | WINS BOS | W-BOS-65 | W-BOS-55 | 0.05 | 0.61 | -56 | -58.01 | 15.99 / 50 |
| 132 | GAME HIGH SCORE | GHS-320 | GHS-300 | 0.04 | 0.62 | -58 | -59.92 | 200 / 100 |
| 133 | WINS DEN | W-DEN-50 | W-DEN-40 | 0.30 | 0.88 | -58 | -60.21 | 14 / 20 |
| 134 | WINS SAS | W-SAS-70 | W-SAS-60 | 0.08 | 0.66 | -58 | -60.10 | 10 / 1070.81 |
| 135 | PLAYER HIGH SCORE ANY | PHSANY-73 | PHSANY-61 | 0.12 | 0.71 | -59 | -61.19 | 200 / 200 |
| 136 | WINS DEN | W-DEN-60 | W-DEN-45 | 0.02 | 0.61 | -59 | -60.81 | 1 / 46.39 |
| 137 | WINS DET | W-DET-55 | W-DET-45 | 0.24 | 0.83 | -59 | -61.27 | 38.1 / 84.26 |
| 138 | WINS OKC | W-OKC-55 | W-OKC-45 | 0.13 | 0.74 | -61 | -63.15 | 6.82 / 10.51 |
| 139 | WINS SAS | W-SAS-65 | W-SAS-55 | 0.26 | 0.87 | -61 | -63.15 | 820.11 / 13.77 |
| 140 | PHS ANY x SPECIALS PTS | PHSANY-73 | SPEC-PTS60 | 0.12 | 0.74 | -62 | -64.09 | 200 / 200 |
| 141 | PLAYER HIGH SCORE ANY | PHSANY-67 | PHSANY-58 | 0.28 | 0.90 | -62 | -64.05 | 100 / 100 |
| 142 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-61 | 0.07 | 0.71 | -64 | -65.91 | 100 / 200 |
| 143 | TEAM WINS x MOST WINS | W-SAS-70 | MW-70 | 0.08 | 0.73 | -65 | -66.90 | 10 / 2000 |
| 144 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-61 | 0.05 | 0.71 | -66 | -67.79 | 5 / 200 |
| 145 | WINS DEN | W-DEN-50 | W-DEN-35 | 0.30 | 0.96 | -66 | -67.74 | 14 / 5000 |
| 146 | PHS ANY x SPECIALS PTS | PHSANY-76 | SPEC-PTS60 | 0.07 | 0.74 | -67 | -68.81 | 100 / 200 |
| 147 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-61 | 0.03 | 0.71 | -68 | -69.66 | 200 / 200 |
| 148 | WINS BOS | W-BOS-60 | W-BOS-50 | 0.18 | 0.86 | -68 | -69.89 | 140.88 / 40 |
| 149 | WINS LAL | W-LAL-65 | W-LAL-50 | 0.01 | 0.69 | -68 | -69.57 | 20 / 114 |
| 150 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-61 | 0.02 | 0.71 | -69 | -70.59 | 5 / 200 |
| 151 | SPECIALS PTS | SPEC-PTS80 | SPEC-PTS60 | 0.05 | 0.74 | -69 | -70.69 | 5 / 200 |
| 152 | WINS SAS | W-SAS-65 | W-SAS-50 | 0.26 | 0.95 | -69 | -70.69 | 820.11 / 0.05 |
| 153 | PLAYER HIGH SCORE ANY | PHSANY-70 | PHSANY-58 | 0.20 | 0.90 | -70 | -71.75 | 1 / 100 |
| 154 | SPECIALS PTS x PHS ANY | SPEC-PTS70 | PHSANY-58 | 0.20 | 0.90 | -70 | -71.75 | 5 / 100 |
| 155 | PHS ANY x SPECIALS PTS | PHSANY-79 | SPEC-PTS60 | 0.03 | 0.74 | -71 | -72.56 | 200 / 200 |
| 156 | PHS ANY x SPECIALS PTS | PHSANY-82 | SPEC-PTS60 | 0.02 | 0.74 | -72 | -73.49 | 5 / 200 |
| 157 | WINS DET | W-DET-55 | W-DET-40 | 0.24 | 0.96 | -72 | -73.55 | 38.1 / 5.15 |
| 158 | WINS LAL | W-LAL-60 | W-LAL-45 | 0.17 | 0.89 | -72 | -73.68 | 27.84 / 14 |
| 159 | WINS OKC | W-OKC-60 | W-OKC-45 | 0.01 | 0.74 | -73 | -74.42 | 222.79 / 10.51 |
| 160 | WINS SAS | W-SAS-65 | W-SAS-30 | 0.26 | 0.99 | -73 | -74.42 | 820.11 / 1.09 |
| 161 | WINS SAS | W-SAS-65 | W-SAS-40 | 0.26 | 0.99 | -73 | -74.42 | 820.11 / 25.87 |
| 162 | WINS DET | W-DET-60 | W-DET-45 | 0.09 | 0.83 | -74 | -75.57 | 1 / 84.26 |
| 163 | PLAYER HIGH SCORE ANY | PHSANY-73 | PHSANY-58 | 0.12 | 0.90 | -78 | -79.37 | 200 / 100 |
| 164 | WINS SAS | W-SAS-70 | W-SAS-55 | 0.08 | 0.87 | -79 | -80.32 | 10 / 13.77 |
| 165 | WINS BOS | W-BOS-60 | W-BOS-40 | 0.18 | 0.98 | -80 | -81.18 | 140.88 / 8.48 |
| 166 | WINS DEN | W-DEN-55 | W-DEN-40 | 0.08 | 0.88 | -80 | -81.26 | 16 / 20 |
| 167 | WINS BOS | W-BOS-60 | W-BOS-20 | 0.18 | 0.99 | -81 | -82.11 | 140.88 / 28.66 |
| 168 | WINS BOS | W-BOS-65 | W-BOS-50 | 0.05 | 0.86 | -81 | -82.19 | 15.99 / 40 |
| 169 | PLAYER HIGH SCORE ANY | PHSANY-76 | PHSANY-58 | 0.07 | 0.90 | -83 | -84.09 | 100 / 100 |
| 170 | SPECIALS PTS x PHS ANY | SPEC-PTS80 | PHSANY-58 | 0.05 | 0.90 | -85 | -85.97 | 5 / 100 |
| 171 | WINS DEN | W-DEN-60 | W-DEN-40 | 0.02 | 0.88 | -86 | -86.88 | 1 / 20 |
| 172 | PLAYER HIGH SCORE ANY | PHSANY-79 | PHSANY-58 | 0.03 | 0.90 | -87 | -87.84 | 200 / 100 |
| 173 | WINS DET | W-DET-60 | W-DET-40 | 0.09 | 0.96 | -87 | -87.85 | 1 / 5.15 |
| 174 | WINS SAS | W-SAS-70 | W-SAS-50 | 0.08 | 0.95 | -87 | -87.86 | 10 / 0.05 |
| 175 | PLAYER HIGH SCORE ANY | PHSANY-82 | PHSANY-58 | 0.02 | 0.90 | -88 | -88.77 | 5 / 100 |
| 176 | WINS DEN | W-DEN-55 | W-DEN-35 | 0.08 | 0.96 | -88 | -88.79 | 16 / 5000 |
| 177 | WINS LAL | W-LAL-65 | W-LAL-45 | 0.01 | 0.89 | -88 | -88.76 | 20 / 14 |
| 178 | SPECIALS REB | SPEC-REB30 | SPEC-REB25 | 0.07 | 0.96 | -89 | -89.73 | 5 / 200 |
| 179 | WINS SAS | W-SAS-70 | W-SAS-30 | 0.08 | 0.99 | -91 | -91.59 | 10 / 1.09 |
| 180 | WINS SAS | W-SAS-70 | W-SAS-40 | 0.08 | 0.99 | -91 | -91.59 | 10 / 25.87 |
| 181 | WINS BOS | W-BOS-65 | W-BOS-40 | 0.05 | 0.98 | -93 | -93.48 | 15.99 / 8.48 |
| 182 | WINS BOS | W-BOS-65 | W-BOS-20 | 0.05 | 0.99 | -94 | -94.41 | 15.99 / 28.66 |
| 183 | WINS DEN | W-DEN-60 | W-DEN-35 | 0.02 | 0.96 | -94 | -94.41 | 1 / 5000 |

## Unquotable checks (260), by reason

The remaining checks are not priced, either because the subset has no YES bid (so there is no NO to buy at
1 − bid) or because the superset has no YES ask.
- Win-total ladders: 176. In 142 the lower rung has no YES ask (BOS 25, LAL 35, DET 26, SAS 21, OKC 22, DEN 13).
  In 20 a high rung has no YES bid (OKC 70/65, DET 65, DEN 65). In 14 both legs are missing.
- PHS ANY ladder: 19. ANY-55 has no ask; ANY-85 has no bid.
- SPECIALS × PHS cross: 20. PTS55 and ANY-55 have no ask; ANY-85 has no bid.
- WIN STREAK: 21. Only 14+ has a YES bid.
- MOST WINS: 6. Only 65+ has a YES bid.
- TEAM WINS × MOST WINS: 6. OKC-70/65, DET-65 and DEN-65 have no YES bid.
- GAME HIGH SCORE: 5. 325+ has no bid.
- SPECIALS PTS: 4. PTS55 has no ask.
- SPECIALS STL10 ⊂ STL8: 1. STL10 has no bid.
- Doncic 55+ ⊂ ANY-55 / SPEC-PTS55: 2. Neither superset has an ask.
