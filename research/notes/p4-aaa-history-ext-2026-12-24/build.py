#!/usr/bin/env python3
"""Run from repo root: python3 research/notes/p4-aaa-history-ext-2026-12-24/build.py [agent_transcript.jsonl]
With a transcript path: (re)extracts the connector get_market calls and raw responses into probe_raw.json.
Then builds gas/diesel_prints_ext.csv, combined series and stats.json from probe_raw.json + repo files."""
import sys,json,csv,re,collections,statistics as st
D='research/notes/p4-aaa-history-ext-2026-12-24/'; OLD='research/notes/p4-aaa-history-2026-12-22/'
if len(sys.argv)>1:
    calls={}; log=[]
    for line in open(sys.argv[1]):
        c=json.loads(line).get('message',{}).get('content')
        if not isinstance(c,list): continue
        for b in c:
            if b.get('type')=='tool_use' and b.get('name')=='mcp__Kalshi__get_market': calls[b['id']]=b['input']['market_ticker']
            if b.get('type')=='tool_result' and b.get('tool_use_id') in calls:
                x=b.get('content'); x=''.join(p.get('text','') for p in x) if isinstance(x,list) else x
                try: x=json.loads(x)
                except ValueError: pass
                log.append({'ticker':calls[b['tool_use_id']],'response':x})
    json.dump(log,open(D+'probe_raw.json','w'),indent=1)
log=json.load(open(D+'probe_raw.json'))
br=collections.defaultdict(lambda:[[],[]])
pat=re.compile(r'KX(AAAGASD|DIESELD)-26([A-Z]{3})(\d\d)-T?([0-9.]+)$')
for e in log:
    m=pat.match(e['ticker']); r=e['response']
    if m and isinstance(r,dict) and r.get('result') in('yes','no'):
        date='2026-%s-%s'%({'OCT':'10','NOV':'11'}[m[2]],m[3]); br[(m[1],date)][r['result']=='no'].append(float(m[4]))
ext={}
for series,name in (('AAAGASD','gas'),('DIESELD','diesel')):
    rows=[]
    for (s,d),(y,n) in sorted(br.items()):
        if s==series and d<'2026-11-01' and y and n:
            lo,hi=max(y),min(n); assert lo<hi
            rows.append(dict(date=d,lo=lo,hi=hi,mid=round((lo+hi)/2,5),width=round(hi-lo,5),n_probes=len(y)+len(n),source='connector get_market 2026-12-24'))
    ext[name]=rows
    with open(D+name+'_prints_ext.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n'); w.writeheader(); w.writerows(rows)
# combined: ext + 12-22 csvs + 12-22..24 from the synced ledger
settled=json.load(open('data/meta/settled.json'))
out={}
for series,name in (('AAAGASD','gas'),('DIESELD','diesel')):
    s={r['date']:r['mid'] for r in ext[name]}
    s.update({r['date']:float(r['mid']) for r in csv.DictReader(open(OLD+name+'_prints.csv'))})
    led=collections.defaultdict(lambda:[[],[]])
    for k,v in settled.items():
        m=re.match(r'K:KX%s-26DEC(2[234])-T?([0-9.]+)$'%series,k)
        if m: led['2026-12-'+m[1]][v[0]!=1.0].append(float(m[2]))
    for d,(y,n) in led.items(): s[d]=(max(y)+min(n))/2
    ds=sorted(s); v=[s[d] for d in ds]
    import datetime as dt
    assert all((dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days==1 for a,b in zip(ds,ds[1:]))
    ch=[round((b-a)*100,3) for a,b in zip(v,v[1:])]
    def dist(x): return dict(n=len(x),mean=round(st.mean(x),2),median=round(st.median(x),2),min=min(x),max=max(x)) if x else dict(n=0)
    runs=[];i=0
    while i<len(ch):
        if ch[i]>0:
            j=i
            while j<len(ch) and ch[j]>0: j+=1
            runs.append(dict(start=ds[i+1],days=j-i,cents=round(sum(ch[i:j]),2))); i=j
        else: i+=1
    win={}
    for w in (7,14):
        m=[(round((v[i+w]-v[i])*100,2),ds[i],ds[i+w]) for i in range(len(v)-w)]
        win[str(w)]=dict(n_windows=len(m),n_rising=sum(x[0]>0 for x in m),max=max(m),min=min(m))
    def ac(x,y):
        if len(x)<3 or len(set(x))<2 or len(set(y))<2: return None
        return round(st.correlation(x,y),2)
    pairs=list(zip(ch,ch[1:]))
    up=[p for p in pairs if p[0]>0 and p[1]>0]; dn=[p for p in pairs if p[0]<0 and p[1]<0]
    out[name]=dict(n_days=len(v),first=ds[0],last=ds[-1],n_changes=len(ch),up=sum(c>0 for c in ch),flat=sum(c==0 for c in ch),down=sum(c<0 for c in ch),
        up_over_quarter_cent=sum(c>0.25 for c in ch),rise_runs=runs,windows=win,
        up_days_cents=dist([c for c in ch if c>0]),down_days_cents=dist([c for c in ch if c<0]),
        ac1_all=dict(n_pairs=len(pairs),r=ac([p[0] for p in pairs],[p[1] for p in pairs])),
        ac1_up_up=dict(n_pairs=len(up),r=ac([p[0] for p in up],[p[1] for p in up])),
        ac1_down_down=dict(n_pairs=len(dn),r=ac([p[0] for p in dn],[p[1] for p in dn])))
# weekly AAA article anchors (gas only, separate source and frequency)
a=list(csv.DictReader(open(D+'aaa_web_weekly_gas.csv')))
import datetime as dt
chg=[(r['date'],round((float(r['price'])-float(p['price']))*100,1)) for p,r in zip(a,a[1:]) if (dt.date.fromisoformat(r['date'])-dt.date.fromisoformat(p['date'])).days==7]
u=[c for _,c in chg if c>0]; d=[c for _,c in chg if c<0]
out['web_weekly_gas']=dict(n_weekly_changes=len(chg),up=dict(n=len(u),mean=round(st.mean(u),1),max=max(u)),down=dict(n=len(d),mean=round(st.mean(d),1),min=min(d)),changes=chg)
json.dump(out,open(D+'stats.json','w'),indent=1)
print(json.dumps(ext),json.dumps(out))
