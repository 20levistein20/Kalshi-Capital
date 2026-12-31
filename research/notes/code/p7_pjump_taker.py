"""P7 perp-jump study, part 3: after a perp jump, does a taker who buys the rungs a lognormal around the perp's NEW level prices > 3c better
than the ask make money by the settle?  Pre-registered cells: research/notes/p7-perp-jump-ladder-lag-2026-12-31.prereg.txt (hash printed below).
Run from the repo root:  python3 -I research/notes/code/p7_pjump_taker.py > research/notes/p7-perp-jump-taker.out.txt
First read of settlement outcomes in this study.  Deterministic, stdlib only, no network, default readers only (no hold-out).  Paper only.
"""
import hashlib
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_pjump_lib as L  # noqa: E402

PREREG = L.ROOT / "research/notes/p7-perp-jump-ladder-lag-2026-12-31.prereg.txt"
J_LIST = [0.015, 0.02, 0.03]
K_LIST = [1, 2, 3]
EDGE = 0.03
ASK_LO, ASK_HI = 0.03, 0.97
MIN_DAYS = 20
T_BAR = 3.02


def load_ctx():
    cand, _ = L.load_candles()
    return dict(cand=cand, lad=L.load_ladders(), cs=L.cs_by_ticker(), res=L.outcome_map())


def level_of(ctx, t, H):
    c = ctx["cand"][t].get(H - L.H1)
    return c[3] / ctx["cs"][t] if c else None


def basis_at(ctx, t, lid, e, Hb):
    c = L.centre(lid, e, Hb)
    lv = level_of(ctx, t, Hb)
    if not c or lv is None:
        return None
    return math.log(c[0] / lv)


def score_entry(ctx, t, lid, e, H, base):
    """-> {'A': (net mean cents or None, n rungs, mean claimed edge c), 'B': ...} or None when no model can be built at H.
    A rung is taken when its side is more than 3c under the model price, before the fee."""
    cand = ctx["cand"][t]
    lv = level_of(ctx, t, H)
    vol, nv = L.prior_vol(cand, H - L.H1)
    if lv is None or vol is None or H >= e["st"] or not e["q"].get(H):
        return None
    ho = L.open_hours(cand, H, e["st"], H - L.H1)
    if ho is None:
        return None
    s = vol * math.sqrt(max(ho, 0.25))
    adj = L.ROUND.get(e["series"], 0.0)
    out = {}
    for var, lvl in (("A", lv), ("B", lv * math.exp(base) if base is not None else None)):
        if lvl is None:
            out[var] = None
            continue
        nets, edges, sides = [], [], []
        for rid, (yb, ya) in e["q"][H].items():
            if ya < yb or ya - yb > L.MAX_SPREAD + 1e-9:
                continue
            r = ctx["res"].get(rid)
            if r is None:
                continue
            p = L.N((math.log(lvl) - math.log(e["k"][rid] + adj) - 0.5 * s * s) / s)
            na = 1.0 - yb
            side = None
            if ASK_LO <= ya <= ASK_HI and p - ya > EDGE:
                side, ask, win, edge = "Y", ya, r, p - ya
            elif ASK_LO <= na <= ASK_HI and (1.0 - p) - na > EDGE:
                side, ask, win, edge = "N", na, 1.0 - r, (1.0 - p) - na
            if side:
                nets.append((win - ask - L.fee_pc(ask, e["fee"][rid])) * 100.0)
                edges.append(edge * 100.0)
                sides.append(side)
        out[var] = (st.fmean(nets) if nets else None, len(nets), st.fmean(edges) if edges else None, sides, nets)
    return out


def jump_entries(ctx, J, k):
    """entries for the cell (J, k): one per independent jump with a ladder, a base, and a model at T + k h."""
    ents, n_jumps = [], 0
    for t in L.ORDER:
        ser = L.PERP_LADDER[t]
        if not ser:
            continue
        for c in L.clusters(L.jumps(ctx["cand"][t], J)):
            T, m, w = c[0]
            n_jumps += 1
            nl = L.next_ladder(ctx["lad"], ser, T)
            if not nl:
                continue
            lid, e = nl
            H = T + k * L.H1
            base = basis_at(ctx, t, lid, e, T - w * L.H1)
            if base is None:
                continue
            r = score_entry(ctx, t, lid, e, H, base)
            if r is None or r["A"] is None or r["B"] is None:
                continue
            ents.append(dict(t=t, lid=lid, st=e["st"], day=L.day_of(e["close"]), T=T, m=m, H=H, hts=(e["st"] - H) / L.H1, r=r))
    return ents, n_jumps


def quiet(ctx, t, H):
    cand = ctx["cand"][t]
    for kk in range(1, 8):
        T = H - kk * L.H1
        a, b, c = cand.get(T), cand.get(T - L.H1), cand.get(T - 2 * L.H1)
        if a and b and abs(math.log(a[3] / b[3])) >= 0.01:
            return False
        if a and b and c and abs(math.log(a[3] / c[3])) >= 0.015:
            return False
    return True


def control_entries(ctx):
    ents = []
    for t in L.ORDER:
        ser = L.PERP_LADDER[t]
        if not ser:
            continue
        for lid, e in sorted(ctx["lad"].items()):
            if e["series"] != ser:
                continue
            for H in sorted(e["q"]):
                if not (e["st"] - 24 * L.H1 - 1e-6 <= H <= e["st"] - L.H1 + 1e-6):
                    continue
                if not quiet(ctx, t, H):
                    continue
                base = basis_at(ctx, t, lid, e, H - 3 * L.H1)
                if base is None:
                    continue
                r = score_entry(ctx, t, lid, e, H, base)
                if r is None or r["A"] is None or r["B"] is None:
                    continue
                ents.append(dict(t=t, lid=lid, st=e["st"], day=L.day_of(e["close"]), T=None, m=0.0, H=H, hts=(e["st"] - H) / L.H1, r=r))
    return ents


def aggregate(ents, var):
    """-> dict of stats over close days (ladder events = one bet, events of one UTC close day = one day)."""
    ev = defaultdict(list)
    n_taken = 0
    n_bets = 0
    for x in ents:
        r = x["r"][var]
        if r and r[0] is not None:
            ev[(x["lid"], x["day"])].append(r[0])
            n_taken += r[1]
            n_bets += 1
    ev_net = {k: st.fmean(v) for k, v in ev.items()}
    days = defaultdict(list)
    for (lid, day), v in ev_net.items():
        days[day].append(v)
    dv = sorted((d, st.fmean(v)) for d, v in days.items())
    vals = [v for _, v in dv]
    n = len(vals)
    out = dict(entries=len(ents), bets=n_bets, rungs=n_taken, events=len(ev_net), days=n)
    if n:
        out["mean"] = st.fmean(vals)
        out["t"] = out["mean"] / (st.stdev(vals) / math.sqrt(n)) if n >= 3 and st.stdev(vals) > 0 else None
        out["lost"] = sum(1 for v in vals if v < 0)
        out["worst"] = min(vals)
        h = n // 2
        out["h1"] = st.fmean(vals[:h]) if h else None
        out["h2"] = st.fmean(vals[h:]) if vals[h:] else None
        out["pos_events"] = sum(1 for v in ev_net.values() if v > 0)
    return out


def fm(x, d=2):
    return "n/a" if x is None else f"{x:+.{d}f}"


def row(label, a):
    return (f"| {label} | {a['entries']} | {a['bets']} | {a['rungs']} | {a['events']} | {a['days']} | {fm(a.get('mean'))} | {fm(a.get('t'))} | "
            f"{a.get('lost', 'n/a')} | {fm(a.get('worst'), 1)} | {fm(a.get('h1'))} / {fm(a.get('h2'))} |")


HEAD = ("| cell | entries (jump x ladder, model built) | bets (>= 1 rung taken) | rungs taken | ladder events | close days | net c/contract (mean of days) | t of the daily mean | losing days | worst day (c) | first half / second half |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|")


def verdict(a, other):
    if a["days"] < MIN_DAYS:
        return f"too few days ({a['days']} < {MIN_DAYS}): a lead at best"
    if a["mean"] <= 0:
        return f"LOSES {a['mean']:+.2f}c"
    if a["t"] is not None and a["t"] >= T_BAR and a["lost"] >= 1 and other.get("mean", 0) > 0:
        return "LEAD (to confirm on recorded books, not a seat)"
    return f"positive but not told apart from luck (t {fm(a['t'])})"


def main():
    sha = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    print("PART 3  taker test after perp jumps (pre-registered)")
    print(f"prereg file {PREREG.name} sha256 {sha}")
    ctx = load_ctx()
    print(f"outcomes read: {len(ctx['res'])} binary results; ladder events {len(ctx['lad'])}")
    print()
    cells = {}
    print("CELLS: pooled over the six underlyings.  'entries' = independent jumps >= J with a next daily ladder (<= 24 h), a fitted basis at T0, a vol and a quote at H = T + k h")
    print(HEAD)
    jump_counts = {}
    for J in J_LIST:
        for k in K_LIST:
            ents, nj = jump_entries(ctx, J, k)
            jump_counts[(J, k)] = nj
            for var in ("A", "B"):
                a = aggregate(ents, var)
                cells[(J, k, var)] = (a, ents)
                print(row(f"J {J*100:.1f}% k={k}h variant {var}", a))
    cents = control_entries(ctx)
    for var in ("A", "B"):
        a = aggregate(cents, var)
        cells[("C", 0, var)] = (a, cents)
        print(row(f"CONTROL (no jump, 24 h before settle) variant {var}", a))
    print()
    print("independent jumps >= J (all six underlyings with a ladder, before any other filter): " + ", ".join(
        f"J {J*100:.1f}%: {jump_counts[(J, 1)]}" for J in J_LIST))
    print()
    print("VERDICTS (rule in the prereg): cell -> reading, using the variant's own row and the other variant's sign")
    for J in J_LIST:
        for k in K_LIST:
            a, b = cells[(J, k, "A")][0], cells[(J, k, "B")][0]
            if a["days"]:
                print(f"- J {J*100:.1f}% k={k}h: A {verdict(a, b)}; B {verdict(b, a) if b['days'] else 'no bets'}")
            else:
                print(f"- J {J*100:.1f}% k={k}h: no bets")
    print()

    # ---- primary cell, descriptive rows
    for var in ("A", "B"):
        a, ents = cells[(0.015, 1, var)]
        print(f"PRIMARY CELL J 1.5% k=1h variant {var}: descriptive rows (NOT cells; no verdict is taken from them)")
        print(HEAD)
        for t in L.ORDER:
            sub = [x for x in ents if x["t"] == t]
            if sub:
                print(row(L.NAME[t], aggregate(sub, var)))
        print(row("up jumps", aggregate([x for x in ents if x["m"] > 0], var)))
        print(row("down jumps", aggregate([x for x in ents if x["m"] < 0], var)))
        print(row("settles in < 6 h", aggregate([x for x in ents if x["hts"] < 6], var)))
        print(row("settles in >= 6 h", aggregate([x for x in ents if x["hts"] >= 6], var)))
        taken = [(x, x["r"][var]) for x in ents if x["r"][var] and x["r"][var][0] is not None]
        if taken:
            ys = sum(r[3].count("Y") for _, r in taken)
            ns = sum(r[3].count("N") for _, r in taken)
            allnets = [v for _, r in taken for v in r[4]]
            print(f"rungs taken: {ys} YES, {ns} NO; mean claimed edge before fee {st.fmean([r[2] for _, r in taken]):+.2f}c vs realised net {st.fmean(allnets):+.2f}c a rung "
                  f"(rung-weighted, not the headline); share of rungs that paid: {sum(1 for v in allnets if v > 0)}/{len(allnets)}")
        print()
    # ---- first bets in the primary cell, rung by rung, for a hand check
    a, ents = cells[(0.015, 1, "B")]
    print("HAND-CHECK LIST: the bets of the primary cell (variant B): perp, jump time, ladder, hours to settle, rungs taken, net per rung mean (c), per-event close day")
    for x in sorted(ents, key=lambda x: x["T"]):
        r = x["r"]["B"]
        if r and r[0] is not None:
            print(f"  {L.NAME[x['t']]:<13} T {L.utc(x['T'])} {x['m']*100:+.2f}%  {x['lid'].split('K:')[-1]:<22} {x['hts']:.1f} h to settle  rungs {r[1]:>2} (Y {r[3].count('Y')}/N {r[3].count('N')})  claimed {r[2]:+.1f}c  net {r[0]:+.1f}c  day {x['day']}")


if __name__ == "__main__":
    main()
