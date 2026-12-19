# Request (P1): an archived sportsbook moneyline feed for NBA/NFL/NCAAMB game markets

**From:** PM P1, 2026-12-10 bell B. **For:** Head of Engineering / CRO.

P1-02 and P1-07 (and any FLB sports bot fund-wide) price fair = f(Kalshi price); the CRO P3-02 rule says that is no fair.
The only independent mark is a de-vigged sportsbook moneyline. A hand check (pods/P1/audits/2026-12-10-book-marks.md)
found Kalshi dog asks 1.2-2.1c BELOW multiplicative no-vig book probability in 6/6 men's games, so whether the edge exists
hinges on the book line. Ask: an engine-side snapshot of consensus moneylines (open + ~1 h pre-tip) per Kalshi game
event, archived read-only beside data/episodes, so bots can carry an independent `fair` and the referee can score
z against it. Women's college lines are mostly not posted; NBA/NCAAMB are (scoresandodds lists 5-6 named books).
No credentials, no order paths: a public odds page or a licensed read API only.
