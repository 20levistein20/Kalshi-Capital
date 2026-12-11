"""Sign of P3-06's model error in its OWN window (read-only). PM P3 Ilse Varga, 2026-12-11 bell A.

LESSONS 12-11 (P1-06/P2-06/P4-08): "before you use a model as a veto or a gate, measure the sign of its error against
the settlement source, not just its size. A biased model passes every leg on the far side of its bias; a 'block when
the model is higher' veto never blocks it." P3-06 (p3_tail_maker) uses its spot/vol lognormal in TWO ways on BTC/ETH:
  (g) a GATE: trade only if |bucket centre - spot| >= 1 model sd  -> a too-narrow sigma calls near buckets "far";
  (v) a VETO: fair = max(0.75*y, model P(YES)); the bid is skipped when edge < 0.4c, i.e. model P >~ y
      -> a too-thin model never prices a tail above the ask, so this veto can only fire if the model is fat.
Both bite only if the model is unbiased or fat-tailed on the side we sell. This script measures that sign.

Method (no look-ahead in selection; outcomes only score):
- Every engine snapshot; P3-06's OWN candidates() with seated PARAMS, run twice: models = {} (ladder-tail check only)
  and models = proxy. One row per market at the FIRST snapshot it is a ladder-tail candidate (the bot enters once).
- Proxy model (failopen_p3.py T1): spot = the same close's KXBTCD/KXETHD threshold ladder 50% crossing (the bot uses
  Coinbase spot; no spot history is in the snapshots), sigma = max(20%, DVOL in data/cache/ext.json now).
  CAVEAT: DVOL is today's value for all snapshots (a vol LEVEL, not an outcome; it is printed). The bot also takes
  max(..., realised vol), so its sigma is >= this proxy's.
- Outcome: the sibling-inferred settlement interval (dvol_width_study.settlement_intervals); unknown -> dropped.
- Unit: underlying-close (all buckets of one close are one draw; BTC and ETH of one hour ~ one draw).
Prints: per row group (admitted by the model / vetoed by it; upper vs lower tail) the realised YES count against
the model's own sum of P(YES) and the market's sum of YES mids; and per close the realised z = ln(S/spot)/(sig*sqrt(tau))
at the first in-window snapshot. Sign: YES count > model sum (or sd(z) > 1) = the model is THIN on the tails P3-06 sells.
Usage: python3 pods/P3/research/model_sign_p306.py
"""
import collections, glob, gzip, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dvol_width_study import ROOT, hour_key, strike_of, settlement_intervals, outcome  # noqa: E402
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import contextlib, io  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):   # failopen_p3 runs its own audit on import; silence it
    sys.argv = sys.argv[:1] + ["0.01"]
    from failopen_p3 import T, Ctx, proxy_spot, DVOL  # noqa: E402
from engine.model import Market  # noqa: E402
from engine.sdk import prob_above, strike_prob  # noqa: E402
from strategies.p3_ranges.p3_tail_maker import centre, YEAR_S  # noqa: E402


def main():
    settled = json.load(open(os.path.join("data", "meta", "settled.json")))
    strikes, rows, zrows = {}, {}, {}
    for f in sorted(glob.glob(os.path.join("data", "snaps", "*", "*.json.gz"))):
        s = json.load(gzip.open(f))
        if not s.get("ok"):
            continue
        ts = float(s["ts"])
        raw = [d for d in s["markets"] if (d.get("series") or "") in ("KXBTC", "KXBTCD", "KXETH", "KXETHD")]
        for d in raw:
            st = strike_of(d["id"], d.get("strike") or {})
            if st:
                strikes[d["id"]] = st
        ms = [Market(d) for d in raw if d.get("status", "active") == "active"]
        ctx = Ctx(ts, ms)
        base = [r for r in T.candidates(ctx, {}, {}, set()) if r[2].get("und") in ("BTC", "ETH")]
        for edge, mid, m, px, fair, y in base:
            if mid in rows:
                continue
            und, close = m["und"], m["close"]
            sp = proxy_spot(ms, und, close)
            if not sp:
                continue
            sig = max(T.p.vol_floor, DVOL[und])
            ok = {r[1] for r in T.candidates(ctx, {und: (sp, sig)}, {}, set())}
            t_y = (close - ts) / YEAR_S
            sd = sp * sig * math.sqrt(t_y)
            pm = strike_prob(m, lambda k: prob_above(sp, k, t_y, sig))
            c = centre(m)
            why = "admitted" if mid in ok else ("gate <1sd" if abs(c - sp) < T.p.min_sd * sd else "veto P>=y")
            rows[mid] = dict(und=und, hk=hour_key(m["event"])[1], ts=ts, tau_h=(close - ts) / 3600, ya=m["ya"],
                             yb=m["yb"], pm=pm or 0.0, dsd=(c - sp) / sd, why=why, side="up" if c > sp else "down")
            zk = (und, hour_key(m["event"])[1])
            if zk not in zrows:
                zrows[zk] = (sp, sig, t_y, ts)
    iv, _ = settlement_intervals(settled, strikes)
    print(f"\n=== P3-06 model sign audit: DVOL proxy now BTC {DVOL['BTC']:.2f} ETH {DVOL['ETH']:.2f} (sigma floor 0.20)")
    known = []
    for mid, r in rows.items():
        k = (r["und"], r["hk"])
        if k in iv and iv[k][3] and mid in strikes:
            o = outcome(strikes[mid], iv[k])
            if o is not None:
                r["o"] = o
                known.append((mid, r))
    print(f"first-candidate rows {len(rows)} (markets), outcome known {len(known)}, "
          f"closes {len({(r['und'], r['hk']) for _, r in known})}")

    def grp(label, sel):
        g = [r for _, r in known if sel(r)]
        if not g:
            print(f"  {label:<26} n 0")
            return
        cl = collections.defaultdict(list)
        for r in g:
            cl[(r["und"], r["hk"])].append(r["o"] - r["pm"])
        won, spm = sum(r["o"] for r in g), sum(r["pm"] for r in g)
        smid = sum((r["ya"] + r["yb"]) / 2 for r in g)
        per = [sum(v) for v in cl.values()]
        se = statistics.stdev(per) * math.sqrt(len(per)) if len(per) > 1 else float("nan")
        print(f"  {label:<26} n {len(g):>3} closes {len(cl):>2} | YES won {won:>2} | model sum P {spm:5.2f} "
              f"| market sum mid {smid:5.2f} | won - model {won - spm:+.2f} (close-clustered se {se:.2f})"
              f" | median |d| {statistics.median(abs(r['dsd']) for r in g):.2f} sd")

    print("\n-- groups (YES won > model sum P => model THIN on these tails => its veto cannot fire there)")
    grp("all ladder-tail cands", lambda r: True)
    grp("admitted by model", lambda r: r["why"] == "admitted")
    grp("blocked: gate <1sd", lambda r: r["why"] == "gate <1sd")
    grp("blocked: veto P>=y", lambda r: r["why"] == "veto P>=y")
    grp("upper tail (c > spot)", lambda r: r["side"] == "up")
    grp("lower tail (c < spot)", lambda r: r["side"] == "down")
    grp("admitted, upper", lambda r: r["why"] == "admitted" and r["side"] == "up")
    grp("admitted, lower", lambda r: r["why"] == "admitted" and r["side"] == "down")
    grp("tau >= 4h (bot window)", lambda r: r["tau_h"] >= 4)

    print("\n-- per close: realised z at the first in-window snapshot, z = ln(S/spot) / (sigma sqrt(tau))")
    zs = []
    for k in sorted(zrows):
        sp, sig, t_y, ts = zrows[k]
        if k not in iv or not iv[k][3]:
            continue
        lo, hi = iv[k][0], iv[k][1]
        if not (math.isfinite(lo) and math.isfinite(hi)) or math.log(hi / lo) > 0.5 * sig * math.sqrt(t_y):
            continue
        z = math.log((lo + hi) / 2 / sp) / (sig * math.sqrt(t_y))
        zs.append(z)
        print(f"  {k[0]} {k[1]}  tau {t_y * YEAR_S / 3600:5.1f} h  spot~{sp:,.0f}  S in [{lo:,.0f}, {hi:,.0f}]  z {z:+.2f}")
    if len(zs) >= 2:
        print(f"  closes {len(zs)}: mean z {statistics.fmean(zs):+.2f}  rms z {math.sqrt(statistics.fmean(z * z for z in zs)):.2f}"
              f" (1.00 = calibrated; > 1 = model thin; < 1 = model fat)")
    print("\n-- every YES winner among candidates (the tails that paid)")
    for mid, r in sorted(known, key=lambda x: x[1]["ts"]):
        if r["o"]:
            print(f"  {mid[2:]}  {r['why']:<10} {r['side']:<4} ya {r['ya']:.2f} model {r['pm']:.3f} d {r['dsd']:+.2f}sd tau {r['tau_h']:.1f}h")


if __name__ == "__main__":
    main()
