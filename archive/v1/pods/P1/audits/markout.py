#!/usr/bin/env python3
"""P1 markout audit (read-only, stdlib only). Researcher for PM P1, 2026-12-09.

For every buy fill of the pod (default P1) in data/fills/*.jsonl, value the contract BOUGHT at later snapshots
and report value - fill px, per lot, weighted by qty.

  t0      latest snapshot at or before the fill (<=45 min old): mid - px is the half-spread captured, not edge
  30m/2h/6h  first snapshot at or after fill_ts + h that carries the market, within 45 min of the target
  last    latest snapshot strictly after the fill and before min(close, settlement)  (= "now" for open markets)
  settle  settlement value of the bought side - px (data/meta/settled.json)

  mid  = (YES bid + YES ask)/2 for a YES buy; for a NO buy (NO bid + NO ask)/2, which the snapshot carries as
         nb/na (nb = 1 - ya, na = 1 - yb). Both sides of the book must be present, else the point is missing.
  bid  = best bid of the bought side (the engine marks longs at the bid): yb for YES, nb for NO.
  If a horizon target falls after the market settled, the settlement value is used for mid, bid and iv (counted in
  'sub' per horizon). Snapshots at/after close or settlement are never used.

Independent value (iv), the bought side's P(win) from OTHER books in the same snapshot, never the fill's own book:
  game   series ending in GAME whose event has exactly 2 markets across all snapshots:
         P(our team YES) = 1 - other team's YES mid.   (A NO on our team is worth the other team's YES mid.)
  ladder markets with strike type greater/less on an event with >= 3 rungs: interpolate the nearest rung below
         and above (both with a two-sided book) in probit space at our strike; also count monotone violations
         (our YES mid outside [neighbour mids]). One-sided (edge rung) -> no iv.
  Neither of these is model-free: the game value is a separate order book on the same outcome (arbitrage-linked),
  the ladder value assumes a locally normal distribution between rungs.

Stats: weighted mean per lot (weights = qty); SE is cluster-robust by EVENT (all fills on one event, e.g. three
words on one earnings call or two rungs of one release, are one draw): SE = sqrt(G/(G-1) * sum_g (sum_i w_i r_i)^2)/W.
SE is '-' with fewer than 2 events. Lots in one fill are perfectly correlated, so 'lots' is not a sample size.

Usage: python3 pods/P1/audits/markout.py [--pod P1] [--bot P1-07] [--json] [--fills] [--root .]
"""
import argparse, glob, gzip, json, math, os, sys
from collections import defaultdict
from statistics import NormalDist

HORIZONS = [("30m", 1800), ("2h", 7200), ("6h", 21600)]
TOL = 2700                       # max seconds between a horizon target and the snapshot used
COLS = ["t0", "30m", "2h", "6h", "last", "settle"]
ND = NormalDist()


def load_snaps(root, events):
    """{market_id: [(ts, market_dict), ...]} for markets in `events`; also all ok snapshot timestamps."""
    by, stamps, bad = defaultdict(list), [], 0
    for f in sorted(glob.glob(os.path.join(root, "data/snaps/*/*.json.gz"))):
        try:
            d = json.load(gzip.open(f))
        except Exception:
            bad += 1
            continue
        if not d.get("ok", True):
            bad += 1
            continue
        ts = d["ts"]
        stamps.append(ts)
        for m in d.get("markets", []):
            if m.get("event") in events:
                by[m["id"]].append((ts, m))
    for v in by.values():
        v.sort(key=lambda x: x[0])
    return by, sorted(stamps), bad


def side_quotes(m, side):
    """(bid, ask) of the bought side in dollars, None when that side of the book is empty."""
    if side == "Y":
        return m.get("yb"), m.get("ya")
    nb, na = m.get("nb"), m.get("na")
    if nb is None and m.get("ya") is not None:
        nb = round(1.0 - m["ya"], 6)
    if na is None and m.get("yb") is not None:
        na = round(1.0 - m["yb"], 6)
    return nb, na


def ymid(m):
    if m.get("yb") is None or m.get("ya") is None:
        return None
    return (m["yb"] + m["ya"]) / 2.0


def probit(p):
    return ND.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))


class Book:
    def __init__(self, root, fills):
        self.events = {f["event"] for f in fills}
        self.snaps, self.stamps, self.bad = load_snaps(root, self.events)
        self.ev_markets = defaultdict(set)
        self.at = defaultdict(dict)           # (event, ts) -> {mid: market}
        for mid, rows in self.snaps.items():
            for ts, m in rows:
                self.ev_markets[m["event"]].add(mid)
                self.at[(m["event"], ts)][mid] = m

    def iv_yes(self, m, ts):
        """Independent P(YES) for market m from other books in the snapshot at ts, plus a kind tag and a monotone flag."""
        ev, ser = m["event"], m.get("series") or ""
        peers = self.at.get((ev, ts), {})
        if ser.endswith("GAME") and len(self.ev_markets[ev]) == 2:
            other = [x for k, x in peers.items() if k != m["id"]]
            if other and ymid(other[0]) is not None:
                return 1.0 - ymid(other[0]), "game", None
            return None, "game", None
        st = m.get("strike") or {}
        typ = st.get("type")
        if typ in ("greater", "greater_or_equal", "less", "less_or_equal") and len(self.ev_markets[ev]) >= 3:
            key = "floor" if typ.startswith("greater") else "cap"
            k0 = st.get(key)
            rungs = []
            for k, x in peers.items():
                s2 = x.get("strike") or {}
                if k != m["id"] and s2.get("type") == typ and s2.get(key) is not None and ymid(x) is not None:
                    rungs.append((s2[key], ymid(x)))
            lo = max((r for r in rungs if r[0] < k0), default=None)
            hi = min((r for r in rungs if r[0] > k0), default=None)
            if lo is None or hi is None:
                return None, "ladder", None
            w = (k0 - lo[0]) / (hi[0] - lo[0])
            z = probit(lo[1]) + w * (probit(hi[1]) - probit(lo[1]))
            own = ymid(m)
            mono = None
            if own is not None:
                a, b = sorted((lo[1], hi[1]))
                mono = a - 1e-9 <= own <= b + 1e-9
            return ND.cdf(z), "ladder", mono
        return None, None, None


def markouts(book, f, settled):
    mid, side = f["mid"], f["side_tok"]
    rows = book.snaps.get(mid, [])
    px, t = f["px"], f["ts"]
    close = f.get("close") or (rows[-1][1].get("close") if rows else None) or float("inf")
    sres = settled.get(mid)
    s_ts = sres[1] if sres else float("inf")
    s_val = None
    if sres is not None:
        s_val = sres[0] if side == "Y" else 1.0 - sres[0]
    end = min(close, s_ts)
    out = {}

    def value(ts, m):
        b, a = side_quotes(m, side)
        mv = (b + a) / 2.0 if (b is not None and a is not None) else None
        iy, kind, mono = book.iv_yes(m, ts)
        iv = None if iy is None else (iy if side == "Y" else 1.0 - iy)
        return {"ts": ts, "mid": mv, "bid": b, "iv": iv, "kind": kind, "mono": mono, "sub": False}

    def settled_point():
        return {"ts": s_ts, "mid": s_val, "bid": s_val, "iv": s_val, "kind": "settle", "mono": None, "sub": True}

    pre = [(ts, m) for ts, m in rows if t - TOL <= ts <= t and ts < end]
    out["t0"] = value(*pre[-1]) if pre else None
    for name, h in HORIZONS:
        tgt = t + h
        if tgt >= s_ts and s_val is not None:
            out[name] = settled_point()
            continue
        post = [(ts, m) for ts, m in rows if tgt <= ts <= tgt + TOL and ts < end]
        out[name] = value(*post[0]) if post else None
    after = [(ts, m) for ts, m in rows if t < ts < end]
    out["last"] = value(*after[-1]) if after else None
    out["settle"] = settled_point() if s_val is not None else None
    if out["settle"]:
        out["settle"]["iv"] = None          # settlement is the outcome, not an iv
    for k, v in out.items():
        if v is not None:
            for q in ("mid", "bid", "iv"):
                v["d_" + q] = None if v[q] is None else round(v[q] - px, 6)
    return out


def wstats(pts):
    """pts: [(event, weight, value)] -> (mean, se, n_fills, n_events)."""
    pts = [p for p in pts if p[2] is not None]
    if not pts:
        return None, None, 0, 0
    W = sum(w for _, w, _ in pts)
    mu = sum(w * x for _, w, x in pts) / W
    g = defaultdict(float)
    for e, w, x in pts:
        g[e] += w * (x - mu)
    G = len(g)
    se = math.sqrt(G / (G - 1) * sum(v * v for v in g.values())) / W if G > 1 else None
    return mu, se, len(pts), G


def fmt(mu, se, n):
    if mu is None:
        return "    -     (0)"
    s = f"{mu*100:+5.1f}" + (f"±{se*100:4.1f}" if se is not None else "±  - ")
    return f"{s}({n})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))
    ap.add_argument("--pod", default="P1")
    ap.add_argument("--bot")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fills", action="store_true", help="also print one line per fill")
    a = ap.parse_args()
    root = os.path.abspath(a.root)

    fills = []
    for fn in sorted(glob.glob(os.path.join(root, "data/fills/*.jsonl"))):
        for line in open(fn):
            line = line.strip()
            if not line:
                continue
            f = json.loads(line)
            if f.get("pod") != a.pod or f.get("side") != "buy" or (a.bot and f.get("bot") != a.bot):
                continue
            inst = f["inst"]                                  # K:<TICKER>:Y|N
            f["mid"], f["side_tok"] = inst.rsplit(":", 1)
            fills.append(f)
    settled = json.load(open(os.path.join(root, "data/meta/settled.json")))
    # event of each fill: from the snapshots (first pass over ids), else ticker minus last dash segment
    tick = lambda mid: mid.rsplit("-", 1)[0]
    for f in fills:
        f["event"] = tick(f["mid"])
    book = Book(root, fills)
    for f in fills:
        rows = book.snaps.get(f["mid"])
        if rows:
            f["event"] = rows[0][1]["event"]
            f["series"] = rows[0][1].get("series")
            f["close"] = rows[0][1].get("close")
        else:
            f["series"] = f["mid"].split(":")[1].split("-")[0]
        f["mk"] = markouts(book, f, settled)
        # logged fair is P(YES); logged edge is fair of the bought side - px
        f["fair_side"] = None if f.get("fair") is None else (f["fair"] if f["side_tok"] == "Y" else 1 - f["fair"])

    def table(key):
        groups = defaultdict(list)
        for f in fills:
            groups[f[key]].append(f)
        res = {}
        for g, fs in sorted(groups.items()):
            r = {"n": len(fs), "lots": sum(f["qty"] for f in fs),
                 "events": len({f["event"] for f in fs}),
                 "edge": wstats([(f["event"], f["qty"], f.get("edge")) for f in fs]),
                 "fee_lot": sum(f.get("fee", 0) for f in fs) / max(1e-9, sum(f["qty"] for f in fs))}
            for q in ("mid", "bid", "iv"):
                for c in COLS:
                    pts = []
                    for f in fs:
                        p = f["mk"].get(c)
                        pts.append((f["event"], f["qty"], None if p is None else p["d_" + q]))
                    r[f"{q}_{c}"] = wstats(pts)
            r["sub"] = {c: sum(1 for f in fs if f["mk"].get(c) and f["mk"][c]["sub"]) for c in COLS[1:5]}
            mono = [f["mk"][c]["mono"] for f in fs for c in COLS[:5] if f["mk"].get(c) and f["mk"][c]["mono"] is not None]
            r["mono"] = (sum(1 for x in mono if not x), len(mono))
            kinds = {f["mk"][c]["kind"] for f in fs for c in COLS[:5] if f["mk"].get(c) and f["mk"][c]["kind"]}
            r["iv_kind"] = ",".join(sorted(kinds - {"settle"})) or "none"
            res[g] = r
        return res

    by_bot, by_series = table("bot"), table("series")
    asof = book.stamps[-1] if book.stamps else None
    if a.json:
        def clean(o):
            if isinstance(o, dict):
                return {k: clean(v) for k, v in o.items()}
            if isinstance(o, (list, tuple)):
                return [clean(v) for v in o]
            return o
        print(json.dumps(clean({"asof": asof, "n_snaps": len(book.stamps), "bad_snaps": book.bad,
                                "by_bot": by_bot, "by_series": by_series,
                                "fills": [{k: f[k] for k in ("ts", "bot", "inst", "qty", "px", "fair", "edge", "mk")}
                                          for f in fills]}), indent=1, default=str))
        return

    import time
    print(f"P1 markout audit  pod={a.pod}  buy fills={len(fills)}  snapshots={len(book.stamps)} (skipped {book.bad})")
    print(f"as of last snapshot ts={asof:.0f} ({time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(asof))} UTC)")
    print("cents per lot, qty-weighted; ±SE clustered by event ('-' if <2 events); (n fills available)")
    for title, res in (("BY BOT", by_bot), ("BY SERIES", by_series)):
        print(f"\n== {title}")
        print(f"{'group':<26}{'n':>3}{'ev':>3}{'lots':>5} {'logged edge':>13} {'fee/lot':>7}  iv-kind  mono-viol")
        for g, r in res.items():
            e = r["edge"]
            print(f"{g:<26}{r['n']:>3}{r['events']:>3}{r['lots']:>5.0f} {fmt(e[0], e[1], e[2]):>13} "
                  f"{r['fee_lot']*100:6.2f}c  {r['iv_kind']:<8} {r['mono'][0]}/{r['mono'][1]}")
            for q in ("mid", "bid", "iv"):
                cells = " ".join(f"{c}:{fmt(*r[f'{q}_{c}'][:3]):>15}" for c in COLS if not (q == "iv" and c == "settle"))
                print(f"   {q:<4}{cells}")
            subs = {k: v for k, v in r["sub"].items() if v}
            if subs:
                print(f"   (settlement substituted at: {subs})")
    if a.fills:
        print("\n== FILLS (value - px, cents; '.' = missing; iv in [])")
        for f in fills:
            mk = f["mk"]
            cell = lambda c, q: "." if not mk.get(c) or mk[c]["d_" + q] is None else f"{mk[c]['d_'+q]*100:+.1f}"
            print(f"{time.strftime('%m-%d %H:%M', time.gmtime(f['ts']))} {f['bot']} {f['inst']:<44} {f['qty']:>3} @{f['px']:.2f} "
                  f"edge {f.get('edge', 0)*100:+.1f} | mid " + " ".join(f"{c}:{cell(c,'mid')}" for c in COLS)
                  + " | bid " + " ".join(f"{c}:{cell(c,'bid')}" for c in COLS[:5])
                  + " | iv [" + " ".join(f"{c}:{cell(c,'iv')}" for c in COLS[:5]) + "]")


if __name__ == "__main__":
    main()
