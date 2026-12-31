#!/bin/bash
# Reproduces p8-holiday-wti-2026-12-31-replays.out.txt. Run from the repo root.
# H  = holiday weekend, the only near-close days on the ledger inside it: Sun 2026-12-27 (perps shut until 23:00Z)
# N1 = Mon 12-28 .. Wed 12-30 (the task's normal days; far-market fills undercounted before 12-29 19Z)
# N2 = 12-29 19:00Z .. 12-31 04:47Z (after the far-market book fix: not undercounted)
cd "$(dirname "$0")/../.." || exit 1
R=research/notes/p8-holiday-wti-2026-12-31-replay.py
win() { case $1 in H) echo "2026-12-27T00:00 2026-12-28T00:00";; N1) echo "2026-12-28T00:00 2026-12-31T00:00";; N2) echo "2026-12-29T19:00 2026-12-31T04:47";; esac; }
for S in KXWTI KXBRENTD KXGOLDD; do
  LAGS="0"; [ "$S" = KXWTI ] && LAGS="0 1"
  for W in H N1 N2; do
    read A B <<< "$(win $W)"
    for L in $LAGS; do
      for P in volume strict; do
        echo "=================== $S window $W perp-lag $L prints $P"
        python3 -I $R --series $S --prints $P --from $A --to $B --perp-lag $L 2>&1
      done
    done
  done
done
