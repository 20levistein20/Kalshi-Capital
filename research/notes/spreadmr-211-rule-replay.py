"""SPREADMR-211 step 3 (read-only, stdlib, python3 -I from repo root). The pre-declared trade rule replayed on every event where it can fire.
Rule (written before this ran): at the FIRST frame of a D event with lead >= 12 h and a usable daily fit and a usable weekly fit
(same fit as spreadmr-211-listing-convergence.py), gap = Wint - cD. If |gap| >= 0.30c: take the two-sided rung whose mid is closest to 0.5
(strike k); gap>0 -> buy YES at the ask, gap<0 -> buy NO at (1 - bid). One lot of 25 contracts, hold to settlement, fee ceil(0.07*C*p*(1-p)).
Net P&L per contract in cents; outcome = published print bin (0.5c bins, strikes on bin edges)."""
import importlib.util,sys,math,collections,gzip,glob,json,datetime
src=open('research/notes/spreadmr-211-listing-convergence.py').read().split("print('frames used:'")[0]
ns={}; exec(compile(src,'conv','exec'),ns)
rows=ns['rows']; first={}
for x in rows:
    if x['w'] is None or x['lead']<12: continue
    k=(x['fu'],x['e'])
    if k not in first or x['ts']<first[k]['ts']: first[k]=x
def fee(p,C=25): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100/C
snap={}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f,'rt')); snap[d['ts']]=d
ser={'gas':'KXAAAGASD','diesel':'KXDIESELD'}
out=[]
for (fu,e),x in sorted(first.items()):
    d=snap[x['ts']]
    rg=[m for m in d['markets'] if m['series']==ser[fu] and m['event'].endswith(e) and m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None]
    if not rg: continue
    m=min(rg,key=lambda m:abs((m['yb']+m['ya'])/2-0.5))
    k=m['strike']['floor']*100; out_=1.0 if x['pr']>k else 0.0
    g=x['gap']
    if abs(g)<0.30: print(fu,e,'gap %+.2f c: rule does not fire'%g); continue
    if g>0: px=m['ya']; pnl=out_-px-fee(px)
    else: px=1-m['yb']; pnl=(1-out_)-px-fee(px)
    sz=m['yas'] if g>0 else m['ybs']
    print(fu,e,'touch size %d contracts;'%sz,'lead %.1fh gap %+.2fc rung %.3f bid/ask %.2f/%.2f side %s px %.2f outcome(print>k)=%d  net %+.1fc/contract'%(x['lead'],g,k/100,m['yb'],m['ya'],'YES' if g>0 else 'NO',px,out_,100*pnl))
    out.append(pnl)
print('trades',len(out),'mean net c/contract %.1f'%(100*sum(out)/len(out)) if out else '')

# PLACEBO (declared after the rule result was seen, so it is a control, not a test): same rung, same costs, but the sign comes from
# the last published print (S0 - cD) instead of the weekly term structure; and the opposite sign of the weekly rule.
print('\nPLACEBO / controls on the same three trades (same rung, same fee, price at the touch):')
def pnl_for(fu,e,x,sgn):
    d=snap[x['ts']]
    rg=[m for m in d['markets'] if m['series']==ser[fu] and m['event'].endswith(e) and m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None]
    m=min(rg,key=lambda m:abs((m['yb']+m['ya'])/2-0.5)); k=m['strike']['floor']*100; o=1.0 if x['pr']>k else 0.0
    if sgn>0: px=m['ya']; return o-px-fee(px)
    px=1-m['yb']; return (1-o)-px-fee(px)
for name,fn in (('weekly term-structure sign (the rule)',lambda x:x['gap']),('last-print sign (S0 - cD)',lambda x:x['S0']-x['cD']),('opposite of the rule',lambda x:-x['gap'])):
    res=[]
    for (fu,e),x in sorted(first.items()):
        if abs(x['gap'])<0.30: continue
        res.append(pnl_for(fu,e,x,1 if fn(x)>0 else -1))
    print('  %-40s hits %d/%d  mean net %+.1f c/contract'%(name,sum(r>0 for r in res),len(res),100*sum(res)/len(res)))
print('  chance of 3/3 correct sides under a fair coin: 1/8 = 0.125 (one-sided)')
