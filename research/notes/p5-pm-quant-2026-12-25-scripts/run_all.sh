#!/bin/bash
# Run from anywhere; read-only on data/. Re-run after `bash scripts/sync_data.sh` (numbers move with the ledger).
set -e
D="$(cd "$(dirname "$0")" && pwd)"; R="$D/../../.."
cd "$D"
python3 -I "$D/basis.py" > basis.out
python3 -I "$D/job1_package.py" > job1_package.out
python3 -I "$D/job1_mc.py" > job1_mc.out
(cd "$R" && python3 -I "$D/replay_rows.py" "$D/replay_rows.json")
python3 -I "$D/job3_martingale.py" "$D/replay_rows.json" > job3_martingale.out
(cd "$R" && python3 -I "$D/job2_stale_ref.py" "$D/replay_rows.json" > "$D/job2_stale_ref.out")
