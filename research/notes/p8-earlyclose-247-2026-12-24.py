"""P8 (Quant, bell E, 2026-12-24 20:4xZ): the 12-24 Brent and natgas daily ladders after the perps closed.

Read-only. Frames: data/snaps/2026-12-24/*.json.gz (ts >= 12:00Z). For KXBRENTD-26DEC2417 and
KXNATGASD-26DEC2417 (settle 22:00Z on the Pyth 24/7 index, see the .md) fit the normal ladder model
P(S > K) = 1 - Phi((K - c)/s) by OLS of K on z = Phi^-1(1 - mid), rungs with both quotes, mid in (0.03, 0.97),
spread <= 0.05 (values rounded to 6 dp). 2-rung fits are allowed but flagged (exact, no residual).
Prints per frame: n, c, s, s / sqrt(hours to close) (the ladder's implied sd per sqrt-hour), perp ref and the
centre-minus-ref basis while the perp is open. Then the registered 22:00Z settle check (scored by the next
shift once Kalshi publishes `result`): z = (S* - c) / s at the last frame before the settle.
Run: python3 -I research/notes/p8-earlyclose-247-2026-12-24.py
"""
import glob, gzip, json, math, sys, time
from statistics import NormalDist

ND = NormalDist()
ROOT = sys.argv[1] if len(sys.argv) > 1 else "data/snaps/2026-12-24"
EVENTS = {"K:KXBRENTD-26DEC2417": ("P:KXBRENTFUTURE", 100.0),
          "K:KXNATGASD-26DEC2417": ("P:KXHHGASFUTURE", 10.0)}
T0 = 1798113600  # 2026-12-24 12:00:00Z
CLOSE = 1798149600  # 22:00:00Z
PERP_CLOSE = 1798137900  # 18:45:00Z


def strike(mid_id):
    return float(mid_id.rsplit("-T", 1)[1])


def fit(rows):
    pts = []
    for x in rows:
        yb, ya = x.get("yb"), x.get("ya")
        if yb is None or ya is None:
            continue
        yb, ya = round(yb, 6), round(ya, 6)
        m = round((yb + ya) / 2, 6)
        if not (0.03 < m < 0.97) or round(ya - yb, 6) > 0.05:
            continue
        pts.append((strike(x["id"]), ND.inv_cdf(1 - m), m))
    if len(pts) < 2:
        return None
    n = len(pts)
    zb = sum(p[1] for p in pts) / n
    kb = sum(p[0] for p in pts) / n
    szz = sum((p[1] - zb) ** 2 for p in pts)
    if szz == 0:
        return None
    s = sum((p[1] - zb) * (p[0] - kb) for p in pts) / szz
    c = kb - s * zb
    rms = math.sqrt(sum((p[2] - (1 - ND.cdf((p[0] - c) / s))) ** 2 for p in pts) / n)
    return n, c, s, rms


out = {e: [] for e in EVENTS}
for f in sorted(glob.glob(f"{ROOT}/*.json.gz")):
    d = json.load(gzip.open(f))
    if d["ts"] < T0 or d["ts"] >= CLOSE:
        continue
    for e, (pk, mult) in EVENTS.items():
        rows = [x for x in d["markets"] if x["event"] == e]
        p = d["perps"].get(pk) or {}
        r = fit(rows)
        out[e].append((d["ts"], r, (p.get("ref") or float("nan")) * mult, p.get("open")))

for e, recs in out.items():
    print(f"\n## {e}")
    print("time_utc  h_left  n        c        s   s/sqrt(h)    rms   perp_ref open  basis(c-ref)")
    pre, post = [], []
    for ts, r, ref, op in recs:
        h = (CLOSE - ts) / 3600
        tm = time.strftime("%H:%M:%S", time.gmtime(ts))
        if r is None:
            print(f"{tm}  {h:5.2f}   -")
            continue
        n, c, s, rms = r
        v = s / math.sqrt(h)
        (pre if ts < PERP_CLOSE else post).append(v)
        flag = " (2-rung, exact)" if n == 2 else ""
        basis = f"{c - ref:+.4f}" if op else "(perp shut)"
        print(f"{tm}  {h:5.2f} {n:2d} {c:9.4f} {s:8.4f} {v:10.4f} {rms:7.4f} {ref:9.4f} {op!s:>4}  {basis}{flag}")
    if pre and post:
        print(f"implied sd per sqrt-hour: mean pre-18:45Z {sum(pre)/len(pre):.4f} (n {len(pre)}), "
              f"post {sum(post)/len(post):.4f} (n {len(post)}), last/pre-mean {post[-1]/(sum(pre)/len(pre)):.3f}")
    last = [x for x in recs if x[1] is not None][-1]
    ts, (n, c, s, rms), _, _ = last
    print(f"REGISTERED (frame {time.strftime('%H:%M:%SZ', time.gmtime(ts))}, before the 22:00Z settle): "
          f"c = {c:.4f}, s = {s:.4f}; score z = (S* - c)/s with S* the bracket midpoint from get_market results; "
          f"|z| <= 1.5 -> post-close width consistent; |z| > 2 -> post-close width too narrow (one point).")
