---
id: CROSSTENOR-614
title: Wing-skew term structure across tenors (daily vs weekly vs month-end of one underlying) - the month-end right tail carries a call-skew premium that the daily lacks (+1.3c vs -0.4c over the left tail), but a z-matched risk reversal pays -2.3c to -2.9c net on every one of 22 events; REJECTED as a trade, with a dated re-measurement
family: crosstenor
desk: P1, P3, P6
mandate: P1, P3, P6
author: Head of Research subagent
status: rejected
claimed_by: null
created: 2026-12-24
---

**Status note.** I wrote this as a candidate and then ran the cost test on the ledger before filing. It fails, so the status is `rejected`, not `open`. The one thing that survives is a pre-registered re-measurement (Kill condition). Nothing here is seatable, and no desk should claim it.

## Hypothesis
CROSSTENOR-609 measured the *at-the-money* implied-vol term structure (month-end 1.13-1.32x the daily) and CROSSTENOR-608/610/613 the centre, clock and forward-variance coherence. Nobody measured the *shape* of the wings by tenor. Claim tested: for one underlying, the ladder's right tail (YES on a rung 1.5-2.5 sd above the body) is priced richer than its left tail (NO on a rung 1.5-2.5 sd below), and that asymmetry **grows with tenor** (daily about 0, weekly in between, month-end largest). If it grows by more than the round-trip cost of a risk reversal (sell the right tail, buy the z-matched left tail on the same ladder), it is a cross-tenor relative-value trade that needs no perp and no view on the level of vol: it is short call-skew, long put-skew, one ladder against itself.

## Mechanism (why the edge would exist and who is on the other side)
The counterparty would be the upside-lottery buyer: a retail taker paying 4-8c for a rung that a body-fitted lognormal values at 1-3c. Outside evidence says this buyer exists on Kalshi and loses: contracts priced at 10c or less lose over 60% of the money, takers lose 31.46% on average against makers' 11.99% (Bürgi, Deng & Whelan, UCD WP2025-19), and the price-slope bias is significant in Financials (0.032) while the paper has no commodity category, so the commodity wings are an extrapolation I cannot verify. Why it would grow with tenor: a month-end rung is a "story" bet (Hormuz, a gas cold snap, gold at a record) held for 8 days, a daily rung is quoted by the same quant makers that quote the perp. This is a stated reason, not an observation; the ledger holds no maker or taker identities.

## Markets and data
- Series: KXBRENTD/W/MON, KXGOLDD/W/MON, KXSILVERD/W/MON, KXNATGASD/W/MON, KXCOPPERD/W/MON (`greater` rungs). All carry `fee = ["k", 1.0, 0]`: taker only, multiplier 1.0, no maker fee (checked in the 12-23 23:54Z frame).
- Data: `data/snaps/*/*.json.gz`, 189 frames, 2026-12-19 23:36Z to 2026-12-23 23:54Z. Script `research/notes/crosstenor614_skew_termstructure.py`, output `research/notes/crosstenor614_skew_termstructure.out.txt` (run with `python3 -I`; same-frame quotes only, no outcomes, no look-ahead; each frame is fitted and scored on its own rungs).
- Method: per frame and event, least-squares lognormal digital on the BODY (two-sided, spread <= 6c, 0.12 < mid < 0.88, >= 3 rungs, rms <= 3c, close > frame + 3 h). Wing rungs are scored at z = (ln K - m)/s, |z| 1.5-2.5; excess = tail mid minus model tail.
- Clock: slow (30 min); a standing-quote relation, not a flow event.

## Measurements (all from the committed output; counts are independent events, not frames)
Frame-events with a valid fit: 2,410 (D 981 / W 681 / M 748), but only **20 D, 5 W and 5 M distinct events**, each on 5 UTC days. The frames repeat standing quotes (CROSSTENOR-607's point), so read the event counts.

| tenor | right-tail excess | left-tail excess | skew R-L | events with both wings | per-event median skew (c) |
|---|---|---|---|---|---|
| D | +1.53c | +1.88c | **-0.35c** | 15 | 11 of 15 at or below zero, range -0.9 to +1.5 |
| W | +1.88c | +1.46c | **+0.53c** | 4 | -0.6, -0.2, +1.1, +2.3 |
| M | +2.25c | +0.74c | **+1.29c** | 4 | +0.8, +1.2, +1.2, +4.6 (all positive) |

The ordering D < W < M holds, with the same sign by underlying where a pair exists (S2: Brent +1.24c on M, gold +0.83c, silver +1.22c, natgas +4.58c, copper has no M event with both wings). Dropping rungs whose tail mid sits on the 1-2c quote floor changes nothing (M +1.27c, W +0.55c, D -0.36c), so the premium is not only a floor artefact. The size is about 1.3c on four month-end events from one expiry date.

**The trade fails on cost.** S3: sell a right rung at the YES bid, buy the z-matched left tail (|z_R - |z_L|| <= 0.3, both |z| 1.5-3.0, both YES bids >= 10 lots displayed) at the NO ask, taker:

| tenor | frame-events | events | mean right bid | mean left tail ask | gross | net of fees | per-event median net (c) |
|---|---|---|---|---|---|---|---|
| D | 309 | 14 | 3.11c | 5.38c | -2.28c | **-2.85c** | -3.7 -2.5 -2.8 -2.6 -3.3 -2.8 -2.4 -3.3 -2.7 -3.7 -2.6 -2.7 -2.4 -2.4 |
| W | 106 | 4 | 4.35c | 6.02c | -1.67c | **-2.36c** | -3.9 -0.8 -2.6 -2.7 |
| M | 187 | 4 | 3.50c | 5.17c | -1.67c | **-2.26c** | -2.4 -4.4 -1.6 -2.7 |

All 22 per-event medians are negative. Individual frame-events show up to +4.3c net on M (21 of 187 above zero, 12 above +1c), but they are not independent and not stable within an event; an earlier version of my pairing (nearest |z| = 2 on each side without matching) produced a fake +2.1c on KXSILVERMON by pairing a right rung at z = 1.56 against a left rung at z = -2.58, which is a z-mismatch and not skew, so the final script forces the match.

## Expected edge net of fees and spread, and capacity
Fee arithmetic, taker `ceil(0.07*C*P*(1-P))` at C = 100 per leg (engine/fees.py): right leg at 3.50c: 0.07 x 100 x 0.035 x 0.965 = $0.2364, rounded up $0.24, 0.24c a contract; left leg NO at 5.17c: 0.07 x 100 x 0.0517 x 0.9483 = $0.343, rounded up $0.35, 0.35c; fees 0.59c a contract, which is the gap between the M gross -1.67c and net -2.26c. The maker fee is 0 on these series, so a post-only version pays nothing in fees, but then both legs fill only when a taker crosses, and that taker has already seen the underlying move toward the strike (LESSONS "a resting bid on the favourite is filled by takers who have already seen the underlying move", P3-02, P3-01); I did not measure maker fills and claim nothing for it. Perps: no perp leg; a perp hedge of a wing digital has a delta of about phi(2)/sd (small) and costs 12 bps of notional a fill, 24 bps round trip, and would not remove the tail (that is LADDERFAIR-108 / OVERREACT-828's delta-hedged short-vol book, already open).

Net premium available (M skew +1.29c) against a round trip of 2.26c net loss: the skew would need to be about 3.6c larger. Capacity is moot: the displayed wing depth is 15-1,200 lots.

## Kill condition (pre-declared)
It is already killed as a trade by S3 (0 of 22 event medians above zero). The only live item is a measurement, no capital:
- **R1 (dated):** re-run `python3 -I research/notes/crosstenor614_skew_termstructure.py` on frames that include the January 2027 month-end events (listed on or after 2026-12-31) and the weekly events through 2027-01-22. **Re-open as `open` only if** at least 5 distinct month-end or weekly events across at least 3 underlyings have a per-event median S3 net of at least +1.0c with at least 100 lots displayed on both legs, **and** the per-event median M skew R-L is at least 3.0c. Otherwise leave it rejected; do not widen the pairing or the bands to find a positive.
- A skew term structure D < W < M with the same sign in at least 3 of 4 underlyings is a measured fact worth citing, not an edge.

## Risks and failure modes
- **Outcome test impossible.** `settled.json` holds 55 settled markets and no tenor ladder, so I measured quotes only. A right tail priced above a lognormal may simply be correct (oil and gas have real upside jump risk; 2.25c excess on a 3-4c tail is plausible fat-tail compensation). LESSONS: "when model and market disagree, the model usually came to the market" and "score a fitted or interpolated fair by position" (P6-07, P8-05). My fair is the market's own body extrapolated, not an independent value.
- **A short wing is a sold tail** (LESSONS P1-01, "every buy was a sold tail"; P6-01, P5-01): a risk reversal removes the vol level but not the jump; one commodity shock hits all four underlyings.
- **Both wings of a close, and adjacent rungs, are one bet** (LESSONS First-36-hours review, P3-02): 187 M frame-events are 4 events; size per ladder, not per rung.
- **Mid is not a price** (LESSONS "a mid-sum overround is the spread", P8-04): the excess is measured on mids; at executable prices the sign of the RR flips because the left tail ask sits 1.7c above the right bid.
- **Fit risk.** One body fit per event, rms <= 3c; the lognormal and the symmetric-z pairing are my choices, and the 1.5-2.5 band can mix floor and non-floor rungs (checked once, floor-free result above).
- **Sample.** 5 UTC days, one weekend plus holiday week, one expiry per tenor. Not generalisable.
- Not covered: spot-versus-futures path markets (KXNGASMAX settles on EIA spot), which CROSSTENOR-610 flagged and which I did not measure because the ledger holds no EIA daily spot series.

## Sources (each opened by the author; the reviewer opens them again)
- [Makers and Takers: The Economics of the Kalshi Prediction Market (Bürgi, Deng, Whelan), UCD WP2025-19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) - opened via WebFetch 2026-12-23 (stored copy): post-fee return -11.99% for makers and -31.46% for takers; contracts at 10c or less lose over 60%; price-slope bias 0.032 Financials, 0.031 Climate & Weather, 0.058 Crypto; no commodity category. Used only for the "longshot buyer pays" mechanism, which is therefore an extrapolation to commodity wings.
- Kalshi fee schedule PDF (`https://kalshi.com/docs/kalshi-fee-schedule.pdf`): **not opened** (WebFetch permission not granted). The taker and maker formulas above are taken from `engine/fees.py` in this repo, not from Kalshi's page; unverified by me against the venue.

## Review (source check, 2026-12-24, Head of Research)
VERIFIED WITH CORRECTIONS. Author filed it REJECTED on its own cost test; the measurement script and output are committed under research/notes/ and read as consistent with the stated conclusion. No external source was opened for the fee schedule (the page was refused by the permission layer): fees come from the repo's `engine/fees.py`. Status `rejected` stands; the pre-declared re-open rule in the file is the only route back.
