"""Pre-call YES drift on earnings-mention strikes (READ-ONLY: data/snaps). Question: do mention books drift toward YES
as the call approaches? If so, a NO-skew maker holding inventory into the call is short a predictable drift.
Per strike: YES mid in the first snapshot and in the last snapshot before min(call start, now); two-sided books only,
spread < 20c at both ends. Window split at the bot's leave time (ticker date 04:00Z). Call starts from call_calendar.md.
Usage: python3 pods/P2/research/mention_drift.py"""
import glob, gzip, json, os, statistics, collections, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
CALLS = {"ADBE-26DEC09": "2026-12-09 22:00", "AVGO-26DEC09": "2026-12-09 22:00", "MTN-26DEC09": "2026-12-09 22:00",
         "CIEN-26DEC10": "2026-12-10 13:30", "COST-26DEC10": "2026-12-10 22:00", "ORCL-26DEC10": "2026-12-14 22:00"}
LEAVE = {"26DEC09": "2026-12-09 04:00", "26DEC10": "2026-12-10 04:00"}
paths = {}
for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(f))
    if not d.get("ok", True):
        continue
    ts = d["ts"]
    for m in d.get("markets", []):
        i = m.get("id", "")
        if "KXEARNINGSMENTION" not in i:
            continue
        ev = i.split("KXEARNINGSMENTION")[1].rsplit("-", 1)[0]
        if ev not in CALLS or ts >= U(CALLS[ev]):
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya - yb >= 0.20 or yb <= 0:
            continue
        paths.setdefault((ev, i), []).append((ts, (yb + ya) / 2))
rows = collections.defaultdict(list)
for (ev, i), p in paths.items():
    p.sort()
    if len(p) < 2:
        continue
    lv = U(LEAVE[ev.split("-")[1]])
    pre = [x for x in p if x[0] <= lv]
    post = [x for x in p if x[0] >= lv]
    tot = p[-1][1] - p[0][1]
    a = (pre[-1][1] - pre[0][1]) if len(pre) >= 2 else None
    b = (post[-1][1] - post[0][1]) if len(post) >= 2 else None
    rows[ev].append((p[0][1], tot, a, b, (p[-1][0] - p[0][0]) / 3600))
allt, allb = [], []
print(f"{'event':14s} {'n':>3s} {'hrs':>5s} {'mid0':>5s} {'drift':>6s} {'up/dn':>7s} {'pre-leave':>9s} {'leave->call':>11s}")
for ev, r in sorted(rows.items()):
    tot = [x[1] for x in r]; a = [x[2] for x in r if x[2] is not None]; b = [x[3] for x in r if x[3] is not None]
    allt.append(statistics.mean(tot)); allb += b
    up = sum(1 for x in tot if x > 0.005); dn = sum(1 for x in tot if x < -0.005)
    f = lambda v: f"{100*statistics.mean(v):+.1f}c" if v else "-"
    print(f"{ev:14s} {len(r):3d} {statistics.median(x[4] for x in r):5.1f} {statistics.mean(x[0] for x in r):5.2f} "
          f"{f(tot):>6s} {up:3d}/{dn:<3d} {f(a):>9s} {f(b):>11s}")
print(f"event-mean drift {100*statistics.mean(allt):+.2f}c over {len(allt)} events "
      f"(SE across events {100*statistics.stdev(allt)/len(allt)**.5:.2f}c)")
