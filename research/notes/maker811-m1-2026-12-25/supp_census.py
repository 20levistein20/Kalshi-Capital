import os, io, contextlib, collections
from datetime import datetime, timezone
SD=os.environ['SCRATCH']
buf=io.StringIO(); g={'__name__':'x'}
with contextlib.redirect_stdout(buf): exec(compile(open(SD+'/sim.py').read().split('survivors = []')[0],'flow','exec'),g)
buf2=io.StringIO(); g2={'__name__':'y'}
with contextlib.redirect_stdout(buf2): exec(compile(open(SD+'/outcome_tape.py').read(),'tape','exec'),g2)
g['settled'].update({'K:'+k:float(v) for k,v in g2['full'].items()})
full=g2['full']
# opportunity census of the bot cell by UTC date and regime (rung-frames)
c=collections.defaultdict(int); ev=collections.defaultdict(set)
for k in g['intervals']:
    t0=g['ts_list'][k]; d=datetime.fromtimestamp(t0,timezone.utc).strftime('%Y-%m-%d')
    for mid_id,m in g['fmk'][k].items():
        if m.get('status') not in (None,'active') or m.get('stale') or not m.get('close') or m['close']<=t0: continue
        yb,ya=m.get('yb'),m.get('ya')
        if yb is None or ya is None: continue
        tick=m.get('tick') or 0.01
        if (ya-yb)/tick<4-1e-6 or not (0.05<=0.5*(yb+ya)<=0.95) or (m['close']-t0)/3600<=12: continue
        rg=g['regime'](m['series'],k)
        c[(d,rg)]+=1; ev[(d,rg)].add(m['event'])
print('bot-cell opportunity rung-frames by UTC date and perp regime')
for key in sorted(c): print(key,c[key],'events',len(ev[key]))
print('dates with flat-or-shut opportunities:',sorted({d for (d,rg) in c if rg in ('flat','perp closed')}))
# outcome coverage: events with a rung that closed before the last frame
last=g['ts_list'][-1]; cov=collections.defaultdict(lambda:[0,0])
for k,fm in enumerate(g['fmk']):
    for mid_id,m in fm.items():
        pass
seen={}
for fm in g['fmk']:
    for mid_id,m in fm.items(): seen[mid_id]=(m['event'],m['close'])
for mid_id,(e,cl) in seen.items():
    if cl<=last:
        cov[e][0]+=1; cov[e][1]+= (mid_id[2:] in full)
print('\nevents closed by last frame: rungs seen / rungs with a known outcome')
for e,(a,b) in sorted(cov.items()): print(e,a,b)
