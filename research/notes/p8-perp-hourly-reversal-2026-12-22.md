# P8: outright perp hourly reversal / continuation (quant, bell B, 2026-12-22) — NULL, nothing built

**Question.** After a perp's hourly move of |z| >= K (z against the previous 24 valid hourly returns), does the next 1-4 h revert by more than the paper taker cost? No earlier note tests outright perp hourly moves (OVERREACT is ladders; SPREADMR/CRACK/RATIOMR/BASISMR are spreads, ratios and basis).

**Design (pre-registered in the script header before any number was seen).** `research/notes/p8-perp-hourly-reversal-2026-12-22.py`, data `data/cache/perp_candles.json` (hourly, 2026-11-22..12-22, 11 perps). Fade the move, enter at the signal bar's close, exit H hours later; cost 24 bps fees + 2 bps spread allowance = 26 bps round trip. Three cells fixed in advance, no grid: (K=2,H=1) primary, (K=3,H=1), (K=2,H=4). Pass bar: net mean > 0 with a 90% day-cluster bootstrap lower bound > 0, 30+ trades on 10+ days, same sign in both halves. Output: `.out.txt` (seeded, reproducible).

**Result (all 11 perps pooled).**
| cell | trades / days | gross bps | NET bps | 90% CI of NET | half1 / half2 NET |
|---|---|---|---|---|---|
| K=2, H=1 (primary) | 312 / 26 | +6.11 | -19.89 | [-27.9, -11.9] | -23.8 / -16.0 |
| K=3, H=1 | 108 / 24 | +9.59 | -16.41 | [-30.5, -3.8] | -25.6 / -6.1 |
| K=2, H=4 | 304 / 26 | +8.69 | -17.31 | [-33.5, -2.8] | -33.0 / -2.2 |

Reversion exists in sign (lag-1 autocorrelation is negative on 9 of 11 perps, -0.13 HH gas, -0.11 diesel; Brent VR(4) 0.58) but the gross edge is 6-10 bps, a quarter to a third of the 26 bps hurdle. Continuation is worse (gross -6 to -9). Per-perp gross is noisy (HH gas +24, palladium +24, platinum -19, n 25-31 each); no perp is a finding. Pass bar: not met in any cell.

**Verification (both subagents, Sonnet; I checked the numbers against my own output).**
- Independent reimplementation from the written spec only (before reading my script): trade counts, days, gross, NET, win rates and half means identical in all three cells. Bootstrap bounds differ only by RNG choice (numpy vs `random.Random(8)`); with my RNG on its trade list they match exactly. No look-ahead or bug found. Caveat: H=4 trades overlap within a perp, so its interval is probably slightly too narrow (the cell is negative anyway).
- Data-quality audit: 0 zero-volume bars, 14 flat bars, 0 duplicate or off-grid stamps; 8 suspect bars among the signal/prior/exit bars. Seven cleaned variants of the primary cell (stale, thin, gap-adjacent, zero-return bars removed, lookback cleaned) give gross +5.5 to +8.6 and NET -17.4 to -20.5, every interval below zero. One real outlier: Brent 11-24 22:00 closed -1080 bps into the daily break and reopened +1019 bps (cross-gap, not tradeable; adding it gives NET -16.79). Only WTI and Brent have the daily-break gap; the Thursday ~08:00-09:00Z outage hits every perp.
- The auditor's cleaned K=3,H=1 variants (44-76 trades) reach NET -11 and an interval touching +1.6 to +3.4: not pre-registered, tiny n, do not chase.

**Verdict.** Null on price, same shape as the desk's other findings: a real-looking microstructure effect an order of magnitude too small for a 12 bps/fill taker. No bot, no idea file claiming edge. **Re-open conditions** (engine-dependent, not tested here): a perp maker order type (`ops/requests/ENG-perp-maker.md`) would cut the round trip to about 4 bps, but then fill-conditioning matters (a resting quote fills when the price moves through it, and MAKER-808 measured -2 to -5 bps markout on the touch), so the effect would need to be re-measured on fills, not on candle closes. Re-test the taker version on 60+ days of candles (about 2027-01-20); a 30-day sample cannot say the null holds beyond it.
