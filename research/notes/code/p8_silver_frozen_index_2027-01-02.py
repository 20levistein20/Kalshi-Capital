#!/usr/bin/env python3
"""P8 quant, 2027-01-02, trader request (11): the silver perp's index (tape column 5, `ref`) freezes when the spot market is
shut while the perp mid keeps trading. How long, how far apart, and which of the two (frozen ref or live perp mid) is the
better read of the KXSILVERD print?  Gold is the control (the trader saw its index refresh every bar).

Run: python3 -I research/notes/code/p8_silver_frozen_index_2027-01-02.py > research/notes/code/p8_silver_frozen_index_2027-01-02.out.txt
Read-only: engine.perptape.stitch (archive + live tape) and data/meta/settle_values.json. No Kalshi call, nothing under data/ written.
Tape row = [ts, bid, ask, last, ref]. mid = (bid+ask)/2. ref age = seconds since the ref value last changed (a row with an
unchanged ref extends the age; the first row of the tape starts at 0, so ages of the first stretch are lower bounds).
Print unit: KXSILVERD / KXGOLDD print = 10 x silver perp index (42.27 vs 4.2272); gold print = 1000 x gold perp index (3577.91 vs 3.578).
"""
import json, math, sys, bisect, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from engine import perptape

DATA = Path(__file__).resolve().parents[3] / "data"
def iso(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")

tape = perptape.stitch(DATA)
sv = json.load(open(DATA / "meta" / "settle_values.json"))

def series(tk):
    rows = [r for r in tape.get(tk, []) if r[4]]
    out = []  # (ts, mid, ref, age_s)
    last_ref, since = None, None
    for r in rows:
        ts, b, a, l, ref = r[:5]
        mid = (b + a) / 2 if (b and a) else (l or None)
        if ref != last_ref:
            last_ref, since = ref, ts
        out.append((ts, mid, ref, ts - since))
    return out

def episodes(s, min_h=4.0):
    eps, cur = [], None
    for ts, mid, ref, age in s:
        if age >= min_h * 3600:
            if cur is None or ref != cur["ref"]:
                cur = {"ref": ref, "t0": ts - age, "t1": ts, "gmax": 0.0, "mid_end": mid}
                eps.append(cur)
            cur["t1"] = ts; cur["mid_end"] = mid
            if mid: cur["gmax"] = max(cur["gmax"], abs(math.log(mid / ref)) * 1e4)
    return eps

for tk in ("KXSILVERPERP", "KXGOLDPERP"):
    s = series(tk)
    print(f"\n== {tk}: {len(s)} rows {iso(s[0][0])} .. {iso(s[-1][0])}")
    ages = sorted(a for _, _, _, a in s)
    for q in (0.5, 0.9, 0.99):
        print(f"  ref age q{int(q*100)}: {ages[int(q*(len(ages)-1))]/3600:.1f} h")
    print(f"  share of rows with ref age > 4 h: {sum(1 for a in ages if a>4*3600)/len(ages):.1%}   > 12 h: {sum(1 for a in ages if a>12*3600)/len(ages):.1%}")
    print("  frozen stretches (ref unchanged >= 4 h): start .. last row, length h, ref, max |ln(mid/ref)| bp during, mid at end")
    for e in episodes(s):
        print(f"   {iso(e['t0'])} .. {iso(e['t1'])}  {(e['t1']-e['t0'])/3600:5.1f} h  ref {e['ref']}  max gap {e['gmax']:.0f} bp  mid_end {e['mid_end']:.4f}")

print("\n== Print against the two reads, per settled event (print x0.1 for silver, x0.001 for gold)")
for ser, tk, scale in (("KXSILVERD", "KXSILVERPERP", 0.1), ("KXGOLDD", "KXGOLDPERP", 0.001)):
    s = series(tk); tsl = [x[0] for x in s]
    ev = sorted((v["close"], v["v"], k) for k, v in sv.items() if v.get("series") == ser)
    print(f"\n{ser}: {len(ev)} events; error = ln(print/ read) in bp; age = ref age at that row")
    print("  close        print   h_before  ref_age_h   err_ref_bp  err_mid_bp")
    acc = {h: {"ref": [], "mid": []} for h in (24, 12, 6, 3, 1)}
    for close, pr, k in ev:
        pr = pr * scale
        for h in (24, 12, 6, 3, 1):
            t = close - h * 3600
            i = bisect.bisect_right(tsl, t) - 1
            if i < 0 or t - tsl[i] > 600 or not s[i][1]: continue
            _, mid, ref, age = s[i]
            er, em = math.log(pr / ref) * 1e4, math.log(pr / mid) * 1e4
            acc[h]["ref"].append(er); acc[h]["mid"].append(em)
            if h in (24, 3):
                print(f"  {iso(close)}  {pr:8.4f}  {h:3d}h   {age/3600:7.1f}   {er:9.0f}   {em:9.0f}")
    print("  summary (n events, mean abs error bp, rms bp): ref | perp mid")
    for h, d in acc.items():
        if d["ref"]:
            f = lambda x: (len(x), sum(abs(v) for v in x)/len(x), math.sqrt(sum(v*v for v in x)/len(x)))
            print(f"   {h:2d} h before: ref n={f(d['ref'])[0]} mae {f(d['ref'])[1]:.0f} rms {f(d['ref'])[2]:.0f}  |  mid mae {f(d['mid'])[1]:.0f} rms {f(d['mid'])[2]:.0f}")
