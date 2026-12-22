# OVERREACT-828: ATM slope (probability per cent of centre shift), spread and taker-fee wall of the W/M ladders at the 05:27Z and 12:07Z frames of 12-22.
# Read-only on data/snaps. Run from the repo root with python3 -I.
import gzip,json,glob,math
def fee(p,c=100): return math.ceil(0.07*c*p*(1-p)-1e-12)/c*100   # cents per contract at lot size c
for fn in ['data/snaps/2026-12-22/0527.json.gz','data/snaps/2026-12-22/1207.json.gz']:
    d=json.load(gzip.open(fn)); print(fn)
    for s,e in [('KXAAAGASW','26DEC28'),('KXAAAGASM','26DEC31'),('KXDIESELW','26DEC28'),('KXDIESELMON','26DEC31')]:
        rows=[]
        for m in d['markets']:
            if m['series']==s and m['event'].endswith(e) and m.get('yb') is not None and m.get('ya') is not None:
                rows.append((float(m['id'].split('-')[-1].lstrip('T')),m['yb'],m['ya']))
        rows.sort()
        near=[r for r in rows if 0.2<=(r[1]+r[2])/2<=0.8]
        if len(rows)<2: print('  ',s,'n/a'); continue
        # slope between adjacent two-sided rungs bracketing 0.5
        best=None
        for a,b in zip(rows,rows[1:]):
            ma,mb=(a[1]+a[2])/2,(b[1]+b[2])/2
            if ma>=0.5>=mb and ma>mb: best=(a,b,(ma-mb)/((b[0]-a[0])*100))
        if best:
            a,b,sl=best; sp=(a[2]-a[1]+b[2]-b[1])/2*100
            p=(a[1]+a[2])/2
            w=fee(p)+fee(p)+sp   # buy at ask (half spread) + sell at bid (half spread) = one full spread, plus two taker fees
            print(f'   {s}-{e}: bracket {a[0]}/{b[0]} mids {(a[1]+a[2])/2:.2f}/{(b[1]+b[2])/2:.2f}; slope {sl:.3f} prob per cent ({sl*100:.1f}c of prob per cent of centre); mean spread {sp:.1f}c; round-trip taker wall ~{w:.2f}c -> break-even centre move {w/(sl*100):.2f}c')
        else: print('   ',s,e,'no bracketing pair; rungs',len(rows))
