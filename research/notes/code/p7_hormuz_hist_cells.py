"""P7 Hormuz history, part (4): the twelve pre-registered claim cells through scripts/cell.py (--tried 12), verdicts quoted whole, compared with the
independent calculation of p7_hormuz_hist_calib.py (run that first: it writes p7_hormuz_hist_calib.claims.json).
Run: python3 -I research/notes/code/p7_hormuz_hist_cells.py > research/notes/code/p7_hormuz_hist_cells.out.txt   (deterministic: cell.py's 'Generated <time>' line is dropped)
cell.py differences from the independent calc: it rounds the fee up on a 100 lot (mine is the continuous 0.07*p*(1-p)) and its pool is by close day
(W and P are run as separate series, so a close day is one week)."""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
import p7_hormuz_hist_common as C

HS = (72, 24, 6)
CELLS = [(s, band, h) for s in (C.W, C.P) for band in ('3-15', '85-97') for h in HS]
mine = json.load(open('/home/claude/kalshi-capital/research/notes/code/p7_hormuz_hist_calib.claims.json'))


def run(c):
    s, band, h = c
    cmd = [sys.executable, '/home/claude/kalshi-capital/scripts/cell.py', '--series', s, '--band', band, '--side', 'yes', '--h', f'{h - 0.5:g}-{h + 0.5:g}',
           '--horizons', '6,24,72', '--tried', '12', '--no-write']
    r = subprocess.run(cmd, capture_output=True, text=True, cwd='/home/claude/kalshi-capital')
    return c, r.stdout, r.stderr


with ThreadPoolExecutor(max_workers=4) as ex:
    results = list(ex.map(run, CELLS))
out = ['P7 Hormuz ladders on history, (4) the twelve claim cells through scripts/cell.py (--tried 12)', '=' * 80,
       'prereg sha256 ' + C.sha256_file(C.PREREG),
       'cell.py reads hourly CANDLE closes for the headline (sizes 0) and recorded frames apart; first close day used is in each per-series row below.', '']
summary = ['cell                         | cell.py: events  net/ev     t    lost  1st half  2nd half | independent: n  net/wk  t  | verdict line of cell.py']
body = []
for (c, so, se) in results:
    s, band, h = c
    if se.strip():
        body.append(f'STDERR for {c}: {se.strip()[:500]}')
    lines = [ln for ln in so.splitlines() if not ln.startswith('Generated ')]
    body += ['', '#' * 100, f'### cell.py --series {s} --band {band} --side yes --h {h - 0.5:g}-{h + 0.5:g} --tried 12', ''] + lines
    verdict = next((ln for ln in lines if ln.startswith('**Verdict')), '?')
    row = next((ln for ln in lines if ln.startswith(f'| {s} |')), None)
    cols = [x.strip() for x in row.strip('|').split('|')] if row else []
    key = f'{s[5:]}|yes|{band}|{h}'
    m = mine.get(key, {})
    summary.append(f'{s[5:]:8s} YES {band:5s} h{h:<3d}   | {cols[1] if cols else "?":>3s} {cols[5] if cols else "":>8s} {cols[6] if cols else "":>6s} {cols[7] if cols else "":>3s} {cols[9] if cols else "":>8s} {cols[10] if cols else "":>8s} | '
                   f'{m.get("n", "?")} {m.get("mean", float("nan")):+.2f} {m.get("t") if m.get("t") is None else round(m["t"], 2)} | {verdict}')
out += summary + ['']
# the fee-rounding comparison
diffs = []
for (c, so, se) in results:
    s, band, h = c
    row = next((ln for ln in so.splitlines() if ln.startswith(f'| {s} |')), None)
    if not row:
        continue
    cols = [x.strip() for x in row.strip('|').split('|')]
    m = mine.get(f'{s[5:]}|yes|{band}|{h}')
    if m and cols[5] not in ('n/a',):
        diffs.append((abs(float(cols[5].rstrip('c')) - m['mean']), int(cols[1]) == m['n'], f'{s[5:]} {band} h{h}'))
out.append(f'agreement with the independent calc: events equal in {sum(1 for d in diffs if d[1])} of {len(diffs)} cells; max |net difference| {max(d[0] for d in diffs):.3f}c (fee rounding) at ' + max(diffs)[2])
print('\n'.join(out + body))
