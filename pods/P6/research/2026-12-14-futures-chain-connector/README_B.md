# NFL futures chain, top-of-book snapshot (collector B), 2026-12-14

This folder holds raw data only. It does not compute or judge any arbitrage. The data came from the Kalshi connector's
public read tools (`get_event_odds`, `get_market`, `search_markets`). No account tools were called.

## Files
- `raw_B.json` holds 76 records, one per market. It has the requested fields plus `result`, `rules_secondary` and `source_call`.
  Prices are in dollars and sizes are contract counts. Each value was converted from the connector's string to a float, with no rounding. Null means the side was empty.
  A null bid comes with `yes_bid_size` 0.0, exactly as the connector returned it.

## Events read
| Event | Title (sub_title) | mutually_exclusive | Records | How fetched |
|---|---|---|---|---|
| KXNFLAFCCHAMP-27 | AFC Championship Winner (2026-27) | true | 13 active + 3 finalized = 16 | get_event_odds limit=50, 1 page, `more_available:false`; finalized via get_market |
| KXNFLNFCCHAMP-27 | NFC Championship Winner (2026-27) | true | 13 active + 3 finalized = 16 | same |
| KXSB-27 (series KXSB) | Pro Football Champion (2026-27) | true | 26 active + 6 finalized = 32 | same. Confirmed with search_markets "Super Bowl champion 2027": KXSB-27 "NFL Champion", period 2026-27 |
| KXNFLSBOUTCOME-27 | Pro Football Championship Outcome (2026-27) | true | 12 (page 1 only) | get_event_odds default limit, `more_available:true`; later pages not fetched |

All tickers in the brief were correct. All 32 teams are present in the conference events and in KXSB-27. Team suffixes are identical across series.

**Missing from the open books:** `get_event_odds` returns only open outcomes. Six teams were absent from it in both their
conference event and KXSB-27: MIA, LAC and TEN (AFC) and ARI, ATL and NO (NFC). A `get_market` call on each showed
`status: finalized` and `result: "no"`, with both quote sides null. Each team's conference market and SB market closed
together: MIA, LAC and TEN on 2026-12-07 ~21:13Z, ARI on 2026-12-09 ~22:00Z, and ATL and NO on 2026-12-14 00:00:02Z.
Kalshi settles a team's futures NO early once the team is eliminated. Several active teams have no YES bid (yes_bid null) but are still listed.

## fetched_at range
- The full range is 2026-12-14T23:29:52.291Z to 23:31:13.190Z. The snapshots were not taken at the same moment:
  - KXNFLSBOUTCOME-27: 23:29:52.29Z
  - AFC: 23:29:57.05Z
  - NFC: 23:30:34.50Z
  - KXSB-27: 23:30:44.49Z
  - finalized get_market calls: 23:31:05Z to 23:31:13Z
- The AFC and SB books are about 47 s apart. The NFC and SB books are about 10 s apart.
- In an earlier NFC page fetched at 23:29:52Z (default limit), the 12 overlapping teams had identical quotes.

## Rules caveats for the subset identity (SB winner ⊂ conference champion)
1. **Season is not in the conference rules text.** The conference `rules_primary` reads "If X wins the Pro Football AFC/NFC
   Championship, then the market resolves to Yes." It names no season. The season appears only in the event
   `sub_title` "2026-27" and in the ticker suffix -27. The SB text says "the **2027** Pro Football Championship". The outcome event says
   "the **2026-27** Pro Football Championship". The text is consistent with the same season (Super Bowl in Feb 2027),
   but the conference contract links to it only through metadata.
2. **Different settlement sources.** The conference events cite "the Governing League" (nfl.com). KXSB-27 cites AP, ESPN and
   Fox Sports. KXNFLSBOUTCOME-27 cites ESPN and the Governing League.
3. **Different close and expiration dates.**
   - Conference markets: close_time 2027-02-22T15:00Z, expected_expiration 2027-02-08T15:00Z.
   - KXSB-27: close_time **2029-02-13T23:30Z**, expected_expiration 2027-02-14T23:30Z.
   - KXSB-27 can therefore stay open about two years after the conference markets close. A delayed or postponed Super Bowl would leave
     the SB leg unsettled long after the conference leg pays.
4. **No postponement, cancellation or void language** appears in any `rules_primary` or `rules_secondary` the connector returned.
   The conference and SB `rules_secondary` are only the non-affiliation disclaimer. The connector does not return the full contract
   terms or rulebook PDF. Any Kalshi-wide provision for a cancelled or unplayed game or season is **unverified** here.
5. **Early settlement on elimination** happens in both series at the same time (see above). Within each team the conference and SB
   close_times differ by seconds (MIA: AFC 21:13:20Z, SB 21:13:04Z).
6. **Naming.** Teams are named by city only: "Los Angeles R/C", "New York G/J". The outcome event says "the Washington Pro Football
   team". Match teams by ticker suffix, which is identical across the three team-level series.
7. All four events have `collateral_return_type: MECNET` and `mutually_exclusive: true`.
8. **KXNFLSBOUTCOME-27** markets are ordered winner/runner-up pairs. For example, WASPIT is "Washington beats Pittsburgh", and search shows both SFBUF and
   BUFSF. Their `rules_secondary` reads: "This market concerns the exact winner and runner-up of the 2026-27 Pro Football Championship. If either
   team is eliminated from contention for its specified role, the market resolves to No."
   - Close is 2027-02-22T15:00Z and expected expiration is 2027-02-15T15:00Z. This close is **not** the 2029 close used by KXSB-27.
   - Only page 1 (12 WAS-winner pairs) is recorded. The total count is unknown. Up to 2×13×13 = 338 open pairs are possible, but this is unverified.

## Fetch notes
- The first AFC call returned HTTP 429. A retry with limit=50 returned the full event in one page.
- The NFC page-2 cursor was rejected as expired or invalid. NFC was re-fetched with limit=50 in one page (13 records, `next_cursor` "").
- Transcription scripts, kept outside the repo: `/tmp/claude-0/-home-claude-kalshi-capital/1389c8a8-4c26-5d18-b7e3-c3f833543020/scratchpad/b/`
  (afc.py, nfc.py, sb.py, extra.py, build.py).
