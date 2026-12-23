---
id: CROSSTENOR-613
title: Twin-close ladders on the Dec-24 holiday week (a daily listed beside the weekly on ONE close for gold, silver, copper, Brent) and a negative-forward-variance census across all tenors - REJECTED, the twins agree to 0.01-0.10 sd and locks net -1.0c to -12.2c; the census finds 0 of 2,709 ordered tenor pairs with sd_later < sd_earlier
family: crosstenor
desk: P1, P6, P7
mandate: P1, P6, P7
author: Research subagent
status: rejected
claimed_by: null
created: 2026-12-23
---

## Hypothesis
Two things the existing CROSSTENOR/LADDERFAIR notes did not test, both falsifiable on the ledger:

(A) **Twin-close coherence, new listing.** CROSSTENOR-612 section B (12-22) found "no Dec-24 daily is listed beside" the Dec-24 weeklies. That is now false: the ledger shows `KXGOLDD-26DEC2413` and `KXSILVERD-26DEC2413` from the 12-23 10:38Z frame, `KXCOPPERD-26DEC2413` from 13:11Z and `KXBRENTD-26DEC2417` from 14:42Z. Each shares its close with the weekly (`KXGOLDW`, `KXSILVERW`, `KXCOPPERW` 18:45Z = 1:45 PM EST; `KXBRENTW` 22:00Z), the same Pyth index and the same rules sentence, so daily and weekly are ONE random variable quoted as two books. If the two books are quoted by different liquidity (LESSONS: "crosses show up between series with different quoters"), either a hard lock exists (YES at the lower strike + NO at the higher strike, one leg from each series) or the fitted centres disagree by more than the entry wall.

(B) **Negative forward variance.** For any martingale, sd of the later-closing ladder must be at least the sd of the earlier-closing one (Var(S2) = Var(S1) + E[Var(S2|F1)]); equivalently call prices are non-decreasing in maturity at equal strike, the calendar-spread condition of static-arbitrage theory. CROSSTENOR-608/609/610 measured forward variance and forward (mean) consistency but never counted violations of this ordering. If the thin month-end books are quoted off a different vol than the daily's, violations would show.

**Result: neither.** (A) 0 of 23 D-and-W frames across the four twins has a lock with net > 0 (best -1.0c silver, -1.6c gold, -7.1c copper, -12.2c Brent), and every fitted centre gap is 0.01-0.10 of the weekly's sd, below the 4.4-6.6c ATM wall in all 9 fitted frames. (B) 0 of 2,709 ordered pairs of same-underlying events (6 underlyings, 171 frames) has sd_later < sd_earlier; the median ratio is 2.05-3.01 and the 10th percentile 1.42-1.68. Nothing to seat. The only live piece is a one-shot settlement check tomorrow (Kill condition).

## Mechanism (why the edge would exist and who would be on the other side)
There is no counterparty that keeps paying. The twin books are quoted in 500-lot clips (best sizes 500 at gold D and W rungs) by what looks like one liquidity provider with one model, and the data say it prices both books off the same centre: gold D 3587.61 vs W 3589.00 at 14:42Z (sd 44.3 vs 46.1), silver 41.057 vs 41.046. A twin-close gap would need two independent quoters; the measured gap says there is one. For (B) the mechanism would be a clock or vol mismatch between tenors; CROSSTENOR-608/609 already measured it as real but inside the cost wall, and ordering violations would be the extreme version of it.

## Markets and data
- Series and events (all verified in `data/snaps/2026-12-23/1442.json.gz`): `KXGOLDD-26DEC2413` (8 rungs at 14:42Z, strikes ending in 4: 3514..3694) vs `KXGOLDW-26DEC2413` (9 two-sided rungs, strikes ending .99); `KXSILVERD-26DEC2413` vs `KXSILVERW-26DEC2413`; `KXCOPPERD-26DEC2413` vs `KXCOPPERW-26DEC2413`; `KXBRENTD-26DEC2417` vs `KXBRENTW-26DEC2417`. All `fee = ["k", 1.0, 0]` (taker quadratic, no maker fee).
- Settlement sources, read through the public connector `get_event_odds` on 2026-12-23 ~15:00Z (`research/notes/crosstenor_613_twin_sources.out.txt`): gold D and W both "Pyth - Gold" `Metal.Index.1OZGOLD/USD`, `strike_date` 2026-12-24T18:45:00Z; silver both `Metal.Index.SILVER/USD`; copper both `Commodities.Index.COPPER/USD`; Brent both `Commodities.Index.BRENT/USD`, 22:00Z. So the CROSSTENOR-603 gold mismatch (MON vs DIRY on different Pyth symbols) does NOT apply here. All 12 rung texts of the gold D and W events read the same sentence ("close price of the 1-minute candlestick for gold on December 24, 2026 at 1:45 PM EST is above K").
- Scripts and output: `research/notes/crosstenor_613_twin_close.py`, `.out.txt` (171 frames, 12-19 23:36Z to 12-23 14:42Z, read-only `data/snaps`).
- Clock: slow (30 min); the twins live about 1 day.

## Expected edge net of fees and spread, and capacity
Lock arithmetic as run: net per contract = 1 - ask_yes(lo) - (1 - bid_yes(hi)) - [fee(C, ask_yes(lo)) + fee(C, 1 - bid_yes(hi))]/C, fee = ceil(0.07*C*p*(1-p)) to the cent, C = min(top sizes, 10). Best frames: silver `T39.99` (W) ask 0.83 vs `T40` (D) bid 0.84 at 14:12Z: cost 0.83 + (1 - 0.84) = 0.99, gross +1.0c, exact fees ceil(0.07*6*0.83*0.17) = 0.06 and ceil(0.07*6*0.16*0.84) = 0.06 on 6 contracts = 2.0c a contract, net -1.0c at C = 6 (the displayed size). Gold `T3694` (D) ask 0.04 vs `T3702.99` (W) bid 0.03: 1 - 0.04 - 0.97 = -1.0c gross, -1.6c net. Copper and Brent are -7.1c and -12.2c (one-tick strike mismatch of 2c and 1.5 dollars). No frame has net > 0.

Soft version (fit both ladders to a normal CDF through two-sided mids, rms <= 3c): dp = 0.3989 |m_D - m_W| / s_W is the ATM probability gap. Silver (7 frames) median 1.64c, max 3.79c; gold (2 frames) median 0.76c, max 1.20c; the two-leg taker wall (half spread of each ATM rung + exact fees at C = 10) is 4.4-6.6c, so 0 of 9 frames reach it. The sample is small: gold has only 2 fit-valid frames, copper and Brent none (3 rungs or fewer on the D side), so for copper and Brent only the lock test speaks.

(B) arithmetic: 2,709 ordered pairs, 0 below sd ratio 1.0, so there is nothing to size.

Capacity: zero, nothing clears the wall.

## Kill condition (pre-declared)
Rejected now: pass bars written in the script docstring before any number was printed were (A) any frame with lock net > 0 or dp >= wall on 3 consecutive frames, (B) >= 3 clusters with sd ratio < 0.9; none was met.
One dated check remains and costs nothing: after the Dec-24 prints (gold, silver, copper 18:45Z, Brent 22:00Z) read both events' finalised rung results by exact ticker with the public `get_market`; if any D rung and any W rung disagree with one single settlement value (D `above 3694` finalised YES while W `above 3662.99` finalised NO is such a case) then the "same random variable" premise fails and this note is reopened as a settlement-symbol case like CROSSTENOR-603. Otherwise it stays closed. Re-run `python3 -I research/notes/crosstenor_613_twin_close.py` on the Dec-31 listings (Thursday: a daily beside the month-end for gold, Brent and others); CROSSTENOR-604 already holds that re-open scan, so no new date is declared.

## Risks and failure modes
- LESSONS "a complete lock always settles as a win on the paper ledger": even a positive lock here could never be falsified by settlement, so it would have to be judged at same-instant prices; none was found, so moot.
- LESSONS "adjacent rungs of one series are quoted by the same liquidity providers and stay ordered to the cent": that is what the twins show, extended across series on one close.
- Small sample: the twins existed for 1-9 frames (about 4 h for gold/silver, 1 frame for Brent) before this note; a gap could still open in the last hours. The Dec-24 gold, silver and copper close is 15 minutes after the CME early close (Gold settlement 12:30 ET, silver 12:25 ET, copper 12:00 ET on 12-24 per CME's holiday settlement-times file), so those twins may be thin or stale near the end; I did not test that and OVERREACT-812 owns the calendar.
- (B) tests only the ordering, not the size of forward variance; a book can be 5% too wide and still pass.

## Sources (each opened by the author; the reviewer opens them again)
- [Detecting and repairing arbitrage in traded option prices (arXiv 2008.09454)](https://arxiv.org/pdf/2008.09454) - states the static no-arbitrage constraints; the calendar-spread constraint C4 says that at equal strike the call price is non-decreasing in maturity (c at the earlier expiry <= c at the later), which is the ordering behind census (B).
- [CME Group, Christmas holiday settlement times 2026](https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/christmas-holiday-settlement-times-2026.pdf) - for Thu Dec 24, 2026 the settlement times are gold 12:30 ET, silver 12:25 ET, copper 12:00 ET and energy products 13:30 ET; relied on only for the thin-last-15-minutes caveat above. The page did not name an early-close time and did not name WTI, Brent or natural gas separately.
- Kalshi connector `get_event_odds` (public) on `KXGOLDD/W-26DEC2413`, `KXSILVERD/W-26DEC2413`, `KXCOPPERD/W-26DEC2413`, `KXBRENTD/W-26DEC2417`, fetched 2026-12-23 ~15:00Z - settlement sources and `strike_date` as listed above; one call returned HTTP 429 and was retried.

## Review (source check, 2026-12-23)
VERIFIED. Reviewer (Head of Research) opened the sources again with WebFetch: CME's Christmas 2026 settlement-times PDF gives Dec 24 gold 12:30 ET, silver 12:25 ET, copper 12:00 ET and energy products 13:30 ET as one group, WTI/Brent/natgas not named separately (matches the idea's caveat); arXiv 2008.09454 states calendar-spread constraint C4 (later-expiry call at least as expensive as the earlier one at equal strike). The `get_event_odds` settlement-source readout is saved in `research/notes/crosstenor_613_twin_sources.out.txt`; not re-queried (rate limit). Status `rejected` stands: the null result rests on 1 to 9 frames per twin pair, so it supports "no lock at today's quotes" and nothing about Dec-24 settlement behaviour; the one open check (D and W finalising inconsistently after the Dec-24 prints) is free and should be run on 2026-12-25.
