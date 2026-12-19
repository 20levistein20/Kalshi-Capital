import sys,os,json,glob,gzip,datetime as dt
sys.path.insert(0,'.'); sys.path.insert(0,'pods/P2/research')
from p2_gate_count_audit import load_snaps, restore_sizes, hm, LIMITS
from engine.runner import build_view
from engine.model import new_account
from engine.sdk import Context, History
import strategies.p2_maker.p2_mention_noskew as M
from collections import Counter
cfg=json.load(open('config/fund.json'))
bot=M.MentionNoSkewMaker({'max_settle_days':20}); p=bot.p
snaps=load_snaps()
for s in snaps[-1:]+[x for x in snaps if hm(x['ts'])=='12-10 02:34Z']:
    now=float(s['ts']); v=build_view(restore_sizes(s),{})
    ctx=Context(now=now,tick=0,bot='P2-03',pod='P2',cfg=cfg,acct=new_account('P2-03','P2',5000,now),equity=5000,view=v,history=History([]),limits=dict(LIMITS))
    c=Counter(); ev=Counter(); exps=Counter()
    for m in ctx.series(*p.series):
        if m.yb is None or m.ya is None: c['no 2-sided']+=1; continue
        if (m.fee or [0,0,0])[2]: c['maker fee']+=1; continue
        d=M.call_day(m.event)
        if d is None: c['no call day']+=1; continue
        if d-now>p.lead_days*86400: c['call >6d out']+=1; continue
        if now>=d+p.cutoff_utc_h*3600: c['past cutoff']+=1; continue
        end=m.exp or m.close
        if end is None or end-now>p.max_settle_days*86400:
            c['settle >20d']+=1; exps[(m.event, dt.datetime.utcfromtimestamp(end).strftime('%Y-%m-%d') if end else None)]+=1; continue
        mid=(m.yb+m.ya)/2
        if not p.mid_band[0]<=mid<=p.mid_band[1]: c['mid out of band']+=1; continue
        if m.ya-m.yb<p.min_spread-1e-9: c['spread<3c']+=1; continue
        c['ELIGIBLE']+=1; ev[m.event]+=1
    print(hm(now), dict(c), dict(ev)); print('  settle>20d events:', dict(exps))
