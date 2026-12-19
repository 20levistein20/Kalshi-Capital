# P1: KXGGWINNER census (Golden Globes per-category winners), 2026-12-15 ~03:00 UTC. P1 researcher

**Question.** Can the Golden Globe winner markets replace P1-04 as a maker-NO tail subject? **Verdict: SHELVE.**

## 1. Supply
- **28 mutually exclusive `KXGGWINNER-<CAT>27` categories**, found with `search_markets`. All 9 events pulled live with
  `get_event_odds` (02:52–02:53Z) had exactly 7 legs (6 nominees plus "Tie"), so the series has about 196 legs.
- **The snapshot is not a full list.** `data/snaps/2026-12-15/0222.json.gz` (`ts`/`ok`/`markets`) holds only **43
  KXGGWINNER legs in 17 events**, because snaps keep vol24 > 0 only (as P7 found, `pods/P7/NOTES.md` 12-13). The union of
  all 214 snap files gives 120 legs in 28 events.
- **The table.** Every leg at 3–20c YES (mid, or the ask if there is no bid). Quotes are live for the 9 pulled events and
  the latest snap for the other 19. Never-traded legs in those 19 are missing, so **57 is a floor**.

| Leg | YES bid/ask | NO bid/ask | Top depth (YES bid / YES ask) | Vol / 24h | OI | Source |
|---|---|---|---|---|---|---|
| DRA27-POS | 0.06/0.07 | 0.93/0.94 | 794 / 52 | 5036 / 0 | 4541 | live |
| CACTR27-ZEN | –/0.04 | 0.96/– | 0 / 3 | 1869 / 0 | 1746 | live |
| CACTR27-INAV | 0.13/0.17 | 0.83/0.87 | 1 / 5 | 4750 / 0 | 3826 | live |
| COM27-PRO | 0.06/0.09 | 0.91/0.94 | 55 / 3 | 4062 / 1 | 4060 | live |
| COM27-IPLA | –/0.05 | 0.95/– | 0 / 2 | 5916 / 187 | 4916 | live |
| COM27-DEB | 0.06/0.07 | 0.93/0.94 | 20 / 1 | 11773 / 629 | 8493 | live |
| ANI27-COY | 0.01/0.05 | 0.95/0.99 | 200 / 178 | 29 / 0 | 29 | live |
| ANI27-TAN | –/0.05 | 0.95/– | 0 / 200 | 733 / 0 | 635 | live |
| ANI27-RAY | –/0.04 | 0.96/– | 0 / 4 | 648 / 0 | 550 | live |
| SCR27-WIL | 0.13/0.17 | 0.83/0.87 | 0.1 / 1 | 7223 / 312 | 5414 | live |
| SCR27-POS | 0.07/0.08 | 0.92/0.93 | 231 / 0.4 | 1256 / 613 | 1236 | live |
| SCR27-ALL | 0.01/0.05 | 0.95/0.99 | 220 / 2 | 861 / 363 | 831 | live |
| SACTO27-TIE | –/0.03 | 0.97/– | 0 / 2 | 0 / 0 | 0 | live |
| SACTO27-SROC | 0.02/0.08 | 0.92/0.98 | 20 / 5 | 144 / 0 | 144 | live |
| SACTO27-JLEG | 0.08/0.12 | 0.88/0.92 | 4 / 5 | 7136 / 0 | 6006 | live |
| SACTO27-ENOR | –/0.04 | 0.96/– | 0 / 2995 | 5995 / 0 | 5215 | live |
| SACTR27-TIE | –/0.05 | 0.95/– | 0 / 562 | 0 / 0 | 0 | live |
| SACTR27-SMOR | 0.06/0.11 | 0.89/0.94 | 11 / 179 | 781 / 26 | 779 | live |
| SACTR27-SHUL | 0.02/0.06 | 0.94/0.98 | 9638 / 3 | 363 / 362 | 363 | live |
| DACTO27-SSTA | –/0.03 | 0.97/– | 0 / 396 | 1370 / 0 | 1370 | live |
| DACTO27-RPAT | –/0.03 | 0.97/– | 0 / 1 | 1460 / 0 | 1460 | live |
| DACTO27-PPAS | –/0.04 | 0.96/– | 0 / 305 | 1589 / 0 | 1589 | live |
| DACTO27-MDAM | 0.18/0.21 | 0.79/0.82 | 19 / 70 | 6952 / 0 | 4536 | live |
| DACTO27-JOH | –/0.09 | 0.91/– | 0 / 434 | 2356 / 0 | 2218 | live |
| CACTO27-AIPP | 0.09/0.14 | 0.86/0.91 | 9 / 5 | 9676 / 115 | 6180 | snap 12-15/0222 |
| CACTO27-TCRU | 0.02/0.05 | 0.95/0.98 | 968 / 29 | 11763 / 21 | 8083 | snap 12-15/0222 |
| DACTR27-SHUL | 0.12/0.20 | 0.80/0.88 | 2 / 1 | 1448 / 88 | 1227 | snap 12-15/0222 |
| TVCOM27-HAC | 0.12/0.19 | 0.81/0.88 | 20 / 215 | 1059 / 2 | 781 | snap 12-15/0222 |
| TVCACTO27-JSUD | –/0.08 | 0.92/– | 0 / 20 | 1528 / 0 | 733 | snap 12-15/0222 |
| TVCACTO27-EHAW | 0.01/0.05 | 0.95/0.99 | 0 / 22 | 3 / 3 | 3 | snap 12-15/0222 |
| TVSACTR27-LCAR | 0.10/0.14 | 0.86/0.90 | 99 / 273 | 10000 / 1 | 6844 | snap 12-15/0122 |
| BOX27-OBS | 0.11/0.19 | 0.81/0.89 | 5 / 16 | 273 / 24 | 273 | snap 12-14/0510 |
| TVSACTO27-CMEL | 0.02/0.09 | 0.91/0.98 | 200 / 1 | 230 / 15 | 230 | snap 12-14/0510 |
| SONG27-THI / YOU / THE / WHE | 0.08/0.14 · 0.05/0.10 · 0.01/0.05 · 0.01/0.05 | 0.86/0.92 · 0.90/0.95 · 0.95/0.99 · 0.95/0.99 | 1/205 · 20/200 · 95/2.5 · 95/2.5 | 306/206 · 211/5 · 5/5 · 5/5 | 306·205·5·5 | snap 12-14/0037 |
| POD27-LAS | 0.11/0.18 | 0.82/0.89 | 1 / 1 | 189 / 52 | 189 | snap 12-13/2035 |
| NEL27-TIE | –/0.03 | 0.97/– | 0 / 829 | 10 / 10 | 10 | snap 12-13/2135 |
| TVLACTO27-JBEL | –/0.05 | 0.95/– | 0 / 1 | 323 / 1 | 322 | snap 12-13/1733 |
| NEL27-ALL / FAT / FJO / MIN | 0.03/0.13 · 0.01/0.07 · 0.01/0.11 · 0.01/0.06 | 0.87/0.97 · 0.93/0.99 · 0.89/0.99 · 0.94/0.99 | 200/205 · 96/2 · 300/200 · 96/1.9 | ≤6 each | 5 each | snap 12-11/1641 |
| DACTR27-VEIF | 0.06/0.08 | 0.92/0.94 | 25 / 15 | 13811 / 0 | 8451 | snap 12-11/1641 |
| TVCACTR27-AEDE / HWAD / LKUD / TFEY | –/0.07 · –/0.04 · –/0.06 · –/0.04 | 0.93 · 0.96 · 0.94 · 0.96 /– | 0/1 · 0/411 · 0/200 · 0/1 | 51/0 · 0/0 · 62/11 · 0/0 | 51·0·62·0 | snap 12-11/1641 |
| TVLACTR27-CMUL / SPID | –/0.09 · –/0.10 | 0.91 · 0.90 /– | 0/200 · 0/200 | 794/1 · 850/21 | 794·814 | snap 12-11 |
| TVSACTR27-MPFE / AJAN | –/0.08 · –/0.05 | 0.92 · 0.95 /– | 0/200 · 0/1 | 3079/93 · 3226/34 | 2856·2918 | snap 12-11 / 12-09 |
| BOX27-THE | 0.16/0.24 | 0.76/0.84 | 3 / 1 | 86 / 86 | 86 | snap 12-11/1641 |
| TVDRA27-DIP / FUR | 0.04/0.11 · 0.05/0.14 | 0.89/0.96 · 0.86/0.95 | 220/19 · 20/200 | 1981/33 · 426/33 | 890·426 | snap 12-10 |
| TVSACTO27-JLOW | 0.02/0.11 | 0.89/0.98 | 200 / 179 | 28 / 28 | 28 | snap 12-10/2154 |

- **Most legs barely trade:** **17 of the 24 live in-band legs had 24 h volume < 2 contracts.**
- **The NO-bid queue is usually 1–5 lots.** Many legs have no YES bid at all.
- **Spot-check: 7 of 7 legs match snap 0222 exactly**.
  - `get_market_orderbook`: CACTO27-AIPP (YES .09×9 / NO .86×5), DACTR27-SHUL (.12×2 / .80×1),
    TVCOM27-HAC (.12×20 / .81×215.25), COM27-DEB (.06×20 / .93×1) and SACTR27-SMOR (.06×11.46 / .89×179.37).
  - `get_event_odds`: SCR27-WIL and SCR27-POS.
  - Nothing moved in 30 minutes.

## 2. Clock
- **The ceremony is Sunday 10 January 2027, not the 11th.**
  - Rules text (9 events, plus `get_market` on AIPP): *"The 84th Golden Globe Awards are expected to be held on January
    10, 2027."* Primary rule: *"If <nominee> wins a Golden Globe for <category> at the 84th Golden Globe Awards, then the
    market resolves to Yes."*
  - Start time: [CBS/Paramount press](https://www.paramountpressexpress.com/cbs-entertainment/shows/84th-annual-golden-globes/)
    gives *"Sunday, Jan. 10, 2027, (7:30-10:30 PM, live ET/4:30-7:30 PM, live PT)"*, and
    [CBS News](https://www.cbsnews.com/news/2027-golden-globes-nominations-what-to-know/) agrees. That is
    **2027-01-11 00:30 UTC**.
- **Kalshi's dates do not mark the reveal.** Every leg has `expected_expiration_time` 2027-01-11T04:59Z (4 h 29 m after the
  start) and `close_time` **2028-01-10T15:00Z**, a one-year placeholder. This is the KXGAMEAWARDS pattern that retired
  P1-01, so `close`-based guards never fire. KXGGCOUNT closes 2027-01-17.
- **Winners come out one by one over 3 h.**
- **Required pull:**
  - no new quotes after 2027-01-09T22:30Z;
  - **every quote cancelled by 2027-01-10T22:30Z** (start − 2 h, which is 4 slow ticks);
  - the gate asserts both.

## 3. Fees
- **No maker fee.** The source is the series metadata, not the fee-schedule PDF:
  - `data/cache/kalshi_series.json` has KXGGWINNER `"f": "quadratic", "m": 1.0`;
  - `engine/adapters/kalshi.py:110` charges a maker fee only if `fee_type` contains "maker";
  - every snap leg carries `fee ['k', 1.0, 0]`;
  - KXGGWINNER is not in `config/fund.json` `maker_series`.
- **Taker exits** cost `ceil(0.07·C·P·(1−P))`: about 0.33c per contract at 95c.

## 4. Outside reference
Opened: Hard Rock Bet, Dec 10 ([hardrock.bet](https://www.hardrock.bet/news/2027-golden-globes-odds-nolan-malkovich-and-moore-among-betting-favorites/))
and BetOnline via Gambling911, Dec 7 ([gambling911](https://gambling911.com/node/83811)).
- Overrounds are 1.19–1.28. "prop" is proportional de-vig (generous to longshots); "pow" is power de-vig (harsh on them).
- Kalshi mids are live.
- **The books are 5–8 days stale.** NEL27 was left out because LAB moved from about .34 to .69 over that time.

| Leg | Kalshi YES bid/ask (mid) | HRB prop / pow | BetOnline prop / pow | Kalshi vs outside |
|---|---|---|---|---|
| DRA27-POS | .06/.07 (6.5) | 7.4 / 5.6 | 8.0 / 5.7 | inside the range |
| DRA27-ALL | .02/.03 (2.5) | 6.2 / 4.6 | 4.7 / 2.9 | below |
| COM27-PRO | .06/.09 (7.5) | 8.7 / 6.4 | 7.2 / 5.5 | inside; +1–2c over pow |
| CACTO27-AIPP | .09/.14 (11.5) | 10.9 / 6.3 | 13.3 / 8.7 | inside; +3–5c over pow |
| CACTR27-INAV | .13/.17 (15) | 13.5 / 9.2 | 16.0 / 10.9 | inside; +4–6c over pow |
| CACTR27-OWIL | .01/.04 (2.5) | 8.1 / 4.7 | 6.7 / 3.3 | below |
| DACTR27-SHUL | .12/.20 (16) | 24.3 / 21.5 | 22.8 / 20.9 | below by 5–8c |
| DACTO27-MDAM | .18/.21 (19.5) | 19.8 / 16.4 | 19.9 / 16.2 | inside; +3c over pow |
| DIR27-MMCD | .01/.02 (1.5) | 4.6 / 2.5 | 4.7 / 2.4 | below |
| SACTO27-JLEG | .08/.12 (10) | – | 16.8 / 16.4 | below by 6c |
| SACTO27-SROC | .02/.08 (5) | – | 7.2 / 6.2 | below |
| SACTR27-SMOR | .06/.11 (8.5) | – | 10.5 / 9.4 | below |
| ANI27-TOY | –/.02 | 11.5 / 6.6 | – | below |

**Kalshi longshot YES is not above the outside reference.**
- No leg is above every book's prop de-vig, and 8 of 13 are below even pow.
- Only AIPP, INAV, MDAM and PRO look rich (+1–6c), and only against pow on stale odds, inside 3–5c spreads.

## 5. Published FLB evidence (opened)
- **Bürgi, Deng & Whelan, *Makers and Takers* (UCD WP25/19, Sept 2025)** ([pdf](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)):
  - *"they display a clear favorite–longshot bias: low-price contracts win far less often than required to break even"*.
  - *"The average return on contracts for Makers was -11.99% while for Takers it was -31.46%."*
  - Entertainment, Table 8: price coefficient 0.020 (SE 0.012, **n.s.**), N 25,541.
  - *"the ψ are smaller for politics and entertainment."*
- **Woodcock, The Conversation, 2017** ([link](https://theconversation.com/how-predictable-are-the-oscars-more-than-you-might-think-73191)):
  - *"Across the six major categories since 2004, over 82% of the awards have gone to the bookmakers' favourite."*
  - This is descriptive, not a calibration study.
- No Globes-specific study found.

## 6. Capacity and honesty
- **28 code subjects** (`E:KXGGWINNER-<CAT>27`), but **one night**, linked by sweeps: The Odyssey runs through
  DRA/DIR/DACTO/SACTO/SACTR/SCORE, and Wild Horse Nine through COM/CACTO/SCR/SACTO/DIR.
- **P7 overlap.** P7-07 holds NO on KXGGCOUNT ODY-2 (102), ODY-3 (100) and WHN-2 (102) (`data/accounts/P7-07.json`).
  A P1 NO on MDAM/SMOR/JLEG/SROC/SCR-WIL/MMCD loses in the same sweep, and the subject caps cannot see it.
- **21-day test seated Dec 16: 0 settlements by Jan 6.**
- **Contracts per leg:** 0.5% × $5k–$10k = $25–$50 worst case, so **26–60 NO contracts at .83–.95**. Fills, not caps,
  are the limit.
- **Best case:** about 40 legs × 40 contracts × 2c ≈ **$30**, from one correlated draw.
- **50 settled trades: no.** The ceiling is about 57 thin legs, all on one date.

## Verdict
**SHELVE.**
- **Strongest reason:** everything settles on one night (2027-01-11 00:30Z). A 21-day test seated now settles nothing,
  and afterwards it gives one correlated draw of at most about 57 thin legs, never 50 independent settled trades.
- **There is also no measured mispricing:** two sportsbooks price these longshots at or above Kalshi, and BDW find no
  significant entertainment FLB.
- **Any future multi-ceremony awards idea must:**
  - hard-pull at 2027-01-10T22:30Z;
  - exclude P7-07's film legs.
