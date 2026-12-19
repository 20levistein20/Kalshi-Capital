# Quoting duty cycle of P5 bots from data-branch history (adapted from pods/P4/research/duty.py, same method).
# Read-only: it reads ledger commits from a scratch bare clone; it never touches ./data.
# Usage, from a scratch dir:
#   git init --bare dh; git -C dh remote add origin <repo url>; git -C dh fetch origin data:data
#   git -C dh log --format="%H %s" data > commits.txt
#   python3 <this> [P5-02,P5-03,...]
# Per ledger commit (~6 min apart) and per bot with status 'active': number of resting orders, open positions,
# n_fills and the order-id counter `oid` (orders ever sent; catches orders placed and gone between commits).
# Duty = share of commits with >= 1 resting order. Differences from P4's copy: explicit bot list (P5-01 retired),
# event label taken from the order's `inst`, and pos/oid columns.
import collections, json, subprocess, sys

BOTS = (sys.argv[1] if len(sys.argv) > 1 else 'P5-02,P5-03,P5-04,P5-05,P5-06,P5-07,P5-08').split(',')
S = 'dh'


def git(*a):
    return subprocess.run(['git', '-C', S, *a], capture_output=True, text=True).stdout


def event(o):
    inst = o.get('inst') or o.get('t') or o.get('ticker') or '?'
    tk = inst.split(':')[1] if ':' in inst else inst
    return tk.rsplit('-', 1)[0]


commits = [l.split() for l in open('commits.txt') if l.strip()][::-1]  # oldest first
rows = collections.defaultdict(list)
for parts in commits:
    h, ts = parts[0], parts[-1]
    for l in git('ls-tree', h, 'accounts/').splitlines():
        meta, path = l.split('\t')
        b = path.split('/')[-1][:-5]
        if b not in BOTS:
            continue
        d = json.loads(git('cat-file', 'blob', meta.split()[2]))
        if d.get('status') != 'active':
            continue
        orders = d.get('orders') or []
        rows[b].append((ts, len(orders), len(d.get('pos') or {}), d.get('n_fills', 0), d.get('oid', 0),
                        sorted({event(o) for o in orders})))
json.dump(rows, open('duty_rows.json', 'w'))
print('bot | ticks | first..last | duty (>=1 resting) | max resting | ticks with pos | fills | oid first->last')
for b in BOTS:
    r = rows.get(b)
    if not r:
        print(f'{b}: no active ticks')
        continue
    n = len(r)
    on = sum(1 for x in r if x[1] > 0)
    wp = sum(1 for x in r if x[2] > 0)
    print(f"{b}: ticks {n} ({r[0][0]}..{r[-1][0]}) duty {on / n:.1%} ({on}) max_orders {max(x[1] for x in r)} "
          f"pos_ticks {wp / n:.1%} ({wp}) fills {r[-1][3]} oid {r[0][4]}->{r[-1][4]}")
    runs, cur = [], None
    for x in r:
        s = x[1] > 0
        if cur is None or s != cur[0]:
            cur = [s, x[0], x[0], 0, set()]
            runs.append(cur)
        cur[2] = x[0]
        cur[3] += 1
        cur[4].update(x[5])
    print('   ', ' | '.join(f"{'ON' if s else 'off'} {a[5:16]}-{e[5:16]} ({k}){' ' + ','.join(sorted(ev))[:90] if s else ''}"
                          for s, a, e, k, ev in runs[-12:]))
    steps = [(x[0], x[4]) for i, x in enumerate(r) if i and x[4] != r[i - 1][4]]
    if steps:
        print('    oid steps:', ', '.join(f'{t[5:16]}->{o}' for t, o in steps[:6]),
              '...' if len(steps) > 6 else '', f'({len(steps)} commits with new orders)')
