"""Gate pass-through monitor for P3's live bots (read-only, data/snaps). Run it every PM shift.

Newest LESSONS rule (P4-04): "a bot whose normal state is 'no orders' must log what its gates let through ... zero
in-window events for a series that listed today is an outage." P3-03 and P3-05 have never ordered, and their seated
code logs only trades/events, so their idle state looks exactly like an outage. Editing seated code is not open to
the PM, so this runs each bot's OWN gate code (seated PARAMS) on every snapshot and prints what it lets through:

  P3-03 ladders():   subject-sides with >= 2 rungs inside min_minutes (what scan() can test), and markets in them
  P3-05 collect():   (und, close) keys inside [min_minutes, max_hours] that hold BOTH a threshold ladder and
                     brackets (the only keys where a stale bracket can be priced), and brackets in them
  P3-06 candidates() pre-model gate: subjects in [min_hours, max_days] with >= 4 bracket rows, and bracket
                     markets whose YES bid or ask lies in [y_lo, y_hi] (its quote band)

A snapshot where any count is 0 while the series has active markets is flagged OUTAGE?. Usage:
  python3 pods/P3/research/gate_counts.py [hours back, default 24]
"""
import glob, gzip, json, sys, time

sys.path.insert(0, ".")
from types import SimpleNamespace as NS
from engine.model import Market
from fund.subjects import subject_key
from strategies.p3_ranges.p3_monotone_arb import ThresholdMonotoneArb
from strategies.p3_ranges.p3_stale_pickoff import StaleBracketPickoff
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker, centre


def make(cls):
    b = cls.__new__(cls)
    b.p = NS(**cls.PARAMS)
    return b


A, S, T = make(ThresholdMonotoneArb), make(StaleBracketPickoff), make(BracketTailMaker)
ALL = set(A.p.series) | set(S.p.bracket_series) | set(S.p.threshold_series) | set(T.p.series)


class Ctx:
    def __init__(self, ts, ms):
        self.now, self.markets = ts, ms

    def subject(self, m):
        return subject_key(m)


hours = float(sys.argv[1]) if len(sys.argv) > 1 else 24.0
files = sorted(glob.glob("data/snaps/*/*.json.gz"))
rows, flags = [], 0
for f in files:
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    if s["ts"] < time.time() - 3600 * hours:
        continue
    ms = [Market(d) for d in s["markets"] if d.get("series") in ALL and d.get("status", "active") == "active"]
    ctx = Ctx(s["ts"], ms)
    lad = {k: v for k, v in A.ladders(ctx).items() if len(v) >= 2}
    a_sub, a_mk = len(lad), sum(len(v) for v in lad.values())
    ths, brs = S.collect(ctx)
    both = [k for k in brs if k in ths and ths[k]]
    s_key, s_br = len(both), sum(len(brs[k]) for k in both)
    lo_t, hi_t = ctx.now + T.p.min_hours * 3600.0, ctx.now + T.p.max_days * 86400.0
    groups, band = {}, 0
    for m in ms:
        if m.get("series") not in T.p.series or m.get("close") is None or not (lo_t <= m.get("close") <= hi_t):
            continue
        if centre(m) is None or (m.get("yb") is None and m.get("ya") is None):
            continue
        groups.setdefault(ctx.subject(m), []).append(m)
        if any(x is not None and T.p.y_lo <= x <= T.p.y_hi for x in (m.get("yb"), m.get("ya"))):
            band += 1
    t_sub = sum(1 for v in groups.values() if len(v) >= 4)
    bad = [n for n, v in (("P3-03", a_sub), ("P3-05", s_key), ("P3-06", t_sub)) if v == 0]
    flags += bool(bad)
    rows.append((time.strftime("%m-%d %H:%MZ", time.gmtime(s["ts"])), len(ms), a_sub, a_mk, s_key, s_br, t_sub, band,
                 ("OUTAGE? " + ",".join(bad)) if bad else ""))

print(f"{'snapshot':<12} {'mkts':>5} | P3-03 subj mkts | P3-05 keys brkts | P3-06 subj band")
for r in rows:
    print(f"{r[0]:<12} {r[1]:>5} | {r[2]:>10} {r[3]:>4} | {r[4]:>10} {r[5]:>5} | {r[6]:>10} {r[7]:>4}  {r[8]}")
if rows:
    for i, n in ((2, "P3-03 subject-sides"), (4, "P3-05 paired keys"), (6, "P3-06 subjects")):
        v = [r[i] for r in rows]
        print(f"{n}: min {min(v)} median {sorted(v)[len(v) // 2]} max {max(v)}")
print(f"snapshots: {len(rows)} in the last {hours:g} h; flagged: {flags}")
