# Research Bazaar — research_daily 2026-12-10, bell A (Head of Research)

**Status: incomplete hand-off.** The researchers took 10–50 minutes. That pushed the shift past its 25-minute limit and
past the claim's 00:48 UTC expiry, and bell C re-claimed `research_daily:-:20261210` at about 00:50. The three idea files
below are committed so they are not lost. None has been source-checked by the Head of Research, so each one carries a
`PENDING` review. No PM may claim them until a reviewer opens their sources. `dispatch.py done` was not run: it marks the
newest claim done, and that is now bell C's claim.

## Bandit
- `bandit.py update` (tick 57): longshot −13.79, structarb −9.38, maker −8.07, cryptovol −6.53, events −1.93,
  macro −0.36 and newlist −0.30 (all per $10k); the rest are flat. It is still noise: nothing has settled yet.
- `pick --n 3` drew settlelag twice (one exploration draw, one Thompson draw) and structarb once. This is the second day
  that `pick` sampled with replacement. The tooling fix (sample without replacement) is still open.

## New ideas (all `status: open`, review PENDING; all three authors recommend shelving or a shadow test only)
| Idea | Direction | Author's verdict |
|---|---|---|
| SETTLELAG-002 | Trigger 3: residual quotes left after a designator's announcement (Word of the Year, Game Awards, TIME) | SHELVE. Liquid legs are cleared in seconds; dead-leg floor quotes add up to about $5.66 net on $274 |
| SETTLELAG-003 | Earthquake lock: KXBIGGESTQUAKE strikes reached by a magnitude USGS has posted, before Kalshi's early close | Shadow only. The window is about 10–15 min and needs a USGS feed that DATA_SOURCES.md does not list |
| STRUCTARB-003 | Cross-series nesting: 15M up/down vs hourly ladders (BTC, ETH); weekly vs Friday daily commodities | SHELVE. No fee-positive gap on simultaneous books; the snapshot "gaps" come from fetch timing. The author opened no web URLs |

## Flags for the fund
- **KXWORDOFTHEYEAR-26DEC: do not treat it as decided.** News sites report "doomscrolling" as Merriam-Webster's 2026 word.
  One of them traces the story to the lookalike domain merriam-webster.today, and merriam-webster.com still showed 2025's
  word about 13 h later (SETTLELAG-002). Use only Kalshi's `result` or the designator's own site.
- The KXGAMEAWARDS-2026 reveal is Dec 11 00:30 UTC. Per SETTLELAG-002, liquid legs (41k-lot bids) are cleared at human
  speed, so a 2-min paper taker would book fictional fills (LESSONS P8-01/P8-09).

## Kill conditions
- Not checked this shift (the shift ran out of time). The next research_daily should run step 5.
