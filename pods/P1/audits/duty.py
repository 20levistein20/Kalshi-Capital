# Duty cycle of P1 bots from data-branch history. Usage (from a scratch dir): git init --bare dh; fetch data with --depth 400 --filter=blob:none;
# git -C dh log --format="%H %s" data --since=2026-12-09T00:00Z > commits.txt; fetch the accounts/P1-*.json blob ids; python3 duty.py
import subprocess, json, collections, sys
S='dh'
commits=[l.split()[0] for l in open('commits.txt')][::-1]  # oldest first
rows=collections.defaultdict(list)
for h in commits:
    ts=subprocess.run(['git','-C',S,'log','-1','--format=%s',h],capture_output=True,text=True).stdout.split()[-1]
    out=subprocess.run(['git','-C',S,'ls-tree',h,'accounts/'],capture_output=True,text=True).stdout
    for l in out.splitlines():
        meta,path=l.split('\t'); b=path.split('/')[-1][:-5]
        if not b.startswith('P1-'): continue
        d=json.loads(subprocess.run(['git','-C',S,'cat-file','blob',meta.split()[2]],capture_output=True,text=True).stdout)
        if d.get('status')!='active': continue
        rows[b].append((ts,len(d.get('orders') or []),len(d.get('pos') or {}),d.get('n_fills',0), sorted({o.get('t') or o.get('ticker') or o.get('inst','?') for o in (d.get('orders') or [])})))
json.dump(rows,open('duty_rows.json','w'))
for b,r in sorted(rows.items()):
    n=len(r); on=sum(1 for x in r if x[1]>0)
    print(f"{b}: ticks {n} ({r[0][0]}..{r[-1][0]}) duty {on/n:.0%} ({on}) max_orders {max(x[1] for x in r)} fills {r[-1][3]}")
    # runs of on/off
    runs=[];cur=None
    for x in r:
        s=x[1]>0
        if cur is None or s!=cur[0]: cur=[s,x[0],x[0],0]; runs.append(cur)
        cur[2]=x[0]; cur[3]+=1
    print('   ', ' | '.join(f"{'ON' if s else 'off'} {a[5:16]}-{e[11:16]} ({k})" for s,a,e,k in runs[-12:]))
