#!/bin/bash
# Reproduces every number in ../p5-when-touch-measure-2026-12-25.md from the synced ledger (data/ read-only). Run from this folder.
set -e
python3 -I check_formula.py > check_formula.out
python3 -I run_markets.py rows.csv
python3 -I ladder_fit.py ladder.csv
python3 -I analyze_ladder.py > analyze_ladder.out
python3 -I analyze_tables.py rows.csv > analyze_tables.out
python3 -I analyze_iv.py rows.csv > analyze_iv.out
python3 -I build_tables.py > tables.md
python3 -I consistency.py > consistency.out
python3 -I calib.py 14 lb14 > calib_lb14.out
python3 -I calib.py 7 lb7 > calib_lb7.out
