"""LADDERFAIR-110 build: every buy fill of a backtest run, with its outcome (settled.json, else INFERRED from the last frame).
Run: python3 -I research/notes/ladderfair-110-build-fills.py strategies/p1_crude/p1_ladder_loo_rv.py ['{"margin": 0.03}']"""
import sys, json, shutil, collections, gzip, glob
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
import backtest as B
from engine.runner import run_tick
from engine.store import read_lines
path=sys.argv[1]; params=json.loads(sys.argv[2]) if len(sys.argv)>2 else None
modname,cls=B._load(path)
snaps=B.ledger_snaps(str(ROOT/'data'),365)
sett=json.load(open(str(ROOT/'data/meta/settled.json')))
# last seen quote per market (inference only, for markets absent from settled.json)
last={}
for s in snaps:
    for m in s['markets']:
        if m.get('yb') is not None: last[m['id']]=(m['yb'],m.get('ya'),s['ts'])
t_split=snaps[0]["ts"]+0.5*(snaps[-1]["ts"]-snaps[0]["ts"])
tmp=B._sandbox(modname,cls.POD,params)
try:
    for s in snaps: run_tick(tmp/"root",tmp/"data",now=s["ts"],snapshot=s,build_site=False,record=False)
    fills=[f for p in sorted((tmp/"data"/"fills").glob("*.jsonl")) for f in read_lines(p) if f.get("bot")=="BT-1"]
finally:
    shutil.rmtree(tmp,ignore_errors=True)
tot=0.0; rows=[]
for f in fills:
    if f['side']!='buy': continue
    mid,side=f['inst'].rsplit(':',1)[0], f['inst'][-1]
    if mid in sett: y=sett[mid][0]; src='settled.json'
    else:
        yb=last[mid][0]; y=1.0 if yb>=0.95 else (0.0 if yb<=0.05 else None); src='INFERRED from last frame bid %.2f'%yb
    pay=None if y is None else (y if side=='Y' else 1-y)
    pnl=None if pay is None else f['qty']*(pay-f['px'])-f['fee']
    ev=mid.rsplit('-',1)[0]
    rows.append((ev,f['inst'].split(':')[1],side,f['qty'],f['px'],f['fee'],f['fair'],f['edge'],'IN' if f['ts']<t_split else 'OUT',src,pay,pnl))
    if pnl is not None: tot+=pnl
for r in rows: print(r)
print('total realised-or-inferred pnl %.2f over %d fills, %d events'%(tot,len(rows),len({r[0] for r in rows})))
