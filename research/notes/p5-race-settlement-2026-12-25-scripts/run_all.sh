#!/bin/bash
# Run from anywhere. Read-only on data/ (sync first: bash scripts/sync_data.sh); numbers move with the ledger.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
python3 -I "$D/quote_runs.py" > quote_runs.out
python3 -I "$D/replay_race.py" > replay_race.out
python3 -I "$D/wti_perp_vs_race.py" > wti_perp_vs_race.out
python3 -I "$D/perp_vs_barriers.py" > perp_vs_barriers.out
python3 -I "$D/ref_activity.py" > ref_activity.out
python3 -I "$D/model_blind_zone.py" > model_blind_zone.out
python3 -I "$D/harness_check_gold.py" > harness_check_gold.out
