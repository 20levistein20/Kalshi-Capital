"""Replay P3-02 (p3_fav_maker) on the engine's compact snapshots (read-only) and value its quotes and fills
against an INDEPENDENT ladder value (LESSONS 12-09 maker rule).

Quote rule: the bot's own `candidates()` is called unchanged on each snapshot through a minimal context
(Market wrappers, engine fee schedule, ctx.now = snapshot ts). Applied: series, 75-87c favourite band,
spread <= 6c, 3 h..7 d to close, strike type, bid < ask, min_edge (maker cost from engine.fees), and - for
snapshots after seating - "one entry per market" / no opposite-side position, rebuilt from P3-02's fills
before the snapshot. NOT applied: the spot+vol lognormal veto (ctx.ext is not kept in compact snaps, so
models = {}), resting-order dedup, manage() cancels, bad_subj, loss-cap sizing, max_new=6/max_resting=12
ranking (flagged as top6 below; all edges tie on price alone).

Independent value: leave-one-out probit through the OTHER threshold rungs of the same series+close
(informative = spread <= 5c, mid in [0.02, 0.98]): norm_ppf(P(above K)) = a + b*ln K, weighted 1/spread;
needs >= 3 such rungs, b < 0, and at least one rung on each side of the target strike (no extrapolation),
else "no independent value". YES value = P(above floor) for greater*, 1 - P(above cap) for less*.

Also mode "local": probit interpolation between the nearest informative rung below and above (no curvature
bias from a 2-parameter fit). A BASELINE prints the same distance for every informative rung in the 75-87c band,
so a misspecified fit is not mistaken for the bot's edge.

Usage: python3 pods/P3/research/replay_p302.py [--rows N]   (prints the first N quote rows, default 40)
"""
import collections
import glob
import gzip
import json
import math
import statistics
import sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.fees import fee as calc_fee  # noqa: E402
from engine.model import Market  # noqa: E402
from engine.util import norm_cdf, norm_ppf  # noqa: E402
from strategies.p3_ranges import p3_fav_maker as F  # noqa: E402

BOT = "P3-02"
SEATED = 1796781240          # fund/roster.json
INFORM = 0.05
NROWS = int(sys.argv[sys.argv.index("--rows") + 1]) if "--rows" in sys.argv else 40


class Ctx:
    """Just enough of engine.sdk.Context for candidates()."""

    def __init__(self, now, markets, held):
        self.now = now
        self.markets = markets
        self._by = {m["id"]: m for m in markets}
        self._held = held

    def pos(self, tok):
        return self._held.get(tok, 0.0)

    def cost_per(self, mid, px, maker=False):
        m = self._by.get(mid)
        return px + (calc_fee({}, m, px, 100, maker) / 100.0 if m is not None else 0.0)


def above_strike(m):
    s = m.get("strike") or {}
    t = s.get("type")
    if t in ("greater", "greater_or_equal"):
        return s.get("floor"), False
    if t in ("less", "less_or_equal"):
        return s.get("cap"), True
    return None, None


def ladders(markets):
    out = collections.defaultdict(list)
    for m in markets:
        if m.get("series") in F.LadderFavouriteMaker.PARAMS["series"] and m.get("close"):
            out[(m["series"], m["close"])].append(m)
    return out


def indep_yes(m, lad, mode="global"):
    """Leave-one-out probit value of m's YES from the other informative rungs; (value, n_used) or (None, why).
    mode "global": weighted 2-parameter probit line through all of them. mode "local": linear interpolation in
    probit space between the nearest informative rung below and above the target strike."""
    k0, inv0 = above_strike(m)
    if k0 is None or k0 <= 0:
        return None, "no strike"
    pts = []
    for o in lad:
        if o["id"] == m["id"]:
            continue
        k, inv = above_strike(o)
        yb, ya = o.get("yb"), o.get("ya")
        if k is None or k <= 0 or yb is None or ya is None or ya - yb > INFORM + 1e-9:
            continue
        mid = (yb + ya) / 2.0
        pa = 1.0 - mid if inv else mid
        if not 0.02 <= pa <= 0.98:
            continue
        pts.append((math.log(k), norm_ppf(pa), 1.0 / max(ya - yb, 0.01)))
    if len(pts) < 3:
        return None, "few rungs"
    x0 = math.log(k0)
    if not (min(p[0] for p in pts) < x0 < max(p[0] for p in pts)):
        return None, "extrapolation"
    if mode == "local":
        lo = max((p for p in pts if p[0] < x0), key=lambda p: p[0])
        hi = min((p for p in pts if p[0] > x0), key=lambda p: p[0])
        pa = norm_cdf(lo[1] + (hi[1] - lo[1]) * (x0 - lo[0]) / (hi[0] - lo[0]))
        return (1.0 - pa if inv0 else pa), 2
    sw = sum(w for _, _, w in pts)
    mx = sum(w * x for x, _, w in pts) / sw
    my = sum(w * y for _, y, w in pts) / sw
    sxx = sum(w * (x - mx) ** 2 for x, _, w in pts)
    if sxx <= 0:
        return None, "degenerate"
    b = sum(w * (x - mx) * (y - my) for x, y, w in pts) / sxx
    if b >= 0:
        return None, "non-monotone fit"
    pa = norm_cdf(my + b * (x0 - mx))
    return (1.0 - pa if inv0 else pa), len(pts)


def qs(xs):
    xs = sorted(xs)
    if len(xs) < 10:
        return [round(x, 3) for x in xs]
    q = statistics.quantiles(xs, n=10)
    return [round(q[0], 3), round(statistics.median(xs), 3), round(q[8], 3)]


def load_snaps():
    snaps = []
    for f in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
        s = json.load(gzip.open(f))
        snaps.append((s["ts"], f[-23:-8], [Market(m) for m in s["markets"]]))
    snaps.sort(key=lambda r: r[0])
    return snaps


def load_fills():
    out = []
    for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") == BOT:
                out.append(r)
    return sorted(out, key=lambda r: r["ts"])


def settled_map():
    res = {}
    try:
        for k, v in json.load(open(f"{ROOT}/data/meta/settled.json")).items():
            res[k] = v[0] if isinstance(v, list) else v
    except (OSError, ValueError):
        pass
    for f in glob.glob(f"{ROOT}/data/episodes/*/settlement.json"):
        try:
            for k, v in json.load(open(f)).items():
                res.setdefault("K:" + k if not k.startswith("K:") else k, v)
        except (OSError, ValueError):
            pass
    return res


def side_value(m, side, lad, mode="global"):
    v, n = indep_yes(m, lad, mode)
    if v is None:
        return None, n
    return (v if side == "Y" else 1.0 - v), n


MODES = ("global", "local")


def main():
    strat = F.LadderFavouriteMaker()
    snaps = load_snaps()
    fills = load_fills()
    rows = []
    nov = {md: collections.Counter() for md in MODES}
    # Calibration baseline: the SAME distance (value - favourite-side touch bid) for every informative rung
    # (spread <= 5c) whose favourite side sits in the bot's 75-87c band, quoted by the bot or not. Also value - mid.
    base = {md: collections.defaultdict(list) for md in MODES}
    for ts, name, mkts in snaps:
        held, done = {}, {}
        if ts >= SEATED:
            for r in fills:
                if r["ts"] < ts:
                    held[r["inst"]] = held.get(r["inst"], 0.0) + r["qty"]
                    done[r["inst"][:-2]] = ts + 1e9
        ctx = Ctx(ts, mkts, held)
        cands = strat.candidates(ctx, {}, done, set())
        lad = ladders(mkts)
        for key, ms in lad.items():
            grp = "crypto" if key[0] in ("KXBTCD", "KXETHD") else "index"
            for m in ms:
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None or ya is None or ya - yb > INFORM + 1e-9:
                    continue
                side, fbid = ("Y", yb) if yb >= 1.0 - ya else ("N", 1.0 - ya)
                if not 0.75 <= fbid <= 0.87:
                    continue
                fmid = (yb + ya) / 2 if side == "Y" else 1 - (yb + ya) / 2
                for md in MODES:
                    v, _ = side_value(m, side, ms, md)
                    if v is not None:
                        base[md][grp].append((v - fbid, v - fmid))
        for i, (edge, mid_id, m, side, bid, fair_yes, ms) in enumerate(cands):
            last = m.get("last")
            last_s = None if last is None else (last if side == "Y" else 1.0 - last)
            touch = abs(bid - (m["yb"] if side == "Y" else 1.0 - m["ya"])) < 1e-9
            r = dict(snap=name, live=ts >= SEATED, id=mid_id[2:], side=side, hrs=(m["close"] - ts) / 3600.0,
                     bid=bid, spr=m["ya"] - m["yb"], dlast=None if last_s is None else last_s - bid, touch=touch, top6=i < 6)
            for md in MODES:
                val, n = side_value(m, side, lad[(m["series"], m["close"])], md)
                r["val_" + md] = val
                r["dist_" + md] = None if val is None else val - bid
                if val is None:
                    nov[md][n] += 1
            rows.append(r)

    print(f"snapshots {len(snaps)} ({snaps[0][1]} .. {snaps[-1][1]}); {sum(1 for s in snaps if s[0] >= SEATED)} after seating")
    print(f"quotes (snapshot x market) {len(rows)}; unique markets {len({r['id'] for r in rows})}; "
          f"at touch {sum(r['touch'] for r in rows)}; no independent value: " +
          "; ".join(f"{md} {sum(nov[md].values())} {dict(nov[md])}" for md in MODES))
    print("by series/side:", dict(collections.Counter((r["id"].split("-")[0], r["side"]) for r in rows)))
    print("\nBASELINE - every informative rung (spread<=5c) with favourite-side bid in 75-87c, bot or not:")
    for md in MODES:
        for grp, xs in sorted(base[md].items()):
            print(f"  {md:6} {grp:6} n={len(xs):4}  value-touchbid p10/p50/p90 {qs([a for a, _ in xs])} mean "
                  f"{statistics.mean(a for a, _ in xs):+.4f} | value-mid p10/p50/p90 {qs([b for _, b in xs])}")
    f = lambda x: "   -  " if x is None else f"{x:+.3f}"
    g = lambda x: "  -  " if x is None else f"{x:.3f}"
    print(f"\n{'snap':15} {'market':38} s {'hrs':>5} {'bid':>4} {'spr':>4} {'v_glob':>6} {'d_glob':>6} {'v_loc':>6} {'d_loc':>6} {'dLast':>6} touch top6")
    for r in rows[:NROWS]:
        print(f"{r['snap']:15} {r['id']:38} {r['side']} {r['hrs']:5.1f} {r['bid']:.2f} {r['spr']:.2f} "
              f"{g(r['val_global']):>6} {f(r['dist_global'])} {g(r['val_local']):>6} {f(r['dist_local'])} {f(r['dlast'])} "
              f"{str(r['touch'])[0]:>5} {str(r['top6'])[0]:>4}")
    print()
    for md in MODES:
        for lab, sel in (("ALL", rows), ("live", [r for r in rows if r["live"]]),
                         ("top6", [r for r in rows if r["top6"]]),
                         ("crypto", [r for r in rows if r["id"].startswith(("KXBTCD", "KXETHD"))]),
                         ("index", [r for r in rows if r["id"].startswith(("KXINXU", "KXNASDAQ"))])):
            d = [r["dist_" + md] for r in sel if r["dist_" + md] is not None]
            if not d:
                print(f"{md:6} {lab:6}: no valued quotes")
                continue
            print(f"{md:6} {lab:6}: valued {len(d):3}/{len(sel):3} dist(value-bid) p10/p50/p90 {qs(d)} mean {statistics.mean(d):+.4f} "
                  f"neg {sum(x < 0 for x in d)} <=-3c {sum(x <= -0.03 for x in d)} >=+3c {sum(x >= 0.03 for x in d)}")
    dl = [r["dlast"] for r in rows if r["dlast"] is not None]
    print(f"dist to last trade (last_side - bid), all quotes: n={len(dl)} p10/p50/p90 {qs(dl)}; |dLast|>=10c {sum(abs(x) >= 0.1 for x in dl)}")

    # ---- actual fills
    sett = settled_map()
    print(f"\nP3-02 fills: {len(fills)} (values: global / local; mids are the favourite side's book mid)")
    print(f"{'fill UTC':11} {'market':38} s {'px':>4} {'fair':>5} {'lag':>3} {'v0 g/l':>11} {'v+30 g/l':>11} {'v+60 g/l':>11} {'mid0':>5} {'mid60':>5} settled")
    out = []
    import time
    for r in fills:
        mid_id, side = r["inst"][:-2], r["inst"][-1]
        pre = [s for s in snaps if s[0] <= r["ts"]]

        def val_at(snap):
            if snap is None:
                return {md: None for md in MODES}, None
            m = next((x for x in snap[2] if x["id"] == mid_id), None)
            if m is None:
                return {md: None for md in MODES}, None
            lad = ladders(snap[2])[(m["series"], m["close"])]
            vs = {md: side_value(m, side, lad, md)[0] for md in MODES}
            yb, ya = m.get("yb"), m.get("ya")
            mid = None if yb is None or ya is None else ((yb + ya) / 2 if side == "Y" else 1 - (yb + ya) / 2)
            return vs, mid

        def near(t):
            c = min(snaps, key=lambda s: abs(s[0] - t))
            return c if abs(c[0] - t) <= 15 * 60 else None

        sp = pre[-1] if pre else None
        v0, m0 = val_at(sp)
        v30, _ = val_at(near(r["ts"] + 1800))
        v60, m60 = val_at(near(r["ts"] + 3600))
        st = sett.get(mid_id)
        res = None if st is None else (st if side == "Y" else 1 - st)
        fr = r.get("fair")  # exit/sell fills carry no fair
        fair_side = float("nan") if fr is None else (fr if side == "Y" else 1 - fr)
        out.append((r, v0, v30, v60, m0, m60))
        two = lambda v: f"{g(v['global'])}/{g(v['local'])}"
        print(f"{time.strftime('%m-%d %H:%M', time.gmtime(r['ts'])):11} {mid_id[2:]:38} {side} {r['px']:.2f} {fair_side:.3f} "
              f"{('  -' if sp is None else format((r['ts'] - sp[0]) / 60, '3.0f'))} {two(v0)} {two(v30)} {two(v60)} "
              f"{g(m0)} {g(m60)} {'open' if res is None else res}")
    for md in MODES:
        for lab, k in (("value@pre - px", 1), ("value@+30m - px", 2), ("value@+60m - px", 3)):
            d = [o[k][md] - o[0]["px"] for o in out if o[k][md] is not None]
            if d:
                print(f"{md:6} {lab:16}: n={len(d):2} mean {statistics.mean(d):+.4f} median {statistics.median(d):+.4f} negative {sum(x < 0 for x in d)}")
    for lab, k in (("mid@pre - px", 4), ("mid@+60m - px", 5)):
        d = [o[k] - o[0]["px"] for o in out if o[k] is not None]
        print(f"book   {lab:16}: n={len(d):2} mean {statistics.mean(d):+.4f} median {statistics.median(d):+.4f} negative {sum(x < 0 for x in d)}")
    print(f"settled fills: {sum(1 for r in fills if r['inst'][:-2] in sett)} of {len(fills)}")


if __name__ == "__main__":
    main()
