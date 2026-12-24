"""RATIOMR-605 step 4: focus pairs. Walk-forward episodes with RW-null (B draws), window sensitivity, halves, trade list, day-cluster bootstrap CI,
and the episode-rate arithmetic (days needed for 10 / 30 independent episodes).  Run: B=500 python3 -I research/notes/ratiomr_605_focus.py"""
import os, importlib.util, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("scr", os.path.join(ROOT, "research/notes/ratiomr_605_screen.py"))
scr = importlib.util.module_from_spec(spec); spec.loader.exec_module(scr)
P = lambda s: "KX" + s
FOC = [("KXPALLADIUMPERP", "KXPLATINUMPERP"), ("KXPLATINUMPERP", "KXGOLDPERP"), ("KXBRENTFUTURE", "KXWTIFUTURE"),
       ("KXDIESELFUTURE", "KXRBOBFUTURE"), ("KXALUMINUMPERP", "KXPLATINUMPERP"), ("KXALUMINUMPERP", "KXCOPPERPERP")]
f = lambda s: dt.datetime.fromtimestamp(int(s), dt.UTC).strftime("%m-%d %H")
rng = np.random.default_rng(1605)
for a, b in FOC:
    nm = f"{scr.S[a]}/{scr.S[b]}"
    ts, x = scr.joint(a, b)
    days = (ts[-1] - ts[0]) / 86400
    print("=" * 100); print(f"{nm}: rows {len(x)}, span {days:.1f} d, {f(ts[0])} -> {f(ts[-1])}, cost {scr.FEE + scr.SP[a] + scr.SP[b]:.1f}, hurdle {1.5 * (scr.FEE + scr.SP[a] + scr.SP[b]):.1f}")
    for Wn in (120, 240, 480):
        scr.W = Wn
        for z in (1.5, 2.0):
            r = scr.run(a, b, Zs=(z,), do_null=(Wn == 240))["res"][z]
            extra = ""
            if Wn == 240:
                extra = f" | RW null: mean count {r['null_count']:.1f}, mean net {r['null_net']:.1f}, p(net>=obs) {r['p']:.3f}"
            print(f"  W={Wn:3d} z_in={z}: n={r['n']:2d} gross {r['gross']:7.1f} net {r['net']:7.1f} wins {r['wins']}{extra}")
    scr.W = 240
    r = scr.run(a, b, Zs=(2.0,), do_null=False)["res"][2.0]
    if nm in ("PALLADIUM/PLATINUM", "ALUMINUM/PLATINUM"):
        for e, x_, g, n_, why, h in r["trades"]:
            print(f"    trade in {f(ts[e])} out {f(ts[x_])} held {h:4.0f}h gross {g:7.1f} net {n_:7.1f} {why}")
        tr = r["trades"]
        if len(tr) >= 3:
            netv = np.array([t[3] for t in tr]); bs = [rng.choice(netv, len(netv)).mean() for _ in range(5000)]
            print(f"    bootstrap 95% CI of mean net over trades: [{np.percentile(bs, 2.5):.0f}, {np.percentile(bs, 97.5):.0f}], sd per trade {netv.std(ddof=1):.0f}")
    # episode rate and days needed
    tr = scr.walk(ts, x, 1.5, scr.FEE + scr.SP[a] + scr.SP[b])
    rate = len(tr) / days
    print(f"  episode rate at z_in 1.5: {len(tr)} in {days:.1f} d = {rate:.2f}/d ; days for 10 episodes: {10 / rate if rate else float('inf'):.0f}")
