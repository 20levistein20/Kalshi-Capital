# P5 quant, 2026-12-29 (bell A): AAA extreme rungs two readings before the 12-31 close, and the 12-29 extrema dry-run

Paper only; read-only on `data/`. Scripts re-run from the repo root with `python3 -I`: `p5-aaa-recon-2026-12-29.py` (a blind subagent's reconstruction of AAA daily values from the settled KXAAAGASD / KXDIESELD ladders, 56 December days, every bracket one 0.5c rung wide, monotone on all 129 events since 08-22; the settlement prints sit inside every bracket) and `p5-aaa-endgame-2026-12-29.py` (mine; output `.out.txt`). I re-derived the 12-28 brackets from `panel.outcomes` myself: gasoline (3.330, 3.335], diesel (4.905, 4.910]. Everything else of the subagent's I used I read in its CSV; its autocorrelation figures I did not use (quantisation noise).

## 1. Where the extremes stand
- Gasoline: December max (3.500, 3.505] on 12-03; December min so far (3.330, 3.335] on 12-28; the 12-29 reading, from the KXAAAGASD-26DEC29 ladder at 04:50Z (9 minutes before its close), is 3.3276 (rung 3.330 at 0.05/0.06): a new low, 0.5c under 12-28.
- Diesel: 12-28 (4.905, 4.910]; 12-29 (4.910, 4.915] (rungs 4.910 at 0.97/0.98, 4.915 at 0.03/0.04): the first uptick (+0.5c) in 11 days. Daily history only from 08-22; Jan to Aug 2026 is not in the ledger, so the year's diesel low is not known.
- No MAXM/MINM/MAXY/MINY rung in the latest frame is decided by the reconstructed extremes (lowest gasoline MAXM rung 3.55 vs max 3.505; MINM 3.30 vs min 3.330).

## 2. The two live rungs (quotes at 12-29 04:50Z)
| rung | needs | quote | two-day windows reaching it: all / last 60 d / Dec / last 14 d |
|---|---|---|---|
| KXAAAGASMINM 3.30 YES | a reading under 3.30 on 12-30 or 12-31: -2.76c from 3.3276 | bid 0.02 x 182, ask 0.07 x 17, last 0.08 | 41/127, 31/59, 4/26, 2/13 |
| KXDIESELMINY 4.90 YES | a reading under 4.90: -1.25c from 4.9125 | bid 0.88 x 0.02 (no real bid), ask 0.95 x 26, last 0.96 | 79/127, 59/59, 26/26, 13/13 |

Gasoline: the unconditional history is dominated by the Oct-Nov slide (3c a day); the live regime (last 10 daily changes -2.0, -0.5, 0.0, +1.0, +0.5, -0.5, -0.5, +0.5, -1.0, -1.0 cents) has no two-day fall past -2.5c. The retail margin over the RBOB perp has already compressed from about 1.10 (12-11) to 0.91 (12-28) with RBOB flat at 2.42 to 2.51 since 12-17 (hourly perp candles; only 19 days, so context, not a model). That points under the 15% December frequency; I give the rung 0.03 to 0.15 (filed 0.07). A YES taker needs 0.08 net of the 1c fee: the sign is not told. Diesel: 59 of 59 recent windows reach -1.25c, but the pace is decelerating (-3.5, -0.5, +0.5 over the last three readings) and the ULSD perp is flat at 3.17 to 3.20 with the retail gap at 1.74 (was 2.1 on 12-10); I give 0.85 to 0.97 (filed 0.90). The ask 0.95 costs 0.96 with the fee, so it is not under it. Both rungs are priced where the empirical frequency puts them. Size displayed: 17 and 26 lots, a gross of about $1 each: nothing here moves a ledger. Verdict: **no taker edge; BARRIER-510 killed on filing**. Prediction filed before the outcome: KXAAAGASMINM 3.30 resolves NO, KXDIESELMINY 4.90 resolves YES (one event each, scored after 01-01 05:15Z).
Unchecked: whether a Dec 31 reading after the 12-31 04:59Z trading close counts for MINM (rule text says "through December 31, inclusive"; the close is 11:59 PM ET 12-30), which would add a third unknown reading.

## 3. Pre-registered extrema scorer, `--dry-run` on 12-29 (protocol untouched; run to a scratch folder with the candle cache copied)
- 433 frames, 24 events; the four AAA events closing 12-31 (MAXM, MINM, DIESEL MAXY/MINY) now have their T-48h frame (`ok`, 12 / 11 / 13 / 8 rows); the other 92 horizon slots are still `future`, as they must be.
- Silver, the open question of 12-27: in the rehearsal the silver HIGHM/LOWM T-48 frame (12-27 05:38Z) is `stale_ref` on all 8 rows, but T-24 (12-28 05:46Z), T-6 and T-1 are clean (stale 0), so the venue's frozen silver reference came back between 12-27 and 12-28. If it stays fresh, silver clears at the real T-48h (12-30 04:59Z); check again then.
- Still to do, unedited protocols: 12-31 19:30Z (WTIMAX/MIN) and 01-01 05:00Z `--score`, and 12-31 04:59Z touch race for P5-02 (KXGOLDHIT 3500V3850).
