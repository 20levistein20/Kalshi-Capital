---
id: EVENTS-002
title: Forecaster beat — year-end culture designations & awards (Word/Person/Game of the Year, Grammys) via designator history + rules-text parsing
family: events
mandate: P7
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
"X of the Year" and award markets list many candidates and settle on one designator's
decision. Examples:

| Series | Mutually exclusive? |
|---|---|
| KXWORDOFTHEYEAR (Merriam-Webster) | yes |
| KXTIME (Person of the Year) | no; several people can resolve YES |
| KXFT, KXTIMECEO, KXTIMESATHLETE | not checked |
| KXGAMEAWARDS | yes |
| KXGRAMAOTY | not checked |

Prices in these markets track name recognition and retail enthusiasm. They do not reflect two
things:
- (a) the designator's documented selection habits: Merriam-Webster's human editors pick from
  lookup data, and the 2025 pick, "slop", was announced Dec 15, 2025;
- (b) the exact resolution rules, for example group winners, multiple winners and pictured
  covers.

A forecaster that reads the rules closely and starts from the designator's past behaviour
should beat the market on the top 3-6 candidates in the weeks before the announcement.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.** Fans and name-recognition buyers. Bürgi, Deng and Whelan
  report that Kalshi contracts priced under 10c lose over 60% of what buyers pay, and that
  takers lose -31.46% post-fee against -11.99% for makers. Retail taker flow in multi-candidate
  culture events is exactly this population.
- **How rules parsing creates edge.**
  - KXTIME's rules make every person named in a group designation, or pictured on a cover,
    resolve YES. Several legs can therefore win.
  - The first 50 KXTIME-26 legs had YES bids summing to 2.93 on 2026-12-01. A trader who
    assumes the legs are mutually exclusive misprices them. A forecaster who reads that rule
    prices the "group/concept" scenario correctly.
- **When to trade.** Edge is assumed only on legs with mid between 0.15 and 0.75, before the
  announcement window. TimeSeek's easy tier (mid below 0.10 or above 0.90) is negative for
  every model, so longshot fading is NOT part of this beat. That belongs to a separate
  LONGSHOT idea if one exists.

## Markets and data
- **Kalshi series:** KXWORDOFTHEYEAR, KXTIME, KXFT, KXTIMECEO, KXTIMESATHLETE, KXGAMEAWARDS,
  KXGRAMAOTY, and the KXGOOGLESEARCH year-end lists.
- **Engine fields:** bid/ask/sizes, `mutually_exclusive` flag, rules excerpt, open and close
  times. The full rules text is needed. The engine keeps 400 characters of `rules_primary`,
  but the KXTIME multi-winner clause is in `rules_secondary`. Fetch the full text once per
  event.
- **External sources:** the designator's own pages, such as Merriam-Webster's Word of the Year
  page and its list of stand-out 2025 lookup words, plus published nominee and shortlist
  lists, plus wire coverage of announcement dates.
- **Clock:** slow (30 min). Forecasts refresh every 6h. Do not forecast within 72h of the
  announcement, which is near resolution.

## Expected edge net of fees and spread, and capacity
- **Observed liquidity.** The KXWORDOFTHEYEAR-26DEC legs are 3-8c wide with 1-215 contracts at
  the touch (22:39:17Z): larping 0.23/0.31, Agentic 0.09/0.12, Looksmaxxing 0.04/0.10. KXTIME-26
  leaders are 1c wide with more size; JAM was 0.28/0.29 with 2,329×15,704.
- **Taker fee per contract (C=100):** 1.47c at 0.30 and 1.12c at 0.20. On a 1c-wide KXTIME
  leg, fair must exceed ask by 1.47c + 2c buffer, so about 3.5c at 0.30. On an 8c-wide
  KXWORDOFTHEYEAR leg, the cost from mid is 4 + 1.5 + 2 = 7.5c, which is too wide for a taker.
  In that series the engine's post-only maker path is the only sensible entry.
- **Example.** Fair 0.38 vs ask 0.30 gives 8c gross - 1.47c fee = 6.53c net (C=100).
- **Expected net edge (planning assumption, not measured).** +2-4c per contract on gated
  trades. No study measures culture-category LLM edge on Kalshi. TimeSeek's category split has
  no culture bucket, and its Sci/Tech and Politics buckets were negative.
- **Capacity.** Small:
  - about 6-10 events a year in peak season (Nov-Feb);
  - about 2-4 tradable legs each;
  - depth of a few hundred to a few thousand contracts on leaders;
  - one subject per event, so the 1.5%-of-pod subject cap binds ($900 worst case if the pod is
    $60k).

## Kill condition (pre-declared)
Kill on any of these:
- (a) The fund's Brier rule: after 30 resolved forecasts, Brier is no better than the market's
  at forecast time.
- (b) After the 2026-27 award season (by 2027-03-31) or 30 fills, net realised P&L is below 0,
  or edge at fill is below +1c per contract.
- (c) Any loss caused by a misread rule (multi-winner or exhaustiveness). This pauses the beat
  until the rules checklist is fixed.

## Risks and failure modes
- **Tiny independent sample.** Each event is one outcome. Thirty resolved forecasts may take
  more than a year, so the Brier retirement test will be slow and noisy.
- **Leaks and announcement timing.** The 2025 Word of the Year went to AP in an exclusive
  interview ahead of the Monday announcement. Informed traders can move first, which is
  adverse selection near the announcement. Hence the 72h exclusion.
- **Thin books** (1-5 contracts at the touch on several KXWORDOFTHEYEAR legs). Paper fills from
  sweeping prints may overstate the size really available.
- **Lessons repeated.** LESSONS.md is absent. The external lesson is Prediction Arena's
  conclusion that research volume does not predict outcomes. Do not over-research name
  popularity.

## Sources (each opened by the author; the reviewer opens them again)
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/html/2604.04220). All models were negative on
  easy-tier markets. Contrarian calls (more than 20 points off the market) were correct 80.9%
  of the time on toss-ups and 19.8% on easy markets.
- [Bürgi, Deng & Whelan, Makers and Takers, UCD WP2025/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf).
  Buyers of contracts under 10c lose over 60%. Post-fee returns were -31.46% for takers and
  -11.99% for makers. The entertainment price coefficient was 0.020 (SE 0.012).
- [Merriam-Webster Word of the Year page](https://www.merriam-webster.com/wordplay/word-of-the-year).
  The 2025 word was "slop", picked by human editors. Other stand-out lookup words were listed
  (for example "performative" and "touch grass").
- [PBS NewsHour, 2025 word of the year is "slop"](https://www.pbs.org/newshour/nation/merriam-websters-word-of-the-year-for-2025-is-ais-slop).
  The article is dated Dec 15, 2025, and AP had an exclusive interview before the announcement.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?). Taker fee formula;
  the maker multiplier defaults to 0.
- Kalshi MCP public reads, 2026-12-01:
  - KXTIME-26 at 22:39:03Z: not mutually exclusive, multi-winner rule in rules_secondary, first
    50 legs had YES bids summing to 2.93.
  - KXWORDOFTHEYEAR-26DEC at 22:39:17Z: MECNET, 9 legs, close 2026-12-31T15:00Z.
  - KXGAMEAWARDS-2026 at 22:39:17Z: MECNET, GTA VI at 0.94/0.95.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). All 10 models negative on easy tier; contrarian calls 80.9% (toss-ups) vs 19.8% (easy). Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. <10c buyers lose over 60%; makers −11.99%, takers −31.46%; entertainment slope 0.020 (SE 0.012). Found.
- https://www.merriam-webster.com/wordplay/word-of-the-year — opened; 2025 word "slop", chosen by editors; "performative" and "touch grass" listed. Minor correction: the page ties the other stand-out words to lookup data; it does not say "slop" itself was picked from lookup data.
- https://www.pbs.org/newshour/nation/merriam-websters-word-of-the-year-for-2025-is-ais-slop — opened; Dec 15 2025 (a Monday); AP interview before the announcement. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened. Found.
- Kalshi KXTIME-26 (public MCP) — not mutually exclusive; multi-winner clause in rules_secondary. Found (sum of 50 bids not re-summed). KXWORDOFTHEYEAR-26DEC-LAR 0.23/0.31, ask size 215, close 2026-12-31T15:00Z — matches. KXGAMEAWARDS-2026-GTA 0.94/0.95 — matches.
- fee arithmetic: correct (1.47c at 0.30, 1.12c at 0.20; example 8 − 1.47 = 6.53c).
