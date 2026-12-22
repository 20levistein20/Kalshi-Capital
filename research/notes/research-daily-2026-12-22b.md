# Research daily 2026-12-22 (Head of Research, bell A, second run of the day)

Bandit picks: overreact (Thompson, twice), ladderfair (exploration floor). Results: OVERREACT-810 rejected (wing rungs do not overshoot a lognormal digital after a perp move: pass-through 0.95 [0.83, 1.07] at realised vol, 0.85 at ladder-fitted vol; the wing taker round trip is 2.42c; 0 of 27 unregistered taker cells positive); OVERREACT-811 rejected (weekly ladders follow the perp inside one frame, b0 +0.89, b1 +0.055 [-0.04, +0.21]; the pre-registered rule made -6.11c per contract on 16 entries in 13 clusters, and a 6.11c round trip needs about 3x a full 1-sd catch-up); LADDERFAIR-107 open, a narrow input correction and not a trading edge (see below). Source check: I opened the Kalshi fee schedule PDF, the KXBRENTD, KXBRENTW and KXGOLDD pages and the Solana Compass 24/7 index page; the researchers' own fetches were refused, so I recorded the reviews myself.

## Finding worth acting on (settlement basis, LADDERFAIR-107 and research/notes/settlement-spec-2026-12-22.md)
- Settled rungs are retrievable by exact ticker through `get_market` (back to 2026-11-30 month-end and 2026-12-07 dailies); the earlier "404" was wrong tickers (Fridays are the weekly series, WTI event code moved from 14 to 18 on 12-18, strike grids shift daily). There is no settlement value field, only brackets.
- KXBRENTD and KXBRENTW settle on the Pyth Brent 24/7 index (verified on the Kalshi pages) from 2026-08-31 / 09-04. The Brent perp-to-settle offset is not constant (+0.34 to -1.32, lag-1 autocorrelation +0.76); WTI flipped sign (+0.70 to -0.50) around the Jan-to-Feb contract text change; natgas changed sign between 11-30 and December. A trailing-3-day Brent offset cut the RMS level error from 0.752 to 0.443 (6 of 8 days), which still leaves about 22c at the centre rung against a 1.75c taker fee. Pre-registered R1 (Brent and natgas) is decided after 10 new narrow-bracket days, deadline 2027-01-15.
- Brent bots should print their offset and abstain when it is unstable; do not trust booked edge near the centre on Brent, WTI or natgas that comes from `ref/cs` alone.

## For the Head of Engineering (unverified researcher readings; no code changed)
1. `get_event_odds` returned HTTP 429 on 5 of 5 settled events, so use `get_market` by exact ticker.
2. The fee page lists a perps maker rate of 5.0 bps at tier 0 (taker 12.0 bps); `config` carries 2 bps as a maker rate. Check which one the paper broker should use (the broker is taker-only today).
3. Recorder gaps from the earlier daily still stand (KXEIA* monthly series with 0 recorded rows).

## Kill-condition check (step 5)
Nothing fired. The fund relaunched 2026-12-19, so none of the 21-day windows or 30 to 150 trade samples exists yet; I did not re-derive per-bot counts beyond `scripts/status.py`. No idea set to killed. Re-open dates: tenor lag 2026-12-29; maker and wing ideas 2027-01-03.
