"""P7 (2027-01-02): when does KXEIACRUDEW close relative to the EIA release, and is any post-print window tradeable?
Reads only engine.panel default readers (in-sample history + recorded frames); no hold-out, no network, writes stdout only.
Run: python3 -I research/notes/code/p7_eia_close_vs_print.py   (from the repo root)."""
import sys, datetime, collections
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
data = Path('data')
ev = {}
for i, rec in panel.history_markets(data).items():
    if 'KXEIACRUDEW' not in i:
        continue
    e = i.rsplit('-T', 1)[0]
    ev.setdefault(e, rec['m'].get('close'))
print('history events:', len(ev))
hhmm = collections.Counter()
for e, c in sorted(ev.items()):
    if c is None:
        continue
    t = datetime.datetime.fromtimestamp(float(c), datetime.timezone.utc)
    hhmm[(t.weekday(), t.strftime('%H:%M'))] += 1
print('close (weekday 0=Mon, UTC hh:mm) -> events:', dict(hhmm))
# recorded frames: the two recorded events
seen = {}
for f in panel.frames(data, fine=True):
    for r in f['markets']:
        i = r['id']
        if 'KXEIACRUDEW-' in i:
            seen[i.split('-T')[0]] = r.get('close')
for e, c in sorted(seen.items()):
    print('recorded', e, datetime.datetime.fromtimestamp(c, datetime.timezone.utc).isoformat() if c else None)
print('EIA WPSR release: Wed 10:30 ET = 15:30Z in winter (14:30Z in summer time).')
