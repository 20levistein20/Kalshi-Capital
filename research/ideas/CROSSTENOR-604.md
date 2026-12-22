---
id: CROSSTENOR-604
title: Dec 31 same-close structure across commodities (year-end vs month-end vs daily/weekly) - only gold and diesel have two ladders on one close, both are dust after fees, and the gold gap that 603 relies on is closing - REJECTED as an extension, with a dated re-open scan
family: crosstenor
desk: P6, P4, P1
mandate: P6
author: "researcher subagent for the Head of Research (direction: crosstenor, Dec 31 close structure), 2026-12-22"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
The Dec 31 close is a special calendar point: for several commodities a year-end ladder (KXxxxDIRY / KXxxxYE) and a December month-end ladder (KXxxxMON) are supposed to settle on the same close, and the daily and weekly ladders of that day could join them. CROSSTENOR-603 found a 5-14c gap for gold only. The question was whether the same structure exists for silver, WTI, Brent, natural gas, copper, diesel, and whether a net-of-fee gap or lock can be measured there. **Result: it does not.** Only two underlyings have two ladders on one Dec 31 reading (gold, diesel). Both give fee-clearing locks worth at most about $0.55 per set, on one gold path / one diesel day, and the gold gap that CROSSTENOR-603 stands on has mostly closed since Mon Dec 21 (section "603 interim"). The extension is rejected; a dated re-open scan is pre-registered for the Dec 29-31 listings, where three more same-close pairs may appear.

## Mechanism (why the edge exists and who is on the other side)
None that survives. What the books show: the year-end ladders (KXGOLDDIRY, KXWTIDIRY, KXDIESELYE) are old, high-open-interest books (DIRY OI 9k-29k per rung per 603; KXDIESELYE 7.6k-31k), the month-end ladders are newer and quoted by other makers. A gap at one rung comes from different quoters and different legacy holders, which is what LESSONS means by "crosses show up between series with different quoters". But where the two ladders really read one number (diesel: same-strike YES+NO complement), the cross never exceeds 2c gross, i.e. inside the fee and spread wall; where it is wide (gold: 10-15c) the two settle on different Pyth symbols, so it is not a lock and the counterparty is whoever believes the XAU/USD feed will sit above the index feed. I cannot see who trades (no ladder trade tape was read), so no counterparty is identified. **Unverified.**

## Markets and data
Frames: `data/snaps` = **107 frames**, 2026-12-19 23:36Z to 2026-12-22 05:58Z; UTC days 12-19 (1 frame), 12-20 (47), 12-21 (47), 12-22 (12); **weekday frames 59, weekend frames 48**. Every series below is present in 107 of 107 frames (gold, WTI, diesel year-end/month-end). `data/meta/settled.json` has 17 entries and none from these events: **0 settled observations of any Dec 31 ladder exist**. One expiry = one independent observation, so every number below describes quotes from one expiry per pair.

Enumeration (script section 1/1b: every commodity series with its events and close, plus (underlying, close) groups with >= 2 series; rules text from `data/meta/rules.json` and connector `get_market`):

| Underlying | Year-end ladder | Month-end ladder | Daily / weekly on the same close | Same close and same source? | Verdict |
|---|---|---|---|---|---|
| Gold | KXGOLDDIRY 12-31 22:00Z, Pyth "Gold" (Metal.XAU/USD per 603) | KXGOLDMON 12-31 22:00Z, feed Metal.Index.1OZGOLD/USD (603) | KXGOLDD-26DEC31: not listed (dailies list about 35 h ahead); KXGOLDW closes Thu 1:45 PM EST on 12-24, a different instant | same instant, **different symbol** (rules for DIRY name no feed) | no lock; only CROSSTENOR-603 zone pair |
| Silver | none surfaced (`search_markets` "silver price at year end", page of 10 of 209: gold, WTI, silver MON only) | KXSILVERMON 12-31 22:00Z | KXSILVERW 12-24 18:45Z; Dec 31 not listed | n/a, one ladder | no pair |
| Brent | none (series list) | KXBRENTMON 12-31 22:00Z | KXBRENTW closes Thu 12-24 22:00Z (5 PM), same Pyth Brent; **a Dec 31 (Thursday) W or D is not listed**, my guess `get_event_odds KXBRENTW-26DEC3117` returned HTTP 404 | only after listing | re-open scan R1 |
| Natural gas | none | KXNATGASMON 12-31 22:00Z | KXNATGASW 12-24 22:00Z, same logic | only after listing | re-open scan R1 |
| Copper | none | KXCOPPERMON 12-31 22:00Z | KXCOPPERW closes 1:45 PM EST | no | no pair |
| WTI | KXWTIDIRY 12-31 19:30Z, ICE settle, February 2027 contract | none (DIRY is the Dec 31 ladder) | KXWTI daily/KXWTIW bracket for 12-31 not listed (`KXWTIW-26DEC3114` HTTP 404, guessed ticker); KXWTIMAX/MIN (ICE front-month settle path, same 19:30Z close) have MAX strikes from $115 up and MIN strikes at $65 and below (last frame) against a perp at 81.5, so no strike overlaps DIRY's 75-90 | ICE both, but nothing to compare today | re-open scan R2 |
| Diesel (AAA, P4) | KXDIESELYE-26DEC31 "AAA national average price for diesel on December 31" | KXDIESELMON-26DEC31 "the Diesel Price on December 31" (no source named, `rules_secondary` empty); `expected_expiration_time` 2027-01-07 08:30Z vs YE 06:30Z | both close 12-31 04:59Z | probably AAA, **not provable from the rules text**; I could not open the event page (`get_event_odds` 429, kalshi.com blocked) | dust, below |
| Platinum, palladium | perps exist (KXPLATINUMPERP, KXPALLADIUMPERP) but no ladder series appears in any frame | | | | no pair |

The path markets (HIGHM/LOWM, close 01-01 04:59Z, window Dec 9-Jan 1) share a symbol with MON but are bounds, not same-close identities; BARRIER-504 (rejected) already measured them (0 net-positive frames in 877 path-vs-terminal comparisons) and I did not repeat it.

## Expected edge net of fees and spread, and capacity
Method (`research/notes/crosstenor-604-yearend-2026-12-22.py`, output `.out.txt`, `python3 -I`, deterministic: two runs byte-identical, `cmp` checked; sha256 starts 12829659b011e701): for each of the 107 frames, every strike pair with K1 <= K2, buy ladder-A YES(>K1) at ask and ladder-B NO(>K2) at 1 - yes_bid, both directions; payoff at least $1 if the two ladders read one number (exactly $1 at K1 = K2). Fee per leg `ceil(0.07*C*p*(1-p))` at C = min(both displayed sizes, 30); executable only if C >= 10 on both legs. NO sizes are the YES-bid sizes (snaps keep no nb/na sizes).

**Gold MON/DIRY** (9,318 strike-pair-frames): gross > 0 in 168 pair-frames (88 frames); executable and net > 0 in 49 pair-frames in 35 frames. Three families: 603's own lock version, MON YES >3566.99 + DIRY NO >3600 (cost 0.97, net +0.37 to +0.60c, C 30, 14 frames 12-19 to 12-21); and two far-tail pairs: MON YES >3966.99 + DIRY NO >4000 (best of all: cost 0.97, gross 3.0c, C = 18, **net +1.82c/ct = $0.33 per set**, 2 frames on 12-20); DIRY YES >4000 + MON NO >4086.99 (cost 0.98-0.99, net +0.60c at K2 = 4047 and +1.53c at K2 = 4086.99, C 30, 33 pair-frames, all Dec 21). Maximum dollars per set: 1.82c x 30 = $0.55. **Zero hits in the 12 frames since Dec 22 00:00Z.** Not a lock either: both legs lose only if DIRY reads above K2 and MON at or below K1 (a $33-$87 symbol gap at S near 4,000), but 603 documents that the symbols differ and nobody has measured their settle basis.

**Diesel YE/MON** (3,098 strike-pair-frames): gross > 0 in 28; executable and net > 0 in 13, all at the 4.80 strike (YE YES + MON NO, cost 0.98, net +0.37c at C 21-30 = $0.11 per set), all between 12-21 15:07Z and 21:16Z, **one UTC day**, none since. At 5.00 the cross is YE bid 0.07 (size 7) vs MON ask 0.06: C = 7, below the executable bar (connector `get_market`, 06:15Z: MON YES ask 0.06 x 1,000.75; YE YES bid 0.07 x 7.00, ask 0.08 x 775.38).

Capacity: tens of cents to about half a dollar per set, a handful of sets. No bot.

## 603 interim (kill test 1 of CROSSTENOR-603, not edited; its rule reproduced in script section 2)
603's rule: kill if the median net edge of the 3606.99/3600 zone pair (fees at C = min(sizes, 30)) is below +3c, or fewer than half of the frames show >= 10 contracts on both legs, or the median DIRY-minus-MON mid gap at 3600 (MON interpolated between 3566.99 and 3606.99) is below 3c, over the weekday frames of Dec 21-23 (about 140 frames). Frames so far: **59** (Dec 21: 47, Dec 22: 12). Pooled so far:

| Window | frames | executable (C >= 10 both legs) | median net c/ct | median gap at 3600 | S range |
|---|---|---|---|---|---|
| 603 original weekend sample (Dec 19 23:36Z - Dec 20) | 48 | 4 (8%) | +10.20 | +14.82c | about 3,653-3,658 (603) |
| Window so far (Dec 21 00:00Z -> Dec 22 05:58Z) | 59 | 39 (66%) | +5.43 (58 quoted) | +10.84c (n = 51) | 3597-3685 |
| Dec 21 only | 47 | 34 (72%) | +7.00 | +12.08c | |
| Dec 22 00:00-05:58Z | 12 | 5 (42%) | **-2.47** | **+1.51c** | 3597-3623 |

6-hour blocks (median net / median gap): 12-21 00-06Z +4.30 / +9.71c; 06-12Z +9.19 / +14.49c; 12-18Z +6.77 / +10.20c; 18-24Z +7.80 / +11.37c; **12-22 00-06Z -2.47 / +1.51c**. So none of the three kill conditions has fired on the pooled window (+5.43c >= 3c, 66% >= 50%, +10.84c >= 3c), but **all three conditions are failing in the latest 12 frames**, and Dec 21 contributes only 47 of the frames; if Dec 22-23 look like the last block the pooled medians will cross the kill lines during Dec 23. Context, not a conclusion: gold fell from 3,685 to 3,597 over the window (the pair's rung is now at the money), the correlation of the 3600 gap with the perp level is +0.50 over 51 weekday frames (gap larger when gold is higher; one path), and free-centre lognormal fits (script section 4; valid on both ladders in 42 of 107 frames, rms <= 3c) give the DIRY centre minus the MON centre of **$23.9 (12-20, 3 frames), $23.4 (12-21, 27), $7.8 (12-22, 12)**; DIRY centre minus perp S: 33.4, 26.6, 16.8; MON centre minus S: 9.5, 3.2, 8.9. Median over all valid frames 19.0, last six frames $-0.6 to +15 (5-6 DIRY anchors, noisy). Round trip is not an exit: marking the zone pair out at the bids costs the full spread (several cents on each leg) plus four fees: median -14.7c at +4 h, -10.5c at +12 h, -6.6c to the last frame (max -2.5c), 0 of 39 entries positive to the last frame. Hold to expiry is the only version, and it is one observation.

## Kill condition (pre-declared)
Status is rejected, so this is the test on the rejection and the re-open scans. Independent observations: **one per (underlying, expiry)**; at most gold, diesel, Brent, natural gas and WTI on Dec 31 = 5 correlated observations, 0 settled.
- **Stay rejected** unless one of these scans, run with `research/notes/crosstenor-604-yearend-2026-12-22.py` (add the pair strings to `PAIRS`; no other change) on frames recorded Dec 29 00:00Z to Dec 31 close, finds **>= 5 frames in the same pair with an executable lock netting >= +1c/ct after fees and >= 100 contracts on both legs** (the BARRIER-504 bar):
  - R1: KXBRENTW or KXBRENTD (Dec 31, 5 PM EST) vs KXBRENTMON, and KXNATGASW or KXNATGASD (Dec 31) vs KXNATGASMON; both are the same Pyth feed and (Brent) the same x.99 strike grid as MON per the 12-24 weekly, so a twin-book lock is the only thing they can show. Prior from CROSSTENOR-403 (AAA D/W books identical to the cent) and 603 (0 of 26,507 monotonic pairs crossing): zero.
  - R2: KXWTIW/KXWTI for 12-31 (ICE February 2027 settle) vs KXWTIDIRY (ICE February 2027 settle); a bracket set needs several legs, so only a same-strike YES+NO complement with a floor strike would count; expect that a $1-wide bracket partition cannot clear k fee legs.
  - R3: gold dust above (+1.5-1.8c on <= 30 contracts) counts only if it persists with >= 100 contracts; it did not exceed 30 in 49 pair-frames.
- **The 603 zone-pair family is closed** (this idea's recommendation, not a status change to 603): if the median gap at 3600 over Dec 21-23 frames is below 3c, 603's own test 1 kills it; 603's test 2 (settled DIRY vs MON consistency on Dec 31) can still be read from `settled.json` on 2027-01-01 as a free one-observation basis measurement, whatever its status.
- Re-check date: 2026-12-31 22:30Z (scan R1-R3 on the final-day frames), 2027-01-01 for settlement consistency.

## Risks and failure modes
- LESSONS "before calling legs a lock, prove one measured quantity, distinct strikes, one settlement source and one rules date" (P8-02): gold's two symbols differ, diesel MON names no source; this idea counts neither as a lock.
- LESSONS "a complete lock always settles as a win on the paper ledger, so settlement can never falsify it" (P8-10): the gold and diesel dust above would show a paper profit on Dec 31 and mean nothing about edge; do not seat a bot on it.
- LESSONS "taker fee wall": 2-leg locks need > 3-3.5c gross at mid prices; the survivors are 603's lock version (gross 3c, net +0.4-0.6c) and far-tail rungs where the fee is 0.1-0.5c and the gross is 1-3c, all on <= 30 contracts.
- Sample: 59 weekday frames, 107 in all, 3 and a half UTC days, one gold path (3,597-3,685); no frame from a Dec 28-31 session; markets with vol24 = 0 are not recorded; frames are 30 minutes apart.
- The enumeration is bounded by what the recorder and one `search_markets` page returned (10 of 209 results); a year-end ladder for silver, Brent, natgas or copper that is not in any frame is not proven absent. Listing of Dec 31 dailies/weeklies is inferred from the Dec 22-24 pattern (dailies appear 35-46 h ahead).
- `KXWTIDIRY` sub-title says "80 or above" while the rules say "above 80": a tie at exactly 80.00 would split ladders that otherwise read the same ICE settle.

## Sources (each opened by the author; the reviewer opens them again)
- Ledger (read-only): `data/snaps/2026-12-19/2336.json.gz` ... `data/snaps/2026-12-22/0558.json.gz` (107 frames), `data/meta/rules.json` (rules texts for all series above), `data/meta/settled.json` (17 entries, none relevant). Script and output: `research/notes/crosstenor-604-yearend-2026-12-22.py`, `.out.txt`.
- Kalshi connector (public reads), 2026-12-22 about 06:00-06:16Z: `get_market` KXWTIDIRY-26DEC31H1430-T80 (fetched 06:15:01Z: rules "settlement price of WTI Crude Oil on December 31, 2026 at 02:30 PM EST is above 80", rules_secondary "Settlement is based on the February 2027 contract", yes 0.48/0.55); `get_market` KXDIESELMON-26DEC31-T5.00 (06:15:57Z) and KXDIESELYE-26DEC31-T5.00 (06:15:58Z): rules texts and expected expirations quoted above; `search_markets` (three queries: Brent Dec 31 weekly, WTI year-end, silver year-end), `get_event_odds` KXBRENTW-26DEC3117, KXWTIW-26DEC3114, KXNATGASW-26DEC3117, KXBRENTD-26DEC2417, KXWTI-26DEC2418, KXGOLDD-26DEC2417 (all HTTP 404: guessed tickers, listing unknown), `get_event_odds` KXWTIDIRY, KXWTIMAX, KXBRENTW-26DEC2417, KXDIESELMON (HTTP 429, no data).
- Not opened: `https://kalshi.com/markets/kxdieselmon` (WebFetch refused, PROVENANCE_REQUIRED), so the diesel MON settlement source is **unverified**. No Pyth page was opened by me; the gold symbol claims (feed 3712 vs Metal.XAU/USD) are CROSSTENOR-603's, checked by its reviewer.
- Repo notes read: FUND.md section 1, roles/_COMMON.md, research/IDEA_TEMPLATE.md, LESSONS.md (tail), research/notes/settlement-spec-2026-12-22.md, research/ideas/CROSSTENOR-102, -403, -603, BARRIER-504, OVERREACT-811, LADDERFAIR-103, engine/fees.py.

## Review (source check, 2026-12-22, Head of Research)
**VERIFIED WITH CORRECTIONS (rejection stands).** I re-ran `research/notes/crosstenor-604-yearend-2026-12-22.py` with `python3 -I`: byte-identical to the committed `.out.txt`. I opened on the connector (fetched 06:24Z): `get_market KXDIESELMON-26DEC31-T5.00` (rules "the Diesel Price on December 31, 2026", no source named, expected expiration 2027-01-07 08:30Z) and `KXDIESELYE-26DEC31-T5.00` (rules "AAA national average price for diesel on December 31, 2026", expected expiration 2027-01-07 06:30Z): the two diesel ladders do NOT name the same source and expire two hours apart, so the diesel "lock" is unproven and must not be traded as one. `KXWTIDIRY-26DEC31H1430-T80` returned HTTP 429 for me (not retried), so the WTI ICE-settle reading rests on the author's fetch.
Corrections: (1) the author's "gold gap mostly closed" rests on the latest 12 frames (Dec 22 00:00-05:58Z), a window that is itself one overnight session of a falling gold price; (2) the interim reading of CROSSTENOR-603 test 1 (pooled medians +5.43c / 66% / +10.84c, none fired, the last 12 frames all below the lines) is the useful output: 603's first kill test is decided at the 12-24 00:00Z deadline from the full window, and it can flip during Dec 23. I did not edit 603. The re-open scans R1-R3 (Dec 29 to Dec 31 close) are accepted as written; expected outcome 0 hits (prior 0 of 26,507 monotonic pairs).
