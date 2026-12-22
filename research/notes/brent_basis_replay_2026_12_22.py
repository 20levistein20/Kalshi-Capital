"""Replay of the Brent ladder bot and its basis-calibrated mutants on the ledger's own snapshots (P1 Crude, quant subagent, 2026-12-22).

READ-ONLY on the repo: it loads data/snaps and data/meta, runs each strategy file through the real engine runner
(engine.runner.run_tick, the same call scripts/backtest.py makes) in a throw-away temp directory, and scores the ladder
fills independently of the bot's own fair.  Nothing is written under data/.  Run from the repo root:
    python3 research/notes/brent_basis_replay_2026_12_22.py

Per run it prints
  funnel   per-tick state read back from the bot's ctx.memory (perp_closed / warmup / no_centre / basis_jump / trade /
           no_edge), the first ladder fill and the tick index of the first open-perp snapshot;
  stated   the edge at fill the engine logged (fair_side - price);
  loo      leave-one-out: the YES mid interpolated from the two neighbouring rungs of the same event on the same tick
           (a ladder-restated benchmark; biased a little negative for YES buys deep in the money because the survival
           function is concave there and a chord lies under it);
  mid30/60 the held token's mid at the first snapshot >= +30/+60 min minus the price paid (before fee);
  m30/m60  the same on the BID minus price and fee (what exiting would have returned);
  real     settled payoff minus price and fee, only where the rung's result is known: a rung in data/meta/settled.json,
           or a rung of a settled event whose strike lies at or below a rung that settled YES / at or above one that settled
           NO (the result is monotone in the strike; this is an inference, flagged here);
  re-priced  the fair recomputed with the bot's own level (perp ref, minus the trailing basis for the mutants) at
           vol 0.25, at the trading-time vol of the Brent ref measured over the whole ledger (V_TRADE, evaluation only, so
           it uses data after the fill), and at the ladder's own at-the-money implied vol; 'ctr+v_trade' puts the level
           at this tick's ladder centre (the ladder restated) with V_TRADE.
Two snapshot modes are run for every file.  "as recorded" is what scripts/backtest.py feeds the engine: the ledger snapshots
carry the YES book sizes (ybs, yas) but NOT the NO-side sizes (nbs, nas), so the paper broker sees zero displayed size on
every NO ask and can never fill a NO buy (28 of the parent's live buys were YES and only 2 NO).  "NO sizes rebuilt" adds
nas = ybs and nbs = yas (a NO ask at 1 - p IS the resting YES bid at p, the identity in STRATEGY_GUIDE.md) to a copy of each
frame, which is what a bot that wants NO rungs would meet live if the live fetch carries both books (unverified).
All of these are per contract ("lot").  Unsettled rungs are scored by markouts, not by a result.
"""
import collections
import datetime as dt
import gzip
import json
import math
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B  # noqa: E402
from engine.runner import run_tick  # noqa: E402
from engine.sdk import prob_above, YEAR_S  # noqa: E402
from engine.store import read_lines  # noqa: E402

D = "strategies/p1_crude/"
RUNS = [(D + "p1_brent_tenor_arb.py", None), (D + "p1_brent_tenor_arb_m1.py", None), (D + "p1_brent_tenor_arb_m2.py", None)]
for f in ("p1_brent_tenor_arb_m1.py", "p1_brent_tenor_arb_m2.py"):
    for v in ({"basis_n": 24}, {"margin": 0.06}, {"min_hours": 2.0}):
        RUNS.append((D + f, v))
T = lambda ts: dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%m-%d %H:%MZ")
SETTLED = json.load(open(ROOT / "data/meta/settled.json"))
SNAPS_REC = B.ledger_snaps(ROOT / "data", 14)


def rebuilt(snaps):
    out = []
    for s in snaps:
        s2 = dict(s, markets=[dict(m, nas=m.get("ybs") if m.get("nas") is None else m["nas"],
                                    nbs=m.get("yas") if m.get("nbs") is None else m["nbs"]) for m in s["markets"]])
        out.append(s2)
    return out


SNAPS = SNAPS_REC
IDX = {s["ts"]: {m["id"]: m for m in s["markets"]} for s in SNAPS}
TSS = sorted(IDX)


def v_trade():
    """Annualised vol of the Brent ref over consecutive OPEN 30-min bars with a changed ref (bars file, whole ledger)."""
    rows = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXBRENTFUTURE"]
    acc = span = 0.0
    n = 0
    for a, c in zip(rows, rows[1:]):
        if len(a) > 4 and a[4] and c[4] and a[2] != c[2] and c[0] - a[0] <= 2400:
            acc += math.log(c[2] / a[2]) ** 2
            span += c[0] - a[0]
            n += 1
    return math.sqrt(acc / span * YEAR_S), n


V_TRADE, V_N = v_trade()


def snap_at(ts):
    return [t for t in TSS if t <= ts + 1][-1]


def payoff(mk):
    if mk in SETTLED:
        return SETTLED[mk][0]
    ev, k = mk.rsplit("-T", 1)[0], float(mk.rsplit("-T", 1)[1])
    ones = [float(x.rsplit("-T", 1)[1]) for x, v in SETTLED.items() if x.startswith(ev + "-T") and v[0] == 1.0]
    zeros = [float(x.rsplit("-T", 1)[1]) for x, v in SETTLED.items() if x.startswith(ev + "-T") and v[0] == 0.0]
    if ones and k <= max(ones):
        return 1.0
    if zeros and k >= min(zeros):
        return 0.0
    return None


def settled_by(mk, t1):
    """True when the market's own result is public at snapshot time t1 (settled.json stamp)."""
    return mk in SETTLED and SETTLED[mk][1] <= t1


def loo(mk, t0, side):
    m = IDX[t0].get(mk)
    if not m:
        return None
    ev = [x for x in IDX[t0].values() if x["event"] == m["event"] and x["strike"].get("type") == "greater"
          and x["id"] != mk and x.get("yb") and x.get("ya")]
    k = m["strike"]["floor"]
    lo = max([x for x in ev if x["strike"]["floor"] < k], key=lambda x: x["strike"]["floor"], default=None)
    hi = min([x for x in ev if x["strike"]["floor"] > k], key=lambda x: x["strike"]["floor"], default=None)
    if not lo or not hi:
        return None
    pl, ph = (lo["yb"] + lo["ya"]) / 2, (hi["yb"] + hi["ya"]) / 2
    kl, kh = lo["strike"]["floor"], hi["strike"]["floor"]
    p = pl + (ph - pl) * (k - kl) / (kh - kl)
    return p if side == "Y" else 1 - p


def centre_impl(t0, event):
    ms = [x for x in IDX[t0].values() if x["event"] == event and x["strike"].get("type") == "greater"
          and x.get("yb") and x.get("ya") and x["ya"] - x["yb"] <= 0.08]
    pts = sorted((x["strike"]["floor"], (x["yb"] + x["ya"]) / 2) for x in ms)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1 and k1 - k0 <= 2.0 + 1e-9:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0), (p0 - p1) / (k1 - k0)
    return None


def pr(spot, k, t, vol):
    return 0.5 * (prob_above(spot, k, t, vol * 0.85) + prob_above(spot, k, t, vol * 1.15))


def run(path, params, mode="as recorded"):
    snaps_used = SNAPS_REC if mode == "as recorded" else rebuilt(SNAPS_REC)
    modname, cls = B._load(path)
    tmp = B._sandbox(modname, cls.POD, params)
    lasts, mems = [], []
    try:
        for snap in snaps_used:
            run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            a = json.load(open(tmp / "data/accounts/BT-1.json"))
            mem = a.get("mem") or {}
            lasts.append((snap["ts"], mem.get("last")))
            mems.append(mem)
        fills = [f for p in sorted((tmp / "data/fills").glob("*.jsonl")) for f in read_lines(p)]
        acct = json.load(open(tmp / "data/accounts/BT-1.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    buys = [f for f in fills if f["side"] == "buy" and not f.get("perp")]
    print("=" * 100)
    print("%s  params=%s  snapshots: %s" % (path.split("/")[-1], params or {}, mode))
    print("  rejects %s, errors %s, name: %s" % (acct.get("rej"), acct.get("last_error"), cls.NAME))
    why = collections.Counter((l or {}).get("why", "-") for _, l in lasts)
    opens = [i for i, sn in enumerate(SNAPS) if (sn["perps"].get("P:KXBRENTFUTURE") or {}).get("open")]
    print("  snapshots %d; tick state counts (from ctx.memory): %s" % (len(lasts), dict(why)))
    if mems[-1]:
        print("  final memory (%d bytes): f=%s  last=%s" % (len(json.dumps(mems[-1])), json.dumps(mems[-1].get("f")), json.dumps(mems[-1].get("last"))))
    print("  fills %d: ladder buys %d (%d lots, $%.2f), ladder sells %d, perp %d, fees $%.2f" % (
        len(fills), len(buys), sum(f["qty"] for f in buys), sum(f["qty"] * f["px"] for f in buys),
        sum(1 for f in fills if f["side"] == "sell" and not f.get("perp")), sum(1 for f in fills if f.get("perp")),
        sum(f["fee"] for f in fills)))
    if buys:
        first_open = lasts[opens[0]][0] if opens else None
        n_before = sum(1 for ts, _ in lasts if first_open and first_open <= ts < buys[0]["ts"] - 1)
        print("  first ladder buy %s (snapshot index %d of %d; first perp-open snapshot %s; %d open-perp ticks before it)" % (
            T(buys[0]["ts"]), TSS.index(snap_at(buys[0]["ts"])) + 1, len(TSS), T(first_open) if first_open else None, n_before))
    else:
        print("  NO LADDER BUYS")
        return
    rows = []
    for f in buys:
        mk, side = f["inst"].rsplit(":", 1)
        t0 = snap_at(f["ts"])
        cost = f["px"] + f["fee"] / f["qty"]

        def later(dtm):
            ls = [t for t in TSS if t >= t0 + dtm]
            return ls[0] if ls else None

        def mark(dtm, use_mid):
            t1 = later(dtm)
            if t1 is None:
                return None
            pv = payoff(mk)
            if pv is not None and settled_by(mk, t1):
                return (pv if side == "Y" else 1 - pv) - (f["px"] if use_mid else cost)
            m = IDX[t1].get(mk)
            if not m:
                return None
            if use_mid:
                if not (m["yb"] and m["ya"]):
                    return None
                y = (m["yb"] + m["ya"]) / 2
                return (y if side == "Y" else 1 - y) - f["px"]
            return ((m["yb"] if side == "Y" else m["nb"]) or 0) - cost

        l = loo(mk, t0, side)
        pv = payoff(mk)
        rows.append(dict(q=f["qty"], stated=f.get("edge"), loo=None if l is None else l - cost, mid30=mark(1800, True),
                         mid60=mark(3600, True), m30=mark(1800, False), m60=mark(3600, False),
                         real=None if pv is None else (pv if side == "Y" else 1 - pv) - cost, fee=f["fee"] / f["qty"],
                         series=mk.split(":")[1].split("-")[0]))

    def agg(rs, key):
        rs = [r for r in rs if r[key] is not None]
        q = sum(r["q"] for r in rs)
        return (sum(r[key] * r["q"] for r in rs) / q if q else None), len(rs), q

    print("  lot-weighted per-contract (n fills / lots):")
    for key in ("stated", "loo", "mid30", "mid60", "m30", "m60", "real", "fee"):
        v, n, q = agg(rows, key)
        print("    %-7s %s  (%d / %d)" % (key, "   None" if v is None else "%+.4f" % v, n, q))
    for s in sorted({r["series"] for r in rows}):
        rs = [r for r in rows if r["series"] == s]
        print("    %-9s %d fills, %d lots: stated %s, mid30 %s, real %s" % (
            s, len(rs), sum(r["q"] for r in rs), *("%+.4f" % agg(rs, k)[0] if agg(rs, k)[0] is not None else "None" for k in ("stated", "mid30", "real"))))
    lastd = dict(lasts)
    res, zs = collections.defaultdict(lambda: [0.0, 0]), []
    for f in buys:
        mk, side = f["inst"].rsplit(":", 1)
        t0 = snap_at(f["ts"])
        m = IDX[t0][mk]
        l = lastd.get(t0) or {}
        if l.get("trail") is not None:
            spot = l["ref"] - l["trail"]
        else:
            q0 = next(x for x in SNAPS if x["ts"] == t0)["perps"]["P:KXBRENTFUTURE"]
            spot = q0["ref"] / q0["cs"]
        t = (m["close"] - t0) / YEAR_S
        k = m["strike"]["floor"]
        ci = centre_impl(t0, m["event"])
        cost = f["px"] + f["fee"] / f["qty"]
        zs.append((mk.split(":")[1] if ":" in mk else mk, f["qty"], f["px"], round(math.log(spot / k) / (V_TRADE * math.sqrt(t)), 2)))
        outs = {"v0.25": 0.25, "v_trade": V_TRADE}
        if ci:
            outs["v_impl"] = 0.39894 / ci[1] / (ci[0] * math.sqrt(t))
        for name, v in outs.items():
            py = pr(spot, k, t, v)
            res[name][0] += ((py if side == "Y" else 1 - py) - cost) * f["qty"]
            res[name][1] += f["qty"]
        if ci:
            py = pr(ci[0] * math.exp(0.5 * V_TRADE ** 2 * t), k, t, V_TRADE)
            res["ctr+v_trade"][0] += ((py if side == "Y" else 1 - py) - cost) * f["qty"]
            res["ctr+v_trade"][1] += f["qty"]
    print("  re-priced edge per lot after fee (level = the bot's own; V_TRADE=%.4f from %d open-bar steps): %s" % (
        V_TRADE, V_N, {k: round(v[0] / v[1], 4) for k, v in res.items() if v[1]}))
    lots = sum(r["q"] for r in rows)
    near = sum(q for _, q, _, z in zs if abs(z) < 1.0)
    print("  moneyness: lots with |ln(level/K)/(V_TRADE sqrt(T))| < 1: %d of %d (%.0f%%); rung, lots, price, z of each buy:" % (near, lots, 100.0 * near / lots))
    print("    " + "; ".join("%s %d @%.2f z%+.2f" % (a.split("-T")[0][-8:] + "-T" + a.split("-T")[1].split(":")[0], b, c, d) for a, b, c, d in zs))


if __name__ == "__main__":
    print("ledger snapshots %d (%s .. %s); trading-time Brent vol V_TRADE %.4f from %d steps" % (len(SNAPS), T(SNAPS[0]["ts"]), T(SNAPS[-1]["ts"]), V_TRADE, V_N))
    for mode in ("as recorded", "NO sizes rebuilt"):
        print("\n\n##### SNAPSHOT MODE: %s #####" % mode)
        for p, prm in RUNS:
            run(p, prm, mode)
