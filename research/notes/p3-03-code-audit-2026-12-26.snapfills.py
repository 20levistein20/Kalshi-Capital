import sys, json, pathlib, datetime
sys.path.insert(0,'/home/claude/kalshi-capital'); sys.path.insert(0,'/home/claude/kalshi-capital/scripts')
import backtest as B
cfg=json.load(open('config/fund.json'))
modname,cls=B._load('strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py')
sn=B.ledger_snaps('data',14)
seed,info=B.snaps_seed('data',sn,cfg)
r=B._run(modname,cls.POD,sn,None,0.5,seed=seed,idle_rule_off=True,keep_fills=True)
for f in r['_fills']:
    if f.get('side')=='buy':
        print(datetime.datetime.fromtimestamp(f['ts'],datetime.timezone.utc).strftime('%m-%d %H:%MZ'), f['inst'][-22:], f['qty'], f['px'], f['fee'], f.get('fair'), f.get('tag'))
print({k:r[k] for k in ('steps','errors')})
