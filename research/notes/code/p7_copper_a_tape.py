"""P7 copper-jump artefact check, part (a)+(b): the perp tape around 2026-12-31 02:00-04:30Z.
Reads data/meta/perp_tape_archive + perp_tape.json (engine/perptape.stitch) and data/meta/panel/perp_prints (public prints).
Tape row = [ts, bid, ask, last, ref]. Never touches the hold-out."""
import sys, datetime as dt
sys.path.insert(0, '.')
from pathlib import Path
from engine import perptape, panel
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
s, e = U('2026-12-31 01:30'), U('2026-12-31 04:30')
tape = perptape.stitch(D, start=s, end=e, tickers=['KXCOPPERPERP'])
rows = tape['KXCOPPERPERP']
print('tape rows', len(rows), Z(rows[0][0]), Z(rows[-1][0]))
print('ts      bid     ask     last    ref   mid   | d_ref d_mid d_last')
prev = None
for r in rows:
    mid = (r[1] + r[2]) / 2
    if prev:
        flag = '  <<<' if abs(r[4]/prev[4]-1) > 0.005 or abs(mid/prev[5]-1) > 0.005 else ''
    else: flag = ''
    print(Z(r[0]), r[1], r[2], r[3], r[4], round(mid, 4), flag)
    prev = r + [mid]
