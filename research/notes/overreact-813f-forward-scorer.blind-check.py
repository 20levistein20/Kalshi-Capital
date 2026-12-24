import gzip, json, glob, math, re, datetime as dt, statistics as st
R='/home/claude/kalshi-capital/'
PM={'KXBRENTD':('KXBRENTFUTURE',100.0),'KXSILVERD':('KXSILVERPERP',10.0),'KXGOLDD':('KXGOLDPERP',1000.0),
    'KXCOPPERD':('KXCOPPERPERP',1.0),'KXNATGASD':('KXHHGASFUTURE',10.0)}
T0=dt.datetime(2026,12,22,tzinfo=dt.timezone.utc).timestamp()
frames=[]
for f in sorted(glob.glob(R+'data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); frames.append((d['ts'],f,d))
frames.sort(key=lambda x:x[0])
newest=frames[-1][0]
cand=json.load(open(R+'data/cache/perp_candles.json'))['candles']
def iso(t): return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
# events
events={}
for ts,f,d in frames:
    for m in d['markets']:
        if m.get('series') in PM and m.get('close') is not None:
            events.setdefault(m['event'],{'series':m['series'],'closes':set()})['closes'].add(m['close'])
sel={'A':[], 'B':[]}  # A=frame ref centre, B=last candle close centre
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
P(f'newest frame ts={newest} ({iso(newest)}); window close in [{iso(T0)}, {iso(newest)}]; frames={len(frames)}')
for ev,info in sorted(events.items(), key=lambda kv:min(kv[1]['closes'])):
    if len(info['closes'])>1: P('WARN multiple closes',ev,info['closes'])
    close=min(info['closes'])
    if not (T0<=close<=newest): continue
    series=info['series']; pt,scale=PM[series]
    dec=None
    for ts,f,d in frames:
        if ts<=close-4*3600 and any(m['event']==ev for m in d['markets']): dec=(ts,f,d)
    if dec is None: P(f'{ev} close={iso(close)}: no decision frame'); continue
    ts,f,d=dec; h=(close-ts)/3600
    p=d['perps'].get('P:'+pt); 
    cs=[c for c in cand[pt] if c[0]<=ts]
    cs=cs[-169:]
    if p is None or p.get('ref') is None or len(cs)<100:
        P(f'{ev} close={iso(close)} frame={iso(ts)}: missing ref/candles (n={len(cs)})'); continue
    cA=p['ref']*scale; cB=cs[-1][4]*scale
    rets=[math.log(cs[i][4]/cs[i-1][4]) for i in range(1,len(cs))]
    sd=st.stdev(rets)
    P(f'\nEVENT {ev} series={series} close={iso(close)} decision_frame={iso(ts)} ({f.split("snaps/")[1]}) hours_to_close={h:.4f}')
    P(f'  perp={pt} scale={scale} ncandles={len(cs)} nrets={len(rets)} last_candle_t={iso(cs[-1][0])} (age {(ts-cs[-1][0])/3600:.2f}h) sd1={sd:.6f}')
    P(f'  centreA(frame ref*scale)={cA:.4f}  centreB(last candle close*scale)={cB:.4f}')
    rows=[]
    for m in d['markets']:
        if m['event']!=ev: continue
        seg=m['id'].rsplit('-',1)[-1]
        mm=re.fullmatch(r'T(\d+(?:\.\d+)?)',seg)
        if not mm: continue
        K=float(mm.group(1))
        yb,na=m.get('yb'),m.get('na')
        if yb is None or na is None or not (0.03<=yb<=0.10): continue
        zA=math.log(K/cA)/(sd*math.sqrt(h)); zB=math.log(K/cB)/(sd*math.sqrt(h))
        rules=[n for n,z in (('A',zA),('B',zB)) if z>=1.0]
        rows.append((m['id'],yb,m.get('ybs'),na,zA,zB,rules))
        if 'A' in rules: sel['A'].append((ev,m['id']))
        if 'B' in rules: sel['B'].append((ev,m['id']))
    P(f'  rungs passing price filter (0.03<=yb<=0.10, na present): {len(rows)}')
    for r in rows:
        P(f'   {r[0]} yb={r[1]} ybs={r[2]} na={r[3]} zA={r[4]:.3f} zB={r[5]:.3f} selected_by={"+".join(r[6]) or "-"}')
P('\nCOUNTS: rule A (frame ref centre):',len(sel['A']),'| rule B (last-candle-close centre):',len(sel['B']),
  '| both:',len(set(sel['A'])&set(sel['B'])),'| either:',len(set(sel['A'])|set(sel['B'])))
open(__file__.replace('.py','.out.txt'),'w').write('\n'.join(out)+'\n')
