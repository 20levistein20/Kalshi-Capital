# raw_D — NBA / NHL 2026-27 team-futures chain, top of book (connector snapshot)

Researcher D for pod P6, 2026-12-14. This is data collection only. No arbitrage is computed or judged here.
Source: the Kalshi connector's public `search_markets` (to find events) and `get_event_odds` (limit 50, cursor
followed until `next_cursor` was empty). No account, order, alert or perps tool was called.

## File
`raw_D.json` is a list of 278 objects, one per market. Fields: league, series_ticker, event_ticker, ticker,
team (the ticker suffix), yes_sub_title, yes_bid, yes_ask, yes_bid_size, yes_ask_size, status, close_time,
expected_expiration_time, fetched_at, rules_primary, mutually_exclusive. I also added `rules_secondary`
because it holds the play-in clause and the division tie-break wording.
- Prices are in dollars, and sizes are in contracts. Both are the connector's `*_dollars` / `*_size_fp`
  strings converted to float, with no rounding. A side with no quote is `null` for the price and `0.0` for the
  size, as the connector returned it.
- `fetched_at` is the response-level `fetched_at` of each event's single page. Per-market `fetched_at` values
  in the same response differ from it by less than 1 ms.
- `rules_primary` is verbatim. Within each event every market's text was the same sentence with the team
  name (= yes_sub_title) substituted, so the build script fills that per-event sentence.
- Built by `build_raw_D.py` (kept in the session scratchpad, not in the repo) from per-event transcriptions of
  the tool outputs. Checks: tickers are unique, bid < ask wherever both exist, and each family covers every
  team once (below).

## Events read (all status `active`, 1 page each, none truncated: `more_available=false`, `next_cursor=""`)
| League | Event | Series | Markets | ME | close_time | expected_expiration |
|---|---|---|---|---|---|---|
| NBA | KXNBA-27 | KXNBA | 30 | true | 2029-07-30T14:00Z | 2027-07-31T14:00Z |
| NBA | KXNBAEAST-27 | KXNBAEAST | 15 | true | 2029-06-29T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBAWEST-27 | KXNBAWEST | 15 | true | 2029-06-29T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBAPLAYOFF-27 | KXNBAPLAYOFF | 30 | false | 2027-06-01T14:00Z | 2027-06-01T14:00Z |
| NBA | KXNBAPLAYIN-27EAST | KXNBAPLAYIN | 15 | false | 2027-06-15T14:00Z | 2027-06-01T14:00Z |
| NBA | KXNBAPLAYIN-27WEST | KXNBAPLAYIN | 15 | false | 2027-06-15T14:00Z | 2027-06-01T14:00Z |
| NBA | KXNBAATLANTIC-26 | KXNBAATLANTIC | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBACENTRAL-26 | KXNBACENTRAL | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBASOUTHEAST-26 | KXNBASOUTHEAST | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBANORTHWEST-26 | KXNBANORTHWEST | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBAPACIFIC-26 | KXNBAPACIFIC | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NBA | KXNBASOUTHWEST-26 | KXNBASOUTHWEST | 5 | true | 2027-07-14T14:00Z | 2027-06-30T14:00Z |
| NHL | KXNHL-27 | KXNHL | 32 | true | 2029-06-30T14:00Z | 2027-07-01T14:00Z |
| NHL | KXNHLEAST-27 | KXNHLEAST | 16 | true | 2027-07-15T14:00Z | 2027-07-01T14:00Z |
| NHL | KXNHLWEST-27 | KXNHLWEST | 16 | true | 2027-07-15T14:00Z | 2027-07-01T14:00Z |
| NHL | KXNHLPLAYOFF-27 | KXNHLPLAYOFF | 32 | false | 2027-04-25T14:00Z | 2027-04-11T14:00Z |
| NHL | KXNHLATLANTIC-27 | KXNHLATLANTIC | 8 | true | 2027-05-01T14:00Z | 2027-04-17T14:00Z |
| NHL | KXNHLMETROPOLITAN-27 | KXNHLMETROPOLITAN | 8 | true | 2027-05-01T14:00Z | 2027-04-17T14:00Z |
| NHL | KXNHLCENTRAL-27 | KXNHLCENTRAL | 8 | true | 2027-05-01T14:00Z | 2027-04-17T14:00Z |
| NHL | KXNHLPACIFIC-27 | KXNHLPACIFIC | 8 | true | 2027-05-01T14:00Z | 2027-04-17T14:00Z |

Totals: NBA 150 and NHL 128, so 278 in all.

**fetched_at range:** 2026-12-14T23:30:07.426Z (KXNBA-27) to 2026-12-14T23:33:17.156Z (KXNHLPACIFIC-27). The
snapshot spans about 3 minutes and the events were read one after another, so quotes in different events are
not simultaneous. One call (KXNBASOUTHWEST-26) returned HTTP 429. It was retried after 20 s and succeeded.

**Truncations:** none. Every event fit in one page of 50. The connector reports "open outcomes" only, but every
family covers its full league: NBA 30 teams and NHL 32 teams appear in the champion, the union of the two
conferences, the union of the divisions, the NBA union of the two play-in events, and the playoff event. No
team is missing or doubled.

## Team codes
- Within each league, every suffix is used the same way across all series, and no team is coded differently in
  two series. Every division team is inside its conference event (NBA Atlantic/Central/Southeast ⊂ East,
  Northwest/Pacific/Southwest ⊂ West; NHL Atlantic/Metropolitan ⊂ East, Central/Pacific ⊂ West). The
  play-in East/West events match the conferences.
- NBA codes: ATL BKN BOS CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX
  POR SAC SAS TOR UTA WAS.
- NHL codes: ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LA MIN MTL NJ NSH NYI NYR OTT PHI PIT SEA SJ STL
  TB TOR UTA VAN VGK WPG WSH. Two-letter codes are LA, NJ, SJ and TB. Washington is **WSH** in the NHL and
  **WAS** in the NBA.
- Only one display-name mismatch exists (the suffix is the same): NHL **MTL** is "Montréal Canadiens" in KXNHL-27
  and KXNHLPLAYOFF-27, but "Montreal Canadiens" in KXNHLEAST-27 and KXNHLATLANTIC-27. Key on `team`, not on
  the name.
- Identical codes across leagues (BOS, CHI, DAL, DET, MIN, PHI, TOR, UTA) are different clubs. Key on
  (league, team).
- The NBA yes_sub_title from get_event_odds is a city ("San Antonio", "Los Angeles L"). The search tool's
  samples showed "SA Spurs" and similar. raw_D uses the get_event_odds values.

## Rules caveats (relevant to the subset identities)
1. **NBA makes playoffs vs play-in (key point).** In KXNBAPLAYOFF-27, rules_primary reads "If X qualifies for the
   Pro Basketball Playoffs in the 2026-27 season…". rules_secondary reads verbatim: *"Note: Qualifying for the
   Pro Basketball play-in tournament does not count as playoff qualification."* So a team that reaches the
   play-in and loses it resolves **No**. The rule does not exclude a play-in *winner* (the 7/8 seed), who
   enters the playoffs proper. A conference champion must have played in the playoffs proper, so on this
   wording, East/West champion ⊂ makes playoffs is consistent with the text. P6 should read the wording itself;
   the rule does not spell out play-in winners explicitly.
2. **NBA play-in series (KXNBAPLAYIN)** resolves Yes if the team "qualifies for the … Play-In Tournament". That
   means seeds 7–10, per league format; the Kalshi text does not define it. It is **not** a superset or subset of
   makes playoffs: seeds 1–6 make the playoffs without the play-in. The two overlap only in the play-in winners.
   Its close_time (2027-06-15) is after its expected_expiration (2027-06-01). Settlement sources are the league
   and ESPN.
3. **NBA division winner ⊄ makes playoffs (caution).** The rules say "Division winners are based on the
   standings at the end of the regular season… tie-breaking rules". Since 2015-16, the NBA (league fact, not
   Kalshi text) gives a division winner no automatic playoff berth. A division winner seeded 7–10 goes to the
   play-in and can miss the playoffs, which resolves No in KXNBAPLAYOFF. The identity is not guaranteed for NBA
   divisions. Note also that the NBA division events carry a **-26** event suffix (KXNBA*-26) even though their
   sub_title and rules say 2026-27 season.
4. **NHL division winner ⊂ makes playoffs.** The NHL format (league fact) qualifies the top 3 in each division
   automatically, so a division winner qualifies. The Kalshi NHL division and playoff markets have
   **empty rules_secondary**: no tie-break or wild-card wording at all. KXNHLPLAYOFF rules_primary reads "If the X
   qualify for the playoffs in the 2026-27 NHL season". The NHL has no play-in.
5. **Champion ⊂ conference champion.** NBA: "wins the 2027 Pro Basketball Finals" ⊂ "wins the Pro Basketball
   Eastern/Western Conference Finals in the 2026-27 season". NHL: "wins the 2026-27 Stanley Cup® Finals" ⊂ "win
   the 2026-27 NHL Eastern/Western Conference Finals". The NHL conference series are titled "Conference Finals
   Winner".
6. **Timing and settlement differences.** The champion events have close_time in **2029** (2029-07-30 NBA,
   2029-06-30 NHL), far beyond their 2027 expected expiration. They are still single-season events, not
   multi-year. The NBA conference events also close in 2029. Expected expirations run in this order: NHL playoff
   2027-04-11 < NHL divisions 2027-04-17 < NHL conference/champion 2027-07-01; NBA playoff/play-in 2027-06-01 <
   NBA conference and divisions 2027-06-30 < NBA champion 2027-07-31. Settlement sources: KXNHL-27 lists NHL
   only, other NHL events list NHL/ESPN/Fox Sports, NBA futures list the league, and NBA divisions and play-in
   add ESPN. The mutually exclusive events have collateral_return_type MECNET; KXNBAPLAYOFF, KXNBAPLAYIN and
   KXNHLPLAYOFF have none and are not mutually exclusive.
7. **One-sided books.** Many longshots have no bid (yes_bid null, yes_bid_size 0.0). KXNHLPLAYOFF-27-EDM and
   -CAR have **no ask** (yes_ask null, size 0.0). Some top-of-book sizes are tiny (for example KXNBAPACIFIC-26-LAL
   ask size 0.01 and KXNHLPLAYOFF-27-NYI ask size 0.01). These are top-of-book only; depth was not read.

## Related series seen but not collected (out of scope)
KXNBACONF (which conference wins the title), KXNBAFINALSOUTCOME, KXTEAMSINSC (Finals matchups), KXNHLPRES
(Presidents' Trophy), KXNBASEED / KXNBASEEDOU (seed markets), KXNBAPLAYOFFHOST, KXNBANEWCHAMPION, and NHL/NFL
points or streak markets.
