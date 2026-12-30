import sys, math, collections, statistics
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
FAM = {'BRENT': {'KXBRENTD','KXBRENTW','KXBRENTMON'}, 'WTI': {'KXWTI','KXWTIW','KXWTIDIRY'}}
def fee(p): return math.ceil(0.07*p*(1-p)*100-1e-9)/100.0
res = {'same_strike': [], 'nested': []}
for f in panel.frames('/home/claude/kalshi-capital/data'):
    by = collections.defaultdict(list)
    for m in f['markets']:
        for fam, ser in FAM.items():
            if m.get('series') in ser and m.get('status')=='active' and m.get('strike'):
                by[(fam, m['close'])].append(m)
    for (fam, close), ms in by.items():
        for A in ms:
            for B in ms:
                if A is B: continue
                sa, sb = A['strike'], B['strike']
                if sa.get('type')!='greater' or sb.get('type')!='greater': continue
                fa, fb = sa.get('floor'), sb.get('floor')
                if fa is None or fb is None: continue
                if A['series']==B['series']:
                    if not fa<fb: continue
                    kind='nested'
                else:
                    if abs(fa-fb)>1e-9: continue
                    kind='same_strike'
                ya=A.get('ya'); nb=B.get('na') if (B.get('na') or 0)>0 else (None if B.get('yb') is None else round(1-B['yb'],4))
                if ya is None or nb is None: continue
                gross = ya+nb-1
                res[kind].append((1-ya-nb-fee(ya)-fee(nb), gross, f['ts'], A['id'], B['id'], ya, nb))
for k,v in res.items():
    v.sort(reverse=True)
    print(k, 'n', len(v), 'max net', v[0][:2] if v else None)
    for r in v[:5]: print('  ', r)
    g=[r[1] for r in v]
    print('  gross overround mean %.4f median %.4f' % (statistics.mean(g), statistics.median(g)))
