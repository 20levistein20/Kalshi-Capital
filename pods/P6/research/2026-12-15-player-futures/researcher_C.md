# P6 researcher C: player-keyed season futures (NFL 2026-27, NHL 2026-27), 2026-12-15 04:10–04:18Z

**Scope.** NFL and NHL award winners, NFL stat leaders, player season-total threshold ladders and the rule-implied
cross-series pairs. Every price below comes from the public Kalshi connector (`search_markets`, `get_event_odds` with
limit 50, `get_market`, `get_market_orderbook`). I called no account, order, alert or perps tool. Reads ran from
04:10:50Z (first search) to 04:17:58Z (last `get_market`). Legs of one check can be up to ~5 min apart, and the
connector gives no quote timestamps.

## Bottom line

**147 lock checks: gross > 0 = 0, gross = 0 = 3, net > 0 = 0.** That is 18 exclusive-basket NO-all checks, 107
same-series ladder pairs, 18 cross-series ladder pairs (McDavid's per-player ladder against the 90+/110+ rungs) and
4 fantasy #1 ⇒ top-3 pairs. I also computed 18 YES-all basket checks. None can lock, because no event lists an
"Other" or field leg, and in any case every complete event has Σ YES ask ≥ 1.23. Another 170 ladder pairs and 34
fantasy pairs could not be checked: the high rung had no YES bid or the low rung had no YES ask.

- **Best by net: −0.14c/contract (gross 0).** Buy YES `KXNFLSEASONPASSYDS-27C3000-MWILLIS2` at 0.01 and NO
  `KXNFLSEASONPASSYDS-27C3500-MWILLIS2` at 0.99 (its YES bid is 0.01). This is the 1-cent floor: both legs sit at
  0.01, so the $1.00 cost equals the $1 floor payout. Displayed size: YES ask 445.64 (C3000, NO bid 0.99×445.64)
  and YES bid 0.01×160.56 (C3500). The same 0/−0.14c holds for Willis 4000+ against 3000+, with the C4000 YES bid
  at 0.01×54.07. Fetched 04:14:11.37Z (C3000) and 04:13:35.11Z (C3500), and confirmed by the orderbooks at
  04:16:38–04:17:58Z. Under the per-contract fee rounding of earlier P6 screens (1c per leg) this is −2c.
- **Best basket: `KXLEADERNFLRUSHYDS-27`, Σ YES bid = 1.000 exactly → NO-all gross 0.00, net −4.61c.** The bid
  legs are JGIBBS0 0.44×10.20, JCOOK4 0.33×28, CHUBBARD30 0.20×28, BIRVING7 0.02×126.02 and BROBINSON7 0.01×22.76,
  so the depth is 10.2 contracts (Gibbs). Event read 04:12:19.15Z, orderbooks 04:16:38–04:17:58Z, and a Gibbs
  re-read at 04:17:58.39Z was unchanged (0.44/0.46).
- **Nothing is gross-positive.** The P6 result carries over: these books are coherent to within one tick. Beyond
  the 1c tails, the ladders are wide (often 10–60c), and a wide ladder cannot produce bid(high) > ask(low).

## Method

- **Check 1, exclusive basket.** NO on every leg that has a YES bid costs Σ(1 − yb). At most one of those legs pays
  YES, so the position pays at least n − 1. Gross = Σyb − 1. Legs without a bid have no NO ask and are left out,
  which only lowers the bound. YES-all gross = 1 − Σya, and it counts as a lock only with an exhaustive leg in the
  rules text.
- **Check 2/3, implication A ⇒ B** (higher threshold ⇒ lower threshold, #1 QB ⇒ top-3 QB). Buy YES B at ya(B) and
  NO A at 1 − yb(A). Gross = yb(A) − ya(B). The ladder table includes every ordered pair of rungs for a player,
  adjacent or not.
- **Fee.** Taker fee per contract = ceil(0.07·p·(1−p)·100 contracts, to the cent)/100, charged on each leg at its
  execution price. At p = 0.01 or 0.99 this is $0.0007/contract.
- **Sizes** are the displayed best level. Every check with gross > −2c was confirmed with `get_market_orderbook`.
  The orderbook results have no `fetched_at`. They were read between 04:16:38Z (the previous call) and 04:17:58Z
  (the next call).

## Rules quotes

**Exclusivity.** All 18 basket events carry `mutually_exclusive: true` and `collateral_return_type: "MECNET"`.
- NFL AP awards (MVP/OPOY/DPOY/OROY/DROY/CPOY): "If Kirk Cousins wins the Pro Football AP Regular Season MVP in the
  2026-27 season, then the market resolves to Yes." `rules_secondary` is only the trademark disclaimer.
  - **Ties.** Each NFL award lists a tie leg, e.g. `KXNFLMVP-27-TIE`: "If Tie/Co-Winners wins the Pro Football AP
    Regular Season MVP in the 2026-27 season, then the market resolves to Yes." No text says whether the
    co-winners' own legs then resolve No. If they also resolve Yes, a NO-all basket pays n − 3, not n − 1. A
    Σyb > 1 lock on an NFL award therefore needs that read from Kalshi first.
- NHL Vezina, Norris, Calder, Richard and Art Ross: "If multiple participants tie for the award, "Yes" positions
  will pay $1/N (rounded down to the nearest cent), where N is the number of tied participants, and "No" positions
  will pay $1 minus the "Yes" payout." Total YES ≤ $1, so NO-all keeps its floor.
  - **Hart has no tie clause.** Its `rules_secondary` is only the disclaimer.
- NFL leaders (pass yds, rush yds, rec yds, pass TD, sacks): "If Jahmyr Gibbs leads Pro Football in rushing yards
  for the 2026-2027 regular season..." plus `rules_secondary`: "...Participants who do not play any games due to
  injury, suspension, retirement, or other reasons resolve to No. League minimum qualification thresholds apply. In
  case of exact ties where the league does not declare a single winner, tied participants receive a proportional
  payout."
- Fantasy #1 QB (`KXNFLFFLEADER-27QB`, also MECNET): "If J.J. McCarthy finishes #1 in scoring among quarterbacks
  for the 2026-27 Pro Football regular season..." with "Sleeper's FFL Points Per Reception (PPR) scoring". It has
  no tie clause.

**Exhaustiveness.** No basket in this family has an "Other", "Field" or "No winner" leg. The only extra leg is the
NFL "Tie/Co-Winners". Kalshi can add players, so YES-all is never a lock here.

**Implications used.**
- NFL passing ladders: "If Tyler Shough records 4000+ passing yards during the 2026-27 Pro Football regular
  season, then the market resolves to Yes." The rungs are C3000, C3500, C4000 and C4500, the same series and
  wording, so a higher rung implies a lower one.
- NHL rung series `KXNHLSEASONPPTS-27C{90,100,110}`: "If Zach Werenski records at least 100 points during the
  2026-27 NHL regular season..." The 90 and 110 rungs say "scores at least". `rules_secondary`: "Points = Goals +
  Assists. This market refers to regular season stats only."
- Per-player series `KXNHLPSEASONPOINTS-27CMCDAVID97-{120..200}`: "If Connor McDavid scores at least 120 Points
  during the 2026-27 NHL regular season, then the market resolves to Yes." Its `rules_secondary` is empty. The
  stat is the same, so 120+ ⇒ 110+ ⇒ 90+ holds across the two series.
  - **Caveat.** The per-player series does not restate "Goals + Assists". I treat "Points" as the standard NHL
    stat.
- Fantasy #1 QB ⇒ top-3 QB (`KXNFLFFLEADERTOP-27QBT3`): both use Sleeper PPR. The top-3 rule: "If a tie remains
  at the Top 3 cutoff, count $1 for each qualifying place still open and divide that amount equally among all
  quarterbacks in the tie..." The implication fails only in a ≥4-way exact tie for #1, which is negligible.

**Not counted as implications.**
- **MVP winner ⇒ MVP finalist** (`KXNFLAWARDFIN-27MVP`). The rules say: "In the event that finalists are not
  announced and reported by one of the Source Agencies prior to the award winner being announced, then all
  markets resolve to No." The winner can therefore resolve Yes while the finalist leg resolves No. I computed it
  for information only. The best case is Purdy: MVP bid 0.74 against finalist ask 0.98, gross −24c.
- **Stat-leader against threshold rungs, and Art Ross against points rungs.** The rules make no implication
  (brief).
- **MVP specials (age, division, conference).** These would need player attributes that are not in the rules.
- **No "wins X and Y" conjunctions or "rookie wins MVP" markets** appeared in the searches I ran.

## Check 4: multivariate/parlay (KXMVE)

- `search_markets("KXMVE")` (04:16:19.23Z) returned **0 results** (`upstream_total_results: 0`).
- `search_markets("parlay")` (04:16:21.40Z) returned 10 unrelated events (next-team, NBA games, bills), with no
  KXMVE ticker.
- `get_market("KXMVENFLSINGLEGAME")` returned **HTTP 404**. This was a guessed series-style string, not a known
  market ticker, so it only shows that the guess does not resolve.

As far as these tools show, combo markets are not visible to the public connector.

## Odd things

1. **Pagination is broken.** As on 12-14, `next_cursor` was rejected ("pagination cursor is invalid, expired...")
   when reused immediately with the same limit. `KXNFLOPOTY-27` and `KXNFLDPOTY-27` are therefore page 1 of 50
   only. I added legs named in search results through `get_market`:
   - OPOY: ABRO 0.01 ask (04:15:47.55Z) and AJEA 0.01 ask (04:15:47.57Z).
   - DPOY: FWAR 0.36/0.38 (04:15:49.40Z) and JSIM 0.26/0.27 (04:15:49.45Z). Page 1 lacked both DPOY favourites.
   - The OPOY Σyb is 0.98 on page 1, so a hidden leg with a bid of 3c or more would push it over 1. The two known
     page-2 names have no bid.
2. **Responses under ~50 KB came back inline, not saved.** I hand-transcribed 10 events into the screen:
   `KXNFLCPOTY-27`, the four passing rungs, the three NHL points rungs and McDavid's ladder. I double-checked the
   best cases against orderbooks and they matched. The other figures carry transcription risk, so re-read before
   acting.
3. **The brief's `KXNHLSEASONPTS` is team points** (e.g. `KXNHLSEASONPTS-27WSH`). The player series are
   `KXNHLSEASONPPTS` (one event per threshold) and `KXNHLPSEASONPOINTS` (one event per player). There is also a
   per-player goals series, `KXNHLPSEASONGOALS-27MCELEBRINI71`, which I did not screen.
4. **Hart trades in tenths of a cent** (e.g. KKAPRIZOV97 0.034/0.04, LULLMARK35 0.01/0.046). Other NHL and NFL
   books use 1c ticks.
5. **Ladder books carry stale, dominated quotes that are not locks.** They point the wrong way: the higher rung
   costs more than the lower one.
   - Darnold: C4500 ask 0.77 against C4000 ask 0.02.
   - Murray: C4500 ask 0.57 against C4000 ask 0.02.
   - Bo Nix: C3000 ask 0.85 against C3500 ask 0.47.
   - Cam Ward: C4500 ask 0.84 equals C3500 ask 0.84.
   - McDavid: the 190+ bid (0.02) is above the 180+ bid (0.01).
   These are resting NO bids at high rungs, apparently never refreshed. They matter to a maker, not to a taker
   lock.
6. **McDavid is incoherent across series, but only in a direction we cannot lock.** The per-player 120+ market is
   0.90/0.93, yet `KXNHLSEASONPPTS-27C110-CMCDAVID97` is 0.41/0.98 and `C100-CMCDAVID97` is 0.81/no ask. The 120+
   bid of 0.90 bounds P(100+) from below.
   - **What would lock.** Any YES offer on C100 or C110 below 0.90 would lock against NO 120+ at 0.10. The pair
     pays at least $1 in every outcome: 1 at 120+, 2 between 100 and 119, and 1 below 100.
   - **Why it does not.** No such offer exists: C100 has no ask and C110 asks 0.98. The two series' bids are 9c
     and 49c apart, which looks like separate quoters with no cross-series arbitrage.
   - **Watch item.** This is the one place in the family where a fresh offer would create a lock, so it is a
     candidate for re-reads.
7. **Many NHL 100+/110+ legs have no quote on either side** (e.g. Panarin and Keller at C100; 14 of 30 legs at
   C110). Several passing rungs are effectively settled at 0.99 bid with no ask (Prescott and Young at C3500,
   Lawrence at C3000).

## Files

Working data and the screen (scratchpad, not committed): `rows.json`, `checks.json`, `screen.py` and `ingest.py` in
/tmp/claude-0/-home-claude-kalshi-capital/fbf294bf-3ec7-5cc4-ba95-a55e1c653c3d/scratchpad/pf/. `screen.py` asserts
a planted control (yb 0.60 against ya 0.50 must be net-positive).

### Events read

| Event | Title | mutually_exclusive | legs read | complete? | fetched_at (event) | how captured |
|---|---|---|---|---|---|---|
| KXNFLMVP-27 | MVP Winner? | True | 49 | yes (more_available=false) | 2026-12-15T04:11:10.599095799Z | parsed from saved result |
| KXNFLOPOTY-27 | Offensive Player of the Year Winner? | True | 52 | NO, page 1 of 50 (cursor rejected) | 2026-12-15T04:11:23.641588303Z | parsed from saved result + get_market legs |
| KXNFLOROTY-27 | Offensive Rookie of the Year Winner? | True | 43 | yes (more_available=false) | 2026-12-15T04:11:23.646393913Z | parsed from saved result |
| KXNFLDROTY-27 | Defensive Rookie of the Year Winner? | True | 40 | yes (more_available=false) | 2026-12-15T04:11:23.568856449Z | parsed from saved result |
| KXNFLDPOTY-27 | Defensive Player of the Year Winner? | True | 52 | NO, page 1 of 50 (cursor rejected) | 2026-12-15T04:11:35.52859643Z | parsed from saved result + get_market legs |
| KXNFLCPOTY-27 | Comeback Player of the Year Winner? | True | 23 | yes (more_available=false) | 2026-12-15T04:11:35.436176813Z | hand-transcribed from inline result |
| KXLEADERNFLPYDS-27 | Pro Football Passing Yards Leader | True | 29 | yes (more_available=false) | 2026-12-15T04:12:18.691674857Z | parsed from saved result |
| KXLEADERNFLRUSHYDS-27 | Pro Football Rushing Yards Leader | True | 29 | yes (more_available=false) | 2026-12-15T04:12:19.154117477Z | parsed from saved result |
| KXLEADERNFLRYDS-27 | Pro Football Receiving Yards Leader | True | 29 | yes (more_available=false) | 2026-12-15T04:12:19.166146991Z | parsed from saved result |
| KXLEADERNFLPTDS-27 | Pro Football Passing Touchdowns Leader | True | 29 | yes (more_available=false) | 2026-12-15T04:12:22.226648118Z | parsed from saved result |
| KXLEADERNFLSACKS-27 | Pro Football Sacks Leader | True | 29 | yes (more_available=false) | 2026-12-15T04:12:22.202577172Z | parsed from saved result |
| KXNHLHART-27 | NHL Hart Memorial Trophy | True | 40 | yes (more_available=false) | 2026-12-15T04:12:22.148515349Z | parsed from saved result |
| KXNHLVEZINA-27 | NHL Vezina Trophy | True | 48 | yes (more_available=false) | 2026-12-15T04:12:25.302167653Z | parsed from saved result |
| KXNHLNORRIS-27 | NHL James Norris Memorial Trophy | True | 36 | yes (more_available=false) | 2026-12-15T04:12:51.950904761Z | parsed from saved result |
| KXNHLCALDER-27 | NHL Calder Memorial Trophy | True | 42 | yes (more_available=false) | 2026-12-15T04:12:51.995570986Z | parsed from saved result |
| KXNHLRICHARD-27 | NHL Maurice "Rocket" Richard Trophy | True | 44 | yes (more_available=false) | 2026-12-15T04:12:54.11095623Z | parsed from saved result |
| KXNHLROSS-27 | NHL Art Ross Trophy | True | 47 | yes (more_available=false) | 2026-12-15T04:13:14.150496156Z | parsed from saved result |
| KXNFLSEASONPASSYDS-27C4000 | Pro Football: 4000+ Passing Yards Season | False | 30 | yes (more_available=false) | 2026-12-15T04:13:14.087572138Z | hand-transcribed from inline result |
| KXNFLSEASONPASSYDS-27C4500 | Pro Football: 4500+ Passing Yards Season | False | 30 | yes (more_available=false) | 2026-12-15T04:13:35.124879443Z | hand-transcribed from inline result |
| KXNFLSEASONPASSYDS-27C3500 | Pro Football: 3500+ Passing Yards Season | False | 26 | yes (more_available=false) | 2026-12-15T04:13:35.112195213Z | hand-transcribed from inline result |
| KXNFLSEASONPASSYDS-27C3000 | Pro Football: 3000+ Passing Yards Season | False | 20 | yes (more_available=false) | 2026-12-15T04:14:11.371853707Z | hand-transcribed from inline result |
| KXNHLSEASONPPTS-27C100 | NHL: 100+ Points Season | False | 30 | yes (more_available=false) | 2026-12-15T04:14:11.36740383Z | hand-transcribed from inline result |
| KXNHLPSEASONPOINTS-27CMCDAVID97 | Connor McDavid: Regular Season Points | False | 9 | yes (more_available=false) | 2026-12-15T04:14:40.944285508Z | hand-transcribed from inline result |
| KXNHLSEASONPPTS-27C110 | NHL: 110+ Points Season | False | 30 | yes (more_available=false) | 2026-12-15T04:14:50.107008501Z | hand-transcribed from inline result |
| KXNHLSEASONPPTS-27C90 | NHL: 90+ Points Season | False | 30 | yes (more_available=false) | 2026-12-15T04:15:57.354910422Z | hand-transcribed from inline result |
| KXNFLAWARDFIN-27MVP | MVP Finalists | False | 41 | yes (more_available=false) | 2026-12-15T04:16:23.886721456Z | parsed from saved result |
| KXNFLFFLEADER-27QB | Top Fantasy QB | True | 38 | yes (more_available=false) | 2026-12-15T04:16:38.469859729Z | parsed from saved result |
| KXNFLFFLEADERTOP-27QBT3 | Top 3 Fantasy QB | False | 38 | yes (more_available=false) | 2026-12-15T04:16:38.454474792Z | parsed from saved result |

### Check 1: exclusive baskets

| Event | legs | legs with a YES bid | Σ YES bid | NO-all gross c | NO-all net c | Σ YES ask | YES-all gross c | YES-all net c | best-bid sizes (contracts) |
|---|---|---|---|---|---|---|---|---|---|
| KXNFLMVP-27 | 49 | 5 | 0.940 | -6.00 | -8.67 | 1.430 | -43.00 | -48.97 | BPUR 0.74x2011.97, JBUR 0.09x6737.7, JALL 0.06x129, JSMI 0.04x498, CWIL 0.01x24740 |
| KXNFLOPOTY-27 (trunc) | 52 | 3 | 0.980 | -2.00 | -5.32 | 1.520 | -52.00 | -58.83 | JSMI 0.62x6029.51, JGIB 0.35x239.11, CHUBBARD30 0.01x4339.81 |
| KXNFLOROTY-27 | 43 | 4 | 0.930 | -7.00 | -8.58 | 1.380 | -38.00 | -42.58 | CTAT 0.84x5418.16, KCON 0.03x168.8, JCOL 0.03x1181, FMEN 0.03x3620.08 |
| KXNFLDROTY-27 | 40 | 4 | 0.980 | -2.00 | -3.66 | 1.390 | -39.00 | -43.39 | DBAI 0.86x1413.14, AREE 0.06x102.39, JROD 0.04x39, SSTY 0.02x569.76 |
| KXNFLDPOTY-27 (trunc) | 52 | 7 | 0.960 | -4.00 | -9.11 | 1.510 | -51.00 | -59.72 | FWAR 0.36x34.04, JSIM 0.26x15721.3, DWARD21 0.16x1545.41, BMAF 0.08x154.47, WAND 0.07x417.21, TWAT 0.02x361.54, DBAI 0.01x4641.8 |
| KXNFLCPOTY-27 | 23 | 4 | 0.970 | -3.00 | -5.84 | 1.230 | -23.00 | -27.48 | PMAHOMES15 0.74x1650.43, GKITTLE85 0.10x1, FWARNER54 0.08x1004.96, TDELL1 0.05x239.32 |
| KXLEADERNFLPYDS-27 | 29 | 6 | 0.830 | -17.00 | -20.75 | 1.300 | -30.00 | -36.67 | JBURROW9 0.52x3, JLOVE10 0.13x34.2, KCOUSINS8 0.08x14, DPRESCOTT4 0.06x44, JGOFF16 0.02x60.59, CSTROUD7 0.02x52.12 |
| KXLEADERNFLRUSHYDS-27 | 29 | 5 | 1.000 | +0.00 | -4.61 | 1.330 | -33.00 | -39.58 | JGIBBS0 0.44x10.2, JCOOK4 0.33x28, CHUBBARD30 0.20x28, BIRVING7 0.02x126.02, BROBINSON7 0.01x22.76 |
| KXLEADERNFLRYDS-27 | 29 | 2 | 0.950 | -5.00 | -6.64 | 1.290 | -29.00 | -32.63 | JSMITHNJIGBA11 0.84x61.4, CLAMB88 0.11x23.73 |
| KXLEADERNFLPTDS-27 | 29 | 7 | 0.890 | -11.00 | -15.10 | 1.280 | -28.00 | -34.58 | JBURROW9 0.49x1, BPURDY13 0.24x84, DPRESCOTT4 0.08x125, JLOVE10 0.04x400, CSTROUD7 0.02x394.85, KCOUSINS8 0.01x5.25, PMAHOMES15 0.01x200 |
| KXLEADERNFLSACKS-27 | 29 | 3 | 0.500 | -50.00 | -52.81 | 1.640 | -64.00 | -71.95 | WANDERSON51 0.27x60.38, BMAFE53 0.13x8, DBAILEY31 0.10x2.93 |
| KXNHLHART-27 | 40 | 12 | 0.939 | -6.10 | -7.65 | 1.486 | -48.60 | -53.70 | CMCDAVID97 0.85x14, KKAPRIZOV97 0.034x21.71, MCELEBRINI71 0.022x373.39, LULLMARK35 0.01x101, QHUGHES43 0.01x417, JHUGHES86 0.004x19.67, NKUCHEROV86 0.002x500, MTKACHUK19 0.002x500, JEICHEL9 0.002x2000, LDRAISAITL29 0.001x11000, DPASTRNAK88 0.001x865.6, AMATTHEWS34 0.001x999.6 |
| KXNHLVEZINA-27 | 48 | 9 | 0.890 | -11.00 | -15.70 | 1.610 | -61.00 | -70.39 | LULLMARK35 0.41x8.71, CHELLEBUYCK37 0.16x78.43, JOETTINGER29 0.13x129.93, JWALLSTEDT30 0.11x41.43, JHOFER30 0.03x59, JSAROS74 0.02x452, PKOCHETKOV52 0.01x79.1, ISOROKIN30 0.01x1535.63, AVASILEVSKIY88 0.01x5000 |
| KXNHLNORRIS-27 | 36 | 6 | 0.740 | -26.00 | -28.91 | 1.420 | -42.00 | -49.21 | EBOUCHARD2 0.56x78.11, QHUGHES43 0.11x186, CHUTSON44 0.03x14, CMAKAR8 0.02x2, RDAHLIN26 0.01x271, MSCHAEFER48 0.01x43.94 |
| KXNHLCALDER-27 | 42 | 7 | 0.800 | -20.00 | -22.45 | 1.510 | -51.00 | -58.14 | CHUTSON 0.67x4.17, ISTENBERG 0.04x299.82, JFOWLER 0.03x2, RKANTSEROV 0.02x1077.46, GMCKENNA 0.02x2004.28, RUFKO 0.01x21, IPROTAS 0.01x26.64 |
| KXNHLRICHARD-27 | 44 | 7 | 0.840 | -16.00 | -19.75 | 3.540 | -254.00 | -273.85 | LDRAISAITL29 0.48x2, CGAUTHIER61 0.27x8, CMCDAVID97 0.04x4.49, KCONNOR81 0.02x888, SREINHART13 0.01x1, JKYROU25 0.01x16, APANARIN72 0.01x1 |
| KXNHLROSS-27 | 47 | 1 | 0.850 | -15.00 | -15.90 | 1.410 | -41.00 | -45.32 | CMCDAVID97 0.85x46.38 |
| KXNFLFFLEADER-27QB | 38 | 4 | 0.980 | -2.00 | -5.95 | 1.450 | -45.00 | -51.88 | JBURROW9 0.48x49.28, JALLEN17 0.43x10.47, BPURDY13 0.05x13.07, DPRESCOTT4 0.02x71.8 |

### Checks 2-3: ladders and cross-series implications (every checkable pair, sorted by gross)

| # | kind | pair (high ⇒ low) | lock legs | gross c | net c |
|---|---|---|---|---|---|
| 1 | ladder | NFLPASSYDS:MWILLIS2 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-MWILLIS2 @0.01 + NO KXNFLSEASONPASSYDS-27C3500-MWILLIS2 @0.99 | +0.00 | -0.14 |
| 2 | ladder | NFLPASSYDS:MWILLIS2 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-MWILLIS2 @0.01 + NO KXNFLSEASONPASSYDS-27C4000-MWILLIS2 @0.99 | +0.00 | -0.14 |
| 3 | ladder | NFLPASSYDS:MWILLIS2 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-MWILLIS2 @0.02 + NO KXNFLSEASONPASSYDS-27C4000-MWILLIS2 @0.99 | -1.00 | -1.21 |
| 4 | ladder | NFLPASSYDS:LJACKSON8 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-LJACKSON8 @0.02 + NO KXNFLSEASONPASSYDS-27C4000-LJACKSON8 @0.99 | -1.00 | -1.21 |
| 5 | ladder | NFLPASSYDS:LJACKSON8 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-LJACKSON8 @0.02 + NO KXNFLSEASONPASSYDS-27C4000-LJACKSON8 @0.99 | -1.00 | -1.21 |
| 6 | ladder | NFLPASSYDS:DMAYE10 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-DMAYE10 @0.05 + NO KXNFLSEASONPASSYDS-27C4000-DMAYE10 @0.99 | -4.00 | -4.41 |
| 7 | ladder-cross | NHLPTS:CMCDAVID97 120+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.10 | -8.00 | -8.77 |
| 8 | ladder-cross | NHLPTS:CMCDAVID97 120+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.10 | -9.00 | -9.70 |
| 9 | ladder | NFLPASSYDS:JBURROW9 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-JBURROW9 @0.96 + NO KXNFLSEASONPASSYDS-27C4500-JBURROW9 @0.14 | -10.00 | -11.12 |
| 10 | ladder | NHLPTS:MCELEBRINI71 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-MCELEBRINI71 @0.92 + NO KXNHLSEASONPPTS-27C100-MCELEBRINI71 @0.19 | -11.00 | -12.60 |
| 11 | ladder | NFLPASSYDS:SDARNOLD14 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-SDARNOLD14 @0.12 + NO KXNFLSEASONPASSYDS-27C4000-SDARNOLD14 @0.99 | -11.00 | -11.81 |
| 12 | ladder | NFLPASSYDS:TSHOUGH6 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-TSHOUGH6 @0.16 + NO KXNFLSEASONPASSYDS-27C4000-TSHOUGH6 @0.99 | -15.00 | -16.02 |
| 13 | ladder | NFLPASSYDS:PMAHOMES15 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-PMAHOMES15 @0.99 + NO KXNFLSEASONPASSYDS-27C4000-PMAHOMES15 @0.16 | -15.00 | -16.02 |
| 14 | ladder | NHLPTS:NSUZUKI14 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-NSUZUKI14 @0.26 + NO KXNHLSEASONPPTS-27C100-NSUZUKI14 @0.89 | -15.00 | -17.04 |
| 15 | ladder | NHLPTS:DPASTRNAK88 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-DPASTRNAK88 @0.26 + NO KXNHLSEASONPPTS-27C100-DPASTRNAK88 @0.89 | -15.00 | -17.04 |
| 16 | ladder | NHLPTS:NKUCHEROV86 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-NKUCHEROV86 @0.44 + NO KXNHLSEASONPPTS-27C100-NKUCHEROV86 @0.73 | -17.00 | -20.11 |
| 17 | ladder | NHLPTS:CMCDAVID97 190+ vs 170+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.19 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -17.00 | -18.22 |
| 18 | ladder | NHLPTS:CMCDAVID97 200+ vs 170+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.19 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -17.00 | -18.22 |
| 19 | ladder | NHLPTS:CMCDAVID97 130+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.24 | -17.00 | -18.74 |
| 20 | ladder | NHLPTS:CMCDAVID97 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLSEASONPPTS-27C100-CMCDAVID97 @0.19 | -18.00 | -19.15 |
| 21 | ladder | NHLPTS:CMCDAVID97 180+ vs 170+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.19 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -18.00 | -19.15 |
| 22 | ladder | NHLPTS:CMCDAVID97 160+ vs 150+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.44 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -20.00 | -23.01 |
| 23 | ladder | NHLPTS:CMCDAVID97 150+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.59 | -21.00 | -24.35 |
| 24 | ladder | NFLPASSYDS:TLAWRENCE16 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-TLAWRENCE16 @0.96 + NO KXNFLSEASONPASSYDS-27C4000-TLAWRENCE16 @0.26 | -22.00 | -23.62 |
| 25 | ladder-cross | NHLPTS:CMCDAVID97 130+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.24 | -22.00 | -23.42 |
| 26 | ladder-cross | NHLPTS:CMCDAVID97 130+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.24 | -23.00 | -24.35 |
| 27 | ladder | NHLPTS:CMCDAVID97 140+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.43 | -25.00 | -27.76 |
| 28 | ladder | NHLPTS:EBOUCHARD2 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-EBOUCHARD2 @0.46 + NO KXNHLSEASONPPTS-27C110-EBOUCHARD2 @0.80 | -26.00 | -28.86 |
| 29 | ladder | NHLPTS:KKAPRIZOV97 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-KKAPRIZOV97 @0.59 + NO KXNHLSEASONPPTS-27C100-KKAPRIZOV97 @0.68 | -27.00 | -30.23 |
| 30 | ladder | NHLPTS:JEICHEL9 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-JEICHEL9 @0.58 + NO KXNHLSEASONPPTS-27C100-JEICHEL9 @0.70 | -28.00 | -31.18 |
| 31 | ladder | NHLPTS:CMCDAVID97 200+ vs 190+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.31 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -29.00 | -30.64 |
| 32 | ladder | NHLPTS:NMACKINNON29 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-NMACKINNON29 @0.34 + NO KXNHLSEASONPPTS-27C110-NMACKINNON29 @0.95 | -29.00 | -30.92 |
| 33 | ladder | NHLPTS:CMCDAVID97 170+ vs 150+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.44 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -29.00 | -31.63 |
| 34 | ladder | NFLPASSYDS:GSMITH7 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-GSMITH7 @0.34 + NO KXNFLSEASONPASSYDS-27C4500-GSMITH7 @0.99 | -33.00 | -34.65 |
| 35 | ladder | NHLPTS:CMCDAVID97 190+ vs 180+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.37 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -35.00 | -36.78 |
| 36 | ladder | NHLPTS:CMCDAVID97 200+ vs 180+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.37 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -35.00 | -36.78 |
| 37 | ladder | NHLPTS:CMCDAVID97 140+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.43 | -36.00 | -38.18 |
| 38 | ladder | NHLPTS:CMCDAVID97 160+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -38.00 | -40.93 |
| 39 | cross-FF#1<=Top3 | DPRESCOTT4 | YES KXNFLFFLEADERTOP-27QBT3-DPRESCOTT4 @0.4 + NO KXNFLFFLEADER-27QB-DPRESCOTT4 @0.98 | -38.00 | -39.82 |
| 40 | cross-FF#1<=Top3 | JBURROW9 | YES KXNFLFFLEADERTOP-27QBT3-JBURROW9 @0.87 + NO KXNFLFFLEADER-27QB-JBURROW9 @0.52 | -39.00 | -41.55 |
| 41 | ladder | NHLPTS:CMCDAVID97 150+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.59 | -41.00 | -43.74 |
| 42 | ladder-cross | NHLPTS:CMCDAVID97 140+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.43 | -41.00 | -42.86 |
| 43 | ladder | NHLPTS:CMCDAVID97 170+ vs 160+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.56 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -41.00 | -43.63 |
| 44 | ladder | NFLPASSYDS:BNIX10 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-BNIX10 @0.85 + NO KXNFLSEASONPASSYDS-27C3500-BNIX10 @0.57 | -42.00 | -44.62 |
| 45 | ladder | NHLPTS:CMCDAVID97 190+ vs 150+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.44 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -42.00 | -43.87 |
| 46 | ladder | NHLPTS:CMCDAVID97 200+ vs 150+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.44 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -42.00 | -43.87 |
| 47 | ladder-cross | NHLPTS:CMCDAVID97 140+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.43 | -42.00 | -43.79 |
| 48 | ladder | NFLPASSYDS:SDARNOLD14 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-SDARNOLD14 @0.44 + NO KXNFLSEASONPASSYDS-27C4000-SDARNOLD14 @0.99 | -43.00 | -44.80 |
| 49 | ladder | NHLPTS:CMCDAVID97 180+ vs 150+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.44 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -43.00 | -44.80 |
| 50 | ladder | NHLPTS:JGUENTZEL59 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-JGUENTZEL59 @0.46 + NO KXNHLSEASONPPTS-27C100-JGUENTZEL59 @0.97 | -43.00 | -44.95 |
| 51 | ladder | NFLPASSYDS:DPRESCOTT4 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-DPRESCOTT4 @0.94 + NO KXNFLSEASONPASSYDS-27C4500-DPRESCOTT4 @0.50 | -44.00 | -46.15 |
| 52 | ladder | NFLPASSYDS:JALLEN17 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-JALLEN17 @0.95 + NO KXNFLSEASONPASSYDS-27C4000-JALLEN17 @0.50 | -45.00 | -47.09 |
| 53 | ladder | NFLPASSYDS:BNIX10 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-BNIX10 @0.47 + NO KXNFLSEASONPASSYDS-27C4000-BNIX10 @0.99 | -46.00 | -47.82 |
| 54 | ladder | NFLPASSYDS:MSTAFFORD9 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-MSTAFFORD9 @0.92 + NO KXNFLSEASONPASSYDS-27C4000-MSTAFFORD9 @0.54 | -46.00 | -48.26 |
| 55 | ladder | NHLPTS:CMCDAVID97 170+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -47.00 | -49.55 |
| 56 | cross-FF#1<=Top3 | JALLEN17 | YES KXNFLFFLEADERTOP-27QBT3-JALLEN17 @0.91 + NO KXNFLFFLEADER-27QB-JALLEN17 @0.57 | -48.00 | -50.30 |
| 57 | ladder | NFLPASSYDS:MSTAFFORD9 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-MSTAFFORD9 @0.5 + NO KXNFLSEASONPASSYDS-27C4500-MSTAFFORD9 @0.99 | -49.00 | -50.82 |
| 58 | ladder | NHLPTS:EBOUCHARD2 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-EBOUCHARD2 @0.88 + NO KXNHLSEASONPPTS-27C100-EBOUCHARD2 @0.61 | -49.00 | -51.41 |
| 59 | ladder | NFLPASSYDS:TSHOUGH6 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-TSHOUGH6 @0.52 + NO KXNFLSEASONPASSYDS-27C3500-TSHOUGH6 @0.98 | -50.00 | -51.89 |
| 60 | ladder | NFLPASSYDS:TSHOUGH6 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-TSHOUGH6 @0.52 + NO KXNFLSEASONPASSYDS-27C4000-TSHOUGH6 @0.99 | -51.00 | -52.82 |
| 61 | ladder | NFLPASSYDS:CWILLIAMS18 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-CWILLIAMS18 @0.98 + NO KXNFLSEASONPASSYDS-27C3500-CWILLIAMS18 @0.54 | -52.00 | -53.88 |
| 62 | ladder | NHLPTS:CMCDAVID97 150+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.59 | -52.00 | -54.16 |
| 63 | ladder | NFLPASSYDS:CWILLIAMS18 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-CWILLIAMS18 @0.54 + NO KXNFLSEASONPASSYDS-27C4000-CWILLIAMS18 @0.99 | -53.00 | -54.81 |
| 64 | ladder | NHLPTS:MRANTANEN96 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-MRANTANEN96 @0.56 + NO KXNHLSEASONPPTS-27C100-MRANTANEN96 @0.97 | -53.00 | -54.94 |
| 65 | ladder | NHLPTS:KKAPRIZOV97 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-KKAPRIZOV97 @0.59 + NO KXNHLSEASONPPTS-27C110-KKAPRIZOV97 @0.94 | -53.00 | -55.10 |
| 66 | ladder | NHLPTS:CMCDAVID97 190+ vs 160+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.56 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -54.00 | -55.87 |
| 67 | ladder | NHLPTS:CMCDAVID97 200+ vs 160+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.56 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -54.00 | -55.87 |
| 68 | ladder | NHLPTS:KKAPRIZOV97 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-KKAPRIZOV97 @0.61 + NO KXNHLSEASONPPTS-27C110-KKAPRIZOV97 @0.94 | -55.00 | -57.07 |
| 69 | ladder | NHLPTS:CMCDAVID97 180+ vs 160+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.56 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -55.00 | -56.80 |
| 70 | cross-FF#1<=Top3 | BPURDY13 | YES KXNFLFFLEADERTOP-27QBT3-BPURDY13 @0.61 + NO KXNFLFFLEADER-27QB-BPURDY13 @0.95 | -56.00 | -58.01 |
| 71 | ladder-cross | NHLPTS:CMCDAVID97 150+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.59 | -57.00 | -58.84 |
| 72 | ladder | NHLPTS:CMCDAVID97 160+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -58.00 | -60.32 |
| 73 | ladder | NHLPTS:CMCDAVID97 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.59 | -58.00 | -59.77 |
| 74 | ladder-cross | NHLPTS:CMCDAVID97 150+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-150 @0.59 | -58.00 | -59.77 |
| 75 | ladder | NFLPASSYDS:JHERBERT10 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-JHERBERT10 @0.6 + NO KXNFLSEASONPASSYDS-27C4000-JHERBERT10 @0.99 | -59.00 | -60.75 |
| 76 | ladder | NFLPASSYDS:GSMITH7 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-GSMITH7 @0.99 + NO KXNFLSEASONPASSYDS-27C3500-GSMITH7 @0.60 | -59.00 | -60.75 |
| 77 | ladder | NHLPTS:JROBERTSON21 100+ vs 90+ | YES KXNHLSEASONPPTS-27C90-JROBERTSON21 @0.76 + NO KXNHLSEASONPPTS-27C100-JROBERTSON21 @0.83 | -59.00 | -61.27 |
| 78 | ladder | NHLPTS:CMCDAVID97 190+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -60.00 | -61.79 |
| 79 | ladder | NHLPTS:CMCDAVID97 200+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -60.00 | -61.79 |
| 80 | ladder | NHLPTS:MCELEBRINI71 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-MCELEBRINI71 @0.86 + NO KXNHLSEASONPPTS-27C110-MCELEBRINI71 @0.75 | -61.00 | -63.17 |
| 81 | ladder | NHLPTS:CMCDAVID97 180+ vs 140+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-140 @0.62 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -61.00 | -62.72 |
| 82 | ladder | NFLPASSYDS:BPURDY13 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-BPURDY13 @0.96 + NO KXNFLSEASONPASSYDS-27C4000-BPURDY13 @0.67 | -63.00 | -64.82 |
| 83 | ladder | NFLPASSYDS:BPURDY13 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-BPURDY13 @0.73 + NO KXNFLSEASONPASSYDS-27C4500-BPURDY13 @0.90 | -63.00 | -65.01 |
| 84 | ladder | NHLPTS:CMCDAVID97 170+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -67.00 | -68.94 |
| 85 | ladder | NHLPTS:MCELEBRINI71 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-MCELEBRINI71 @0.92 + NO KXNHLSEASONPPTS-27C110-MCELEBRINI71 @0.75 | -67.00 | -68.84 |
| 86 | ladder | NHLPTS:EBOUCHARD2 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-EBOUCHARD2 @0.88 + NO KXNHLSEASONPPTS-27C110-EBOUCHARD2 @0.80 | -68.00 | -69.86 |
| 87 | ladder | NHLPTS:CMCDAVID97 160+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -69.00 | -70.74 |
| 88 | ladder | NFLPASSYDS:JGOFF16 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-JGOFF16 @0.95 + NO KXNFLSEASONPASSYDS-27C4500-JGOFF16 @0.77 | -72.00 | -73.58 |
| 89 | ladder | NFLPASSYDS:GSMITH7 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-GSMITH7 @0.79 + NO KXNFLSEASONPASSYDS-27C4000-GSMITH7 @0.94 | -73.00 | -74.57 |
| 90 | ladder-cross | NHLPTS:CMCDAVID97 160+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -74.00 | -75.42 |
| 91 | ladder-cross | NHLPTS:CMCDAVID97 160+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-160 @0.76 | -75.00 | -76.35 |
| 92 | ladder | NFLPASSYDS:GSMITH7 4500+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-GSMITH7 @0.79 + NO KXNFLSEASONPASSYDS-27C4500-GSMITH7 @0.99 | -78.00 | -79.24 |
| 93 | ladder | NHLPTS:CMCDAVID97 170+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -78.00 | -79.36 |
| 94 | ladder | NHLPTS:CMCDAVID97 190+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -80.00 | -81.18 |
| 95 | ladder | NHLPTS:CMCDAVID97 200+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -80.00 | -81.18 |
| 96 | ladder | NFLPASSYDS:TLAWRENCE16 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-TLAWRENCE16 @0.82 + NO KXNFLSEASONPASSYDS-27C4500-TLAWRENCE16 @0.99 | -81.00 | -82.11 |
| 97 | ladder | NFLPASSYDS:CWARD1 4000+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-CWARD1 @0.84 + NO KXNFLSEASONPASSYDS-27C4000-CWARD1 @0.97 | -81.00 | -82.16 |
| 98 | ladder | NHLPTS:CMCDAVID97 180+ vs 130+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-130 @0.82 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -81.00 | -82.11 |
| 99 | ladder | NFLPASSYDS:JHERBERT10 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-JHERBERT10 @0.83 + NO KXNFLSEASONPASSYDS-27C4000-JHERBERT10 @0.99 | -82.00 | -83.06 |
| 100 | ladder-cross | NHLPTS:CMCDAVID97 170+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -83.00 | -84.04 |
| 101 | ladder | NFLPASSYDS:DMAYE10 3500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-DMAYE10 @0.85 + NO KXNFLSEASONPASSYDS-27C3500-DMAYE10 @0.99 | -84.00 | -84.97 |
| 102 | ladder | NFLPASSYDS:DMAYE10 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-DMAYE10 @0.85 + NO KXNFLSEASONPASSYDS-27C4000-DMAYE10 @0.99 | -84.00 | -84.97 |
| 103 | ladder | NFLPASSYDS:BNIX10 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-BNIX10 @0.85 + NO KXNFLSEASONPASSYDS-27C4000-BNIX10 @0.99 | -84.00 | -84.97 |
| 104 | ladder-cross | NHLPTS:CMCDAVID97 170+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-170 @0.85 | -84.00 | -84.97 |
| 105 | ladder | NFLPASSYDS:BPURDY13 4500+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-BPURDY13 @0.96 + NO KXNFLSEASONPASSYDS-27C4500-BPURDY13 @0.90 | -86.00 | -86.90 |
| 106 | ladder | NHLPTS:JHUGHES86 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-JHUGHES86 @0.89 + NO KXNHLSEASONPPTS-27C110-JHUGHES86 @0.98 | -87.00 | -87.83 |
| 107 | ladder | NFLPASSYDS:JLOVE10 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-JLOVE10 @0.96 + NO KXNFLSEASONPASSYDS-27C4500-JLOVE10 @0.93 | -89.00 | -89.73 |
| 108 | ladder | NHLPTS:NMACKINNON29 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-NMACKINNON29 @0.96 + NO KXNHLSEASONPPTS-27C110-NMACKINNON29 @0.95 | -91.00 | -91.61 |
| 109 | ladder | NFLPASSYDS:MSTAFFORD9 4500+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-MSTAFFORD9 @0.92 + NO KXNFLSEASONPASSYDS-27C4500-MSTAFFORD9 @0.99 | -91.00 | -91.59 |
| 110 | ladder | NHLPTS:CMCDAVID97 190+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -91.00 | -91.60 |
| 111 | ladder | NHLPTS:CMCDAVID97 200+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -91.00 | -91.60 |
| 112 | ladder | NHLPTS:CMCDAVID97 180+ vs 120+ | YES KXNHLPSEASONPOINTS-27CMCDAVID97-120 @0.93 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -92.00 | -92.53 |
| 113 | ladder | NFLPASSYDS:KCOUSINS8 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-KCOUSINS8 @0.97 + NO KXNFLSEASONPASSYDS-27C4500-KCOUSINS8 @0.96 | -93.00 | -93.48 |
| 114 | ladder | NFLPASSYDS:GSMITH7 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-GSMITH7 @0.99 + NO KXNFLSEASONPASSYDS-27C4000-GSMITH7 @0.94 | -93.00 | -93.47 |
| 115 | ladder | NFLPASSYDS:PMAHOMES15 4500+ vs 4000+ | YES KXNFLSEASONPASSYDS-27C4000-PMAHOMES15 @0.95 + NO KXNFLSEASONPASSYDS-27C4500-PMAHOMES15 @0.99 | -94.00 | -94.41 |
| 116 | ladder | NFLPASSYDS:CWARD1 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-CWARD1 @0.97 + NO KXNFLSEASONPASSYDS-27C4000-CWARD1 @0.97 | -94.00 | -94.42 |
| 117 | ladder | NHLPTS:LDRAISAITL29 110+ vs 90+ | YES KXNHLSEASONPPTS-27C90-LDRAISAITL29 @0.95 + NO KXNHLSEASONPPTS-27C110-LDRAISAITL29 @0.99 | -94.00 | -94.41 |
| 118 | ladder | NFLPASSYDS:TLAWRENCE16 4500+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-TLAWRENCE16 @0.96 + NO KXNFLSEASONPASSYDS-27C4500-TLAWRENCE16 @0.99 | -95.00 | -95.34 |
| 119 | ladder-cross | NHLPTS:CMCDAVID97 190+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -96.00 | -96.28 |
| 120 | ladder-cross | NHLPTS:CMCDAVID97 200+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -96.00 | -96.28 |
| 121 | ladder | NFLPASSYDS:CWILLIAMS18 4000+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-CWILLIAMS18 @0.98 + NO KXNFLSEASONPASSYDS-27C4000-CWILLIAMS18 @0.99 | -97.00 | -97.21 |
| 122 | ladder | NHLPTS:JHUGHES86 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-JHUGHES86 @0.99 + NO KXNHLSEASONPPTS-27C110-JHUGHES86 @0.98 | -97.00 | -97.21 |
| 123 | ladder-cross | NHLPTS:CMCDAVID97 190+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-190 @0.98 | -97.00 | -97.21 |
| 124 | ladder-cross | NHLPTS:CMCDAVID97 200+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-200 @0.98 | -97.00 | -97.21 |
| 125 | ladder-cross | NHLPTS:CMCDAVID97 180+ vs 110+ | YES KXNHLSEASONPPTS-27C110-CMCDAVID97 @0.98 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -97.00 | -97.21 |
| 126 | ladder | NFLPASSYDS:PMAHOMES15 4500+ vs 3500+ | YES KXNFLSEASONPASSYDS-27C3500-PMAHOMES15 @0.99 + NO KXNFLSEASONPASSYDS-27C4500-PMAHOMES15 @0.99 | -98.00 | -98.14 |
| 127 | ladder | NFLPASSYDS:GSMITH7 4500+ vs 3000+ | YES KXNFLSEASONPASSYDS-27C3000-GSMITH7 @0.99 + NO KXNFLSEASONPASSYDS-27C4500-GSMITH7 @0.99 | -98.00 | -98.14 |
| 128 | ladder | NHLPTS:LDRAISAITL29 110+ vs 100+ | YES KXNHLSEASONPPTS-27C100-LDRAISAITL29 @0.99 + NO KXNHLSEASONPPTS-27C110-LDRAISAITL29 @0.99 | -98.00 | -98.14 |
| 129 | ladder-cross | NHLPTS:CMCDAVID97 180+ vs 90+ | YES KXNHLSEASONPPTS-27C90-CMCDAVID97 @0.99 + NO KXNHLPSEASONPOINTS-27CMCDAVID97-180 @0.99 | -98.00 | -98.14 |
