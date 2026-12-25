#!/usr/bin/env bash
# Gate the proposed mutant files from a SCRATCH COPY of the repo (admit.py needs the candidate inside strategies/<desk>/ and, without --quick, writes research/gate/<stem>.json:
# both happen in the scratch copy only; the real repo is never written and nothing is committed).   usage: bash 09_gate_in_scratch.sh <empty scratch dir>
set -euo pipefail
SC="${1:?scratch dir}"; HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; N="$ROOT/research/notes"
mkdir -p "$SC/repo" && (cd "$ROOT" && tar --exclude=.git --exclude=__pycache__ -cf - .) | tar -xf - -C "$SC/repo"
cp "$N/p4-holiday-gap-2026-12-25-p4_gas_ladder_drift_m1.py.txt" "$SC/repo/strategies/p4_fuel/p4_gas_ladder_drift_m1.py"
cp "$N/p4-holiday-gap-2026-12-25-p4_diesel_passthrough_m3.py.txt" "$SC/repo/strategies/p4_fuel/p4_diesel_passthrough_m3.py"
cd "$SC/repo"
echo "### P4-06 m1 --parent P4-06";  python3 scripts/admit.py strategies/p4_fuel/p4_gas_ladder_drift_m1.py --parent P4-06 || true
echo "### P4-06 m1 WITHOUT --parent (control: the duplicate check must reject a 0.997 copy)"; python3 scripts/admit.py strategies/p4_fuel/p4_gas_ladder_drift_m1.py || true
echo "### P4-05 m3 --parent P4-05";  python3 scripts/admit.py strategies/p4_fuel/p4_diesel_passthrough_m3.py --parent P4-05 || true
