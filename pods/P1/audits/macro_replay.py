# Replay P1-04 (p1_macro_tail_no) candidate filter over every data/snaps file: why is its duty cycle 8%?
# Usage: python3 pods/P1/audits/macro_replay.py   (reads synced data/snaps; read-only)
import gzip, json, glob, collections, math
FAM = {"KXPAYROLLS": "EMP", "KXU3": "EMP", "KXJOBREVISIONS": "EMP", "KXADP": "ADP", "KXCPI": "CPI",
       "KXCPIYOY": "CPI", "KXGDP": "GDP", "KXFED": "FOMC", "KXFEDDECISION": "FOMC"}
LO, HI, FLB, HC, MINE, NOENT, MAXRES = 0.04, 0.15, 0.20, 0.004, 0.003, 12.0, 14.0
def fee(P, q):  # Kalshi maker fee, rounded up to the cent on the order
    return math.ceil(0.0175 * q * P * (1 - P) * 100 - 1e-9) / 100
from datetime import datetime, timezone
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
fams = collections.Counter(); why = collections.defaultdict(collections.Counter); ev_seen = {}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); now = d['ts'] if isinstance(d['ts'], (int, float)) else None
    if now is None: now = datetime.fromisoformat(str(d['ts']).replace('Z', '+00:00')).timestamp()
    n_ok = 0; reasons = collections.Counter()
    for m in d['markets']:
        s = m.get('series')
        if s not in FAM or not m.get('close'): continue
        ev_seen.setdefault(m['event'], (iso(m['close']), FAM[s]))
        res = m.get('exp') or m['close']
        if m.get('ya') is None: reasons['no_ask'] += 1; continue
        if res - now > MAXRES * 86400: reasons['res>14d'] += 1; continue
        if m['close'] - now < NOENT * 3600: reasons['close<12h'] += 1; continue
        L = m['nb'] if m.get('nb') is not None else round(1 - m['ya'], 4); y = 1 - L
        if not (LO <= y <= HI): reasons['y<4c' if y < LO else 'y>15c'] += 1; continue
        edge = 0.2 * y - fee(L, 25) / 25 - HC
        if edge < MINE: reasons['edge<min'] += 1; continue
        n_ok += 1; reasons['CAND ' + m['id']] += 1
    print(iso(now), 'cands', n_ok, dict(reasons))
print('\nfamily events seen in snaps (close, family):')
for e, (c, fm) in sorted(ev_seen.items(), key=lambda kv: kv[1]): print(' ', e, c, fm)
