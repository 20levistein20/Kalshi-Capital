"""CRO post-mortem P8-01 (2026-12-09). Run from the repo root after scripts/sync_data.sh. Read-only on data/.
Part 1: reconstruct every P8-01 set from data/fills and its realised P&L (full vs partial).
Part 2 (locks.py): on the 34 slow ticks of 12-09, compare bracket/threshold lock gaps priced from (a) the summary
quote only, (b) the broker view (depth lv where attached, else summary), (c) all three legs on depth.
Depth is read from data/episodes (multi-level books = lv was attached), summaries from data/snaps (same tick)."""
# ---- part 1
import json,glob,gzip,os,datetime,collections,re
A=[json.loads(l) for f in sorted(glob.glob('data/fills/*.jsonl')) for l in open(f)]
F=[e for e in A if e['bot']=='P8-01']
st=[json.loads(l) for l in gzip.open('data/episodes/2026-12-09/steps.jsonl.gz','rt')]
snaps={}
d='data/snaps/2026-12-09/'
for f in sorted(os.listdir(d)):
    s=json.load(gzip.open(d+f,'rt')); snaps[s['ts']]=s
buys=collections.defaultdict(list)
for e in F:
    if e['side']=='buy': buys[e['ts']].append(e)
def T(ts): return datetime.datetime.fromtimestamp(ts,datetime.UTC).strftime('%H:%M:%S')
sets=[]
for ts,es in sorted(buys.items()):
    # group legs by event date-hour + kind
    g=collections.defaultdict(list)
    for e in es:
        hr=re.search(r'-(\d\d[A-Z]{3}\d{4})-',e['inst']).group(1); und='ETH' if 'KXETH' in e['inst'] else 'BTC'
        g[(und,hr,e['tag'])].append(e)
    for k,legs in g.items():
        insts={x['inst'] for x in legs}
        # sub-split by threshold pairs: legs of a set share qty
        bysz=collections.defaultdict(list)
        q=collections.Counter()
        for x in legs: q[x['inst']]+=x['qty']
        for i,qq in q.items(): bysz[qq].append(i)
        for qq,ii in bysz.items():
            has_b=any(re.search(r'-B[\d.]+:',i) for i in ii)
            flows=0.0
            for e in F:
                if e['inst'] in ii:
                    if e['side']=='buy': flows-=e['qty']*e['px']+e['fee']
                    elif e['side']=='sell': flows+=e['qty']*e['px']-e['fee']
                    else: flows+=e['qty']*e['px']
            sets.append((ts,k,qq,sorted(ii),has_b,round(flows,2)))
tot=collections.Counter()
for ts,k,qq,ii,hb,pl in sets:
    tot['full' if hb else 'partial']+=1; tot['pl_full' if hb else 'pl_partial']+=pl
    print(T(ts),k[0],k[1],k[2],'x',qq,'FULL' if hb else 'PARTIAL',pl,[i.split('-')[-1] for i in ii])
print(tot)

# ---- part 2
import json,gzip,os,collections
d='data/snaps/2026-12-09/'
st=[json.loads(l) for l in gzip.open('data/episodes/2026-12-09/steps.jsonl.gz','rt')]
snaps=[json.load(gzip.open(d+f,'rt')) for f in sorted(os.listdir(d))]
pairs={"KXBTC":"KXBTCD","KXETH":"KXETHD"}
C=collections.Counter(); ex=[]
for s in snaps:
    step=next((x for x in st if abs(x['ts']-s['ts'])<5),None)
    if not step: continue
    B=step['books']
    def q(m,fresh):
        t=m['id'][2:]; b=B.get(t)
        lv = b if (b and (len(b['yes'])>1 or len(b['no'])>1)) else None
        if fresh and lv is not None:
            ya = round(1-lv['no'][0][0],4) if lv['no'] else None
            na = round(1-lv['yes'][0][0],4) if lv['yes'] else None
            return ya,na,True
        return m.get('ya'), (round(1-m['yb'],4) if m.get('yb') else None), False
    ups=collections.defaultdict(list); brs=[]
    for m in s['markets']:
        k=m.get('strike') or {}
        if m.get('series') in pairs and k.get('type')=='between' and k.get('floor') is not None and k.get('cap') is not None and m.get('close',0)>s['ts']:
            brs.append(m)
        elif m.get('series') in pairs.values() and k.get('type') in ('greater','greater_or_equal') and k.get('floor') is not None:
            ups[(m['series'],m.get('close'))].append(m)
    for b in brs:
        U=ups.get((pairs[b['series']],b.get('close')),[])
        u1=next((u for u in U if abs(u['strike']['floor']-b['strike']['floor'])<=0.011),None)
        u2=next((u for u in U if abs(u['strike']['floor']-b['strike']['cap'])<=0.011),None)
        if not u1 or not u2: continue
        res={}
        for mode in ('summary','broker'):
            bya,bna,bf=q(b,mode=='broker'); u2ya,u2na,f2=q(u2,mode=='broker'); u1ya,u1na,f1=q(u1,mode=='broker')
            g=[]
            if None not in (bya,u2ya,u1na): g.append(1-(bya+u2ya+u1na))
            if None not in (bna,u2na,u1ya): g.append(2-(bna+u2na+u1ya))
            res[mode]=max(g) if g else None
            res['fresh']=(bf,f2,f1)
        C['triples']+=1
        fr=res['fresh']; C['bracket_depth']+=fr[0]; C['all_depth']+=all(fr)
        for mode in ('summary','broker'):
            if res[mode] is not None and res[mode]>=0.03: C[mode+'>=3c']+=1
        if all(fr) and res['broker'] is not None and res['broker']>=0.03: C['alldepth>=3c']+=1
        if fr[0] and not (fr[1] and fr[2]) and res['broker'] is not None and res['broker']>=0.03: C['mixed>=3c']+=1
        if res['summary'] is not None and res['summary']>=0.03 and fr[0]:
            C['summary3c_bracketdepth']+=1
            if res['broker'] is not None and res['broker']>=0.03: C['..survives_broker']+=1
print(C)

# ---- part 3: same-tick summary vs depth on KXBTC/KXETH hourly brackets within 1 h of close
c = collections.Counter(); mag = collections.Counter(); n = 0
for s in snaps:
    step = next((x for x in st if abs(x['ts'] - s['ts']) < 5), None)
    if not step: continue
    by = {m['id'][2:]: m for m in s['markets']}
    for t, b in step['books'].items():
        if not t.startswith(('KXBTC-', 'KXETH-')) or (len(b['yes']) < 2 and len(b['no']) < 2): continue
        m = by.get(t)
        if not m or not m.get('close') or m['close'] - step['ts'] > 3600: continue
        n += 1
        for name, summ, dep in (('yes_ask', m.get('ya'), round(1 - b['no'][0][0], 4) if b['no'] else None),
                                ('no_ask', None if m.get('yb') is None else 1 - m['yb'], 1 - b['yes'][0][0] if b['yes'] else None)):
            if summ is None or dep is None: c[name, 'missing'] += 1; continue
            dd = round((dep - summ) * 100)
            c[name, 'depth worse' if dd > 0 else 'depth better' if dd < 0 else 'same'] += 1
            if dd > 0: mag[dd] += 1
print('near-close hourly bracket observations with depth:', n); print(c); print('cents worse:', sorted(mag.items()))
