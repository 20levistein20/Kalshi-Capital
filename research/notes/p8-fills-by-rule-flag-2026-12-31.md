# P8 fills by pre-declared rule flag (ledger side), 2026-12-31

Descriptive only: no new bot, no edge claim, thresholds fixed in advance and not tuned. Script `research/notes/code/p8_fills_by_rule_flag.py` (run `python3 -I research/notes/code/p8_fills_by_rule_flag.py`, 17 s, no replay), output `research/notes/p8-fills-by-rule-flag-2026-12-31.out.txt` (re-run once: byte-identical, same md5). Answers the desk book's requests (6)-(8) on the ledger only (not the quote census, and no `--mode fine` replay was run).

**33 fills is not evidence.** They are 168 lots, 10 gate groups (event x close day; the same count the reconciler gives, 9 for P8-05) and 4 close days (12-28, 12-29, 12-30, 12-31), and 20 or more independent close days is the bar. No t-statistic is computed across fills.

## What was counted
Every buy row of P8-05 (29 fills, 149 lots) and P8-07 (4 fills, 19 lots) in `data/fills/*.jsonl`. Book = the latest recorded frame (`panel.frames(DATA, fine=True)`, no hold-out) at or before `posted_ts` that holds the rung; siblings from the same frame. Rules: **R1** spread > 10c; **R2** |rung mid - LOO fair| > spread/4; **R3** first seen < 60 min before posting; **R4** booked `fair` flatters the bought token by > 5c against the LOO fair. LOO fair = YES mid of the nearest rung below and above (two-sided, spread <= 6 ticks) interpolated in strike. P&L = reconciler's average-cost formula (labelled copy, all 27 tokens match the imported reconciler to the cent), after fees, allocated to fills by lots; open legs are not in it.

## Headline (both bots; per-bot tables are in the .out.txt)
| rule | fills | lots | gate groups | close days | realised $ (settled/sold fills) | open fills | n/c fills | booked edge c/lot | ladder-implied edge c/lot (computable fills) |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| R1 spread > 10c | 1 | 1 | 1 | 1 | 0.00 (none settled) | 1 (1 lot) | 1 | 17.00 | n/c |
| R2 \|mid-LOO\| > spread/4 | 8 | 42 | 5 | 2 | -0.33 | 0 | 2 | 1.07 | 1.82 |
| R3 first seen < 60 min | 1 | 6 | 1 | 1 | +0.45 | 0 | 1 | 1.00 | -1.75 |
| R4 booked fair flatters > 5c | 0 | 0 | 0 | 0 | 0.00 | 0 | 2 | - | - |
| any of R1-R4 | 10 | 49 | 7 | 3 | +0.12 | 1 | 1 | 1.39 (1.06 on computable) | 1.37 |
| none true | 23 | 119 | 8 | 3 | +19.11 | 0 | 1 | 1.00 | 1.16 |
| all | 33 | 168 | 10 | 4 | +19.23 (32 fills closed) | 1 | 2 | 1.11 (1.02 on computable) | 1.22 |

By bot: P8-05 any-rule 6 fills / 30 lots / 5 groups / +0.31 (R2 5 fills, R3 1 fill); P8-07 any-rule 4 of 4 fills / 19 lots / 3 groups / -0.19 settled + 1 open lot (R1 1, R2 3). n/c = rule not evaluable (not flagged): fill 33 for R2 and R4 (LOO not computable), fill 28 for all four (rung absent from every frame within 45 min of the posting: the scan omitted it from 16,108 s of frames; first recorded 12-29 16:07Z; the 45-minute lag limit is a data-quality limit I set before evaluating, since full frames are 30 min apart).

## Reading it, with the limits
- **The 12-31 T86 NO (fill 33) is the only R1 fill**, the only fill with a spread over 5c (35c, 55/90; the next widest in 33 fills is 5c), and its booked edge 17c is 8.5 times the next largest (2c). R4 and R2 are n/c at the frame because its neighbours did not qualify (T85.5 12 ticks wide, T86.5 and T85 one-sided, T87 no book; only T89 qualifies, above). Post-hoc diagnostic, NOT a rule input: the first later frame with a computable LOO is 1,496 s after the posting, LOO 97.0c YES, so the booked NO fair (27c) was 24c above the ladder's NO fair (3c). It does not appear as R3: the rung was first in the frames 1,393 min (23.2 h) before the posting, and the venue's own `open` on the row is 23.8 h before. So the "fresh listing" reading in the desk log is not supported by first-seen; `new: 1` is set on 13 of the 33 frame rows (including this rung 23 h after its `open`), so it is not a listing age here (what sets it was not checked). Fill 33 is still open (settles 22:00Z), P&L not realised.
- **Answer to request (8):** 1 of P8-07's 19 lots (5%) was taken on a rung over 10c; the other 32 fills had spreads of 1-5c, so the rule R1 never fired on P8-05 (0 of 28 evaluable).
- **R2 is a noisy rule at these spreads**: threshold spread/4 is 0.5-1.25c, under one tick below a 4c spread; the 8 flagged fills have |mid-LOO| 1.3-2.8c on spreads of 2-5c (P8-07: 3 of 4 fills flagged). I did not tune it. It flags 25% of the lots and the flagged and unflagged fills do not differ in booked edge (1.07 vs 1.00c). Its -0.33 realised is 8 fills in 2 close days.
- **R3's one flag (fill 27, copper T5.40, 6 lots)** is a rung first in the frames 44 min before posting although the venue's `open` is 2.6 h earlier: first-seen reflects when the scan began carrying the rung, so first-seen is a lower bound on the rung's age. Copper is also outside the P8 universe (below).
- **Booked vs ladder-implied edge:** every P8-05 fill booked exactly 1c (the tick, by construction) against a lot-weighted ladder-implied 1.03c on 28 computable fills; P8-07 booked 2.0c lot-weighted (1.17c without fill 33) against 2.79c on its 3 computable fills. Fill-level implied edges range -2.0c to +3.8c (frame up to 29 min old, rung mids on a half-cent grid), i.e. inside noise for a 1c tick. No sign that the booked edge was larger than the ladder's, except fill 33.
- **Realised P&L** by rule is the same fills in the same few events, so it carries no information: 105% of P8-05's result was two same-day subjects (LESSONS Batch 12), and the table inherits that. The "no rule true" row's +19.11 is that.
- The booked `edge` column and `fair` are what the ledger rows say; fill-level implied edge uses a quote up to 30 min before the posting for rungs more than 3 h from close.

## Checks from the desk book
- **(a) Series vs `config/fund.json` `universe.series_by_pod['P8']`** (KXAAAGASD/M/W, KXBRENTD, KXDIESELD/MON/W, KXGOLDD, KXNATGASD, KXSILVERD, KXWTI): **7 fills / 31 lots, all P8-05, are KXCOPPERD (outside)**, realised +9.30; every other fill is in the universe, none of P8-07's are outside.
- **(b) Reconciler for P8-07:** `python3 research/notes/p8-fill-ledger-reconcile-v5-2026-12-30.py --bot P8-07` exits 0; last line: `ALL CHECKS AGREE (4 account checks)` (P8-05 the same).

## Not checked
Queue position and size at the posting; the engine's order log (none exists); quotes between frames (full frames 30 min apart for rungs over 3 h from close; 27 of 33 fills have a frame lag over 300 s, median 887 s, max 1,743 s; frame `ts` is the tick start and its quotes arrive over the next 30-70 s, so a tiny lag can hold quotes a few seconds later than the posting); the 10 earliest P8-05 fills have no `posted_ts` and use the fill time (marked `*`, book later than the posting); `volume-step` `pv` rows (not used); share of m4's *quotes* (as opposed to fills) the rules would remove: not computed, that needs a replay or census; request (7) beyond the first-seen/`new` counts above; any hold-out data.

## Per-fill table (c = cents; P&L after fees allocated by lots at average cost; * = fill ts used, no posted_ts)
| # | bot | posted UTC | token | qty | px | frame lag s | YES bid/ask | spr c | h to close | rung mid c | LOO c | R1 | R2 | R3 | R4 | booked edge c | ladder edge c | P&L $ |
|--:|---|---|---|--:|--:|--:|---|--:|--:|--:|--:|:-:|:-:|:-:|:-:|--:|--:|--:|
| 1 | P8-05 | 12-26 00:46* | BRENTD-26DEC2817-T88.50:Y | 2 | 0.45 | 1368 | 44/47 | 3 | 69.2 | 45.5 | 46.8 | 0 | 1 | 0 | 0 | 1.0 | 1.7 | -0.90 |
| 2 | P8-05 | 12-26 00:54* | WTI-26DEC2818-T81.49:N | 10 | 0.58 | 0 | 39/43 | 4 | 70.6 | 41.0 | 40.8 | 0 | 0 | 0 | 0 | 1.0 | 1.3 | 4.20 |
| 3 | P8-05 | 12-26 01:56* | WTI-26DEC2818-T80.99:N | 9 | 0.48 | 0 | 49/53 | 4 | 69.6 | 51.0 | 50.8 | 0 | 0 | 0 | 0 | 1.0 | 1.2 | 4.68 |
| 4 | P8-05 | 12-26 02:47* | WTI-26DEC2818-T80.49:N | 7 | 0.38 | 1248 | 59/62 | 3 | 68.7 | 60.5 | 60.2 | 0 | 0 | 0 | 0 | 1.0 | 1.7 | 4.29 |
| 5 | P8-05 | 12-26 03:00* | WTI-26DEC2818-T80.49:N | 4 | 0.40 | 200 | 57/61 | 4 | 68.5 | 59.0 | 58.5 | 0 | 0 | 0 | 0 | 1.0 | 1.5 | 2.45 |
| 6 | P8-05 | 12-26 03:02* | WTI-26DEC2818-T80.49:Y | 7 | 0.58 | 320 | 57/61 | 4 | 68.5 | 59.0 | 58.5 | 0 | 0 | 0 | 0 | 1.0 | 0.5 | -4.06 |
| 7 | P8-05 | 12-26 05:19* | BRENTD-26DEC2817-T88:N | 8 | 0.45 | 1143 | 52/56 | 4 | 64.7 | 54.0 | 53.2 | 0 | 0 | 0 | 0 | 1.0 | 1.8 | -3.56 |
| 8 | P8-05 | 12-26 05:21* | BRENTD-26DEC2817-T88:Y | 5 | 0.53 | 1263 | 52/56 | 4 | 64.6 | 54.0 | 53.2 | 0 | 0 | 0 | 0 | 1.0 | 0.2 | 2.35 |
| 9 | P8-05 | 12-26 05:27* | BRENTD-26DEC2817-T88:N | 2 | 0.45 | 1623 | 52/56 | 4 | 64.5 | 54.0 | 53.2 | 0 | 0 | 0 | 0 | 1.0 | 1.8 | -0.89 |
| 10 | P8-05 | 12-26 05:29* | BRENTD-26DEC2817-T88:N | 5 | 0.45 | 1743 | 52/56 | 4 | 64.5 | 54.0 | 53.2 | 0 | 0 | 0 | 0 | 1.0 | 1.8 | -2.22 |
| 11 | P8-05 | 12-26 13:30 | COPPERD-26DEC2817-T5.50:N | 5 | 0.38 | 1082 | 58/62 | 4 | 56.5 | 60.0 | 60.0 | 0 | 0 | 0 | 0 | 1.0 | 2.0 | 3.10 |
| 12 | P8-05 | 12-26 18:01 | GOLDD-26DEC2817-T3629:N | 10 | 0.35 | 840 | 62/63 | 1 | 52.0 | 62.5 | 62.7 | 0 | 0 | 0 | 0 | 1.0 | 2.3 | 6.50 |
| 13 | P8-05 | 12-26 18:01 | GOLDD-26DEC2817-T3629:Y | 10 | 0.63 | 840 | 62/63 | 1 | 52.0 | 62.5 | 62.7 | 0 | 0 | 0 | 0 | 1.0 | -0.3 | -6.30 |
| 14 | P8-05 | 12-26 18:07 | COPPERD-26DEC2817-T5.52:N | 1 | 0.52 | 1200 | 44/48 | 4 | 51.9 | 46.0 | 47.7 | 0 | 1 | 0 | 0 | 1.0 | 0.3 | 0.54 |
| 15 | P8-05 | 12-26 19:55 | BRENTD-26DEC2817-T88.50:N | 5 | 0.55 | 240 | 43/46 | 3 | 50.1 | 44.5 | 44.2 | 0 | 0 | 0 | 0 | 1.0 | 0.7 | 2.25 |
| 16 | P8-05 | 12-27 02:11 | BRENTD-26DEC2817-T88:N | 1 | 0.42 | 568 | 56/60 | 4 | 43.8 | 58.0 | 57.0 | 0 | 0 | 0 | 0 | 1.0 | 1.0 | -0.44 |
| 17 | P8-05 | 12-27 03:17 | BRENTD-26DEC2817-T88:N | 4 | 0.43 | 812 | 55/58 | 3 | 42.7 | 56.5 | 56.0 | 0 | 0 | 0 | 0 | 1.0 | 1.0 | -1.78 |
| 18 | P8-05 | 12-27 04:22 | COPPERD-26DEC2817-T5.52:N | 4 | 0.45 | 960 | 52/56 | 4 | 41.6 | 54.0 | 54.5 | 0 | 0 | 0 | 0 | 1.0 | 0.5 | 2.14 |
| 19 | P8-05 | 12-27 08:27 | COPPERD-26DEC2817-T5.54:N | 10 | 0.52 | 1006 | 44/48 | 4 | 37.5 | 46.0 | 46.5 | 0 | 0 | 0 | 0 | 1.0 | 1.5 | 4.80 |
| 20 | P8-05 | 12-27 08:53 | GOLDD-26DEC2817-T3639:N | 10 | 0.43 | 719 | 54/57 | 3 | 37.1 | 55.5 | 57.0 | 0 | 1 | 0 | 0 | 1.0 | -0.0 | 5.70 |
| 21 | P8-05 | 12-27 08:53 | GOLDD-26DEC2817-T3639:Y | 10 | 0.55 | 719 | 54/57 | 3 | 37.1 | 55.5 | 57.0 | 0 | 1 | 0 | 0 | 1.0 | 2.0 | -5.50 |
| 22 | P8-05 | 12-27 18:05 | COPPERD-26DEC2817-T5.58:Y | 4 | 0.42 | 599 | 38/42 | 4 | 27.9 | 40.0 | 40.5 | 0 | 0 | 0 | 0 | 1.0 | -1.5 | -1.68 |
| 23 | P8-05 | 12-28 03:02 | NATGASD-26DEC2817-T2.970:N | 2 | 0.49 | 1298 | 48/52 | 4 | 19.0 | 50.0 | 50.0 | 0 | 0 | 0 | 0 | 1.0 | 1.0 | 1.02 |
| 24 | P8-05 | 12-28 03:57 | NATGASD-26DEC2817-T2.955:N | 1 | 0.49 | 887 | 49/53 | 4 | 18.0 | 51.0 | 50.8 | 0 | 0 | 0 | 0 | 1.0 | 0.2 | 0.51 |
| 25 | P8-05 | 12-29 03:09 | BRENTD-26DEC2917-T89:N | 4 | 0.52 | 1406 | 43/46 | 3 | 18.8 | 44.5 | 44.5 | 0 | 0 | 0 | 0 | 1.0 | 3.5 | 1.92 |
| 26 | P8-05 | 12-29 19:02 | GOLDD-26DEC3017-T3546:N | 1 | 0.48 | 1199 | 53/56 | 3 | 27.0 | 54.5 | 54.0 | 0 | 0 | 0 | 0 | 1.0 | -2.0 | -0.12 |
| 27 | P8-05 | 12-29 19:57 | COPPERD-26DEC3017-T5.40:Y | 6 | 0.63 | 765 | 60/62 | 2 | 26.0 | 61.0 | 61.2 | 0 | 0 | 1 | 0 | 1.0 | -1.8 | 0.45 |
| 28 | P8-05 | 12-29 23:42 | COPPERD-26DEC3017-T5.34:N | 1 | 0.12 | n/c | no frame within 45 min | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | 1.0 | n/c | -0.05 |
| 29 | P8-05 | 12-30 00:22 | BRENTD-26DEC3017-T88.50:N | 1 | 0.81 | 120 | 16/20 | 4 | 21.6 | 18.0 | 16.5 | 0 | 1 | 0 | 0 | 1.0 | 2.5 | 0.02 |
| 30 | P8-07 | 12-30 02:19 | BRENTD-26DEC3017-T86:N | 3 | 0.38 | 1596 | 62/67 | 5 | 19.7 | 64.5 | 62.5 | 0 | 1 | 0 | 0 | 2.0 | -0.5 | 1.86 |
| 31 | P8-07 | 12-30 02:42 | BRENTD-26DEC3017-T87.50:Y | 5 | 0.23 | 1117 | 22/26 | 4 | 19.3 | 24.0 | 26.8 | 0 | 1 | 0 | 0 | 1.0 | 3.8 | -1.15 |
| 32 | P8-07 | 12-30 09:15 | GOLDD-26DEC3017-T3596:Y | 10 | 0.09 | 839 | 9/11 | 2 | 12.7 | 10.0 | 12.2 | 0 | 1 | 0 | 0 | 1.0 | 3.2 | -0.90 |
| 33 | P8-07 | 12-31 09:47 | BRENTD-26DEC3117-T86:N | 1 | 0.10 | 360 | 55/90 | 35 | 12.2 | 72.5 | n/c | 1 | n/c | 0 | n/c | 17.0 | n/c | open |
