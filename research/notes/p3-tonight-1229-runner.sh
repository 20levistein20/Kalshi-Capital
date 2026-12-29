#!/usr/bin/env bash
# p3-tonight-1229-runner: ONE command for everything the P3 desk has carried since 12-28 about the first P3-04 window.
# Run it from the repo root AFTER 2026-12-29 22:10Z (KXNATGASD-26DEC2917 settles at 22:00Z; the ledger needs its next tick):
#   bash research/notes/p3-tonight-1229-runner.sh | tee research/notes/p3-tonight-1229-runner.out.txt
# It runs ONLY pre-declared, already-recorded checks, in this fixed order, and tunes nothing:
#   1. the pre-registered per-event scorer for P3-03 and for P3-04 (same script, --bot; kills (a) (b) (c) are inside it);
#   2. the cell.py "Entry time on recorded books" table (the 12-26 prereg cell, --tried 60 as counted on 12-29);
#   3. backtest.py --mode fine on KXNATGASD for P3-04's file: the seated run and the three variants the Trader pre-declared
#      on 12-29 (default fast clock; --clock slow; h_hi 1.1; edge_min 0.06). Nothing else is tried: a fifth run is a new look.
# Read the output as: a fill's hours-to-close and displayed size (scorer, section per fill), then whether the replay's fills
# match the live fills. Fewer than 20 close days is a lead, never a seat (roles/_COMMON.md).
set -u
cd "$(dirname "$0")/../.." || exit 1
bash scripts/sync_data.sh >/dev/null 2>&1
echo "== data synced $(date -u +%FT%TZ); last tick:"; python3 scripts/status.py --pod P3 2>&1 | sed -n 2,6p | cut -c1-220
for b in P3-03 P3-04; do echo; echo "== scorer $b"; python3 -I research/notes/p3-03-scorer-2026-12-26.py --bot "$b" 2>&1 | tail -45; done
echo; echo "== cell.py entry-time table"
python3 scripts/cell.py --series KXNATGASD --band 10-25 --side no --h 0.5-1.5 --placebo KXWTI --tried 60 2>&1 | sed -n '/Entry time on recorded books/,$p'
F=strategies/p3_natgas/p3_natgas_shoulder_sell_m2.py
echo; echo "== fine replay 1: P3-04 as seated (fast)";   python3 scripts/backtest.py $F --mode fine --series KXNATGASD 2>&1 | tail -22
echo; echo "== fine replay 2: same file on the slow clock"; python3 scripts/backtest.py $F --mode fine --series KXNATGASD --clock slow 2>&1 | tail -22
echo; echo "== fine replay 3: h_hi 1.1";   python3 scripts/backtest.py $F --mode fine --series KXNATGASD --params '{"h_hi": 1.1}' 2>&1 | tail -22
echo; echo "== fine replay 4: edge_min 0.06"; python3 scripts/backtest.py $F --mode fine --series KXNATGASD --params '{"edge_min": 0.06}' 2>&1 | tail -22
