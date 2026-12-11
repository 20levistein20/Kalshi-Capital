# MACRO-006 replay: cross-meeting Fed chain around the Dec 9 statement and the Dec 10 CPI print

*P5 researcher (Opus), 2026-12-11. For PM Celeste Navarro. Reproduce from the repo root:
`python3 pods/P5/research/fed_chain_replay.py` (add `--rows` for every strike x snapshot with chain and fair, and
`--sleeveA-all` for every Sleeve A basket in the two windows). The script only reads `data/` and runs in about 4 s.*

## Verdict
- **Sleeve A (hard taker baskets): 0 qualifying violations** in 102 snapshots, including 0 in the statement window
  and 0 in the CPI window. The best basket in either window was **-15.9c net**. The best basket anywhere was -2.5c net
  (DEC to JAN U2 x=4.50 at 12-09 05:10Z), which is the same near miss the idea itself measured at 08:15Z. Getting 5
  qualifying violations from the two January windows alone looks unlikely, so the kill condition ("no capacity")
  is on track to fire. Caveat: 30-minute snapshots cannot see the minutes-long stale-quote window this sleeve is
  built for (see "Against").
- **Sleeve B (soft maker):** with the quoting rule as written and the repo's fill rule, the replay gives
  **5 fills, 22 lots, mean edge at fill +13.6c, mean 30-min markout +10.4c, mark-at-bid P&L +$1.58**, and **0 fills
  within 15 minutes before a reveal**. Two adjustments shrink this:
  - 4 of the 5 fills rest on a fair whose central neighbour strike had to be proxied. The one clean fill is
    10 lots, +10.2c edge, +7.1c markout.
  - Applying the ~5x tape overstatement leaves 2 fills and 3 lots.

  Projected to 21 days, only the optimistic fill rule reaches 30 fills (about 49). The central estimate is about
  20 and the clean-fair estimate about 10. **The capacity kill (fewer than 30 fills in 21 days) is the likely
  outcome.** The markout and P&L tests pass on this tiny sample but cannot be judged before n = 30.
- The idea's premise that the far ladders are richer than the chain did not survive the statement. Where the fair
  needs no central proxy (MAR-T4.50 after 19:00Z), the book mid sat **+3.1c** from the chain fair on average,
  ranging from -11.7c to +10.2c. Whatever Sleeve B earns is spread capture on a 20c-wide book, not a directional
  mispricing.

## 1. Data and what it can and cannot show
- **Snapshots:** 102 slow-tick snapshots, `data/snaps/2026-12-09/0136` through `2026-12-11/0500` (2.14 days, about
  30 min apart). They hold top of book only (yb/ybs/ya/yas, last, lifetime vol).
- **Universe filter:** the engine keeps a market that is not held or watched only if vol24 >= 25 and spread
  <= 25c (`engine/adapters/kalshi.py` `_finish`; `config/fund.json` `universe.min_vol24`, `max_spread`). Because
  of this, most far-ladder strikes are **absent**:
  - KXFED-27MAR: only T4.50 throughout, plus T4.25 from 12-09 19:57Z. T4.00 and T4.75 never appear.
  - KXFED-27APR: T4.50 throughout. T4.25 from 19:27Z. T4.00 from 12-10 03:04Z to 12-11 03:00Z. T4.75 until 12-10 02:03Z.
  - KXFED-27JAN T4.00 has a bid only, never an ask.
  - KXFEDDECISION-27MAR-H26 appears only from 12-09 11:48Z, and 27APR-H26 only from 05:40Z.
- **Dec 2026 outcome:** H25, so the upper bound is 4.25. Source: `FINAL` in `pods/P5/research/fomc_eve_replay.py`
  (KXFED-26DEC-T4.00 yes, T4.25 no; get_market 2026-12-10 19:51Z). From 19:00Z the Dec anchor is exact
  (S_Dec = 1 over the band 4.00-4.75). Before that, it is the Dec ladder (closes 18:55Z) and the Dec buckets
  (close 18:59Z).
- **No trade tape** for any KXFED or KXFEDDECISION market: the `data/episodes/2026-12-09..11` steps contain none.
  Fill evidence is therefore lifetime-volume deltas between snapshots, as in the earlier P5 replays.

## 2. Fees and the fill rule (cited)
- **Fees** (`engine/fees.py`, schedule effective 2026-07-07):
  - Taker: `ceil_cent(0.07*C*P*(1-P))`.
  - Maker: `ceil_cent(0.0175*C*P*(1-P))`.
  - KXFED and KXFEDDECISION are listed in `config/fund.json` `fees.maker_series`, and every snapshot market
    carries `fee ['k', 1.0, 1]`.
- **Maker fill rule** (`engine/broker.py` docstring and `process_resting`): a resting order fills only from
  printed trades. Prints at its price first consume the displayed queue ahead (`q_ahead`). Prints through its price
  fill it directly. Each print counts at `execution.maker_print_fraction` = 0.5 (`config/fund.json`).
- **Replay version of that rule:** fill = floor(min(10, 0.5*dv - q_ahead)) when dv > 0 and the next snapshot's
  `last` is at or through our price. Here dv is the change in lifetime volume to the next snapshot (at most
  45 min later). This credits the whole window's volume to our side. The CPI tape check
  (`2026-12-10-cpi-ladder-maker-replay.md` §5) found that this overstates fills about 5x, so the replay is also
  run with dv/5.

## 3. Sleeve A: hard baskets at displayed asks
**Pairs:** adjacent listed meetings, DEC to JAN (before 18:55Z only), JAN to MAR and MAR to APR.

**Baskets:**
- U1, U2 and L1 at every displayed strike of the later ladder.
- The first-moment basket and its mirror over the band 4.00-4.75 (payout 7).
- For information only, JAN against the settled Dec range. This is MACRO-001's identity, not this idea's.

**Qualifying rule:** every leg displayed with an ask; every leg showing at least 10 x weight lots; no leg closing
within 15 min; net >= 1c after taker fees on half the displayed size.

**Windows:** statement 12-09 18:30Z-22:00Z (7 snapshots) and CPI 12-10 13:00Z-16:30Z (7 snapshots).

| Scope | Baskets with all legs displayed | Qualifying | Best net (basket) |
|---|---|---|---|
| Statement window | 53 | **0** | -23.7c (MAR to APR L1 x=4.25, 19:57Z) |
| CPI window | 68 | **0** | -15.9c (MAR to APR L1 x=4.25, 12-10 14:48Z) |
| Outside the windows | 756 | 0 | -2.5c (DEC to JAN U2 x=4.50, 12-09 05:10Z; gross -2.0c) |
| All 102 snapshots | 877 | **0** | -2.5c |

**First-moment basket:** it was **never evaluable**. In each direction it was priced 0 times out of 35 attempts for
DEC to JAN, 102 for JAN to MAR and 102 for MAR to APR, and 0 out of 67 for the settled-Dec version. It needs all four band strikes of both ladders with asks, and the snapshots
never hold them. JAN-T4.00 never shows an ask, and MAR-T4.00 and MAR-T4.75 are never listed.

**Kill condition:** fewer than 5 qualifying violations across the Dec 9, Dec 10, Jan 9 and Jan 27 windows means
"no capacity". Two of the four windows have now produced 0. Inside the windows, the closest basket was 16c away.

## 4. Sleeve B: chain-anchored maker, rule as written
**Fair:** chain(B) = S_Dec + Σ D_k, where D = H25 + 2·H26 - C25 - 2·C26 at mids (a one-sided bucket is ya/2 or
(1+yb)/2, the fomc_eve convention). Then fair(B,x) = chain(B) minus the other in-band strikes of B.

**Proxies for absent neighbours:** these are unavoidable here (§1). The proxy is P(U_B > y) assuming independent
meeting moves taken from the normalised bucket mids. A fair is tagged PROXY-HEAVY when a proxied neighbour lies
between 0.05 and 0.95. The fair is then clipped to the Frechet band (U1, U2, L0, L1, L2 at mids) and to
monotonicity.

**Quoting:**
- YES bid = min(fair-6c, yb+1c).
- YES ask = max(fair+6c, ya-1c).
- 10 lots, post-only, and only if the edge after the maker fee is at least 6c.
- No quote when any chain mid moved 3c or more since the previous snapshot (34 strike-snapshots blocked).
- No quote from 15 min before to 30 min after 12-09 19:00Z and 12-10 13:30Z (29 blocked).
- No quote when an absent bucket leaves no fair (55 blocked).

| Variant | Fills | Lots | Mean edge at fill | Mean 30-min markout | Mark-at-bid P&L (12-11 05:00Z) |
|---|---|---|---|---|---|
| As written | 5 | 22 | +13.6c | +10.4c | +$1.58 |
| As written, no PROXY-HEAVY fair | 1 | 10 | +10.2c | +7.1c | +$0.55 |
| As written, dv/5 (tape haircut) | 2 | 3 | +9.1c | +5.2c | +$0.09 |
| Idea's worked example (fair -/+ (6c+fee)) | 5 | 22 | +7.0c | +3.9c | +$0.13 |

The fills under the rule as written, from the script:

| Window | Strike, side @ px | dv, last | Fair (chain) | Lots | Edge | Markout 30 | Note |
|---|---|---|---|---|---|---|---|
| 12-09 16:24-16:55Z | MAR-T4.50 bid @0.18 | 2.3, 0.17 | 0.397 (2.145) | 1 | +21.7c | +25.9c | HEAVY (MAR-T4.25 proxied 0.770) |
| 12-09 17:55-18:26Z | MAR-T4.50 bid @0.18 | 7.1, 0.17 | 0.446 (2.205) | 3 | +26.6c | +21.7c | HEAVY; ends 19 min before the blackout |
| 12-09 21:59-22:30Z | MAR-T4.50 bid @0.36 | 20.0, 0.35 | 0.462 (2.300) | 10 | +10.2c | +7.1c | clean |
| 12-10 03:04-03:36Z | APR-T4.25 bid @0.81 | 10.0, 0.79 | 0.877 (2.380) | 5 | +6.7c | +1.4c | HEAVY (APR-T4.75 proxied 0.128) |
| 12-10 10:43-11:14Z | APR-T4.50 ask @0.66 | 7.9, 0.67 | 0.456 (2.380) | 3 | +20.4c | +20.4c | HEAVY |

- **Fills within 15 min before a reveal: 0.** The two largest prints on these ladders came right after the reveals
  and fell inside the blackout: JAN-T4.25 traded +981 lots in 18:56-19:27Z, and APR-T4.25 +41 lots in
  13:16-13:47Z. The pull rule did what LESSONS P1-01 asks.
- **Capacity:**
  - Over 2.14 days the in-band MAR and APR strikes traded 287.9 lots in total. The idea's two named strikes traded
    very little: MAR-T4.50 36.8 lots in 5 windows, APR-T4.50 7.9 lots in 1 window, and APR-T4.75 0.
  - Projected per week: 72 lots (as written), 33 (clean fair), 10 (haircut).
  - The idea's 5-30 lots/week premise therefore holds only after the haircut, which is the central estimate.
  - Projected fills in 21 days: about 49, 10 and 20 for the same three variants. Three of the 5 fills fell on FOMC
    day, so even 49 is an upper bound on a stationary rate.
- **Kill tests, as far as 2.14 days can speak:**
  - 30 fills in 21 days: fails on the central estimate.
  - Mean markout of at least +2c: passes, but on n = 1-5, and the markout is measured against the soft fair itself.
  - P&L at the bid of at least 0: passes, at +$0.09 to +$1.58.
  - No fill before a reveal: passes.

## 5. Re-checkable row
At **12-09 21:59Z** (`data/snaps/2026-12-09/2159.json.gz`):
- **Book:** KXFED-27MAR-T4.50 yb 0.35 x 500 / ya 0.57 x 385, last 0.17, vol 476.42.
- **Decision sums:** D_JAN = 0.685 + 2(0.025) - 0.015 - 2(0.005) = 0.710, and D_MAR = 0.635 + 2(0.015) - 0.045
  - 2(0.015) = 0.590.
- **Chain:** 1 + 0.710 + 0.590 = **2.300**.
- **Fair:** 2.300 - MAR-T4.00 proxy 0.963 - MAR-T4.25 mid 0.85 (0.82/0.88) - MAR-T4.75 proxy 0.024 =
  **0.462**, inside the Frechet band [0.290, 0.674].
- **Next snapshot (22:30Z):** vol 496.42 (+20) and last 0.35. The YES bid at 0.36 (yb+1c, q_ahead 0) gets
  floor(0.5 x 20) = 10 lots.

## 6. Against: why this result could be wrong
- **Snapshot cadence against the reveals.** The first snapshot after each reveal is 19:27Z (+27 min) and 13:47Z
  (+17 min). Sleeve A's mechanism is a far-ladder quote left stale for *minutes* after the tight chain reprices,
  and a 30-minute snapshot cannot see it. The zero in the windows therefore says the far books had not stayed
  crossed for 17-27 min. It says nothing about the first 2-10 minutes. The same cadence makes the 3c freeze much
  stricter than on a 2-minute clock (30-minute changes, not 2-minute ones), and it hides when inside a window a
  print happened.
- **Top of book only, and missing markets.** The universe filter hides the sparse strikes, so Sleeve A could not
  even price the first-moment basket. Sleeve B had to proxy MAR-T4.00, MAR-T4.75, APR-T4.75 and, before 19:57Z,
  MAR-T4.25. The independence proxy is exactly the "correlation is the market's call" assumption the idea warns
  about. 4 of the 5 fills depend on it.
  - Before 19:00Z the proxied MAR-T4.25 (0.770-0.784) sits about 4-5c under the 0.825 mid the idea read live at
    08:15Z (book 78/87). That lifts the MAR-T4.50 fair to 0.40-0.45, against the idea's 0.285, and is why the two
    pre-statement fills show 20c+ edge.
  - Deeper levels are unknown, so q_ahead behind the touch is a lower bound.
- **Fill evidence is volume, not a tape.** Every reached window credits all of dv to our side at our price, which
  ran about 5x too high in the CPI tape check. The dv/5 row is closer to the truth than the headline row.
- **P&L is mostly the FOMC reprice, not spread capture.** The two pre-statement MAR-T4.50 bids at 0.18 mark at
  0.42 because the hike odds rose after the statement (JAN D 0.60 to 0.73 between 18:56Z and 19:27Z). With a
  dovish statement the sign would flip, and the 21-day P&L test would judge statement direction.
- **Markout against our own soft fair.** A +7c to +10c markout means the chain fair did not move against us in
  30 min. It does not mean the fill was worth that much. The fair is about ±5c per strike even before proxies
  (the idea's own caveat).
- **The rule as written differs from the idea's worked example.** The idea's 08:15Z example (bid 21-22 / ask 35 on
  a 17/56 book) is not what min(fair-6c, yb+1c) / max(fair+6c, ya-1c) produces. Both versions are reported. The
  example version fills the same windows at a worse edge (+7.0c) and makes +$0.13.
- **Listed meetings.** Only Dec, Jan, Mar and Apr are evaluated. The Oct and Dec 2027 calendar problems (idea,
  Risks) are untouched. The Jan 9 NFP and Jan 27 FOMC windows in the kill condition are still to come.
