"""P4 ladder maker: half-width study (read-only). Simulates the m1 quoting rule on 30-min recorded
snapshots and measures fills' edge, fair drift (markout vs normalised ladder fair) and settlement markout.

No look-ahead: quotes at snapshot t use only snapshot t. Later snapshots / settlement only measure outcomes.
Fill sources:
  TAPE  = recorded prints (data/episodes/<day>/steps.jsonl.gz), only for KXHIGH markets in the recorder universe.
  PROXY = snapshot vol delta + last/ask at t+1 (all ladder buckets; no side/price info -> crude).
Fill models: 'touch' = every print at/through our level fills us (cap 20/side/interval);
             'engine' = broker rules: prints at our level first eat the displayed queue, 50% print fraction.
Not modelled: NWS sanity filter, pull/fade holds, inventory skew, subject caps, sub-30-min requotes.
"""
import glob, gzip, json, math, sys, collections
from datetime import datetime, timezone

REPO = "/home/claude/kalshi-capital"
LADDERS = {"KXHIGHNY": -5, "KXHIGHCHI": -6, "KXHIGHMIA": -5, "KXHIGHAUS": -6, "KXHIGHDEN": -7,
           "KXHIGHLAX": -8, "KXHIGHPHIL": -5}
HALVES = [0.01, 0.015, 0.02, 0.03]
SIZE = 20
SETTLE = {}   # filled in from argv JSON (public Kalshi get_market results), ticker -> 0/1


def first_hour(close, off_h):
    if not close:
        return None
    end = math.floor((close + off_h * 3600.0) / 86400.0) * 86400.0 - off_h * 3600.0
    return end - 86400.0 if close - end <= 43200.0 else None


def micro(m):
    b, a, bs, as_ = m.get("yb") or 0.0, m.get("ya"), m.get("ybs") or 0.0, m.get("yas") or 0.0
    if m.get("yb") is None:
        return a / 2.0
    if bs >= 5 and as_ >= 5:
        return (b * as_ + a * bs) / (bs + as_)
    return (b + a) / 2.0


def load_snaps(day):
    out = []
    for f in sorted(glob.glob(f"{REPO}/data/snaps/{day}/*.json.gz")):
        d = json.load(gzip.open(f))
        ms = {m["id"]: m for m in d["markets"] if m.get("series") in LADDERS}
        out.append((d["ts"], ms))
    return out


def fairs(ms):
    """event -> {id: f} for complete 6-bucket ladders with an ask on every leg."""
    ev = collections.defaultdict(list)
    for m in ms.values():
        ev[m["event"]].append(m)
    res = {}
    for e, legs in ev.items():
        if len(legs) != 6 or any(m.get("ya") is None for m in legs):
            continue
        mids = {m["id"]: micro(m) for m in legs}
        tot = sum(mids.values())
        if tot > 0:
            res[e] = {k: v / tot for k, v in mids.items()}
    return res


def load_tape(day):
    p = f"{REPO}/data/episodes/{day}/steps.jsonl.gz"
    try:
        st = [json.loads(l) for l in gzip.open(p)]
    except FileNotFoundError:
        return {}, set()
    best = collections.Counter()
    for x in st:
        c = collections.Counter((t["t"], t["ts"], t["yp"], t["n"], t["side"]) for t in x["trades"] if "KXHIGH" in t["t"])
        for k, v in c.items():
            best[k] = max(best[k], v)          # overlapping step windows: keep max multiplicity
    tape = collections.defaultdict(list)
    for (t, ts, yp, n, side), v in best.items():
        for _ in range(v):
            tape["K:" + t].append({"ts": ts, "yp": yp, "n": n, "side": side})
    meta = json.load(open(f"{REPO}/data/episodes/{day}/metadata.json"))
    univ = {"K:" + k for k in meta["markets"] if "KXHIGH" in k}
    return tape, univ


def fill_tape(prints, side, lvl, queue, model):
    """lvl in YES price. side 'Y' (YES bid at lvl) or 'N' (NO bid at 1-offer, offer=lvl)."""
    got, q = 0.0, queue
    for p in sorted(prints, key=lambda p: p["ts"]):
        if side == "Y":
            if p["side"] != "no" or p["yp"] > lvl + 1e-9:
                continue
            at = abs(p["yp"] - lvl) < 1e-6
        else:
            if p["side"] != "yes" or p["yp"] < lvl - 1e-9:
                continue
            at = abs(p["yp"] - lvl) < 1e-6
        n = float(p["n"])
        if model == "engine":
            n *= 0.5
            if at:
                if q >= n:
                    q -= n
                    continue
                n -= q
                q = 0.0
        got = min(SIZE, got + n)
        if got >= SIZE:
            break
    return got


def fill_proxy(m0, m1, side, lvl, queue, model):
    """No print tape: volume traded in the interval, and whether the market traded/quoted through us."""
    if m1 is None:
        return 0.0
    dv = (m1.get("vol") or 0.0) - (m0.get("vol") or 0.0)
    if dv <= 0:
        return 0.0
    last = m1.get("last")
    if side == "Y":
        reach = [x for x in (last, m1.get("ya")) if x is not None]
        if not reach or min(reach) > lvl + 1e-9:
            return 0.0
        through = min(reach) < lvl - 1e-9
    else:
        reach = [x for x in (last, m1.get("yb")) if x is not None]
        if not reach or max(reach) < lvl - 1e-9:
            return 0.0
        through = max(reach) > lvl + 1e-9
    n = dv
    if model == "engine":
        n *= 0.5
        if not through:
            n = max(0.0, n - queue)
    return min(SIZE, n)


def simulate(day, half, source, model):
    snaps = load_snaps(day)
    F = [fairs(ms) for _, ms in snaps]
    tape, univ = load_tape(day) if source == "tape" else ({}, None)
    fills = []
    for i in range(len(snaps) - 1):
        t0, ms = snaps[i]
        t1, ms1 = snaps[i + 1]
        for ev, fv in F[i].items():
            legs = [ms[k] for k in fv]
            s0 = first_hour(legs[0].get("close"), LADDERS[legs[0]["series"]])
            if s0 is None or t0 >= s0:
                continue                          # day-ahead only
            for m in legs:
                f = fv[m["id"]]
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None or not (0.20 <= f <= 0.70) or ya - yb < 0.02 - 1e-9:
                    continue
                if source == "tape" and m["id"] not in univ:
                    continue
                bid = round(min(yb, math.floor((f - half) * 100 + 1e-6) / 100.0), 2)
                offer = round(max(ya, math.ceil((f + half) * 100 - 1e-6) / 100.0), 2)
                quotes = []
                if bid >= 0.01 and f - bid >= 0.005:
                    quotes.append(("Y", bid, (m.get("ybs") or 0.0)))
                if offer <= 0.99 and offer - f >= 0.005:
                    quotes.append(("N", offer, (m.get("yas") or 0.0) if abs(offer - ya) < 1e-6 else (m.get("yas") or 0.0)))
                for side, lvl, queue in quotes:
                    if source == "tape":
                        pr = [p for p in tape.get(m["id"], []) if t0 < p["ts"] <= t1]
                        q = fill_tape(pr, side, lvl, queue, model)
                    else:
                        q = fill_proxy(m, ms1.get(m["id"]), side, lvl, queue, model)
                    if q < 1e-9:
                        continue
                    sgn = 1.0 if side == "Y" else -1.0
                    edge = (f - lvl) if side == "Y" else (lvl - f)

                    def fat(j):
                        if j >= len(F):
                            return None
                        v = F[j].get(ev, {}).get(m["id"])
                        return v
                    last = next((F[j][ev][m["id"]] for j in range(len(F) - 1, i, -1) if ev in F[j]), None)
                    d = {}
                    for name, val in (("d1", fat(i + 1)), ("d2", fat(i + 2)), ("dL", last)):
                        d[name] = None if val is None else sgn * (val - f)
                    tk = m["id"][2:]
                    res = SETTLE.get(tk)
                    d["dS"] = None if res is None else sgn * (res - f)
                    fills.append({"t": t0, "id": m["id"], "side": side, "px": lvl if side == "Y" else round(1 - lvl, 2),
                                  "q": q, "f": f, "edge": edge, **d})
    return fills


def summarize(fills, tag):
    def wavg(key):
        xs = [(x["q"], x[key]) for x in fills if x[key] is not None]
        w = sum(q for q, _ in xs)
        return (sum(q * v for q, v in xs) / w if w else float("nan")), w
    n = len(fills)
    Q = sum(x["q"] for x in fills)
    e, _ = wavg("edge")
    out = [f"{tag:38s} n={n:3d} ct={Q:7.1f} edge={100*e:+5.2f}c"]
    for k in ("d1", "d2", "dL", "dS"):
        d, w = wavg(k)
        if w == 0:
            out.append(f"{k}=  n/a")
            continue
        mk = [(x["q"], x["edge"] + x[k]) for x in fills if x[k] is not None]
        mo = sum(q * v for q, v in mk) / w
        tot = sum(q * v for q, v in mk)
        out.append(f"{k}={100*d:+5.2f} mk={100*mo:+5.2f}c ${tot:+6.2f} (ct {w:.0f})")
    # per-fill dispersion of markout to last snapshot (for a crude t-stat over fills)
    xs = [x["edge"] + x["dL"] for x in fills if x["dL"] is not None]
    if len(xs) > 1:
        mu = sum(xs) / len(xs)
        sd = (sum((v - mu) ** 2 for v in xs) / (len(xs) - 1)) ** 0.5
        out.append(f"[unwt mkL {100*mu:+.2f}c sd {100*sd:.2f} t={mu/(sd/len(xs)**0.5) if sd else 0:+.2f}]")
    print(" | ".join(out))


def live_check(day):
    snaps = load_snaps(day)
    F = [fairs(ms) for _, ms in snaps]
    ts = [t for t, _ in snaps]
    rows = [json.loads(l) for l in open(f"{REPO}/data/fills/{day}.jsonl")]
    rows = [r for r in rows if r.get("bot") in ("P4-02", "P4-07")]
    fills = []
    print(f"\nLIVE P4 fills ({len(rows)}): fair_log vs snapshot fair at prior snapshot")
    for r in rows:
        mid, side = r["inst"][:-2], r["inst"][-1]
        ev = mid.rsplit("-", 1)[0]
        i = max(j for j in range(len(ts)) if ts[j] <= r["ts"])
        fs = F[i].get(ev, {}).get(mid)
        sgn = 1.0 if side == "Y" else -1.0
        f = r["fair"]
        edge = (f - r["px"]) if side == "Y" else ((1 - f) - r["px"])
        def fat(j):
            return F[j].get(ev, {}).get(mid) if j < len(F) else None
        last = next((F[j][ev][mid] for j in range(len(F) - 1, i, -1) if ev in F[j]), None)
        d = {k: (None if v is None else sgn * (v - f)) for k, v in (("d1", fat(i + 1)), ("d2", fat(i + 2)), ("dL", last))}
        res = SETTLE.get(mid[2:])
        d["dS"] = None if res is None else sgn * (res - f)
        print(f"  {datetime.fromtimestamp(r['ts'], timezone.utc):%H:%M} {r['bot']} {mid[2:]:26s} {side} px={r['px']:.2f} q={r['qty']:2d} "
              f"fair_log={f:.4f} snap_fair={fs if fs is None else round(fs, 4)} (snap {datetime.fromtimestamp(ts[i], timezone.utc):%H:%M})")
        fills.append({"t": r["ts"], "id": mid, "side": side, "px": r["px"], "q": float(r["qty"]), "f": f, "edge": edge, **d})
    for bot in ("P4-02", "P4-07", None):
        sub = [x for x, r in zip(fills, rows) if bot is None or r["bot"] == bot]
        summarize(sub, f"LIVE {bot or 'all'}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        SETTLE.update(json.load(open(sys.argv[1])))
    for day, sources in (("2026-12-09", ("tape", "proxy")), ("2026-12-02", ("proxy",))):
        print(f"\n===== {day}")
        for source in sources:
            for model in ("touch", "engine"):
                for h in HALVES:
                    summarize(simulate(day, h, source, model), f"{source}/{model} half={h}")
    live_check("2026-12-09")
    if "--dump" in sys.argv:
        for h in HALVES:
            for x in simulate("2026-12-02", h, "proxy", "touch"):
                print("DEC02FILL", x["id"])
