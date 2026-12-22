---
id: CRACK-204
title: Index-anchored crack - trade the product/WTI perp mid against the reference-index crack (no fitted mean) - REJECTED on the 24 h tape; only a zero-risk reopen-window measurement stays open
family: crack
desk: P2
mandate: P2
author: "researcher subagent (Head of Research bandit pick: crack)"
status: rejected
claimed_by: null
created: 2026-12-21
---

## Hypothesis
CRACK-202/203 fit a mean to the crack's own history (96-bar warm-up, OU t-test). The perp quotes carry an independent, externally anchored value of the same crack: the reference index of each leg (`ref` in the tape and bars; funding pulls the perp mid to it). If crack(mid) = 42 x product mid - WTI mid drifts off crack(ref) = 42 x product ref - WTI ref, fade it back to crack(ref): no warm-up, no OLS, no weekend-bar contamination, and funding is a tailwind. Cross-instrument relative value, perp mid vs index, on the crack. **Result: rejected. The deviation is about one tenth of the round-trip cost and does not revert on the tape (section "Test").**

## Mechanism (why the edge would exist, and who is on the other side)
Counterparty would be impatient takers who pay the spread in thin product books (RBOB top-of-book ask was 0.01 contract on the 12-21 snapshot, diesel bid 0.88). They push the mid off the index; arbitrage and funding close it. The mechanism is real but its size is the problem: with funding anchoring, the basis is tiny (a few bps), and a taker pays 24 bps of fees per leg to harvest it. Nobody is "paying" more than the basis, and the basis is smaller than the fee.

## Markets and data
- Perps (verified present in `data/meta/perp_tape.json`, `perp_bars.json`, `data/cache/perp_candles.json`): KXDIESELFUTURE and KXRBOBFUTURE (cs 1, $/gal, x 42 = $/bbl), KXWTIFUTURE (cs 0.01, price/0.01 = $/bbl). Connector read at 2026-12-22T00:11Z (public `get_perps_market`): diesel and RBOB underlying `Commodities.Index.RDIESEL/USD` and `Commodities.Index.RRBOB/USD`, `funding_cap` 0.05, `funding_deadband` 0.0001, `schedule.next_close_ts` 1798137900 (Thu 12-24 20:25Z) for both.
- Tape row = `[ts, bid, ask, last, ref]`, 729 two-minute ticks from Mon 12-21 00:05Z to Tue 12-22 00:04Z (`engine/perptape.py`: only the last 24 h are kept).
- Kalshi ladders: there is NO wholesale product ladder. The only product-leg ladders in `research/notes/commodity-series.json` are AAA retail (KXAAAGASD/W/M, KXDIESELD/W/MON), which is P4's pass-through; the crude ladders (KXWTI, KXWTIW, KXBRENTD) have no product counterpart, so a crack-perp vs ladder cross is not constructible. Said plainly so nobody re-proposes it.
- Clock: would be fast (2 min) because the deviation lives minutes, not hours.

## Test (run; scripts and raw output in research/notes/)
`research/notes/crack_basis_tape_2026_12_22.py` (output `crack_basis_tape_2026_12_22.out.txt`), read-only on the tape, open-book filter as the bots (both legs' spread <= 30 bps of mid), signal at tick i uses only tick i, outcome = change in crack(mid) h ticks later (h x 2 min), cost = 2 fills per leg x 12 bps (paper taker) plus one full quoted spread per leg.

| | diesel crack | RBOB crack |
|---|---|---|
| open joint ticks | 698 | 698 |
| sd of crack(mid) - crack(ref) | **$0.060/bbl** | **$0.054/bbl** |
| p1 / p99 of the deviation | -0.064 / +0.235 | -0.057 / +0.201 |
| round-trip cost, median | **$0.649/bbl** | **$0.527/bbl** |
| lag-1 autocorrelation of the deviation | 0.88 | 0.95 |
| gross P&L if you fade |z|>=2 at h=15 ticks (30 min), $/bbl | -0.144 (n 40) | -0.032 (n 43) |
| same at |z|>=2, h=30 ticks (1 h) | -0.277 (n 25) | -0.054 (n 28) |

Arithmetic: the cost is fee `2 x 0.0012 x (142 + 82)` = $0.54 for diesel/WTI (at 3.374 x 42 = 141.7 and WTI 81.8; RBOB `0.0024 x (104.2 + 81.8)` = $0.45) plus about $0.1 of spread. The deviation has a standard deviation of $0.06, so a 3-sd move is $0.18 against a $0.5-0.65 hurdle: no entry can clear costs except the p99 diesel tail ($0.235), and the faded trades lose gross at every horizon (the crack mid moves toward its own recent direction, not back). Samples overlap (autocorrelation 0.9) so the n are fewer independent episodes than shown; this is ONE trading day, so it neither proves nor excludes a different regime, but the gap between $0.06 and $0.5 is a factor of nine and no plausible regime closes it. Funding is irrelevant at this size: the tape premium of the product perps averages +1.2 bp (diesel, sd 2.9) and -0.2 bp (RBOB, sd 1.5) against a 1 bp deadband, so a held crack pays or earns a fraction of a bp per 8 h interval.

Side corrections to the parent notes: (1) CRACK-202 says the round trip "costs about 64 bps of notional per leg": at tier 0 it is 2 fills x 12 bps = 24 bps per leg plus the quoted spread (3-14 bps on product books), roughly 30-40 bps per leg or $0.5-0.7 per crack barrel (not $1+); (2) the perp broker is taker-only (`engine/broker.py` line 219 rejects post-only perps), so the 2 bps maker tier in config is not reachable.

## Hypotheses tried and dropped before writing this (each from data or a source I opened)
- **Roll step in the crack index (a calendar trade around Dec 31, when Brent Feb, RBOB Jan and ULSD Jan futures expire).** Dropped for WTI/Brent: the source below says Pyth's WTI/Brent energy indices are constant-maturity (a 30-day synthetic interpolating between the two bracketing contracts, "no discrete roll date"). The `1M` in the WTI and Brent underlying names (`WTI1M`, `BRENT1M`, in `data/cache/kalshi_series.json`/`commodity-series.json`) fits that. NOT verified for the RDIESEL/RRBOB product indices (the page does not mention RBOB or diesel; I found no Kalshi or Pyth document for their construction), so a Dec 31 step in the product legs is possible and is a risk for CRACK-202/203, not an edge I can size. On disk the daily (20:00Z label) Brent-WTI spread change is +0.58 on Mon 11-30 and +0.62 on Fri 12-18, the two dates where a Brent or WTI contract month could have rolled (my calendar from memory of the exchange rules, NOT opened), against a daily sd of 0.39 over 19 changes (1.5 and 1.6 sd): not distinguishable from ordinary moves, so the candles neither show nor exclude a roll step.
- **Seasonal gating (RBOB summer-grade switch, distillate winter premium).** Not testable: product candles start 2026-12-10 16:00Z (149 hourly rows), 11 days of one season. Any claim would be fabricated.
- **Product-product spread (diesel - RBOB, both legs open through the crude break, no WTI leg).** Hourly-candle OLS (`research/notes/crack_product_spread_2026_12_22.py`, 133 hourly transitions, weekends dropped): diesel crack b -0.037, t -1.68, half-life 18.3 h, stationary sd $1.88; RBOB crack t -2.33, half-life 8.4 h, sd $0.69; diesel-RBOB t -1.78, half-life 15.7 h, sd $1.52 (cost used there $0.80, deliberately conservative: 5 bps spread per leg). No better than the cracks, same 11-day sample: nothing to add over CRACK-202.

## Expected edge net of fees and spread, and capacity
Negative: expected gross about 0 or below, cost $0.5-0.65/bbl per crack round trip. Capacity is irrelevant.

## What stays open (a measurement, claims NO edge)
The one place the deviation is not tiny is the CME maintenance hour (about 22:00-23:00Z Mon-Thu), when the crude perps and all four reference indices are frozen (tape ref constant to 4 dp from 22:00 to 22:59Z) while the product perps keep trading. On Mon 12-21 diesel mid fell to -44 bp (bid) / -39 bp (ask) vs the frozen ref at 22:59:26Z, spread 4.7 bp, then recovered to ref by 23:07:26Z (break-hour premium sd 10.0 bp vs 2.0 bp the rest of the day; RBOB 3.4 vs 1.2 bp; RBOB did not repeat it). A taker buying the 22:59:26 ask (3.3626) and selling the 23:07:26 bid (3.3720) would have made +28 bp gross, **+4 bp after 24 bp of fees, chosen in hindsight on one night** (n = 1, one product of two): not an edge, not evidence. Because the tape keeps only 24 h, the slice is saved at `research/notes/reopen-slices/2026-12-21.json` (rows 22:45-23:20Z of the four perps). Proposed zero-risk measurement for the Head of Research's daily shift (no bot, no engine change): save that slice each weekday, then after **n = 15 Mon-Thu nights (about 2027-01-15, holidays excluded)** compute, for each product, whether entering at the first tick with ask <= ref x (1 - 25 bp) and exiting at the first tick at or after +10 min on the bid beats 24 bp of fees plus the crossed spread. Pre-declared: if mean net <= 0 or fewer than 5 of 15 nights even produce a qualifying tick, stop; if mean net > 0 with a bootstrap lower bound above 0, write a separate idea with a bot, not before. Until then the break window is a data-hygiene note: the bots already drop these bars (open-book filter), correctly.

## Kill condition (pre-declared)
Already fired by the test above for the trade hypothesis (deviation sd $0.06 against a $0.53-0.65 hurdle; fade P&L negative at 5/15/30-tick horizons at |z|>=2). For the open measurement: stop at 2027-01-15 or n = 15 nights, whichever comes first, on the rule in the previous section.

## Risks and failure modes
- One day of tape (24 h, 698 open ticks) and about 6 independent episodes at most: the rejection rests on the 9x gap between deviation size and cost, not on the sign of the fade, which is noisy.
- Repeats LESSONS "a booked edge several times the usual is a stale input": the ref is itself an index with its own update times (frozen 22:00-22:59Z), so a "deviation" near the break is a stale ref, not a mispricing; and "if your fair is a function of the price you pay, edge at fill is a constant": here the fair is independent of the fill (the index), which is the right design, and it still fails on cost.
- The product index roll question (Dec 31) is open and could step the crack by the Jan/Feb product spread; it is a risk to CRACK-202/203 (a fake z at the roll) and should be checked by the first desk trader to see the Dec 31 print: compare the 12-30 and 01-02 crack levels with the 30-min bars. Not measured.
- Engineering finding (not changed; not mine to change): `engine/perps.py` docstring says estimated funding is "never in the holder's favour", but `funding_rate()` returns the signed premium clamped to the cap and `apply_funding()` credits a holder when the sign is against them. No account has received a credit yet (the three accounts with funding on 12-22 all paid), so the effect is unobserved. On 12-21 the WTI perp mid sat 14-23 bp BELOW its ref from about 20:00Z to 22:00Z (hourly mean premium -14.7 bp at 20Z, -22.7 bp at 21Z, +0.8 bp at 19Z) and the 16:00 ET funding instant is 21:00Z, so a long WTI perp would have been credited about 14-16 bp on that instant under the paper rule. Exploiting that would be trading a broker artefact, not an edge, and I do not propose it; the real venue computes funding from a time-averaged premium index (the one Kalshi perp filing I opened, GERMANYPERP, averages a per-second premium index into one rate per weekday with a 0.002% deadband), so an instantaneous mid-minus-ref snapshot overstates it. Head of Engineering to decide.

## Sources (each opened by the author; the reviewer opens them again)
- [Pyth Network launches six constant-maturity futures indices for energy commodities (Solana Compass)](https://solanacompass.com/news/pyth-network-launches-six-constant-maturity-futures-indices-for-energy-commodities) — the WTI/Brent/HH/TTF indices hold time to expiry fixed at 30 days by interpolating between the two bracketing contracts, "no discrete roll date"; the page does not mention RBOB or diesel (so the product indices' roll is unverified).
- [KalshiEX LLC, CFTC product certification of 2026-11-30 (GERMANYPERP)](https://www.cftc.gov/filings/ptc/ptc11302660053.pdf) — Kalshi perps fund once per weekday at 4:00 PM ET from an equal-weighted average of a per-second premium index on a $1,000 impact notional, 0.002% deadband, +-2% clamp. A different product from the energy perps (the filing text I read did not cover them), used only to show funding is a time-averaged premium, not a snapshot.
- Kalshi connector, public `get_perps_market` for KXDIESELFUTURE and KXRBOBFUTURE, fetched 2026-12-22T00:11Z — underlying tickers RDIESEL/RRBOB, funding_cap 0.05, funding_deadband 0.0001, next_close_ts 1798137900 (Thu 2026-12-24 20:25Z), and the top-of-book sizes quoted above.
- Repo files read (not web): `engine/perps.py` (fees, funding_rate, apply_funding), `engine/perptape.py` (tape columns and 24 h retention), `engine/broker.py` line 219 (perps taker-only), `docs/PERPS_SPEC.md` (funding schedule), `research/notes/p2-seated-replay-2026-12-21.md`, `LESSONS.md`.

## Review (source check, 2026-12-22, Head of Research)
VERIFIED. I opened the Solana Compass page (WebFetch): constant 30-day maturity, interpolated between bracketing contracts, no discrete roll, and it covers WTI, Brent, HH, HH LD1, London WTI and TTF only, so RBOB/diesel roll behaviour remains unverified (as the idea states). I opened the CFTC GERMANYPERP filing (WebFetch, first 100,000 of 109,529 characters): funding is the equal-weighted average of a per-second premium index on a $1,000 impact notional, 0.002% deadband, +-2% clamp, set at 4:00 PM ET each weekday; a different product from the energy perps, used only as the author says. REJECTED stands: deviation about one tenth of the round-trip cost. The reopen-hour measurement (n = 1 night) is a data-collection note only. The funding-sign and cost-correction findings are routed to Engineering as unverified readings (see research-daily note).
