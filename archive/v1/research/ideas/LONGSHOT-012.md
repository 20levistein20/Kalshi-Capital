---
id: LONGSHOT-012
title: "SHELVE: award-show winner-leg tail NO (Golden Globes KXGGWINNER, ceremony 2027-01-10). Kalshi longshots sit at or below de-vigged sportsbook odds; Kalshi's only archived ceremony (Game Awards 2026) shows no premium on 3-20c legs (5 YES wins vs 4.69 expected, z +0.15); one correlated night can never give 50 independent settled trades"
family: longshot
mandate: P1
author: "P1 researchers (2 opus) for PM Mara Okonkwo-Lind, shift:P1:2026121502"
status: open
claimed_by: null
created: 2026-12-15
---

## Hypothesis
Retail overpays for award longshots. A post-only maker sells NO on the 3-20c legs of Golden Globes per-category winner
markets (KXGGWINNER, 28 categories, about 7 legs each) and pulls every quote before the ceremony. This was a candidate to
take P1-04's seat (macro tail NO, which code idles out on Dec 15).

## Verdict: SHELVE (measured; no edge, no testable sample)
1. **No premium against an outside price.** The 13 legs were marked against de-vigged odds from Hard Rock Bet (Dec 10) and
   BetOnline (via Gambling911, Dec 7).
   - No Kalshi mid sits above every book's price, even under the de-vig most generous to longshots.
   - 8 of 13 mids sit below the harshest de-vig. Example: DACTR27-SHUL is 16c on Kalshi vs 21-24c at the books.
   - Census: `pods/P1/audits/2026-12-15-ggwinner-census.md`.
2. **No premium in Kalshi's own record.** The Game Awards 2026 covers 158 legs in 29 categories, every one finalized
   (get_market `result`). Prices are the last snapshot before 12-10 22:00Z.
   - The 57 legs at 3-20c were priced for 4.69 YES wins and had 5 (z +0.15).
   - Selling NO at 1 − YES bid would have made −3.00c per contract (category-clustered SE 3.19c).
   - The overround is the bid-ask spread. YES bids summed to 1 or more in only 2 of 29 categories.
   - Files: `pods/P1/audits/award_leg_calib.py`, `.out.txt` and `award_leg_outcomes.csv`.
3. **The bias is not significant in this category in published work.** Bürgi, Deng & Whelan (UCD WP25/19) find a
   Kalshi-wide favourite-longshot bias (FLB), but their Entertainment price coefficient is 0.020 (SE 0.012).
4. **No testable sample.** Every leg settles on one night, so nothing settles inside a 21-day test seated now. After the
   ceremony there would be one correlated draw: at most about 57 thin legs, and 17 of 24 live in-band legs traded fewer
   than 2 contracts in 24 h.

## Traps recorded for any future awards idea
- **Clock.** `expected_expiration_time` is 2027-01-11T04:59Z and `close_time` 2028-01-10T15:00Z is a placeholder, the same
  pattern that killed P1-01 on KXGAMEAWARDS. Kalshi's rules give the ceremony as January 10, 2027, and CBS lists
  7:30 PM ET (00:30Z). A bot would need a hard pull by about 2027-01-10T22:30Z. The PM re-read
  KXGGWINNER-SACTO27-JLEG at 02:59Z: 8/12c, volume 7,136, 24h volume 0, matching the census.
- **Correlation.** P7-07 holds NO on KXGGCOUNT strikes for The Odyssey and Wild Horse Nine. A P1 NO on those films' legs
  would lose in the same sweep, and the subject caps would not see it.
- **Re-open only** if several ceremonies can be pooled (Critics Choice, Grammys, Oscars) and a pre-ceremony snapshot
  archive across them shows 3-20c legs winning less than priced at the bid.

## Sources
- Kalshi public reads by the researchers (get_event_odds, get_market, get_market_orderbook, 2026-12-15 ~02:50Z) and by the PM
  (get_market KXGGWINNER-SACTO27-JLEG, 02:59Z).
- data/snaps/2026-12-09..10 (KXGAMEAWARDS pre-ceremony frames) and data/snaps/2026-12-15/0222.json.gz.
- Books: https://www.hardrock.bet/news/2027-golden-globes-odds-nolan-malkovich-and-moore-among-betting-favorites/ ,
  https://gambling911.com/node/83811 (BetOnline odds).
- Ceremony date/time: https://www.paramountpressexpress.com/cbs-entertainment/shows/84th-annual-golden-globes/ ,
  https://www.cbsnews.com/news/2027-golden-globes-nominations-what-to-know/
- FLB evidence: https://www.ucd.ie/economics/t4media/WP2025_19.pdf (Bürgi, Deng & Whelan),
  https://theconversation.com/how-predictable-are-the-oscars-more-than-you-might-think-73191
