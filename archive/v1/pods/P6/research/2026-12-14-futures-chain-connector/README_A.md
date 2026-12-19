# NFL futures chain: raw top of book, collector A (2026-12-14)

Data collection only. No arbitrage is computed or judged here.

## What was read
Only the Kalshi connector's public read tools were used: `get_event_odds` and `get_market`.
- Events, all tickers as briefed and all exist: `KXNFLPLAYOFF-27`, `KXNFL1SEED-AFC26`, `KXNFL1SEED-NFC26`,
  `KXNFLAFCEAST-27`, `KXNFLAFCNORTH-27`, `KXNFLAFCSOUTH-27`, `KXNFLAFCWEST-27`, `KXNFLNFCEAST-27`,
  `KXNFLNFCNORTH-27`, `KXNFLNFCSOUTH-27`, `KXNFLNFCWEST-27`. None were wrong, so `search_markets` was not needed.
- Paging: `get_event_odds(KXNFLPLAYOFF-27)` at the default size returned 12 markets and a `next_cursor`. Passing
  that cursor back failed with "pagination cursor is invalid, expired, or belongs to different credentials or filters".
  The event was then re-read with `limit=40`, which returned all 25 open markets on one page with an empty
  `next_cursor`. The 12 quotes from the first call (23:29:51Z) matched the second call exactly. Every other
  event also came back on one page (`limit=40`) with an empty `next_cursor`.
- **`get_event_odds` returns only open ("active") outcomes.** Teams missing from it had already been finalized
  (clinched or eliminated), so each one was read with `get_market`. Every event now has its full team set:
  playoffs 32, AFC 1-seed 16, NFC 1-seed 16, 8 divisions × 4. No team is missing.

## Files
- `raw_A.json` has 96 objects, one per market, with the requested fields. It adds two fields: `result` (`""` for
  active markets, otherwise the exchange's `"yes"` or `"no"`) and `source` (`get_event_odds` or `get_market`).
- `build_A/ev_*.py` holds the values copied verbatim from the tool outputs, as strings. `build_A/build_raw_A.py`
  turns `*_dollars` and `*_size_fp` strings into JSON numbers with `float()` (for example `"0.3000"` becomes 0.3).
  `null` stays null. Nothing is rounded or filled in. Rebuild with `python3 build_A/build_raw_A.py`.
- Size fields: when a side has no price, the tool returns a size of `"0.00"` (not null), and the file keeps it as 0.0.
  Finalized markets have null bid and ask and sizes of 0.0.

| event | markets | active | finalized | mutually_exclusive | close_time (active) |
|---|---|---|---|---|---|
| KXNFLPLAYOFF-27 | 32 | 25 | 7 (ARI no, ATL no, LAC no, MIA no, NO no, TEN no, **SF yes**) | false | 2027-01-25T15:00:00Z |
| KXNFL1SEED-AFC26 | 16 | 8 | 8 (all no) | true (MECNET) | 2027-01-18T15:00:00Z |
| KXNFL1SEED-NFC26 | 16 | 4 (SF, MIN, DET, CHI) | 12 (all no) | true (MECNET) | 2027-01-18T15:00:00Z |
| KXNFLAFCEAST-27 | 4 | 3 | 1 (MIA no) | true | 2027-01-25T15:00:00Z |
| KXNFLAFCNORTH-27 | 4 | 4 | 0 | true | 2027-01-25T15:00:00Z |
| KXNFLAFCSOUTH-27 | 4 | 3 | 1 (TEN no) | true | 2027-01-25T15:00:00Z |
| KXNFLAFCWEST-27 | 4 | 3 | 1 (LAC no) | true | 2027-01-25T15:00:00Z |
| KXNFLNFCEAST-27 | 4 | 4 | 0 | true | 2027-01-25T15:00:00Z |
| KXNFLNFCNORTH-27 | 4 | 4 | 0 | true | 2027-01-25T15:00:00Z |
| KXNFLNFCSOUTH-27 | 4 | 2 | 2 (ATL no, NO no) | true | 2027-01-25T15:00:00Z |
| KXNFLNFCWEST-27 | 4 | 0 | 4 (**SF yes**, SEA no, LAR no, ARI no) | true | n/a |

**fetched_at range:** 2026-12-14T23:30:05.459Z to 23:33:26.753Z. The active quotes were read event by event
between 23:30:05Z and 23:32:05Z, so different events are up to about 2 minutes apart and are not one snapshot.
The finalized markets were read between 23:30:42Z and 23:33:26Z.
`expected_expiration_time` is 2027-01-11T15:00:00Z for every market.

## Rules: what matters for the subset chain (1-seed ⊂ division winner ⊂ makes playoffs)
1. **The three series use different wording, and only the seed series names the regular season.** Each line
   below is the `rules_primary` text verbatim, with the team name replaced by X:
   - Playoffs: "If X is one of the Pro Football playoff qualifiers, then the market resolves to Yes."
     The rules text names no season. "2026-27" appears only in the market title and the event sub_title.
   - 1-seed: "If X is the #1 seed in the American Football Conference at the conclusion of the 2026-2027 Pro
     Football regular season, then the market resolves to Yes." The NFC text is identical apart from the
     conference name and a stray space: "…regular season , then…".
   - Division: "If X wins the Pro Football AFC East Division, then the market resolves to Yes." This also names
     no season; the season is only in the title and sub_title ("2026-27").
   All three series refer to the same season: the 1-seed tickers use "26" (AFC26, NFC26) and the others use "-27",
   but the titles and text all point to 2026-27.
2. **No rule mentions ties, tiebreakers, voids, cancellations or a shortened season.** `rules_secondary` is the
   same trademark disclaimer everywhere. A tie for a division or seed is therefore settled by whatever the league
   publishes (its tiebreaker procedure), and no rule spells this out.
3. **Settlement sources differ.** Playoffs: ESPN, then "the Governing League" (nfl.com). AFC 1-seed: "the
   Governing League", then ESPN. NFC 1-seed: "the Football Governing League", then ESPN. Divisions: "the
   Governing League" only.
4. **Markets settle early, and not at the same moment across series.** When a team clinches or is eliminated,
   its market's `close_time` is set to that moment and it is finalized, well before the listed close. Examples:
   - SF won the NFC West: finalized yes, close 2026-12-14T00:24:53Z. SF's playoff market finalized yes later,
     close 01:59:52Z, about 95 minutes later. For that window the subset (the division winner) had settled YES
     while the superset (makes playoffs) was still trading.
   - NO and ATL: division close 2026-12-14T00:00:02Z; playoff close 00:00:01Z.
   - Many 1-seed NOs settled 2026-12-08T02:00:00Z while the same teams' division and playoff markets stayed open.
     BAL and IND, for instance, are still active at 0.01 ask in both the division and playoff markets.
   A screen has to treat finalized legs as known outcomes, not as quotes.
5. **Listed close times differ.** 1-seed markets close 2027-01-18T15:00Z. Playoff and division markets close
   2027-01-25T15:00Z. All have the same `expected_expiration_time` (2027-01-11T15:00Z). The 1-seed is decided
   at the end of the regular season, which is also when the division winners and the playoff field are fixed,
   so the earlier close does not change which teams win YES.
6. Mutual exclusivity: the 1-seed and division events are `mutually_exclusive: true` (collateral `MECNET`).
   The playoff event is `false` (14 teams win YES).
7. Rules mostly refer to teams by city name. The two New York and two Los Angeles teams are written as
   "New York J/G" and "Los Angeles R/C", which matches the ticker suffix (NYJ/NYG, LAR/LAC) in every series.
   No naming mismatch was found.

## Book notes (as returned, not interpreted)
- Many markets have one side empty: either `yes_bid` is null with a 0.01 ask, or `yes_ask` is null with a 0.99
  bid (for example PLAYOFF MIN, JAC, DEN, CHI, BUF and AFCEAST BUF). These nulls are kept as null.
- SF has already settled YES in the playoff and NFC West markets. Its NFC 1-seed market is still active at
  0.92/0.93.
