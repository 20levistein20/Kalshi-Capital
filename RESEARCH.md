# Research — the Bazaar, the gate and the bandit

- **Ideas** live in `research/ideas/<FAMILY>-<NNN>.md` (`research/IDEA_TEMPLATE.md`): hypothesis, the
  mechanism and who is on the other side, markets and data, expected edge net of fees and spread with the
  arithmetic, capacity, a pre-declared kill condition, sources. Each idea carries a `## Review` by a reviewer
  who opened every source; unsourced findings are rejected.
- **Pipeline**: idea → claimed (PMs in rank order, King first) → built (developer subagent, `scripts/admit.py`
  until SHIP) → investment committee (bull and bear ≤ 300 words, `scripts/risk_check.py`) → seated
  (`scripts/new_bot.py`, atomic) → evolved weekly (one change inside the EVOLVE-BLOCK, `--parent`).
- **The gate** (`scripts/admit.py`): sandbox policy, shape, three synthetic smoke worlds, replay on the fund's
  recorded Kalshi episodes and the four PredictionMarketBench episodes through the real maker queue, the
  fast-vs-slow churn test, duplicate detection, and the Phantom-Edge checks.
- **The bandit** (`research/bandit.json`, `scripts/bandit.py`): arms per idea family; reward = settled net
  P&L per $10,000 of the family's bots, one observation per independent close day (never per bot or per rung), plus
  the family's history replays of 20+ close days; Thompson sampling with a 20% exploration floor picks the next
  directions (RD-Agent(Q) loop).
- **Seed** (2026-12-01): 29 ideas from four Opus researchers, all reviewed (`research/REVIEW-2026-12-01.md`).
  Evidence notes: `research/notes/`. Outside evidence is summarised at the bottom of `LESSONS.md`.

## Bazaar: measured nulls (Head of Research, bell A, 2026-12-26 00:50Z) — do not rebuild
- **Calibration "candidate" `YES ALL 0-2h 90-100` is not a signal** (LADDERFAIR-718, rejected). On the 6 recorded days it is +1.95c, t 5.96, but that is 1 loser against 2.1 expected; on 329 disjoint pre-fund history events it is -0.38c (t -0.46). The only grid survivor, buy NO at 1h (YES bid 1-10c), decays by month (Dec +0.19c) and has 1 loser against 1.5 expected on recorded frames: a forward scorer only (evaluate at 300 rungs from 2026-12-26), no bot.
- **AAA state "daily change" books** (`KXAAAGASCD<ST>`, PASSTHROUGH-411, rejected): price-cycle restoration persists into day two (7 of 9), but the open ask already prices it (0.74 vs 0.78 hit) on 1 contract of depth, one wave date; the national ladder moves together with the states, not after them; no partition lock survives fees. Reopen only with 4 independent waves, >= +5c clustered, median ask size >= 10 by 2027-02-13.
- **Release-day width premium on the daily gas/crude ladders** (STORAGE-318, rejected): variance ratio about 1.35 on 17 gas releases, no better than a Tuesday placebo (1.31); power 0.21 at that n, so STORAGE-313's K1 is nearly a coin flip. No release-width wing bot.
- Bandit after this update: ladderfair arm (6,1); every other arm is at the 1/1 prior (no bot has 5 settled trades outside it).
