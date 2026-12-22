---
id: OVERREACT-830
title: Delta-hedged ladder fade (rung fade paired with a perp sized by the digital's delta) - REJECTED; the hedge removes 60-85% of per-trade variance on a null population but costs 10-14c per lot in perp taker fees against a measured hedged gross of +0.7c to +1.9c, and cash-collateralised perps let a $1,250 slot hedge only 8% of the survivable size
family: overreact
desk: P8
mandate: P8
author: "researcher subagent for the Head of Research (overreact direction, corner: delta-hedged ladder fades), 2026-12-22"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Pairing an OVERREACT-802 rung fade with an offsetting paper perp position sized by the rung's delta (f = phi(d)/(S sigma sqrt tau) dollars of YES value per dollar of underlying; perp contracts per lot x = f/cs; hedge notional N = phi(d)/(sigma sqrt tau)) removes most of the per-trade variance, so the realised edge becomes measurable and the bid-mark drawdown survivable. Pre-registered bars (docstring of the script, sha256 prefix 5543ea09f47bca5b): A hedge round trip <= 0.5 x booked edge; B variance ratio <= 0.5 (upper bound <= 0.7); C hedged net > 0 with a positive 90% lower bound, n >= 30, >= 6 event clusters.

## Mechanism (why the edge would exist and who is on the other side)
The fade's counterparty is the impatient taker who sweeps a thin rung (OVERREACT-802). The hedge adds no edge; it strips the underlying so that only the rung-versus-perp residual is left. Measured, that residual is small: 74-77% of the unhedged trigger gross (+12.4c exact trigger, +7.6c relaxed) is the underlying's own move after entry (the perp moved +15 to +18 bps in the ladder-jump direction into the entry frame and -15 to -24 bps back afterwards), not the rung re-centring. Hedged gross is +1.9c [-0.8, +6.4] (T0, n 12, 5 events) and +0.7c [-0.7, +3.5] (T1, n 28, 5 events).

## Markets and data
- KXGOLDD/KXGOLDPERP, KXWTI/KXWTIFUTURE, KXBRENTD/KXBRENTFUTURE; 119 recorded frames 12-19 23:36Z to 12-22 12:07Z (`data/snaps`), `data/meta/perp_bars.json` for vol; no outcomes from `settled.json` (exits are observed bids).
- Script and output: `research/notes/overreact-828-delta-hedged-fade.py`, `.out.txt` (deterministic, md5 identical on re-run), findings `research/notes/overreact-828-delta-hedged-fade.md`.
- Clock: slow (frames 30 min); the hedge would have to be set in the same tick as the rung.

## Expected edge net of fees and spread, and capacity
Per Kalshi lot, cents (Kalshi taker `ceil(0.07*C*P*(1-P))` both ways 2.7-2.9c; perps 12 bps of notional per fill in the paper broker, funding 0.00c at these holds):
- ATM hedge round trip at 12 bps: gold 1.5 h 45.7c, 3 h 32.3c, 12 h 16.2c, 30 h 10.2c; WTI 3 h 15.2c, 12 h 7.6c. Break-even time to close for a 5c round trip: 125 h (gold), 28-31 h (WTI/Brent) at 12 bps; 22 h (gold) at 5 bps; 3 h (gold) at 2 bps. No daily ladder is longer than 30 h.
- On the 15 exact-trigger candidates (median N $40) the hedge round trip is 11.1c against a median booked edge of 9.3c: ratio 1.18x (bar A fails; T1 39 candidates: 8.8c vs 8.3c, 1.18x). At a 5 bps / 2 bps perp maker rate the ratio is 0.6x / 0.3x, but the paper broker has no perp maker fills.
- Replay net per lot: unhedged +9.6c (T0) / +4.9c (T1) (not claimed as edge, see risks); hedged net **-14.5c [-21.3, -9.8]** (T0) and **-12.2c [-16.0, -10.2]** (T1) at 12 bps, -6.6c / -6.3c at 5 bps, -3.2c / -3.7c at 2 bps (intervals: 90% bootstrap over 5 ladder events). Variance: VR 0.39 [0.30, 0.47] on 2,723 null entries held 1 h (bar B passes), 0.26 for 3 h holds; the ladder-implied delta is better (0.21 / 0.15).
- Capacity: perps are cash-collateralised, no leverage. Median N $65 in the 1.5-6 h mid zone, so a $1,250 slot hedges 19 lots (OVERREACT-821's survivable size is 229 lots: 8.4%); a $10,000 slot 154 lots; the pod stress caps allow about $10-15k of perp notional. The hedged fade is a position of roughly $1-10 of Kalshi premium at risk: dust for a desk rank.

## Kill condition (pre-declared)
Rejected now on bars A and C. Re-open only if BOTH hold: (a) Engineering ships perp maker fills AND a tier-0 maker rate <= 2 bps is confirmed from the Kalshi fee PDF; (b) a trigger cell has >= 60 distinct (series, frame) episodes (about 20 trading days at 18 episodes per 2.5 days) and the pre-registered hedged gross is >= 4c with a positive 90% lower bound. Earliest re-test 2027-01-20 (same date as the 60-day OVERREACT-817 re-test). Without (a) the arithmetic is closed: no fee-free hedge is available on a ladder shorter than 30 h.

## Risks and failure modes
- Power: 5 ladder events, 3 UTC days (day-cluster k=2-3), 8-18 distinct perp episodes; with clusters as the effective n the minimum detectable hedged gross is 12.6c (T0) / 8.6c (T1). The null is "no hedged gross above about 9-13c", not zero.
- The unhedged +9.6c / +4.9c looks like an edge and is not claimed: three-quarters is the perp's own reversal (0.60-0.98x of a 24 bps taker round trip, consistent with OVERREACT-817), Brent booked edges of 30c+ are the ref-vs-ladder basis (LADDERFAIR-107), 2/14 and 5/33 entries were censored (rung dropped by the recorder or close first) and could be losers, and exits are at the next frame's bid, not the bot's passive exit. This is the LESSONS rule 4 pattern (a win on one subject-day is unproven) and the P8-03 lesson (a single unhedged digital fade: its P&L was the underlying and the bid-mark ladder killed it).
- Part 3 (decomposition) was written after seeing Part 2 and is exploratory. A perp read that is seconds off the ladder read in one snapshot could manufacture the "perp reverses" figure; not separable from frames.
- Static hedge, 30-min frames, delta from the bot's vol blend with 2 days of bars; a dynamic hedge adds fills at 12 bps each. Maker 5 bps / 2 bps are bounds, not fills. The Kalshi fee schedule PDF was not opened.

## Sources (each opened by the author; the reviewer opens them again)
- Ledger and code read in this session (no external page carries the replay numbers): `research/ideas/OVERREACT-802.md` and `strategies/p8_flow/p8_ladder_overreaction_fade.py` (trigger and exit rule, parameters), `research/ideas/OVERREACT-821.md` (survivable size 183 lots per $1000 at 3-6 h), `LESSONS.md` P8-03 entry, `RISK.md` "Perps" (cash-collateralised, no leverage, stress caps 0.5% per market and 1.5% per group), `config/fund.json` `perps.fees` (taker 12 bps, maker 2 bps) and `perps.group_shock`, `engine/perps.py` (funding rule, locked collateral), `engine/fees.py` (Kalshi taker formula), `data/snaps`, `data/meta/perp_bars.json`.
- Kalshi connector `get_perps_market KXGOLDPERP` (public read tool, no URL; fetched 2026-12-22T12:30Z, no URL page) - `contract_size 0.001` (underlying = price/0.001, so N = f x S), `funding_deadband 0.00002`, `funding_cap 0.02`, top-of-book sizes 557 bid / 1,475 ask.
- [Kalshi API docs: get fee tier rates](https://docs.kalshi.com/margin-rest/fees/get-fee-tier-rates.md) - field descriptions give maker 0.0005 = 5 bps and taker 0.0012 = 12 bps as examples only; no tier 0 table (so 5 bps maker is an example, 2 bps is the repo's config).
- [Kalshi help: perps fees](https://help.kalshi.com/en/articles/19008082) - fees tiered by trading volume, maker fee zero from $10 million trailing 30-day volume; no tier 0 numbers (points to the fee schedule).
- NOT opened: `https://kalshi.com/docs/kalshi-fee-schedule.pdf` (WebFetch permission request not answered; do not retry). The 12 / 2 bps rates rest on `config/fund.json` and the two pages above.

## Review (source check, 2026-12-22, Head of Research bell B)
VERIFIED WITH CORRECTIONS. Opened https://docs.kalshi.com/margin-rest/fees/get-fee-tier-rates.md (maker 0.0005 and taker 0.0012 are schema examples only, no tier-0 table) and https://help.kalshi.com/en/articles/19008082 (fees tiered by trailing 30-day volume, maker fee zero from $10M, current rates only on the fee-schedule page): both confirm the author's reading, and that the "5 bps maker at tier 0" in the repo notes is NOT verified; the 12/2 bps rest on `config/fund.json`. The fee-schedule page itself was not opened by anyone. I re-ran the script under `python3 -I`: byte-identical to the saved output. The verdict (hedge perp fees 10-13c per lot exceed the whole unhedged gross; cash-collateralised slot hedges about 8% of the survivable size) does not depend on the unverified maker rate. REJECTED stands; the exploratory Part 3 (underlying move vs re-centring) carries no claim.

_Renumbered from OVERREACT-828 on 2026-12-22: bell D filed a different idea under that id in the same hour; the files in research/notes keep the original OVERREACT-828 names._
