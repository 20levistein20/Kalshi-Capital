#!/usr/bin/env python3
"""PASSTHROUGH-435 tests that tell a shoulder premium from a width artefact. Same samples, guard and rules as
passthrough-435-study.py (imported). Read-only.

  python3 -I research/notes/code/passthrough-435-tests.py --sample recorded|looked|holdout [--window 0.5-1.5]

1. EXACT LOSER TEST for the primary cell and its parts: under H0 'EV = 0 at the ask' each rung loses with q_i = (1 - ask_i) - fee_i
   (per contract, in dollars); an EVENT loses if any of its rungs loses (q_e = 1 - prod(1 - q_i)); P = P(losing events <= observed)
   by Poisson-binomial, one-sided. Close days are not independent of each other either (one AAA move), so this is an upper bound
   on the evidence, before the number of cells tried.
2. LADDER WIDTH: per event at the entry frame, the ladder's centre (the 0.5 crossing of the YES mids, linear in strike) and its sd
   ((x at 0.8413 - x at 0.1587) / 2); z = (print - centre) / sd. sd(z) < 1 = the ladder is wider than the print distribution
   (pays on BOTH wings); a premium only on the NO-above wing with sd(z) near 1 would be a lottery-ticket (one-sided) premium.
"""
import argparse, importlib.util, math, pathlib, statistics, sys, time, collections
ROOT = pathlib.Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("st435", ROOT / "research/notes/code/passthrough-435-study.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
C, panel, D, DAY = S.C, S.panel, S.D, S.DAY


def pb_cdf(qs, k):
    """P(X <= k) for independent Bernoulli(q_i)."""
    dp = [1.0] + [0.0] * k
    for q in qs:
        for j in range(k, -1, -1):
            dp[j] = dp[j] * (1 - q) + (dp[j - 1] * q if j else 0.0)
    return sum(dp)


def cell_rows(wing, side, lo, hi):
    ev = []
    for (s, e), rec in wing.items():
        rs = [r for r in rec["rows"] if r["side"] == side and lo <= r["mid"] < hi]
        if rs:
            q = [max(0.0, (1 - r["px"]) - r["fee"] / 100.0) for r in rs]
            ev.append({"s": s, "e": e, "close": rec["close"], "day": DAY(rec["close"]), "q_e": 1 - math.prod(1 - x for x in q),
                       "lost": any(r["fav_won"] < 0.5 for r in rs), "n": len(rs), "net": statistics.fmean(r["net"] for r in rs),
                       "sizes": [r["size"] for r in rs]})
    return ev


def exact_line(label, ev):
    if not ev:
        return f"| {label} | 0 | | | | |"
    L = sum(e["lost"] for e in ev)
    mu = sum(e["q_e"] for e in ev)
    p = pb_cdf([e["q_e"] for e in ev], L)
    days = len({e["day"] for e in ev})
    lostd = sorted({e["day"] for e in ev if e["lost"]})
    return f"| {label} | {days} | {len(ev)} | {L} | {mu:.2f} | {p:.4f} | {', '.join(lostd) or '-'} |"


def ladder_z(rows_by_event, prints):
    """rows: [(strike, mid)] -> z"""
    out = []
    for (s, e), rec in rows_by_event.items():
        pr = prints.get(e)
        if not pr or pr.get("v") is None:
            continue
        pts = sorted((r["k"], (r["yb"] + r["ya"]) / 2) for r in rec["rows"])
        if len(pts) < 4:
            continue

        def cross(level):
            for (k0, m0), (k1, m1) in zip(pts, pts[1:]):
                if (m0 - level) * (m1 - level) <= 0 and m0 != m1:
                    return k0 + (level - m0) * (k1 - k0) / (m1 - m0)
            return None
        c, lo, hi = cross(0.5), cross(0.8413), cross(0.1587)
        if c is None or lo is None or hi is None or hi <= lo:
            continue
        sd = (hi - lo) / 2
        out.append({"s": s, "e": e, "close": rec["close"], "z": (pr["v"] - c) / sd, "sd": sd, "c": c, "err": pr["v"] - c})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--window", default="0.5-1.5")
    ap.add_argument("--series", default="KXDIESELD,KXAAAGASD")
    a = ap.parse_args()
    if a.sample == "holdout":
        idea = ROOT / "research/ideas/PASSTHROUGH-435.md"
        if not idea.exists() or "PRE-REGISTERED BEFORE THE HOLD-OUT WAS RUN" not in idea.read_text(encoding="utf-8"):
            raise SystemExit("REFUSED: the hold-out is run only after PASSTHROUGH-435.md carries its pre-registration")
    series = a.series.split(",")
    w = tuple(float(x) for x in a.window.split("-"))
    results = C.binary(panel.outcomes(D))
    frames, keep = S.sample_events(a.sample)
    got = C.collect(frames, results, series, {"w": w})["w"]
    got = {k: v for k, v in got.items() if keep(v["close"])}
    days = sorted({DAY(v["close"]) for v in got.values()})
    print(f"sample {a.sample} window {a.window} h; events {len(got)}; close days {len(days)}; FIRST CLOSE DAY USED {days[0] if days else '-'}, last {days[-1] if days else '-'}")
    wing = S.rungs_of(got, lambda c: True)
    print("\n## 1. exact loser test, H0: EV = 0 at the ask (one-sided P that losing EVENTS <= observed)")
    print("| cell | close days | events | losing events | expected at break-even | P(<= observed) | losing close days |\n|---|---|---|---|---|---|---|")
    for lab, sset in (("pool", series),) + tuple((s, [s]) for s in series):
        for name, (side, lo, hi) in {"NO 0-10": ("no", 0, 10), "NO 0-5": ("no", 0, 5), "NO 5-10": ("no", 5, 10),
                                      "YES 90-100": ("yes", 90, 100.0001), "YES 95-100": ("yes", 95, 100.0001), "YES 90-95": ("yes", 90, 95)}.items():
            ev = [e for e in cell_rows(wing, side, lo, hi) if e["s"] in sset]
            print(exact_line(f"{lab} {name}", ev))
    print("\n## 2. ladder width at the entry frame: z = (print - ladder centre) / ladder sd (all two-sided rungs, not only the wings)")
    for (s_, e_), rec in got.items():
        for r in rec["rows"]:
            r["k"] = float(r["id"].split("-")[-1].lstrip("T"))
    prints = panel.prints(D)
    zs = ladder_z(got, prints)
    print(f"events with a centre, an sd and a print: {len(zs)} of {len(got)}")
    print("| group | events | mean z | sd z | share abs z > 1 | share abs z > 2 | median ladder sd (c) | mean centre error (c) | rms centre error (c) |\n|---|---|---|---|---|---|---|---|---|")
    def row(lab, zz):
        if len(zz) < 2:
            print(f"| {lab} | {len(zz)} |"); return
        z = [x["z"] for x in zz]
        print(f"| {lab} | {len(zz)} | {statistics.fmean(z):+.2f} | {statistics.stdev(z):.2f} | {sum(abs(x) > 1 for x in z) / len(z):.2f} | {sum(abs(x) > 2 for x in z) / len(z):.2f} | "
              f"{100 * statistics.median(x['sd'] for x in zz):.2f} | {100 * statistics.fmean(x['err'] for x in zz):+.2f} | {100 * math.sqrt(statistics.fmean(x['err'] ** 2 for x in zz)):.2f} |")
    row("pool", zs)
    for s_ in series:
        row(s_, [x for x in zs if x["s"] == s_])
    months = sorted({time.strftime("%Y-%m", time.gmtime(x["close"])) for x in zs})
    for m_ in months:
        row(f"pool {m_}", [x for x in zs if time.strftime("%Y-%m", time.gmtime(x["close"])) == m_])
        for s_ in series:
            row(f"{s_} {m_}", [x for x in zs if x["s"] == s_ and time.strftime("%Y-%m", time.gmtime(x["close"])) == m_])
