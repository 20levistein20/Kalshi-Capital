"""BASISMR-303 K1, interim read 2 (2026-12-25): the SAME pre-registered computation as basismr303_k1_interim_2026-12-24.py, only the data pin moved to the newest data commit and the 12-24 window (ends 19:30Z, now complete) is counted. Original docstring follows. (2026-12-24). Read-only. Run: python3 -I research/notes/basismr303_k1_interim_2026-12-24.py
Inputs: research/notes/basismr_305_tape_merged.json.gz; meta/perp_tape.json and meta/perp_bars.json read with `git show`
from a PINNED commit of the `data` branch (so a re-run does not move with the 24 h rolling tape); engine/perps.py
(funding_instants, funding_rate, imported unchanged); config/fund.json.
REAL rule (as verified in BASISMR-303's review; help page not re-opened here): premium = [max(0,bid-ref) - max(0,ref-ask)]/ref
(touch as proxy for $1,000 impact prices), equal-weighted over valid OPEN rows in (previous 19:30Z, 19:30Z]; energy deadband
$0.0001 per contract, cap $0.01. Positive: longs pay. Valid row (basismr303_funding.py): bar open flag 1 and
spread <= max(4 x median open spread, 15 bps). Valid hours = rows x 2 min."""
import sys, os, io, json, gzip, hashlib, subprocess, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import numpy as np
import engine.perps as P

PIN = "e194788779684d3b7cf6efcf5e3bf648ee0433ff"   # data branch, 2026-12-25 00:08:50Z
K = "KXHHGASFUTURE"
PIN_OLD = "65c20964f61ef566789af0d65244a91421bfeecc"   # the 12-24 interim's pin: its 24 h tape (12-23 13:35Z -> 12-24 13:35Z) fills the gap between the merged file (ends 12-23 14:46Z) and today's tape (starts 12-24 00:08Z)
def show(path, pin=None):
    return json.loads(subprocess.run(["git", "-C", ROOT, "show", f"{pin or PIN}:{path}"], capture_output=True, check=True).stdout)
def z(d, h, mi=0): return dt.datetime(2026, 12, d, h, mi, tzinfo=dt.UTC).timestamp()
def iso(t): return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")

mpath = os.path.join(ROOT, "research/notes/basismr_305_tape_merged.json.gz")
M = json.load(gzip.open(mpath))[K]
R = show("meta/perp_tape.json")[K]
R_OLD = show("meta/perp_tape.json", PIN_OLD)[K]
B = show("meta/perp_bars.json")[K]
B_OLD = show("meta/perp_bars.json", PIN_OLD)[K]
B = sorted({b[0]: b for b in B_OLD + B}.values())   # newest bar row wins per slot
PC = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]
print("data commit", PIN)
print("sha256 basismr_305 tape", hashlib.sha256(open(mpath, "rb").read()).hexdigest()[:16])
print("bar row fields = [ts, mid, ref, spread, open]; open flag present:", all(len(b) == 5 and b[4] in (0, 1) for b in B))

mm = {r[0]: r for r in M}; rr = {r[0]: r for r in R}
lo, hi = max(min(mm), min(rr)), min(max(mm), max(rr))
om = {t for t in mm if lo <= t <= hi}; orr = {t for t in rr if lo <= t <= hi}
both = sorted(om & orr)
dis = [t for t in both if mm[t] != rr[t]]
print(f"overlap {iso(lo)} -> {iso(hi)}: {len(both)} shared timestamps, {len(dis)} disagree, only-merged {len(om-orr)}, only-24h {len(orr-om)}")
for t in dis[:10]: print("  DISAGREE", iso(t), mm[t], rr[t])
ro = {r[0]: r for r in R_OLD}
print(f"old-pin tape rows {len(ro)}; disagreements with new tape on shared timestamps: {sum(1 for t in ro if t in rr and ro[t] != rr[t])} of {sum(1 for t in ro if t in rr)}")
merged = {**mm, **ro, **rr}
rows = np.array([merged[t] for t in sorted(merged)], float)
ts, bid, ask, last, ref = rows.T
print(f"merged HH tape: {len(ts)} rows {iso(ts[0])} -> {iso(ts[-1])}; median row spacing {np.median(np.diff(ts)):.0f} s")

mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4
bts = np.array([b[0] for b in B]); bop = np.array([b[4] for b in B])
idx = np.searchsorted(bts, ts, side="right") - 1
opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
med = np.median(spr[opn & (spr < 60)]); cut = max(4 * med, 15); ok = opn & (spr <= cut)
prem = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4
gap = (mid - ref) / ref * 1e4
print(f"median open spread {med:.2f} bps, spread cut {cut:.2f} bps; valid {int(ok.sum())} of {len(ts)} rows; open but dropped on spread {int((opn & ~ok).sum())}")
# sensitivity: also drop rows whose [bid,ask,last,ref] repeat the previous row exactly
frozen = np.r_[False, np.all(rows[1:, 1:] == rows[:-1, 1:], axis=1)]

def real_rate(avg, px):
    lim = avg / 1e4 * px
    lim = 0.0 if abs(lim) < 0.0001 else max(-0.01, min(0.01, lim))
    return lim / px * 1e4

def paper(a, b):
    out = []
    for I in P.funding_instants(a, b, PC):
        j = int(np.searchsorted(ts, I))       # first tick at/after the instant, as the engine applies it
        if I > ts[-1] or j >= len(ts) or ts[j] - I > 600:
            out.append((I, None, None)); continue
        q = {"bid": bid[j], "ask": ask[j], "ref": ref[j]}
        out.append((I, P.funding_rate(q, PC) * 1e4, bool(ok[j])))
    return out

def window(label, a, b, partial=False):
    w = (ts > a) & (ts <= b); m = w & ok
    n = int(m.sum()); avg = prem[m].mean(); rate = real_rate(avg, mid[m][-1])
    wt = ts[w]
    gaps = np.diff(np.r_[a, wt, min(b, ts[-1])])
    print(f"\n=== {label}: ({iso(a)}, {iso(b)}] {'PARTIAL, NOT a K1 window' if partial else ''}")
    print(f"rows {int(w.sum())}, open {int((w & opn).sum())}, valid {n} ({n*2/60:.2f} h); largest tape gap {gaps.max()/60:.1f} min; >=12 h: {n*2/60 >= 12}")
    print(f"mean row spacing {np.diff(wt).mean():.1f} s (so rows x 2 min overstates hours when below 120 s); valid rows x mean spacing = {n*np.diff(wt).mean()/3600:.2f} h")
    print(f"first/last valid row {iso(ts[m][0])} / {iso(ts[m][-1])}")
    print(f"real mean premium {avg:+.2f} bps -> funding {rate:+.2f} bps/day; median row premium {np.median(prem[m]):+.2f}; valid rows with premium<0 {100*np.mean(prem[m] < 0):.0f}%, >0 {100*np.mean(prem[m] > 0):.0f}%")
    for name, x, y in (("evening 19:30-00:00Z", a, a + 4.5 * 3600), ("overnight 00:00-11:30Z", a + 4.5 * 3600, a + 16 * 3600), ("US 11:30-19:30Z", a + 16 * 3600, b)):
        s = m & (ts > x) & (ts <= y)
        if s.sum(): print(f"  {name:24s} rows {int(s.sum()):4d}  mean premium {prem[s].mean():+7.2f}  mean mid-ref gap {gap[s].mean():+7.2f}")
        else: print(f"  {name:24s} rows    0")
    f = m & ~frozen
    print(f"sensitivity, exact-repeat rows also dropped: valid {int(f.sum())} ({f.sum()*2/60:.2f} h), mean premium {prem[f].mean():+.2f}")
    print(f"sensitivity, open flag only (no spread filter): rows {int((w & opn).sum())}, mean premium {prem[w & opn].mean():+.2f}")
    brk = ((ts % 86400) >= 22 * 3600) & ((ts % 86400) < 23 * 3600)    # 22-23Z = CME daily break in EST (303's reading)
    bk = w & ok & brk; e = m & ~brk
    if bk.sum():
        print(f"daily-break rows 22:00-23:00Z counted as valid: {int(bk.sum())}, distinct ref values {len(set(ref[bk]))}, mean premium {prem[bk].mean():+.2f}")
    print(f"sensitivity, 22:00-23:00Z excluded: valid {int(e.sum())} ({e.sum()*2/60:.2f} h), mean premium {prem[e].mean():+.2f}")
    pp = paper(a, b)
    for I, r, v in pp:
        print(f"  paper instant {iso(I)}: " + ("not reached / no row" if r is None else f"{r:+.2f} bps ({'valid' if v else 'NOT-VALID'} row)"))
    got = [r for _, r, _ in pp if r is not None]
    tot = sum(got)
    print(f"paper sum over {len(got)} of {len(pp)} instants {tot:+.2f} bps" + (f"/day; paper/real {tot/rate:.2f}x" if not partial and abs(rate) > 1e-9 else " (partial)"))
    return n, avg, rate

c = window("check window ending 12-21 19:30Z (before K1)", z(20, 19, 30), z(21, 19, 30))
print(f"reproduction of BASISMR-303 (-33.41 bps, 619 rows): premium diff {c[1] - (-33.41):+.3f} bps, rows diff {c[0] - 619:+d}")
W = [window("K1 window ending 12-22 19:30Z", z(21, 19, 30), z(22, 19, 30)),
     window("K1 window ending 12-23 19:30Z", z(22, 19, 30), z(23, 19, 30))]
W.append(window("K1 window ending 12-24 19:30Z (Christmas Eve, HH shut 18:45Z)", z(23, 19, 30), z(24, 19, 30)))

counted = [w for w in W if w[0] * 2 / 60 >= 12]
vals = [w[1] for w in counted]
print(f"\n=== K1 TALLY: {len(counted)} of 10 windows; positive {sum(v > 0 for v in vals)} (kill at 4); median premium {np.median(vals):+.2f} bps (kill if above -15 over the 10)")
