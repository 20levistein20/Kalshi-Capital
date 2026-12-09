---
id: SPORTS-003
title: Bounded maker on thin alt-spread and alt-total rungs, with quotes confined to the arithmetic bounds set by liquid neighbours
family: sports
mandate: P6
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Alt-line rungs in KXNBASPREAD and KXNBATOTAL (and the analogues in other sports) trade rarely
and show 2-4c spreads, while the moneyline and the main rungs carry the volume. Any monotone
ladder fixes a no-arbitrage band for each rung. Its YES price must lie between the next-higher
strike's price and the next-lower strike's price, and for spreads below the moneyline. Resting
post-only quotes inside the current spread, and also inside that band, collect spread from
alt-line takers. The quotes never express a view outside what the liquid prices of the same game
already imply.

## Mechanism (why the edge exists and who is on the other side)
Alt-line takers want a specific number ("TOR +10.5") and cross wide spreads because few makers
quote every rung. In the snapshot, TOR by >8.5 was 13/16 with lifetime volume 5.69, TOR by >10.5
11/12 with volume 0, and TOR by >6.5 17/20. The counterparty is the alt-line taker paying the
spread. Makers outperform takers on Kalshi overall (Bürgi et al.: -12% vs -31%). The risk is
adverse selection from informed takers (injury and lineup news). It is controlled by cancelling
on any anchor move and by never quoting outside the arithmetic band.

## Markets and data
- Kalshi: KXNBASPREAD-<code>-<TEAM><k>, KXNBATOTAL-<code>-<t> and the anchor KXNBAGAME-<code>-<TEAM>.
  Other sports' spread and total series apply only where the fee field shows maker fee 0 (or is
  small enough to clear).
- Data: full ladder top-of-book each fast tick; top-5 depth and trade prints for quoted rungs,
  used by the queue model since fills need printed trades sweeping our level; fee field;
  expected expiration from the rules. `close` is about 48h after the game and must not be used.
- Clock: fast (2 min). Pre-game only. All quotes are cancelled 15 minutes before the scheduled
  start, taken from expected_expiration minus typical game length or from a schedule feed, never
  from `close`.

## Expected edge net of fees and spread, and capacity
Band for rung k (team A ladder, k ascending): lo_k = max(bid_{k+1}, 0.01) and hi_k = min(ask_{k-1},
ask_ML_A). The quote rule is post-only bid = max(current bid + 1c, lo_k) and ask = min(current ask -
1c, hi_k). Quote only if bid < ask, both sit inside the band, and our spread is >= 2c. "Fair" for
P&L measurement is the interpolated mid between the liquid anchors. That is used only for
evaluation and never to cross.

Fees: KXNBASPREAD and KXNBATOTAL are not on the maker-fee list, so maker fills are expected to
cost 0. The fee field must confirm this, and if it is wrong, at P=0.15 and C=100 the maker fee would
be ceil(0.0175*100*0.15*0.85) = ceil(0.223) = $0.23, or 0.23c/contract.

Per round-trip (one buy and one sell fill): about the quoted spread, i.e. >= 2c gross before
adverse selection, 0 fees. A one-sided fill held to settlement has edge = fill price vs settlement.
That is a coin-flip-sized exposure per contract, so size it as a directional position. Worst case
per market is <= $50, and the per-game subject cap is <= $150 across all rungs of both teams and
the total.

Capacity: very low. Prints on alt rungs were near zero in the snapshot. Expect 0-50 fills per
game-night across the slate. The value is realised spread minus markout, which the kill
condition measures. Expected net edge is unknown, between about +2c (no adverse selection) and
negative (heavy adverse selection).

## Kill condition (pre-declared)
- Kill if after 150 fills, or by 2027-02-15 if sooner, the average 30-minute markout (anchor-
  interpolated mid 30 min after fill minus fill price, signed) plus spread captured is below
  +0.5c/contract.
- Kill if realised P&L to settlement on one-sided inventory is below -$100 cumulative over any
  21-day window.
- Kill at once if any quote is found outside its band at the time it was posted, which would be a
  logic bug.

## Risks and failure modes
- Adverse selection on news: an injury report moves the moneyline. Cancel all quotes for that
  game if any anchor mid moves >= 3c between fast ticks, and wait one slow tick before re-quoting.
- One-sided inventory turns this into a directional bet. Cap net inventory per rung at 25
  contracts, and do not post more on the side that already filled until the other side fills or
  the band is refreshed. This is a KA-014-style guard: no adding into adverse moves.
- The queue model may overstate fills on thin books. Paper fills require printed trades that
  sweep the level, which is conservative but slow to accumulate a sample.
- P6 mandate: the band and quotes come only from same-game arithmetic. A version that shades
  quotes on its own win-probability model is out of mandate.
- Lesson "monotone arb -4.3%": bands are computed per team ladder (TOR rungs against TOR rungs
  and the TOR ML), never across teams or games.
- Overlap: MAKER-001 (P2) quotes the game-winner markets that serve as anchors here. Coordinate so the two pods do not quote against each other on the same game, and share the per-game subject cap.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public API via MCP get_event_odds KXNBASPREAD-26DEC01TORHOU, KXNBATOTAL-26DEC01TORHOU and KXNBAGAME-26DEC01TORHOU, 2026-12-01 22:39Z - rung quotes, lifetime volumes (TOR9 5.69, TOR11 0, TOR7 343.66), totals rungs 238.5-248.5 with 0-275.83 volume; ML volume about 87k on HOU.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - maker fee is round-up of 0.0175 x C x P x (1-P), charged only on listed series and only when a resting order executes; cancels are free.
- [Bürgi, Deng, Whelan, UCD WP25/19 (PDF)](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) - makers -11.99% against takers -31.46% on average (all categories, 2021 to Apr 2025).
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/abs/2604.04220) - LLM forecasters are least competitive near resolution and on strong-consensus markets. This supports deferring to liquid anchors near game time rather than to a model.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXNBASPREAD-26DEC01TORHOU-TOR9 (public MCP) — volume 5.69, 0.14/0.16. Match. Other rungs and totals not re-pulled.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; maker only on listed series and only on execution; cancels free. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Makers −11.99%, takers −31.46%. Found.
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). Found.
- fee arithmetic: correct (maker-if-charged 100@0.15 → $0.23).
