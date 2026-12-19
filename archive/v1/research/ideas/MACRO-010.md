---
id: MACRO-010
title: Jobless-claims holiday weeks priced off a year-over-year scaled fair (year-ago SA print x current YoY ratio) instead of the last print - measured, no repeatable edge; shelve, keep Y1 as a second W+2 reference
family: macro
mandate: P5
author: "researcher (research_daily 2026-12-15 bell A)"
status: rejected
claimed_by: null
created: 2026-12-15
---

## Hypothesis
KXJOBLESSCLAIMS settles on one DOL number, the advance seasonally adjusted (SA) initial-claims figure for the week.
In the holiday weeks after Thanksgiving, the seasonal factors swing hard: on Dec 10 the factors "had expected an
increase of 65,524 (or 36.0 percent)" in NSA claims. A trader who centres the ladder on last week's print will
be wrong wherever that print is a holiday-distorted level. The 2026 Thanksgiving calendar (Nov 26) is one day
off the 2025 calendar (Nov 27), so the year-ago week, in the current factor vintage, has gone through nearly the
same seasonal path. The proposed outside fair is

    Y1_t = SA_{2025,t} x SA_{2026,t-1} / SA_{2025,t-1}

that is, the year-ago print for the same Thanksgiving-aligned week, scaled by the latest year-over-year ratio.
Y2 and Y4 replace the last week's ratio with the ratio of 2-week and 4-week sums. The hypothesis: the ladder
misprices claims in the holiday weeks (W+2 to W+5 after Thanksgiving: the Dec 17, Dec 24, Dec 31 and Jan 7
releases), and a YoY fair, which Kalshi did not set, beats both the ladder and the "last print" anchor.

**Measured result: no.** On the 7 consecutive-season pairs available, the YoY fair ties the pod's existing
"last print + mean holiday drift" fair (Fair A) at W+2. It is worse than the naive last print at W+4 and W+5. The
2026 W+2 fair moves 9k depending on the ratio window (184.0k / 185.8k / 192.8k), a range that contains the
ladder's 190.0k median. No rule repeats across the four upcoming releases, so this idea gets no bot.

## Mechanism (why the edge would exist and who is on the other side), and why it does not hold up
- **Proposed counterparty:** retail and consensus-following takers who centre the claims ladder on the last
  print, or on the economists' consensus. The idea assumes they under-react to the seasonal factor path, and
  that the year-ago analogue carries that path for free.
- **Why it does not hold up:**
  1. The year-ago analogue carries last year's *idiosyncratic* holiday noise along with the seasonal path. In
     the current vintage, 2025 W0 to W+2 ran 216 -> 235 -> 224. The 1-week ratio 193/235 = 0.821 and the
     4-week ratio 191.75/222.75 = 0.861 differ by 4%, which is about 9k at this level.
  2. The structural-time-series factors (BLS, since Mar 14 2024, last revised Mar 19 2026) already absorb most
     of the regular holiday pattern. What remains is the residual W+2 drop that Fair A already captures (pod
     study: 9 of 9 seasons negative).
  3. The ladder is not anchored on the last print. On 26DEC10 the T-1h ladder median was 194.9k against a last
     print of 181k, and the print was 193k (pod mechanics file). So the "anchoring" counterparty is not
     visible in the one release the fund has scored.
- This matches the inherited lesson "when a model's fair value disagreed with Kalshi, the model usually came to
  Kalshi's price". It also matches the Fed FEDS 2026-010 finding (LESSONS, Outside evidence) that Kalshi macro
  markets are accurate.

## Markets and data
- **Kalshi:** KXJOBLESSCLAIMS-<release date>, "at least K" SA initial claims, 5k strikes, close 13:29Z on
  release Thursday.
- **Live read**, get_event_odds KXJOBLESSCLAIMS-26DEC17, fetched 2026-12-15T00:18:19Z (week ending Dec 12 =
  W+2). YES bid/ask:

  | strike | bid/ask | strike | bid/ask | strike | bid/ask |
  |---|---|---|---|---|---|
  | 170k | 0.90/0.99 | 190k | **0.50/0.53** | 210k | 0.01/0.05 |
  | 175k | 0.89/0.97 | 195k | 0.33/0.38 | 215k | 0.01/0.04 |
  | 180k | 0.79/0.87 | 200k | 0.17/0.37 | 220k | –/0.04 |
  | 185k | 0.68/0.73 | 205k | 0.06/0.08 | | |

  - vol24 was 1,263 on 190k, 1,087 on 185k and 306 on 195k. OI was 1,353 / 1,266 / 356.
  - The mid-implied median (linear in the mids, K-0.5k) is **190.0k**. The pod's 12-11 and 12-13 reads were
    190.2k and 190.3k, so the ladder has not moved in 4 days.
- **Orderbook**, get_market_orderbook KXJOBLESSCLAIMS-26DEC17-190000, read right after the odds call (~00:19Z;
  the tool returns no timestamp).
  - YES bids: 0.50 x14, 0.49 x4, 0.45 x16, 0.44 x182.34.
  - NO bids: 0.47 x95.52, 0.46 x100, 0.45 x200, 0.44 x200.
  - So about 216 NO lots are available within 6c of the touch.
- **Next ladders:** search_markets "initial jobless claims December 24 2026" (00:18:19Z) shows no
  KXJOBLESSCLAIMS-26DEC24 event yet. Kalshi lists each week after the prior print. The same search shows
  KXEURUSDEVENT-24DEC260930, KXBTCEVENT-24DEC260930 and KX2YRRATEEVENT-24DEC260845 tied to "US initial jobless
  claims" on Dec 24, and KX5YRRATEEVENT-31DEC260845 on Dec 31. That confirms Thursday releases on Dec 24 and Dec 31.
- **Fees:** `config/fund.json` fees.maker_series does not contain KXJOBLESSCLAIMS. `data/cache/kalshi_series.json`
  has `"KXJOBLESSCLAIMS":{"c":"Economics","f":"quadratic","m":1.0}`. So the maker fee is 0 and the taker fee is
  ceil(0.07*C*P*(1-P)).
- **External data, all keyless DOL/BLS public text:**
  - The DOL Dec 10 2026 release: SA 193,000; prior week 181,000; NSA 264,267; year-ago NSA 314,915; year-ago
    SA 235,000; 4-week average 191,750 vs 222,750 a year earlier.
  - The 9-season Thanksgiving-aligned SA table and the 2026-vintage revision table, from
    `pods/P5/research/2026-12-11-claims-holiday-weeks.md` §2-§3 (DOL releases cited there). The 2025 row is
    Feb-2026 vintage: 217, 192, 237, 224, 215, 200, 207. Revisions from the 2026 factor update: Nov 29 192 -> 216,
    Dec 6 -2, Dec 13 0, Dec 20 0, Dec 27 +3.
  - I could not re-open the 2025-season source PDF (permission timeout, see Sources). The 224 for Dec 13 2025
    rests on the pod file and will be checked against the prior-year column of the Dec 17 release.
- **Engine:** a bot could carry Y1's inputs as a static table, since the year-ago prints are published, and read
  the last print from ctx.settled. But ctx.settled brackets the print only to 5k, so the bot would need an exact
  value (`expiration_value` is not used anywhere in `engine/`). No new feed is needed. DATA_SOURCES.md rules out
  FRED (terms) and CME (paid).
- **Clock:** slow. The fair changes once a week, at the print.

## Expected edge net of fees and spread, and capacity
Script: `/tmp/claude-0/-home-claude-kalshi-capital/c6be301d-c621-52da-91b3-21b5307561e4/scratchpad/macro/claims_yoy_fair.py`
(stdlib only; re-runs every number below).

**Backtest** (7 consecutive-season pairs: 2015->16, 16->17, 17->18, 18->19, 22->23, 23->24, 24->25; first-print
vintages; target W+k with information through W+k-1). RMSE in thousands, mean error in brackets:

| week (2026 release) | naive last print | Fair A (LOO mean drift) | Y1 (1-wk ratio) | Y2 (2-wk) | Yall (W-1..W+k-1 sums) |
|---|---|---|---|---|---|
| W+2 (Dec 17) | 17.5 | **7.8** (+0.4) | 9.0 (-0.0) | 17.0 | 16.6 (-5.3) |
| W+3 (Dec 24) | 12.9 | 13.5 (-1.4) | 13.9 (+2.4) | 14.1 | **10.9** (-1.8) |
| W+4 (Dec 31) | **9.2** | 10.8 (+3.8) | 15.1 (+6.5) | 14.2 | 11.2 (+4.8) |
| W+5 (Jan 7) | **14.8** | 15.4 (-1.9) | 17.7 (-3.0) | 21.4 | 19.8 (+0.9) |

No YoY variant beats Fair A at W+2. At W+3 to W+5 every model is within noise of the naive last print, and the
naive print wins two of the three weeks. One win in 12 cells (Yall at W+3, 10.9 vs 12.9, n = 7) is not evidence.
The vintage is mixed (first prints, not current-vintage year-ago values), which can only add noise to the Y fairs.

**Live W+2 comparison** (fair N(mu, backtest RMSE); P(YES) = 1 - Phi((K - 0.5k - mu)/sd)):

| fair | mu | sd | P(>=185k) | P(>=190k) | net edge of the best side at the touch, 190k |
|---|---|---|---|---|---|
| Fair A (pod pre-registration) | 177.3k | 7.3 | 0.162 | 0.047 | NO @0.50: +43.5c |
| Y1 = 224 x 193/235 | 184.0k | 9.0 | 0.476 | 0.27 | NO @0.50: +21.3c |
| Y2 = 224 x 374/451 | 185.8k | 17.0 | 0.530 | 0.413 | NO @0.50: +7.0c |
| Y4 = 224 x 191.75/222.75 | 192.8k | 16.6* | 0.692 | 0.580 | YES @0.53: +3.2c |
| ladder mid | 190.0k | – | 0.705 | 0.515 | – |

\*Y4 uses the Yall RMSE as a proxy, the nearest backtested window.

- **Fee arithmetic** for the NO at 0.50 on 190k, 100 lots: the taker fee is 0.07 x 100 x 0.50 x 0.50 = $1.75,
  already a whole cent, so ceil leaves it at $1.75, or 1.75c a contract. Under Y1, P(YES) = 0.2693, so the NO
  is worth 0.7307, and 0.7307 - 0.50 - 0.0175 = +21.3c.
- **Maker:** the fee is 0 on this series. A resting NO bid at 0.48 (one tick inside the 0.47 NO bid) would book
  0.7307 - 0.48 = +25.1c on paper. But P5's fill census found that claims makers fill only on strikes with flow, and
  that fills on a release ladder are adverse.
- **Read as evidence, the table says the family disagrees with itself.**
  - The same idea, with three defensible ratio windows, puts the 190k NO anywhere from +21c to -9.7c (Y4 says
    the NO is 9.7c rich).
  - The one variant that holds up in the backtest (Y1) agrees in *direction* with the pod's Fair A: the ladder is
    too high for a W+2 week. That is the pod's existing, pre-registered W+2 claim, not a new edge.
- **Repeatable net edge from this idea: none measured.** There is about one W+2 a year. For the other three
  holiday releases the fair is no better than the last print, and the last print does not price the ladder.
- **Capacity**, had there been an edge: ~216 NO lots within 6c on 190k at 00:19Z, and ~2,650 lots/day across
  185-195k. P5's per-market worst-case cap is 0.5% of pod capital, about $500, roughly 1,000 NO lots at 0.50.
  Flow, not the cap, binds.

## Kill condition (pre-declared; here a re-open condition, because the idea is rejected now)
The idea stays rejected unless **all** of the following hold over the four holiday releases (Dec 17, Dec 24,
Dec 31 2026, Jan 7 2027), scored by **Jan 8 2027**:
1. Y1's absolute error is smaller than the T-1h ladder median's absolute error on at least 3 of the 4 releases.
2. Y1's summed Brier, over strikes two-sided at T-1h with sd = 9.0k at W+2 and the W+k backtest RMSE otherwise,
   beats the ladder mids' summed Brier on at least 3 of the 4 releases.

Pre-registered Y1 values. Each uses the latest SA print as revised in that release, which is known by T-24h:
- **Dec 17:** 224 x 193/235 = **184.0k**.
- **Dec 24:** 215 x (Dec 17 print)/224.
- **Dec 31:** 203 x (Dec 24 print)/215.
- **Jan 7:** 207 x (Dec 31 print)/203.

The year-ago bases are the 2026-vintage values from the pod file. If the prior-year column of each release
shows a different year-ago value, score both and report the pre-registered one as primary.

If the condition holds, re-open as `open` and seek n >= 12 releases before any build (the P1-03 rule: a kill
test the fund cannot reach is no kill test). Anything else means the claims ladder stays priced by the pod's
existing log, and this idea stays shelved.

**Dec 17 tie-break:** if the print is >= 190k (the ladder median), Y1 and Fair A are both wrong in the same
direction. That would also count against the pod's W+2 claim, per its own §6 rule.

## Risks and failure modes
- **Inherited strategy lesson ("the model usually came to Kalshi's price"; KA-008 chain pricer -2.5%) and Fed
  FEDS 2026-010:** Kalshi macro ladders are accurate. A "last-year analogue" fair is the kind of model that
  converges to the market, not the reverse.
- **KA-014 (one macro number, -25%):** two fairs saying "ladder too high" on the same release are one bet, not
  two. Y1 and Fair A share inputs (the 2025 path and the last print), and their backtest errors have the same
  sign in 2016, 2018 and 2024. Do not size them as independent.
- **P1-03 (kill test unreachable):** one W+2 a year makes any W+2-only bot untestable inside the 21-day ranking
  window. That is why this is a shelf, not a bot.
- **P5-01 (derived fair vs a direct market):** Y1 is derived from a year-old number. Before quoting, compare it
  with every direct price on the same release: the ladder and the KXEURUSDEVENT/KXBTCEVENT/yield-event markets
  that react to it.
- **MACRO-005 (g estimate):** a pre-registered outside estimate lost to the market on its first release. Expect
  the same here unless the re-open condition is met.
- **P5-05 exposure:** P5-05 holds 28 YES >= 180k on 26DEC17. Y1 puts P(>=180k) at 0.69 against a 0.83 mid, the
  same direction as Fair A, but less severe.
- **Data:**
  - n = 7 pairs.
  - First-print vintages in the backtest.
  - The 2026 factor revision moved 2025 Thanksgiving week by +24k. A year-ago base can move by that much in an
    annual revision.
  - I could not open the BLS current-factors file, so the 2026 week-by-week factor path was not checked directly.

## Sources (each opened by the author; the reviewer opens them again)
- [DOL UI weekly claims release, Dec 10 2026](https://www.dol.gov/ui/data.pdf?release=20261210) (WebFetch stored
  copy, retrieved 2026-12-14 14:43Z), opened twice. It gives:
  - SA advance 193,000, "an increase of 12,000 from the previous week's unrevised level of 181,000";
  - NSA 264,267, up 82,175 (+45.1%), with "The seasonal factors had expected an increase of 65,524 (or 36.0
    percent)";
  - NSA year-ago 314,915, prior week NSA 182,092;
  - prior-year SA column 235,000 (the weekly table lists Dec 6, 2025 at 235);
  - 4-week average 191,750 vs a prior-year 222,750.
  No factor table is included.
- [BLS, Seasonal adjustment for weekly UI claims](https://www.bls.gov/lau/seasonal-adjustment-for-weekly-unemployment-insurance-claims.htm)
  (stored copy 2026-12-13 22:11Z): structural time series models since the Mar 14 2024 release; the latest
  revision was issued Mar 19 2026 and revised factors from 2021 forward; factor files are at
  current-factors.htm/.xlsx. The page does not say whether next-year factors are published in advance.
- **Blocked, not used:**
  - https://www.bls.gov/lau/current-factors.htm (WebFetch permission timed out);
  - https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20260179.pdf (Feb 5 2026 release;
    permission timed out, so the 2025 row was not re-verified by me);
  - shell curl to oui.doleta.gov/unemploy/csv/ar539.csv, www.atlantafed.org and query1.finance.yahoo.com
    (proxy 403).
- **WebSearch** "DOL unemployment insurance weekly claims seasonal adjustment factors 2026 published" and
  "oui.doleta.gov unemploy seasonal factors 2026 ...": result lists only (DOL release URLs); no result page was
  relied on beyond the two above.
- **Kalshi `get_event_odds` KXJOBLESSCLAIMS-26DEC17**, fetched 2026-12-15T00:18:19Z: the 11 strikes and quotes in
  the table above. Rules: "at least K seasonally adjusted initial jobless claims for the week ending Dec 12, 2026";
  source https://www.dol.gov/ui/data.pdf; close 2026-12-17T13:29Z.
- **Kalshi `get_market_orderbook` KXJOBLESSCLAIMS-26DEC17-190000**, ~00:19Z: YES bids 0.50x14, 0.49x4, 0.45x16,
  0.44x182.34; NO bids 0.47x95.52, 0.46x100, 0.45x200, 0.44x200 (10 levels, truncated).
- **Kalshi `search_markets`** "initial jobless claims December 24 2026", fetched 2026-12-15T00:18:19Z:
  KXJOBLESSCLAIMS-26DEC17 is the only claims ladder; release-linked KXEURUSDEVENT-24DEC260930,
  KXBTCEVENT-24DEC260930, KX2YRRATEEVENT-24DEC260845 and KX5YRRATEEVENT-31DEC260845.
- **Repo (read-only):**
  - `pods/P5/research/2026-12-11-claims-holiday-weeks.md`: the 9-season SA table, Fair A N(177.3, 7.3), the
    revision table, and the 2026 W-mapping.
  - `pods/P5/research/2026-12-13-claims-shadow-mechanics.md`: the 26DEC10 T-1h median 194.9k vs print 193k.
  - `pods/P5/NOTES.md`; `config/fund.json` (fees.maker_series); `data/cache/kalshi_series.json` (KXJOBLESSCLAIMS
    quadratic, m 1.0); `DATA_SOURCES.md`; `LESSONS.md` (Strategy, Outside evidence, P5-01, P1-03).

## Review (source check, 2026-12-15)
**VERIFIED WITH CORRECTIONS** — status stays `rejected`. Reviewer re-opened https://www.dol.gov/ui/data.pdf?release=20261210
(stored copy 2026-12-14 14:43Z): SA 193,000; prior week 181,000 unrevised; NSA 264,267 vs 182,092; year-ago SA 235,000 and NSA
314,915; 4-week average 191,750 vs 222,750; "seasonal factors had expected an increase of 65,524 (or 36.0 percent)" — all match.
Reviewer re-read `get_market_orderbook` KXJOBLESSCLAIMS-26DEC17-190000 at ~00:22Z: YES bids 0.50×14, 0.49×4, 0.45×16,
0.44×182.34 match; correction: the NO 0.47 level now shows 55.52 lots (file: 95.52), other NO levels unchanged — live book drift,
no effect on the verdict. Caveat carried: the 2025 year-ago bases (224/215/203/207) come from pods/P5/research, not a source the
author or reviewer re-opened (BLS factor file and DOL 2025 PDF were not reachable unattended). The rejection does not depend on
them: the Y1/Y2/Y4 fairs disagree by ~9k, which is the finding.
