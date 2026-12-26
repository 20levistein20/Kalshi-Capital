"""P5 (Ingrid, 2026-12-26): settlement print minus the perp's hourly candle close, for NATGAS and COPPER (and WTI/GOLD/SILVER/BRENT as a
control with the same code). Same method as research/notes/p5-prereg-score-2026-12-31/score_touch.py::feed_gaps (candle END stamp nearest
the event's close, within 35 min, frozen candles dropped), but written separately so it does not depend on that module's World class.
Inputs only: engine.panel.prints (venue settlement print per event, history + recorded) and data/cache/perp_candles.json. Read only.
Run: python3 research/notes/p5-natgas-copper-basis-2026-12-26.py   (from the repo root; copy data/cache/perp_candles.json first if rolling)
"""
import json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import panel

DATA = Path("data")
GAP_MAX_S = 35 * 60
PERP = {"NATGAS": "KXHHGASFUTURE", "COPPER": "KXCOPPERPERP", "WTI": "KXWTIFUTURE", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "BRENT": "KXBRENTFUTURE"}
SER = {"NATGAS": ["KXNATGASD", "KXNATGASW", "KXNATGASDIRY"], "COPPER": ["KXCOPPERD", "KXCOPPERW"], "WTI": ["KXWTI", "KXWTIW", "KXWTIDIRY"],
       "GOLD": ["KXGOLDD", "KXGOLDW", "KXGOLDDIRY"], "SILVER": ["KXSILVERD", "KXSILVERW"], "BRENT": ["KXBRENTD", "KXBRENTW"]}
S2U = {s: u for u, ss in SER.items() for s in ss}


def contract_size(tk):
    """cs = perp price units per $1 of the underlying, read from the newest frame that carries it (same field score_touch.py uses)."""
    cs = None
    for f in panel.frames(DATA):
        p = (f.get("perps") or {})
        for k, v in p.items():
            t = v.get("ticker") or k.split(":", 1)[-1]
            if t == tk and v.get("cs"):
                cs = v["cs"]
    return cs


def main():
    cj = json.load(open(DATA / "cache" / "perp_candles.json"))["candles"]
    prints = panel.prints(DATA)
    cs = {u: contract_size(tk) for u, tk in PERP.items()}
    print("contract sizes:", cs)
    ser = {}
    for u, tk in PERP.items():
        c = cj.get(tk) or []
        if not c or not cs[u]:
            continue
        ends, cl, fz, prev = [], [], [], None
        for ts, o, h, l, c_, v in c:
            fz.append(prev is not None and o == h == l == c_ == prev)
            ends.append(ts); cl.append(c_ / cs[u]); prev = c_
        ser[u] = (np.array(ends), np.array(cl), np.array(fz))
        print("%-7s candles %d  %s .. %s  frozen %d" % (u, len(c), c[0][0], c[-1][0], sum(fz)))
    rows = []
    for ev, p in prints.items():
        s = p.get("series"); u = S2U.get(s)
        if not u or u not in ser or p.get("v") is None or not p.get("close"):
            continue
        ends, cl, fz = ser[u]
        t = float(p["close"]); k = int(np.argmin(np.abs(ends - t)))
        if abs(ends[k] - t) > GAP_MAX_S or fz[k]:
            continue
        px = float(cl[k]); v = float(p["v"])
        rows.append({"event": ev, "series": s, "und": u, "close": t, "print": v, "perp": px, "gap": v - px, "bp": (v - px) / px * 1e4})
    print("\npairs kept %d of %d prints with a mapped series\n" % (len(rows), sum(1 for p in prints.values() if S2U.get(p.get("series")))))
    print("%-7s %-5s %-9s %-9s %-9s %-9s %-9s | %-9s %-8s %-9s %-9s | t(mean bp)  halves(bp, first/second)" % ("und", "n", "mean $", "sd $", "min $", "max $", "med $", "mean bp", "sd bp", "min bp", "max bp"))
    out = {}
    for u in PERP:
        g = sorted([r for r in rows if r["und"] == u], key=lambda r: r["close"])
        if len(g) < 3:
            print("%-7s n=%d" % (u, len(g))); continue
        d = np.array([r["gap"] for r in g]); b = np.array([r["bp"] for r in g])
        t = b.mean() / (b.std(ddof=1) / math.sqrt(len(b)))
        h = len(b) // 2
        print("%-7s %-5d %-+9.4f %-9.4f %-+9.4f %-+9.4f %-+9.4f | %-+9.1f %-8.1f %-+9.1f %-+9.1f | %-+6.2f  %+.1f / %+.1f" % (
            u, len(g), d.mean(), d.std(ddof=1), d.min(), d.max(), np.median(d), b.mean(), b.std(ddof=1), b.min(), b.max(), t, b[:h].mean(), b[h:].mean()))
        out[u] = {"n": len(g), "mean_bp": float(b.mean()), "sd_bp": float(b.std(ddof=1)), "t": float(t), "min_bp": float(b.min()), "max_bp": float(b.max()),
                  "mean_usd": float(d.mean()), "sd_usd": float(d.std(ddof=1)), "half1_bp": float(b[:h].mean()), "half2_bp": float(b[h:].mean())}
    for u in ("NATGAS", "COPPER"):
        for s in SER[u]:
            g = [r for r in rows if r["series"] == s]
            if len(g) >= 3:
                b = np.array([r["bp"] for r in g])
                print("   %-7s %-13s n %-3d mean %+7.1f bp sd %6.1f  min %+7.1f max %+7.1f" % (u, s, len(g), b.mean(), b.std(ddof=1), b.min(), b.max()))
    # natgas: how often does the print sit below the perp by more than 3% (the size of the HIGHM T3.7 gap)?
    g = [r for r in rows if r["und"] == "NATGAS"]
    if g:
        for thr in (100, 300, 500):
            lo = sum(1 for r in g if r["bp"] <= -thr); hi = sum(1 for r in g if r["bp"] >= thr)
            print("natgas print at least %d bp BELOW perp: %d of %d; at least %d bp ABOVE: %d of %d" % (thr, lo, len(g), thr, hi, len(g)))
    json.dump({"pairs": rows, "stats": out}, open("research/notes/p5-natgas-copper-basis-2026-12-26.json", "w"), indent=1)


if __name__ == "__main__":
    main()
