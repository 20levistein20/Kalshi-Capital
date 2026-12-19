---
id: LONGSHOT-009
title: "SHELVE: sports outright longshot NO (golf/tennis/esports 'who wins event X') — books already priced at a 2-6% full-field overround with 0.1-1c spreads, no independent fair, no recoverable history, and a 3-week supply gap from Dec 14"
family: longshot
mandate: P1
author: "P1 researcher (short-horizon multi-leg sports outrights)"
status: open
claimed_by: null
created: 2026-12-10
---

## Hypothesis
The racetrack and golf-outright literature finds a favourite-longshot bias (FLB): outright legs priced at 2-20c win less
often than their price implies. If Kalshi's exclusive "who wins event X" ladders that settle within ~14 days (golf
tournament winners, tennis/esports/darts tournament winners, motorsport race winners, college football awards) show
the same bias, a maker bot could rest post-only NO bids on the 3-25c legs **before the event starts**, then hold to
settlement. **Finding: shelve.**
- **The bias is not visible.** The one full field I could price at the touch, KXPGATOUR-GRTI26 (16 legs), sums to
  **1.017 at the YES bids and 1.063 at the YES asks**. That is a 2-6% book. Data Golf says sportsbook golf win markets
  add up to 120-150%.
- **The books are already made.** Pre-start spreads are **0.1-1c on a 0.001 tick**, and the median queue ahead of a
  NO bid at the touch is **483-27,360 contracts**.
- **There is no independent fair and no history to test one.** No golf odds feed exists, and Kalshi's public tools
  return neither the leg list nor prices for closed events.
- **Supply stops in four days.** All three live events settle Dec 13-14. I found no golf outright in the beat listed
  for Dec 14 to early January, so the bot would meet the 5-day idle rule in its first fortnight.

## Mechanism (why the edge exists and who is on the other side)
- **The claimed counterparty** is retail lottery buyers who take a "name" golfer at 3-8c, or a team at 5-15c.
  Kalshi volume here is large. Kalshi's page for KXPGATOUR-SOOIH26 (Sony Open, Jan 2026) shows **$14,048,406 of
  volume**. Pre-start median vol24 on in-band legs this week was 21.8k-35.4k contracts.
- **Why that buyer may not be paying a premium here.**
  1. *The book is fully made by professionals.* At 16:53Z, KXPGATOUR-GRTI26 summed to Σ YES bid **1.017** and
     Σ YES ask **1.063** (Σ mid 1.040) over all 16 teams. Data Golf: "prices in golf win markets tend to add up to
     anywhere from 120-150%". Kalshi's ladder carries about 1/10 of that margin.
     - Data Golf also argues the sportsbook FLB in outrights is **margin allocation**: each longshot carries a
       similar absolute margin, so it carries a larger relative one. It is not presented as a bettor bias. On a 4%
       book there is almost no margin left to allocate.
     - Kalshi pre-start legs trade on a **0.001 tick**. Spreads are 0.1c (Q-School), 0.2c (Mauritius) and 1.0c
       (Grant Thornton) at the median, with up to 27k contracts on the YES ask. That is a competitive
       market-maker book. It is not a template.
  2. *The prediction-exchange FLB is small.* Polymarket-v1 (arXiv 2606.04217, Table 3), pooled over all
     categories: contracts priced 0-10c (average 5.2c) return **−0.23c per contract**; 10-20c return −0.19c
     (35M and 18M trades). That is about 4% of price.
     - BDW (CESifo) report that buyers of <10c contracts lose over 60%. Their category table has **no Sports row**,
       so the Kalshi slope for sports is **unmeasured** in the literature I could open.
     - The Kalshi-specific BDW PDF (UCD) and Becker's category table were blocked this shift (see Sources).
  3. *Who lifts a resting NO bid.* A NO bid at the touch is filled by whoever lifts the YES ask. On a 0.1-1c book
     kept in line with outside prices, the likeliest lifter pre-start is a sharp trader. That trader buys YES when
     Kalshi sits below a sharp book: Data Golf finds other books add no predictive value to Pinnacle's closing
     price. A lottery buyer is the other possibility. Our bot cannot tell which, because it has no outside fair
     (DATA_SOURCES.md has no sports odds feed). This is the P3-02 rule: a fair derived from the ladder's own mids
     (e.g. mid/Σmid) is the price, and its edge is the half-spread less adverse selection. It is also the P8-04
     rule: there is no overround at the touch beyond Σ bid 1.017, which taker fees on 16 legs (~5.4c) eat.
- **In-play information is the real informed flow.** It arrives once the first group tees off (see Markets and data).
  So any quote still resting after the first tee time is the P1-01/P3-01 free option.

## Markets and data
**Supply is measured, not estimated, for this week.** The 77 synced engine frames run from 2026-12-09 01:36Z to
2026-12-10 16:20Z. The script is `pods/P1/audits/LONGSHOT-009_outright_supply.py` and its output is `…supply.out.txt`.
A leg is "in-band" if it has a two-sided book with YES bid ≥ 3c and YES ask ≤ 25c.

| Event (series) | Kalshi open → R1 (assumed) → exp | Fee (maker) | Pre-start frames | In-band legs/frame, median (max) | Spread, median (p90) | Queue on YES ask, median | vol24/leg, median |
|---|---|---|---|---|---|---|---|
| KXDPWORLDTOUR-AFBMO26 (Mauritius Open) | 12-07 16:06 → 12-10 04:00 → 12-13 00:00 | no (`fee[2]=0`) | 52 | 4 (6) | 0.20c (1.3c) | 1,201 | 21.8k |
| KXPGATOUR-PGTQPBKF26 (Q-School final stage) | 12-07 17:45 → 12-10 13:00 → 12-14 04:59 | **yes** (`fee[2]=1`) | 70 | 2 (4) | 0.10c (0.6c) | 27,360 | 35.4k |
| KXPGATOUR-GRTI26 (Grant Thornton, 16 mixed teams) | 12-08 17:40 → 12-11 13:00 → 12-14 03:00 | **yes** | 29 (all) | 6 (6) | 1.0c (2.0c) | 483 | 30.2k |

**Pre-start supply this week.**
- About 12 in-band legs, from 3 events. Kalshi listed each about 60-67 h before R1.
- Once in play, Mauritius spreads widened to 2.0c (p90 4.9c) and the YES-ask queue fell to 84.
- Kalshi lists 40+ legs per golf event (Q-School and Mauritius: three pages of 12 with more available). The engine
  frame keeps only the 26-40 legs with vol24 ≥ 25 and spread ≤ 25c. Frame sums are therefore partial (Σ yb
  0.31-0.53), and only GRTI could be completed from the connector.

**Other series in the beat, Dec 2026.**
- KXCS2-PGLSG26 (PGL Major Singapore): 3 in-band legs. It was **already in play** (a bracket), exp 12-14.
- KXATP-26NEXTGEN (Next Gen ATP Finals): exp 12-15 19:00Z. Landaluce was 42/66c with lifetime volume 918, so the event
  is in play and thin.
- KXOVERWATCH-CHAMPSERIES26: close 12-20. Not priced.
- KXHEISMAN-27: 1 in-band leg (DDAM 4/5c). The ceremony is Dec 12, but exp/close is a 01-01 placeholder. That is
  the P1-01 Game Awards pattern: an award reveal, not a tournament.
- KXNBACUP-26: down to a 2-team final, which is a single-game moneyline.
- KXPDCDARTS-27: close 2027-01-22, more than 14 days away.
- F1, NASCAR, LIV, LPGA: no race or tournament winner is listed this month. Search returned only season-long
  KXF1-27 / KXLIVOCCUR.
- **Golf and tennis supply after Dec 14 is unverified, and probably zero until early January.**

**January-onward calendar (estimate, unverified).** KXPGATOUR lists one event per tour week, and DP World Tour runs its
own series.
- 2026 tickers seen in web-search result titles (not opened): SOOIH26 (Sony, Jan), WMPO26, VATO26, RBH26, THPC26,
  USO26, TOC26.
- From mid-January I expect 2-3 golf events per week, at about 4-6 in-band pre-start legs each.
- KXATP-27AO is already listed (close 2027-02-15). A two-week Slam held from pre-start would occupy ~15 days of the
  21-day window.

**The first-round start is not knowable from Kalshi fields.**
- Kalshi exposes open, exp (an "expected expiration") and close (exp + 14 d). None of them is the first tee time.
- R1 → exp is 62 h for GRTI, 68 h for Mauritius and 88 h for Q-School. Mauritius's exp (Sat 00:00Z) even comes before
  its Sunday final round.
- The rules text mentions "prior to teeing off" but gives no time.
- A bot would need a hand-written per-event tee-time table. Under the P1-01 rule ("a bot that cannot find the reveal
  time must not quote"), the event list would then have to be maintained by hand every week.

**In-play repricing (frames).**
- KXDPWORLDTOUR-AFBMO26-HDUP: 3.3/3.6c at 02:03Z → 7.4/11c at 05:38 → **17/22c at 08:41** (R1 at about 04:00Z).
- JSCH: 4.9/5.2 → 6.7/9.3 in the first frame after R1.
- KXDPWORLDTOURR1LEAD-AFBMO26 lost every two-sided leg between 06:08 and 14:17Z.
- Before R1 the same legs moved ≤ 0.5c in 8 h.

**History: not recoverable with the allowed tools.**
- `get_event_odds` on a closed event (KXPGATOUR-SOOIH26) returns `markets: []`. KXPGATOUR-HWC26 returns a 404, and a
  guessed closed leg (KXPGATOUR-SOOIH26-CGOT) also returns a 404.
- `get_market` needs the exact leg ticker and returns no price history.
- The ledger has **0** golf/outright prints in data/episodes, **0** in data/meta/settled.json, and **0** fund fills.
- So "how often 3-25c pre-event legs won" **could not be measured**. The only route is to start recording now: the
  three live events settle Dec 13-14 with about 12 pre-start in-band legs, which is n ≈ 12 legs in 3 clusters and
  carries no power.

**Clock:** slow would suffice pre-start. The pull must come from an external tee-time table, not from Kalshi dates.

**Overlap check.**
- P6: no strategy or `series_by_pod` entry touches KXPGATOUR, KXDPWORLDTOUR, KXATP or KXCS2 outrights (grep of
  strategies/ and config/fund.json).
- P8: `p8_mx_basket_m1` (P8-10) scans every mutually exclusive event for a NO basket with `max_legs` 12. Only a
  subset of a golf field reaches the frame. A full-field lock needs Σ YES bid > 1 + fees, and GRTI's 1.017 is far
  below the ~5.4c of taker fees on 16 legs. The overlap exists in principle but never fires.
- `p8_mx_overround_maker_m1` (unseated) would quote these events. Its committee memo already flags "KXPGATOUR-GRTI26
  has 7 two-sided legs and exp 12-14 03:00" as an undated multi-day gap.
- No fund account has ever traded these series (grep of data/fills and data/accounts).

## Expected edge net of fees and spread, and capacity
Typical pre-start leg: YES 5.0/5.1c. A NO bid at the touch is 0.949, i.e. selling YES at 5.1c.
- Fair from the ladder (P3-02 caveat: this is price-derived): 5.05/1.040 = **4.86c**. Gross edge = 5.10 − 4.86 =
  **0.24c**.
- Maker fee where charged (KXPGATOUR): 0.0175 × 100 × 0.949 × 0.051 = $0.085 per 100, about **0.09c** a contract.
  KXDPWORLDTOUR charges none. **Net +0.15c (PGA) / +0.24c (DPWT)** per contract, before any adverse selection.
- A taker version: 0.07 × 0.949 × 0.051 = 0.34c in fees plus the spread. Dead.
- **Power.** The per-contract SD at y = 5c is 21.8c. Detecting +0.2c at 2 SE needs (2 × 21.8/0.2)² ≈ **47,500
  independent contracts**. Legs within one event share one winner, so the effective n is a few events a week. That is
  years of flow.
- **Capacity.** Worst-case 0.949 per contract; 0.5% of a $100k pod is $500 per market, about 525 contracts per leg.
  - Optimistically, 12 pre-start legs a week × 500 contracts × 0.15-0.24c ≈ **$9-14 a week**, if the bot filled at
    all.
  - The fill is doubtful. The median queue ahead at the touch is 483-27,360 contracts. Quoting inside a 0.1c spread
    means crossing the post-only line.
  - **Dec 14 to early Jan: $0.**

## Kill condition (pre-declared)
This idea is filed as **shelved**. It may be reopened only if ALL of the following hold, measured from data/snaps plus
the public connector, on **≥ 4 golf events between 2027-01-10 and 2027-02-28**:
1. **Full-field touch overround.** Σ YES bid ≥ 1.00 and Σ YES ask ≥ 1.10 (a book with 10%+ margin to allocate), for
   the full field (all pages), on a pre-start snapshot.
2. **Room to quote.** Median pre-start in-band spread ≥ 1c and median YES-ask queue ≤ 1,000 contracts.
3. **An independent fair.** A keyless outright-odds source is added to DATA_SOURCES.md.
4. **A sourced tee-time table** for every quoted event. The gate run asserts pull ≤ first tee − 1 h (LESSONS P1-01).

Separately, P1 should record the pre-start in-band legs of every listed golf event from now on (helper script above),
and score them at settlement. Seat nothing unless, after **≥ 40 events and ≥ 200 in-band legs**, Σ(price) − wins
≥ 2 event-clustered SE.

If it is ever seated, kill it at the first of:
- 300 settled fills with mean (settle − fill) < 0;
- net P&L < −3% of bot capital;
- 5 days with no pre-start event listed (the idle rule will fire anyway).

## Risks and failure modes
- **P1-01 (wrong clock).** Kalshi dates say nothing about the first tee. An `exp − 30 h` pull for Mauritius would
  land at 12-11 18:00Z, **38 h into play**, while HDUP went 3c → 20c.
- **P3-01 (exposure window).** In play, a leg's fair moves 5-15c in 1-2 h. A resting 0.2c-edge bid is an option sold
  to live viewers.
- **P3-02 / P8-04 (no fair, no overround at the touch).** Every fair available to the bot is a function of the ladder.
- **P6-08 / "only maker on the book".** The books are not empty. Professional makers quote 0.1-1c wide with deep size.
  A NO bid at the touch sits behind them, and a bid inside the touch is not post-only.
- **Withdrawals resolve NO.** Kalshi's rules resolve a withdrawn golfer's (or pair's) "wins" leg NO, which favours the
  NO holder. This is a small positive skew, but late withdrawals are public news the makers also see.
- **"A book that holds to settlement must settle inside its evaluation window."** Golf settles about 3-4 days after
  R1, which is fine. Slams and darts take 15-23 days, which is marginal or out.
- **Data limitations.**
  - Only 77 frames (Dec 9-10) exist.
  - R1 tee hours are assumed: 04:00Z Mauritius, 13:00Z Florida.
  - The January calendar is inferred from search-result ticker titles and was not opened.
  - The BDW and Becker category rows for sports were not available.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public connector, 2026-12-10 16:51-17:01Z:
  - `get_event_odds` KXPGATOUR-GRTI26, limit 20, 16:53Z: all 16 legs. Σ YES bid 1.017, Σ YES ask 1.063, close
    12-28 03:00Z, exp 12-14 03:00Z. Rules: "If either golfer in the named pair is officially replaced … resolves to
    No".
  - `get_event_odds` KXPGATOUR-PGTQPBKF26 and KXDPWORLDTOUR-AFBMO26: page 1 of 12, more available. Rules: withdrawal
    "prior to teeing off" → Tournament Winner resolves No. Sub-penny quotes.
  - `get_event_odds` KXPGATOUR-SOOIH26: closed, `markets: []`.
  - `get_event_odds` KXPGATOUR-HWC26: 404.
  - `get_market` KXPGATOUR-SOOIH26-CGOT: 404.
  - `get_market` KXATP-26NEXTGEN-LAN: exp 12-15 19:00Z, 42/66c, volume 918.
  - `search_markets`: "Hero World Challenge winner", "PGA Tour tournament winner", "tennis tournament winner ATP",
    "F1 race winner Grand Prix", "esports tournament champion".
- [Kalshi, Sony Open in Hawaii winner page](https://kalshi.com/markets/kxpgatour/pga-tour/kxpgatour-sooih26): outcome
  Chris Gotterup, finalized, volume $14,048,406. No pre-event prices on the page.
- [Data Golf, "Favourite-longshot: not a bias"](https://datagolf.com/fav-longshot-not-a-bias): golf win markets
  "add up to anywhere from 120-150%". Golfer vs field markets carry about 5-7%. Longshot returns are explained by
  margin allocation. Other books add no predictive value to Pinnacle's closing price. No outright calibration data.
- [Qin & Yang, Polymarket-v1 Database, arXiv 2606.04217](https://arxiv.org/pdf/2606.04217): Table 3, all categories
  pooled. 0-10c (average 0.052) return −0.0023, N 34.9M trades. 10-20c return −0.0019. 80-90c return +0.0098.
  Not split by sports.
- [Bürgi, Deng & Whelan, Makers and Takers (CESifo WP)](https://www.ifo.de/DocDL/cesifo1_wp12122.pdf): Table 8 has no
  Sports row. Buyers of <10c contracts "lose over 60 percent". Makers −11.99% vs takers −31.46%.
- [Whelan, Risk aversion and FLB in a fixed-odds market (MPRA 116923)](https://mpra.ub.uni-muenchen.de/116923/1/MPRA_paper_116923.pdf):
  FLB in 56,004 ATP/WTA **match** odds (2011-2022), explained by bookmaker margin and risk aversion. Not about
  outrights, and no numbers by band in the text.
- [PGA Tour, "Track scores: 2026 PGA Tour Q-School presented by Korn Ferry"](https://www.pgatour.com/article/news/latest/2026/track-scores-2026-pga-tour-q-school-presented-by-korn-ferry-as-players-pursue-tour-cards):
  final stage Dec 10-13 at TPC Sawgrass.
- [La Nación (US), 2026-12-08, Grant Thornton and Mauritius preview](https://www.lanacion.com.ar/usa/mixed-teams-in-florida-and-final-world-ranking-points-offered-in-mauritius-on-european-tour-nid08122026/):
  GRTI has 16 PGA/LPGA teams, Fri-Sun (scramble/foursomes/modified fourball). Mauritius TV windows run Thu-Sun.
  Exact tee hours were not given, so they are **unverified**.
- Fund data (read-only):
  - data/snaps/2026-12-09 and 2026-12-10 (77 frames).
  - data/episodes/*/metadata.json and steps.jsonl.gz (0 golf prints).
  - data/meta/settled.json and rules.json.
  - config/fund.json `universe`/`series_by_pod`.
  - strategies/p8_arb/p8_mx_basket_m1.py PARAMS.
  - pods/P8/committee/p8_mx_overround_maker_m1.md:30.
- **Blocked or not opened (claims marked unverified):**
  - https://www.ucd.ie/economics/t4media/WP2025_19.pdf (permission not answered).
  - The Becker reader mirror (permission not answered).
  - The 2027 PGA Tour / DP World Tour / LPGA schedules.
  - The search-result-only tickers WMPO26, VATO26, RBH26, THPC26, USO26 and TOC26.
