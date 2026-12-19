# P6 screen: NBA player award and stat-leader futures, 2026-27 (researcher A)

Date: 2026-12-15. Data comes only from the Kalshi connector's public tools: `search_markets`, `get_event_odds` (limit 50), `get_market` and `get_market_orderbook`. No account, order, alert or perps tool was called. Every price below was copied from a tool result. Times are the `fetched_at` values those results returned.

## Bottom line

- **29 checks**: 26 basket checks (13 events, checks a and b on each) and 3 conjunction checks.
- **1 check has gross > 0. No check has net > 0.**
- **Best case:** conjunction upper bound against the MVP leg. KXNBAMVPDPOY-27-VWEMBANYAMA1 has a YES bid of 0.71, which is above the KXNBAMVP-27-VWEMBANYAMA1 YES ask of 0.70.
  - Trade: buy conjunction NO at 0.29 and buy MVP YES at 0.70. Cost 0.99, minimum payout 1.00.
  - Gross: **+1.00c**. Taker fees: 1.45c + 1.47c = 2.92c. Net: **−1.92c per contract**.
  - Size at the best level: **28.38 contracts**, limited by the conjunction's 0.71 bid. The next conjunction YES bid is 0.68, below the 0.70 ask.
  - The quotes were identical in all three reads: 04:11:35.905Z, 04:12:29.86Z and 04:16:15.52Z.
- **No basket comes close.** The least negative basket is KXNBAROY-27 check (a), Σ YES bid 0.91: gross −9c, net −13.54c. The least negative net is KXNBASTATLEADER-27BPG check (a): one leg at 0.89, gross −11c, net −11.69c.
- **No YES basket (check b) can be a lock.** No event's rules promise that a listed outcome wins. None has an "Other" outcome or a rule for an unlisted winner.

## Events read

`more` is the connector's `more_available` flag. When it is `true`, the event is truncated. Paging failed, as it did in the 2026-12-14 connector study: the page-1 `next_cursor` for KXNBAMVP-27 was rejected with "pagination cursor is invalid, expired, or belongs to different credentials or filters". This happened both with limit=50 and with no limit. So only page 1 (≤ 50 outcomes) was read for each event.

| Event | Title | fetched_at (UTC) | Outcomes read | more | Tie handling (rules) | "Other" leg |
|---|---|---|---|---|---|---|
| KXNBAMVP-27 | Pro Basketball MVP Winner | 2026-12-15T04:10:54.733Z | 50 | **true** | separate `Tie/Co-Winners` leg (KXNBAMVP-27-TIE); no tie clause | none |
| KXNBADPOY-27 | Pro Basketball Defensive Player of the Year Winner | 04:11:24.238Z | 48 | false | separate `Tie/Co-Winners` leg (KXNBADPOY-27-TIE); no tie clause | none |
| KXNBAROY-27 | Pro Basketball Rookie of the Year Winner | 04:11:24.263Z | 19 | false | separate `Tie/Co-Winners` leg (KXNBAROY-27-TIE); no tie clause | none |
| KXNBASIXTH-27 | Pro Basketball Sixth Man of the Year Winner | 04:11:24.296Z | 50 | **true** | separate `Tie/Co-Winners` leg (KXNBASIXTH-27-TIE); no tie clause | none |
| KXNBAMIMP-27 | Pro Basketball Most Improved Player Winner | 04:11:24.276Z | 50 | **true** | $1/N clause | none |
| KXNBACLUTCH-27 | Pro Basketball Clutch Player of the Year Winner | 04:11:35.936Z | 50 | **true** | $1/N clause | none |
| KXNBACOY-27 | Pro Basketball Coach of the Year Winner | 04:11:35.904Z | 30 | false | $1/N clause (coaches) | none |
| KXNBASTATLEADER-27PPG | Points Per Game (PPG) Leader | 04:12:02.359Z | 50 | false* | $1/N tie clause | none |
| KXNBASTATLEADER-27RPG | Rebounds Per Game (RPG) Leader | 04:11:58.412Z | 50 | false* | $1/N tie clause | none |
| KXNBASTATLEADER-27APG | Assists Per Game (APG) Leader | 04:11:58.463Z | 50 | **true** | $1/N tie clause | none |
| KXNBASTATLEADER-27SPG | Steals Per Game (SPG) Leader | 04:12:06.294Z | 50 | **true** | $1/N tie clause | none |
| KXNBASTATLEADER-27BPG | Blocks Per Game (BPG) Leader | 04:12:06.267Z | 50 | false* | $1/N tie clause | none |
| KXNBASTATLEADER-273PM | Three-Pointers Made Per Game (3PM) Leader | 04:12:10.557Z | 50 | **true** | $1/N tie clause | none |
| KXNBASTATLEADER-27MPG | Minutes Played Per Game (MPG) Leader | 04:12:10.546Z | 50 | **true** | $1/N tie clause | none |
| KXNBAMVPDPOY-27 | Victor Wembanyama to win MVP and DPOY this season | 04:11:35.905Z | 1 | false | none (see below) | n/a |

\* These events returned exactly 50 = limit with `more_available:false` and an empty cursor. They are probably complete, but a page cut exactly at the limit cannot be ruled out.

All events in the table have `mutually_exclusive: true` except KXNBAMVPDPOY-27. All are `Sports / Pro Basketball (M)`, and every market is `status: active`. Settlement sources on every event are "the Governing League" (https://www.nba.com) and "ESPN" (https://www.espn.com). For KXNBASIXTH-27 they are listed as ESPN first.

Missing legs added with `get_market`. Search samples showed that some truncated pages left out leading outcomes. I read those markets one by one at 04:15:48–04:15:51Z, about 4 minutes after the event pages:

| Ticker | YES bid (size) | YES ask (size) | fetched_at |
|---|---|---|---|
| KXNBASIXTH-27-JHOLIDAY5 | 0.23 (220.13) | 0.24 (123.14) | 04:15:48.593Z |
| KXNBAMIMP-27-ADOSUNMU13 | none | 0.03 (624.00) | 04:15:48.325Z |
| KXNBACLUTCH-27-CFLAGG32 | 0.09 (323.80) | 0.15 (99.99) | 04:15:48.315Z |
| KXNBASTATLEADER-27SPG-DDANIELS5 | **0.78** (200.00) | 0.85 (220.00) | 04:15:48.355Z |
| KXNBASTATLEADER-27SPG-ABLACK0 | none | 0.02 (8.00) | 04:15:51.904Z |
| KXNBASTATLEADER-27SPG-ACARUSO9 | none | 0.02 (8.98) | 04:15:51.534Z |
| KXNBASTATLEADER-273PM-ASIMONS5 | none | 0.01 (1151.51) | 04:15:51.472Z |
| KXNBASTATLEADER-273PM-CGILLESPIE12 | none | 0.01 (1151.51) | 04:15:51.501Z |
| KXNBASTATLEADER-27MPG-AREAVES15 | 0.04 (100.00) | 0.11 (100.00) | 04:15:48.339Z |

## Method

- Prices are in dollars per contract. Gross and net are in cents per contract.
- Fee per leg = 0.07 × p × (1 − p), computed on 100 contracts and rounded up to the next cent. It is charged on every leg at its execution price, so 1c legs still cost 0.07c each.
- **(a) NO basket.** Buy NO at (1 − YES bid) on every leg that has a YES bid. Legs with no YES bid have no NO ask and add nothing to Σyb.
  - The payout is at least |S| − 1 when at most one leg in the set resolves YES. Under the $1/N rules, co-winners share at most $1 of YES payout, so the bound still holds.
  - Gross = Σyb − 1. When the event is truncated, Σyb is a lower bound, so check (a) is conservative.
  - The minimum size is the smallest YES-bid size among the legs.
- **(b) YES basket.** Buy YES at the ask on every listed leg. Gross = 1 − Σya.
  - This is a lock only if the rules guarantee that a listed leg wins. They never do (see Rules), so a positive (b) would not be a lock.

## Results: exclusive baskets (26 checks)

Values are from the event pages. The "with added legs" column adds the legs from the table above.

| Event | (a) legs with bid | Σ YES bid | (a) gross | (a) fees | (a) net | (a) with added legs: Σyb / gross / net | (b) legs | Σ YES ask | (b) gross | (b) fees | (b) net |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBAMVP-27 | 6 | 0.90 | −10.00 | 2.83 | −12.83 | — | 50 | 1.41 | −41.00 | 6.26 | −47.26 |
| KXNBADPOY-27 | 4 | 0.87 | −13.00 | 1.50 | −14.50 | — | 48 | 1.65 | −65.00 | 6.41 | −71.41 |
| KXNBAROY-27 | 6 | 0.91 | **−9.00** | 4.54 | −13.54 | — | 19 | 1.13 | −13.00 | 5.82 | −18.82 |
| KXNBASIXTH-27 | 7 | 0.42 | −58.00 | 2.60 | −60.60 | 0.65 / −35.00 / −38.84 | 50 | 1.20 | −20.00 | 7.82 | −27.82 |
| KXNBAMIMP-27 | 8 | 0.63 | −37.00 | 3.28 | −40.28 | (Dosunmu has no bid) | 50 | 1.38 | −38.00 | 8.34 | −46.34 |
| KXNBACLUTCH-27 | 10 | 0.35 | −65.00 | 2.31 | −67.31 | 0.44 / −56.00 / −58.89 | 50 | 2.85 | −185.00 | 18.85 | −203.85 |
| KXNBACOY-27 | 12 | 0.69 | −31.00 | 4.38 | −35.38 | — | 30 | 1.07 | **−7.00** | 6.90 | −13.90 |
| KXNBASTATLEADER-27PPG | 4 | 0.90 | −10.00 | 2.29 | −12.29 | — | 50 | 1.48 | −48.00 | 5.87 | −53.87 |
| KXNBASTATLEADER-27RPG | 6 | 0.81 | −19.00 | 4.29 | −23.29 | — | 50 | 1.52 | −52.00 | 8.79 | −60.79 |
| KXNBASTATLEADER-27APG | 7 | 0.84 | −16.00 | 4.43 | −20.43 | — | 50 | 1.53 | −53.00 | 8.89 | −61.89 |
| KXNBASTATLEADER-27SPG | 1 | 0.06 | −94.00 | 0.40 | −94.40 | 0.84 / −16.00 / −17.61 | 50 | 1.13 | −13.00 | 7.82 | −20.82 |
| KXNBASTATLEADER-27BPG | 1 | 0.89 | −11.00 | 0.69 | **−11.69** | — | 50 | 2.42 | −142.00 | 10.98 | −152.98 |
| KXNBASTATLEADER-273PM | 3 | 0.82 | −18.00 | 3.46 | −21.46 | (added legs have no bid) | 50 | 1.59 | −59.00 | 8.40 | −67.40 |
| KXNBASTATLEADER-27MPG | 4 | 0.34 | −66.00 | 2.16 | −68.16 | 0.38 / −62.00 / −64.43 | 50 | 2.10 | −110.00 | 13.94 | −123.94 |

- **Sizes.** No basket has gross > −2c, so the size column is not required. For reference, the minimum best-level sizes for (a) were: MVP 162.43, ROY 5.33, PPG 29.47, BPG 98.93.
- **Why the baskets are far from 1.** Σ YES ask is 1.07 to 2.85, mostly because of 1c–2c asks on long-shot legs with no bid. Σ YES bid is at most 0.91, because most legs have no YES bid at all.
- **Top of book, from the event pages:**
  - MVP: Wembanyama 0.69/0.70, Dončić 0.14/0.16, Antetokounmpo 0.04/0.05.
  - ROY: Acuff 0.43/0.45, Lendeborg 0.24/0.27, Dybantsa 0.12/0.13, Boozer 0.08/0.09.
  - DPOY: Wembanyama 0.81/0.85, Camara none/0.08, Daniels 0.03/0.08.
  - PPG: Dončić 0.75/0.79, Wembanyama 0.10/0.12, Gilgeous-Alexander 0.04/0.07.
  - BPG: Wembanyama 0.89/0.92.

## Results: conjunction (3 checks)

Quotes come from `get_market` at 04:12:29.85–.86Z and match the event pages at 04:10:54Z, 04:11:24Z and 04:11:35Z. The conjunction and MVP quotes were unchanged again at 04:16:15.5Z.

| Market | YES bid (size) | YES ask (size) |
|---|---|---|
| KXNBAMVPDPOY-27-VWEMBANYAMA1 (MVP and DPOY) | 0.71 (28.38) | 0.75 (78.65) |
| KXNBAMVP-27-VWEMBANYAMA1 | 0.69 (730.57) | 0.70 (13587.31) |
| KXNBADPOY-27-VWEMBANYAMA1 | 0.81 (90.17) | 0.85 (259.92) |

| Check | Trade | Gross | Fees | Net | Size at best |
|---|---|---|---|---|---|
| Upper bound vs MVP leg: conj bid 0.71 > MVP ask 0.70 | buy conj NO @0.29 + buy MVP YES @0.70 | **+1.00c** | 1.45 + 1.47 = 2.92 | **−1.92c** | **28.38** (conj YES bid 0.71) vs 13587.31 (MVP NO bid 0.30) |
| Upper bound vs DPOY leg: 0.71 vs DPOY ask 0.85 | buy conj NO @0.29 + buy DPOY YES @0.85 | −14.00c | 1.45 + 0.90 = 2.35 | −16.35c | n/a |
| Lower (Fréchet) bound: conj ask 0.75 vs 0.69 + 0.81 − 1 = 0.50 | buy conj YES @0.75 + MVP NO @0.31 + DPOY NO @0.19 | −25.00c | 1.32 + 1.50 + 1.08 = 3.90 | −28.90c | n/a |

**Orderbooks.** Each orderbook shows the top 10 bid levels per side and is marked `truncated: true`. The orderbook responses have no `fetched_at`; they were read between 04:11:35Z and 04:12:29Z. The book for the conjunction was read again at about 04:16:15Z and was identical.

- **Conjunction:**
  - YES bids: 0.71×28.38, 0.68×77.64, 0.67×110.00, 0.66×119.63, 0.65×7.00, 0.64×229.81, 0.63×104.00, 0.60×742.81, 0.59×68.00, 0.58×54.46.
  - NO bids: 0.25×78.65, 0.24×150.00, 0.23×400.00, 0.21×178.54, 0.20×440.35, 0.19×2278.10, 0.18×1000.00, 0.14×79.00, 0.13×46.06, 0.12×539.90.
  - Only the 0.71 level (28.38 contracts) is above the 0.70 MVP ask. The whole edge is about $0.28 gross and about −$0.54 net.
- **MVP Wembanyama:**
  - YES bids: 0.69×730.57, 0.68×675.00, 0.67×1312.32, 0.66×3089.86, 0.65×100.00, 0.64×127.00, 0.62×81.00, 0.60×75.00, 0.59×108.00, 0.41×750.23.
  - NO bids: 0.30×13587.31, 0.29×926.30, 0.28×1799.00, 0.26×279.32, 0.25×1093.14, 0.24×501.70, 0.23×81.00, 0.22×218.62, 0.21×806.00, 0.20×25040.44.
- **DPOY Wembanyama:**
  - YES bids: 0.81×90.17, 0.80×95.00, 0.79×2000.00, 0.78×78.54, 0.77×250.00, 0.76×149.52, 0.75×5.77, 0.54×674.39, 0.53×181.00, 0.52×296.00.
  - NO bids: 0.15×259.92, 0.14×512.16, 0.13×299.02, 0.12×1026.67, 0.11×198.68, 0.10×1512.50, 0.09×429.04, 0.08×132.45, 0.07×174.00, 0.06×144.00.

**Is the +1c a lock under the rules?** Across ordinary outcomes, yes:

| Outcome | Conj NO | MVP YES | Total |
|---|---|---|---|
| Both awards | 0 | 1 | 1 |
| MVP only | 1 | 1 | 2 |
| No MVP | 1 | 0 | 1 |

There is one gap: a co-MVP outcome.
- KXNBAMVP-27 has a separate `Tie/Co-Winners` leg (KXNBAMVP-27-TIE, ask 0.01, no bid). Neither the MVP player-leg rules nor the conjunction rules say how a shared award settles.
- If Wembanyama shared MVP and won DPOY, and Kalshi resolved the Tie leg YES but the Wembanyama MVP leg NO while the conjunction resolved YES, the pair would pay 0 on a 0.99 outlay.
- This is a tail risk, but it means the lock depends on how Kalshi interprets the rules, not only on the rules text.
- There is also a timing difference. The conjunction's `expected_expiration_time` is 2027-06-20T14:00Z and the MVP leg's is 2027-07-31T14:00Z, so capital is tied up about 7 months for 1c gross.

**Other conjunction series.** I searched "MVP and DPOY", "NBA triple crown", "win MVP and championship", "NBA award specials" and "to win MVP and Finals MVP" (fetched 04:12:36–04:16:01Z). The only player-keyed "X and Y" market found is KXNBAMVPDPOY-27, and it has a single market.

KXNBAMVPCHAMP-27 ("Regular Season MVP to Win the NBA Finals", ticker -Y) is a conjunction over an unknown player-to-team mapping, not over listed legs. It has no simple coherence bound against the MVP and champion books, so I did not price it.

## Rules quotes

**Award events.** All give these settlement sources: "the Governing League" (nba.com) and ESPN.

- MVP, rules_primary: "If <player> wins the Pro Basketball Most Valuable Player in the 2026-27 season, then the market resolves to Yes." 49 legs use this text; 1 leg (KLEONARD2) says "MVP". rules_secondary contains only the trademark disclaimer: "Kalshi is not affiliated, associated, authorized, endorsed by, or in any way officially connected with the Governing League…". There is no tie or no-winner clause. Ties are covered only by the KXNBAMVP-27-TIE leg: "If Tie/Co-Winners wins the Pro Basketball Most Valuable Player in the 2026-27 season, then the market resolves to Yes."
- DPOY, SIXTH and ROY have the same structure: disclaimer-only rules_secondary plus a `Tie/Co-Winners` leg. The DPOY tie leg reads: "If Tie/Co-Winners wins Pro Basketball Defensive Player of the Year in the 2026-27 season, then the market resolves to Yes."
- MIMP, CLUTCH and COY, rules_secondary: "If multiple players are awarded, “Yes” positions will pay $1/N (rounded down to the nearest cent), where N is the number of awarded players, and “No” positions will pay 1 minus the "Yes" payout." COY says "coaches" in place of "players".
- MVP and DPOY conjunction, rules_primary: "If Victor Wembanyama wins the Most Valuable Player (MVP) and Defensive Player of the Year (DPOY) awards in the 2026-27 Pro Basketball season, then the market resolves to Yes." rules_secondary: "Victor Wembanyama must win both the MVP and DPOY awards in the 2026-27 Pro Basketball season in order for the market to resolve to Yes. If Victor Wembanyama wins one of those awards but not the other, the market will resolve to No." It has no co-winner clause.

**Stat leaders** (all 7 events, identical rules_secondary):
- rules_primary: "If <player> leads the NBA in <stat> per game (<ABBR>) for the 2026-27 regular season, then the market resolves to Yes."
- rules_secondary: "League minimum qualification thresholds apply. Only regular season statistics count. … If a player is traded or otherwise plays for more than one team during the season, his statistics from all teams are combined. In the event of a tie among multiple players, “Yes” positions will pay $1/N (rounded down to the nearest cent), where N is the number of tied players, and “No” positions will pay 1 minus the "Yes" payout."

**Exhaustiveness.** No event lists an "Other" or "Field" outcome. No rules text says what happens when the award or stat title goes to a player without a market, or when no award is given. Exhaustiveness is therefore **not** established for any event, and check (b) is informational only.

**Exclusivity.** Every event in the screen (all but the conjunction) is flagged `mutually_exclusive: true`. Combined with the $1/N rules, this keeps check (a)'s worst case at |S| − 1.
- Events with a Tie leg (MVP, DPOY, SIXTH, ROY) have the same gap as above: in a co-winner case the rules text does not say whether player legs or the Tie leg resolve YES.
- If both co-winners and the Tie leg all resolved YES, a NO basket could lose more than the bound. This is moot here, because every (a) check is far negative.

## Anything odd

1. **Truncated pages leave out favorites.** The SPG page (50 legs, `more:true`) did not include Dyson Daniels. His market KXNBASTATLEADER-27SPG-DDANIELS5 is 0.78/0.85, the clear favorite. The page's own Σ YES bid was only 0.06. The SIXTH page left out Jrue Holiday (0.23/0.24), and the CLUTCH page left out Cooper Flagg (0.09/0.15). Page order is not by price, so a truncated page of Kalshi futures is not "the top 50".
2. **The conjunction book looks static.** Quotes and sizes were identical in three reads over about 5 minutes (0.71×28.38 / 0.75×78.65). 24h volume is 90.09 and OI is 4917.74, against 684763.48 lifetime volume on the MVP leg.
   - The +1c incoherence sits on one small resting bid. It could be a stale order that anyone can hit, or simply the conjunction pricing about 1c rich against MVP.
3. **Fees decide it.** At p ≈ 0.70 the taker fee is about 1.45c per leg, so a 1c gap is −1.92c net. It would need a gap of at least 3c to clear taker fees on both legs.
4. **Long-shot ask walls.** Many legs have no YES bid and a 1c YES ask with very large size. For example, KXNBAMVP-27-KLEONARD2 shows 468180.05 at 0.01, and KXNBAMVP-27-TIE shows 357974.43 at 0.01. This is why Σ YES ask is far above 1 and why (b) is so negative.
5. **Book details.**
   - The orderbook tool returns no `fetched_at`.
   - The MVP Wembanyama YES bid size changed from 740.57 (event page, 04:10:54Z) to 730.57 (`get_market`, 04:12:29Z) at the same 0.69 price.
   - The DPOY event's close_time is 2028-06-30T22:23:00Z, an odd minute. Other award events close at 14:00Z.
6. **Paging.** Cursor paging is broken, as before, so each event was read only at limit=50.

## Files

- Raw tool outputs, saved unedited, are in the session scratchpad at `/tmp/claude-0/-home-claude-kalshi-capital/fbf294bf-3ec7-5cc4-ba95-a55e1c653c3d/scratchpad/raw/`. The ROY and COY pages came back inline, and their quotes were transcribed into `ROY_inline.json` and `COY_inline.json`.
- Scripts are at `/tmp/claude-0/-home-claude-kalshi-capital/fbf294bf-3ec7-5cc4-ba95-a55e1c653c3d/scratchpad/scripts/compute.py`, with `inspect.py` in the same folder.
- The scratchpad is temporary. No repo file other than this report was written, and nothing was committed.
