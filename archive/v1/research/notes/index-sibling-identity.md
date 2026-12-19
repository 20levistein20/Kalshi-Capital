# Index brackets off the same-close threshold ladder: the identity holds, but the anchor is too weak (P3, 2026-12-09)

Author: P3 researcher. Question from PM P3: can P3-04's identity (bracket [lo,hi] = T(>=lo) − T(>=hi)) price
KXINX / KXNASDAQ100 daily brackets off the same-close KXINXU / KXNASDAQ100U ladder, unblock the index lane
(CRYPTOVOL-004) without an external feed, and carry a maker seat?

**Verdict: no idea file yet (no CRYPTOVOL-005).** The identity is exact, but the evidence does not support a
maker today, for two reasons:
1. **The anchor is less informative than the book it would price.** Index threshold rungs are 8–20c wide. The
   implied fair band is spread(T_lo) + spread(T_hi), with a median of 17c (S&P) and 39c live (Nasdaq). The bracket's
   own book is 1–7c wide and was tighter than the sibling band in 17/17 snapshot observations and 5/5 live checks. A
   quote at "sibling mid ± 1c" therefore uses a fair with about ±8c of error to make a market in a book that already
   has a 4c spread. This is the opposite of crypto, where P3-04 works because the KXBTCD/KXETHD ladder is the
   deep, tight side.
2. **Flow could not be shown.** The data has no US cash-hours snapshots at all. Overnight, in 14.8 h of windows,
   2 bracket windows (75.7 contracts) had a sibling value, 0 passed P3-04's own sibling filter, and 0 side-known
   prints reached a fair ± 1c quote. The "40–100 fills in 30 days" bar cannot be assessed from this sample.

All numbers below come from `python3 pods/P3/research/index_sibling_study.py` (reads `data/snaps/*`,
`data/episodes/*`; read-only) unless marked "live", which are Kalshi connector `get_market` /
`get_event_odds` results fetched 2026-12-09 12:10–12:13Z. Those quotes are transcribed in the script's `LIVE`
table, so its `live_check()` re-does the arithmetic.

## 1. Identity: exact (rules text, live)
- KXINX-26DEC09H1600-B7212: "If the end-of-day S&P 500 index value on December 09, 2026 is between 7200-7224.9999,
  then the market resolves to Yes."
- KXINXU-26DEC09H1600-T7199.9999: "… is above 7199.9999 …"; T7224.9999: "… is above 7224.9999 …".
- KXNASDAQ100-26DEC09H1600-B26450: "If the end-of-day Nasdaq 100 index value on December 09, 2026 is between 26400
  and 26499.9900 …"; KXNASDAQ100U-…-T26399.99 / T26499.99: "… is above 26399.99 / 26499.99 …".
- Every one of these markets has the same `rules_secondary`: "The market will close on December 09, 2026. The market will expire at the
  sooner of the first release of the data, or one week after December 09, 2026. Pursuant to the Kalshi Rulebook,
  the Exchange has modified the Source Agency and Underlying for indices markets." close_time 2026-12-09T21:00:00Z
  and expected_expiration 2026-12-10T00:00:00Z on all of them.
- Settlement source per event (get_event_odds): KXINX and KXINXU both name "S&P Dow Jones Indices - S&P 500". KXNASDAQ100 and
  KXNASDAQ100U both name "For example, Google Finance" (NDX). Bracket events are MECNET (mutually exclusive), and threshold
  events are DIRECNET.
- Boundaries: the bracket is inclusive [7200, 7224.9999] and the thresholds are strictly "above 7199.9999" and "above 7224.9999". With a
  2-decimal index value, 1{7200 ≤ S ≤ 7224.9999} = 1{S > 7199.9999} − 1{S > 7224.9999} with no gap or overlap. Nasdaq
  is the same ([26400, 26499.99] vs > 26399.99, > 26499.99). The strikes line up: S&P thresholds are every 5 pt and brackets
  every 25 pt, and NDX thresholds are every 10 pt and brackets every 100 pt, so both edges of every bracket are threshold strikes. In the
  engine's normalised strikes (snapshot `strike`), bracket floor 7200 / cap 7224.9999 meet threshold floors 7200 / 7225, which P3-04's
  `sibling()` matches within tol = 0.05 × width (1.25 pt S&P, 5 pt NDX).
- No mismatch found. The residual risk is the shared "modified Source Agency" note, which applies to both legs equally.
- Listing: KXINX now has daily events (KXINX-26DEC09H1600, and KXINX-26DEC10H1600 exists with 0 open markets at
  12:11Z). The Friday KXINX-26DEC11H1600 had no KXINXU twin (KXINXU-26DEC11H1600 → HTTP 404 at 12:11Z).

## 2. Coverage over all snapshots (31 snaps: 12-02 00:09–04:45Z and 12-09 01:36–11:48Z; 0 inside 09:30–16:00 ET)
- Bracket events seen: 6. Events with a same-close threshold event in the same snapshot: 2 (KXINX-26DEC09H1600,
  KXNASDAQ100-26DEC09H1600). The 12-04 and 12-11 Friday events had none.
- KXINX: 307 bracket observations (32 markets). In 75 of them a same-close ladder was present. The lower rung was present in 38,
  the upper in 28, and both two-sided in **17** (only 2 distinct brackets). KXNASDAQ100: 60 observations, ladder present
  in 46, and **0** with either bounding rung present.
- **Snapshot bias:** the engine stores only markets with vol24 > 0 or held/watched (`engine/runner.py`, compact
  filter). So untraded rungs are missing from snaps even when quoted. The live universe (P3's priority series) would see
  them, which is why the live check below matters.
- P3-04's sibling filter (both rungs spread ≤ 3c and all four touch sizes ≥ 50) passed in **0/17** (also 0 at
  ≤ 5c, 10c or 20c, because the median minimum touch size is 7). With no size floor, 11/17 pass at ≤ 10c and 17/17 at ≤ 20c.

## 3. Anchor quality
- Snapshot rung spreads at bracket edges (n = 34): p10 5c, p50 10c, p90 14c. Fair band width
  [ask(T_lo) − bid(T_hi)] − [bid(T_lo) − ask(T_hi)] (n = 17): p10 15c, **p50 17c**, p90 26c. 16/17 are ≥ 15c.
- The bracket's own spread on those same 17: p10 1c, p50 4c, p90 8c. The book was tighter than the band 17/17.
- Live (12:11Z, 07:11 ET):

  | bracket | book | rungs (T_lo; T_hi) | sibling mid | band | width |
  |---|---|---|---|---|---|
  | KXINX B7187 | 0.09/0.10 | 0.65/0.76; 0.54/0.63 | 0.120 | 0.02..0.22 | 0.20 |
  | KXINX B7212 | 0.11/0.14 | 0.54/0.63; 0.41/0.49 | 0.135 | 0.05..0.22 | 0.17 |
  | KXINX B7237 | 0.11/0.15 | 0.41/0.49; 0.28/0.40 | 0.110 | 0.01..0.21 | 0.20 |
  | KXNASDAQ100 B26350 | 0.06/0.10 | 0.52/0.72; 0.43/0.62 | 0.095 | −0.10..0.29 | 0.39 |
  | KXNASDAQ100 B26450 | 0.06/0.13 | 0.43/0.62; 0.34/0.54 | 0.085 | −0.11..0.28 | 0.39 |

## 4. Mispricing (bracket book vs sibling value, KXINX only; NDX had no pairs)
- Bracket mid − sibling mid: at 6–12 h to close (n = 9) p50 −0.5c (p10 −3c, p90 +1.5c), and at 12–24 h (n = 8) p50 −3c
  (p10 −4c, p90 −1.5c). The bid was above the band top 0 times, the ask below the band bottom 0 times, and |mid − fair| ≥ 5c 0 times.
- 3-leg locks with gross > 0 before fees: 0/17. With a taker fee of ~0.07·P(1−P) on three legs (≈ 4c per lock at these
  prices), none would clear.
- No observations closer than 6 h to close (all data is overnight), so the τ breakdown asked for stops there.

## 5. Flow (LESSONS P2-02 rule: prints while in the universe, and those reaching the quote)
- 14.8 h of consecutive-snapshot windows (gap ≤ 40 min). 14 windows had bracket volume, 1,539.5 contracts in total. Most were
  tails with no sibling pair (e.g. NDX B25050 at 0.01–0.02: 421 + 413 contracts).
- Windows in a sibling universe (both rungs two-sided, 10 min–48 h to close): **2 windows, 75.7 contracts** (B7212
  +74.71 at 06:42Z, last 0.09 vs fair 0.130; B7312 +1 at 09:16Z, last 0.05 vs fair 0.070). Passing P3-04's
  filter: **0**.
- Both windows' last print was ≥ 1c from fair, but the taker side is unknown in snaps, so this is only an upper bound. The episodes
  hold 1 side-known index-bracket print (KXINX-26DEC11H1600-B7087, 'no' at 0.02 x2.5) and it had no sibling pair: 0
  side-known prints reached a fair ± 1c quote.
- The script's extrapolation (2 windows / 14.8 h → ~97 windows per 30 days) rests on 2 events, overnight only, without
  side or the engine's 0.5 print fraction. A Poisson 95% interval on 2 events spans ~12–350 per 30 days. **It cannot
  show 40–100 fills.**

## 6. What P3-04's code would do with KXINX/KXINXU and KXNASDAQ100/KXNASDAQ100U in its params
(`strategies/p3_ranges/p3_sibling_maker.py`)
- `collect()`: keys by (und, close). Both pairs share und (SPX / NDX in snaps) and close, so groups form. `spots` is built
  only for FEEDS = {BTC, ETH}, so for SPX/NDX `spots.get(und)` is None and **every** bracket passes the near-spot test
  (≈ 30 per event). Tail markets of type greater/less inside KXINX events are ignored (only `between` brackets are taken).
- `on_tick()`: `spot_of(ctx, "SPX", …)` looks up `FEEDS.get("SPX", "")` = "", so `ctx.ext.get("")` → None and
  `float(None)` → TypeError, which returns None. The `near_widths` filter is skipped, with no error.
- `sibling()` matches both edges (see §1). **`good()` then rejects every pair**: sib_max_spread 0.03 and sib_min_size 50
  fail on 17/17 snapshot pairs and 5/5 live pairs. So no candidate, no lock, no quote, no watch. The bot would sit idle
  on the index lane with no log line.
- If sib_max_spread were raised (~0.20) and sib_min_size dropped: up to `max_brackets` 4 per und-close (highest sibling
  fair first) would get a YES bid floor(fair − 1c) and a NO bid floor(1 − fair − 1c), each only if at or inside the
  bracket's touch. Example: live B7212 gives YES bid 0.12 inside 0.11/0.14. The NO bid 0.85 < NO bid 0.86 is skipped. The
  fair's error (±8.5c half-band) is larger than the 1c edge and the 0.6c min_edge. `fade_move` 3c would also fire
  whenever one 10c-wide rung re-quotes. There is no cash-hours guard, and `min_minutes` 10 lets it rest into the 16:00 ET
  close, the exposure the P3-01 lesson warns about (~210 s per quote on a continuously moving index).
- The minimal change to make it trade would be params only (add the four series, a per-series sib_max_spread, a lower
  sib_min_size), plus an RTH and close-time guard for SPX/NDX. **Not recommended:** with this anchor the quote would
  be noise around a book that is already tighter.

## 7. Overlaps
- **P3-06 `p3_tail_maker`** (series KXBTC, KXETH, **KXINX, KXNASDAQ100**, min_hours 4, max_days 7) already quotes NO
  on these same bracket markets when the YES ask is 3–12c. Near-money index brackets trade at 9–15c (live table), so a
  sibling maker would quote the same markets as our own P3-06, on the same subject U:SPX@<close> / U:NDX@<close>.
- **P3-02 `p3_fav_maker`** (KXINXU, KXNASDAQ100U at 75–87c, min_hours 3): a different market type but the same subject,
  so it shares P3's per-subject cap.
- **P2 `p2_index_tail_no`** (KXINXU/KXNASDAQ100U favourite side 88–97c, cash hours only): another pod, same subject keys,
  so it shares the fund-wide 3%-of-AUM subject cap. It derives its index level from rungs ≤ its anchor_spread. The
  rung spreads above suggest that anchor is also thin overnight.

## Fees
- The snapshot `fee` field is ['k', 1.0, 0] on all 348 KXINX, 2,123 KXINXU, 107 KXNASDAQ100 and 2,110 KXNASDAQ100U
  observations (multiplier 1, no maker fee). This agrees with research/notes/data-sources-P3-P4.md: none of the four
  series is in the 2026-07-07 maker-fee list (KXINXY and KXNASDAQ100Y are). Maker fee 0, taker ceil(0.07·C·P·(1−P)).

## What would change the verdict (re-run `index_sibling_study.py` once the data branch has cash-hours snaps)
- During 09:30–16:00 ET, median band width spread(T_lo) + spread(T_hi) ≤ 6c at near-money brackets, and lower than
  the bracket's own spread in at least half of observations (otherwise the anchor adds nothing), **and**
- at least 1.5 side-known prints per trading day reaching sibling mid ± 1c while in the universe (≈ 40 in 30 days at
  the 0.5 print fraction, scaled to ~21 trading days).
- If both hold, write CRYPTOVOL-005 with an RTH-only, stop-60-min-before-close design and a declared fork/overlap
  rule versus P3-06.
- A side observation, not measured: the near-money bracket books (1–4c, with ~6,000-lot sizes on one side) are tighter than the
  threshold rungs. The reverse identity (T(≥K) = Σ brackets ≥ K) might anchor CRYPTOVOL-004's threshold quotes
  better than an external feed. The tail brackets' one-sided 1–2c quotes would accumulate error. Untested.

## Not verified
- Anything during US cash hours (0 snapshots); index-bracket flow on any day other than 12-09 overnight.
- Taker side for the 2 in-universe windows. Whether KXINX daily brackets list every trading day (only 12-09 and
  12-10 events seen) and whether Friday KXINXU events appear later in the week.
- The meaning of "modified Source Agency and Underlying" (the rulebook text was not opened this session).
