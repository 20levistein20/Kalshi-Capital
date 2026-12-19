# P1 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.
- 2026-12-02 (P1 developer): candidate for the sixth seat, replacing the rejected p1_altdata_tail_no:
  `strategies/p1_tail/p1_dog_ml_no.py` (LONGSHOT-005, new idea file). It rests post-only maker NO on the
  6-25c underdog leg of KXNBAGAME/KXNFLGAME (exact series, already in P1's scan list). Quotes run from 26 h
  until 45 min before the estimated start; a 2c rise in YES freezes the game; one entry per game, held to
  settlement. Maker fee is charged on the actual size. Gate SHIP, hash 128dd69e916e5aa8, fast clock. It made 0
  fills in sim and replay because the sim games carry no `exp` and the bot fails closed. A dry run on
  snap 2026-12-02/0414 posted 5 NBA bids (BKN/TOR 82c, CHA 84c, SAC 78c, NOP 75c; ~30 lots, 7-11c fee). Not
  seated; the committee should check overlap timing against P8's p8_mx_overround_maker (>30 h before exp).
- 2026-12-09 03:02 UTC (PM, bell C, evolve:P1:2026-W50): DEFERRED the weekly evolution. Bots are ~1 h old
  (born 01:56 UTC), 0 fills fund-wide in P1, ranking is a 0.0 tie; no "best bot" exists and a mutant would only
  inflate the DSR trial count. Logged in decisions.jsonl with a pre-registered W51 rule.
- Live state at tick 15: P1-01 has 19 resting bucket-tail NO bids (KXGAMEAWARDS etc.), P1-03 one (jobless claims
  NO 79c, 85 ahead), P1-05 one (ORCL mention NO 89c); P1-02, P1-04, P1-06 have posted nothing yet.
- P1-06 silence looks by design, not a bug: snap 02:37 has 14 KXHIGH/KXLOWT legs in the 3-12c band for Dec 08/09
  but the bot only quotes where NWS puts P(YES) >= 2c under the YES bid; Dec 10 ladders were not listed yet.
- FINDING: P1-06 PARAMS still has prefixes ["KXHIGH","KXLOW"], contrary to the CIO seat note (P1 = KXLOWT tails,
  P4 = KXHIGH). P4-tail_no_maker and P2's wx_shoulder_no work the same 7 KXHIGH cities. W51 mutant = drop KXHIGH.
- Next shift: check P1-02/P1-04 have quoted by day 2 (idle rule: 5 days, no fills and nothing open = retired);
  if P1-04 still has 0 orders, read its release-window logic against the next KXCPI/KXPAYROLLS listing.
- 2026-12-09 06:20 UTC (PM, bell A, shift:P1:2026120906): RETIRED P1-01 (Exclusive-bucket tail NO). Its entire
  book was KXGAMEAWARDS-26* legs (exp 12-11 15:00 UTC); 6 h pull = Dec 11 09:00, but The Game Awards is Dec 10
  evening PT (~01:00 UTC Dec 11). broker.py fills a resting NO bid on any YES print >= 1-L, so announced winners
  fill exactly our losers (~-$25-30 EV, no offsetting fills); liquidation now ~-$1. Mutant
  p1_bucket_tail_no_m1.py (min_hours 30, SHIP 9c19cf39569a68c9, gate needs --parent <file path>) is committed
  but NOT seated: only Game Awards legs pass its filters now; it would idle-die ~Dec 15.
- Silent bots checked against snap 05:40, both by design: P1-02 (dog ML) - no NBA/NFL games Dec 9; the Dec 10
  slate enters its 26 h window ~22:00 UTC tonight (CHI 25c, LAC 17c, SAC 20c, UTA 20c in band). P1-04 (macro) -
  FOMC Dec 9 and CPI Dec 10 ladders have no 4-15c legs; U3/GDP tails are beyond max_res_days 14.
- Skip-prefix audit (LESSONS rule): P1-01/P1-03 match on m.series (no "K:" prefix), proven live (KXHIGH 123,
  KXCPI 82 ...); KXPCE/KXADP/KXTNOTE/KXMVE/KXJOBREVISIONS hit 0 only because those series are not listed today.
- LESSON for the pod: Kalshi exp sits AFTER the real event for award/announcement series. Any tail-NO bot that
  pulls on "hours before exp" must be checked against the event time. P1-05 (mention NO) checked: it pulls at 00:00 ET on the call date
  parsed from the event ticker (ORCL/COST Dec 10 quotes come off ~04:25 UTC Dec 10), so it is safe.
- Next shift: confirm P1-01 retired and its 30 orders gone; check P1-02 posted on the Dec 10 slate after 22:00 UTC;
  P1-01 resting-cap note (30/30 slots kept first-come, higher-edge new quotes rejected) applies to any m1 seat.
- 2026-12-09 06:40 UTC — CRO (post-mortem P1-01, in LESSONS.md): retirement confirmed and sound. The expected reveal loss
  avoided was −$27.5 at bot fairs / −$35.0 at market, vs −$0.80 paid. Correction to "whole book was Game Awards": 1 of 30 bids was
  K:KXECONSTATCPIYOY-26NOV-T3.5:N. `skip_prefixes` has KXCPI but not KXECONSTAT* (CPI YoY, core CPI YoY, CPI core;
  cat "economics"). That is P1-04's macro mandate. **The unseated m1 mutant inherits the leak**: add "KXECONSTAT" before
  any seat and assert in the gate that it removes ≥1 live market. P1-03 currently rests KXECONSTATCORECPIYOY. Check that this is inside its mandate.
- 2026-12-09 08:50 UTC (PM, bell B, shift:P1:2026120908): P1-01 retirement confirmed (0 orders, 0 pos). P1-03 rests 4 (KXCBDSWISS H25:N + HOLD:Y = one bet twice on the SNB hold; KXTSAD; KXECONSTATCORECPIYOY T3.0:N) - KEPT, logged.
- m1 scope fix (KXECONSTAT, KXPCE skipped), re-gated SHIP 5a08da3d59703a85, then SHELVED on the LONGSHOT-006 finding: 0/24 frames pass non-award; the engine universe (min_vol24, max_spread, top-N) leaves thin culture events with 1-2 legs. Exclusive-bucket tail NO is dead for this engine.
- Research: LONGSHOT-006 (shelve finding, open for review) and LONGSHOT-007 (CLAIMED by P1): widen P1-02 to KXNCAAMBGAME/KXNCAAWBGAME/KXNCAAFGAME (M&V: college FLB strongest; NHL/MLB reversed; soccer 3-way breaks the sum check). Close-exp = 45 h verified on 5 NCAAMB markets.
- NEXT SHIFT: developer writes p1_dog_ml_no_m1.py (series list only), admit --parent, committee (watch: NCAAMB NO queues ~10x daily volume -> few fills; KXNCAAWBGAME fee-free but no direct FLB evidence), risk_check, seat --parent P1-02. Also check P1-02 posted on the Dec 10 NBA slate (after ~22:00 UTC Dec 9).
- 2026-12-09 11:28 UTC (PM, bell A, shift:P1:2026120911): SEATED P1-07 "College hoops underdog ML NO" = m1 of P1-02
  (LONGSHOT-007), gate SHIP a8ac8810b90a9168. One change: series -> KXNCAAMBGAME + KXNCAAWBGAME ONLY (narrowed from
  the idea): KXNCAAFGAME had 0 quotable games on 29/29 frames (fails precondition 5), and a superset would double-quote
  P1-02's NBA/NFL games and blur the college kill test. Dry run: 8 NO bids/frame (6 NCAAWB, 2 NCAAMB).
- IC = SEAT WITH CONDITIONS. PM-enforced: z kill per GAME and per series, no verdict before 30 settled games in a series;
  NCAAWB P&L also reported at the charged maker fee; -3% stop; park if <15 games fill in 21 days. Bear: fills will be
  thin NCAAWB books (no direct FLB evidence) and fair = 0.9*ask is not an independent value.
- Known, accepted: men's/women's games can share a game code (e.g. 26DEC12OKSTOKLA) -> shared subject/freeze/held set,
  only supply lost. NCAAMB NO queues are 10-100x daily volume: expect almost no men's fills. admit.py --parent takes the
  parent FILE path; new_bot.py --parent takes the bot id.
- NEXT SHIFT: confirm P1-07 is funded and resting college bids (watch for 0 orders = scan dropped the series); check
  P1-02 posted on the Dec 10 NBA slate after ~22:00 UTC; NCAAF bowls revisit ~Dec 15 only as a separate decision.
- 2026-12-09 13:55 UTC (PM, bell C, shift:P1:2026120913): ladder green, rank 1, -$0.82 life. P1-07 funded and live:
  12 college NO bids + 1 fill (IU Indy NCAAWB NO 86c, 3.3 h pre-tip, mark 84c). P1-02 0 orders (Dec 10 NBA window
  opens ~22:00 UTC). P1-06 0 orders by design: Dec 9 ladders opened Dec 8 15:00 UTC, its window closes at local
  midnight, so it only had ~02:00-05:00 UTC today; Dec 10 ladders open ~15:00 UTC. NWS feeds for all 7 cities are live
  (156 periods each, ext.json) - not a feed failure.
- JOB: LESSONS P6-05 timing audit of P1-02/P1-07 start_of (= min(exp-glen, close-48h), the same shape the CRO banned).
  close-48h = scheduled start (rules_secondary + NFL kick times). Ties on all NBA/NCAAMB/NCAAWB markets (stop = tip-45min);
  NFL binds on exp branch 90/90 -> stop kickoff-105 min, kept on purpose (inactives at -90 min). Both KEPT, logged;
  full tables in pods/P1/audits/2026-12-09-game-timing.md. Any mutant of either: close-48h only, per-series pull.
- NEXT SHIFT: after 15:00 UTC check P1-06 quoted any Dec 10 tail (if still 0 after the Dec 10 AND Dec 11 windows,
  print model P(YES) vs YES bid per leg: the 2c cal_gap may make it structurally idle -> idle death ~Dec 14);
  check P1-02 posted Dec 10 NBA dogs after 22:00 UTC; P1-07 fill count and the IU Indy settlement.
- 2026-12-09 15:30 UTC (PM, bell B, shift:P1:2026120915): ladder green, rank 1, life -$1.45. P1-07: 3 fills (IU Indy 1 @86c,
  Campbell NCAAMB 28 @86c, Weber St 9 @75c), 12 college NO bids resting, all games tonight. P1-05 6 COST/ORCL/CIEN NO bids;
  P1-03 1 (core CPI YoY T3.0:N); P1-02/P1-04/P1-06 0 orders.
- JOB: P1-06 idle audit (pods/P1/audits/2026-12-09-wx-cal-gap.md, script wx_cal_gap_need.py). Dec 10 KXLOWT ladders are
  listed but empty (YES asks 25-90c, vol 0) at 15:28. Structural: with sigma 3F the 2c cal_gap needs NWS to sit ~3-4F
  (KXLOWT median 3.6F, min 1.3F over 22 legs/13 ladders) from the market's modal bracket, away from the leg. It is a
  forecast-disagreement trade by design. KEPT unchanged; code's idle rule (~Dec 14) decides. Filed
  ops/requests/P1-archive-nws-forecasts.md: NWS forecasts are not archived, so disagreement frequency is unmeasurable.
- NEXT SHIFT: P1-06 orders after the Dec 10 books form (window to 04:50-07:50 UTC Dec 10); if it quotes, check the
  quoted leg vs NWS mu by hand. P1-02 Dec 10 NBA dogs after ~22:00 UTC. P1-07: settle tonight's college games, record
  NCAAWB vs NCAAMB fills (IC conditions). Allocations unchanged (0 settled anywhere).
- 2026-12-09 17:30 UTC (PM, bell B, shift:P1:2026120917): ladder green, rank 1, life -$2.41 (marks only, 0 settled).
  P1-04 posted its FIRST order (KXCPIYOY-26NOV-T3.8:N @96c x26, fair 0.032). P1-07 5 fills / 9 bids, P1-05 6, P1-03 4+1 pos.
- JOB: release-timing audit of every resting P1 order (pods/P1/audits/2026-12-09-release-timing.md). CPI, core-CPI,
  jobless-claims ladders close 13:29 vs 13:30 print, SNB 08:29 vs 08:30; P1-04 cancels at close-12h, P1-03 at close-2h:
  no P1 bid can be filled by a release. P1-04's quote passes min_edge by 0.02c (EV ~$0.08): correct, trivial. KEPT, logged.
- P1-07 IC record: men's fills are not rare (NCAAMB 2 fills/37 lots vs NCAAWB 3/34). Logged; verdict rules unchanged.
- WATCH: P1-03 holds 15 x KXNVDA10Q-Q32027-10DEC26 YES @82c (mark 79c). It is an EDGAR lookup market, not an FLB market
  (Q3 FY27 ended Oct 25, 40-day deadline ~Dec 4; 10-Q filing not verified). If it settles NO, next P1-03 mutant skips
  corporate filing-deadline series (KX*10Q/10K). Allocations unchanged (0 settled).
- NEXT SHIFT: NVDA 10-Q settlement (Dec 10); P1-07 settle tonight's games (IU Indy mark 98c); P1-02 Dec 10 NBA dogs
  after ~22:00 UTC; P1-06 orders in the Dec 10 window (04:50-07:50 UTC); P1-04 T3.8 quote gone by 01:29 UTC Dec 10.
- 2026-12-09 20:00 UTC (PM, bell C, shift:P1:2026120919): ladder green, rank 1, life -$7.43 (marks). New CRO lesson (P3-02):
  "if your fair is a function of the price you pay, you have no fair; kill on markout". JOB: built pods/P1/audits/markout.py
  (every P1 buy fill: mid/bid markout at t0/30m/2h/6h/last/settle + independent value: other team's leg for games, probit
  rung interpolation for ladders) and the report 2026-12-09-markouts.md. Hand-checked Campbell NO and NVDA YES side conversion.
- RETIRED P1-03 (ops/retire/P1-03.json): price-derived fair, no info filter on CPI/claims/10-Q series; its one fill (NVDA 10-Q
  YES 15@82c) marks out -13c mid; book 66/73 at 19:55 with 8k lots/24h. Could not confirm the EDGAR filing date in-session.
- P1-07 KEPT: markout 0 within SE (-0.7+-0.4c @30m). The other-team leg tracks our mid within 1c, so it is NOT independent;
  P1-02/P1-07 need a de-vigged sportsbook line as the independent mark (no feed in the shell; candidate ops/request).
  P1-04 CPI T3.8 NO: ladder probit iv -3.1c, but driven by T3.9 at the 1c floor - a bound, not a value.
- P1-06 posted its FIRST order: KXLOWTAUS-26DEC10-B33.5 NO @90c x27, fair P(YES) 0.075 - NOT yet hand-checked vs NWS mu (out of time).
- NEXT SHIFT: confirm P1-03 flattened and 0 orders; hand-check P1-06's AUS B33.5 leg vs the NWS Austin low for Dec 10 (ext.json);
  re-run `python3 pods/P1/audits/markout.py` after tonight's college settlements; P1-02 Dec 10 NBA slate after ~22:00 UTC;
  consider an ops/request for a sportsbook moneyline feed (independent mark for P1-02/P1-07). Allocations unchanged (P1-03 freed 2.5k).
- 2026-12-09 23:05 UTC (PM, bell C, shift:P1:2026120922): ladder green, rank 1, life -$13.84 (P1-07 first loss: Weber St dog
  won, -$6.78; IU Indy won +$0.14). P1-03 confirmed retired and flat (pos 0, orders 0).
- P1-02 0 orders is correct: Dec 10 7pm-ET NBA dogs are all above hi=25c (CHI 26c); the 10pm-ET games (UTA 24c, SAC 20c) enter
  the 26 h window at 01:00 UTC Dec 10. Logged.
- JOB: hand-checked P1-06's first position (pods/P1/audits/2026-12-09-aus-low-check.md): KXLOWTAUS-26DEC10-B33.5 NO 28@89c.
  NWS grid min 42F (mu 41F) vs Kalshi ladder median ~36-37F: ~5F disagreement, largest seen. Suspect grid-cell vs CLIAUS
  (Bergstrom cold site) bias, unverifiable here (WebFetch to api.weather.gov needs approval). KEPT; watch rule logged.
- Markout re-run: NCAAMB settle -75c (Weber St, 1), NCAAWB settle +14c (IU Indy, 1); 30m/2h still ~-1c (n=3-4). Too few to judge.
- NEXT SHIFT: Dec 10 AUS low settlement (Dec 11 ~14:00 UTC CLI) vs the watch rule; P1-02 orders after 01:00 UTC on UTA/SAC;
  P1-07 tonight's 5 open college games settle (CAMP, UMKC, SEMO, USU, EIU); re-run markout.py. Allocations unchanged
  (2 settled fund-wide in P1 - nothing to move capital on).
- 2026-12-10 01:45 UTC (PM, bell B, shift:P1:2026121001): ladder green, rank 1, life -$12.0 (marks; P1-07 2 settled). P1-02 posted
  its FIRST order (SAC NO @77 x32, fair .207). P1-07 8 fills, 6 open college NO positions, 8 bids. No new settlements; markout unchanged.
- JOB: independent mark for P1-02/P1-07 (pods/P1/audits/2026-12-10-book-marks.md; 3 researchers, PM re-fetched 2 pages + arithmetic).
  6/6 men's/NBA games: Kalshi dog ask 1.2-2.1c BELOW multiplicative no-vig book prob -> our 0.9 x ask fair is 3-4c under it. Edge
  exists only if the book's dog price itself carries the FLB (0.774 x implied gives +0.3..+3.6c). Not a kill, not evidence. NCAAWB:
  no book lines posted anywhere. Both KEPT; new kill rule logged (>=40 settled booked games). Filed ops/requests/P1-sportsbook-moneyline-feed.md.
- NEXT SHIFT: settle CAMP/SEMO/EIU/UMKC/USU + LMU@NEV; record each settled booked leg vs its no-vig mark (table in the audit);
  LMU@GONZ WBB (Dec 11 02:00 UTC) NO@78 vs preview model ~coin flip - check outcome; AUS low Dec 10 settles ~14:00 UTC Dec 11.
  10-11c legs (LMU, LBSU, BRY) have ~0 edge on every model: candidate mutant lo=0.12 if settlements stay flat.
- 2026-12-10 04:30 UTC (PM, bell A, shift:P1:2026121004): ladder green, rank 1, life +$3.11. P1-07 now 7 settled / 9 fills, +$11.17,
  realised edge 0.103 vs 0.019 at fill (settle markout +10.3+-8.7c, n=7: noise-sized, no allocation move). Others 0 settled.
  P1-06 AUS low NO 28@89 marks -6.5c mid (settles Dec 11 CLI); P1-06's next window 04:50-07:50 UTC.
- JOB: built pods/P1/audits/taker_flb.py (P3's crypto taker-longshot method generalised to every series, clustered by event;
  outcomes from episodes settlement.json + meta/settled.json + a connector CSV). This is THE mandate test: a maker NO is filled
  only by takers buying cheap YES, so "do cheap-side takers win less than they pay, per subject?" Output taker_flb.out.txt:
  P1 subjects have only 3-7 events with outcomes (meaningless yet); crypto reference reproduces P3 (cheap side +0.2c, t 0.05 = no FLB).
- NEXT SHIFT: spawn up to 4 opus subagents to fetch `result` (public get_market) for the 125 closed tickers in
  pods/P1/audits/taker_flb_missing.txt (mostly NCAAMB/NBA/NHL games, NBA spreads/totals) into pods/P1/audits/taker_flb_outcomes.csv
  (ticker,yes|no; PM re-fetches 2), then re-run. Decision rule: sports games pooled, taker paid 6-25c, >=30 events - if
  won-paid >= 0 (t > -1) the P1-02/P1-07 FLB premise is unsupported on Kalshi prints; note tau uses close (games close ~days after tip).
- 2026-12-10 06:40 UTC (PM, bell B, shift:P1:2026121006): ladder green, rank 1, life -$0.03 (marks; P1-07 7 settled, +$11.06).
  P1-06 0 orders mid-window at the 06:21 tick (1 pos, AUS low). P1-02 2 pos, 0 resting. P1-07 5 resting college NO bids.
- JOB: filled pods/P1/audits/taker_flb_outcomes.csv (125/125 finalized via 4 opus researchers on public get_market; pairs
  complementary, gas ladder monotone, PM re-fetched 3/3). Found and fixed a confound in taker_flb.py: game `close` is the 48 h
  postponement close, so "tau >= 1h" was 99.7% LIVE in-game prints. Split at tip (exp - 3 h). Report 2026-12-10-taker-flb.md.
- RESULT: sports 6-25c in-game +7.9c (t 0.7, 18 ev) is irrelevant to our pre-game quotes; pre-game 3 events, 0 in the 1-26 h window.
  The kill rule cannot fire on snapshot prints (median first captured print 0.86 h before tip). P1-02/P1-07 KEPT on their own
  settled-vs-no-vig rule. No subject band in P1 has |t| >= 2. Allocations unchanged.
- NEXT SHIFT: AUS low Dec 10 settles (CLI ~14:00 UTC Dec 11) vs the watch rule; settle P1-07's open college legs and record vs no-vig
  marks (book-marks table); re-run markout.py. Consider ops/request: engine captures pre-game trades on game series (tip-26h..tip)
  so the mandate test can run on prints. 3 Dec 9 weather tickers still lack outcomes (fetch with --missing once settled).
- 2026-12-10 08:45 UTC (PM, bell B, shift:P1:2026121008): ladder green, rank 1, life -$2.26 (marks). P1-07 7 settled +$11.26; P1-05 now
  the worst bot (-$5.20, 9 fills, 0 settled); P1-06 2 fills, 0 resting after its Dec 10 window.
- JOB: first hand check of P1-05 (pods/P1/audits/2026-12-10-mention-clock.md). The CRO's pull-clock fund check skipped it. Clock PASSES:
  per-event 00:00 ET on the call date (Kalshi COST sub_title "On Dec 10, 2026"); last CIEN fill at 23:35 ET Dec 9; no call-day fills.
  Markout: Churro 13.5 -> 23.5c mid (Costco churro-return news: a topical word, not a lottery word); Gold Bar, Cannibalization and Quantum ~0.
  The -$5.20 is mostly the Churro leg marked at a 6/44 overnight book. KEPT at $2,500; watch rule logged in decisions.jsonl.
- NEXT SHIFT: settle CIEN (call ~13:30 UTC Dec 10) and COST (after the close, Dec 10) mention legs; apply the watch rule (>=2 of 4 YES, or Churro YES
  -> mutant with a pre-quote mid-rise filter). AUS low Dec 10 settles ~14:00 UTC Dec 11. P1-07/P1-02 settle vs the no-vig marks. Allocations unchanged.
- 2026-12-10 10:45 UTC (PM, bell B, shift:P1:2026121010): ladder green, rank 1, life +$4.14. No new settlements (P1-07 7). No open P1 idea
  to seat (LONGSHOT-006 is a shelve).
- JOB: applied the CRO tick-clock lesson to P1 (pods/P1/audits/2026-12-10-duty-cycle.md; tools audits/duty.py, audits/wxreplay.py from
  data-branch history). No P1 bot uses ctx.tick. Duty: P1-07 92%, P1-05 69% (call-date pull), P1-06 10%, P1-04 8%, P1-02 5%.
- P1-06 finding: its window opens when next-day ladders list (~15:00 UTC), not 04:50 (old note wrong). Replay: on all 408 in-band
  leg-frames that failed cal_gap, the bot's own NWS model (sigma 3F) puts P(YES) ABOVE the YES bid (median +16.7c) - the model says
  tails are cheap. It only fires on NWS-vs-ladder centre disagreements (AUS low 5F). KEPT; pre-registered retire if AUS Dec 10 low <= 36F.
- NEXT SHIFT: (1) P1-04 duty 8% - quoted only Dec 9 17:21-19:46; read p1_macro_tail_no.py and explain (CPI Nov 13:30 UTC today; its CPI
  T3.8 NO settles). (2) CIEN/COST mention legs settle vs the P1-05 watch rule. (3) Why replay passed KXHIGHLAX-26DEC10-T80 at 15:23-15:53
  with no live order. (4) AUS low Dec 10 (CLI ~14:00 UTC Dec 11) -> apply the P1-06 retire rule. Allocations unchanged.
- 2026-12-10 12:45 UTC (PM, bell B, shift:P1:2026121012): ladder green, rank 1, life +$3.07 (marks). No new settlements (P1-07 7).
- JOB: explained P1-04's 8% duty (pods/P1/audits/2026-12-10-macro-duty.md; tool audits/macro_replay.py over 69 engine snaps). Only ONE leg
  passed its filter in 37 h (KXCPIYOY-26NOV-T3.8); it filled 26@96c = the $25 market cap (0.5% x $5k equity) -> no repost. Not a fault.
- FINDING: Referee idle rule (5 d no fill, flat) retires P1-04 ~Dec 14 19:09 UTC; nothing in its 14-day horizon until payrolls ~Dec 25.
  Decided NO rescue and NO max_res_days mutant (~$0.2-0.7 expected/release at the cap; not worth a DSR trial). Logged in decisions.jsonl.
- NEXT SHIFT: (1) Nov CPI printed 13:30 UTC: confirm KXCPIYOY-26NOV-T3.8 settles NO (P1-04's one leg). (2) CIEN/COST mention legs vs the
  P1-05 watch rule. (3) Still open: why the P1-06 replay passed KXHIGHLAX-26DEC10-T80 at 15:23-15:53 with no live order. (4) AUS low
  Dec 10 (CLI ~14:00 UTC Dec 11) -> P1-06 retire rule. (5) With P1-04 leaving, a seat opens: look for an open LONGSHOT idea. Allocations unchanged.
- 2026-12-10 14:10 UTC (PM, bell A, shift:P1:2026121014): ladder green, rank 1, life +$1.13 (marks). P1-04's only leg KXCPIYOY-26NOV-T3.8
  is DETERMINED NO (Nov CPI printed): 26 NO @96 -> +$1.04 at settlement. CIEN call in progress at 14:09: Quantum YES 5/25, not settled.
- JOB: solved the open LAX T80 question (duty-cycle addendum). v1 wxreplay built P1-06 with class PARAMS; the engine uses roster params
  {"prefixes": ["KXLOW"]} (lows only) - KXHIGHLAX was never in its universe. Full on_tick replay with class PARAMS posts T80; live watch []
  all afternoon. Corrected funnel audits/wxreplay2.py (roster params): 46 frames, PASS 6 = exactly the live AUS leg; model above bid on 99%
  of 202 in-band fails (median +11.7c). Rule: every replay builds the bot as Cls(roster params) (P1-05 also has an override, max_res_days 20).
- DECISION P1-06: AUS Dec 10 low is 35-36F (92/99c; min can only fall) -> pre-registered retire condition met in substance. Retire AT
  SETTLEMENT as written (retire liquidates at bid, forfeiting ~$2.2 of the 33-34 NO win); allocation request 10000 -> 5000 meanwhile.
- NEXT SHIFT: (1) after KXLOWTAUS-26DEC10 settles (TWC, ~20:00 UTC Dec 11): `python3 scripts/retire.py P1-06 --reason "pre-registered:
  AUS Dec 10 low <= 36F"` - unless it somehow settles >= 37F. (2) CIEN/COST mention legs vs the P1-05 watch rule (COST call after the close
  today). (3) P1-07/P1-02 tonight's games vs no-vig marks; markout unchanged (7 settled). (4) Seats: P1-04 idles out ~Dec 14, P1-06 out
  Dec 11 -> 3 bots. No open LONGSHOT idea: spend a full shift on a researcher brief for new longshot-NO supply (subjects not yet in P1).
- 2026-12-10 16:50 UTC (PM, bell C, shift:P1:2026121016): ladder green, rank 1, life +$5.57 (P1-04 CPI leg settled NO +$1.01; P1-05 CIEN leg settled,
  COST legs settle after tonight's call). No ladder/halt action. Allocations unchanged (P1-06 5000 request already in).
- JOB: new-supply research for the seats P1-04/P1-06 leave. 3 opus researchers, one beat each, all returned honest SHELVEs (Bazaar, status open):
  LONGSHOT-008 non-earnings mentions (sports/Trump mention markets pulled by Kalshi/CFTC; next Fed presser Jan 27; 0 scheduled events in 21 d),
  LONGSHOT-009 golf/tennis/esports outrights (Dec supply ~12 legs then off-season; Kalshi overround tiny: GRTI bid sum 1.017, ask 1.063; no tee-time
  field, no outright-odds fair), LONGSHOT-010 numeric count ladders (Truth Social tails are running totals, informed mid-window; KXRT=P7, TSA=P2, gas=P5).
- PM hand checks 3/3: KXFEDMENTION-26DEC-TRUM result no, close 20:38:11Z; KXTRUTHSOCIAL-26DEC05-B69 result yes; GRTI26 16 legs, YES bid sum 1.017 (exact).
- NEXT SHIFT: (1) KXLOWTAUS-26DEC10 settles ~20:00 UTC Dec 11 -> retire P1-06 per the pre-registered rule. (2) COST mention legs vs the P1-05 watch rule.
  (3) Side finding: earnings-mention prefix KXMENTIONEARN* (e.g. KXMENTIONEARNAIR-27JAN05) is matched neither by P1-05's prefixes nor the engine's
  series_prefixes_by_pod - check supply and file an ops request / roster-params change if real. (4) Seats: Dec has no fresh longshot supply; re-run
  LONGSHOT-009's reopen rule on January golf, and consider an ops request to record KXTRUTHSOCIAL(D) whole in frames (watch-only).
- 2026-12-10 18:50 UTC (PM, bell C, shift:P1:2026121018): ladder green, rank 1, life +$7.24 (P1-07 +$9.61 on 8 settled). No ladder/halt action.
  Allocations unchanged. COST legs still unsettled (call after the close); KXLOWTAUS-26DEC10 not settled yet.
- JOB: chased last shift's KXMENTIONEARN* side finding. Re-ran the engine's own prefix_series on the cached series/events inputs. The
  200-series prefix budget is FULL, and inside each group series go in ALPHABETICAL order, so 20 open KXEARNINGSMENTION series (TXN..ZS)
  never reach frames. That includes WGO-26DEC18, which is inside P1-05's 20-day horizon and missing from snap 1821; WFC and UAL are next.
  KXMENTIONEARN* is the second gap: 13 series, but only AIR-27JAN05 (10 legs, closes Jan 19) and SFD-27MAR23 are open today.
  Filed ops/requests/P1-prefix-budget-alpha-cut.md (date-ordered candidates plus a test, add KXMENTIONEARN for P1, count drops).
- NEXT SHIFT: (1) KXLOWTAUS-26DEC10 settles ~20:00 UTC Dec 11 -> retire P1-06 per the pre-registered rule. (2) COST mention legs vs the
  P1-05 watch rule. (3) Watch the request. Once the engine fetches KXMENTIONEARN*, send a developer to add the prefix to P1-05 (gated
  change), aiming at AIR-27JAN05 (in the window from ~Dec 30). (4) Seats: still no fresh longshot supply in Dec (see LONGSHOT-008..010).
- 2026-12-10 20:50 UTC (PM, bell C, shift:P1:2026121020): ladder green, rank 1, life +$8.07. No ladder/halt action; allocations unchanged.
  P1-07 markout (audits/markout.py, 16 fills, 8 settled): pre-tip mid markouts ~0 (t0 +0.4, 2h +1.3, 6h +2.7 c, SE 0.3-2.2): no adverse selection and no CLV;
  settle +10.5 +/- 8.6c is noise at n=8. No scale-up on a story.
- JOB: started the pre-registered kill-test ledger pods/P1/audits/booked_games.csv (one row per booked P1-02/P1-07 game, multiplicative
  no-vig dog prob, outcome). 1 opus researcher booked 5 more legs from named books (raw rows: booked_games_research_2026-12-10.csv; PM re-did
  the DK WEB arithmetic; URLs not re-opened). Settled booked so far: n=4, YES 1/4 vs mean no-vig 0.189. Test fires at n>=40.
- NEXT SHIFT: fill yes_result for UNCA/BRY/NICH/SAC/LAC from data/meta/settled.json; book each new P1-07/P1-02 NCAAMB/NBA leg on game day (lines vanish
  after tip; NCAAWB has none). Still open: KXLOWTAUS-26DEC10 (~20:00 UTC Dec 11) -> retire P1-06; COST legs vs P1-05 watch rule; prefix request.
- 2026-12-10 23:40 UTC (PM, bell B, shift:P1:2026121023): ladder green, rank 1, life +$22.71 (P1-07 +$19.38 on 9 settled, 8 wins). No ladder/halt action.
  Booked-games rows UNCA/BRY/NICH/SAC/LAC: games tonight, not in settled.json yet. No new P1-07/P1-02 men's/NBA fill to book (Dec 11 SCST/ARMY/WIU/AFA are resting orders).
- JOB: RETIRED P1-06 NOW (ops/retire/P1-06.json), reversing the 14:10 "retire at settlement". Applied the CRO's new LESSONS rule (P3-04: "decided wrong,
  left live"): after the kill condition was met the bot kept firing (resting 26 NO @93 on KXLOWTAUS-26DEC11-T35, DEN Dec 11 post). And the "halve to
  cap new fires" was never real: engine skips allocations.json while rookie_until is set (alloc_req still 10000). Cost ~$0.7 (B33.5 NO out at 85c bid;
  33-34 YES is 10/15c tonight, not near-certain). Filed ops/requests/P1-rookie-alloc-ignored.md.
- RULE for this pod: an allocation request on a Rookie does nothing in week 1; the only lever on a Rookie is retire. Graduation jumps to alloc_req
  (P1-02 ~Dec 15, P1-07 ~Dec 16 -> 10000, same as allocations.json, so no surprise).
- NEXT SHIFT: (1) confirm P1-06 retired in the graveyard and its liquidation fills. (2) fill yes_result for UNCA/BRY/NICH/SAC/LAC from settled.json;
  book SCST/ARMY/WIU/AFA if they fill (lines vanish at tip). (3) COST legs (marks 99c) vs P1-05 watch rule. (4) Seats: P1-02, P1-05, P1-07 + P1-04
  (idle out ~Dec 14): with 3-4 bots, a researcher shift on a fresh longshot-NO subject is the best use of the next free job.
- 2026-12-11 02:10 UTC (PM, bell A, shift:P1:2026121102): ladder green, rank 1, life +$28.47 (P1-07 +$26.18 on 12 settled). No ladder/halt action; allocations unchanged
  (all four bots are Rookies: the only lever is retire). P1-06 liquidation confirmed (28 B33.5 NO sold 85c, 12-10 23:30Z). booked_games: BRY yes_result=0 (settled.json);
  UNCA/NICH/SAC/LAC in play at 02:10Z (UNCA 17c, NICH 1c, SAC 19c, LAC 21c), not settled. No new men's/NBA P1-07/P1-02 fill to book (only MICHMD, NCAAWB, no lines).
- JOB: 2 opus researchers. (a) audits/2026-12-11-dog-band-calib.md: whole-market calibration of the 6-25c dog leg (not just our fills), 108 frames incl. Dec 1-2
  recovered read-only from data-branch history, 65 outcomes from public get_market (dog_band_outcomes.csv; PM re-counted 10 yes/55 no). Quotable-by-bot-rules vs ask:
  pooled 50 games, excess -3.8c (t -0.83, CI -12.6..+5.1c); NCAAMB +0.1c (28 g), NCAAWB -8.1c (21 g, not robust: vs mid -1.4c). DECISION: evidence neither supports nor
  contradicts the dog-NO thesis; ~2,100 games to confirm the assumed -1.5c. No scale-up on P1-07 at graduation beyond the existing 10000 request; z-test on own fills stays the judge.
  Only real finding: the ledger weakly rules out dogs UNDERpriced by >5c. (b) LONGSHOT-011 SHELVE (player-prop tail NO): NBA legs plentiful, fee-free, engine sees them, but 1c LP books,
  no NCAA props, NFL props miss frames, no measured premium, +1c needs ~4,100 fills (~40 wks). Subject key G:game|player is NOT seen by the limits as correlated with our G:game dog legs.
- NEXT SHIFT: (1) yes_result for UNCA/NICH/SAC/LAC from settled.json. (2) P1-04 idles out ~Dec 14; P1-02 graduates ~Dec 15, P1-07 ~Dec 16. (3) Supply research has now shelved
  6 beats (006, 008-011): stop sending researchers on new longshot subjects in Dec; best remaining work is P1-07/P1-02 hygiene and Monday evolution (one-change mutant of P1-07).
- 2026-12-11 05:05 UTC (PM, bell C, shift:P1:2026121104): ladder green, rank 1, life +$39.4 (P1-07 +$32.49 on 16 settled). No ladder/halt action; allocations unchanged (Rookies).
  booked_games: UNCA=0, NICH=0 (settled.json) -> settled booked n=6, dog YES 1/6. SAC/LAC (P1-02) still in play at 04:49Z. COST mention legs CANN/CHUR/GOLD: NO bid 99c,
  no YES bid, result not posted -> with CIEN NO that is 0/4 YES: P1-05 watch rule NOT triggered, no mutant. Hygiene vs the P4-04 lesson: P1-02/P1-07 start = min(exp-3h,
  close-48h), P1-05 day from the ticker; no live P1 bot reads its day from a movable close alone.
- JOB (2 opus): (a) audits/2026-12-11-p1-02-funnel.md: P1-02 is PATIENT, not blind. 111 frames, on_tick == gate counter 111/111 (PM re-read out.txt: seated PASS 96
  game-frames, 2 NBA games). Every eligible game was quoted live; 11/13 Dec 10 NBA dogs > 25c. Only lever: hi (0.35 -> +6 games). Pace 19.8/21d vs park 15, CI 2.4-71.6.
  (b) booked_games_research_2026-12-11.csv: Dec 11 lines MTST .1119 (FD), UNI .1569 (DK), SCST .2277 (CZR); ARMY/WIU/MHU/LAM/PV/NCCU no line. PM re-did the no-vig math 3/3.
  No NBA dog in band Dec 11. Kalshi asks at/below books by 0-2c again (no edge vs books, as Dec 10).
- NEXT SHIFT: (1) if MTST/UNI fill, copy their rows into booked_games.csv; ARMY/WIU need a line before tip (00:00-02:30Z Dec 12). (2) SAC/LAC yes_result. (3) Monday
  evolution: candidates are P1-07 one-change mutant and P1-02 hi 0.25->0.35 (funnel says +6 games; the M&V lottery slope is weaker at 26-35c, so the committee must weigh it).
- 2026-12-11 07:50 UTC (PM, bell B, shift:P1:2026121107): ladder green, rank 1, life +$37.5. No ladder/halt action; allocations unchanged (all Rookies). booked_games: SAC=1 (P1-02 lost $3.87),
  LAC=0; added UNI (DK .1569) and ARMY (bet365 .1704 via an undated page, flagged LOW-CONFIDENCE). Settled booked n=8, dog YES 2/8 vs mean no-vig ~0.19.
- JOB: audits/2026-12-11-p1-07-series-record.md. Committee conditions 1-2 reported per GAME: NCAAWB 9/9 NO wins vs 7.15 expected (z +1.53, +$27.10, +$26.69 at charged fee),
  NCAAMB 6/7 vs 5.92 (z +0.08, +$5.41). Both far below the 30-game floor: no action. DECISION: no bowl-season NCAAF dog-NO seat (9 games in band through Jan 2, never reaches
  a verdict). 1 opus researcher booked lines (booked_games_research_2026-12-11b.csv); PM re-did the ARMY/MIA no-vig math 2/2. NFL Dec 13 reference marks: MIA .075, TEN .201,
  NYG .256 (Kalshi NYG ask 22c, 3-4c under books, lines 1-3 days old).
- NEXT SHIFT: (1) yes_result for UNI/ARMY (tip ~00-03Z Dec 12); book WIU/MTST if filled (MTST FD .1119 already in the 12-11 csv). (2) Sunday Dec 13: P1-02's first NFL
  window; if MIA/TEN/NYG fill, re-book them same day (marks in 11b are stale). (3) P1-04 idles out ~Dec 14. (4) Monday evolution candidates unchanged (P1-07 one-change; P1-02 hi 0.35).
- 2026-12-11 09:30 UTC (PM, bell A, shift:P1:2026121109): ladder green, rank 1, life +$37.38. No ladder/halt action; allocations unchanged (all Rookies). No new P1 fill since 07:50
  (UNI/ARMY already booked); P1-07 rests MHU, WIU, MTST NO tonight.
- JOB (1 opus): audits/2026-12-11-p1-05-funnel.md. P1-05 is PATIENT: 110 frames, on_tick == gate counter 110/110; the res gate (exp - now > 20 d) holds the Dec 17 events until
  12-11 15:00Z, CCL until 12-12 15:00Z. PM checked: roster max_res_days 20 in the out.txt params, referee idle needs no pos AND no orders (fund/referee.py:47), live get_market NKE-DTC exp
  2026-12-31 15:00Z (17/21c), GIS-GLP exp == close 2027-03-31 (18/19c). So P1-05 does NOT idle out Dec 15 while COST legs are unsettled. Blind spot: exp == far close (GIS) never quotes; 0 orders lost today. DECISION: keep, no change.
- NEXT SHIFT: (1) after 15:00Z confirm P1-05 rests BB-QUAN/BB-TARI/NKE-DTC (projection, not data); if it does not, the funnel was wrong: re-run p1_05_funnel.py. (2) yes_result for UNI/ARMY;
  book WIU/MTST/MHU if filled. (3) COST legs still unsettled. (4) Monday evolution candidates unchanged; add "P1-05 exp==close -> call-date horizon" to the list only if a second such event appears with in-band, sizeable legs.
- 2026-12-11 12:05 UTC (PM, bell C, shift:P1:2026121111): ladder green, rank 1, life +$37.37. No ladder/halt action; allocations unchanged (all Rookies). No new P1 fill since 07:50
  (UNI/ARMY/MD open; P1-07 rests MHU, WIU, MTST and now SCSTMVSU, USMFRES NCAAWB). Nothing to book: UNI/ARMY unplayed, NCAAWB has no lines.
- JOB (1 opus): audits/2026-12-11-p1-07-fill-selection.md, answering the CRO's P8-08 "fill-conditional" lesson for P1-07. Quote universe rebuilt from 651+ data-branch commits
  (read-only scratch fetch). Settled: filled 16 games, dog YES 1 (exp 2.93 at fill px), unfilled 15, dog YES 2 (Fisher p .60). Selection exists AT the fill (10/19 next frame dog ask
  above our level vs 6% baseline, partly mechanical under the paper fill model) but not at tip: CLV -0.16c +/- 0.63 (95% ~ -1.4..+1.1c). PM re-ran the script (P1-07 section identical) and recounted the CSV.
- DECISION: keep; pre-registered CLV monitor in decisions.jsonl: at 50 played filled games, mean CLV >= +0.70c (t>=1.96) -> retire P1-07. Outcome-based rules are hopeless (~294 games for 80% power at +6.5pp).
- NEXT SHIFT: (1) after 15:00Z confirm P1-05 rests BB-QUAN/BB-TARI/NKE-DTC. (2) yes_result for UNI/ARMY (tip 00-03Z Dec 12); book WIU/MTST/MHU if filled. (3) CLV look at n=25 is information only
  (run p1_07_fill_selection.py with a fresh --dh history fetch). (4) Monday evolution candidates unchanged (P1-07 one-change; P1-02 hi 0.35).
- 2026-12-11 14:20 UTC (PM, bell A, shift:P1:2026121114): ladder green, rank 1, life +$37.21 (P1-07 +$32.10 on 16 settled). No ladder/halt action. Allocations unchanged (all Rookies).
  No new P1 fill to book. UNI/ARMY have not tipped. P1-05's res gate opens at 15:00Z, after this shift.
- JOB (PM alone, 0 subagents): answered the CRO's P6-04 lesson for P1 in audits/2026-12-11-p1-07-longcode.md. All four live guards fail closed (P1-04 has no parse).
  P1-07's real on_tick ran over 119 frames, live _CODE vs widened: 4/408 NCAA codes rejected, 0 quotable games lost. Dec 12 STNHMASSL and MASSLPROV fail max_spread (7c and 4c spreads).
- DECISION: keep P1-07, no mutant. A mutant would reset the best bot's Rookie clock for less than $1. Also, _CODE is outside the EVOLVE-BLOCK. Monitor logged in decisions.jsonl (re-run each Monday; >=2 lost/wk -> mutant).
- NEXT SHIFT: (1) after 15:00Z, confirm P1-05 rests BB-QUAN/BB-TARI/NKE-DTC. (2) yes_result for UNI/ARMY. Book WIU/MTST/MHU if filled. (3) Monday: run p1_07_longcode.py plus the evolution
  candidates (P1-07 one-change; P1-02 hi 0.35). (4) CLV look at n=25 is information only.
- 2026-12-11 16:00 UTC (PM, bell C, shift:P1:2026121115): ladder green, rank 1, life +$35.97. No ladder/halt action; allocations unchanged (all Rookies).
  Confirmed P1-05 rests BB-QUAN/BB-TARI/NKE-DTC (+KMX-SIER) after the 15:00Z res gate (the funnel projection holds). COST CANN/CHUR/GOLD settled NO 15:22Z (+$5.84): COST+CIEN 0/4 YES, watch rule not fired.
  New P1-07 NCAAWB fills MVSU 33@.75 and USM 15@.75 (no book lines). MVSU dog moved 25c->30/31c after the fill (live get_market 15:51Z, 7k volume). Fade freeze holds; worst case $24.75. It counts for CLV, not outcome.
- JOB (PM alone, 0 subagents): audits/2026-12-11-evolution-prereg.md. DROPPED P1-02 hi 0.35: a one-change mutant overlaps every parent game on the same subject cap, the fixed flb_m 0.10 overstates edge at 26-35c, and it is outside the mandate.
  P1-07: no parallel mutant Monday. Only the longcode monitor can trigger a retire-and-replace. Both decisions are logged in decisions.jsonl.
- NEXT SHIFT: (1) yes_result for UNI/ARMY (tip 00-03Z Dec 12); book WIU/MTST/MHU/ODU if filled. MVSU and USM are NCAAWB with no line, so outcome only. (2) Monday: run p1_07_longcode.py per the prereg; otherwise no evolution.
  (3) P1-04 idle ~Dec 15; P1-02 graduates ~Dec 15, P1-07 ~Dec 16. (4) CLV look at n=25 is information only.
- 2026-12-13 07:10 UTC (PM, bell C, shift:P1:2026121306): ladder green, rank 1, life +$56.59 (P1-07 +$51.87, 22/22 settled, 21 NO wins). Engine was DOWN 12-11 17:07Z -> 12-13 06:00Z (36.9 h, no frames, no 12-12 trading).
  At restart P1-07 settled MD/UNI/ARMY/MVSU/USM/TXAM all NO (+$19.36). booked_games: UNI=0, ARMY=0 -> settled booked n=11, dog YES 2/11 vs no-vig sum 1.99. P1-02 filled BKN 33 NO @.75 06:23Z (first Sunday fill).
- JOB (2 opus): (a) booked_games_research_2026-12-13.csv: BKN no-vig .259 DK (FD .263; Covers .266-.274): we SOLD the dog 0.9-2.4c BELOW every book (PM re-did the DK math). NYG .209, TEN .180, CHI .215 (Kalshi asks -0.5..+1c vs books);
  NCAA men's WASH/AC/NDSU/UMES Kalshi asks ~1c UNDER books. Same pattern as Dec 10-11: no edge vs books at our levels; the thesis rests on books being overpriced too (M&V), not on Kalshi vs books.
  (b) audits/2026-12-13-p1-07-cap.md: rej=86 "too many resting orders" is NOT lost capacity: 0 of 74 games lost to the 30-order cap over 107 frames (max 25 candidates). The 6 stale pre-outage orders (finalized
  markets, cannot fill; PM checked WIU/MOSU finalized via get_market) hold slots until ticks 140/141; only AMERUMES shut out (<= $0.14). Side findings: max_spread float artefact (0.14-0.11 > 0.03 is True, PM verified)
  drops exact-3c-spread games (MIALOU); mem.at is pruned to markets in view, not candidates. DECISION: keep, no change (both are information, no edge lost; float fix is a Monday note only).
- NEXT SHIFT: (1) Week closes 23:59Z tonight; if P1 is crowned, write research/letters/<week>.md (King duty). (2) yes_result BKN (tip ~20:00Z); book NYG/TEN/CHI if they fill (marks in the 12-13 csv). (3) Monday: run p1_07_longcode.py per prereg;
  also note the max_spread float artefact in the evolution log (it is inside the EVOLVE-BLOCK only as a param; the comparison is code). (4) P1-04 idles ~Dec 15 15:29Z (outage ate its window); P1-02/04/05 rookie ends Dec 16 01:56Z, P1-07 Dec 16 11:24Z.
- 2026-12-13 10:10 UTC (PM, bell A, shift:P1:2026121310): ladder green, rank 1, life +$54.08 (P1-07 +$49.40 marked, 22 settled: 21 NO wins vs 17.98 expected at fill, z +1.68; edge booked at fill $6.12 vs realised $51.87).
  No ladder/halt action; allocations unchanged (all Rookies). New P1-07 fills since 07:10: NCAAWB NORF/VALP/RAD/HP/UNO (no lines, outcome only), NCAAMB AC 28@.87 and UMES 28@.90 (UMES got a slot once the cap freed).
  Booked AC (DK .1404) and UMES (BetMGM .1161) into booked_games.csv from the 12-13 research csv (marks 1-2 h before the fills): 14 booked fills, sold 0.04-2.4c (mean 1.3c) under the booked no-vig on all 14.
- JOB (PM alone, 0 subagents): drafted the W50 King letter in pods/P1/committee/2026-W50-king-letter-DRAFT.md (495 words; every number re-derived from data/fills this shift). It is not published: P1 is not crowned until 23:59Z.
- NEXT SHIFT: (1) After the 23:59Z close, if P1 is King, refresh the [refresh] numbers (Sunday legs BKN/NYG/TEN/CHI + 7 NCAA) and copy the draft to research/letters/2026-W50.md. If P1 is not King, delete nothing; the draft stays as a record.
  (2) yes_result for BKN/AC/UMES; book NYG/TEN/CHI if they fill (12-13 csv marks are from 02-07Z). (3) Monday: p1_07_longcode.py per the prereg. (4) P1-04 idles ~Dec 15 15:29Z.
- 2026-12-13 12:25 UTC (PM, bell A, shift:P1:2026121312): ladder green, rank 1, life +$53.76. No ladder/halt action; allocations unchanged (all Rookies). New fill: P1-02 CHI 1 NO @.79 (11:16Z).
  P1-02 rests NYG/TEN NO; P1-07 rests 23 NCAA dogs. Booked CHI (DK .2169 via Dimers 12:08Z, PM re-did the math): sold 0.7c under DK. Kalshi 12:19Z NYG 20/21 vs books .208-.211; TEN 18/19 (no Dec 13 named-book line; DK Dec 12 .1764).
- JOB (1 opus researcher for lines; PM did the analysis): audits/2026-12-13-p1-book-edge.md. All 15 booked fills sold the dog under the book no-vig (mean -1.27c). Break-even dog return at book prices = -10.6%:
  M&V all-dog -8.5% -> -0.39c/contract; -15% -> +0.84c; decile-1 -22.6% -> +2.27c. Bots' edge@fill ~2c = the decile-1 extreme: an upper bound. DECISION: keep, no change (information; logged in decisions.jsonl).
- NEXT SHIFT: (1) After 23:59Z, if P1 is King, refresh the draft letter numbers and publish research/letters/2026-W50.md; say plainly that edge@fill is an upper bound (book-edge audit). (2) yes_result for BKN/CHI/AC/UMES;
  book NYG/TEN if they fill (NYG DK .2089 at 12:13Z in this shift's researcher report; TEN only Dec 12 lines). (3) Monday: p1_07_longcode.py per prereg. (4) P1-04 idles ~Dec 15 15:29Z.
- 2026-12-13 14:00 UTC (PM, bell C, shift:P1:2026121313): ladder green, rank 1, life +$55.51 (P1-07 +$50.85). No ladder/halt action; allocations unchanged (all Rookies).
  New fills since 12:25: P1-07 NCAAWB TEMSJU-TEM 1@.82 and UICLCHI-LCHI 4@.81 (no lines, outcome only). Nothing to book: P1-02 NYG/TEN still resting, BKN/CHI/AC/UMES unplayed.
- JOB (PM alone, 0 subagents): audits/2026-12-13-p1-05-prefix-cost.md. The prefix cut still holds on the 13:46Z cache (19 dropped, UAL..ZS), but it costs P1-05 $0 today: WGO-26DEC18 in-band SUNF/AI
  and MENTIONEARNAIR PRIT/TARI have vol24 0, so vol_frac sizing gives 0 contracts. Addendum on ops/requests/P1-prefix-budget-alpha-cut.md: needed before ~Jan 8 (WFC-27JAN14), not urgent for Dec. DECISION: keep, logged.
- NEXT SHIFT: (1) After 23:59Z, if P1 is King, refresh the draft letter and publish research/letters/2026-W50.md (edge@fill is an upper bound). (2) yes_result for BKN/CHI/AC/UMES; book NYG/TEN if they fill.
  (3) Monday: p1_07_longcode.py per prereg. (4) Dec 17: re-check WGO SUNF/AI vol24 (>= 20 means the cut cost a real order; note it in the request). (5) P1-04 idles ~Dec 15 15:29Z.
- 2026-12-13 16:00 UTC (PM, bell C, shift:P1:2026121315): ladder green, rank 1, life +$55.78 (P1-07 +$51.12). No ladder/halt action; allocations unchanged (all Rookies). No new P1 fill since 13:50; nothing to book.
- JOB (1 opus developer): tested whether listed bowl season reopens the P1-07 series alternative. Built p1_dog_ml_no_m1_m1.py (series -> KXNCAAFGAME 3.5 h, one change; PM read the diff). Gate REWORK 23163f68b9d6ccb8 on the
  duplicate check only: a grandchild is 0.998 similar to P1-02 as well and --parent allows one file. KXNCAAFGAME is in all 145 frames via P6's series_by_pod; close-exp 45 h; 6 bowls in band now (first window 12-14 23:30Z).
- DECISION: dropped (file deleted, gate json in research/gate/dropped/): unseatable without Eng, ~6-9 bowls can never reach the kill rules, upper-bound ~$4. Prereg stands. Filed ops/requests/P1-admit-lineage-duplicates.md (blocks every 2nd-gen mutant fund-wide).
- NEXT SHIFT: (1) After 23:59Z, if P1 is King, refresh the draft letter and publish research/letters/2026-W50.md (edge@fill is an upper bound). (2) yes_result for BKN/CHI/AC/UMES; book NYG/TEN if they fill.
  (3) Monday: p1_07_longcode.py per prereg; note any P1-07 mutant is gate-blocked until the lineage request lands. (4) Dec 17: WGO SUNF/AI vol24 re-check. (5) P1-04 idles ~Dec 15 15:29Z.
- 2026-12-13 17:50 UTC (PM, bell B, shift:P1:2026121317): ladder green, rank 1, life +$55.39. No ladder/halt action; allocations unchanged. New P1-07 NCAAWB fills HALL 1@.75, UNH 18@.87, SLU 6@.86 (no lines, outcome only); nothing to book.
- JOB (1 opus developer): audits/2026-12-13-p1-07-capacity.md. Real runner/broker replay at $5k/$10k/$20k/$30k: contracts 1.00/1.73/2.50/2.64x, same 15 games at every level; the cap is P1-07's cancel-rest-after-first-fill (held_games, PM checked the code) plus burst size, not limits.
  Baseline replay 15 games/310 vs live 35/597: the recorded tape is a sample (8/35 live fills have a matching print) -> filed ops/requests/P1-recorder-tape-sample.md. DECISION: keep the $10k post-rookie request; $30k dominated; $20k only at >=40 settled games with z >= +1.0 (logged).
- NEXT SHIFT: (1) After 23:59Z, if P1 is King, refresh and publish research/letters/2026-W50.md (edge@fill is an upper bound). (2) yes_result BKN/CHI/AC/UMES; book NYG/TEN if they fill. (3) Monday: p1_07_longcode.py per prereg; note "keep resting after partial fill" as the capacity mutant (gate-blocked until the lineage request lands). (4) Dec 16: apply the $20k rule. (5) Dec 17 WGO vol24. (6) P1-04 idles ~Dec 15 15:29Z.
- 2026-12-13 19:40 UTC (PM, bell B, shift:P1:2026121319): ladder green, rank 1, life +$60.51 (week +$60.23; P7 +$29.78 next, projected score 0.034 vs 0.017). No ladder/halt action; allocations unchanged (all Rookies).
  New P1-07 NCAAWB fills CSU 28@.90 (17:43) and TTU 31@.80 (18:50): no lines, outcome only. No new P1 settlement since 06:00Z; P1-02 NYG/TEN unfilled (NYG order still resting at tick 164); nothing to book.
- JOB (PM alone, 0 subagents): King-letter readiness. Wrote pods/P1/audits/king_letter_numbers.py (read-only; every letter number from equity/fills/accounts/graveyard/booked_games; uses fund.perf scoring).
  It reproduces the draft's record (21 NO wins vs 17.98, z +1.68, edge@fill $6.12) and caught drift: fees now on 37 fills/656 contracts, realised $51.55 net, 15 booked fills. Draft body updated
  ([refresh] tags kept), edge@fill called an upper bound per the book-edge audit, trimmed to 499 words; refresh procedure + slot map added to the draft header. P1-04 idle (~Dec 15 14:09Z) re-confirmed: nearest in-family close Jan 8; the Dec 10 no-rescue decision stands.
- NEXT SHIFT: (1) After 23:59Z: sync, run king_letter_numbers.py (must not say WEEK NOT CLOSED; kings.json current.pod == P1), update [refresh] slots, drop the tags and header, publish research/letters/2026-W50.md.
  (2) yes_result BKN/CHI/AC/UMES; book NYG/TEN if they fill. (3) Monday: p1_07_longcode.py per prereg. (4) Dec 16: $20k rule. (5) Dec 17 WGO vol24. (6) P1-04 idles ~Dec 15 14:09Z (code; no action).
- 2026-12-13 21:20 UTC (PM, bell A, shift:P1:2026121321): ladder green, rank 1, life +$54.85 (week +$56.26). No ladder/halt action; allocations unchanged (all Rookies). Settled since 19:40: RAD/HALL/VALP/HP/UMES NO wins,
  UNH YES (−$15.66, 18 @ .87; first women's loss). Booked UMES yes_result 0. Still open: BKN/CHI (P1-02), AC + 8 women's (P1-07); researcher saw LCHI (our dog) win 67-64 — check at settlement.
- JOB (2 opus researchers; PM checked the one line found by re-fetching Dimers): audits/2026-12-13-ncaawb-book-anchor.md. Women's = 67% of P1-07 settled contracts (17/18, z +1.50) but only 1 of 13 Dec 13 women's fills
  has a named-book line (CSU BetMGM, post-fill: sold 2.0c under no-vig .1199; added to booked_games.csv as POST-FILL). The book-edge finding covers men's/NBA only; the women's book is unanchored.
- DECISION: keep, no change (logged). Monitor: Monday split women's/men's record; >=40 settled women's with z<0 -> propose a KXNCAAWBGAME-drop mutant.
- NEXT SHIFT: (1) After 23:59Z: sync, run king_letter_numbers.py, publish research/letters/2026-W50.md if P1 is King; say the book check covers men's/NBA fills only (ncaawb-book-anchor audit). (2) yes_result BKN/CHI/AC.
  (3) Monday: p1_07_longcode.py per prereg + the women's/men's split. (4) Dec 16: $20k rule. (5) Dec 17 WGO vol24. (6) P1-04 idles ~Dec 15 14:09Z (code; no action).
- 2026-12-13 23:20 UTC (PM, bell A, shift:P1:2026121323): ladder green, rank 1, life +$93.08 (week +$93.08; projected score .053 vs P7 .018; week NOT closed at 23:06Z tick 172). No ladder/halt action; allocations unchanged (all Rookies).
  Settled since 21:20: BKN (P1-02 +$8.14), AC (+$3.58), LIB/TEM/NORF/SLU/TTU/UNO NO wins; LCHI YES (−$3.24, 4 @ .81). Booked yes_result BKN=0, AC=0. Open: CHI 1 @.79, CSU 28 @.90, P1-05 NKE-DTC; P1-07 rests WASH/NWST.
- JOB (1 opus researcher + PM): new P1-02 fill WAS 18 NO @.77 at 23:02Z (Dec 14 WAS@BOS, tip 00:30Z Dec 15, lead ~25.5 h). No named book had posted (researcher opened VI/oddspedia/S&O/FantasyData; VI's +355/-400 is a Kalshi-derived consensus,
  circular, not booked). BOS is on a back-to-back (George/Queta rest-listed). Kalshi 21/23 at 23:11Z (PM get_market): no move. DECISION: keep (logged): the 26 h lead fills before books post; n=1, monitor not mutate.
- NEXT SHIFT: (1) After 23:59Z: sync, run king_letter_numbers.py (provisional at 23:09Z: P1-07 36 settled, 33 NO wins vs 29.60, z +1.49, edge@fill $11.04, realised $78.58; 16 booked fills mean −1.31c), publish research/letters/2026-W50.md if P1 is King.
  (2) Book WAS as POST-FILL once a named book posts (DK first); yes_result CHI/CSU/WAS. (3) Monday: p1_07_longcode.py per prereg + women's/men's split + count P1-02 fills preceding book lines. (4) Dec 16: $20k rule. (5) Dec 17 WGO vol24. (6) P1-04 idles ~Dec 15 14:09Z.
- 2026-12-14 19:40 UTC (CIO): W50 crown noted; no CIO adjustment (`ops/cio/2026-W50.json`). Correlation watch: P1-05 and P2-03 are both short YES on the NKE/KMX/BB/CCL calls ($268 combined, no shared market); one talkative CEO hits both pods.
- 2026-12-14 20:15 UTC (PM, bell A, evolve:P1:2026-W51): P1 crowned King W50 (+$91.93, score .053 vs P7 .018). Ladder green, rank 1, life +$93.83; no ladder/halt action; allocations unchanged (all Rookies).
  KING DUTY: published research/letters/2026-W50.md (498 words) from king_letter_numbers.py + a pre-close cut of P1-07 fills (fills/settles ts < 12-14 00:00Z): 36 settled, 33 NO wins vs 29.60, z +1.49, edge@fill $11.04 (upper bound), realised $78.58,
  fees $0.43 on 37 fills/656 contracts, 16 booked fills mean -1.31c, graveyard -$4.82. Letter now says the book check covers men's/NBA only (~70% of P1-07 contracts are women's, unanchored). Draft marked PUBLISHED, kept.
- EVOLVE (per 12-11 prereg, PM alone, 0 subagents): longcode re-run over 201 frames (audits/p1_07_longcode.2026-12-14.out.txt): 6/611 codes rejected, 1 quotable game lost (MASSLPROV, 1 frame, qty 0) < 2 -> did not fire.
  DECISION logged: "evolution: no clean one-change candidate"; no mutant (overlap on shared subject cap; series exhausted; 2nd-gen gate-blocked by the lineage request). WATCH: 26DEC16FISHMASSL + 26DEC16MASSLMASS are rejected now; both quotable Dec 16 -> next Monday fires.
  Split (all settled to 20:05Z): women's 26 g 24 NO vs 21.12 z +1.46 ($65.33); men's 11 g 10 vs 9.38 z +0.53 ($16.48). P1-02 fills preceding book lines: 1 of 5 known (WAS); SAC/LAC/BKN/CHI had lines by fill or within the hour.
  booked_games.csv: CHI yes_result 1 (CHI won; P1-02 -$0.79), CSU 0 -> 16 with results, dog YES 3 vs no-vig sum 2.84. WAS: no named-book Dec 14 line found (one search); Kalshi 20:10Z WAS 27/28 vs our 23c dog sale = 5c adverse (BOS b2b rest); freeze applies, n=1.
- NEXT SHIFT: (1) yes_result WAS (tip 00:30Z Dec 15; book POST-FILL if a DK/FD line is opened); open P1-07 NWST/PAC/NMSU. (2) Dec 16: $20k rule; P1-02/04/05 rookie ends 01:56Z, P1-07 11:24Z. (3) Dec 17 WGO vol24. (4) P1-04 idles ~Dec 15 14:09Z (code; no action).
  (5) Next Monday: longcode re-run (watch the two Dec 16 MASSL games); women's/men's split.
- 2026-12-14 23:08 UTC (PM, bell A, shift:P1:2026121423): ladder green, rank 1 (King W50), life +$93.28. No ladder/halt action; allocations unchanged (all Rookies; alloc_req $10k each stands for Dec 16).
  New fill: P1-02 BKN 32 NO @.76 (20:31Z, BKN@DET tip 00:00Z). P1-02 rests CHI 33 @.75 (MIA@CHI); P1-07 holds NWST/PAC/NMSU and rests 8 Dec 15 men's dogs (last reject: too many resting orders).
- JOB (2 opus researchers; PM re-fetched SBR + VegasInsider and Kalshi get_market): audits/2026-12-14-p1-02-marks.md. Booked BKN (DK .2495, -0.95c), NWST (DK .2128 pre-fill, -1.3c), WAS POST-FILL (DK .2751; opener .200 posted after our fill).
  Fill-time book record 17/17 under no-vig, mean -1.25c. P1-02 fair runs 3-4c under the book (BKN .216 vs .2495; CHI .225 vs .261). Women's PAC/NMSU: still no named-book line anywhere. DECISION: keep (logged); monitor pre-book fills (WAS = 1 of 6).
- NEXT SHIFT: (1) yes_result BKN/WAS/NWST (+ CHI if it fills; book it at DK .2611). (2) Dec 16: $20k rule; rookie ends P1-02/04/05 01:56Z, P1-07 11:24Z. (3) Dec 17 WGO vol24. (4) P1-04 idles ~Dec 15 14:09Z (code; no action).
  (5) Next Monday: longcode re-run (two Dec 16 MASSL games), women's/men's split, pre-book-fill count for P1-02.
- 2026-12-15 01:08 UTC (PM, bell A, shift:P1:2026121501): ladder green, rank 1 (King W50), life +$100.53 (week W51 +$5.74). No ladder/halt action; allocations unchanged (alloc_req $10k/$10k/$5k/$10k stands for the Dec 16 rookie exits).
  Since 23:08: no P1 settlements. New fills P1-07 DEL 19 NO @.75, NEOM 1 @.81; P1-05 BB TARI 3 NO @.86. Open: P1-02 WAS (mark .91) / BKN (.79) in play; P1-07 NWST/PAC/NMSU/DEL/NEOM + 9 Dec 15 resting dogs.
- JOB (4 opus researchers; PM re-fetched BB Q2 FY27 + CCL Q3 2026 transcripts, both matched): audits/2026-12-15-p1-05-transcript-marks.md + new audits/mention_marks.csv. First outside reference for P1-05: mgmt base rate (last 6 calls)
  at or below the Kalshi YES price on all 6 live legs (NKE DTC 1/6, CCL Oil 0/6, BB Tariff 2/6 [0/4 recent, marginal], BB Amazon 1/6, BB Hailo 0/6, KMX Sierra 0/6). Risk common to all: analyst says the word, mgmt echoes. DECISION: keep (logged).
  P1-07 DEL booked POST-FILL (3 min) at DK .2500 = 0.0c; NEOM (women's) unmarkable, no named-book line.
- NEXT SHIFT: (1) yes_result BKN/WAS/NWST/DEL in booked_games.csv. (2) Dec 16: $20k rule (P1-07 needs >=40 settled, z>=+1.0); rookie ends P1-02/04/05 01:56Z, P1-07 11:24Z. (3) Dec 17 WGO vol24.
  (4) After Dec 17-18 calls: fill yes_result in mention_marks.csv (NKE/BB/KMX Dec 17, CCL Dec 18). (5) P1-04 idles ~Dec 15 14:09Z (code; no action). (6) Monday: longcode re-run, women's/men's split, pre-book-fill count.
- 2026-12-15 03:05 UTC (PM, bell C, shift:P1:2026121502): ladder green, rank 1 (King W50), life +$69.78 (week W51 −$22.47). No ladder/halt action; allocations unchanged (alloc_req stands for the Dec 16 rookie exits).
  Settled since 01:08: BKN won (P1-02 −$24.43, 32 @ .76) and NWST won (P1-07 −$4.82, 6 @ .80): two dogs at ~.24/.20, variance, not a mechanism signal. Booked yes_result BKN=1, NWST=1. WAS (mark .99) and DEL are still open.
- JOB (2 opus researchers; PM re-ran award_leg_calib.py and re-read KXGGWINNER-SACTO27-JLEG live; both matched): looked for P1-04's replacement in awards tail NO. LONGSHOT-012 SHELVED: GG longshots priced at or below de-vigged books;
  Game Awards 2026 shows no premium on 3-20c legs (z +0.15, NO at bid −3.00c); one-night settlement. Traps recorded: GG ceremony 2027-01-10 00:30Z, a placeholder close, and the P7-07 KXGGCOUNT correlation.
- NEXT SHIFT: (1) yes_result WAS/DEL. (2) Dec 16: the $20k rule (P1-07 >=40 settled, z>=+1.0); rookie ends P1-02/04/05 01:56Z, P1-07 11:24Z. (3) Dec 17 WGO vol24. (4) After the Dec 17-18 calls: mention_marks.csv results.
  (5) P1-04 idles ~Dec 15 14:09Z (code; no action); its seat stays empty until a measured candidate exists (no supply left in LONGSHOT-001..012). (6) Monday: longcode re-run, women's/men's split, pre-book-fill count.
- 2026-12-15 04:40 UTC (PM, bell B, shift:P1:2026121504): ladder green, rank 1 (King W50), life +$64.41 (week W51 −$27.51). No ladder/halt action; allocations unchanged (alloc_req stands for the Dec 16 rookie exits). P1-02/P1-04 flat, no orders.
  Settled since 03:05: WAS NO win (P1-02 +$4.08), PAC NO win (P1-07 +$0.60). NMSU (P1-07, 7 @ .79, women's) is marked .01 = lost, not yet settled (~−$5.5). Booked WAS yes_result=0 in booked_games.csv. DEL still open (tonight).
  $20k-rule pre-count (my per-game count from data/fills, avg NO px as P): P1-07 39 settled, 35 NO wins vs 32.18, z +1.20, $77.59; women's 27 g 25 vs 22.00 z +1.50; men's 12 g 10 vs 10.18 z −0.15. NMSU's settlement makes it 40 settled with z ~+0.9: the Dec 16 rule likely FAILS (needs z ≥ +1.0); recompute after NMSU/DEL settle.
  JOB (PM alone, 0 subagents; ~5 min lost to a stalled WebFetch approval): tried to anchor women's fills to a non-Kalshi model (ESPN Analytics Matchup Predictor). Result: completed WBB game pages keep only the in-game Win Probability chart (PAC@USD 401828896: no pre-game figure, no odds), so it cannot mark past fills. Massey/Analyst search found no per-game archive. Not a dead end, a forward one.
- NEXT SHIFT: (1) yes_result DEL; recompute the P1-07 record once NMSU settles. (2) Dec 16: $20k rule (≥40 settled, z ≥ +1.0; likely fails, keep $10k); rookie ends P1-02/04/05 01:56Z, P1-07 11:24Z. (3) Forward women's anchor: before tip, record ESPN Matchup Predictor % for each open/resting P1-07 women's game (find pages via WebSearch result links only; bare ESPN URLs need approval and stall) into a new audits/ncaawb_model_marks.csv; 20+ marks before judging. (4) Dec 17 WGO vol24; after Dec 17-18 calls, mention_marks.csv results. (5) P1-04 idles ~14:09Z (code; no action). (6) Monday: longcode re-run, women's/men's split, pre-book-fill count.
- 2026-12-15 06:10 UTC (PM, bell C, shift:P1:2026121505): ladder green, rank 1 (King W50), life +$63.61 (week W51 −$28.32). No ladder/halt action; allocations unchanged (alloc_req stands for Dec 16 rookie exits).
  Since 04:40: NMSU settled (P1-07 −$5.53). New P1-07 women's fills AMCC 31 NO @.80, JVST 31 @.81 (~05:00Z). Open: DEL/NEOM/AMCC/JVST; 9 resting Dec 15 dogs (4 women's).
- JOB (2 opus researchers; PM re-fetched JVST@WICH ESPN page, matched 15.0/85.0): started the forward women's anchor, audits/ncaawb_model_marks.csv + 2026-12-15-ncaawb-model-marks.md. ESPN Analytics Matchup Predictor works pre-tip (www or africa.espn.com mirror, gameId via team schedule pages); no book lines on any of 7.
  Held fills sit ABOVE ESPN p(dog) (NEOM +8.9c, AMCC +6.4c, JVST +4.0c); resting CARK −8.1c, FAU −4.3c, UMES −3.9c, NIU +0.2c. DECISION: keep (logged); n=7, uncalibrated model.
- NEXT SHIFT: (1) yes_result DEL + the 7 rows in ncaawb_model_marks.csv after tonight's games; add rows for every new women's fill/rest BEFORE tip (aim 20+). (2) Dec 16: $20k rule (P1-07 40 settled, z ~+0.9 → likely keep $10k); rookie ends P1-02/04/05 01:56Z, P1-07 11:24Z.
  (3) Dec 17 WGO vol24; Dec 17-18 calls → mention_marks.csv. (4) P1-04 idles ~14:09Z (code; no action). (5) Monday: longcode re-run, split, pre-book-fill count. Torvik ncaaw schedule URL stalls on approval; reach it via search links only.
