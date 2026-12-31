#!/bin/bash
# Reproduces p8-holiday-wti-2026-12-31-markouts.out.txt (scripts/markout.py unedited; read-only). Run from the repo root.
# The window ends are pinned so a later rerun reads the same steps. H = Sun 12-27 (the only holiday day with near-close frames),
# N = Mon 12-28 .. Wed 12-30, ALL = 12-27 .. 12-31 04:47Z. Far-market steps exist only since 12-29 19Z (markout docstring).
cd "$(dirname "$0")/../.." || exit 1
for S in KXWTI KXBRENTD KXGOLDD; do
  for W in "H 2026-12-27T00:00 2026-12-28T00:00" "N 2026-12-28T00:00 2026-12-31T00:00" "FAR 2026-12-29T19:00 2026-12-31T04:47"; do
    set -- $W
    echo "=================== markout $S window $1 ($2 to $3)"
    python3 -I scripts/markout.py --series $S --from $2 --to $3 --h 120,300,1800 --mark 300 --min-steps 1
  done
done
echo "=================== markout --brief (WTI/Brent/gold rows), whole ledger as pinned"
python3 -I scripts/markout.py --brief --from 2026-12-27T00:00 --to 2026-12-31T04:47 | grep -E "KXWTI|KXBRENTD|KXGOLDD|^[^K ]" | head -20
