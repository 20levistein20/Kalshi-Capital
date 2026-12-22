"""RATIOMR-604 step 1: the LADDER-IMPLIED gold/silver (and copper/gold) ratio against the PERP ratio.

For every 30-min snapshot frame in data/snaps, find the nearest-to-close daily ladder of KXGOLDD, KXSILVERD, KXCOPPERD,
read each rung's YES mid, interpolate the strike where P(above) = 0.5 (the ladder-implied median of the settlement
number), and compare with the perp's mid and ref at the same 30-min bar (data/meta/perp_bars.json).
Ratio basis = ln(ladder-implied ratio / perp ratio) = (gold ladder basis) - (silver ladder basis).
Read-only on data/, numpy only.   Run from the repo root:  python3 -I research/notes/ratiomr_604_ladder_implied.py
"""
import glob, gzip, json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
SCALE = {"KXGOLDPERP": 1000.0, "KXSILVERPERP": 10.0, "KXCOPPERPERP": 1.0}   # contract price -> underlying units (checked below)
F = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%m-%d %H:%M")

def barmap(t):
    return {int(r[0]): r for r in bars[t]}
BM = {t: barmap(t) for t in SCALE}
r0 = BM["KXGOLDPERP"][max(BM["KXGOLDPERP"])]; s0 = BM["KXSILVERPERP"][max(BM["KXSILVERPERP"])]
print("scale check: gold mid %.4f x1000 = %.1f, silver mid %.4f x10 = %.2f, ratio %.2f (RATIOMR notes: about 85)" % (r0[1], r0[1] * 1e3, s0[1], s0[1] * 10, r0[1] * 1e3 / (s0[1] * 10)))

def implied_median(rungs):
    """rungs: list of (strike, mid). mid = P(above strike), decreasing in strike. Linear interpolation of the 0.5 crossing.
    Needs a bracketing pair of adjacent rungs with mids on both sides of 0.5; returns None otherwise."""
    rungs = sorted(rungs)
    for (k1, p1), (k2, p2) in zip(rungs[:-1], rungs[1:]):
        if p1 >= 0.5 >= p2 and p1 > p2:
            return k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2), (k2 - k1)
    return None

SER = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP"}
rows = {}      # (frame ts) -> {series: (level, gap, hours_to_close, n_rungs, spread_mean)}
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    ts = d["ts"]
    if not d.get("ok"):
        continue
    ev = {}
    for m in d["markets"]:
        if m["series"] in SER and m.get("status") == "active" and m.get("strike") and m["strike"].get("type") == "greater":
            if m.get("yb") is None or m.get("ya") is None:
                continue
            if m["close"] <= ts:
                continue
            ev.setdefault((m["series"], m["close"]), []).append((m["strike"]["floor"], (m["yb"] + m["ya"]) / 2, m["ya"] - m["yb"]))
    best = {}
    for (s, c), rg in ev.items():
        if s not in best or c < best[s][0]:
            best[s] = (c, rg)
    out = {}
    for s, (c, rg) in best.items():
        im = implied_median([(k, p) for k, p, _ in rg])
        if im is None or len(rg) < 4:
            continue
        out[s] = (im[0], im[1], (c - ts) / 3600.0, len(rg), float(np.mean([w for _, _, w in rg])))
    if out:
        rows[ts] = out

def bar_at(t, ts):
    slot = int(ts // 1800) * 1800
    return BM[t].get(slot)

recs = []
for ts in sorted(rows):
    o = rows[ts]
    if "KXGOLDD" not in o or "KXSILVERD" not in o:
        continue
    g = bar_at("KXGOLDPERP", ts); s = bar_at("KXSILVERPERP", ts)
    if not g or not s or not g[4] or not s[4]:
        continue
    gl, sl = o["KXGOLDD"][0], o["KXSILVERD"][0]
    gm, sm = g[1] * 1e3, s[1] * 10
    gr, sr = g[2] * 1e3, s[2] * 10
    recs.append((ts, o["KXGOLDD"][2], gl, gm, gr, sl, sm, sr, o["KXGOLDD"][1], o["KXSILVERD"][1]))

print("\n=== gold & silver daily ladders, frames with both implied medians and both perps open: %d (of %d frames with any implied median)" % (len(recs), len(rows)))
print("%-11s %6s | %8s %8s %8s | %7s %7s %7s | %8s %8s %8s | bg   bs   bratio(bps)  [mid-based / ref-based]" % ("frame", "h2cl", "gold_L", "perp_mid", "perp_ref", "slv_L", "mid", "ref", "R_L", "R_mid", "R_ref"))
A = np.array(recs)
for r in recs[::3]:
    ts, h, gl, gm, gr, sl, sm, sr, gg, sg = r
    print("%-11s %6.1f | %8.1f %8.1f %8.1f | %7.3f %7.3f %7.3f | %8.2f %8.2f %8.2f | %+6.1f %+6.1f %+6.1f / %+6.1f" % (
        F(ts), h, gl, gm, gr, sl, sm, sr, gl / sl, gm / sm, gr / sr,
        (math.log(gl / gm)) * 1e4, (math.log(sl / sm)) * 1e4, (math.log(gl / sl) - math.log(gm / sm)) * 1e4, (math.log(gl / sl) - math.log(gr / sr)) * 1e4))

bg_mid = np.log(A[:, 2] / A[:, 3]) * 1e4; bs_mid = np.log(A[:, 5] / A[:, 6]) * 1e4
bg_ref = np.log(A[:, 2] / A[:, 4]) * 1e4; bs_ref = np.log(A[:, 5] / A[:, 7]) * 1e4
br_mid = bg_mid - bs_mid; br_ref = bg_ref - bs_ref
print("\n--- basis summary (bps of level; ladder-implied median minus perp), n frames = %d" % len(A))
for nm, v in (("gold  vs perp mid", bg_mid), ("gold  vs perp ref", bg_ref), ("silver vs perp mid", bs_mid), ("silver vs perp ref", bs_ref), ("RATIO basis vs mid-ratio", br_mid), ("RATIO basis vs ref-ratio", br_ref)):
    print("%-26s mean %+7.1f  sd %6.1f  min %+7.1f  max %+7.1f  | lag-1 autocorr %.2f" % (nm, v.mean(), v.std(), v.min(), v.max(), float(np.corrcoef(v[:-1], v[1:])[0, 1])))
print("(ladder median implied by mids; a ladder rung step is %.1f $ gold and %.2f $ silver, so interpolation error is a fraction of that)" % (np.median(A[:, 8]), np.median(A[:, 9])))
print("gold step in bps of level: %.1f; silver step in bps of level: %.1f" % (np.median(A[:, 8]) / np.median(A[:, 2]) * 1e4, np.median(A[:, 9]) / np.median(A[:, 5]) * 1e4))

# per-day view: frames by calendar day, to see how many independent days there are
days = sorted({dt.datetime.fromtimestamp(int(r[0]), dt.UTC).strftime("%m-%d") for r in recs})
print("\ncalendar days with frames:", days)
for dd in days:
    sel = [i for i, r in enumerate(recs) if dt.datetime.fromtimestamp(int(r[0]), dt.UTC).strftime("%m-%d") == dd]
    print("  %s n=%3d  ratio-basis(mid) mean %+6.1f sd %5.1f | gold-basis mean %+6.1f | silver-basis mean %+6.1f" % (dd, len(sel), br_mid[sel].mean(), br_mid[sel].std(), bg_mid[sel].mean(), bs_mid[sel].mean()))

# ---- does the ladder ratio know about the perp ratio's stretch? hourly-candle z of the perp ratio at the frame
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
def hc(t):
    return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
hg, hs = hc("KXGOLDPERP"), hc("KXSILVERPERP")
ks = sorted(set(hg) & set(hs))
x = np.array([math.log((hg[k] * 1e3) / (hs[k] * 10)) for k in ks]); kt = np.array(ks)
print("\nhourly candles gold/silver: %d rows %s -> %s (candle close units are contract price; ratio level now %.2f)" % (len(ks), F(ks[0]), F(ks[-1]), math.exp(x[-1])))
zs = []
for r in recs:
    ts = r[0]
    hrs = int(ts // 3600) * 3600
    m = (kt < hrs) & (kt >= hrs - 240 * 3600)
    if m.sum() < 120:
        zs.append(np.nan); continue
    w = x[m]
    cur = math.log(r[3] / r[6])
    zs.append((cur - w.mean()) / w.std())
zs = np.array(zs)
ok = ~np.isnan(zs)
print("frames with a 240 h trailing z: %d; z range %.2f..%.2f; mean %.2f" % (ok.sum(), np.nanmin(zs), np.nanmax(zs), np.nanmean(zs)))
if ok.sum() > 5:
    print("corr(ratio basis(mid), perp-ratio z) = %.2f   corr(gold basis, z) = %.2f   corr(silver basis, z) = %.2f   [n = %d frames over %d calendar days: read as one number per day, not per frame]" % (
        np.corrcoef(br_mid[ok], zs[ok])[0, 1], np.corrcoef(bg_mid[ok], zs[ok])[0, 1], np.corrcoef(bs_mid[ok], zs[ok])[0, 1], ok.sum(), len(days)))
    # what a ratio-aware ladder would do: shade the ladder-implied ratio toward the mean by (1-exp(-b h)); b = -0.0145/h (P6-02 funnel, 710 steps)
    bhl = 0.0145
    for dd in days:
        sel = [i for i in range(len(recs)) if ok[i] and dt.datetime.fromtimestamp(int(recs[i][0]), dt.UTC).strftime("%m-%d") == dd]
        if not sel:
            continue
        sd_x = np.std(x[-240:])
        exp_shade = np.mean([-(1 - math.exp(-bhl * recs[i][1])) * zs[i] * sd_x * 1e4 for i in sel])
        print("  %s: mean z %+5.2f, mean hours to close %4.1f -> a ratio-aware ladder would shade the implied ratio by %+6.1f bps; observed ratio basis mean %+6.1f bps (sd %.1f)" % (
            dd, np.mean(zs[sel]), np.mean([recs[i][1] for i in sel]), exp_shade, br_mid[sel].mean(), br_mid[sel].std()))
