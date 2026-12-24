"""Control for p8-earlyclose-247-2026-12-24: on ordinary days (futures open to 22:00Z) does the Brent / natgas
daily ladder's implied sd per sqrt-hour also fall in the last 3.2 h before the 22:00Z settle?
Same fit and filter as the main script. Ratio = mean s/sqrt(h) over frames with 1.6 <= h <= 3.2 divided by
the mean over frames with 3.7 <= h <= 9.9 (the same windows as 12-24's post / pre split).
Run: python3 -I research/notes/p8-earlyclose-247-control-2026-12-24.py
"""
import glob, gzip, json, math, time, calendar
from statistics import NormalDist
ND = NormalDist()

def fit(rows):
    pts = []
    for x in rows:
        yb, ya = x.get("yb"), x.get("ya")
        if yb is None or ya is None:
            continue
        yb, ya = round(yb, 6), round(ya, 6); m = round((yb + ya) / 2, 6)
        if not (0.03 < m < 0.97) or round(ya - yb, 6) > 0.05:
            continue
        pts.append((float(x["id"].rsplit("-T", 1)[1]), ND.inv_cdf(1 - m)))
    if len(pts) < 3:
        return None
    n = len(pts); zb = sum(p[1] for p in pts) / n; kb = sum(p[0] for p in pts) / n
    szz = sum((p[1] - zb) ** 2 for p in pts)
    return (n, kb - (sum((p[1]-zb)*(p[0]-kb) for p in pts)/szz)*zb, sum((p[1]-zb)*(p[0]-kb) for p in pts)/szz) if szz else None

MON = {"DEC": 12}
for day in ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]:
    y, mo, dd = map(int, day.split("-"))
    close = calendar.timegm((y, mo, dd, 22, 0, 0))
    for series in ["KXBRENTD", "KXNATGASD"]:
        ev = f"K:{series}-26DEC{dd:02d}17"
        pre, post, rows_out = [], [], []
        for f in sorted(glob.glob(f"data/snaps/{day}/*.json.gz")):
            d = json.load(gzip.open(f)); ts = d["ts"]; h = (close - ts) / 3600
            if not (1.6 <= h <= 9.9):
                continue
            r = fit([x for x in d["markets"] if x["event"] == ev])
            if r is None:
                continue
            v = r[2] / math.sqrt(h)
            if h <= 3.2: post.append(v); rows_out.append(f"{time.strftime('%H:%M', time.gmtime(ts))}:{v:.4g}(n{r[0]})")
            elif h >= 3.7: pre.append(v)
        if pre and post:
            print(f"{day} {series:10s} pre n {len(pre):2d} mean {sum(pre)/len(pre):.4g}  last3.2h n {len(post)} mean {sum(post)/len(post):.4g}  ratio {sum(post)/len(post)/(sum(pre)/len(pre)):.3f}  last/pre {post[-1]/(sum(pre)/len(pre)):.3f}  [{' '.join(rows_out)}]")
        else:
            print(f"{day} {series:10s} insufficient frames (pre {len(pre)}, post {len(post)})")
