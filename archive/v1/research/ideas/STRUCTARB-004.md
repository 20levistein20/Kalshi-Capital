---
id: STRUCTARB-004
title: Cross-event implication chains in season-long futures (title ⊂ conference ⊂ playoffs; division ⊂ playoffs; KXSB ≡ stage-of-elimination "Championship Winner") — measured, no edge at snapshot
family: structarb
mandate: P8
author: "Researcher (research_daily 2026-12-10)"
status: open
claimed_by: null
created: 2026-12-10
---

## Hypothesis
Kalshi lists a team's season-long futures as separate events in separate series. Under the rules
these nest strictly, as A ⊂ B, so P(A) ≤ P(B) must hold.
- NFL: wins KXSB ⊂ wins KXNFLAFCCHAMP or KXNFLNFCCHAMP ⊂ is a KXNFLPLAYOFF qualifier. Also wins
  the division (KXNFLNFCNORTH etc.) ⊂ KXNFLPLAYOFF.
- NBA: KXNBA ⊂ KXNBAWEST or KXNBAEAST ⊂ KXNBAWCFQUAL or ECF ⊂ KXNBAPLAYOFF.

Whenever YES bid(A) > YES ask(B), buying YES B and NO A pays at least $1 in every outcome.

Kalshi also lists the same proposition twice, so some pairs are near-equalities rather than nested sets:
- KXSB-27-CHI ≡ KXNFLSTAGEOFELIM-27CHI-FW.
- Conference champion = FW + FL in the stage-of-elimination event.
- KXNFLPLAYOFF = 1 − STAGEOFELIM-REG.

These are the only pairs whose natural gap is near zero.

**Finding (snapshot 2026-12-10 00:51–00:54 UTC): no edge.**
- **Strict implications.** 54 two-sided pairs checked; 0 violations. The best was −2c: 1c-floor longshots,
  NE, GB and PIT KXSB vs their conference. The median gap was −7c for KXSB vs conference and −80c for
  conference vs playoffs.
- **Equivalence pairs.** 6 checked, with 3 sitting at exactly 0c. Each thin book's touch was pegged to
  the deep book's opposite touch, which nets −1.5c to −2.6c after fees. None crossed.
- **Why strict implications cannot plausibly violate.** The natural gap is P(B)·(1 − P(A|B)). Examples:
  - P(win title | reach the Super Bowl) is far below 1. KXSB-SF 0.23/0.24 vs NFC-SF 0.38/0.39.
  - Most playoff teams are nowhere near winning their conference. NFC-CHI 0.19/0.21 vs PLAYOFF-CHI 0.98/0.99.
  - So a violation needs one book to be stale by 10c to 80c while the other is current. That is far
    larger than one regular-season result moves these books.

The only tight relations are the equivalence pairs, and someone already holds them at the boundary.

## Mechanism (why the edge exists and who is on the other side)
- **Who would be on the other side.** The thin book's quoter. The KXSB and NBA-champion books are deep:
  1c spreads, hundreds of thousands to millions of contracts at the touch, open interest of 0.5M to 13M
  per team. The conference books are deep too. KXNFLPLAYOFF is thinner: 4 to 20k at the touch.
  KXNFLSTAGEOFELIM is very thin: 1 to 1,547 contracts at the touch, open interest of a few hundred to
  12k. A violation would come from the thin book lagging the deep book after a game ends.
- **Why it does not happen in practice.**
  1. *Strict pairs.* The structural gap dwarfs any lag. The closest strict pairs are 1c-floor longshots,
     such as KXSB bid 0.01 vs a conference ask of 0.03. Bids cannot go below 1c, so the gap cannot close.
  2. *Equivalence pairs.* In all three teams checked, one side of the stage-of-elimination FW book sat
     exactly at the KXSB opposite touch:

     | Team | FW (bid/ask) | KXSB (bid/ask) | Pegged leg |
     |---|---|---|---|
     | CHI | 0.12/0.14 | 0.11/0.12 | FW bid 0.12 = KXSB ask 0.12 |
     | SF | 0.24/0.27 | 0.23/0.24 | FW bid 0.24 = KXSB ask 0.24 |
     | BUF | 0.11/0.15 | 0.15/0.16 | FW ask 0.15 = KXSB bid 0.15 |

     This looks like a liquidity provider or arbitrageur quoting the thin book off the deep book. If so,
     the identity is already policed at zero gross, and a taker would pay both fees for nothing.
- **When violations would cluster.** If they exist at all:
  - In the minutes after a game ends, before the thin books requote.
  - At eliminations and clinches, when one series settles early and the other is still trading.

  Settlement is staggered. TEN's playoff, KXSB and AFC markets closed at 21:10:52, 21:13:04 and
  21:13:20Z on 2026-12-07. Its STAGEOFELIM-REG closed at 23:59:46Z. That 2 h 49 m window is a
  settled-fact trade on one book (SETTLELAG family), not a two-leg lock: the other leg has already
  closed.

## Markets and data
- **Series found (all listed and active on 2026-12-10):**
  - NFL: KXSB-27, KXNFLAFCCHAMP-27, KXNFLNFCCHAMP-27, KXNFLPLAYOFF-27, eight division series
    (KXNFLNFCNORTH-27, KXNFLNFCWEST-27, ...), KXNFLSTAGEOFELIM-27<team>, KXNFLSEED, KXNFLDIVISIONQUAL,
    KXNFLPLAYOFFC.
  - NBA: KXNBA-27, KXNBAWEST-27, KXNBAEAST-27, KXNBAWCFQUAL-27, KXNBAPLAYOFF-27, KXNBAPLAYIN-27EAST.
  - NHL: KXNHLPLAYOFF-27, KXNHLWEST-27. Listed but not snapshotted; no claim is made about them.
- **Rules check (strictness):**
  - **KXSB ⊂ conference champion.** "If X wins the 2027 Pro Football Championship" vs "If X wins the
    Pro Football AFC/NFC Championship". The Super Bowl is played between the AFC and NFC champions
    (NBC Sports explainer). Strict.
  - **Conference champion ⊂ KXNFLPLAYOFF.** The rule is "If X is one of the Pro Football playoff
    qualifiers". The 14-team format has 7 teams per conference, and the 4 division winners qualify
    automatically. Strict, and division winner ⊂ KXNFLPLAYOFF is strict as well.
  - **Cancelled games.** If the title game is not played, A resolves NO, which is the leg we are short,
    so the pair is safe. The failure case needs A = YES and B = NO, which requires a settlement error
    by Kalshi.
  - **NBA, KXNBAPLAYOFF.** The rule is "qualifies for the Pro Basketball Playoffs", with the note
    "Qualifying for the play-in tournament does not count as playoff qualification." Play-in winners
    take the 7 and 8 seeds in the playoffs (SI explainer). So champion ⊂ playoff qualifier holds only
    if Kalshi treats a play-in winner as a playoff qualifier. That is the natural reading, but the
    text does not say it.
    - **Treat this pair as NOT strict until Kalshi's ruling is confirmed in writing.** A 7 or 8 seed
      from the play-in winning the title is exactly the edge case.
    - Champion ⊂ conference champion ⊂ conference-finals qualifier carries no such ambiguity.
  - **Stage of elimination.** The six legs REG/WC/DIV/CONF/FL/FW are mutually exclusive and
    exhaustive by rule. "Regular Season: resolves Yes if the team fails to qualify for the playoffs."
    So FW ≡ KXSB, FW + FL ≡ conference champion, and REG ≡ NOT KXNFLPLAYOFF. These are exact unless
    the series use different settlement sources:
    - STAGEOFELIM: ESPN and nfl.com.
    - KXSB: AP, ESPN and Fox.
    - Conference: nfl.com.
  - **Win-total ladder vs playoffs.** No strict implication: a given win total does not guarantee a
    berth through tiebreakers. Excluded.
- **Settlement dates (expected_expiration_time):**

  | Market | Expected expiration | Lock length |
  |---|---|---|
  | KXNFLPLAYOFF, divisions | 2027-01-11 | — |
  | Conference | 2027-02-08 | — |
  | KXSB | 2027-02-14 (close_time is a 2029-02-13 placeholder) | — |
  | STAGEOFELIM | 2027-02-28 | — |
  | NBA playoff qualifiers | 2027-06-01 | — |
  | NBA conference | 2027-06-30 | — |
  | NBA champion | 2027-07-31 | 7.5 months |

  Exit before expiry:
  - If B settles YES, the NO-A leg can be sold at its bid. The value is 1 + NO bid, which is at least
    the cost, as in `p7_nom_win_coherence`.
  - An eliminated team settles NO in every series within minutes, except STAGEOFELIM, which lags by
    hours (TEN above).
- **Data gap (blocking).** No pod lists these series in `config/fund.json` `universe.series_by_pod`.
  Over all 46 engine snapshots of 2026-12-09/10 (`data/snaps/`), the engine saw only 18 futures tickers,
  all from discovery. KXSB-27 and KXNBA-27 never appeared. A bot would see almost no pairs until
  Engineering adds the series.
- **Clock.** Fast (2 min) if built, because lags would follow game ends. The point is moot given the
  finding.

## Expected edge net of fees and spread, and capacity
**Fee arithmetic.** Profit ≥ yb_A − ya_B − fee(ya_B) − fee(1 − yb_A), with fee = ceil(0.07·C·P·(1−P)) to
the cent per order. KXNBA, KXNFLAFCCHAMP and KXNFLNFCCHAMP carry a maker multiplier of 1 in the fee
schedule, so maker fills are not free here.

| ya_B | yb_A | C | Gross | Fees | Net per contract |
|---|---|---|---|---|---|
| 0.10 | 0.12 | 100 | 2.0c | 1.37c | +0.63c |
| 0.24 | 0.26 | 100 | 2.0c | 2.63c | −0.63c |
| 0.24 | 0.26 | 20 | 2.0c | 2.65c | −0.65c |
| 0.15 | 0.17 | 14 | 2.0c | 1.93c | +0.07c ($0.01 total) |
| 0.97 | 0.99 | 100 | 2.0c | 0.28c | +1.72c |
| 0.12 | 0.13 | 35 | 1.0c | 1.54c | −0.54c |

Equivalence crosses at 0.1 to 0.3 prices need at least 3 to 4c gross for 1c net.

**Snapshot results.**
- **Strict implications.** 0 of 54 two-sided pairs violate. Largest gap −2c. 52 one-sided pairs: no
  bid on A or no ask on B.
- **Equivalences.** 0 of 6 cross. 3 sit at exactly 0c, netting −1.48c (CHI), −2.56c (SF) and −1.80c (BUF)
  at C=100. The displayed size on the thin leg was 35.23, 16.37/78.21 and 14 contracts.

**Capacity, even if a cross appeared.**
- The thin leg is 14 to 1,547 contracts. At 1c net that is at most about $15 per event, and usually
  $0.10 to $0.35.
- **Risk sizing.** `fund/subjects.py` keys these markets as `E:<event>` and has no cross-event
  implication map. `worst_loss` would therefore treat the pair as two independent legs, and each leg's
  full cost counts against the 0.5%-per-market cap: $500 on a $100k pod.
  - A NO-KXSB leg at ~0.88 caps at about 560 contracts.
  - All teams in KXSB-27 are one subject under the 1.5% subject cap.
- **Mark-to-bid.** Longs are marked at the best bid. Both legs of a locked pair, marked at their bids,
  show a paper loss of the two spreads plus fees, until settlement or exit. On STAGEOFELIM, with
  3 to 8c spreads, that is a bot-ladder drawdown risk on a riskless position.

**Expected net edge:** about zero; no violation observed. Capacity is too small to matter even at the
equivalence boundary.

## Kill condition (pre-declared)
Do not seat a bot. Run one measurement, then kill.
- **Measurement.** Take four Kalshi-connector snapshots of the pair set above: KXSB, conference,
  KXNFLPLAYOFF, divisions, and STAGEOFELIM for the 10 teams with a KXSB bid ≥ 0.03. Take each within
  30 minutes of the final whistle of the last Sunday game on 2026-12-13, 12-20, 12-27 and 2027-01-03.
  That is the window where lags should cluster.
- **Kill on 2027-01-04** if the roughly 4 × 110 pair-observations show fewer than 3 instances that
  clear ≥ 1c net of both taker fees at ≥ 10 contracts displayed on both legs, all legs read in one
  snapshot. Kill as well if any instance is found only on a mixed-vintage read: the P8-09 lesson, so
  book only same-snapshot sets.
- **If it survives**, a bot additionally needs all three of the following before seating:
  - An Engineering universe change that adds the series.
  - An implication map in `worst_loss`.
  - A written Kalshi ruling on the NBA play-in question, if NBA pairs are used.

## Risks and failure modes
- **Rules mismatch.** Settlement sources differ: STAGEOFELIM (ESPN and nfl.com), KXSB (AP, ESPN and Fox),
  conference (nfl.com). A forfeited or neutral-site game could be read differently. The NBA play-in
  ambiguity is above. An implication that fails in one edge case is a directional bet, not an arb.
- **Mixed vintage and fake paper edge.** The deep books update on every tick; the thin STAGEOFELIM books
  would be read from summaries. This repeats the P8-09 post-mortem: a cross seen across two vintages is
  not evidence.
- **Collision (P8-09 lesson: one bot owns an identity).** No roster bot hunts cross-event futures
  implications:
  - `p7_nom_win_coherence` does the same thing for awards nominee/winner only, and is not on `fund/roster.json`.
  - P6 bots cover GAME/SPREAD/TOTAL/props only.
  - `p3_monotone_arb` covers crypto and index only.

  However, `p8_mx_basket(_m1)` and `p8_mx_overround_maker` scan every mutually exclusive event in the
  snapshot (`any_series` / focus fallback). They would trade within-event baskets on the same
  KXSB-27, KXNFL*CHAMP-27 and STAGEOFELIM books and consume the same displayed size. KXNFLAFCCHAMP-27
  legs already appear in engine snapshots. A future owner must coordinate with P8's basket bots by
  ticker, not only by identity.
- **Capital lock and evaluation window.** "A book that holds to settlement must settle inside its
  evaluation window" (LESSONS). The KXSB, conference and STAGEOFELIM legs run to February 2027. NBA legs
  run to June or July 2027, well beyond any 21-day bot evaluation.
- **Adjacent identity (not this idea).** KXNFLPLAYOFF-27 is one non-mutually-exclusive event with exactly
  7 qualifiers per conference. Over the open legs, AFC bids summed to 6.91 and asks to 7.04 (KC and BUF
  have no ask, so 1.00 is used). NFC bids summed to 6.95 and asks to 7.12. No arb, and the basket fee
  drag on 13 to 15 legs is several cents. Noted for STRUCTARB-001's owner as an "exactly-k" variant;
  not pursued here.

## Sources (each opened by the author; the reviewer opens them again)
**Web pages**
- [NBC Sports, "How do the 2025-26 NFL playoffs work?"](https://www.nbcsports.com/nfl/news/how-do-the-2025-26-nfl-playoffs-work-teams-first-round-byes-bracket-reseeding)
  - The playoffs have 14 teams, 7 per conference: 4 division winners, which take the top 4 seeds,
    plus 3 wild cards. Only the No. 1 seed gets a bye.
  - The Super Bowl is "a neutral-site matchup between the AFC and NFC champions".
  - Caveat: this describes 2025-26; the 2026-27 format is assumed unchanged.
- [SI, "NBA Play-In Tournament Rules & Format Explained"](https://www.si.com/nba/nba-play-in-tournament-rules-format-explained)
  - Seeds 7 to 10 play in the play-in. "The winner of the No. 7 vs. No. 8 game earns the No. 7 seed in
    the playoff". The loser plays the 9/10 winner for the 8 seed. The top 6 qualify directly.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?)
  - Taker fee is round up(M × 0.07 × C × P × (1−P)); maker fee uses 0.0175, with M defaulting to 0.
    There is no settlement fee.
  - KXNBA, KXNFLAFCCHAMP and KXNFLNFCCHAMP are listed with maker and taker multipliers of 1.
  - Rounding: "fee + positionCost is rounded to a centicent". The ceil-to-cent used above is conservative.
  - The URL without the trailing "?" was blocked: the permission request was not answered.
- [Kalshi docs, Fee rounding](https://docs.kalshi.com/getting_started/fee_rounding.md)
  - Fees are rounded per fill, with a per-order accumulator and rebate.
  - Direct members are aligned to $0.0001; non-direct members to $0.01.

**Kalshi public connector reads (2026-12-10; fetched_at UTC; bid/ask with sizes)**
- **KXSB-27** (get_event_odds, 00:51:24.90Z). MECNET, mutually_exclusive true, 28 open legs.
  expected_expiration 2027-02-14T23:30Z; close 2029-02-13T23:30Z. Settlement sources AP, ESPN, Fox.

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | SF | 0.23/0.24 | 267,499.71/78.21 |
  | BUF | 0.15/0.16 | 522,302/629,216 |
  | CHI | 0.11/0.12 | 31,727/1,043,884 |
  | KC | 0.09/0.10 | |
  | JAC | 0.06/0.07 | |
  | CIN | 0.05/0.06 | |
  | MIN | 0.04/0.05 | |
  | DEN | 0.04/0.05 | |
  | SEA, LAR, DET | 0.03/0.04 | |
  | PIT, NYG, NE, GB | 0.01/0.02 | |

  13 teams had no bid and a 0.01 ask.
- **KXNFLAFCCHAMP-27** (00:51:24.88Z). MECNET. expected_expiration 2027-02-08T15Z; close 2027-02-22T15Z.
  Source nfl.com.

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | BUF | 0.30/0.31 | 671.34/229,370 |
  | KC | 0.19/0.20 | |
  | JAC | 0.15/0.16 | |
  | CIN | 0.13/0.14 | |
  | DEN | 0.12/0.13 | 12.41/302,681 |
  | PIT, NE | 0.02/0.03 | |
  | HOU, CLE | 0.01/0.02 | |

  NYJ, LV, IND and BAL had no bid.
- **KXNFLNFCCHAMP-27** (00:51:43.215Z). MECNET. Same dates.

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | SF | 0.38/0.39 | 44,532/227,374 |
  | CHI | 0.19/0.21 | |
  | MIN | 0.10/0.11 | |
  | DET | 0.08/0.09 | |
  | SEA | 0.07/0.08 | |
  | LAR | 0.05/0.06 | |
  | NYG | 0.03/0.04 | |
  | GB, CAR | 0.02/0.03 | |

  WAS, TB, PHI, NO, DAL and ATL had no bid.
- **KXNFLPLAYOFF-27** (00:52:13.498Z). mutually_exclusive false, 28 open legs. expected_expiration
  2027-01-11T15Z; close 2027-01-25T15Z. Rule: "If X is one of the Pro Football playoff qualifiers";
  sources ESPN and nfl.com.

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | SF, KC, BUF | 0.99/none | |
  | DEN | 0.98/0.99 | |
  | CHI | 0.98/0.99 | 275/1,894 |
  | JAC | 0.97/0.98 | |
  | MIN | 0.95/0.96 | |
  | CIN | 0.92/0.93 | |
  | DET | 0.86/0.87 | |
  | NYG | 0.84/0.85 | |
  | CAR | 0.83/0.84 | |
  | PIT | 0.81/0.82 | |
  | NE | 0.56/0.57 | |
  | SEA | 0.51/0.52 | |
  | CLE | 0.50/0.51 | |
  | LAR | 0.36/0.37 | |
  | GB | 0.31/0.33 | |
  | WAS | 0.14/0.15 | |
  | TB | 0.13/0.14 | |
  | HOU | 0.10/0.11 | ask size 4.04 |
  | LV | 0.06/0.07 | |
  | BAL, DAL | 0.02/0.03 | |
  | ATL | 0.02/0.04 | |
  | NYJ, NO | 0.01/0.02 | |
  | PHI, IND | none/0.01 | |
- **Early settlements (get_market):** all finalized with result no.

  | Market | Close time | Fetched |
  |---|---|---|
  | KXNFLPLAYOFF-27-TEN | 2026-12-07T21:10:52Z | 00:52:28Z |
  | KXNFLPLAYOFF-27-LAC | 21:10:52Z | 00:53:01Z |
  | KXNFLPLAYOFF-27-MIA | 21:10:52Z | 00:53:01Z |
  | KXNFLPLAYOFF-27-ARI | 2026-12-09T22:00:27Z | 00:53:01Z |
  | KXSB-27-TEN | 21:13:04Z | 00:52:31Z |
  | KXNFLAFCCHAMP-27-TEN | 21:13:20Z | 00:52:31Z |

  Also KXNFLSTAGEOFELIM-27TEN-REG: closed 2026-12-07T23:59:46Z, result yes, last price 0.99 (fetched 00:52:31Z).
- **KXNFLNFCNORTH-27** (00:52:49.752Z). MECNET; expected_expiration 2027-01-11.

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | CHI | 0.50/0.51 | |
  | MIN | 0.30/0.31 | |
  | DET | 0.16/0.17 | 202,072/460 |
  | GB | none/0.01 | |

- **KXNFLNFCWEST-27** (00:52:49.790Z). SF 0.99/none; SEA and LAR none/0.01.
- **KXNFLSTAGEOFELIM** events (get_event_odds). Each has REG/WC/DIV/CONF/FL/FW legs, MECNET;
  expected_expiration 2027-02-28T15Z; close 2027-03-07T15Z. rules_secondary defines REG as "fails to
  qualify for the playoffs".

  | Event (fetched) | REG | FL | FW | FW sizes (bid/ask) |
  |---|---|---|---|---|
  | 27CHI (00:51:50.942Z) | 0.01/0.02 | 0.08/0.13 | 0.12/0.14 | 35.23/1,547 |
  | 27SF (00:54:18.598Z) | none/0.02 | 0.14/0.21 | 0.24/0.27 | 16.37/20 |
  | 27BUF (00:54:18.554Z) | none/0.03 | 0.13/0.20 | 0.11/0.15 | 1,536.14/14 |

- **KXNBA-27** (00:54:04.216Z). MECNET, 30 legs. expected_expiration 2027-07-31T14Z; close 2029-07-30.
  Rule: "wins the 2027 Pro Basketball Finals".

  | Team | Bid/ask | Sizes (bid/ask) |
  |---|---|---|
  | SAS | 0.25/0.26 | 98,138/302,217 |
  | PHI | 0.10/0.11 | 98,384/28 |
  | MIN | 0.09/0.10 | |
  | OKC | 0.08/0.09 | |
  | BOS | 0.08/0.09 | |
  | HOU | 0.06/0.07 | |
  | NYK | 0.05/0.06 | |

- **NBA single-market reads (get_market):**

  | Market (fetched) | Bid/ask | Sizes (bid/ask) | Notes |
  |---|---|---|---|
  | KXNBAWEST-27-SAS (00:54:12.076Z) | 0.38/0.39 | 6,306/173,382 | expected_expiration 2027-06-30 |
  | KXNBAEAST-27-PHI (00:54:12.093Z) | 0.19/0.20 | | |
  | KXNBAPLAYOFF-27-SAS (00:54:12.313Z) | 0.97/0.99 | | |
  | KXNBAPLAYOFF-27-PHI (00:54:12.062Z) | 0.93/0.95 | 317.15/22.71 | |
  | KXNBAPLAYOFF-27-OKC (00:53:27.629Z) | 0.80/0.81 | 1/24 | Rules and play-in note quoted above; expected_expiration 2027-06-01 |
  | KXNBAWCFQUAL-27-OKC (00:53:27.613Z) | 0.23/0.26 | | Rule: "qualifies for the Western Conference Finals" |

- **search_markets** (00:51:20Z to 00:53:28Z) located KXNFLSTAGEOFELIM, KXNFLSEED, KXNFLDIVISIONQUAL,
  KXNFLPLAYOFFC, KXNBAPLAYIN, KXNHLPLAYOFF-27, KXNHLWEST-27, KXNBACONF and KXNBAFINALSOUTCOME.

**Repo files**
- `config/fund.json` (universe.series_by_pod: no futures series).
- `data/snaps/2026-12-09` and `data/snaps/2026-12-10`: 18 unique futures tickers seen; KXSB and KXNBA absent.
- `fund/subjects.py` (`E:<event>` fallback; independent-leg worst_loss).
- `fund/risk.py` (MAX_MARKET_LOSS_FRAC 0.005, MAX_SUBJECT_LOSS_FRAC 0.015).
- `strategies/p7_events/p7_nom_win_coherence.py`, `strategies/p8_arb/p8_mx_basket*.py`,
  `strategies/p8_arb/p8_mx_overround_maker.py`, `fund/roster.json`.
- LESSONS.md: P8-09, P8-03, "a ladder is one SUBJECT", "a book that holds to settlement must settle
  inside its evaluation window".
- STRUCTARB-001 and -002, SPORTS-001 to -003: none covers cross-event futures.

**Mandate.** P8. Its charter covers identities, mutually exclusive outcomes and monotone ladders, and
STRUCTARB-002 already pre-registers cross-event mappings. P6's charter is limited to game-level
spread/total/moneyline/props coherence.

## Review (source check, 2026-12-10)
- verdict: VERIFIED WITH CORRECTIONS (status stays `open` only for the four pre-declared snapshots; kill 2027-01-04)
- Kalshi public get_market KXSB-27-CHI (fetched_at 2026-12-10T01:03:52Z): 0.11/0.12, close 2029-02-13T23:30Z, expected expiration 2027-02-14T23:30Z, rules "If Chicago wins the 2027 Pro Football Championship". Consistent with the file (capital tied until Feb 2027 at the earliest).
- https://www.si.com/nba/nba-play-in-tournament-rules-format-explained — opened: seeds 7–10 play in; winners take the 7 and 8 seeds. Matches; the file's caveat stands (Kalshi's KXNBAPLAYOFF rule text says play-in qualification does not count, so champion ⊂ playoffs needs written confirmation before any NBA pair).
- Not re-opened this shift: nbcsports NFL format page, the fee schedule PDF/fee_rounding doc, and the other Kalshi reads. Fee multipliers on KXNBA/KXNFL*CHAMP (maker 1) are UNVERIFIED by the reviewer.
- Note for whoever takes the snapshots: they are connector reads by an agent, not engine data; book a violation only if both legs are read in the same call window and both show ≥10 contracts.
