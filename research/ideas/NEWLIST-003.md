---
id: NEWLIST-003
title: "SHELVE: brand-new EVENT ladders are internally coherent from first sighting (0 fee-positive bucket-sum or monotonicity violations in the first hour across 198 new events / 18,445 strike pairs); only the width is new, and that is NEWLIST-001's maker territory"
family: newlist
mandate: P8
author: "Researcher (Opus), research_daily 2026-12-14"
status: rejected
claimed_by: null
created: 2026-12-14
---

**Recommendation: shelve (author's call; the reviewer sets the status).** This file tests direction (b) of the brief,
plus a bounded look at (c) and a recount of (a). It finds no tradeable edge, and records the measurement and a reopen test.

## Hypothesis (as tested)
When Kalshi lists a whole new event (a new ladder, not a strike added to a live one), the opening books are posted strike by
strike by template or liquidity providers. So for the first ticks the ladder is internally inconsistent:
- mutually exclusive buckets whose YES asks sum below 1, or whose YES bids sum above 1, or
- threshold ladders that are non-monotone (a harder strike bid above an easier strike's ask).

A taker basket would lock the gap after fees, and the gap would close as the book matures.

**Finding: false.** Across every new event the ledger saw in its first hour, no ladder was inconsistent after fees, and no
threshold pair was crossed at all.
- New ladders open *wider* than mature ones: a bigger overround, not an underround.
- They are coherent by construction: one maker prices the whole distribution.
- A live read 31 seconds after an hourly listing (KXETHD-26DEC1416) already showed a monotone 2c-wide ladder with
  prints on it.

## Mechanism (why the premise fails, and who is on the other side)
- **The opening book is made by the same model-driven maker as the mature book, pricing the ladder as one distribution.**
  - KXETHD-26DEC1416 was listed at 20:00:01Z (metadata time). At 20:00:32Z it showed T1439.99 0.86/0.88, T1444.99
    0.63/0.65 and T1449.99 0.35/0.37, with 128.8 contracts already traded on T1449.99.
  - The far strikes all sat at a uniform 0.99 bid × 28,000. That is a template for the tails and a spot-driven model for
    the money strikes, monotone from the first half-minute.
  - A maker that prices a CDF and reads strike prices off it cannot produce a crossed pair or an underround. The arb's
    counterparty (an inconsistent quoter) does not exist at listing.
- **What is new at listing is width, not inconsistency.** Width only protects the maker.
  - KXHIGH* bucket spreads: median 8c in the first 30 minutes → 3c at 30–60 min → 1–2c after.
  - KXNBATOTAL: 11c → 2c.
  - A wide, symmetric overround makes both baskets *more* expensive. New mutually exclusive events had median gross
    basket edge of −10.5c (buy all YES) and −17c (buy all NO) in their first hour. Mature ones were at −6c and −3c.
- **The only party who could pay is a maker who opens off-model.** We did not observe one. The ledger first sees a new
  event a median 55 min after `open` (8–17 min for crypto hourlies, 10–32 min for KXHIGH). So the first minutes are
  unobserved there. The live read covers that gap for one crypto listing, and that one was already coherent.

## Markets and data (what was measured; only data the engine has)
- **Ledger:** all 200 slow snapshots, `data/snaps/2026-12-09/0136.json.gz` (ts 1796780160) to
  `data/snaps/2026-12-14/1919.json.gz` (ts 1797275958). There are none for 12-12. That is 972,974 market-rows. Fields
  used: `id`, `event`, `series`, `open`, `close`, `yb`, `ya`, `ybs`, `yas`, `mx`, `strike{type,floor,cap}`.
- **New event:** an event whose earliest `open` is at or after the first snapshot ts.
  - 8,699 events seen; 5,526 new; 1,726 with `mx` = 1.
  - Event age at a snapshot = snapshot ts − the event's earliest `open`.
  - First-seen lag: median 55 min; 51% within 60 min.
- **Clock:** none is proposed. Acting would need a ≤ 2-min clock, and the measurement shows nothing to act on.

### Reproduction (script logic)
1. **Load.** Load every snapshot and keep `K:` rows as (ts, id, event, series, open, close, yb, ya, ybs, yas, mx, strike).
2. **Bucket sums (mutually exclusive events, `mx` = 1, 3+ markets).**
   - Use only snapshots where the event shows its maximum-ever market count.
   - At those snapshots: YES-basket gross = 100·(1 − Σya), and NO-basket gross = 100·(Σyb − 1), both requiring every leg
     quoted.
   - Net = gross − Σ per-leg taker fee in c/contract at C = 100, i.e. ceil(100·0.07·100·P·(1−P))/100 with P = ya (YES)
     or 1 − yb (NO).
   - Bucket by age: 0–60, 60–360, >360 min.
   - **Clean-membership set:** KXHIGH* (not KXHIGHT*) and KXLOWT* with 6 buckets, and `*1H` three-way game lines with 3.
     This guards against the snapshot universe dropping buckets. Many crypto range events span more than one page of
     outcomes (KXBTC-26DEC1415: 12 outcomes on page 1, more available), so raw sums there are artifacts.
3. **Monotonicity (new threshold events, strike type `greater`/`less`).**
   - Group by (event, ticker with its trailing number stripped), so each player, team or underlying is its own ladder.
   - Order the strikes from easier to harder.
   - For every pair (easier i, harder j), the violation gross = 100·(yb_j − ya_i): buy YES on i, sell YES on j.
   - Net = gross − fee(ya_i) − fee(1 − yb_j).
   - Bucket by age as above.
4. **Spread by age.** For new events, take the median of 100·(ya − yb) where 0.05 < mid < 0.95. Buckets: <30, 30–60,
   60–180, 180–720 and >720 min.
5. **(c) Opening-quote staleness: an upper bound using hindsight.**
   - Take markets of new events first seen ≤ 30 min after `open`, and drop those closing within 4 h of `open`.
   - Compare the first quote with the first two-sided mid at 90–240 min (only where 0.03 < later mid < 0.97).
   - "Stale-take net" = max(later mid − ya − fee(ya), yb − later mid − fee(1−yb)).
6. **(a) In-gap recount.** Same "added" rule as NEWLIST-002 (strike `open` ≥ 6 h after the group's first `open`), counted
   over the full 200 snapshots.

### Result 1: bucket sums at listing, clean-membership set

| Age (min) | Basket | Checks | Events | Gross > 0 | **Net > 0** | Median gross | Max gross |
|---|---|---|---|---|---|---|---|
| 0–60 | buy all YES | 26 | 21 | 1 | **0** | −10.5c | +2c |
| 0–60 | buy all NO | 15 | 12 | 1 | **0** | −17.0c | +2c |
| 60–360 | buy all YES | 389 | 61 | 9 | **0** | −6.0c | +3c |
| 60–360 | buy all NO | 65 | 18 | 0 | **0** | −13.0c | 0c |
| >360 | buy all YES | 2,747 | 103 | 50 | 1 | −6.0c | +5c |
| >360 | buy all NO | 778 | 53 | 7 | 0 | −3.0c | +5c |

- The one net-positive mature case is KXLOWTDEN-26DEC11: +0.02c on a 1-lot leg.
- Pre-window events (for comparison): 1 case, KXLOWTPHIL-26DEC09, +3.29c on a 0.06-lot leg.
- **Unrestricted** (all `mx` = 1, age 0–60): 232 checks on 198 events, 2 net positive. Both are membership artifacts:
  - KXLLM1-26DEC21 shows 6 buckets whose asks sum to 0.06.
  - KXETH-26DEC1315 shows 7 of its buckets.

### Result 2: monotonicity in new threshold ladders

| Age (min) | Pair checks | Crossed (gross > 0) | Net > 0 |
|---|---|---|---|
| 0–60 | **18,445** | **0** | **0** |
| 60–360 | 57,353 | 1 (KXNCAAMBSPREAD-26DEC10BLUEVMI VMI2/VMI7, 3c gross, −0.25c net) | 0 |
| >360 | 661,880 | 5 | 1 (KXNCAAMB1HSPREAD WASH6/WASH10, +1.06c on 0.01 lots) |

### Result 3: what is different at listing is width (median YES spread, c)

| Series | <30 min | 30–60 | 60–180 | 180–720 | >720 |
|---|---|---|---|---|---|
| KXHIGH* | 8 (n=71) | 3 (104) | 2 (375) | 1 (1,122) | 1 (2,295) |
| KXLOWT* | 14.5 (12) | 12 (51) | 8 (284) | 6 (1,239) | 7 (2,293) |
| KXNBATOTAL | 11 (32) | 2 (83) | 2 (563) | 2 (4,986) | 2 (12,006) |
| KXBTC | 2 (589) | 2 (463) | 1 (23) | 1 (259) | 1 (1,019) |
| KXBTCD | 1 (725) | 1 (497) | 1 (169) | 1 (847) | 1 (2,731) |
| KXNCAAWBGAME | 24.5 (2) | 13 (5) | 9 (61) | 6 (855) | 4 (7,876) |

- Crypto ladders are tight from the first sighting (and, live, from 31 s).
- The wide opening books (KXHIGH*, KXLOWT*, game totals) are exactly the "quote inside a wide new book at a fair"
  setting of NEWLIST-001. That idea is seated already. There is no new identity edge here.

### Result 4 (direction c): opening-quote staleness has an upper bound only with hindsight

| Series | Markets (events) | Opening spread | \|mid move\| to 1.5–4 h, median (p90) | Stale-take net > 0 | Mean when > 0 |
|---|---|---|---|---|---|
| KXHIGH* | 75 (27) | 7c | 4.0c (11.5c) | 36 (48%) | +3.8c |
| KXNBATOTAL | 32 (12) | 11c | 3.0c (6.0c) | 3 (9%) | +0.6c |
| KXNBAPTS / REB / AST | 94 (68) | 2c | 0.5c | 3 (3%) | ≤ 2.3c |
| KXINXU | 8 (3) | 6c | 10.2c | 7 (88%) | +7.0c |

- This uses the *later* mid as the fair, which is look-ahead. It bounds what a trader with a perfect outside fair could
  take. It is not an edge.
- The only series with a material bound (KXHIGH*) moves on the NWS forecast. That is P4's model, and the ledger holds no
  forecast history to test a hindsight-free version.
- I tried two hindsight-free structural predictors on KXHIGH*/KXLOWT* events whose full 6-bucket ladder was seen
  ≤ 30 min after listing. **Only 5 events and 30 markets qualified, so the results are not evidence.**
  - Renormalising the opening mids by their sum cut the error to the later mid from 5.90c to 3.91c (MAE).
  - Outcome Brier was 0.179 raw against 0.183 renormalised, on 1 settled event.
  - I record this as a P4 lead only.

### Result 5 (direction a): in-gap insertions are still rare
Over all 200 snapshots, the non-sports in-gap insertions are:
- KXAAAGASW-26DEC14: 3 rungs at 12-11 00:00Z (the NEWLIST-002 case);
- KXHORMUZWEEKLY-26DEC13-T21: opened 12-09 07:04Z.

That is 2 episodes in about 5.7 days of window. The sports in-gap insertions are KXNFL1HTEAMTOTAL, 9 rungs.
NEWLIST-002's reopen test, which needs ≥ 10 episodes by 2027-01-31, is on course to close for lack of supply.

## Expected edge net of fees and spread, and capacity
- **Identity taker baskets at listing: none.**
  - First-hour basket gross had a median of −10.5c (YES) and −17c (NO), with a maximum of +2c.
  - A 6-bucket weather basket pays about 4.2c in taker fees. Live example, KXHIGHNY-26DEC15 at 19:54Z:
    - YES asks: 0.01, 0.43, 0.01, 0.02, 0.07, 0.48 (Σ = 1.02).
    - Fees at C = 100, ceil(0.07·100·P·(1−P)) dollars per leg: $0.07 + $1.72 + $0.07 + $0.14 + $0.46 + $1.75 = $4.21,
      or 4.21c a contract.
    - Net = 100·(1 − 1.02) − 4.21 = **−6.21c**.
    - Break-even needs Σ asks ≤ 0.958, a 6.2c underround.
    - The best of the 41 first-hour clean checks grossed +2c. A basket's fees are at least about 3.5c even on a three-way
      line: at 0.50/0.45/0.05 they are 1.75 + 1.74 + 0.34 = 3.83c.
  - Crossed threshold pairs: 0 of 18,445 in the first hour. A crossing pays the fee on both legs, so near P = 0.5 even
    1c of crossing nets about −2.5c.
- **Maker:** none of these series charges maker fees (not in `config/fund.json` `fees.maker_series`, except KXNBAGAME,
  whose game line is not a ladder here). A maker inside the opening width is NEWLIST-001's existing seat. P8-05's
  post-mortem shows that its fair, not its fees, is the binding problem.
- **Capacity: moot.** Opening books are deep where they are coherent: KXETHD 0.35 bid × 10,189 at 31 s, and tails at
  28,000 lots.

## Kill condition (pre-declared): the shelve's reopen test
Reopen only if **by 2027-01-31** a connector poll every 2 minutes or less (the LESSONS.md P6-08 rule: 30-min snapshots
undercount transient book states) covers **the first 10 minutes after `open_time` of at least 30 new non-crypto events**
that are mutually exclusive ladders or threshold ladders (KXHIGH*, KXLOWT*, game totals and spreads, KXAAAGAS*, macro
ladders).
- **Pass condition:** at least 3 of those events show a bucket-sum or crossed-monotonicity basket that meets all of:
  - **net ≥ +1c a contract after taker fees at C = 100**, by the formula above;
  - displayed size ≥ 50 lots on every leg;
  - persists across 2 consecutive polls.
- **Ledger check, the same rule on the slow snapshots:** if any clean-membership check at age < 60 min shows net > 0 with
  ≥ 50 lots a leg in the 30 days after 2026-12-14, re-examine it.
- **If neither happens by 2027-01-31:** the direction "new event ladders are inconsistent at listing" is closed.

## Risks and failure modes (what reopening could repeat)
- **LESSONS.md P6-08.** On a 30-min grid, a transient book state is undercounted. This is the main caveat: the ledger
  first sees a new event a median 55 min after `open`, and the first minutes are where a template inconsistency would
  live. It is mitigated by one live read at +31 s (coherent), not eliminated. The reopen test requires a ≤ 2-min poll for
  this reason.
- **Snapshot membership.** The engine's snapshot universe drops buckets, so raw bucket sums on wide crypto range events
  look like arbs (KXLLM1 Σ asks 0.06, KXETH). Anyone reopening must check full membership with `get_event_odds` and
  `more_available`, or will "find" arbs that are missing legs. STRUCTARB-003's "fetch-vintage" warning applies too:
  snapshot legs are not simultaneous.
- **LESSONS.md P8-05.** "An interpolated fair is a model. Measure its out-of-sample error before it trades." The
  direction (c) bound (KXHIGH* +3.8c) uses a look-ahead fair. Turning it into a strategy needs a forecast fair with
  measured held-out error, which is P4's problem and not a newlist edge.
- **LESSONS.md P2-02 / P6-08 (maker form).** Quoting inside wide opening books means you are the only maker the takers meet.
  That is NEWLIST-001's risk, not this file's.
- **Ledger status of the seated newlist bots (for context, not my call):**
  - P8-05: 1 fill, realised −$4.90, retired.
  - P6-07: 1 fill, −$0.76.
  - P2-02, P5-06, P6-05: 0 fills each.
  - The 5 bots hold 2 fills in total; the family's live evidence is thin.

## Sources (each opened by the author; the reviewer opens them again)
- **No outside web page was opened or relied on for this file.** The fee formula and maker-series list are from
  `config/fund.json` `fees` (Kalshi fee schedule effective 2026-07-07, per the repo) and the task brief.
- [Kalshi event page, KXHIGHNY-26DEC15](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec15)
  - Not opened. It is the public `event_url` returned by the connector's `get_market_links` for KXHIGHNY-26DEC15-T64
    at about 20:03Z. Every price above came from the connector reads below, not from this page.
- [Kalshi event page, KXETHD-26DEC1416](https://kalshi.com/markets/kxethd/ethereum-price-abovebelow/kxethd-26dec1416)
  - Not opened. It is the `event_url` from `get_market_links` for KXETHD-26DEC1416-T1449.99 at about 20:03Z. Prices
    come from the connector reads.
- **Ledger (read-only):**
  - `data/snaps/2026-12-09/*` … `data/snaps/2026-12-14/*`: all 200 `.json.gz` files, for every table above.
  - `data/accounts/P2-02.json`, `P5-06.json`, `P6-05.json`, `P6-07.json`, `P8-05.json`: `n_fills` and `real` as quoted.
  - `data/snaps/2026-12-14/1919.json.gz`: the near-money KXETHD-26DEC1415 strikes (T1439.99 0.90/0.91, T1444.99
    0.61/0.62, T1449.99 0.19/0.20). I used them to pick which live strikes to read.
- **Kalshi public reads (connector), 2026-12-14:**
  - `get_event_odds KXHIGHNY-26DEC15`, fetched 19:54:25Z.
    - 6 markets, `mutually_exclusive` true, `metadata_updated_at` 15:00:02Z (listed 15:00Z).
    - YES bid/ask: T71 –/0.01, T64 0.42/0.43, B70.5 –/0.01, B68.5 0.01/0.02, B66.5 0.06/0.07, B64.5 0.47/0.48.
    - Σ asks 1.02, Σ bids 0.96, 1c spreads.
    - The ledger's first sighting at 15:16Z (`data/snaps/2026-12-14`) had T64 at 0.51/0.58 (7c wide), against 1c now.
  - `get_event_odds KXBTC-26DEC1415`, fetched 19:54:25Z.
    - 12 outcomes on page 1 with `more_available` true. All shown tails were –/0.01 with volume 0.
    - This confirms that crypto range events exceed a page and the snapshot sums are incomplete.
  - `get_event_odds KXETHD-26DEC1416 (limit 40)`, fetched 20:00:19Z.
    - `metadata_updated_at` 20:00:01Z, `mutually_exclusive` false.
    - The 40 lowest strikes (T804.99–T999.99) are all YES bid 0.99 × 28,000 with no ask; volume 0; no crossed pair.
  - `get_market` KXETHD-26DEC1416, fetched 20:00:32Z, 31 s after listing:
    - T1439.99: 0.86/0.88 (139.4 / 10,179 lots).
    - T1444.99: 0.63/0.65.
    - T1449.99: 0.35/0.37, volume 128.8, last 0.36.
    - Monotone, 2c wide.
- **Repo:** research/ideas/NEWLIST-001.md and NEWLIST-002.md (with reviews); research/REVIEW-2026-12-13.md;
  STRUCTARB-001/-002/-003 headers; LESSONS.md entries P8-05, P7-01, P6-08 and P2-02; FUND.md §1; roles/_COMMON.md.

## Review (source check, 2026-12-14)
VERIFIED WITH CORRECTIONS. Reviewer re-read `KXHIGHNY-26DEC15` (get_event_odds, fetched 2026-12-14T20:03:26Z): six buckets,
YES asks 0.01 / 0.44 / 0.01 / 0.02 / 0.07 / 0.49 = **1.04** (the file's 19:54Z read had 1.02; the book moved 1c on two legs).
The conclusion is unchanged and stronger: buying every YES loses before fees. Correction: the live basket gross is −4c at
20:03Z, not −2c. The (c) side result is look-ahead-bounded and is a lead for P4 only, not evidence. **Shelved:
`status: rejected`** (reopen test as written, 2027-01-31).
