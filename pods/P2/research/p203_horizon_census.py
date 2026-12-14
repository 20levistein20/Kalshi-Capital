"""P2-03 W51 horizon census (PM P2, 2026-12-14 20:3xZ). CIO R5 (ops/cio/rulings-2026-12-14.md): seat the 120-d horizon as a
mutant with --parent P2-03. Question: on every archived snap, what does max_settle_days 120 add over the live 20, which calls,
how sizable, and does the vol24 top-10 cut make a superset mutant displace strikes P2-03 already quotes (overlap / tally
cannibalisation)? No look-ahead: each snap is evaluated with only its own state. Reuses the coverage-census plumbing."""
import sys, json, datetime as dt
sys.path.insert(0, '.'); sys.path.insert(0, 'pods/P2/research')
from p2_gate_count_audit import load_snaps, restore_sizes, hm, LIMITS
from engine.runner import build_view
from engine.model import new_account
from engine.sdk import Context, History
import strategies.p2_maker.p2_mention_noskew as M
from collections import Counter, defaultdict
cfg = json.load(open('config/fund.json'))
b20, b120 = M.MentionNoSkewMaker({'max_settle_days': 20}), M.MentionNoSkewMaker({'max_settle_days': 120})
n = 0; add_snaps = 0; add_ss = Counter(); add_sized = Counter(); add_vol = defaultdict(float); overlap = []; displaced = 0
exp_days = {}; mids = defaultdict(list)
for s in load_snaps():
    now = float(s['ts']); n += 1
    v = build_view(restore_sizes(s), {})
    ctx = Context(now=now, tick=0, bot='P2-03', pod='P2', cfg=cfg, acct=new_account('P2-03', 'P2', 5000, now),
                  equity=5000, view=v, history=History([]), limits=dict(LIMITS))
    L20 = [m for m in ctx.series(*b20.p.series) if b20.eligible(ctx, m)]
    L120 = [m for m in ctx.series(*b120.p.series) if b120.eligible(ctx, m)]
    ids20 = {m.id for m in L20}
    extra = [m for m in L120 if m.id not in ids20]
    if extra:
        add_snaps += 1
    for m in extra:
        add_ss[m.event] += 1; add_vol[m.event] += (m.vol24 or 0.0)
        exp_days[m.event] = round(((m.exp or m.close) - now) / 86400.0, 1)
        mids[m.event].append(round((m.yb + m.ya) / 2, 2))
        if int(min(b120.p.size, b120.p.vol_share * (m.vol24 or 0.0))) >= 1:
            add_sized[m.event] += 1
    key = lambda m: (-(m.vol24 or 0.0), m.id)
    k20 = {m.id for m in sorted(L20, key=key)[:10]}; k120 = {m.id for m in sorted(L120, key=key)[:10]}
    if extra:
        displaced += len(k20 - k120)
        overlap.append((hm(now), len(k20), len(k120), len(k20 & k120), len(k20 - k120)))
print(f"{n} snaps; snaps where 120d adds strikes: {add_snaps}")
print("extra strike-snaps by call (eligible / sized>=1 / mean vol24 / days-to-exp at last sight):")
for ev in sorted(add_ss):
    print(f"  {ev:40s} {add_ss[ev]:5d} {add_sized[ev]:5d} {add_vol[ev]/add_ss[ev]:8.1f}  exp+{exp_days[ev]}d  mids {sorted(set(mids[ev]))[:6]}")
print(f"superset mutant (<=120d, top-10): P2-03 top-10 strikes displaced, summed over snaps: {displaced}")
print("last 8 snaps with extras: hh:mm kept20 kept120 shared kept20-not-in-120")
for r in overlap[-8:]:
    print("  ", *r)

# --- v2 (20:36Z, after committee): the shipped m2 keys the floor on the LISTING (exp - call day > 20.5 d), not exp - now.
# Check against P2-03 (live 20 d): strikes / calls ever eligible for both bots, at the same snap or at any time.
import strategies.p2_maker.p2_mention_noskew_m2 as M2
bm2 = M2.MentionNoSkewMaker({})
ever20, everm2, ev20, evm2 = set(), set(), set(), set(); same = 0; m2_ss = Counter(); m2_sized = Counter(); m2_top = Counter()
for s in load_snaps():
    now = float(s['ts'])
    v = build_view(restore_sizes(s), {})
    ctx = Context(now=now, tick=0, bot='P2-03', pod='P2', cfg=cfg, acct=new_account('P2-03', 'P2', 5000, now),
                  equity=5000, view=v, history=History([]), limits=dict(LIMITS))
    A = [m for m in ctx.series(*b20.p.series) if b20.eligible(ctx, m)]
    B = [m for m in ctx.series(*bm2.p.series) if bm2.eligible(ctx, m)]
    same += len({m.id for m in A} & {m.id for m in B})
    ever20 |= {m.id for m in A}; everm2 |= {m.id for m in B}; ev20 |= {m.event for m in A}; evm2 |= {m.event for m in B}
    for m in B:
        m2_ss[m.event] += 1
        if int(min(bm2.p.size, bm2.p.vol_share * (m.vol24 or 0.0))) >= 1:
            m2_sized[m.event] += 1
    for m in sorted(B, key=lambda m: (-(m.vol24 or 0.0), m.id))[:bm2.p.max_strikes]:
        m2_top[m.event] += 1
print(f"\nv2 shipped m2: strike-snaps eligible for both at once: {same}; strikes ever eligible for both: {len(ever20 & everm2)}; "
      f"calls ever shared: {sorted(e[22:] for e in ev20 & evm2)}")
for ev in sorted(m2_ss):
    print(f"  m2 {ev:40s} eligible {m2_ss[ev]:4d} sized {m2_sized[ev]:4d} in top-10 {m2_top[ev]:4d}")
