---
id: CROSSTENOR-607
title: Hormuz traffic - the year-end "7-day average above 60" ladder (KXHORMUZAVG-27JAN01-A60) is floored at 1c while the same-rule, wider-window NORM market (KXHORMUZNORM-26MAR17-B270101) trades at 0.3c; a nested-window lock worth +0.61c a contract, dust at the fund's loss cap (one-shot probe, no strategy claimed)
family: crosstenor
desk: P7
mandate: P7
author: "researcher (crosstenor direction, subagent of Head of Research)"
status: open
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Two Kalshi markets resolve on the same IMF PortWatch series with the same threshold and the same end date, but different start dates, so one window contains the other:
- `KXHORMUZNORM-26MAR17-B270101`: "7-day moving average of transit calls through the Strait of Hormuz as reported by the IMF PortWatch is **above 60 after Issuance and before January 1, 2027 (ET)**" (Issuance = the market's open, 2026-03-17 14:00Z per the ledger's `open` field).
- `KXHORMUZAVG-27JAN01-A60`: the same sentence with "**after July 6, 2026** and before Jan 1, 2027 (ET)" (open 2026-07-09 01:00Z).

Any path that makes AVG-A60 resolve Yes also makes NORM-B270101 resolve Yes, so P(NORM) >= P(AVG-A60). The books show the opposite order: NORM YES asks 0.3c, AVG-A60 YES bids 1c. Buying NORM YES and buying AVG-A60 NO pays at least $1 in every state for a cost of 0.993, i.e. a gross +0.7c a contract (+0.61c net of taker fees). It is the only crossing in the 8 bound families I scanned across the whole KXHORMUZ* set (below); I claim nothing beyond it. **At the fund's own loss cap it is worth about $3 and the only thing it can teach is whether Kalshi resolves nested windows consistently, so it is a one-order probe, not a bot.**

## Mechanism (why the edge exists and who is on the other side)
- **A tick floor, observed in the ledger.** `data/snaps` carries `tick` 0.01 for AVG-A60 and 0.001 for NORM-B270101. A series quoted in whole cents cannot show a YES price under 1c, so a market worth about 0.2-0.3c has its YES bid at 1c. The connector orderbook (08:22Z) shows exactly that: AVG-A60 `yes_dollars` has one level, 0.0100 x 3,697.84, while NORM-B270101 has YES bids at 0.001 (101,369) and 0.002 (125,033). The "other side" of the lock is whoever rests the 1c YES bid on AVG (the longshot buyer paying 1c for a 0.2-0.3c ticket) and whoever sells NORM YES at 0.3c.
- **Both sides are active (observed in frames, with the caveat below).** NORM's YES ask depth at 0.003 fell from 64,648 (12-21 20:14Z) to 18,062 (12-22 05:27Z) over six frame-to-frame steps (about 46,600 contracts bought or withdrawn); AVG-A60's 1c bid fell from 6,837.85 to 3,697.84 between the 06:59Z and 07:30Z frames (3,140 sold into or withdrawn; script `S2`). Frame depth cannot tell a take from a cancel, so this shows the quotes move, not who trades. The episode tape (only the last 6-22 min before each step, so a lower bound) also holds two NORM-B270101 YES takes at 0.003, 500 and 5,009 contracts at 05:22-05:24Z on 12-21. Nobody in the ledger ever held either leg.
- **Why it persists (partly unverified).** The two series have different quoters (AVG OI 33,666, NORM-B270101 OI 1,379,995) and the gap is 0.7c and the exit costs both spreads (mark-to-bid below); whether that is why no one has closed it is my inference, not an observation. I cannot see who the participants are (no maker identities in the tape), and I cannot rule out that the real reason it persists is a rules or settlement-timing difference I cannot read from the rule text (Risks).
- **Same family, different object.** CROSSTENOR-603/604/605 and BARRIER-504 never touched KXHORMUZ*; BARRIER-504's window-nesting scan (225 frames) covered price series, and `p8-bucket-threshold-identity` checked only the HORMUZMAX complete set. This is a window-nesting identity (terminal "ever" markets over two different start dates), the same logic as BARRIER-504 applied to a family it did not list.

## Markets and data
- Legs: `K:KXHORMUZNORM-26MAR17-B270101` (YES) and `K:KXHORMUZAVG-27JAN01-A60` (NO). Both `fee` = ["k", 1.0, 0] in the frames: taker only, multiplier 1.0, no maker fee. P7's mandate (`fund/pods.json`) names Hormuz traffic; `config universe.series_by_pod.P7` lists `KXHORMUZWEEKLY`/`KXHORMUZPEAK`/`KXMAXSHIPSHORMUZ` and `series_prefixes_by_pod.P7` = `KXHORMUZ`, so the engine records NORM, AVG, WEEKLY, PEAK, MAX and ZERO.
- **Frames that exist (counted by `crosstenor-607-hormuz-bounds-2026-12-22.py`):** `data/snaps` = 111 frames (2026-12-19 23:36Z to 2026-12-22 08:02Z). NORM-B270101 is in every frame; **AVG-A60 first appears in the 12-21 13:35Z frame, so both legs are quoted in 37 consecutive frames** (12-21 13:35Z to 12-22 08:02Z). Fields used: `yb, ya, ybs, yas, tick, fee, strike`. NO sizes are derived from the YES side (snaps keep no `nbs/nas`).
- Live check by the connector (`get_market` + `get_market_orderbook`, fetched 2026-12-22 08:21-08:22Z), not just the frame: AVG-A60 YES bid 0.01 x 3,697.84, YES ask 0.02 x 2,355.61 (NO bids to 0.98); NORM-B270101 YES ask 0.003 x 18,062.08 (NO bid 0.997 x 18,062.08), YES bid 0.002 x 125,032.84. The summary and depth books agree here (LESSONS P8-01 was a depth/summary disagreement).
- Dates: NORM-B270101 `close_time` 2027-01-05T14:59Z, `expected_expiration_time` 2027-01-01T15:00Z. AVG-A60 `close_time` 2027-01-05T13:59Z, **`expected_expiration_time` 2027-04-05T14:00Z**, so the AVG leg may not settle until April (Risks).
- Rules text read: from the connector (08:21Z) and `data/meta/rules.json`; both agree, word for word as quoted above. Both name `IMF PortWatch`, a 7-day moving average, "above 60", and "before Jan 1, 2027 (ET)".
- Clock: slow (30 min). The relationship is a standing quote pair, not a flow event; the 37 frames repeat one quote (AVG bid size 6,837.85 unchanged 35 frames).

## Expected edge net of fees and spread, and capacity
Per contract: cost = NORM ask 0.003 + AVG NO ask (1 - 0.01) 0.99 = 0.993; payoff >= $1 if the nesting holds; gross **0.7c**. Fee per leg `ceil(0.07*C*P*(1-P))` to the cent (`engine/fees.py`), computed by the script (S1):

| lots C | cost | gross | fees (NORM leg + AVG NO leg) | net | net per contract |
|---|---|---|---|---|---|
| 1 | $0.99 | $0.01 | $0.01 + $0.01 | -$0.01 | -1.30c (1c minimum fee per leg) |
| 100 | $99.30 | $0.70 | $0.03 + $0.07 | $0.60 | 0.600c |
| **503** | **$499.48** | **$3.52** | **$0.11 + $0.35** | **$3.06** | **0.609c** |
| 1,848 | $1,835.06 | $12.94 | $0.39 + $1.29 | $11.26 | 0.609c |
| 3,418 | $3,394.07 | $23.93 | $0.72 + $2.37 | $20.84 | 0.610c |

- **Capacity at the fund: set by the loss cap, not the book.** FUND.md section 5: worst-case loss <= 0.5% of a $100k desk = $500 per market. `fund/subjects.py min_payout` treats legs from different series as independent markets (read the tail of the function, lines 100-215; the same-number-line branch needs one series), so the pair's "worst-case loss" is the full cost 0.993 per lot: **503 lots, net $3.06**. The book allows more (the 50% fill fraction of the displayed 3,697.84 is 1,848 lots, $11.26; before 07:30Z it was 3,418 lots, $20.84) but the engine would reject it. Lifetime ceiling: one expiry, so $3-21 in total. Do not size up on the strength of this.
- **Break-even failure rate:** if the nesting fails (AVG Yes, NORM No) the pair loses 0.993; EV >= 0 needs P(fail) <= 0.0061/(0.0061+0.993) = **0.61%**. I have no way to put a number below that (see kill K1).
- **Ledger mark:** the fund marks longs at the best bid (FUND.md section 5). On entry the AVG NO leg marks at 1 - 0.02 = 0.98 against 0.99 paid and NORM YES at 0.002 against 0.003, **-1.1c a contract before fees (about -$5.5 at 503 lots)** until the settlement credits +0.7c. A PM watching bot P&L will see a loser for 10 days to 3.5 months; the position must not be exited early (exit costs both spreads).
- Not claimed: any unhedged version (selling AVG YES alone at 1c against a 0.2-0.3c fair) is a favourite-longshot bet with no identity under it and is not part of this idea.

## Kill condition (pre-declared)
- **K0 (entry, every tick before the order):** re-read `rules_primary` of both markets. Enter only if both still read exactly as quoted above (same series, "above 60", both "before Jan 1, 2027 (ET)", NORM "after Issuance", AVG "after July 6, 2026") and `yb(AVG-A60) - ya(NORM-B270101) >= 0.005` with at least 200 displayed on each leg (so the 50% fill fraction gives >= 100 lots, below which the 1c minimum fee eats the edge). Cap 503 lots a leg. Any rule-text change = no entry, status killed.
- **K1 (the test, falsifiable):** this is one settlement, so the idea is judged on one question: **do both legs settle consistently?** Check at 2027-01-06 and at every tick until the hard stop 2027-04-06 (AVG `expected_expiration_time` 2027-04-05). **Kill (status killed, post-mortem in LESSONS) if AVG-A60 settles Yes while NORM-B270101 settles No, or if the two legs' settlement values come from different PortWatch vintages.** If both pay as the identity says, record "VERIFIED at one settlement; no rate claimed" and do not scale: n = 1 cannot bound the failure rate below 95% and the break-even is 0.61%.
- **K2 (not reachable):** if by 2026-12-26 the AVG 1c bid is gone (size 0) or `yb - ya` < 0.005 in the latest frame and no fill happened, set `killed: closed before fill`. No statistical kill is defined because there is no repeatable sample; the dollar stake is capped by section 5.
- Re-open scan (for the other 7 families): re-run the script on >= 200 further frames that include the weekly events of 12-28 and 01-04. Re-open another Hormuz relation only if >= 5 distinct (not repeated-quote) frames show a net > 0 exact-identity lock other than this pair with >= 100 lots on both legs.

## Risks and failure modes
- **Rules or timing mismatch I cannot see (LESSONS P8-02, "before calling legs a lock, prove one measured quantity, distinct strikes, one settlement source and one rules date").** Rule text is identical bar the start date, but NORM's `expected_expiration_time` is 2027-01-01 and AVG's is 2027-04-05: different determination dates may mean different PortWatch vintages (PortWatch updates weekly and revises; datahub notes the copy lags about six days), and "Issuance" is read as 2026-03-17 from the `open` field, not from a rules sentence. A 0.7c gross against a 0.99 loss is why the break-even failure rate is 0.61%.
- **Paper ledger cannot falsify most locks (LESSONS "A complete lock ... always settles as a win"):** here it can, because the legs are two different markets and the failure state (AVG Yes, NORM No) is observable. I did not count 37 frames as 37 observations: they are one standing quote (n = 1).
- **Mark-to-bid drawdown and a settlement that may take until April (LESSONS "A kill test the fund cannot reach"):** hence the hard stop 2027-04-06 and the -1.1c/ct entry mark stated up front. 503 lots at -1.1c is about 0.05% of the $10,000 bot slot the position would sit in.
- **Quote staleness (LESSONS "Fills are stamped at tick start while quotes are fetched over 91-121 s"):** both books were re-read live at 08:21-08:22Z and agree with the 08:02Z frame; a taker order should be sized on the live depth, and the broker fills at most 50% of the displayed size per tick.
- **Dust:** $3.06 at the cap. This idea's value is a clean one-shot test of nested-window resolution; it must not displace a desk's attention from a measured edge.
- **Not the same as an unhedged tick-floor sale.** If a bot drops the NORM leg it has a longshot bet, not a lock.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_market KXHORMUZAVG-27JAN01-A60` (fetched 2026-12-22T08:21:17Z) - rules_primary "above 60 after July 6, 2026 and before Jan 1, 2027 (ET)"; YES bid 0.01 x 3,697.84, ask 0.02 x 2,355.61; OI 33,666.09; close 2027-01-05T13:59Z; expected expiration 2027-04-05T14:00Z.
- Kalshi connector `get_market KXHORMUZNORM-26MAR17-B270101` (same minute) - rules_primary "above 60 after Issuance and before January 1, 2027 (ET)"; YES bid 0.002 x 125,032.84, ask 0.003 x 18,062.08; OI 1,379,995.25; expected expiration 2027-01-01T15:00Z.
- Kalshi connector `get_market_orderbook` for both tickers (08:22Z) - AVG YES side has one level, 0.0100 x 3,697.84; NORM YES bids 0.001 x 101,369.17 and 0.002 x 125,032.84 (sub-cent ticks); NORM NO bids to 0.997 x 18,062.08.
- Kalshi connector `get_market KXHORMUZWEEKLY-26DEC27-T21`, `KXHORMUZPEAK-26DEC27-T6` (08:22Z) - "summing daily counts from Dec 21 to Dec 27" and "highest single-day count" from the same IMF PortWatch series (basis of the weekly/peak bounds that came out clean).
- Kalshi connector `get_market KXHORMUZAVG-28JAN01-A60` and `KXHORMUZNORM-26MAR17-B280101` (08:24Z) - the 2028 pair is in order (AVG 0.11/0.21, NORM 0.30/0.31), no lock there.
- [DataHub: Daily Ship Transits through 28 Maritime Chokepoints](https://datahub.io/core/shipping-chokepoints) - data is IMF PortWatch (IMF / Oxford), a transit is an AIS boundary crossing counted again only after 48 h, PortWatch updates weekly (copy lags about six days); IMF terms govern reuse and bulk scraping needs IMF permission.
- [Al Jazeera, "How a 95 percent drop in Hormuz traffic changed global shipping"](https://www.aljazeera.com/news/2026/08/27/how-a-95-percent-drop-in-hormuz-traffic-changed-global-shipping) - about 100 ships a day before the war, about 5 a day after the 2026-03-02 closure, 20 a day after the 06-17 interim deal, back to 5 after 07-14: the page does not name PortWatch for these counts; used only for scale (a 7-day average above 60 is a return to roughly 60% of normal), not for any price.
- Repo: `data/snaps/*` (111 frames), `data/meta/rules.json` (rule text), `data/episodes/*/steps.jsonl.gz` (tape), `engine/fees.py`, `fund/subjects.py`, `fund/risk.py` (`MAX_MARKET_LOSS_FRAC` 0.005). Script and output: `research/notes/crosstenor-607-hormuz-bounds-2026-12-22.py` / `.out.txt`.

## Review (source check, 2026-12-22, Head of Research, bell D)
**VERIFIED WITH CORRECTIONS.** I re-read both markets through the connector at 08:40Z (`get_market`).
- `KXHORMUZAVG-27JAN01-A60`: rule "7-day moving average of transit calls through the Strait of Hormuz as reported by the IMF PortWatch is above 60 after July 6, 2026 and before Jan 1, 2027 (ET)"; YES bid 0.01 x 3,697.84, ask 0.02 x 2,355.61; close 2027-01-05, expiry 2027-04-05.
- `KXHORMUZNORM-26MAR17-B270101`: same sentence with "after Issuance and before January 1, 2027 (ET)"; YES ask 0.003 x 18,062.08, bid 0.002; OI 1,379,995; expiry 2027-01-01.
- Nesting is confirmed at the rule-text level: the AVG window (from 2026-07-06) lies inside the NORM window (from issuance, event id 26MAR17), same series, same end. Buy NORM YES at 0.003 plus AVG NO at 0.99 (1 - 0.01 bid) costs 0.993 and pays at least 1.00 unless Kalshi resolves the two off different data vintages or reads "Issuance" as a date after 2026-07-06. The researcher's headline stands.
- Correction: "Issuance" is not defined in the rule text I read; 2026-03-17 is inferred from the event id only. That is the one open reading, and it is the whole risk (a loss of 0.993 per lot against a gain of 0.007).
- Fee note: at one taker order per leg the ceil(0.07CP(1-P)) fee on 500 lots is 1c per leg, so net may be slightly better than the researcher's 0.61c a lot; either way the pot is a few dollars. n = 1 expiry. Not a P&L driver. Status stays `open`; P7 may take it only as a one-order probe and must not exit early (bid-marked longs show about -1.1c until expiry).

## Result (2026-12-28)
Status stays `open` (K1, the settlement test, cannot be scored before 2027-01-01 / 2027-04-05; K2's date passed unfired). From `research/notes/crosstenor-open-results-2026-12-28.py` / `.out.txt` / `.md`.
- **The K0 entry condition** (`yb(AVG-A60) - ya(NORM-B270101) >= 0.005`, 200+ displayed on each leg) was true in **211 of the 303 frames** in which AVG-A60 is recorded, from 12-21 13:35Z to 12-27 18:57Z (AVG YES bid 0.01 x 3,617 to 15,368; NORM ask 0.003 then 0.001-0.004). **No fill exists on either leg** (0 lines in `data/fills`): nobody ever held it; the paper ledger had no mark to show.
- **K2 did not fire on its date:** the last frame on or before 12-26 23:59Z (23:58Z) shows the AVG bid 0.01 x 15,093 and the NORM ask 0.003, yb - ya = 0.007 >= 0.005.
- **Since 12-27 18:57Z (29.8 h to the last frame at 12-29 00:43Z) AVG-A60 has no YES bid** (the market itself was last recorded in a frame at 12-28 19:05Z; frames drop markets with no volume), so its NO, the leg that makes the lock, is not offered, while the NORM ask fell to 0.001. The idea is moot unless a bid returns; the stake was never more than about $3.
- Neither market has resolved (NORM expires 2027-01-01, AVG 2027-04-05); the failure state (AVG Yes with NORM No) cannot be seen yet. The Hormuz weekly totals (15-27 calls a week in the finalised weeks) put a 7-day moving average of 60 far away, which makes NO the near-certain outcome on both legs but says nothing about data vintages. **Due:** 2027-01-06 (first look), hard stop 2027-04-06.
- Not verified: no connector read (the "Issuance" reading, 2026-03-17, is still inferred from the event id).
