# P1-06 filter funnel replay: snap frames + the ext.json blob of the nearest data commit (extmap.txt: "<snap path> <blob oid>").
# Usage: python3 pods/P1/audits/wxreplay.py <scratch dir holding dh/ and extmap.txt>
import gzip,json,sys,collections,subprocess,os
sys.path.insert(0,'.')
from strategies.p1_tail.p1_wx_tail_no import WeatherTailNo, _event_day
from types import SimpleNamespace as NS
SP=sys.argv[1]
S=WeatherTailNo.__new__(WeatherTailNo); S.p=NS(**WeatherTailNo.PARAMS); p=S.p
tot=collections.Counter(); passed=collections.Counter(); near=[]
for line in open(SP+'/extmap.txt'):
    f,o=line.split()
    ext=json.loads(subprocess.run(['git','-C',SP+'/dh','cat-file','blob',o],capture_output=True,text=True).stdout)
    d=json.load(gzip.open(f)); now=d['ts']; ctx=NS(ext=ext); st=collections.Counter()
    for m in d['markets']:
        ser=m.get('series') or ''
        if not ser.startswith(('KXHIGH','KXLOW')): continue
        code,pre=S.city(ser)
        if code is None or not m.get('strike'): continue
        day0=_event_day(m); off,region,key=S.CITY[code]; cutoff=day0+off*3600
        if not (cutoff-p.max_lead_h*3600<=now<cutoff-p.min_lead_s): continue
        st['in_window']+=1
        if key is None: st['no_feed_city']+=1; continue
        if m.get('ya') is None or m.get('yb') is None: st['one_sided']+=1; continue
        L=m['nb'] if m.get('nb') is not None else round(1-m['ya'],4)
        if (m.get('nbs') or 0)>p.join_max_queue and m['ya']-m['yb']>=0.02-1e-9: L=round(L+0.01,4)
        y=1-L
        if not (p.lo<=y<=p.hi): st['out_band']+=1; continue
        e=S.forecast_extreme(ctx,key,day0,off,pre=='KXHIGH')
        if e is None: st['in_band_no_fc']+=1; continue
        mu=e+p.bias_f if pre=='KXHIGH' else e-p.bias_f
        py=S.model_yes(m['strike'],mu,3.0)
        if py is None or py>m['yb']-p.cal_gap:
            st['in_band_gate_fail']+=1; near.append((m['yb']-py if py is not None else None)); continue
        st['PASS']+=1; passed[m['id'][2:]]+=1
    tot.update(st); print(os.path.basename(os.path.dirname(f))[-2:]+'/'+os.path.basename(f)[:4], dict(st))
print('TOTAL',dict(tot)); print('PASSED legs',dict(passed))
import statistics
nn=[x for x in near if x is not None]
print('gate-fail yb-py: n',len(nn),'median %.3f'%statistics.median(nn),'max %.3f'%max(nn), 'share yb-py<=0: %.2f'%(sum(x<=0 for x in nn)/len(nn)))
