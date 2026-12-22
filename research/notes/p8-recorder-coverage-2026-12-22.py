"""P8 recorder coverage audit (read-only, no look-ahead question: this audits the RECORD, not a trade rule).
For each episode frame (data/episodes/*/steps.jsonl.gz) find the full-universe snapshot taken at the same tick
(data/snaps/<day>/<HHMM>.json.gz, nearest within 12 min) and count, per daily/weekly commodity ladder event,
how many of its LIVE rungs (status active, two-sided, mid between 3c and 97c) the episode recorded.
Run: python3 -I research/notes/p8-recorder-coverage-2026-12-22.py"""
import gzip, json, glob, os, datetime as dt
from collections import defaultdict
LAD = ["KXWTI","KXBRENTD","KXBRENTW","KXGOLDD","KXGOLDW","KXSILVERD","KXNATGASD","KXNATGASW","KXCOPPERD","KXCOPPERW",
       "KXAAAGASD","KXAAAGASW","KXDIESELD","KXDIESELW"]
def load(p): return json.load(gzip.open(p, "rt"))
snaps = {}
for p in sorted(glob.glob("data/snaps/*/*.json.gz")):
    day, hm = p.split("/")[-2], os.path.basename(p)[:4]
    d = load(p); snaps[d["ts"]] = d
sts = sorted(snaps)
frames = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for l in f:
            r = json.loads(l); frames.append((r["ts"], set(r["books"])))
rows = []   # (series, ev, ts, live, rec, minutes_to_close)
for ts, rec in frames:
    j = min(sts, key=lambda s: abs(s - ts))
    if abs(j - ts) > 720: continue
    sn = snaps[j]
    ev = defaultdict(list)
    for m in sn["markets"]:
        if m["series"] not in LAD or m.get("status") != "active": continue
        if m.get("yb") is None or m.get("ya") is None: continue
        mid = (m["yb"] + m["ya"]) / 2
        if not 0.03 <= mid <= 0.97: continue
        ev[(m["series"], m["event"])].append(m)
    for (s, e), ms in ev.items():
        ntc = min(m["close"] for m in ms) - ts
        n_rec = sum(1 for m in ms if m["id"][2:] in rec)
        rows.append((s, e, ts, len(ms), n_rec, ntc / 60))
print("frames", len(frames), "snaps", len(sts), "ladder-event observations", len(rows))
print("\nPer series: mean live rungs, mean recorded, share recorded, and share of observations with ZERO rungs recorded")
by = defaultdict(list)
for r in rows: by[r[0]].append(r)
for s in LAD:
    v = by.get(s)
    if not v: continue
    live = sum(x[3] for x in v); rec = sum(x[4] for x in v)
    zero = sum(1 for x in v if x[4] == 0)
    print(f"{s:10s} obs {len(v):4d} live/obs {live/len(v):5.1f} rec/obs {rec/len(v):5.1f} share {rec/live:5.1%} zero-rung obs {zero/len(v):5.1%}")
print("\nDaily ladders only (series ending D, event closes within 24 h): share of live rungs recorded by minutes to close")
bins = [(0, 60), (60, 120), (120, 240), (240, 480), (480, 1440)]
for s in ["KXWTI", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXNATGASD", "KXCOPPERD"]:
    out = []
    for lo, hi in bins:
        v = [x for x in by.get(s, []) if lo <= x[5] < hi]
        live = sum(x[3] for x in v); rec = sum(x[4] for x in v)
        out.append(f"{lo}-{hi}m: {rec}/{live} ({rec/live:.0%}, n={len(v)})" if live else f"{lo}-{hi}m: n=0")
    print(f"{s:10s}", " | ".join(out))

# ---- cut 2: body rungs (mid 0.15-0.85) vs wings, and what the 160 slots are spent on
print("\nBody rungs (mid 0.15-0.85) vs wings (0.03-0.15 / 0.85-0.97): share recorded, all frames")
body = defaultdict(lambda: [0, 0]); wing = defaultdict(lambda: [0, 0])
fam = defaultdict(int); nfr = 0
for ts, rec in frames:
    j = min(sts, key=lambda s: abs(s - ts))
    if abs(j - ts) > 720: continue
    nfr += 1
    sn = snaps[j]
    for t in rec: fam[t.split("-")[0]] += 1
    for m in sn["markets"]:
        if m["series"] not in LAD or m.get("status") != "active" or m.get("yb") is None or m.get("ya") is None: continue
        mid = (m["yb"] + m["ya"]) / 2
        if not 0.03 <= mid <= 0.97: continue
        b = body if 0.15 <= mid <= 0.85 else wing
        b[m["series"]][0] += 1
        b[m["series"]][1] += 1 if m["id"][2:] in rec else 0
for s in LAD:
    if body[s][0]:
        print(f"{s:10s} body {body[s][1]}/{body[s][0]} ({body[s][1]/body[s][0]:.0%})   wings {wing[s][1]}/{wing[s][0]} ({(wing[s][1]/wing[s][0] if wing[s][0] else 0):.0%})")
ladder_slots = sum(c for s, c in fam.items() if s in LAD) / nfr
hz = sum(c for s, c in fam.items() if s.startswith("KXHORMUZ")) / nfr
print(f"\nSlots per frame (of 160): the 14 ladder series above {ladder_slots:.1f}; KXHORMUZ* {hz:.1f}; everything else {160-ladder_slots-hz:.1f}")
print("Top non-ladder families by slots/frame:", sorted(((round(c/nfr,1), s) for s, c in fam.items() if s not in LAD), reverse=True)[:10])
tot_live = defaultdict(int); n = 0
for ts, rec in frames:
    j = min(sts, key=lambda s: abs(s - ts))
    if abs(j - ts) > 720: continue
    n += 1
    for m in snaps[j]["markets"]:
        if m["series"] in LAD and m.get("status") == "active" and m.get("yb") is not None and m.get("ya") is not None and 0.03 <= (m["yb"]+m["ya"])/2 <= 0.97:
            tot_live[m["series"]] += 1
print(f"Live two-sided ladder rungs per frame, all 14 series: {sum(tot_live.values())/n:.1f}  (recorded {ladder_slots:.1f})")
