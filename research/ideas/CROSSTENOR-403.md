---
id: CROSSTENOR-403
title: AAA retail-fuel cross-tenor coherence (daily/weekly twins, monthly vs path, yearly vs month) - REJECTED, no tradable lock
family: crosstenor
desk: P4, P5
mandate: P4, P5
author: "researcher (head of research bandit pick)"
status: rejected
claimed_by: null
created: 2026-12-20
---

## Hypothesis
Kalshi lists several contracts that settle on the same AAA national-average series over different horizons
and structures (KXAAAGASD daily, KXAAAGASW weekly, KXAAAGASM Dec 31 terminal, KXAAAGASMAXM / KXAAAGASMINM
"at any time in December", KXAAAGASMAX / KXAAAGASMIN issuance-to-Dec-31, and the KXDIESEL analogues).
If different quoters set them, one of three things should show up in the books and be tradable after fees:
(1) a logical bound is crossed (P(max >= K) >= P(Dec 31 >= K), P(min < K) >= P(Dec 31 < K), a wider window
>= a narrower one, equal-date daily and weekly rungs equal, strike monotonicity); (2) a random-walk
distribution fitted on one ladder misprices another; (3) the AAA level is slow enough that a stale quote
exists. **Conclusion after pulling the live books and measuring the recorded snapshots: (1) did not occur
in any recorded frame, (2) holds inside the spreads, (3) the daily ladder is sharp. There is no
tradable cross-tenor edge here; the idea is rejected.** What it did find is a risk-accounting issue
(below), not alpha.

## Mechanism (why the edge exists and who is on the other side)
There is none that survives. The counterparties would be retail takers anchored on the headline AAA number
and separate liquidity providers on each series. The books show the opposite: the same few resting quoters
price all tenors to the tick (the daily and weekly Dec 21 books are identical to the cent at the shared
strikes; terminal, max, min and yearly books are ordered with margin). Locks are the only kind of cross-tenor
edge that needs no model, and none was open. The model-based version ("the market prices the path
contracts from a different distribution than the terminal ladder") needs the model to be better than the
quoters who set the terminal ladder; LESSONS.md calls that "the model is smarter" and it is not a mechanism.

## Markets and data
- Kalshi series (all already in `config/fund.json` universe.series_by_pod): P4 lists KXAAAGASD, KXAAAGASW,
  KXAAAGASM, KXAAAGASMAXM, KXAAAGASMINM, KXAAAGASMAX, KXAAAGASMIN, KXDIESELD, KXDIESELW, KXDIESELMON,
  KXDIESELYE, KXDIESELMAXY, KXDIESELMINY; P5 also lists KXAAAGASMAXM and KXAAAGASMINM; P8 lists
  KXAAAGASD/W/M and KXDIESELD/W/MON; P2 lists KXAAAGASD and KXDIESELD. **No config change is needed.**
  Not listed anywhere: nothing relevant was missing (KXAAAGASEOYNJ and the state series are out of scope).
- Fields the recorder keeps per market (confirmed in `data/snaps/*/*.json.gz`): `yb, ya, ybs, yas, nb, na,
  last, vol, vol24, oi, strike{type,floor,cap}, close, fee=['k', mult, maker_flag]`. Depth (`ctx.book`) only
  for held/resting/watched markets. **`data/snaps` omits markets with vol24 = 0** (LESSONS), so quiet far rungs
  are missing from every count below.
- Fee flag: `fee[2]` (maker charged) is 1 only on KXAAAGASM; it is 0 on KXAAAGASD/W/MAXM/MINM/MAX/MIN, so maker
  orders there are fee-free in the paper broker (`engine/fees.py`); taker is `ceil(0.07*C*P*(1-P))` everywhere.
- Rules text (get_market / get_event_odds, 2026-12-20 22:10-22:18Z):
  - KXAAAGASD-26DEC21 and KXAAAGASW-26DEC21: both "strictly greater than $X on Dec 21, 2026 according to AAA",
    same close 2026-12-21T04:59Z, same expected expiration 15:00Z. **Same reading, two books** (daily strikes
    every $0.005, weekly every $0.02). Weekly and daily dates coincide only on the weekly event's date
    (here Monday Dec 21; "Monday" is inferred from the 2026-12-19 universe note, I did not list other weeks).
  - KXAAAGASM-26DEC31: "strictly greater than $X on Dec 31, 2026 according to AAA", close 12-31T04:59Z,
    strike_date 12-31T15:00Z.
  - KXAAAGASMAXM / MINM: "If AAA reports that the maximum price / the price ... is greater than / lower
    than $X at any time from December 1, 2026 through December 31, 2026, inclusive"; close 12-31T04:59Z but
    **expected expiration 2027-01-01T05:15Z**, strike_date 12-31T05:00Z.
  - KXAAAGASMIN: "less than $X at any time from Issuance (March 23, 2026) through Dec 31, 2026, inclusive";
    close 12-31T06:25Z, expected expiration 2027-01-01T06:45Z.
  - **Differences that could break a bound and that I could not resolve from the text:** the path contracts
    say "AAA reports", not "the posted national average on date D"; the text does not say whether an
    intraday change of the live page counts, whether the Dec 31 posting counts for the path series after the
    terminal's 15:00Z reading, or how ties and rounding are handled (AAA publishes four decimals, e.g.
    $3.3424, so a tie at a 0.05 strike is negligible). The expirations differ by 14 h. A bound that holds
    on paper may fail on a reading-time difference; that risk applies to any lock built on it.
- Clock: slow (30 min) would be enough for locks that persist; a lock that lives less than one tick cannot
  be traded by this engine (fills stamped at tick start, quotes fetched over the next 91-121 s: LESSONS).

## Expected edge net of fees and spread, and capacity
All numbers are from tool results on 2026-12-20, fetched 22:10:31Z-22:18:19Z (`get_event_odds`,
`get_market`, `get_market_orderbook`); prices in dollars, taker fee per 100 contracts rounded up to the cent.

**Level.** AAA national regular, page "Price as of 12/20/26": $3.3424 today, $3.3491 yesterday, $3.4228 a week
ago, $3.6898 a month ago, $2.8662 a year ago (WebFetch of gasprices.aaa.com, stored copies retrieved 12:16Z and
16:06Z; AAA's page states no update time). The Dec 21 daily ladder at 22:10:31Z: >3.335 bid .98 / ask .99,
>3.340 bid .01 / ask .02, so the Dec 21 reading is priced inside (3.335, 3.340], i.e. 0.24c-0.74c below today.
The series is falling about 1.15c/day over the week (-8.04c) and -0.67c over the last day, so "random walk with
tiny drift" is not the regime today.

**1. Daily vs weekly twins, Dec 21, strike 3.34** (22:10:31Z daily, 22:10:43Z weekly): daily bid .01 x8,645.8 /
ask .02 x4,336; weekly bid .01 x9,923.1 / ask .02 x4,906. Lock (buy daily YES + weekly NO): cost .02 + (1-.01)
= 1.01, gross -1.0c; fees .14 + .07 = $0.21 per 100 = 0.21c; net -1.21c per contract. Exactly identical books.

**2. Terminal vs max, Dec 31, strike 3.60**: terminal bid .01 x620,728.97 / ask .02 x26,187.41; MAXM bid .02
x27,231.97 / ask .03 x10,343.75. Lock (buy MAXM YES + terminal NO): .03 + .99 = 1.02, gross -2.0c; fees .21
+ .07 = 0.28c; net -2.28c. A lock needs MAXM ask < terminal bid (the opposite of every rung seen).

**3. Terminal vs min, strike 3.30**: MINM "<3.30" bid .43 x2 / ask .55 x1; terminal ">3.30" bid .69 x1,944.81 /
ask .70 x4,566.22. Lock (buy MINM YES + terminal YES, pays >= 1): .55 + .70 = 1.25, gross -25c. At 3.20: MINM
ask .08 + terminal ask .99 = 1.07, gross -7c.

**4. Yearly MIN vs December MIN, strike 3.20**: yearly "<3.20" bid .08 x38.29 / ask .10 x7.54; MINM "<3.20" bid
.05 x61.4 / ask .08 x32. Lock (buy yearly YES + MINM NO): .10 + .95 = 1.05, gross -5c. The nearest pair to
parity, MINM ask .08 vs yearly bid .08, is not a lock (it loses when the year path breached 3.20 before Dec 1;
the open market implies it did not, but that is an inference) and would still cost fees.

**5. Fee wall.** At tail prices (<= 3c or >= 97c) a taker leg costs 0.07c-0.21c per contract, so a violation of
one full 1c tick would clear fees; at mid prices (50c) one leg costs 1.75c per 100 lots, so a lock needs more
than 3.5c gross. The book is a 1c-tick book, so every real violation would be >= 1c. None occurred (below).

**Recorded snapshots (45 frames, 2026-12-19 23:36Z to 2026-12-20 21:58Z, read-only)**: strict lock conditions
(sum of asks < 1, i.e. gross > 0), taker fees ignored, so net counts can only be lower:
| Relation | Pairs compared | Gross > 0 | Best gross seen |
|---|---|---|---|
| Within-event strike monotonicity, gas D/W/M/MAXM/MINM/MAX/MIN | 1,686 | 0 | 0.0c |
| Daily vs weekly, same date, any strike pair (D->W 56, W->D 44) | 100 | 0 | 0.0c |
| MAXM(K1) vs terminal(K2 >= K1) | 200 | 0 | -1.0c |
| MINM(K1) + terminal(K2 <= K1) YES+YES | 296 | 0 | -1.0c |
| Yearly MIN(K1 >= K2) vs MINM(K2) | 213 | 0 | -2.0c |
| Diesel: monotonicity D/W/MON/YE/MAXY/MINY | 1,487 | 0 | 0.0c |
| Diesel: daily vs weekly same date (33 + 46) | 79 | 0 | 0.0c |
Also: 77 twin strike-frames for gas D/W, 44 with bid and ask identical in both books (the rest differ by one
tick, none crossed); for diesel 33 twin strike-frames, 15 identical. Yearly MAX (strikes 4.60-7.00) has no
common strike with MAXM (3.55-4.10), so that bound could not be tested.

**Model-based coherence (not a lock).** Normal random walk, 10 daily steps Dec 22-31 from 3.337, mean and sd
fitted only on the terminal rungs 3.30 / 3.40 (mean 3.336, sd 7.2c over the 10 days, i.e. 2.28c per step),
400,000 paths, the Dec 20 reading 3.3424 included in the running min/max: model MINM <3.30 = .496 (quote .43 /
.55), <3.25 = .173 (quote .17 / .22), <3.20 = .041 (quote .05 / .08). Inside the spreads. The right tail is not
coherent with a normal (terminal >3.50 quoted .05 / .06 vs .01 model; MAXM >3.55 quoted .01 / .03 vs .002) but
every rung from 3.60 to 4.10 is held at 1c-3c, which is the one-tick floor plus resting 1c bids (620,728 at
3.60), not a ladder shape. Selling that tail would be a directional longshot-premium trade, not a cross-tenor
identity, and diesel's record high of $6.5276 dated 9/22/26 (AAA page) shows the regime has jumps; I do not
claim an edge. The Dec 20 daily ladder was also sharp: at 2026-12-19 23:36Z it priced >3.340 at .97 / .98 and
>3.345 at ask .02, and the page later showed 3.3424, inside the priced bracket. MINM <3.30 has 1 contract at
the best ask (depth, fetched just after 22:18:19Z: asks .55 x1, .56 x10.34, .60 x4.23; bids .43 x2, .42 x7.72, .40 x2,139).

**Edge: zero measured; capacity: none for locks (no lock). The only sizable quotes (620k at 1c) sit on rungs
whose other side is a 1c-2c ask.**

**What I could not measure.** (a) Frequency over time: 45 frames / 22 h of a weekend; one snapshot is not
evidence of frequency. (b) The distribution of daily AAA changes: `data/meta/settled.json` has 0 entries, the
ledger holds no AAA history, and the page gives only five levels, so realised daily vol and the drift/vol
regime could not be estimated. (c) Rungs with vol24 = 0 (not recorded). (d) Any difference in reading time
between the terminal and the path contracts. (e) Whether the open yearly "<3.20" market truly has no earlier
breach in 2026.

## Kill condition (pre-declared)
Status is rejected, so the test is on the rejection. **Re-open** (status open) if a read-only scan over at least
200 further consecutive recorded frames (about 4 days, including a Monday where the daily and weekly dates
coincide and a day with a >=3c AAA move) finds at least 5 frames with a lock whose net payoff after
taker fees is >= +0.5c per contract and whose both legs show >= 100 contracts. **Stay rejected** if the
count is 0 to 4. Any single net-positive lock with >= 100 contracts on both legs, traded same-instant,
falsifies "never" and would be the first evidence of a different quoter on one series.

## Risks and failure modes
- Repeats LESSONS: "A complete lock or basket always settles as a win on the paper ledger, so settlement can
  never falsify it; count a set as evidence only if every leg priced at one instant" (P8-10, P8-09, P6-04): any
  future lock must be audited for leg timing; and "Adjacent rungs of one series are quoted by the same liquidity
  providers and stay ordered to the cent; crosses show up between series with different quoters" - this
  measured it on AAA (0 of 4,061 comparisons: 2,495 gas, 1,566 diesel).
- Reading-time and wording differences between terminal and path contracts (above) could turn a paper bound into
  a loss; never treat MAXM/MINM as the same measured quantity as the terminal without that being read.
- A taker lock leg missing a fill leaves a directional position (P8-01, P8-03).
- **Finding for the Head of Engineering / CRO (not alpha):** `fund/subjects.py` `subject_key` falls through to
  `E:<event>` for a market with no `und`, game code or release; the AAA rows in `data/snaps` carry no `und` field.
  By that reading (code read, not executed), KXAAAGASD-26DEC21 and KXAAAGASW-26DEC21, which settle on the same
  AAA figure, are two subjects with separate 1.5% limits, and KXAAAGASM/MAXM/MINM are further subjects that move
  with the same level. A P4 bot (PASSTHROUGH-401 trades both D and W) can therefore hold roughly twice the
  intended exposure to one number. Only the Head of Engineering may change `fund/`; verify first by running
  `subject_key` on those two ids.
- The daily/weekly/monthly ladders are pinned to the AAA level to ~0.5c a day ahead, so PASSTHROUGH-401's
  stated limit (the market sees live AAA, the bot only the last settled print) is confirmed from the other side.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_event_odds` KXAAAGASD-26DEC21 (fetched 2026-12-20T22:10:31Z), KXAAAGASW-26DEC21
  (22:10:43Z), KXAAAGASM-26DEC31 (22:10:52Z), KXAAAGASMAXM-26DEC31 (22:12:11Z), KXAAAGASMINM-26DEC31
  (22:12:53Z), KXAAAGASMIN-26DEC31 (22:13:43Z): all quotes, sizes, close/expiration times and `rules_primary` texts
  quoted above (several first calls returned HTTP 429 and were retried).
- Kalshi connector `get_market` KXAAAGASMINM-26DEC31-3.30 (22:18:19Z) and `get_market_orderbook` for the same
  ticker: the 1-contract best ask and the book levels. No fee field is returned by get_market; the fee
  multiplier and maker flag come from the recorder's `fee` field in `data/snaps` and `engine/fees.py`.
- [AAA Gas Prices](https://gasprices.aaa.com/) and [AAA Gas Prices, national](https://gasprices.aaa.com/?state=US)
  - national regular $3.3424 / $3.3491 / $3.4228 / $3.6898 / $2.8662 (current, yesterday, week, month, year),
  "Price as of 12/20/26", highest regular $5.0165 (6/14/22), highest diesel $6.5276 (9/22/26); no update-time text.
- Repo (read-only): `FUND.md` section 1, `roles/_COMMON.md`, `roles/RESEARCH.md`, `LESSONS.md`,
  `STRATEGY_GUIDE.md` section 5, `DATA_SOURCES.md`, `config/fund.json` universe.series_by_pod, `engine/fees.py`,
  `fund/subjects.py`, `research/notes/commodity-universe-2026-12-19.md`, `research/ideas/PASSTHROUGH-401.md`,
  `PASSTHROUGH-402.md`, `CROSSTENOR-102.md`, `data/snaps/2026-12-19/2336.json.gz` through
  `data/snaps/2026-12-20/2158.json.gz` (45 frames), `data/meta/rules.json`, `data/meta/settled.json` (empty).

## Review (source check, 2026-12-20)
Reviewer: Head of Research. **VERIFIED** - rejection stands.
- AAA national page opened (stored copy retrieved 16:06Z): regular $3.3424 current / $3.3491 yesterday / $3.4228 week / $3.6898 month / $2.8662 year, "Price as of 12/20/26" - matches the idea; the series is falling ~1.15c/day, so the "tiny drift" premise is false today (the idea says so).
- Kalshi book numbers are the researcher's own tool results and were not re-pulled; the claim "0 of 4,061 lock comparisons had gross above 0" is a ledger count I did not recompute, so treat it as the researcher's measurement. Consistent with CROSSTENOR-603's independent finding of zero strike-monotonicity crossings.
- Side finding (Engineering, not alpha): the idea reports `fund/subjects.py` may key the Dec 21 AAA daily and weekly events as two subjects although they settle on one AAA number. By the researcher's reading only, not executed. Filed in research/notes/ for the Head of Engineering; research cannot change `fund/`.
