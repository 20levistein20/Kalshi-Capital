"""Replay P3-06 (p3_tail_maker, "Bracket tail NO maker") quote rule on the engine's compact snapshots (read-only).

Calls the bot's own BracketTailMaker.candidates() (tail-mass filter, 3-12c YES-ask band, join/improve rule,
min_hours=4 window, min_edge) with a stub ctx per snapshot. For each quote it would post, it prints the
distance to an INDEPENDENT value: the same bracket priced off the KXBTCD / KXETHD / KXINXU / KXNASDAQ100U
threshold ladder at the same underlying and close, P(lo <= S <= hi) = P(S > lo) - P(S > hi).

Independent P(S > K): threshold rungs with both sides quoted and spread <= 5c, mid = (yb+ya)/2. Interpolated
in PROBIT space (z = Phi^-1(P(S <= K)) piecewise-linear in K between the nearest informative rungs; outside the
rung range, a weighted global probit fit z = a + b K). A global-fit-only value is printed as a check.

Limits: compact snaps carry no ctx.ext, so the bot's Coinbase+DVOL lognormal filter is NOT applied (models={})
- the replay is an upper bound on what it quotes, and its logged fair is y*(1-m) only. Snaps carry no nbs; the
NO-bid size is taken as the YES-ask size (same resting orders on Kalshi). Stateful caps (max_resting, max_new,
one entry per market, fade) are ignored, so a market quoted in many snapshots counts many times.
Snapshot spacing is ~30 min, so fill markouts are at the snapshots nearest +30/+60 min (+-15 min).

Usage: python3 pods/P3/research/replay_p306.py
"""
import bisect, collections, glob, gzip, json, math, os, statistics, sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.fees import fee as kfee
from engine.model import Market
from engine.util import norm_cdf, norm_ppf
from fund.subjects import subject_key
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker

THRESH = {"KXBTC": "KXBTCD", "KXETH": "KXETHD", "KXINX": "KXINXU", "KXNASDAQ100": "KXNASDAQ100U"}
MAX_SPREAD = 0.05


class Ctx:
    def __init__(self, ts, markets):
        self.now = ts
        self.markets = markets
        self.by_id = {m["id"]: m for m in markets}

    def subject(self, m):
        return subject_key(m)

    def pos(self, tok):
        return 0.0

    def cost_per(self, mid, px, maker=False):
        return px + kfee({}, self.by_id.get(mid), px, 100, maker) / 100.0


def load_snaps():
    out = []
    for f in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
        s = json.load(gzip.open(f))
        if not s.get("ok"):
            continue
        ms = []
        for d in s["markets"]:
            m = Market(d)
            if m.get("nbs") is None and m.get("nb") is not None:
                m["nbs"] = m.get("yas") or 0.0            # NO bid at 1-ya rests as the YES ask
            ms.append(m)
        out.append((s["ts"], f[-23:-8], ms))
    return out


class Ladder:
    """P(S > K) from informative threshold rungs at one (und, close)."""

    def __init__(self, rungs):
        pts = sorted((float(m["strike"]["floor"]), (m["yb"] + m["ya"]) / 2.0, m["ya"] - m["yb"]) for m in rungs)
        self.n = len(pts)
        self.K = [k for k, _, _ in pts]
        cdf = [min(0.995, max(0.005, 1.0 - p)) for _, p, _ in pts]
        for i in range(1, len(cdf)):                     # monotone CDF (running max)
            cdf[i] = max(cdf[i], cdf[i - 1])
        self.z = [norm_ppf(c) for c in cdf]
        # weighted global probit fit, weights favour the informative middle and tight spreads
        w = [c * (1 - c) / max(0.01, s) for c, (_, _, s) in zip(cdf, pts)]
        sw = sum(w)
        mk = sum(wi * k for wi, k in zip(w, self.K)) / sw
        mz = sum(wi * z for wi, z in zip(w, self.z)) / sw
        vk = sum(wi * (k - mk) ** 2 for wi, k in zip(w, self.K))
        self.b = sum(wi * (k - mk) * (z - mz) for wi, k, z in zip(w, self.K, self.z)) / vk if vk > 0 else 0.0
        self.a = mz - self.b * mk

    def above_global(self, K):
        return 1.0 - norm_cdf(self.a + self.b * K)

    def above(self, K):
        """(P(S>K), extrapolated?) piecewise probit inside the rung range, global fit outside."""
        if K < self.K[0] - 1e-6 or K > self.K[-1] + 1e-6:
            return self.above_global(K), True
        i = bisect.bisect_left(self.K, K - 1e-6)
        if abs(self.K[i] - K) < 0.02 or i == 0:
            return 1.0 - norm_cdf(self.z[i]), False
        k0, k1, z0, z1 = self.K[i - 1], self.K[i], self.z[i - 1], self.z[i]
        return 1.0 - norm_cdf(z0 + (z1 - z0) * (K - k0) / (k1 - k0)), False


def ladders(ms):
    groups = collections.defaultdict(list)
    for m in ms:
        s = m.get("strike") or {}
        if m.get("series") in THRESH.values() and s.get("type") in ("greater", "greater_or_equal") \
                and s.get("floor") is not None and m.get("yb") is not None and m.get("ya") is not None \
                and m["ya"] - m["yb"] <= MAX_SPREAD + 1e-9:
            groups[(m.get("und"), m.get("close"))].append(m)
    return {k: Ladder(v) for k, v in groups.items() if len(v) >= 3}


def indep(m, lads, glob_only=False):
    """Independent YES of a bracket market, or (None, reason)."""
    L = lads.get((m.get("und"), m.get("close")))
    if L is None:
        return None, "no threshold ladder", None
    f = L.above_global if glob_only else (lambda k: L.above(k)[0])
    s = m["strike"]
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    # bracket floor lo means S >= lo, i.e. S > lo - 0.01 (threshold strikes are xx.99)
    ext = False
    if t == "between":
        a, b = f(lo - 0.01), f(hi)
        ext = L.above(lo - 0.01)[1] or L.above(hi)[1]
        v = max(0.0, a - b)
    elif t in ("less", "less_or_equal"):
        v, ext = 1.0 - f(hi), L.above(hi)[1]
    elif t in ("greater", "greater_or_equal"):
        v, ext = f(lo), L.above(lo)[1]
    else:
        return None, "no strike", None
    return v, ("extrap" if ext else "interp"), L.n


def q3(xs):
    if len(xs) < 10:
        return sorted(round(x, 3) for x in xs)
    d = statistics.quantiles(xs, n=10)
    return [round(d[0], 3), round(statistics.median(xs), 3), round(d[8], 3)]


def main():
    bot = BracketTailMaker()
    snaps = load_snaps()
    print(f"snapshots {len(snaps)}  span {snaps[0][1]} .. {snaps[-1][1]}")
    rows, gates = [], collections.Counter()
    for ts, name, ms in snaps:
        lads = ladders(ms)
        ctx = Ctx(ts, ms)
        for edge, mid_id, m, px, fair, y in bot.candidates(ctx, {}, {}, set()):
            yimp = round(1.0 - px, 4)
            v, how, nr = indep(m, lads)
            vg = indep(m, lads, glob_only=True)[0]
            gates[how] += 1
            rows.append(dict(snap=name, id=mid_id[2:], h=(m["close"] - ts) / 3600.0, px=px, yimp=yimp, yb=m.get("yb"),
                             ya=y, fair=fair, last=m.get("last"), v=v, vg=vg, how=how, nr=nr,
                             touch=abs(px - m["nb"]) < 1e-9,
                             d=None if v is None else v - yimp, dl=None if m.get("last") is None else m["last"] - yimp))
    print("quotes", len(rows), "unique markets", len({r["id"] for r in rows}), "independent value:", dict(gates))
    print(f"{'snap':15} {'market':32} {'h2c':>6} {'NObid':>6} {'Yimp':>5} {'yb/ya':>9} {'indep':>6} {'glob':>6} {'d_val':>6} {'last':>5} {'d_last':>6} how")
    for r in rows:
        f = lambda x, w=6: f"{x:{w}.3f}" if x is not None else " " * (w - 1) + "-"
        print(f"{r['snap']:15} {r['id']:32} {r['h']:6.1f} {r['px']:6.2f} {r['yimp']:5.2f} {r['yb']:4.2f}/{r['ya']:4.2f} "
              f"{f(r['v'])} {f(r['vg'])} {f(r['d'])} {f(r['last'], 5)} {f(r['dl'])} {r['how']}{'' if r['touch'] else ' IMPROVE'}")
    dv = [r["d"] for r in rows if r["d"] is not None]
    dg = [r["vg"] - r["yimp"] for r in rows if r["vg"] is not None]
    dl = [r["dl"] for r in rows if r["dl"] is not None]
    print("\nSUMMARY (d_val = independent YES - implied YES level; > 0 = we sell YES below value)")
    print("  d_val (probit interp) p10/p50/p90", q3(dv), "n", len(dv), " mean", round(statistics.mean(dv), 4) if dv else None)
    print("  d_val (global probit) p10/p50/p90", q3(dg), "n", len(dg))
    print("  d_last (last - implied YES) p10/p50/p90", q3(dl), "n", len(dl))
    print("  |d_val| >= 10c:", sum(abs(x) >= 0.10 for x in dv), " |d_val| <= 2c:", sum(abs(x) <= 0.02 for x in dv))
    print("  quotes at the touch (join):", sum(r["touch"] for r in rows), "of", len(rows), " improve:", sum(not r["touch"] for r in rows))
    print("  implied YES BELOW independent value (d_val > 0, negative edge):", sum(x > 0 for x in dv), "of", len(dv))
    print("  implied YES below value by >= 1c:", sum(x >= 0.01 for x in dv), "  above value by >= 1c (positive edge):", sum(x <= -0.01 for x in dv))
    by_s = collections.defaultdict(list)
    for r in rows:
        if r["d"] is not None:
            by_s[r["id"].split("-")[0]].append(r["d"])
    for s, xs in sorted(by_s.items()):
        print(f"  {s:12} n {len(xs):3}  d_val p10/p50/p90 {q3(xs)}  neg-edge {sum(x > 0 for x in xs)}")
    # value of the ladder of interest: bot fair vs independent
    fr = [r["v"] - r["fair"] for r in rows if r["v"] is not None]
    print("  independent - bot's logged fair y*(1-m) p10/p50/p90", q3(fr), " indep > bot fair:", sum(x > 0 for x in fr), "of", len(fr))

    # ---- actual fills
    print("\nP3-06 FILLS (data/fills)")
    fills = []
    for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") == "P3-06":
                fills.append(r)
    settle = {}
    for f in glob.glob(f"{ROOT}/data/episodes/*/settlement.json"):
        settle.update(json.load(open(f)))
    tss = [s[0] for s in snaps]
    lad_cache = {}

    def lads_at(i):
        if i not in lad_cache:
            lad_cache[i] = ladders(snaps[i][2])
        return lad_cache[i]

    def val_at(i, mid):
        m = next((x for x in snaps[i][2] if x["id"] == mid), None)
        if m is None:
            return None, None
        return indep(m, lads_at(i))[0], m

    for r in fills:
        mid = r["inst"][:-2]
        yimp = 1.0 - r["px"] if r["inst"].endswith(":N") else r["px"]
        i = bisect.bisect_right(tss, r["ts"]) - 1
        v, m = val_at(i, mid) if i >= 0 else (None, None)
        out = settle.get(mid[2:])
        line = (f"  {mid[2:]:28} qty {r['qty']:3} NO@{r['px']:.2f} (YES-eq {yimp:.2f}) logged fair {r['fair']:.4f} | "
                f"snap {snaps[i][1]} (-{(r['ts'] - tss[i]) / 60:.0f}m) yb/ya {m and m.get('yb')}/{m and m.get('ya')} "
                f"indep {v if v is None else round(v, 4)} d_val {None if v is None else round(v - yimp, 4)}")
        for lag in (30, 60):
            tgt = r["ts"] + lag * 60
            j = min(range(len(tss)), key=lambda k: abs(tss[k] - tgt))
            if tss[j] > r["ts"] and abs(tss[j] - tgt) <= 900:
                vj = val_at(j, mid)[0]
                line += f" | +{lag}m@{(tss[j] - r['ts']) / 60:.0f}m indep {vj if vj is None else round(vj, 4)}"
                if vj is not None and v is not None:
                    line += f" (mkout {round(vj - v, 4):+})"
            else:
                line += f" | +{lag}m n/a"
        line += f" | settled {'n/a' if out is None else out}" + ("" if out is None else f" P&L/ct {round((1 - out) - r['px'], 2)}")
        print(line)


if __name__ == "__main__":
    main()
