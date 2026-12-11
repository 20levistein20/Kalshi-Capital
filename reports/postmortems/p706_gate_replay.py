"""P7-06 post-mortem (CRO, 2026-12-11): replay engine/forecast_trader.py entry gate over every slow-tick snapshot each
forecast was live in. Run from the repo root after `bash scripts/sync_data.sh` and with full git history (`git fetch --unshallow`)."""
import gzip, json, glob, subprocess, sys
sys.path.insert(0, '.')
from engine.fees import kalshi_fee
COMMITS = "a0f1f840 ca34eff5 e5bd1d2a 6c046dd0 e0df7692 2b8000ed 9644efcf 6a374b37 5aa8676b e4736515".split()
snaps = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s = json.load(gzip.open(f))
    snaps.append((s['ts'], {m['id']: m for m in s['markets'] if m['id'].startswith('K:KXRT-')}))
snaps.sort()
print('snaps', len(snaps), 'span', snaps[0][0], snaps[-1][0])
def cost(m, px): return px + kalshi_fee(px, 100, (m.get('fee') or ['k',1,0])[1]) / 100.0
best_all = []; rows = []
for c in COMMITS:
    fc = json.loads(subprocess.check_output(['git', 'show', f'{c}:forecasts/P7-06.json']))
    a = fc['asof']; n_snap = 0
    for it in fc['forecasts']:
        exp = min(it.get('expires', a + 21600), a + 21600)
        conf = it.get('conf', 0.6); req = 0.05 / max(conf, 0.3)
        best = None; nsn = 0; nocheck = 0
        for ts, mk in snaps:
            if not (a <= ts <= exp): continue
            m = mk.get(it['id'])
            if m is None: nocheck += 1; continue
            nsn += 1
            mid = (m['yb'] + m['ya']) / 2 if m.get('yb') is not None and m.get('ya') is not None else None
            if (m['exp'] - ts) / 3600 < 24 or mid is None or mid < 0.08 or mid > 0.92: continue
            for side, ps, ask in (('Y', it['p'], m.get('ya')), ('N', 1 - it['p'], m.get('na'))):
                if ask is None or ask <= .02 or ask >= .98: continue
                e = ps - cost(m, ask)
                if best is None or e > best[0]: best = (round(e, 4), side, ask, round(mid, 3))
        rows.append((c, a, it['id'], it['p'], conf, round(req, 3), nsn, nocheck, best))
        if best: best_all.append((best[0], req, c, it['id'], best))
for r in rows: print(r)
print('legs', len(rows), 'with snapshot coverage', sum(1 for r in rows if r[6]))
best_all.sort(reverse=True)
print('top edges (edge, required, commit, leg, detail):')
for b in best_all[:6]: print('  ', b)
print('legs passing at conf as written:', sum(1 for b in best_all if b[0] >= b[1]))
for thr in (0.05, 0.03, 0.02, 0.0):
    print(f'legs with best edge >= {thr}:', sum(1 for b in best_all if b[0] >= thr))
