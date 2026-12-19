import gzip, json, glob, collections, sys
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
n_es = 0; clear_taker = 0; clear_maker = 0; mid_over = 0
ev_clear = collections.Counter(); ev_seen = set(); fam = collections.Counter(); fam_clear = collections.Counter()
gaps = []
for f in files:
    d = json.load(gzip.open(f)); ts = d['ts']
    ev = collections.defaultdict(list)
    for m in d['markets']:
        if m.get('mx') and m.get('status') == 'active':
            ev[m['event']].append(m)
    for e, ms in ev.items():
        if len(ms) < 2: continue
        yb = [m.get('yb') or 0 for m in ms]; ya = [m.get('ya') or 1 for m in ms]
        sb = sum(yb); smid = sum((b + a) / 2 for b, a in zip(yb, ya))
        tfee = sum(0.07 * (1 - b) * b for b in yb)      # taker: buy NO at 1-yb on every leg
        mfee = sum(0.0175 * (1 - b) * b for b in yb)
        n_es += 1; ev_seen.add(e); s = ms[0]['series']; fam[s] += 1
        if smid > 1.02: mid_over += 1
        if sb >= 1 + mfee: clear_maker += 1
        if sb >= 1 + tfee:
            clear_taker += 1; ev_clear[e] += 1; fam_clear[s] += 1
            gaps.append((round(sb - 1 - tfee, 4), e, ts, len(ms), round(min(m.get('ybs') or 0 for m in ms), 1)))
print(f'snapshots {len(files)}  event-snaps {n_es}  distinct mx events {len(ev_seen)}')
print(f'mid-sum > 1.02: {mid_over} ({mid_over/n_es:.1%})')
print(f'YES-bid sum >= 1 + maker fees: {clear_maker} ({clear_maker/n_es:.2%})')
print(f'YES-bid sum >= 1 + taker fees: {clear_taker} ({clear_taker/n_es:.2%}) in {len(ev_clear)} events')
print('families clearing (taker):', fam_clear.most_common(12))
for g in sorted(gaps, reverse=True)[:15]: print(g)
