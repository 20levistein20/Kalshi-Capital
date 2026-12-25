# P2 maker wall: does the 5 bp perp maker make Brent-WTI reversion tradeable? (2026-12-25, quant bell A)

**Verdict: no. Measured null, no bot, nothing seated.** Pre-registration (written before any number): `p2-maker-wall-2026-12-25.prereg.txt`. Script and output: `p2_maker_wall_2026_12_25.py` / `.out.txt`.

## 1. Gross reversion vs the maker wall (Brent-WTI, hourly candles 11-20..12-24, 488 joint bars)
Pre-registered cell k=2, h=8: mine n=22 / 4 day clusters / mean 15.0 bp / SE 6.2 / lower 80% bound 7.1 bp (halves 24.1, 5.9). A blind replicator wrote its own code: n=29 / 6 clusters / 14.6 / bound 8.6 (halves 19.9, 5.9). Rule required bound >= 30 bp, >= 8 clusters: FAIL in both. Differences between the two runs: the replicator flagged 25 spikes (literal "6 x MAD of |ds|"), I flagged 3 (6 x MAD of ds, centred) and a +-2 to 3 bar weekend exclusion; neither choice was tuned after looking, and the verdict does not depend on it. All nine cells are positive (slope of forward change on deviation -0.06 / -0.11 / -0.29 for 4 / 8 / 24 h) but small and decaying: second half below first half in 8 of 9 cells. Cracks: only 230 joint bars, 2 to 6 day clusters, RBOB means rest on 2 clusters, diesel mostly negative: no evidence either way.

## 2. Maker fills (proxies; the ledger records NO public prints)
Subagent on the 2-min tape (4 effective open UTC days, `last` stale in 32 to 48% of rows, so fill rates are indicative): a through-print floor fills 69 to 85% of 30-min windows at offsets of 0 to 5 bp, so fills are not scarce, but mid-to-fill markout is negative in all 12 ticker x offset cells: -1.6 to -11.3 bp at 30 min, -3.8 to -13 bp at 60 min (matches MAKER-808's pooled -3.7 bp). A maker entry gives up 4 to 8 bp to adverse selection against 7 to 15 bp of gross reversion, on a 20 bp round-trip fee wall. Not verified: the real `/margin/trades` shape, the 50% rule, queue position.

## 3. KXWTIVSBRENT / BRENTN6 (decision date 12-28)
Connector 13:10Z: WTI YES 0.04 bid / 0.05 ask, OI 5,879; Brent leg YES 0.94/0.95. The rules TEXT names no Brent source; `settlement_sources` metadata lists ICE (WTI page) and Pyth `Commodities.BRENTN6/USD`. Pyth docs (futures-terminology page, opened by the subagent) list BRENTN6 as "Brent July 2026", expiry May 29, 2026, and the symbology page says expired feeds go `inactive`. Inference only: a stale pointer, so resolution mechanics are uncertain in both directions. Could not open pythdata.app (blocked) or the CFTC filing. This changes nothing: NO at 0.95 still risks about 19x its win on a source surprise. No trade; open for a human to read the CFTC self-certification filing.

## 4. Data hygiene found
Candle file now runs to 12-24 19:00Z (prereg said 12-18). PERPS_SPEC says `stats.perps.trades` is a list, `fetch.py` builds a dict; MAKER-808's body still says 2 bp maker (config says 5). Ask for Engineering: persist energy perp prints every tick so a maker markout can be measured on real prints.
