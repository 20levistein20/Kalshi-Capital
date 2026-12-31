"""LADDERFAIR-722 step 2: score the pre-registered cell (research/notes/ladderfair_722_prereg.txt, sha256 beside it).

    python3 -I research/notes/code/ladderfair_722_score.py            (about 40 s; prints everything, writes nothing)

Question: after the perp moves enough to shift some rung's fair by >= X cents between two ~2-minute frames, how many ticks does the
same-underlying ladder take to reprice, and does a taker buying one rung one tick later clear fee + spread?  Pairing rule: the perp signal
is the PUBLIC PRINT tape up to the frame's own ts T_k (or the frames' `ref` at its own ref_ts); the quotes of frame k are fetched at or after
T_k; the entry is the quote of frame k+1 (one tick later), never frame k.
"""
import bisect
import collections
import math
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
from engine import panel  # noqa: E402

GAP = (90.0, 150.0)
T0_PRINTS = 1798362824.0 + 60       # first perp print on the ledger + 1 min
MIN_EDGE = 0.02
EXIT_TICKS = 5
QCAP = 20
T_BAR = 2.39                        # alpha 0.05 / 6 cells, one-sided (Bonferroni, prereg)
MIN_DAYS, MIN_EP = 20, 100


def settle_left(E, t):
    return E["settle"] - t


def p_trans(curve, cb, d, w, K):
    ks, ps = curve
    return L.interp(ks, ps, cb + (K - cb - d) / w)


class Cache:
    def __init__(self):
        self.c = {}

    def curve(self, E, i):
        key = (id(E), i)
        if key not in self.c:
            cv = L.curve(E["frames"][i][2])
            cb = L.centre(*cv) if cv else None
            self.c[key] = (cv, cb)
        return self.c[key]


def chain(E, k, j):
    """index of the frame j ticks after k if every step is 90-150 s, else None."""
    fr = E["frames"]
    i = k
    for _ in range(j):
        if i + 1 >= len(fr) or not GAP[0] <= fr[i + 1][0] - fr[i][0] <= GAP[1]:
            return None
        i += 1
    return i


def mids_raw(rows, max_spread=0.10):
    out = {}
    for K, v in rows.items():
        yb, ya = v[0], v[1]
        if yb is None or ya is None or ya <= 0 or ya < yb or ya - yb > max_spread + 1e-9:
            continue
        out[K] = (yb + ya) / 2.0
    return out


def find_triggers(ev, perps, cs, series, X, clock, min_left, shift=0.0, cache=None, after=0.0):
    cache = cache or Cache()
    eps = []
    for (s, e), E in sorted(ev.items(), key=lambda kv: kv[1]["frames"][0][0]):
        if s not in series:
            continue
        tkr = L.SER[s]
        P = perps.get(tkr)
        if P is None:
            continue
        sig = P.S if clock == "prints" else P.S_ref
        c = cs[tkr]
        fr = E["frames"]
        silent_until = -1e18
        for k in range(1, len(fr)):
            t0, t1 = fr[k - 1][0], fr[k][0]
            if not GAP[0] <= t1 - t0 <= GAP[1] or t1 > E["settle"] - min_left or t0 < max(T0_PRINTS + abs(shift), after):
                continue
            if t1 < silent_until:
                continue
            a, b = sig(t0 + shift), sig(t1 + shift)
            if a is None or b is None:
                continue
            cv, cb = cache.curve(E, k - 1)
            if cv is None or cb is None:
                continue
            d = (b - a) / c
            w = math.sqrt(max(settle_left(E, t1), 60) / max(settle_left(E, t0), 60))
            ks, ps = cv
            best = 0.0
            for K, p in zip(ks, ps):
                if 0.05 <= p <= 0.95:
                    q = p_trans(cv, cb, d, w, K)
                    if q is not None:
                        best = max(best, abs(q - p))
            if best >= X:
                eps.append({"series": s, "event": e, "E": E, "k": k, "t0": t0, "t1": t1, "d": d, "X": best, "sig": sig, "c": c,
                            "day": L.day_of(E["settle"]), "shift": shift})
                silent_until = t1 + 600.0
    return eps


def stale(ep, j, cache, base_ps_only=False):
    """(stale_j, pre_j, nrungs): cents, signed by the move; None if frame k+j is missing."""
    E, k = ep["E"], ep["k"]
    i = chain(E, k, j)
    if i is None:
        return None
    cv, cb = cache.curve(E, k - 1)
    t_ref = E["frames"][k - 1][0]
    tj = E["frames"][i][0]
    sig, c, sh = ep["sig"], ep["c"], ep["shift"]
    s0, sj, sk = sig(t_ref + sh), sig(tj + sh), sig(ep["t1"] + sh)
    if None in (s0, sj, sk):
        return None
    sgn = 1.0 if ep["d"] > 0 else -1.0
    wj = math.sqrt(max(settle_left(E, tj), 60) / max(settle_left(E, t_ref), 60))
    wk = math.sqrt(max(settle_left(E, ep["t1"]), 60) / max(settle_left(E, t_ref), 60))
    now = mids_raw(E["frames"][i][2])
    ks, ps = cv
    st, pre, n = 0.0, 0.0, 0
    for K, p in zip(ks, ps):
        if not 0.15 <= p <= 0.85 or K not in now:
            continue
        qj = p_trans(cv, cb, (sj - s0) / c, wj, K)
        qk = p_trans(cv, cb, (sk - s0) / c, wk, K)
        if qj is None or qk is None:
            continue
        st += qj - now[K]
        pre += qk - p
        n += 1
    if n == 0:
        return None
    return sgn * st / n, sgn * pre / n, n


def perp_kept(ep, j):
    """share of the trigger move still in the perp j ticks after k: sign * (S(T_{k+j}) - S(T_{k-1})) / |d|  (1 = kept, 0 = fully reverted)."""
    E, k = ep["E"], ep["k"]
    i = chain(E, k, j)
    if i is None:
        return None
    sig, sh = ep["sig"], ep["shift"]
    s0, sj = sig(E["frames"][k - 1][0] + sh), sig(E["frames"][i][0] + sh)
    if s0 is None or sj is None or ep["d"] == 0:
        return None
    return (sj - s0) / ep["c"] * (1.0 if ep["d"] > 0 else -1.0) / abs(ep["d"])


def trade(ep, jent, cache, exit_ticks=EXIT_TICKS, outcomes=None):
    """one rung-side at frame k+jent; returns dict or None (no frame / no edge). Books a, b, c in cents per contract."""
    E, k = ep["E"], ep["k"]
    i = chain(E, k, jent)
    if i is None:
        return {"why": "noframe"}
    cv, cb = cache.curve(E, k - 1)
    t_ref = E["frames"][k - 1][0]
    ti = E["frames"][i][0]
    sig, c, sh = ep["sig"], ep["c"], ep["shift"]
    s0, si = sig(t_ref + sh), sig(ti + sh)
    if s0 is None or si is None:
        return {"why": "nosig"}
    w = math.sqrt(max(settle_left(E, ti), 60) / max(settle_left(E, t_ref), 60))
    ks, ps = cv
    basemid = dict(zip(ks, ps))
    rows = E["frames"][i][2]
    best = None
    for K, v in rows.items():
        yb, ya, ybs, yas = v[0], v[1], v[2], v[3]
        if K not in basemid or not 0.10 <= basemid[K] <= 0.90:
            continue
        if yb is None or ya is None or ya >= 1.0 or yb <= 0.0 or ya < yb:
            continue
        q = p_trans(cv, cb, (si - s0) / c, w, K)
        if q is None:
            continue
        for side in ("Y", "N"):
            if side == "Y":
                px, sz, pf = ya, yas, q
            else:
                px, sz, pf = 1.0 - yb, ybs, 1.0 - q
            if sz is None or sz < 1:
                continue
            qty = min(int(sz), QCAP)
            fee = L.fee_pc(px, qty)
            edge = pf - px - fee
            if best is None or edge > best["edge"]:
                best = {"edge": edge, "K": K, "side": side, "px": px, "sz": sz, "qty": qty, "fee": fee, "id": v[4], "pf": pf,
                        "spread": ya - yb, "i": i}
    if best is None or best["edge"] < MIN_EDGE:
        return {"why": "noedge", "best": best}
    b = best
    out = dict(b)
    out["why"] = "trade"
    res = (outcomes or {}).get(b["id"])
    if res is not None and res[0] in (0.0, 1.0):
        pay = res[0] if b["side"] == "Y" else 1.0 - res[0]
        out["a"] = pay - b["px"] - b["fee"]
    else:
        out["a"] = None
    ix = chain(E, i, exit_ticks)
    out["b"] = out["c"] = None
    out["exit_why"] = "nochain" if ix is None else "ok"
    out["wall"] = b["px"] - (b["px"] - (b["spread"] / 2.0)) + b["fee"] if False else None
    if ix is not None:
        v = E["frames"][ix][2].get(b["K"])
        if not (v and v[0] is not None and v[1] is not None and v[1] >= v[0]):
            out["exit_why"] = "rung one-sided or gone"
        if v and v[0] is not None and v[1] is not None and v[1] >= v[0]:
            yb, ya = v[0], v[1]
            if b["side"] == "Y":
                bid, mid = yb, (yb + ya) / 2.0
            else:
                bid, mid = 1.0 - ya, 1.0 - (yb + ya) / 2.0
            out["c"] = mid - b["px"] - b["fee"]
            if bid > 0:
                out["b"] = bid - b["px"] - b["fee"] - L.fee_pc(bid, b["qty"])
    return out


def mean_se(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None, None, 0
    m = sum(xs) / len(xs)
    se = statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else None
    return m, se, len(xs)


def fmt(m, se, n, scale=100.0, unit="c"):
    if m is None:
        return "n=0"
    return f"{m*scale:+6.2f}{unit}" + (f" (se {se*scale:.2f}, n {n})" if se is not None else f" (n {n})")


def day_stats(vals_by_day):
    dm = {d: sum(v) / len(v) for d, v in vals_by_day.items() if v}
    n = len(dm)
    if n == 0:
        return None, None, 0, 0.0, dm
    m = sum(dm.values()) / n
    if n > 1:
        sd = statistics.stdev(dm.values())
        t = m / (sd / math.sqrt(n)) if sd > 0 else None
    else:
        t = None
    pos = sum(1 for v in dm.values() if v > 0) / n
    return m, t, n, pos, dm


def run_cell(name, ev, perps, cs, outcomes, series, X, clock, entry_j, min_left, cache, shift=0.0, show_lag=True, verbose=True, after=0.0):
    eps = find_triggers(ev, perps, cs, series, X, clock, min_left, shift, cache, after)
    lines = []
    lines.append(f"\n##### CELL {name}: series {','.join(sorted(series))} | X >= {X:.2f} | clock {clock} | entry tick k+{entry_j} | min left {int(min_left)} s"
                 + (f" | PLACEBO shift {shift:+.0f}s" if shift else ""))
    bydays = collections.Counter(e["day"] for e in eps)
    byser = collections.Counter(e["series"] for e in eps)
    lines.append(f"episodes {len(eps)} on {len(bydays)} close days {dict(sorted(bydays.items()))}; by series {dict(sorted(byser.items()))}")
    if show_lag and eps:
        lines.append("  LAG: stale_j = cents the ladder mids are still short of the perp-translated base curve, signed with the move; pre = what the full translation was worth")
        rep = None
        for j in range(0, 6):
            st, pre = [], []
            for e in eps:
                r = stale(e, j, cache)
                if r:
                    st.append(r[0]); pre.append(r[1])
            if not st:
                continue
            ms, ses, n = mean_se(st)
            mp = sum(pre) / len(pre)
            ratio = ms / mp if mp else float("nan")
            if rep is None and ratio <= 0.25:
                rep = j
            lines.append(f"    j={j}: n {n:3d}  pre {mp*100:+6.2f}c  stale {fmt(ms, ses, n)}  stale/pre {ratio:+.2f}")
        lines.append(f"  repriced (stale/pre <= 0.25) first at j = {rep}")
        kept = []
        for j in range(0, 6):
            v = [perp_kept(e, j) for e in eps]
            v = [x for x in v if x is not None]
            if v:
                kept.append(f"j{j} {sum(v)/len(v):.2f} (n {len(v)})")
        lines.append("  share of the trigger move still in the PERP (print tape) at j ticks (1 = kept, 0 = reverted): " + " | ".join(kept))
        for s_ in sorted(byser):
            row = []
            for j in range(0, 6):
                v = [stale(e, j, cache) for e in eps if e["series"] == s_]
                v = [x for x in v if x]
                if v:
                    row.append(f"j{j}: {sum(x[0] for x in v)/len(v)*100:+5.1f}/{sum(x[1] for x in v)/len(v)*100:+5.1f} (n {len(v)})")
            lines.append(f"    {s_:10s} stale/pre cents  " + " | ".join(row))
    trs = [(e, trade(e, entry_j, cache, outcomes=outcomes)) for e in eps]
    ok = [(e, t) for e, t in trs if t and t.get("why") == "trade"]
    why = collections.Counter(t.get("why") for _, t in trs if t)
    lines.append(f"  TRADE (one per episode, model edge >= {MIN_EDGE*100:.0f}c net of entry fee): {len(ok)} trades of {len(eps)} episodes; skipped {dict(why)}")
    if ok:
        lines.append("    exit exclusions: " + str(dict(collections.Counter(t["exit_why"] for _, t in ok))) + "; trades with an outcome on file: "
                     + str(sum(1 for _, t in ok if t.get("a") is not None)))
        walls = sorted(t["fee"] + t["spread"] / 2.0 for _, t in ok)
        lines.append(f"    cost wall to the mid at entry (taker fee + half the spread), cents: median {walls[len(walls)//2]*100:.2f}, p10 {walls[int(.1*(len(walls)-1))]*100:.2f}, p90 {walls[int(.9*(len(walls)-1))]*100:.2f}")
        szs = sorted(t["sz"] for _, t in ok)
        sp = sorted(t["spread"] for _, t in ok)
        pxs = sorted(t["px"] for _, t in ok)
        lines.append(f"    displayed size at the quote taken: median {szs[len(szs)//2]:.1f}, p10 {szs[int(.1*(len(szs)-1))]:.1f}, p90 {szs[int(.9*(len(szs)-1))]:.1f}; "
                     f"spread median {sp[len(sp)//2]*100:.0f}c; ask paid median {pxs[len(pxs)//2]:.2f}; entry fee per contract median "
                     f"{sorted(t['fee'] for _, t in ok)[len(ok)//2]*100:.2f}c; model edge mean {sum(t['edge'] for _, t in ok)/len(ok)*100:+.2f}c")
        res = {}
        for key, lab in (("a", "(a) held to result"), ("b", "(b) sold at the bid +5 ticks, both fees"), ("c", "(c) mid mark +5 ticks, entry fee only")):
            vals = [(e["day"], t[key]) for e, t in ok if t.get(key) is not None]
            m, se, n = mean_se([v for _, v in vals])
            byday = collections.defaultdict(list)
            for d, v in vals:
                byday[d].append(v)
            dm, dt, nd, pos, dmap = day_stats(byday)
            lines.append(f"    {lab:46s} episodes {fmt(m, se, n)} | day-mean {fmt(dm, None, nd)}  t {('%.2f' % dt) if dt is not None else 'n/a'}  "
                         f"days>0 {pos*100:.0f}%  per day " + " ".join(f"{d[5:]}:{v*100:+.1f}" for d, v in sorted(dmap.items())))
            res[key] = (m, dm, dt, nd, pos, n)
        # by series for (a) and (c)
        for s in sorted(byser):
            row = []
            for key in ("a", "b", "c"):
                v = [t[key] for e, t in ok if e["series"] == s and t.get(key) is not None]
                m, se, n = mean_se(v)
                row.append(f"{key}: {fmt(m, se, n)}" if n else f"{key}: n=0")
            lines.append(f"      {s:10s} " + " | ".join(row))
        # verdict
        days_all = len({e["day"] for e in eps})
        a, b = res["a"], res["b"]
        if days_all < MIN_DAYS:
            v = f"NOT EVIDENCE YET ({days_all} close days, {MIN_DAYS} needed); sign of (a) {('+' if (a[1] or 0) > 0 else '-')}, (b) {('+' if (b[1] or 0) > 0 else '-')}"
        elif len(eps) < MIN_EP:
            v = f"NOT EVIDENCE YET ({len(eps)} episodes, {MIN_EP} needed)"
        elif a[1] and a[1] > 0 and a[2] and a[2] >= T_BAR and a[4] >= 0.6 and b[1] and b[1] > 0:
            v = "TRADABLE LEAD (to replay and pre-register, never a seat)"
        else:
            v = "NOT TOLD APART FROM ZERO" if (a[1] or 0) > 0 else "NEGATIVE"
        lines.append(f"  VERDICT (code): {v}")
    if verbose:
        print("\n".join(lines))
    return eps, ok, lines


if __name__ == "__main__":
    ev, perps, cs = L.load(list(L.SER))
    outcomes = panel.outcomes(L.DATA)
    cache = Cache()
    six = set(L.SIX)
    print(f"events loaded {len(ev)}; frames from {L.hhmm(min(E['frames'][0][0] for E in ev.values()))} to {L.hhmm(max(E['frames'][-1][0] for E in ev.values()))}; outcomes {len(outcomes)}")
    run_cell("PRIMARY", ev, perps, cs, outcomes, six, 0.06, "prints", 1, 2400.0, cache)
    run_cell("a: X=0.04", ev, perps, cs, outcomes, six, 0.04, "prints", 1, 2400.0, cache)
    run_cell("b: X=0.08", ev, perps, cs, outcomes, six, 0.08, "prints", 1, 2400.0, cache)
    run_cell("c: ref clock", ev, perps, cs, outcomes, six, 0.06, "ref", 1, 2400.0, cache)
    run_cell("d: entry at frame k (UPPER bound)", ev, perps, cs, outcomes, six, 0.06, "prints", 0, 2400.0, cache, show_lag=False)
    run_cell("e: entry at k+2", ev, perps, cs, outcomes, six, 0.06, "prints", 2, 2400.0, cache, show_lag=False)
    run_cell("f: Pt/Pd hourly extension", ev, perps, cs, outcomes, {"KXPLATINUMH", "KXPALLADIUMH"}, 0.06, "prints", 1, 600.0, cache)
    FIX = 1798528200.0                  # 2026-12-29 07:30Z: the first tick after the last frame whose perp ref was newer than its ts (07:25:09Z)
    print("\n##### POST-HOC cells c2 / c3 (not in the pre-registered list; Bonferroni m becomes 8): the frames from 2026-12-29 07:30Z on, where the frames' own ref is older than ts")
    run_cell("c2 (post-hoc): ref clock, frames after the perp-clock fix", ev, perps, cs, outcomes, six, 0.06, "ref", 1, 2400.0, cache, after=FIX)
    run_cell("c3 (post-hoc): prints clock, the same frames after the fix", ev, perps, cs, outcomes, six, 0.06, "prints", 1, 2400.0, cache, after=FIX)
    for sh in (-1800.0, 1800.0):
        run_cell(f"PLACEBO {sh:+.0f}s (perp signal from another time)", ev, perps, cs, outcomes, six, 0.06, "prints", 1, 2400.0, cache, shift=sh)
