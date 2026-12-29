import sys, json, time, pickle, os
# usage: python3 p6_pt_pd_15m_dataset.py [outdir]  (run from the repo root; writes rows15.pkl, res15.pkl)
D=(sys.argv[1] if len(sys.argv)>1 else '/tmp')+'/'
sys.path.insert(0,'.')
from engine import panel
data='data'
t0=time.mktime(time.strptime('2026-12-27','%Y-%m-%d'))
rows=[]   # per frame per 15M market
perpref={'KXPLATINUM15M':'P:KXPLATINUMPERP','KXPALLADIUM15M':'P:KXPALLADIUMPERP'}
for f in panel.frames(data, fine=True, start=t0):
    ps=f.get('perps') or {}
    for m in f.get('markets') or []:
        s=m.get('series')
        if s not in perpref: continue
        p=ps.get(perpref[s]) or {}
        rows.append(dict(ts=f['ts'],ev=m['event'],id=m['id'],series=s,close=m['close'],open=m.get('open'),yb=m.get('yb'),ya=m.get('ya'),ybs=m.get('ybs'),yas=m.get('yas'),
            floor=(m.get('strike') or {}).get('floor'),ref=p.get('ref'),mid=(p['bid']+p['ask'])/2 if p.get('bid') and p.get('ask') else None,pbid=p.get('bid'),pask=p.get('ask'),ref_ts=p.get('ref_ts'),popen=p.get('open'),fine=f.get('fine')))
print(len(rows))
out=panel.outcomes(data)
print(type(out), len(out))
k=list(out.items())[:2] if isinstance(out,dict) else None
print(k)
pickle.dump(rows,open(D+'rows15.pkl','wb'))
res={r['id']:out.get(r['id']) for r in rows}
print(sum(1 for v in res.values() if v is not None), len(res))
pickle.dump(res,open(D+'res15.pkl','wb'))
print(rows[100])
