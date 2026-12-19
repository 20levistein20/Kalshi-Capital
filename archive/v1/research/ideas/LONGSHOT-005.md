---
id: LONGSHOT-005
title: Pre-game maker NO on the 6-25c underdog leg of NBA/NFL moneylines, pulled 45 min before tip-off
family: longshot
mandate: P1
author: P1 strategy developer
status: seated
claimed_by: P1
created: 2026-12-02
---

## Hypothesis
Big moneyline underdogs are overpriced: bettors pay for the lottery-like payoff. On Kalshi's game-winner
markets (KXNBAGAME, KXNFLGAME, both already in P1's scan list) the underdog leg at 6-25c should settle YES
less often than its price. A post-only NO bid on the underdog leg, joining the existing NO-bid queue from
~26 h until 45 min before the scheduled start and held to settlement (hours after the game), collects that
premium as a maker.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: fans and parlay-minded takers who lift the underdog's YES ask before the game.
- Moskowitz & Vasudevan (NBER, 36,609 NBA/NFL/NCAA games, 2005-2013): the riskiest moneyline bet (the
  underdog) averages -8.5%, the favourite -1.5%; the biggest-underdog decile averages -22.60%. Spread
  contracts on the same games show no significant slope. They read it as a preference for lottery-like
  payoffs, not an information error, which is why it persists. (Their returns include the sportsbook vig;
  we plan on a much smaller premium.)
- Kalshi-specific (Becker, secondary): every contract priced below 20c performed worse than its odds; a 5c
  contract won 4.18%; sports (72% of volume) shows a 2.23pp maker-taker gap.
- Not a forecast. The informed period is lineup/injury news and the game itself, so quotes come down
  45 min before the start and a 2c rise in the underdog's YES mid freezes the game for good.

## Markets and data
- Series (exact): KXNBAGAME, KXNFLGAME. Both are in config `fees.maker_series` (KXNBAGAME disputed, charged
  conservatively); the synced snapshot shows `fee = ['k', 1.0, 1]` on every KXNBAGAME market.
- Observed live (Kalshi public connector, get_event_odds, fetched 2026-12-02T04:47Z):
  - KXNBAGAME-26DEC02BKNOKC: BKN YES 16/18c, 24h vol 12,641, OI 10,917; OKC 82/83c, 24h vol 976. exp
    2026-12-03T04:00Z, close 2026-12-05T01:00Z (start + 48 h, per the postponement rule).
  - Fund snapshot data/snaps/2026-12-02/0414 (read only): CHA 15/16c (24h vol 11,739), TOR 16/18c (15,880),
    SAC 21/22c (4,089), NOP 23/25c (3,732); 13 NBA games listed for Dec 2-5.
- Data: yb/ya, exp, close, event game code, mids. No external feed.
- Clock: fast (2 min), to pull quotes on time and freeze on a 2c move.
- Rejected alternative checked live: KXUFCFIGHT Dec 5 card (e.g. MGIAMO 61/62 vs 39/40c, 24h vol 24k/38k;
  SANABD 25/26c) - the underdogs sit at 25-45c, outside the longshot band, and one card a week fails the
  idle rule.

## Expected edge net of fees and spread, and capacity
- Planning overpricing m = 0.10 (fair YES = 0.9y), far below M&V's decile-1 figure.
- At y = 18c, NO bid L = 82c: gross 1.8c. Maker fee on 30 lots: ceil(0.0175·30·0.82·0.18 in cents) =
  ceil(7.7c) = 8c = 0.27c/contract. Haircut 0.4c. Net ≈ +1.1c per contract on 82c (~1.4%).
- At y = 6c the edge (0.6c − 0.1c − 0.4c) fails the 0.4c minimum, so the effective band is ~9-25c.
- Taker version: ceil(0.07·30·0.82·0.18) = 31c (1.0c/contract) plus a 1-2c spread: not viable. Maker only.
- Capacity: ~5 qualifying NBA games a night, 12k-16k contracts of underdog 24h volume each; at a Rookie
  $25 per-game cap (~30 contracts) the bot uses well under 1% of the flow. ~$0.30 expected per game.

## Kill condition (pre-declared)
1. After ≥200 settled fills over ≥60 games: kill if z = (Σy − ΣYES)/sqrt(Σy(1−y)) < 0.
2. At any time: kill if cumulative net P&L < −3% of the bot's capital.
3. Park (capacity failure, not evidence) if fewer than 15 games fill in the first 21 days.

## Risks and failure modes
- Fills come with news (a star ruled out): mitigated by the 45-min pull and the 2c freeze, but resting
  orders fill between 2-min reviews.
- Underdog outcomes are high variance: one hit costs ~$25 against ~$0.30 per win.
- 2025-26 Kalshi sports flow is priced by professional market makers off sportsbook lines; the premium may be
  smaller than in 2005-2013 sportsbooks. The z-test is the check.
- Overlap: P8 p8_mx_overround_maker quotes KXNBAGAME only more than 30 h before exp, this bot only within
  26 h of the start (29 h of exp); P6's moneyline basket and line-coherence bots are takers on locks only.
- Lesson "a ladder is one subject": one game is one subject (G:<code>); we hold only the underdog leg.

## Sources (each opened by the author; the reviewer opens them again)
- [Moskowitz & Vasudevan, What Can Betting Markets Tell Us About Investor Preferences and Beliefs? (NBER conf. paper)](https://conference.nber.org/conf_papers/f144718.pdf)
  — 36,609 NCAA/NBA/NFL games 2005-2013; moneyline underdog −8.5%, favourite −1.5%; decile 1 −22.60%; no
  significant slope in spread contracts; preference (lottery) explanation; no profit after transaction costs
  for bettors facing the vig.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  — sports 72% of volume, sports maker-taker gap 2.23pp; all contracts below 20c performed worse than their
  odds; 5c wins 4.18%. Secondary source.
- Kalshi public connector: search_markets "NBA game December 2 2026", get_event_odds KXNBAGAME-26DEC02BKNOKC
  and KXUFCFIGHT-26DEC05{MGIAMO,HUSSOS,SATGNI,CHODUL,RODDUC,SANABD}, fetched 2026-12-02T04:47Z.
- config/fund.json fees.maker_series and engine/fees.py (maker fee formula and series flag).
