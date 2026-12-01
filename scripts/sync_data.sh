#!/usr/bin/env bash
# Sync the engine's ledger (the `data` branch) into ./data for reading. Never edit or commit it:
# only the engine on GitHub Actions writes the data branch.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d data/.git ] || [ -f data/.git ]; then
  git -C data fetch --quiet --depth 1 origin data && git -C data reset --quiet --hard FETCH_HEAD
else
  rm -rf data
  git fetch --quiet --depth 1 origin data:refs/remotes/origin/data 2>/dev/null || git fetch --quiet --depth 1 origin data
  git worktree prune
  git worktree add --quiet --detach data origin/data 2>/dev/null || git worktree add --quiet --detach data FETCH_HEAD
fi
python3 - <<'PY'
import json, time
h = json.load(open("data/health.json"))
print(f"data synced: tick {h.get('tick')} at {h.get('iso')} ({(time.time() - h['ts']) / 60:.0f} min ago), AUM ${h.get('aum', 0):,.0f}, ok={h.get('ok')}")
PY
