import gzip,json,glob,re,sys,datetime as dt
from collections import defaultdict
sys.path.insert(0,'.')
H={"KXNBA":3.0,"KXNFL":4.0,"KXNHL":3.0,"KXMLB":4.0,"KXNCAAF":4.5,"KXNCAAMB":3.0,"KXWNBA":3.0,"KXEPL":2.5,"KXUCL":2.5,"KXLALIGA":2.5,"KXSERIEA":2.5,"KXBUNDESLIGA":2.5,"KXMLS":2.5,"KXNCAAWB":3.0}
MON={m:i for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'],1)}
def start_of(exp,close,h):
    t=exp or close
    est=t-h*3600
    if exp and close and close-exp>=86400: est=min(est,close-48*3600)
    return est
def hrs(sp):
    k=next((k for k in sorted(H,key=len,reverse=True) if sp.startswith(k)),None); return H.get(k,3.0),k
files=sys.argv[1:]
agg=defaultdict(list)
for f in files:
    d=json.load(gzip.open(f))
    for m in d['markets']:
        s=m.get('series') or ''
        if not re.match(r'KX(NBA|NFL|NHL|MLB|NCAAF|NCAAMB|NCAAWB|WNBA|EPL|UCL|LALIGA|SERIEA|BUNDESLIGA|MLS)',s): continue
        ev=m['event'].split(':')[-1]; parts=ev.split('-')
        if len(parts)<2: continue
        g=re.match(r'^(\d{2})([A-Z]{3})(\d{2})(\d{4})?',parts[1])
        if not g: continue
        tdate=dt.date(2000+int(g.group(1)),MON[g.group(2)],int(g.group(3)))
        h,k=hrs(s)
        est=start_of(m.get('exp'),m.get('close'),h)
        e=dt.datetime.utcfromtimestamp(est)
        # offset of est from ticker-date 00:00Z, hours
        off=(e-dt.datetime(tdate.year,tdate.month,tdate.day)).total_seconds()/3600
        cme=((m['close']-m['exp'])/3600) if m.get('exp') and m.get('close') else None
        hhmm=g.group(4)
        agg[(k,s.endswith('GAME') and 'GAME' or 'other')].append((off,cme,ev,hhmm,m.get('exp'),m.get('close')))
for key,v in sorted(agg.items(),key=lambda x:str(x[0])):
    offs=sorted(x[0] for x in v); cm=sorted(x[1] for x in v if x[1] is not None)
    bad=[x for x in v if not (-12<=x[0]<=36)]
    q=lambda a,p: a[int(p*(len(a)-1))] if a else None
    print(key, 'n',len(v),'est-off h p0/p50/p100', round(offs[0],1),round(q(offs,.5),1),round(offs[-1],1),
          '| close-exp h p0/p50/p100', (round(cm[0],1),round(q(cm,.5),1),round(cm[-1],1)) if cm else None, '| out-of-[-12,36]:',len(bad), (bad[0][2],round(bad[0][0],1)) if bad else '')
