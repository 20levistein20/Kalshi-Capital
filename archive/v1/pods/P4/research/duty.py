# Quoting duty cycle of P4 bots from data-branch history (adapted from pods/P1/audits/duty.py).
# Usage, from a scratch dir: git init --bare dh; git -C dh fetch --depth 400 origin data:data;
#   git -C dh log --format="%H %s" data --since=2026-12-09T00:00Z > commits.txt; python3 <this> [P4]
import subprocess, json, collections, sys
POD = (sys.argv[1] if len(sys.argv) > 1 else 'P4') + '-'
S = 'dh'
def git(*a): return subprocess.run(['git', '-C', S, *a], capture_output=True, text=True).stdout
commits = [l.split() for l in open('commits.txt')][::-1]  # oldest first
rows = collections.defaultdict(list)
for parts in commits:
    h, ts = parts[0], parts[-1]
    for l in git('ls-tree', h, 'accounts/').splitlines():
        meta, path = l.split('\t'); b = path.split('/')[-1][:-5]
        if not b.startswith(POD): continue
        d = json.loads(git('cat-file', 'blob', meta.split()[2]))
        if d.get('status') != 'active': continue
        orders = d.get('orders') or []
        tk = sorted({(o.get('t') or o.get('ticker') or o.get('inst', '?')).split('-')[0] + '-' + (o.get('t') or o.get('ticker') or '?-?').split('-')[1] for o in orders})
        rows[b].append((ts, len(orders), len(d.get('pos') or {}), d.get('n_fills', 0), tk))
json.dump(rows, open('duty_rows.json', 'w'))
for b, r in sorted(rows.items()):
    n = len(r); on = sum(1 for x in r if x[1] > 0)
    print(f"{b}: ticks {n} ({r[0][0]}..{r[-1][0]}) duty {on/n:.0%} ({on}) max_orders {max(x[1] for x in r)} fills {r[-1][3]} pos_now {r[-1][2]}")
    runs = []; cur = None
    for x in r:
        s = x[1] > 0
        if cur is None or s != cur[0]: cur = [s, x[0], x[0], 0, set()]; runs.append(cur)
        cur[2] = x[0]; cur[3] += 1; cur[4].update(x[4])
    print('   ', ' | '.join(f"{'ON' if s else 'off'} {a[5:16]}-{e[11:16]} ({k}){' '+','.join(sorted(ev))[:80] if s else ''}" for s, a, e, k, ev in runs[-10:]))
