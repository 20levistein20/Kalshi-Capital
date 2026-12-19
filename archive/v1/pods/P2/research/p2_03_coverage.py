"""P2-03 coverage census (PM P2, 2026-12-13 16:xxZ): on every archived snap since Dec 11 15:00Z, how many mention strikes
pass eligible() with the live params (max_settle_days 20), how many the vol24 top-10 cut drops, and which calls lose
all coverage; plus what a 30/45-day max_settle_days would add (GIS-style far-expiry events). No look-ahead: each snap
is evaluated with only its own state. Reuses the p2_03_funnel plumbing."""
import sys, json, datetime as dt
sys.path.insert(0, '.'); sys.path.insert(0, 'pods/P2/research')
from p2_gate_count_audit import load_snaps, restore_sizes, hm, LIMITS
from engine.runner import build_view
from engine.model import new_account
from engine.sdk import Context, History
import strategies.p2_maker.p2_mention_noskew as M
from collections import Counter
cfg = json.load(open('config/fund.json'))
T0 = dt.datetime(2026, 12, 11, 15, tzinfo=dt.timezone.utc).timestamp()
bots = {d: M.MentionNoSkewMaker({'max_settle_days': d}) for d in (20, 30, 45)}
rows = []
for s in load_snaps():
    now = float(s['ts'])
    if now < T0:
        continue
    v = build_view(restore_sizes(s), {})
    ctx = Context(now=now, tick=0, bot='P2-03', pod='P2', cfg=cfg, acct=new_account('P2-03', 'P2', 5000, now),
                  equity=5000, view=v, history=History([]), limits=dict(LIMITS))
    out = {}
    for d, b in bots.items():
        live = [m for m in ctx.series(*b.p.series) if b.eligible(ctx, m)]
        live.sort(key=lambda m: (-(m.vol24 or 0.0), m.id))
        kept = live[:b.p.max_strikes]
        sized = [m for m in kept if int(min(b.p.size, b.p.vol_share * (m.vol24 or 0.0))) >= 1]
        out[d] = (Counter(m.event for m in live), Counter(m.event for m in kept), Counter(m.event for m in sized))
    rows.append((now, out))
print(f"{len(rows)} snaps since 12-11 15:00Z")
bind = sum(1 for _, o in rows if sum(o[20][0].values()) > 10)
print(f"live params (20d): snaps where eligible > max_strikes 10: {bind}/{len(rows)}")
dropped_calls = Counter(); elig_tot = Counter(); kept_tot = Counter(); sized_tot = Counter()
for now, o in rows:
    e, k, z = o[20]
    for ev in e:
        elig_tot[ev] += e[ev]; kept_tot[ev] += k.get(ev, 0); sized_tot[ev] += z.get(ev, 0)
        if k.get(ev, 0) == 0:
            dropped_calls[ev] += 1
print("per call (strike-snaps): eligible / kept by top-10 / sized>=1 ; snaps with the call fully cut")
for ev in sorted(elig_tot):
    print(f"  {ev[2:]:40s} {elig_tot[ev]:5d} {kept_tot[ev]:5d} {sized_tot[ev]:5d}   cut on {dropped_calls[ev]} snaps")
for d in (30, 45):
    extra = Counter()
    for _, o in rows:
        for ev, n in o[d][0].items():
            extra[ev] += n - o[20][0].get(ev, 0)
    print(f"max_settle_days {d}: extra eligible strike-snaps by call: { {k[2:]: v for k, v in extra.items() if v} }")
print("last 6 snaps (20d): eligible / kept / sized per snap")
for now, o in rows[-6:]:
    e, k, z = o[20]
    print(f"  {hm(now)} {sum(e.values()):3d} {sum(k.values()):3d} {sum(z.values()):3d}  {dict((x[22:], y) for x, y in e.items())}")
# Would the cut strikes even be sized? size = min(15, 0.25 * vol24) >= 1 needs vol24 >= 4.
b = bots[20]; cut_sized = Counter(); cut_all = Counter()
for s in load_snaps():
    now = float(s['ts'])
    if now < T0:
        continue
    ctx = Context(now=now, tick=0, bot='P2-03', pod='P2', cfg=cfg, acct=new_account('P2-03', 'P2', 5000, now),
                  equity=5000, view=build_view(restore_sizes(s), {}), history=History([]), limits=dict(LIMITS))
    live = sorted([m for m in ctx.series(*b.p.series) if b.eligible(ctx, m)], key=lambda m: (-(m.vol24 or 0.0), m.id))
    for m in live[b.p.max_strikes:]:
        cut_all[m.event[2:]] += 1
        sz = int(min(b.p.size, b.p.vol_share * (m.vol24 or 0.0)))
        if sz >= 1:
            cut_sized[m.event[2:]] += 1
print("cut strike-snaps that the size rule would still quote (vol24>=4):", dict(cut_sized), "of", dict(cut_all))
