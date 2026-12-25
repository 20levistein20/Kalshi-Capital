#!/usr/bin/env bash
# Re-runs everything in research/notes/p5-aaa-carried-2026-12-25.md from the repo root. Needs `bash scripts/sync_data.sh` first.
# Frames are whatever the ledger holds when you run it; FIRST=240 reproduces the earlier note's frame set.
set -euo pipefail
cd /home/claude/kalshi-capital
D=research/notes/p5-aaa-carried-2026-12-25-scripts
export S=${P5_SCRATCH:-/tmp/p5_carried}; mkdir -p "$S" $D/out
python3 $D/make_variants.py > $D/out/make_variants.txt
P=strategies/p5_path/p5_aaa_path.py; V1=$D/variants/p5_aaa_path_v1_entry_standaside.py; V2=$D/variants/p5_aaa_path_v2_price_standaside.py
for n in 240 0; do tag=$([ $n = 0 ] && echo all || echo 240)
  python3 $D/harness.py $P $S/par_$tag.pkl $n; python3 $D/harness.py $V1 $S/v1_$tag.pkl $n; python3 $D/harness.py $V2 $S/v2_$tag.pkl $n
  for f in $P $V1 $V2; do echo "## $f frames=$n"; python3 $D/official.py $f $n; done > $D/out/official_$tag.txt
  python3 $D/analyze.py $S/par_$tag.pkl $S/v1_$tag.pkl $S/v2_$tag.pkl > $D/out/analyze_$tag.txt
  python3 $D/groups.py $S/par_$tag.pkl > $D/out/groups_$tag.txt
done
python3 $D/groups.py $S/par_all.pkl research/notes/p5-aaa-carried-2026-12-25-groups.csv > /dev/null
python3 $D/wouldbe.py $S/par_all.pkl research/notes/p5-aaa-carried-2026-12-25-wouldbe.csv > $D/out/wouldbe.txt
python3 $D/carried_error.py $S/par_all.pkl > $D/out/carried_error.txt
python3 $D/refresh.py $S/par_all.pkl $S/par_refresh.pkl > $D/out/refresh_pass.txt
python3 $D/refresh_report.py $S/par_refresh.pkl > $D/out/refresh_report.txt
python3 $D/ladder_motion.py > $D/out/ladder_motion.txt
python3 $D/events.py $S/par_all.pkl $S/v1_all.pkl > $D/out/events.txt
