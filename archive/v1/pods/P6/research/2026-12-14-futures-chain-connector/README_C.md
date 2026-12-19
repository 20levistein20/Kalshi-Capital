# raw_C: NFL 2026-27 matchup futures, top of book (connector snapshot)

Researcher C, pod P6, 2026-12-14. Data collection only. This file makes no arbitrage calculation or judgment.

## What was read
Only the Kalshi connector's public read tools were used: `get_event_odds`, `search_markets`, and one `get_market`.

| Event | Title / sub_title | Rows in raw_C.json | fetched_at (market level) |
|---|---|---|---|
| KXNFLMATCHUP-27SB | Pro Football Championship Game Matchup / Championship Game (2026-27) | 50 | 2026-12-14T23:31:02.191145Z to 23:31:02.191334Z |
| KXNFLMATCHUP-27NFC | NFC Championship Matchup / NFC Championship (2026-27) | 50 | 2026-12-14T23:30:37.965415Z to 23:30:37.965604Z |
| KXNFLMATCHUP-27AFC | AFC Championship Matchup / AFC Championship (2026-27) | 50 | 2026-12-14T23:31:02.167590Z to 23:31:02.167774Z |

The snapshot covers 2026-12-14T23:30:37Z to 23:31:02Z. The NFC page was fetched about 24 s before the other two.

All three event tickers were confirmed by `search_markets` with the queries "Super Bowl matchup", "NFC Championship matchup" and "AFC Championship matchup". The same series also has KXNFLSBOUTCOME-27 ("NFL Championship Outcome", which tracks who beats whom). It is a different contract and is not included here.

## TRUNCATED: each event covers only 50 of its pairs
- `get_event_odds` accepts at most `limit=50`. Each of the three events returned 50 rows with `more_available: true`.
- Paging failed. Every `next_cursor` from page 1 was rejected with "pagination cursor is invalid, expired, or belongs to different credentials or filters". This happened with `limit` omitted and with `limit=50`, including when the cursor was used immediately. No page 2 or 3 could be read.
- Outcomes are returned in descending ticker order, so the alphabetically early teams are the ones missing:
  - **SB**: all 13 pairs for PIT, NYJ and NE, plus 11 of 13 pairs for LV (LVCHI and LVCAR are missing). There are **no SB rows for BUF, KC, CIN, DEN, JAC, IND, HOU, CLE or BAL**, which are the liquid AFC teams. Only 1 of the 50 SB rows has a bid (PITSF).
  - **AFC**: every pair whose first code is CIN or later in descending order, stopping partway through CIN. CINPIT, CINNYJ, CINNE, CINLV and CINKC are present. The other CIN pairs and every BUF or BAL pair are missing (for example BUFKC, BUFCIN, BUFJAC and BUFDEN, which `search_markets` shows exist).
  - **NFC**: every pair whose first code is DAL or later in descending order, stopping partway through DAL. DALWAS, DALTB, DALSF, DALSEA and DALPHI are present. Every CHI or CAR pair is missing (for example CHISF, CHIMIN and CHISEA).
- I did not fill the gap with one `get_market` call per ticker. The connector instructs callers not to loop over items, and the brief asked for `get_event_odds`.
- One spot check was made outside the file: `get_market KXNFLMATCHUP-27SB-BUFSF` at 2026-12-14T23:32:28.350Z returned yes_bid 0.1600 (size 3784.09), yes_ask 0.1700 (size 37601.82), status active. It is **not** in raw_C.json.

## Outcomes that exist vs possible pairs
The team universe comes from the conference-winner events, read with `get_event_odds` at 23:32:20Z. Each returned 13 open outcomes with `more_available: false`:
- AFC (KXNFLAFCCHAMP-27): BAL BUF CIN CLE DEN HOU IND JAC KC LV NE NYJ PIT. LAC, MIA and TEN have no open market.
- NFC (KXNFLNFCCHAMP-27): CAR CHI DAL DET GB LAR MIN NYG PHI SEA SF TB WAS. ARI, ATL and NO have no open market.

The matchup rows that were returned fit this universe. No LAC, MIA, TEN, ARI, ATL or NO pair appears where it would sort if it existed (for example, PIT's SB list ends at PITCAR and has no PITATL or PITARI). This is an inference, because the full lists could not be paged.

| Event | Possible pairs (13-team conferences) | Pairs if all 16 teams per conference counted | Rows captured |
|---|---|---|---|
| SB | 13 x 13 = 169 | 256 | 50 |
| AFC | C(13,2) = 78 | 120 | 50 |
| NFC | C(13,2) = 78 | 120 | 50 |

The total number of outcomes listed by Kalshi could not be confirmed. The connector reports `total_outcomes: null`.

## Field notes for raw_C.json
- There is one object per market. `outcome_code` is the ticker suffix.
- `team_1` and `team_2` follow the order in rules_primary and the ticker. They are derived from the city names in the rules ("New York G" = NYG, "Los Angeles R" = LAR, "New York J" = NYJ, "Las Vegas" = LV). The script asserts that `team_1 + team_2 == outcome_code` and that `yes_sub_title == "<A> vs <B>"` for every row.
- For SB rows, the AFC team always comes first in both the ticker and the sub-title. `afc_team` and `nfc_team` are filled in, and the script asserts that each SB row has one team from each conference. Conference membership is standard NFL alignment. For AFC and NFC rows, `afc_team` and `nfc_team` are null, and the script asserts that both teams belong to the event's conference. Conference rows use alphabetical code order (for example NYJPIT).
- `yes_bid`, `yes_ask`, `yes_bid_size` and `yes_ask_size` are `float()` of the returned strings and are not rounded. A null stays null. The untouched strings are kept in the `*_raw` fields. Prices are in dollars, and sizes are contracts (the `_fp` fields).
- A missing bid appears as `yes_bid: null` with `yes_bid_size: 0.0`, exactly as returned. Every row has a yes_ask. Rows with a yes_bid: SB 1, AFC 7, NFC 7.
- Extra fields copied as returned: `rules_secondary`, `last_price_dollars`, `volume_fp`, `open_interest_fp`, `result`, `event_title`, `event_sub_title`, plus `page` (1), `page_limit` (50) and `more_available` (true).
- All 150 rows have status `active`, close_time `2027-02-21T23:30:00Z` and expected_expiration_time `2027-02-14T23:30:00Z`. All three events are `mutually_exclusive: true`, with collateral_return_type `MECNET`.
- The build script reads the saved tool outputs, not hand-typed values: `/tmp/claude-0/-home-claude-kalshi-capital/1389c8a8-4c26-5d18-b7e3-c3f833543020/scratchpad/scripts/build_raw_C.py`. It is in the session scratchpad and is not committed.

## Rules caveats (verbatim template, identical in every row except the names)
- SB primary: "If {A} and {B} is confirmed to be the matchup in the Championship Game in the 2026-27 Pro Football season, then the market resolves to Yes."
- SB secondary: "The market resolves to Yes when the teams secure the right to participate in the Championship Game in the 2026-27 Pro Football season." This is followed by the trademark disclaimer.
- The conference events use the same template with "NFC Championship" or "AFC Championship" in place of "Championship Game".

What the rules say and imply:
1. **"A vs B" on the SB requires exactly that pairing.** Both named teams must be confirmed as the two Super Bowl participants, which means A wins the AFC and B wins the NFC. The secondary rule says YES is decided when the teams *secure the right to participate*. So the SB matchup is decided when the conference championship games finish, not by the Super Bowl result. It does not require the Super Bowl to be played or won by anyone. YES(SB "A vs B") implies YES(AFC champ A) and YES(NFC champ B), which is the subset relation P6 wants. This is my reading of the text. Kalshi does not state the subset relation.
2. **Conference matchup events ("A vs B" in the NFC or AFC event)** resolve YES only if A and B are exactly the two teams in that conference championship game. They are decided when the divisional round finishes. They concern who **plays in** the conference championship game, not who wins it.
3. **Settlement sources differ.** The matchup events list ESPN and "the Governing League" (nfl.com). The conference-winner events KXNFLAFCCHAMP-27 and KXNFLNFCCHAMP-27 list only the Governing League. Their rules read "If {Team} wins the Pro Football AFC/NFC Championship, then the market resolves to Yes."
4. **Dates differ across the chain.** Matchup markets (SB, AFC and NFC alike) have close_time 2027-02-21T23:30Z and expected_expiration 2027-02-14T23:30Z. Conference-winner markets have close_time 2027-02-22T15:00Z and expected_expiration 2027-02-08T15:00Z. The AFC and NFC matchup events carry the same 02-14 expected expiration as the SB event, even though they should be decided weeks earlier.
5. **No void, postponement, cancellation, tie or forfeit clause** appears in the returned rules_primary or rules_secondary for any market, and `get_market` shows no additional rules fields. The connector does not expose the series-level contract terms (rulebook or PDF, can-close-early, settlement timer). Anyone relying on void or postponement behaviour should read the contract terms on kalshi.com. These rules contain no clause covering a Super Bowl that is not played. Because of the secondary rule, the matchup settles on qualification, so a postponed Super Bowl should not matter. That is an inference.
6. Team names in rules use Kalshi's short city forms ("New York G", "Los Angeles R"). `search_markets` shows a different sub-title format ("BUF Bills vs SF 49ers") than `get_event_odds` and `get_market` ("Buffalo vs San Francisco").
7. `quote_timestamp` is null for every market. `fetched_at` is the retrieval time, not the time of the quote.
