# P8 post-only family on the two-minute books (fine replay), 2026-12-29 bell C (Quant P8)

Measurement, not a bot, no edge claimed. First time the older post-only P8 files (the P8-01..04 perp ladder makers and the fast-clock clones) are replayed with `--prints volume` and `--prints strict`; Engineering only ran P8-05, m2 and m3. Raw lines: `p8-maker-family-fine-replay-2026-12-29.out.txt`.

| file | perp lag | pnl (both print modes agree) | fills | close days with a bet | verdict |
|---|---|---|---|---|---|
| p8_fastclock_flat_maker (P8-05) and _m1 | 0 | +3.07 | 7 | 1 | positive on 1 day, not evidence |
| p8_perp_ladder_maker | 0 / 1 | +50.02 / +56.82 | 20 / 24 | 1 | 1 day; best close time is 158% of the profit |
| p8_perp_ladder_maker_m1 | 1 | -34.56 | 13 | 1 | LOSES |
| p8_perp_ladder_maker_m2 | 1 | 0.00 | 0 | 0 | nothing shown |
| p8_perp_ladder_maker_m3 | 1 | +193.46 | 8 | 1 | 1 day, 2 close times, best is 91% of the profit |
| p8_perp_ladder_maker_m6 | 0 | -57.03 | 5 | 1 | LOSES |

Reading. Volume and strict give the same P&L on every file, so the maker fills here are trade-throughs and the fill rule is not what is being read. The three positive perp-ladder files each rest on ONE close day and 2 close times, mostly taker fills against 10-18% of the displayed size, and the winners are one or two events; the same family lost -33.5 (m1) and -57.0 (m6) on that day. That is the pattern LESSONS names (nested rungs, one bet): no credit until one has lost. The 15 sibling files live earlier showed no edge either (MAKER-801..819). I do not recommend seating any of them; m3's +193 needs 20 close days. The perp clock matters: p8_perp_ladder_maker is +50.0 with the plain perps and +56.8 lagged, so the lag did not remove it, but n is 1.

Reruns of the desk's two adverse-selection measurements on the grown sample (subagents, I read both reports and the output hashes they quote; byte-identical on two runs): `p8-ladder-printmarkout-2026-12-29-rerun.*` and `p8-quote-state-flicker-2026-12-29-rerun.*`. Brent, gold, natgas, silver and WTI are still the single 12-28 close (12-29 22:00Z closes not recorded yet), so their numbers did not move (Brent -2.20c, gold -0.62, natgas -3.54, silver -0.20 at 10 min). The only changes: AAAGASD 10-min net -5.79c to -0.58c (3 close days, t -0.73) and DIESELD +1.68c to +2.17c (3 close days, t +1.77, 54% of its steps ambiguous and dropped): both NOT TOLD APART FROM ZERO. Flicker: last-hour mid move after a bid fill -7.06c to -6.73c, next-frame cross of a median bid 7.3% to 6.8%; the old "weak reversion at 1-3 h" now flips sign for two of four directions event-weighted (+0.51 to -0.36 bid_up), still noise on 3 close days.

Next: rerun all three at 5 and 10 close days (Brent/gold/natgas/silver get their second close tonight at 22:00Z); MAKER-820 pre-registered command at 5 Brent closes (~01-01); PM seat call on m3/MAKER-821 and retire of P8-06 stays open.
