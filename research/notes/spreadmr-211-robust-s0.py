"""SPREADMR-211 robustness (python3 -I from repo root): if AAA's print for d-1 were NOT yet public at the ~13:05Z listing frame, S0 would be the d-2 print.
Recompute the gap with S0 = print(d-2) and n+1 days and see whether the three rule trades keep their sign."""
import datetime
src=open('research/notes/spreadmr-211-listing-convergence.py').read().split("print('frames used:'")[0]
ns={}; exec(compile(src,'conv','exec'),ns)
rows=ns['rows']; P=ns['PR']
first={}
for x in rows:
    if x['w'] is None or x['lead']<12: continue
    k=(x['fu'],x['e'])
    if k not in first or x['ts']<first[k]['ts']: first[k]=x
for (fu,e),x in sorted(first.items()):
    d=x['d']; p2=P[fu][d-datetime.timedelta(2)]
    cW=x['S0']+(x['w']-x['S0'])*x['nW']
    w2=p2+(cW-p2)/(x['nW']+1)
    print(fu,e,'gap with S0=print(d-1): %+.2f   gap with S0=print(d-2): %+.2f   outcome print-cD %+.2f'%(x['gap'],w2-x['cD'],x['pr']-x['cD']))
