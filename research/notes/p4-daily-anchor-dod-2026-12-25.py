"""P4 daily-anchor day-over-day study. READ-ONLY on data/. Run: python3 research/notes/p4-daily-anchor-dod-2026-12-25.py
Crossing = strike where the YES mid crosses 0.5, linear between the first adjacent rung pair (full strike list) with
mid>=0.5 then mid<0.5; both rungs must have yb AND ya. 'S-style' variant mimics p4_gas_ladder_drift.crossing:
rung value = mid if two-sided, else the bid if bid>=0.5, else unusable; probit-linear interpolation."""
import sys, re, time, json, collections, statistics as st
from math import erf, sqrt
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
DATA = "/home/claude/kalshi-capital/data"
T0 = 1797638400.0  # 2026-12-19 00:00Z
ID = re.compile(r"^K:KXAAAGAS([DW])-(\d{2}[A-Z]{3}\d{2})-([\d.]+)$")
Z = lambda t: time.strftime("%m-%d %H:%MZ", time.gmtime(t))
def probit(p):
    p = min(0.99, max(0.01, p)); lo, hi = -6.0, 6.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if 0.5 * (1 + erf(mid / sqrt(2))) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2
def cross_lin(rs):
    rs = sorted(rs); mid = [((b + a) / 2 if b is not None and a is not None else None) for _, b, a in rs]
    for i in range(1, len(rs)):
        if mid[i] is not None and mid[i] < 0.5:
            if mid[i-1] is None or mid[i-1] < 0.5: return None
            k0, k1, v0, v1 = rs[i-1][0], rs[i][0], mid[i-1], mid[i]
            return k0 + (k1 - k0) * (v0 - 0.5) / (v0 - v1)
    return None
def cross_S(rs):
    rs = sorted(rs); val = []
    for _, b, a in rs:
        val.append((b + a) / 2 if b is not None and a is not None else (b if b is not None and b >= 0.5 else None))
    for i in range(len(rs)):
        if val[i] is None or val[i] >= 0.5: continue
        if i == 0 or val[i-1] is None or val[i-1] < 0.5: return None
        za, zb = probit(val[i-1]), probit(val[i]); k0, k1 = rs[i-1][0], rs[i][0]
        return k0 + (k1 - k0) * za / (za - zb)
    return None

S = collections.defaultdict(list)   # event -> [dict(ts, lin, S, nr, close, open)]
frame_ts = []; at12 = {}
for fr in panel.frames(DATA, start=T0):
    ts = fr["ts"]; frame_ts.append(ts); ev = collections.defaultdict(list); meta = {}
    for m in fr.get("markets") or []:
        mt = ID.match(m.get("id", ""))
        if mt and mt.group(1) == "D" and (m.get("strike") or {}).get("floor") is not None:
            e = "KXAAAGASD-" + mt.group(2); ev[e].append((float(m["strike"]["floor"]), m.get("yb"), m.get("ya"))); meta[e] = (m["close"], m["open"])
    for e, r in ev.items():
        S[e].append(dict(ts=ts, lin=cross_lin(r), S=cross_S(r), nr=len(r), close=meta[e][0], open=meta[e][1]))
    day = Z(ts)[:5]
    if day not in at12 or abs(ts % 86400 - 43200) < at12[day][0]: at12[day] = (abs(ts % 86400 - 43200), ts, sorted(ev))
def near(rows, tod_h, key="lin", tol=1800):
    best = min(rows, key=lambda r: abs((r["ts"] % 86400) - tod_h * 3600), default=None)
    return best if best and abs((best["ts"] % 86400) - tod_h * 3600) <= tol and best[key] is not None else None
f4 = lambda x: "  --  " if x is None else f"{x:.4f}"
c = lambda x: "  --  " if x is None else f"{x*100:+.2f}c"
print("frames", len(frame_ts), Z(frame_ts[0]), "->", Z(frame_ts[-1]))
print("nearest-12Z frame per day -> open D events in it:", {d: (Z(v[1]), v[2]) for d, v in sorted(at12.items())})
print("\n(1)(2) per event: frames listed | two-sided-straddle frames (lin) | S-style frames | first-qual | 13Z | 14Z | last-qual")
E1 = sorted(S); res = {}
for e in E1:
    rows = S[e]; q = [r for r in rows if r["lin"] is not None]; qs = [r for r in rows if r["S"] is not None]
    pre = [r for r in q if r["ts"] < rows[0]["close"]]
    r13, r14 = near(rows, 13), near(rows, 14)
    d13 = [r for r in rows if Z(r["ts"])[:5] == Z(r["open"])[:5]]  # frames on listing day
    r13 = near(d13, 13) if d13 else None; r14 = near(d13, 14)
    last = pre[-1] if pre else None; lastS = [r for r in qs if r["ts"] < rows[0]["close"]]; lastS = lastS[-1] if lastS else None
    res[e] = dict(first=q[0] if q else None, r13=r13, r14=r14, last=last, lastS=lastS, nfr=len(rows), nq=len(q), nqs=len(qs), close=rows[0]["close"])
    print(f"{e[-6:]} listed {Z(rows[0]['ts'])} close {Z(rows[0]['close'])} frames {len(rows):2d} qual {len(q):2d} S-style {len(qs):2d} rungs {min(r['nr'] for r in rows)}-{max(r['nr'] for r in rows)} | "
          f"first {Z(q[0]['ts'])[6:] if q else '--'} {f4(q[0]['lin'] if q else None)} | 13Z {Z(r13['ts'])[6:] if r13 else '--'} {f4(r13['lin'] if r13 else None)} (rungs {r13['nr'] if r13 else '-'}) | "
          f"14Z {f4(r14['lin'] if r14 else None)} | last {Z(last['ts']) if last else '--'} {f4(last['lin'] if last else None)} | lastS {Z(lastS['ts'])[6:] if lastS else '--'} {f4(lastS['S'] if lastS else None)}")
print("\n(3) roll jumps. A(n)=crossing of the open daily nearest a fixed clock time on UTC day n (event dated n+1). 13.00h is the")
print("    brief; 13.67h and 14.17h are robustness clocks because the first listing frame is sparse (3-10 rungs, wide spreads)")
for clk in (13.0, 13.67, 14.17):
    A = {}
    for e in E1:
        d13 = [r for r in S[e] if Z(r["ts"])[:5] == Z(r["open"])[:5]]
        r = near(d13, clk) if d13 else None
        if r: A[Z(r["ts"])[:5]] = (e, r["lin"], r["ts"], r["nr"])
    days = sorted(A); jumps = []
    print(f"  clock {clk:.2f}h UTC:")
    for d0, d1 in zip(days, days[1:]):
        j = A[d1][1] - A[d0][1]; jumps.append(j)
        print(f"    {d0}->{d1}: {A[d0][0][-6:]}@{Z(A[d0][2])[6:]} {A[d0][1]:.4f} (nr {A[d0][3]}) -> {A[d1][0][-6:]}@{Z(A[d1][2])[6:]} {A[d1][1]:.4f} (nr {A[d1][3]})  jump {c(j)} {'FLAG>=1.10c' if abs(j) >= 0.011 else ''}")
    print("    n jumps", len(jumps), "flagged", sum(abs(j) >= 0.011 for j in jumps), "mean|j|", f"{st.mean(abs(j) for j in jumps)*100:.2f}c", "median|j|", f"{st.median(abs(j) for j in jumps)*100:.2f}c")
print("  roll as the bot sees it: last qual crossing of D(n) (pre-close) -> first qual crossing of D(n+1)")
for a, b in zip(E1, E1[1:]):
    la, fb = res[a]["last"], res[b]["first"]
    if la and fb:
        j = fb["lin"] - la["lin"]
        print(f"  {a[-6:]}@{Z(la['ts'])[6:]} {la['lin']:.4f} -> {b[-6:]}@{Z(fb['ts'])[6:]} {fb['lin']:.4f} jump {c(j)} gap {(fb['ts']-la['ts'])/3600:.1f}h {'FLAG' if abs(j)>=0.011 else ''}")
print("\n(4) same-day drift of one event: 13Z read -> 14Z read, and 13Z -> last pre-close qualifying read, max |excursion| from 13Z read")
for e in E1:
    r = res[e]; r13 = r["r13"]
    if not r13: continue
    ex = [x["lin"] - r13["lin"] for x in S[e] if x["lin"] is not None and x["ts"] > r13["ts"] and x["ts"] < r["close"]]
    d14 = (r["r14"]["lin"] - r13["lin"]) if r["r14"] else None
    dl = (r["last"]["lin"] - r13["lin"]) if r["last"] and r["last"]["ts"] > r13["ts"] else None
    print(f"  {e[-6:]} 13Z {r13['lin']:.4f} d14 {c(d14)} d_last {c(dl)} (last@{Z(r['last']['ts'])[6:] if r['last'] else '--'}) maxexc {c(max(ex, key=abs) if ex else None)} nq-after13 {len(ex)}")
print("\n(5) settlement vs crossing")
o = panel.outcomes(DATA); sv = json.load(open(DATA + "/meta/settle_values.json"))
for e in E1:
    pay = sorted((float(k.rsplit("-", 1)[1]), v[0]) for k, v in o.items() if k.startswith("K:" + e + "-"))
    if not pay: print(f"  {e[-6:]}: no outcomes on file"); continue
    lo = max([k for k, p in pay if p >= 0.5], default=None); hi = min([k for k, p in pay if p < 0.5], default=None)
    v = (sv.get("K:" + e) or {}).get("v")
    for lab, r in (("last", res[e]["last"]), ("13Z", res[e]["r13"])):
        if not r: print(f"  {e[-6:]} {lab}: no qualifying read"); continue
        x = r["lin"]; err = 0.0 if lo is not None and hi is not None and lo <= x <= hi else (lo - x if lo is not None and x < lo else x - hi)
        print(f"  {e[-6:]} {lab}@{Z(r['ts'])[6:]} x {x:.4f} bucket (>{lo}, <={hi}] rungs {len(pay)} dist_to_bucket {c(err)} | engine settle_values v {v} err {c(x - v) if v else '--'}")
