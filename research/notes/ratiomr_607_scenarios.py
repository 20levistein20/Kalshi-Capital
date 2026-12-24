"""RATIOMR-607 step 2: required gross per trade under (a) all-taker, (b) maker entry + taker exit, (c) maker both ways, and the
observed causal walk-forward gross of every perp pair against each hurdle (55 pairs x z_in grid, pre-declared below, nothing else run).
Reuses RATIOMR-605's `walk` (gap-aware, causal trailing-240h z, one-hour fill lag, exit |z|<=0.4, 48 h stop, flat before gaps) unchanged.
Per $1 of one leg (the ratio trade is $1 per leg), bps of ratio:
  taker       = 4*12 + sA + sB                (sA,sB = median open-book full spreads; each fill crosses half a spread)
  maker_in    = 2*(m+12) + (sA+sB)/2          (entry posts and earns no spread credit; exit crosses half a spread per leg)
  maker_both  = 4*m                           (no spread crossed, no credit taken)
  m = 2.0 (config/fund.json maker_bps) and 5.0 (Kalshi fee schedule per ops/requests/HoR-perp-maker-fee-5bps.md).
Hurdle = 1.5 x cost. Independent episodes = clusters of entries: a new cluster starts when an entry is >24 h after the previous entry.
Pre-declared grid: Z_IN in {1.0, 1.5, 2.0, 2.5}. Run from repo root:  python3 -I research/notes/ratiomr_607_scenarios.py"""
import os, sys, itertools, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ratiomr_605_screen as R

ZS = (1.0, 1.5, 2.0, 2.5)
MS = (2.0, 5.0)

MF = json.load(open(os.path.join(HERE, "ratiomr_607_makerfill_legs.json")))   # written by ratiomr_607_makerfill.py (tape proxy, ~1 day)

def costs(a, b):
    sa, sb = R.SP[a], R.SP[b]
    d = {"taker": 4 * 12.0 + sa + sb}
    # realistic maker-with-chase round trip = 2 entries + 2 exits, each leg-fill costed vs mid at post incl. non-fill chase (tape proxy)
    for name, key in (("mk_real_opt", "P1_H30_m2"), ("mk_real_cons", "P2_H30_m5")):
        d[name] = 2 * (MF[key][a][1] + MF[key][b][1])
    for m in MS:
        d["maker_in_m%g" % m] = 2 * (m + 12.0) + (sa + sb) / 2
        d["maker_both_m%g" % m] = 4 * m
    return d

def clusters(ts, trades):
    es = sorted(ts[t[0]] for t in trades)
    k, last = 0, None
    for e in es:
        if last is None or e - last > 24 * 3600:
            k += 1
        last = e
    return k

def pair_rows():
    out = []
    for a, b in itertools.combinations(R.T, 2):
        ts, x = R.joint(a, b)
        c = costs(a, b)
        for z in ZS:
            tr = R.walk(ts, x, z, c["taker"])
            g = np.array([t[2] for t in tr]) if tr else np.array([])
            out.append(dict(pair=f"{R.S[a]}/{R.S[b]}", z=z, n=len(tr), k=clusters(ts, tr) if tr else 0,
                            gross=float(g.mean()) if len(g) else float("nan"), sd=float(g.std(ddof=1)) if len(g) > 1 else float("nan"),
                            cost=c, trades=tr, ts=ts))
    return out

if __name__ == "__main__":
    print("RATIOMR-607 scenarios; candles to", int(max(max(R.CL[t]) for t in R.T)), "; spreads(bps):", {R.S[t]: round(R.SP[t], 2) for t in R.T})
    print("\n== A. the wall per $1 of one leg, named pairs (bps) ==")
    print("%-14s %7s | %7s %7s | %7s %7s | hurdles(1.5x): taker, maker_in m2/m5, maker_both m2/m5 | realistic maker-with-chase cost (tape proxy): cons / opt, hurdles" % ("pair", "taker", "mkIn m2", "mkIn m5", "mkBoth2", "mkBoth5"))
    named = [("KXGOLDPERP", "KXSILVERPERP"), ("KXCOPPERPERP", "KXGOLDPERP"), ("KXALUMINUMPERP", "KXCOPPERPERP"), ("KXPLATINUMPERP", "KXPALLADIUMPERP"),
             ("KXBRENTFUTURE", "KXWTIFUTURE")]
    for a, b in named:
        c = costs(a, b)
        print("%-14s %7.1f | %7.1f %7.1f | %7.1f %7.1f | %.1f, %.1f/%.1f, %.1f/%.1f" % (f"{R.S[a]}/{R.S[b]}", c["taker"], c["maker_in_m2"], c["maker_in_m5"],
              c["maker_both_m2"], c["maker_both_m5"], 1.5 * c["taker"], 1.5 * c["maker_in_m2"], 1.5 * c["maker_in_m5"], 1.5 * c["maker_both_m2"], 1.5 * c["maker_both_m5"]) + " | %.1f / %.1f  -> %.1f / %.1f" % (c["mk_real_cons"], c["mk_real_opt"], 1.5 * c["mk_real_cons"], 1.5 * c["mk_real_opt"]))
    rows = pair_rows()
    print("\n== B. observed causal walk-forward gross, named pairs (bps of ratio; n trades / k independent clusters) ==")
    for r in rows:
        if r["pair"] in {f"{R.S[a]}/{R.S[b]}" for a, b in named} or r["pair"] in ("PALLADIUM/PLATINUM", "COPERP/ALUMINUM", "SILVER/GOLD") :
            pass
    nm = {f"{R.S[a]}/{R.S[b]}" for a, b in named} | {f"{R.S[b]}/{R.S[a]}" for a, b in named}
    for r in rows:
        if r["pair"] in nm:
            print("%-18s z %.1f  n %2d  k %2d  gross %7.1f  sd %6.1f | hurdle taker %.1f  mkIn(m5) %.1f  mkBoth(m5) %.1f  mkBoth(m2) %.1f" % (
                r["pair"], r["z"], r["n"], r["k"], r["gross"], r["sd"], 1.5 * r["cost"]["taker"], 1.5 * r["cost"]["maker_in_m5"],
                1.5 * r["cost"]["maker_both_m5"], 1.5 * r["cost"]["maker_both_m2"]))
    print("\n== C. the gate: pairs x z with k >= 10 independent clusters AND mean gross >= 1.5x wall, by scenario ==")
    for sc in ["taker", "mk_real_cons", "mk_real_opt", "maker_in_m2", "maker_in_m5", "maker_both_m2", "maker_both_m5"]:
        ok = [r for r in rows if r["k"] >= 10 and r["gross"] >= 1.5 * r["cost"][sc]]
        ok_n = [r for r in rows if r["n"] >= 10 and r["gross"] >= 1.5 * r["cost"][sc]]
        ok_k5 = [r for r in rows if r["k"] >= 5 and r["gross"] >= 1.5 * r["cost"][sc]]
        print("%-14s k>=10: %2d cells %s | trades>=10 (not clustered): %2d %s | k>=5: %d" % (sc, len(ok), [(r["pair"], r["z"], r["k"], round(r["gross"], 1)) for r in ok],
              len(ok_n), [(r["pair"], r["z"], r["n"], r["k"], round(r["gross"], 1)) for r in ok_n][:8], len(ok_k5)))
    print("\nmax clusters over all 55 pairs by z:", {z: max(r["k"] for r in rows if r["z"] == z) for z in ZS}, "; max trades:", {z: max(r["n"] for r in rows if r["z"] == z) for z in ZS})
    print("cells with k>=10:", [(r["pair"], r["z"], r["n"], r["k"], round(r["gross"], 1), "hurdle_taker %.0f" % (1.5 * r["cost"]["taker"])) for r in rows if r["k"] >= 10])
    best = sorted([r for r in rows if r["k"] >= 6], key=lambda r: -r["gross"] / r["cost"]["maker_both_m5"])[:10]
    print("\ntop 10 cells with k>=6 by gross / maker_both(m5) cost:")
    for r in best:
        print("  %-18s z %.1f n %2d k %2d gross %7.1f sd %6.1f  cost tk %.1f mk_in5 %.1f mk_both5 %.1f" % (r["pair"], r["z"], r["n"], r["k"], r["gross"], r["sd"], r["cost"]["taker"], r["cost"]["maker_in_m5"], r["cost"]["maker_both_m5"]))
    json.dump([{k: v for k, v in r.items() if k not in ("trades", "ts")} for r in rows], open(os.path.join(HERE, "ratiomr_607_scenarios_cells.json"), "w"), indent=0)
