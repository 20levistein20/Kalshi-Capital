# Third-party notices

Everything below is third-party material in this repository. All of it is MIT-licensed, and each group's license
text sits next to it. Code that was only read (kalshi-stack, openevolve, TradingAgents, RD-Agent) is not
vendored; see `docs/KIT_NOTES.md`.

## 1. Trading skills: `.claude/skills/<skill>/`

- **Source:** https://github.com/agiprolabs/claude-trading-skills
- **Commit:** `981e1d736cdc02bdc1c55c74ec9224e956414706`, the same commit the owner checked on 2026-12-01.
- **License:** MIT, Copyright (c) 2026 AGIPro. Full text: `.claude/skills/LICENSE-claude-trading-skills`.
- **Files:** `SKILL.md` and `references/*.md` only (36 files) for kalshi-api, prediction-market-strategy,
  prediction-market-live-ops (no references/), kalshi-weather-markets, kalshi-crypto-index-markets,
  walk-forward-validation, kelly-criterion, position-sizing, risk-management, market-microstructure and
  regime-detection.
- **Excluded:** all `scripts/` and every executable file.
- **Modifications:** a one-line "Kalshi Capital note: paper only..." block was inserted after the YAML front-matter
  of 7 SKILL.md files: kalshi-api, prediction-market-strategy, prediction-market-live-ops, kalshi-weather-markets,
  walk-forward-validation, risk-management and market-microstructure. Every other file is byte-identical to upstream.

## 2. Replay episodes: `episodes/pmb/`

- **Source:** https://github.com/Oddpool/PredictionMarketBench, folder `episodes/` (KXBTCD-26JAN2017,
  KXHIGHNY-26JAN20, KXNCAAF-26, KXNFLGAME-26JAN11BUFJAC).
- **Commit:** `611d66941717310858683278940df21c33c406f2`.
- **License:** MIT, as declared in the upstream `pyproject.toml` and `README.md`. Upstream ships no LICENSE file; see
  `episodes/pmb/LICENSE` for the provenance note and the MIT text.
- **Modifications:** converted from parquet to the fund's gzip-JSONL format by `scripts/dev/convert_pmb.py`
  (sampled every 60 s, top 5 levels, metadata partly reconstructed). Details: `episodes/pmb/README.md`.
- **Not vendored:** PMB code (`maker_queue.py` etc.). The queue model is described in pseudocode in
  `docs/KIT_NOTES.md`.

## Dev-only tooling (not vendored, not a runtime dependency)

pyarrow 26.0.1 and pandas 3.0.5 were installed in the workspace only to run `scripts/dev/convert_pmb.py`. They must
never be imported by `engine/`, `fund/` or `strategies/`.

## Modification (2026-12-01, lead build)
- `.claude/skills/kalshi-api/`: rewritten as a read-only adaptation. Removed `references/auth-and-orders.md`
  and `references/websocket.md` and every RSA-PSS signing, order-schema and account-endpoint section (FUND.md
  rule 6: never vendor anything that signs requests or places orders). MIT notice retained in
  `.claude/skills/LICENSE-claude-trading-skills`.
