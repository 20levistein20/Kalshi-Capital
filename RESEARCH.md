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
- **The bandit** (`research/bandit.json`, `scripts/bandit.py`): arms per idea family; reward = realised net
  P&L per $10,000 of bots born from the arm; Thompson sampling with a 20% exploration floor picks the next
  directions (RD-Agent(Q) loop).
- **Seed** (2026-12-01): 29 ideas from four Opus researchers, all reviewed (`research/REVIEW-2026-12-01.md`).
  Evidence notes: `research/notes/`. Outside evidence is summarised at the bottom of `LESSONS.md`.
