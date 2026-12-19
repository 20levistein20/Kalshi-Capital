---
id: LONGSHOT-010
title: "SHELVE: count-ladder tail NO (social-post counts, shipping transits, view/chart ladders) has no unowned supply a maker can fill and no honest in-engine fair; the tails are running totals, not lottery tickets"
family: longshot
mandate: P1
author: "P1 researcher (tail buckets/strikes of numeric count ladders)"
status: open
claimed_by: null
created: 2026-12-10
---

## Hypothesis
Retail takers buy the far-tail YES of recurring count ladders for the lottery payoff: Trump Truth Social post counts,
Musk post counts, box-office and chart ladders, YouTube view ladders and canal-transit counts. On this hypothesis,
3-15c tail legs settle YES less often than their price, and a post-only maker NO can collect the gap.
**Finding: shelve.**
- Outside the series other pods already own (KXRT → P7; KXTSAD/KXTSAW → P2; KXAAAGASW/M → P5), the beat has about
  2-3 tradeable tail legs per weekly event in one family (KXTRUTHSOCIAL). It also has wide, nearly empty daily tails
  (KXTRUTHSOCIALD), and shipping-lane ladders whose tail queues run 30k-445k contracts deep.
- No Musk post-count or box-office ladder is listed on Kalshi as far as `search_markets` shows.
- The settled evidence priced before close is n = 6 legs in 4 events (0 YES against 0.65 expected, P ≈ 0.50 if the
  prices were fair). That is no evidence either way.
- On every count ladder the "tail" is a function of a public running total. A taker who lifts a tail late in the
  window is reading that total, and the engine has no feed to price it from. A maker NO must therefore stop quoting
  when the counting window opens. That leaves roughly 1-2 low-volume days per weekly event, so neither the fill rate
  nor the edge supports a seat.

## Mechanism (why the edge exists and who is on the other side)
- **Claimed counterparty:** lottery buyers on "160+ posts" or "Above 340 transits". They exist. Last week's
  KXTRUTHSOCIAL-26DEC05-T160 traded 29,597 contracts and settled NO; the 60-79 bucket won (32,888 contracts).
  That is one event, not a rate.
- **Who actually trades the tail during the window:** the running-count watcher. Posts are public the moment they are
  made. The 12/6-12/12 week shows how quickly this happens. At 12-10 16:52Z (day 5 of 7) the <60 and 60-79 buckets
  were already 1c with no bid, and the YES price sat on 80-99/100-119/120-139 (19-21c / 34-35c / 25-26c). The
  week before had ended at 60-79. Week to week, the count moves by 20-80 posts, and the market tracks it as it
  accrues. A tail priced at 8-13c mid-window is an estimate built from the posts so far, not a lottery price. A NO bid
  resting into a burst of posts (10-40 reposts in an evening) is filled precisely by the takers who saw the burst.
  This is the P3-01 mechanism: the fair moves more within the 120-210 s exposure window than the edge.
- **Shipping-lane ladders (KXSUEZWEEKLY, KXBABELMANDEBWEEKLY, KXHORMUZWEEKLY, KXPANAMAWEEKLY):** the counterparty is
  whoever watches AIS ship tracking during the week. IMF PortWatch (the settlement source) is derived from AIS. I
  could not verify its publication cadence (unverified), and I found no keyless running total. Kalshi's tail books are
  1c wide and behind deep queues (below), so a professional maker already owns them.
- **Category evidence:** none supports a tail-specific bias here. LONGSHOT-006 reports BDW's price-slope coefficients as
  0.020 (n.s.) for Entertainment and 0.022 (n.s.) for Politics, the Kalshi category KXTRUTHSOCIAL and the canal ladders
  sit in. Those figures come from LONGSHOT-006's reviewer-verified source list; **I did not re-open BDW this shift**.

## Markets and data
**Supply census.** Method: `pods/P1/audits/longshot010_supply.py` over all 77 synced frames (12-09 01:36 → 12-10
16:20Z), with live connector reads on 2026-12-10 16:52-16:59Z.
- In-band = a two-sided book with YES mid in 3-25c; "core" = mid in 3-15c.
- All per-frame figures are medians.
- The frames keep only markets with vol24 > 0 inside the engine universe, so these counts are lower bounds (LESSONS P7-04).

| Series (owner) | Cadence | Frames seen | In-band / core legs per frame | Spread | vol24 (in-band) | Maker fee | Verdict |
|---|---|---|---|---|---|---|---|
| KXTRUTHSOCIAL (nobody) | weekly, Sun-Sat ET, close Sun 14:59Z | 3/77 | live 12-10: 3 / 2 (160+ 8/9c, 140-159 12/13c, 80-99 19/21c) | 1c | 1.7k-6.4k | 0 (`['k',1.0,0]`) | the only real tail supply; informed mid-window |
| KXTRUTHSOCIALD (nobody) | daily, 00:00-23:59 ET, close 04:59Z | 26/77 | 0.5 / 0.5; live 12-10: 6 legs at 3-14c | 5-9c | 21-200 on tails | 0 | listed ~01:00Z, window opens 05:00Z: ≤4 h of pre-window quoting |
| KXSUEZWEEKLY / BABELMANDEB / HORMUZ / PANAMA (nobody; P8-06 quoted them) | weekly, close Tue 15:00Z | 31/77 | 3/2, 4/3, 1/1, 1/1 | 1c | 2.0k-4.7k | 0 | tail queues 30k-445k (Suez T330 YES ask 0.08 × 30,287; T360 bid 0.01 × 445,000) |
| KXRT (**P7**, `series_by_pod`; P7-02 wing maker, deadline ladder maker) | per film, weekly | 77/77 | 21 / 13 | 1c | 1.6k | 0 | largest supply, owned by P7; overlap would split prints (LESSONS P5-01, P8-09) |
| KXTSAD / KXTSAW (**P2**, MAKER-004) | daily / weekly | 69 / 77 | 0 / 0 and 3 / 3 | 6c / 4c | 260 / **0** | 0 | owned; in-band weekly tails had zero 24 h volume |
| KXAAAGASD / KXAAAGASW, KXDIESELD (**P5**, MACRO-004) | daily / weekly | 45 / 77 / 44 | 1 / 1 / 0 | 1-2c | 9k-35k | 0 | macro, owned |
| KXYTVIEWSW (nobody) | weekly, ~10 artist events | 29/77 | 0 / 0 | 10.5c | 2.5k | 0 | no in-band legs |
| KXALBUMEQUIV, KXNETFLIXTOPVIEWSMOVIE, Vercel share ladders (KXANTHVREQ …) | weekly | 1-46 | 0-2 | 1-9c | 1.5k-6k | 0 | sporadic: 1 subject each |
| Musk post counts | n/a | n/a | n/a | n/a | n/a | n/a | **not listed on Kalshi** (`search_markets` "Elon Musk tweets this week", "Musk number of posts on X"); Polymarket runs them (TechCrunch) |
| Box office | n/a | n/a | n/a | n/a | n/a | n/a | **not listed** ("box office opening weekend"; agrees with LONGSHOT-006) |
| App-store | monthly | n/a | n/a | n/a | n/a | n/a | only monthly download-growth ladders (KXCLAUDEAPP-07JAN27 …), close 2027-01-31: outside the 21-day window |

**Unowned tail supply, totalled.** About 2-3 core legs on one weekly KXTRUTHSOCIAL event, plus 0-6 wide daily
legs, plus about 7 shipping-lane tail legs that no maker queue will reach. Over 21 days that is 3 weekly Truth Social
events, i.e. 3 independent outcomes.

**Data the bot would need.**
- A running count of posts since the window opened. The settlement source is Roll Call Factbase
  (`rollcall.com/factbase/trump/topic/social/…`). My fetch was blocked, so keyless access and update latency are
  **unverified**.
- Nothing like this exists in `ctx.ext`, which carries coinbase, deribit and nws only.
- Without the feed, the only fair is the book's own price (the P3-02 rule: no fair).

**Clock.** Slow would suffice for pre-window quoting only. Any mid-window quoting would need a feed faster than the
posts arrive, which this engine cannot do (LESSONS P3-01).

## Expected edge net of fees and spread, and capacity
Best case, KXTRUTHSOCIAL weekly, quoting only before the window opens:
- **Price and fee.** NO bid at 0.91 on a 9c tail. The maker fee is 0, so there is no fee term. If takers overpay by a
  hypothetical 2pp (a planning number; nothing in this beat measures it), the edge is +2.0c per contract on 91c at risk.
- **Queue.** The live NO queue at 0.91 on T160 is 805 contracts, and the 24 h volume is 1,756. With the broker's 50%
  print credit and the queue ahead, a realistic fill is 100-300 contracts per leg per pre-window day. With 2-3 legs and
  about 1-2 pre-window days a week, that is **about 200-1,800 contracts a week, or ≤ $36 a week at +2c**. That figure
  comes before any adverse selection and assumes an edge nobody has measured.
- **Power.** The per-contract SD at y = 9c is 28.6c. Detecting +2c at 2 SE needs ≈ 820 *independent* fills, but all
  legs of one week share one count, so the real n is events: **3 in 21 days, ≈ 52 a year**. A 21-day test cannot
  separate the edge from zero.
- **Per-market cap.** 0.5% of a $100k pod is $500, i.e. ≤ 549 NO contracts at 0.91. All buckets of one week are one
  subject (one number), and the daily ladders for days inside that week are correlated with it.
- **Daily ladder.** Tails trade 21-200 contracts a day, and the pre-window period is ≤ 4 h overnight. Expected fills ≈ 0.
- **Shipping ladders.** Behind 30k-445k queues a post-only NO bid fills only on a sweep. The sweep is the adverse fill
  (LESSONS P2-01 mechanism 3). Expected fills ≈ 0 apart from adverse ones.

## Kill condition (pre-declared)
This idea is filed as **shelved**. It may be reopened only if ALL of the following hold before **2027-02-28**:
1. Engineering ships a keyless running-count feed for KXTRUTHSOCIAL/KXTRUTHSOCIALD into `ctx.ext`, with measured
   latency ≤ 5 min against Roll Call. Its access is verified, not assumed.
2. KXTRUTHSOCIAL and KXTRUTHSOCIALD are kept whole in the frames (for example, a P1 entry in `series_by_pod` as
   watch-only), so the full ladder is recorded at each window open.
3. A window-open calibration over **≥ 30 core-band (3-15c) legs from ≥ 10 distinct weekly or daily events**,
   priced at the last frame before 00:00 ET of the window and scored against Kalshi `result`, shows a YES rate ≤ 0.6 ×
   the mean price, with an event-clustered t ≤ −2.

If any of the three fails by that date, the shelf is permanent for this beat. If the idea is ever seated: quote only
before window open; kill after 40 settled weekly events if z = (Σy − ΣYES)/√Σy(1−y) < 0, or if net P&L < −3% of bot
capital, whichever comes first.

## Risks and failure modes
- **P1-01 / P1-03 (the pull clock is the reveal, not close).**
  - KXTRUTHSOCIAL closes Sun 14:59Z, 15 h after the count is final (Sat 23:59 ET).
  - KXTSAD closes 11:59Z on the day after the count, before TSA publishes. KXTSAD-26DEC08-T1900000 sat at 0.22/0.29 at
    11:48Z on Dec 9 and settled **YES**.
  - KXSUEZWEEKLY closes Tue 15:00Z, two days after the week ends.
  - Every series in this beat has information arriving before close, so `close` can never be the pull.
- **P3-01 (exposure window).** Posting bursts move a weekly tail by more than 2c within one 120-210 s exposure window.
- **P2-01 / P6-01 (queue and template).** The shipping-lane tails are made 1c wide behind six-figure queues, so a
  join-the-touch NO there fills only through sweeps.
- **P5-01 / P8-09 (two bots on one book).** KXRT, TSA and AAA tails are owned by P7, P2 and P5. A P1 tail-NO on them
  would split prints with a live bot.
- **P7-04 (frames ≠ universe).** KXTRUTHSOCIAL appeared in 3 of 77 frames even though its legs trade 1-6k a day. Supply
  counted from `data/snaps` understates the series. The live read above is the better count, and it is still thin.
- **Rule risk.** Deleted posts are excluded "as of 12:00 AM ET", and replies count only "if captured by Roll Call".
  The settlement count can therefore differ from a naive feed count.

## Evidence (what was measured, with n)
- **Snapshot-priced tails with outcomes** (`pods/P1/audits/longshot010_evidence.py`; YES mid 3-25c at first sight;
  3 outcomes fetched via `get_market`, the rest inferred from final ≤0.03 / ≥0.97 quotes): **n = 6 legs, 4 events,
  mean price 10.8c, 0 YES**.
  - P(0 YES | prices fair) ≈ 0.50, so this is not evidence.
  - 4 of the 6 legs are owned series (AAA gas, diesel, TSA). Only 2 are Truth Social daily legs, observed 3.4 h and 7 h
    before close, i.e. mid-window.
  - Two more legs had no inferable outcome (KXDIESELD-26DEC09-T5.415, KXTRUTHSOCIALD-26DEC08-B22).
- **Taker prints (taker_flb.py method).** `data/episodes` captures prints only for held, resting or watched markets.
  Beat prints: KXRT 715 prints, KXAAAGASD 180, KXTSAD/W 43, KXGTA6UNITS 95. **KXTRUTHSOCIAL and the shipping ladders: 0.**
  There is nothing to score for the unowned series.
- **`data/meta/settled.json`.** 594 settled tickers, of which 3 are in the beat (KXTSAD).
- **Kalshi history.** The connector has no price history, so past events give outcomes without the pre-window prices
  needed to score them. A calibration needs the engine to record these ladders going forward (kill condition 2).

## Sources (each opened by the author; the reviewer opens them again)
Kalshi public connector, 2026-12-10, 16:52-16:59Z:
- `get_event_odds` KXTRUTHSOCIAL-26DEC12: 7 buckets; rules (Roll Call source, Sun 00:00 to Sat 23:59 ET, deletions
  excluded); quotes; close 12-13 14:59Z.
- `get_event_odds` KXTRUTHSOCIALD-26DEC10: 8 buckets; rules; close 12-11 04:59Z; event updated 12-10 01:00Z.
- `get_market_orderbook` KXTRUTHSOCIAL-26DEC12-T160: NO 0.91 × 805.24; YES bids 0.01-0.08.
- `get_market` KXTRUTHSOCIAL-26DEC05-B69 (**yes**, vol 32,888), -T160 (no, vol 29,597), -B89, -B109, -B129, -B149 (all no).
- `get_market` KXTSAD-26DEC08-T1900000 (**yes**), KXTSAD-26DEC09-T2100000 (no), KXTRUTHSOCIALD-26DEC09-T5 (no).
- `get_event_odds` KXSUEZWEEKLY-26DEC13: IMF PortWatch source; close 12-15 15:00Z, exp 21:00Z; tail queue sizes as
  quoted above.
- `search_markets`: "Elon Musk tweets this week", "Musk number of posts on X", "Trump Truth Social posts this week",
  "box office opening weekend", "App Store top free app ranking", "Spotify daily streams", "Suez Canal transit calls
  this week", "YouTube daily views MrBeast".

Web:
- [TechCrunch, "Elon Musk tweets so much people bet over $1M weekly…" (2025-01-14)](https://techcrunch.com/2025/01/14/elon-musk-tweets-so-much-people-bet-over-1m-weekly-to-guess-how-many-posts)
  — Polymarket (not Kalshi) runs weekly Musk post-count brackets: 25-post buckets from 300 to 550+, more than $1.9M in one
  week's volume, "routinely" above $1M. Traders project the count from the running pace ("50 per day, on pace to hit 350").
  It does not discuss tail pricing.
- [Pythia newsletter, Musk tweet count](https://pythia.beehiiv.com/p/new-post-22f4) — the 180-199 bucket went from a tail
  to 86% (+60pp) in the final days as the count accrued, with $165K traded in a day. Promotional source, and it gives no
  calibration data.
- [OddsShopper, Trump Truth Social post markets](https://www.oddsshopper.com/articles/prediction-markets/trump-truth-social-posts)
  — a partial tally is a floor and the rules define what counts. It gives no counts or volumes.
- Not opened (blocked): Roll Call Factbase (permission not granted). Keyless access, latency and the running count are
  therefore unverified. Also not opened: the IMF PortWatch publication cadence (unverified).

Fund data (read-only): data/snaps 2026-12-09 and 2026-12-10 (77 frames); data/episodes/*/steps.jsonl.gz;
data/meta/settled.json; config/fund.json `series_by_pod` and `fees`; strategies/p7_events/p7_rt_wing_maker.py
(KXRT scope); research/ideas/MAKER-004.md (TSA), MACRO-004.md (AAA gas).
