#!/usr/bin/env bash
# P7 KXEIACRUDEW history study: the 10 pre-registered cells through the REAL scripts/cell.py (research/notes/p7-eia-history-2026-12-30.md section 3).
# --tried 50 = the 50 descriptive look-cells of p7_eia_hist_calib.py (the 10 cells are 10 of them). The "Generated <wall clock>" line is dropped so the
# output is byte-identical on a re-run of the same ledger. Run from the repo root:  bash research/notes/code/p7_eia_hist_cells.sh
set -euo pipefail
cd "$(dirname "$0")/../../.."
OUT=research/notes/code/p7_eia_hist_cells.out.txt
: > "$OUT"
run() {  # id h band side
  echo "################ $1: h $2-$(( $2 + 1 )) h, band $3, side $4" >> "$OUT"
  python3 scripts/cell.py --series KXEIACRUDEW --band "$3" --side "$4" --h "$2-$(( $2 + 1 ))" --max-spread 10 --horizons 2,6,24,72 --tried 50 --no-write | grep -v '^Generated ' >> "$OUT"
  echo >> "$OUT"
}
run C1 24 3-15 yes
run C2 24 85-97 no
run C3 24 85-97 yes
run C4 24 3-15 no
run C5 2 3-15 yes
run C6 2 85-97 no
run C7 2 85-97 yes
run C8 2 3-15 no
run C9 6 3-15 yes
run C10 6 85-97 no
