# P2 tick-clock hold audit (LESSONS ## P2-01 "The rule"): duty cycle + hold attribution + re-arm rate, from data-branch history.
# For each ledger commit: ctx.tick (health.json), each live P2 bot's resting orders and its tick-counted hold dicts in `mem`
# (P2-03 pulled/fade, P2-04 hold, P2-05 pull/fade, P2-06 hold). A hold is ACTIVE when its expiry tick > the commit's tick.
# ARM = a key appears or its expiry rises; RE-ARM = its expiry rises while the old one was still active (the P2-01 signature).
# Usage, from a scratch dir holding a bare clone `dh` of the data branch and commits.txt
# (git -C dh log --format="%H %s" data --since=2026-12-09T00:00Z > commits.txt):  python3 hold_audit.py
import subprocess, json, collections
S = 'dh'
BOTS = {'P2-03': ('pulled', 'fade'), 'P2-04': ('hold',), 'P2-05': ('pull', 'fade'), 'P2-06': ('hold',)}
def git(*a): return subprocess.run(['git', '-C', S, *a], capture_output=True, text=True).stdout
commits = [l.split() for l in open('commits.txt')][::-1]
prev = {b: {} for b in BOTS}
st = {b: collections.Counter() for b in BOTS}
arms = {b: collections.Counter() for b in BOTS}
rearm_keys = {b: collections.Counter() for b in BOTS}
spans = {b: collections.defaultdict(list) for b in BOTS}
for parts in commits:
    h, ts = parts[0], parts[-1]
    try: tick = json.loads(git('show', f'{h}:health.json'))['tick']
    except Exception: continue
    for b, dicts in BOTS.items():
        raw = git('show', f'{h}:accounts/{b}.json')
        if not raw: continue
        d = json.loads(raw)
        if d.get('status') != 'active': continue
        mem = d.get('mem') or {}
        cur = {}
        for dn in dicts:
            for k, v in (mem.get(dn) or {}).items():
                if isinstance(v, (int, float)): cur[dn + ':' + k] = v
        active = {k: v for k, v in cur.items() if v > tick}
        n_ord = len(d.get('orders') or [])
        st[b]['steps'] += 1
        st[b]['on'] += n_ord > 0
        st[b]['held_any'] += bool(active)
        st[b]['off_held'] += (n_ord == 0 and bool(active))
        for k, v in cur.items():
            old = prev[b].get(k)
            if old is None or v > old:
                arms[b][k.split(':')[0]] += 1
                if old is not None and old > tick - 0:  # old expiry not yet reached at this step => extended while active
                    rearm_keys[b][k] += 1
                    st[b]['rearm'] += 1
                spans[b][k].append((ts, tick, v))
        prev[b] = cur
for b in BOTS:
    s = st[b]; n = max(s['steps'], 1)
    print(f"{b}: steps {s['steps']} duty {s['on']/n:.0%}  steps with an active hold {s['held_any']/n:.0%}  "
          f"OFF-and-held {s['off_held']/n:.0%}  arms {dict(arms[b])} (per step {sum(arms[b].values())/n:.1%})  re-arms {s['rearm']}")
    for k, c in rearm_keys[b].most_common(6):
        sp = spans[b][k]
        print(f"    re-armed {c}x  {k}  first {sp[0][0][5:16]} t{sp[0][1]}->{sp[0][2]}  last {sp[-1][0][5:16]} t{sp[-1][1]}->{sp[-1][2]}")
