"""Shared loader for the OVERREACT-825 ledger audit. Read-only: data/fills, data/snaps, data/meta/settled.json."""
import gzip, json, glob, math, os, datetime, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def fills():
    F = []
    for f in sorted(glob.glob(f'{ROOT}/data/fills/*.jsonl')):
        for l in open(f):
            if l.strip():
                F.append(json.loads(l))
    F.sort(key=lambda r: r['ts'])
    return F

def snaps():
    """list of (ts, {market_id: row}) over every 30-min frame, sorted."""
    S = []
    for f in sorted(glob.glob(f'{ROOT}/data/snaps/*/*.json.gz')):
        d = json.load(gzip.open(f))
        S.append((d['ts'], {m['id']: m for m in d['markets']}, d.get('perps', {})))
    S.sort(key=lambda x: x[0])
    return S

def settled():
    return json.load(open(f'{ROOT}/data/meta/settled.json'))

def fee_taker(c, p):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 6)) / 100

def hm(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d %H:%M')

def split_inst(inst):
    """'K:KXWTI-26DEC2118-T79.99:Y' -> ('K:KXWTI-26DEC2118-T79.99','Y'); perps -> (inst,None)"""
    if inst.startswith('K:') and inst.count(':') == 2:
        m, s = inst.rsplit(':', 1)
        return m, s
    return inst, None

def mid_yes(row):
    yb, ya = row.get('yb'), row.get('ya')
    if yb is None or ya is None:
        return None
    return (yb + ya) / 2
