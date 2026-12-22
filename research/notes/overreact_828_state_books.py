# OVERREACT-828: the 45 state daily-change books (KXAAAGASCD*) around the AAA publication. Read-only on data/snaps (via overreact_828_cd_panel.json,
# built by overreact_828_cd_build.py) and on overreact_828_state_weights.json (EIA SEDS 2024 motor gasoline, WebFetch summary).
# Winner of a state-event = the bucket whose last trade in the final recorded frame is >= 0.95 (only one such bucket), plus six events whose
# result was read on the Kalshi connector (get_market, field result = yes): VA MC, NC SD, CA MC, GA SD, OH LD, MD SD, all on 12-21.
# Run from the repo root with python3 -I.
import json,collections,datetime
P=json.load(open('research/notes/overreact_828_cd_panel.json'))
W=json.load(open('research/notes/overreact_828_state_weights.json'))['kbbl']
B=['LD','SD','MC','SI','LI']
def utc(t): return datetime.datetime.fromtimestamp(int(t),datetime.UTC)
ver={('VA','26DEC21'):'MC',('NC','26DEC21'):'SD',('CA','26DEC21'):'MC',('GA','26DEC21'):'SD',('OH','26DEC21'):'LD',('MD','26DEC21'):'SD'}
WIN={}
for k,fr in P.items():
    st,ev=k.split('|'); row=fr[max(fr,key=int)]
    w=[b for b in B if row.get(b,{}).get('last') is not None and row[b]['last']>=.95]
    if len(w)==1: WIN[(st,ev)]=w[0]
WIN.update(ver)
print('1. winners known by event:',dict(collections.Counter(e for (s,e) in WIN)),'of 45 states each (events 26DEC20/21/22)')
print('   final recorded frame per event (UTC):',{ev:sorted({utc(max(fr,key=int)).strftime('%m-%d %H:%M') for k,fr in P.items() if k.endswith(ev)}) for ev in ['26DEC20','26DEC21','26DEC22']})
print('\n2. how many states have a bucket whose last trade >= 0.95, by frame (the market telling us the state print is public):')
for ev in ['26DEC21','26DEC22']:
    frames=sorted({int(t) for k,fr in P.items() if k.endswith(ev) for t in fr})
    out=[]
    for t in frames:
        if not (utc(t).hour in (4,5,6,7,8,9)): continue
        n=sum(1 for k,fr in P.items() if k.endswith(ev) and str(t) in fr and any((fr[str(t)].get(b,{}).get('last') or 0)>=.95 for b in B))
        out.append((utc(t).strftime('%H:%M'),n))
    print('  ',ev,out)
print('\n3. pre-publication confident favourites (a bucket with last >= 0.90, all others last < 0.5), first such frame before 07:30Z of the event date:')
rows=[]
for (st,ev),w in WIN.items():
    fr=P[f'{st}|{ev}']; d=datetime.datetime.strptime('2026'+ev[2:],'%Y%b%d').replace(tzinfo=datetime.UTC)
    for t in sorted(fr,key=int):
        hrs=(d+datetime.timedelta(hours=7,minutes=30)-utc(t)).total_seconds()/3600
        if hrs<=0: break
        lasts={b:fr[t].get(b,{}).get('last') for b in B}
        fav=[b for b in B if lasts[b] is not None and lasts[b]>=0.90]
        oth=[b for b in B if lasts[b] is not None and lasts[b]>=0.5 and b not in fav]
        if len(fav)==1 and not oth: rows.append((st,ev,round(hrs,1),fav[0]==w)); break
print('   %d state-events, %d correct (%.0f%%); by event:'%(len(rows),sum(r[3] for r in rows),100*sum(r[3] for r in rows)/len(rows)),{e:(sum(r[3] for r in rows if r[1]==e),sum(1 for r in rows if r[1]==e)) for e in ['26DEC20','26DEC21','26DEC22']},'median hours before 07:30Z: %.1f'%sorted(r[2] for r in rows)[len(rows)//2])
print('   (a >= 0.90 price implies >= 90%: 91% is calibration, not edge)')
print('\n4. EIA-consumption-weighted mean of bucket representative changes (LD -2, SD -1, MC 0, SI +1, LI +2 cents) over the known winners:')
for ev,printchg in [('26DEC21',-0.21),('26DEC22',None)]:
    for rep in [2,3]:
        R={'LD':-rep,'SD':-1,'MC':0,'SI':1,'LI':rep}
        num=den=0
        for (s,e),b in WIN.items():
            if e==ev: num+=W[s]*R[b]; den+=W[s]
        print('   %s tails +-%d: n=%d states, %.0f%% of US weight, weighted mean %+.2fc | national print change %s'%(ev,rep,sum(1 for (s,e) in WIN if e==ev),100*den/sum(W.values()),num/den,'%+.2fc (AAA 3.3424 -> 3.3403)'%printchg if printchg is not None else 'pending (D-22 settles 15:00Z)'))
