---
id: BARRIER-504
title: Model-free bounds between path/touch markets and terminal ladders (touch >= terminal, strike and deadline monotonicity, AAA twin lock) - REJECTED, no tradable lock
family: barrier
desk: P5
mandate: P5
author: "researcher (head of research bandit pick)"
status: rejected
claimed_by: null
created: 2026-12-21
---

## Hypothesis
P5's three ideas price path markets with a reflection model on the perp's vol (and the seated bots ran on a broken vol input). The model-free alternative is a logical bound between a running-extremum or touch market and a terminal ladder on the same underlying and date: P(max >= K) >= P(S_T > K), P(min < K) >= P(S_T < K), a higher strike is touched no more often than a lower one, an earlier deadline no more often than a later one, a wider window no less often than a narrower one. A violation net of fees is a lock; the reflection principle's "touch about 2x terminal" is only a soft signal. **After scanning every recorded frame (49) and pulling the unrecorded series live, no lock survives fees at any depth except one AAA pair worth at most $0.52 per episode. The idea is rejected.**

## Mechanism (why the edge exists and who is on the other side)
There is none that survives. The counterparty would have to be a quoter on one series who does not read the other. The books show the opposite: on 29,968 exact-tier pair-frames the ask of the bounded market was never below the bid of the bounding one (1 gross crossing, a 1-lot, 2c terminal-vs-terminal pair on KXNATGASD that nets -2c), and the continuous Pyth books (gold, Brent, copper) already quote path/terminal at 1.9-2.4x, i.e. the reflection principle itself (research/notes/barrier-bounds-2026-12-21.md section 5). The one lock that shows (below) is a thin yearly bid, 2-53 lots, that a taker consumed within the same half hour (20-lot print at 0.12, 2026-12-20 09:12:47Z, `data/episodes/2026-12-20`). Retail pays for headline barriers; nobody on the other side has size.

## Markets and data
- Path/touch series: KXAAAGASMAXM/MINM, KXAAAGASMAX/MIN (+ Texas, diesel MAXY/MINY), KXGOLD/BRENT/NATGAS/COPPER/SILVER/WTI HIGHM+LOWM, KXWTIMAX/MIN, KXWHEN{WTI,GOLD,SILVER}HIT, KXWTIHIT/GOLDHIT/SILVERHIT. Terminal ladders: KXAAAGASM/D/W, KXDIESELMON/YE/D/W, KXGOLDMON/D/W/EVENT, KXBRENTMON/D/W, KXNATGASMON/D/W, KXCOPPERMON/D/W, KXSILVERMON/D/W, KXWTI/KXWTIDIRY (ICE, other source). Full table with close dates, rule counts and which are recorded: note section 1.
- **Recorded by the engine** (`data/snaps`, 49 frames): 15 of the 22 P5 series at least partly; **7 are never recorded** (KXWTILOWM, KXBRENTLOWM, KXNATGASLOWM, KXSILVERHIGHM, KXCOPPERHIGHM, KXWHENGOLDHIT, KXWHENSILVERHIT: 54 market ids, vol24 = 0), so they cannot be replayed. Fields used: `yb, ya, ybs, yas, strike{type,floor,cap}, fee`; NO sizes derived from the opposite YES side (snaps keep no `nbs/nas`).
- Clock: slow would see the one live lock only while it lasted; irrelevant now that it is closed.

## Expected edge net of fees and spread, and capacity
Fee `ceil(0.07*C*P*(1-P))` per leg, multiplier 1.0 on every series here (`data/cache/kalshi_series.json`: `quadratic`; maker fee only on KXAAAGASM). Lock = buy YES(A) at ask + NO(B) at 1 - yes_bid(B).
- Best frame of the only surviving lock (MINM 3.20 YES + yearly MIN 3.20 NO, 2026-12-20 12:49Z, 31 lots): cost 0.09 + 0.88 = 0.97, gross 3.0c = $0.93; fees ceil(0.07*31*0.09*0.91*100)/100 = $0.18 and ceil(0.07*31*0.88*0.12*100)/100 = $0.23; **net $0.52, 1.7c/lot**. At 1 lot each leg pays the 1c minimum fee (net > 0 in 6 frames, best 2c).
- Across the sample: 14 of 49 frames net > 0 at the lots shown (08:46-17:23Z on 12-20), 3-32 lots, sum of the best-depth P&L $1.40 with the same lots re-counted each frame. Closed since 17:55Z; the 00:01Z frame and a live book after 00:17Z give gross -1c (MINM ask .08 + 1 - yearly bid .07 = 1.01).
- Capacity: about $0.5 per episode, one rung pair. That is not a bot.
- Everything else: 0 net-positive frames in 877 path-vs-terminal, 1,485 path-min, 1,458 strike-monotonicity, 225 window-nesting, 65 nested-deadline and 18 WHEN-vs-HIGHM comparisons (exact tier), 0 in 8,215 inexact-tier comparisons.

## Kill condition (pre-declared)
Status is rejected, so this is the test on the rejection.
- **Re-open** (status open) if a rerun of `research/notes/barrier_bounds_scan.py` on at least 200 further consecutive recorded frames (about 4.2 days, must include a weekday session with energy perps open and at least one frame after 2026-12-28 00:00Z) finds at least 5 frames with an exact-tier lock whose net payoff after taker fees is >= +0.5c per contract with >= 100 lots on both legs, counted over frames in which the legs were quoted at the same recorded instant.
- **Stay rejected** if that count is 0 to 4. Any single exact-tier lock with >= 100 lots on both legs and net >= +1c falsifies "never" and means a new quoter is on one series.
- Independent re-test of the soft 2x signal needs >= 30 settled path events each with a recorded pre-settlement terminal ladder; the ledger holds 0 settled events (`data/meta/settled.json` = `{}`), and the connector returns no price history, so it cannot be run before the January month-end settlements (2027-01-01) at the earliest, and only if the recorder keeps the same series.

## Risks and failure modes
- LESSONS "a complete lock always settles as a win on the paper ledger, so settlement can never falsify it": any lock that is ever built must be audited for same-instant quotes, not P&L. LESSONS "an eligibility filter that selects the absence of competitors" (P2-02): the twin lock existed only while one yearly bid sat at 0.12.
- LESSONS "taker fee wall": one leg at p=0.5 costs 1.75c per 100 lots; at tail prices 0.1-0.2c, so only tail-rung locks can clear it, and those are the 1c-tick books where bids and asks are ordered to the cent.
- One weekend, 49 frames (Sat 23:36Z - Mon 00:01Z), no weekday session, vol24 = 0 markets absent; frames 30 minutes apart (a lock under 30 minutes is invisible, one under about 2 minutes is untradable for this engine).
- Strike overlap limits family i to AAA, Brent, gold and natgas (877 pair-frames); diesel, copper HIGHM, silver, WTIMAX have no path strike at or below a recorded terminal strike.
- Pyth-vs-perp basis (natgas ladders sit 10-23c below the perp ref per research/notes/natgas-ladder-basis-2026-12-20.md; perp hourly close max 3.798 vs HIGHM T3.7 quoted .03/.13): the perp cannot certify an "already hit" barrier on natgas. Unverified code reading: p5_reflect_extremum.py lines 115-124 would price such a barrier at 0.97.
- AAA path markets finalise at the crossing (KXAAAGASMINM-26NOV30-3.60 closed 2026-11-25T14:23:52Z) while Pyth HIGHM/LOWM stay open (KXBRENTLOWM T84-T88 at 0.97-0.99, no ask): n = 2 and 1, so confirm before relying on either.

## Sources (each opened by the author; the reviewer opens them again)
No web page was opened: WebFetch of the Kalshi KXAAAGASMAXM market page and of the Wikipedia reflection-principle article returned PROVENANCE_REQUIRED (permission not granted), so none is cited. Evidence is the ledger and connector results, all timestamped:
- Ledger (read-only): `data/snaps/2026-12-19/2336.json.gz` through `data/snaps/2026-12-21/0001.json.gz` (49 frames), `data/episodes/2026-12-19..21` (books, 1,780 trade prints), `data/meta/rules.json`, `data/meta/settled.json` (`{}`), `data/cache/kalshi_series.json` (fee type/multiplier), `data/cache/perp_candles.json`, `engine/fees.py`, `config/fund.json` (universe.series_by_pod).
- Kalshi connector (public reads): `get_market` KXAAAGASMINM-26NOV30-3.30 (fetched 2026-12-21T00:16:16.028Z), KXAAAGASMINM-26NOV30-3.60 (00:16:28.031Z) and KXAAAGASM-26NOV30-3.60 (00:16:28.038Z): `result`, `close_time`, rules text ("at any time ... inclusive"; terminal "strictly greater than ... on Nov 30"); `search_markets` (00:16:10.672Z) and `get_event_odds` KXAAAGASMAXM-26NOV30 (00:16:03.489Z): closed events return no outcomes; `get_event_odds` KXWHENGOLDHIT-4000-14DEC261700 and KXWHENWTIHIT-90-14DEC261700 (00:16:45.587Z / .616Z), KXBRENTLOWM-31DEC26 (00:17:57.399Z); `get_market_orderbook` KXAAAGASMIN-26DEC31-3.20 and KXAAAGASMINM-26DEC31-3.20 (after 00:17Z, no fetched_at in the result).
- Repo notes read: FUND.md, roles/_COMMON.md, roles/RESEARCH.md, LESSONS.md, research/ideas/BARRIER-501/502/503, CROSSTENOR-403/603, pods/P5/CHARTER.md and NOTES.md, research/notes/p5-funnel-audit-2026-12-20.md, natgas-ladder-basis-2026-12-20.md, commodity-series.json, commodity-universe-2026-12-19.md, STRATEGY_GUIDE.md line 150 (reflection principle cookbook entry; not relied on for any number). Measurements: research/notes/barrier-bounds-2026-12-21.md, scripts research/notes/barrier_bounds_scan.py and barrier_reflection_ratio.py.

## Review (source check, 2026-12-21, Head of Research)
Status rejected stands. The author cites no web source (both WebFetch attempts were refused), so nothing external was relied on; all counts come from research/notes/barrier_bounds_scan.py over the 49 recorded frames. I did not re-run the scan. Rejection rests on 0 net-positive hard-bound frames; the AAA twin lock is real but about $0.50 per event.

## Review note (2026-12-25, Head of Research bell E, from SPREADMR-250)
CORRECTION to the "AAA twin lock" wording: a MINM "lower than $X" YES plus a yearly/monthly "strictly greater than $X" NO at the SAME strike is not a lock, because AAA ending exactly at $X with no earlier print below $X pays 0 on the package. SPREADMR-250 estimates that tie cell at about 0.6c (order of magnitude) and finds 0 net-positive exact-tier pair-frames at C >= 10 once same-strike ties are excluded. Status rejected unchanged.

## Re-test 2026-12-30 (quant P5, bell A): re-open condition NOT met, stays rejected
`barrier_bounds_scan.py` unchanged on 486 frames (12-19 23:36Z to 12-30 07:59Z, includes frames after 12-28): 0 frames with an exact-tier lock netting >= +0.5c at >= 100 lots on both legs (needed 5). Net-positive exact-tier frames: 4, all in the tie-risk family, 1 to 43 lots, $1.04 in all (AAAGASMINM 3.30 + AAAGASM 3.30 at 27 to 43 lots, last 12-26 18:49Z; diesel MINY/MON 4.90 at 10 and 1 lots). Note `research/notes/p5-path-rescans-2026-12-30.md`, output `p5-bounds-rescan-2026-12-30.out.txt`.
