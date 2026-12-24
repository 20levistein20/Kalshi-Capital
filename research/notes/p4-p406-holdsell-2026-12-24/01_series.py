"""(1) Time series 12-21..now from ledger frames: W-28 0.5 crossing and fitted sd, D-next crossing (and D-25 where listed), last published AAA
print (as known at the frame), RBOB perp ref, P4-06 centre (real bot code, fixed margin 0.75 and 0.93, live book)."""
import csv, datetime, json
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, fills = C.frames_fills()
pr, diff = load_prints()
print("print csv vs settled.json mismatches:", diff)
pub = sorted((pub_ts(d), d) for d in pr)

def last_print(ts):
    best = None
    for t, d in pub:
        if t <= ts:
            best = d
    return best, ((sum(pr[best]) / 2) if best else None)

runs = {m: H.run_gas(frames, fills, lambda ts, m=m: m) for m in (0.75, 0.93)}
rows = []
for i, fr in enumerate(frames):
    if fr["ts"] < START:
        continue
    by = {}
    for mk in fr["markets"]:
        by.setdefault(mk.event, []).append(mk)
    bot = G.GasLadderDrift({})
    ctx = H.Ctx(frames, i, {}, {})
    evs = bot.open_events(ctx, {})
    r = {"ts": fr["ts"], "t": T(fr["ts"])}
    e = evs.get(W28)
    if e:
        cx = G.crossing(e["rows"])
        ft = fit_normal(e["rows"])
        r["w28_x"] = cx["x"] if cx else None
        r["w28_mu"], r["w28_sd"], r["w28_n"] = ft if ft else (None, None, 0)
        r["w28_p334"] = next((v for k, v, m in e["rows"] if abs(k - 3.34) < 1e-6), None)
    dly = sorted((ee["close"], ev) for ev, ee in evs.items() if ee["ser"] == G.DAILY and ee["close"] > fr["ts"])
    if dly:
        dd = evs[dly[0][1]]
        cx = G.crossing(dd["rows"])
        r["d_ev"] = dly[0][1][-5:]
        r["d_x"] = cx["x"] if cx else None
        r["d_day"] = dd["day"]
    d25 = evs.get(D25)
    if d25:
        cx = G.crossing(d25["rows"])
        r["d25_x"] = cx["x"] if cx else None
    lp, lm = last_print(fr["ts"])
    r["print_date"], r["print_mid"] = (lp.isoformat() if lp else None), lm
    r["rbob_ref"] = fr["rbob"].get("ref")
    for m in (0.75, 0.93):
        rr = runs[m][i]
        L = rr["last"].get("SW-26DEC28")
        r[f"gate_{m}"] = rr["gate"]
        r[f"mu_{m}"] = L[0] if L else None
        r[f"need_{m}"] = L[3] if L else None
        r[f"marg_{m}"] = rr["margin_used"]
    rows.append(r)
json.dump(rows, open(HERE / "01_series.json", "w"), indent=1)
with open(HERE / "01_series.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]) + [k for k in rows[-1] if k not in rows[0]], extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)

f4 = lambda v: "   -   " if v is None else f"{v:.4f}"
fc = lambda v: "   -  " if v is None else f"{100*v:+.2f}"
print(f"\n{len(rows)} frames 12-21 00:00Z..{rows[-1]['t']}Z (W-28 first listed 12-21 15:37Z). x = probit-linear 0.5 crossing exactly as the bot; sd = OLS probit fit over two-sided rungs in [0.03,0.97] (c).")
print("last print = newest AAA print on the ledger at the frame (assumed posted ~14:17Z of its date); mu = bot centre for W-28 (None while the gate is no_anchor); shift = mu - W28 x (c)")
print("frame        W28_x   sd_c n P(>3.34) | D-next  Dx      D25x   | print(date) mid    | RBOB    | mu@.75  shift  gate        | mu@.93  shift  gate")
for r in rows:
    if "w28_x" not in r:
        continue
        continue
    s75 = (r["mu_0.75"] - r["w28_x"]) if r["mu_0.75"] is not None and r["w28_x"] else None
    s93 = (r["mu_0.93"] - r["w28_x"]) if r["mu_0.93"] is not None and r["w28_x"] else None
    sdc = "  -  " if r.get("w28_sd") is None else f"{100*r['w28_sd']:.2f}"
    print(f"{r['t']}  {f4(r.get('w28_x'))}  {sdc:>5} {r.get('w28_n', 0)} {('%.3f' % r['w28_p334']) if r.get('w28_p334') is not None else '  -  '}   | {r.get('d_ev','-----')} {f4(r.get('d_x'))} {f4(r.get('d25_x'))} | "
          f"{r['print_date']} {f4(r['print_mid'])} | {f4(r['rbob_ref'])} | {f4(r['mu_0.75'])} {fc(s75)} {r['gate_0.75']:11s} | {f4(r['mu_0.93'])} {fc(s93)} {r['gate_0.93']}")

# daily checkpoints (last frame of each UTC day with W-28 listed and, separately, last anchored frame)
print("\n--- per UTC day: first anchored frame and last frame (centre, ladder, anchor in c above/below 3.3000) ---")
byday = {}
for r in rows:
    byday.setdefault(r["t"][:5], []).append(r)
for d, rs in byday.items():
    anc = [r for r in rs if r.get("mu_0.75") is not None and r.get("w28_x")]
    for tag, r in (("first anchored", anc[0] if anc else None), ("last anchored", anc[-1] if anc else None), ("last frame", rs[-1])):
        if r is None or not r.get("w28_x"):
            continue
        print(f"{d} {tag:14s} {r['t'][6:]}  W28 x {f4(r['w28_x'])}  D-next {f4(r.get('d_x'))}  mu.75 {f4(r['mu_0.75'])}  mu.93 {f4(r['mu_0.93'])}  RBOB {f4(r['rbob_ref'])}")

# the changes asked for
def pick(prefix_t):
    return next(r for r in rows if r["t"] >= prefix_t and r.get("mu_0.75") is not None and r.get("w28_x"))
a = pick("12-21 15:37"); b = [r for r in rows if r.get("mu_0.75") is not None and r.get("w28_x")][-1]
print(f"\nfirst anchored W-28 frame {a['t']}Z -> last anchored frame {b['t']}Z:")
for k, lab in (("w28_x", "W-28 crossing"), ("d_x", "D-next crossing (different day each time)"), ("mu_0.75", "centre @0.75"), ("mu_0.93", "centre @0.93")):
    print(f"  {lab:42s} {a[k]:.4f} -> {b[k]:.4f}   {100*(b[k]-a[k]):+.2f}c")
print(f"  RBOB ref {a['rbob_ref']:.4f} -> {b['rbob_ref']:.4f}  {100*(b['rbob_ref']-a['rbob_ref']):+.2f}c (last live bar before the 18:45Z closure: see 02)")
