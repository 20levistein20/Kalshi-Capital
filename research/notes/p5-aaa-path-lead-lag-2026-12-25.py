"""P5 AAA path book vs terminal ladder: lead-lag test, 2026-12-25. Read-only on data/ and strategies/.
Run from the repo root:
  python3 research/notes/p5-aaa-path-lead-lag-2026-12-25.py > research/notes/p5-aaa-path-lead-lag-2026-12-25.out.txt

Definitions (all causal: the signal at frame t uses frame t only; t+h values are the outcome):
  path mid   = (yb+ya)/2 of a path rung (KXAAAGASMAXM/MINM, KXAAAGASMAX/MIN, KXDIESELMAXY/MINY), both sides quoted, spread <= 0.08
  ladder-implied P at the same level K (spec A) = probit-linear interpolation (the bot's own curve()/z_of()) of the MID of the
      terminal-ladder rungs closing on the window end (the bot's terminal(): two-sided, spread <= 0.03, mid in [.01,.99]; diesel
      MON+YE merged), LEAVE-ONE-OUT (a ladder rung sitting exactly at K is dropped), only if K lies inside the anchors and the two
      bracketing anchors are <= 4.5% of K apart (the bot's anchor_gap rule).
      'hi' path: P(term > K); 'lo' path: P(term < K) = 1 - P(term > K).
  spec B = the ladder rung at exactly K (no interpolation), where it exists.
  gap = path mid - ladder-implied P.
  outcomes: dL = ladder-implied(t+h) - ladder-implied(t) at the same K ; dP = path mid(t+h) - path mid(t); h = 1,2,4,8 frames;
      kept only if the elapsed time is <= 1.5*h*median frame spacing.
  path leads  <=> ladder moves toward the path: slope of dL on gap > 0.   ladder leads <=> path moves toward ladder: slope of dP on gap < 0.
"""
import sys, glob, gzip, json, math, collections, datetime
import numpy as np
from scipy import stats

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.model import wrap, Obj
from engine.sdk import norm_cdf
from strategies.p5_path.p5_aaa_path import AAAPathParity as A

a = object.__new__(A)
a.p = Obj(A.PARAMS)
END = A.tday("K:X-26DEC31-1")
HS = (1, 2, 4, 8)
MAXSPR = 0.08
SEG = 0.045
utc = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%M")
P = print


class C:
    pass


# ---------------------------------------------------------------- load frames
frames = []
for f in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(f))
    if d.get("ok") is False:
        continue
    frames.append(d)
ts = np.array([d["ts"] for d in frames])
MED = float(np.median(np.diff(ts)))
P("frames", len(frames), "span", utc(ts[0]), "to", utc(ts[-1]), "UTC; median spacing %.0fs (%.1f min), max %.0fs" % (MED, MED / 60, np.diff(ts).max()))

# ---------------------------------------------------------------- per-frame rows
rows = {}      # (market id, frame idx) -> dict
for t, d in enumerate(frames):
    c = C()
    c.markets = [wrap(m) for m in d["markets"]]
    lad = {und: a.terminal(c, tser, END)[0] for und, (tser, _) in A.UND.items()}   # [(K, yb, ya)]
    for m in c.markets:
        if m.series not in A.MAP:
            continue
        und, kind = A.MAP[m.series]
        st = m.get("strike") or {}
        K = st.get("floor") if kind == "hi" else st.get("cap")
        if K is None or A.tday(m.id) != END or m.yb is None or m.ya is None or m.ya - m.yb > MAXSPR:
            continue
        pm = 0.5 * (m.yb + m.ya)
        rungs = lad[und]
        loo = [(k, b, y) for k, b, y in rungs if abs(k - K) > 1e-9]
        exact = [(k, b, y) for k, b, y in rungs if abs(k - K) <= 1e-9]
        impl = hw_l = None
        if len(loo) >= 3:
            pts = A.curve([(k, 0.5 * (b + y), 0.5 * (b + y)) for k, b, y in loo], "b")
            if len(pts) >= 3 and pts[0][0] <= K <= pts[-1][0]:
                i = 1
                while i < len(pts) - 1 and K > pts[i][0]:
                    i += 1
                k0, k1 = pts[i - 1][0], pts[i][0]
                if k1 - k0 <= SEG * K:
                    pgt = 1.0 - norm_cdf(A.z_of(pts, K))              # P(term > K)
                    impl = pgt if kind == "hi" else 1.0 - pgt
                    hs = {k: 0.5 * (y - b) for k, b, y in loo}
                    hw_l = 0.5 * (hs.get(k0, 0.01) + hs.get(k1, 0.01))   # half spread of the two bracketing ladder rungs
        ex = None
        if exact:
            k, b, y = exact[0]
            pgt = 0.5 * (b + y)
            ex = pgt if kind == "hi" else 1.0 - pgt
        if impl is None and ex is None:
            continue
        rows[(m.id, t)] = {"id": m.id, "ev": m.event, "und": und, "kind": kind, "K": K, "t": t, "path": pm,
                           "yb": m.yb, "ya": m.ya, "hw_p": 0.5 * (m.ya - m.yb), "impl": impl, "exact": ex, "hw_l": hw_l,
                           "hw_x": (0.5 * (exact[0][2] - exact[0][1]) if exact else None)}

P("usable (market, frame) rows: LOO-interp %d | exact-rung %d" % (
    sum(1 for r in rows.values() if r["impl"] is not None), sum(1 for r in rows.values() if r["exact"] is not None)))
for key in ("impl", "exact"):
    by_ev = collections.defaultdict(list)
    for r in rows.values():
        if r[key] is not None:
            by_ev[r["ev"]].append(r)
    P("rows per path event, spec %s:" % ("A (LOO-interp)" if key == "impl" else "B (exact rung)"))
    for ev, rs in sorted(by_ev.items()):
        P("  %-28s rows %5d rungs %2d frames %3d" % (ev, len(rs), len({r["id"] for r in rs}), len({r["t"] for r in rs})))
    P("  path events with >=1 usable row: %d ; underlyings: %d ; all one window end 2026-12-31 ; none settled" % (
        len(by_ev), len({r["und"] for rs in by_ev.values() for r in rs})))

# ---------------------------------------------------------------- parity relation
P("\n== parity relation: P(path) >= P(terminal beyond K); gap < 0 would mean the path book is cheaper than the ladder bound")
for key, nm in (("impl", "A LOO-interp"), ("exact", "B exact-rung")):
    gs = np.array([r["path"] - r[key] for r in rows.values() if r[key] is not None])
    P("spec %s: rows %d mean gap %+.4f median %+.4f p10 %+.4f p90 %+.4f ; share gap<0 %.3f ; share gap<-0.05 %.3f" % (
        nm, len(gs), gs.mean(), np.median(gs), np.percentile(gs, 10), np.percentile(gs, 90), (gs < 0).mean(), (gs < -0.05).mean()))


# ---------------------------------------------------------------- outcome pairs
def build(key):
    out = {h: [] for h in HS}
    for (mid, t), r in rows.items():
        if r[key] is None:
            continue
        for h in HS:
            r2 = rows.get((mid, t + h))
            if r2 is None or r2[key] is None or ts[t + h] - ts[t] > 1.5 * h * MED:
                continue
            out[h].append({"id": mid, "ev": r["ev"], "und": r["und"], "t": t, "gap": r["path"] - r[key], "dL": r2[key] - r[key],
                           "dP": r2["path"] - r["path"], "path": r["path"], "hw_p": r["hw_p"],
                           "hw_l": r["hw_l"] if key == "impl" else r["hw_x"]})
    return out


def cl_ols(x, y, g, fe=None):
    """OLS y = a + b x with CR1 cluster-robust SE by g; if fe is given, within-group (fixed-effect) slope. -> b, se, n, G, t, p(t_{G-1})"""
    x = np.array(x, float); y = np.array(y, float); g = np.asarray(g)
    if fe is not None:
        d = np.asarray(fe)
        for u in np.unique(d):
            m = d == u
            x[m] -= x[m].mean(); y[m] -= y[m].mean()
        X = x[:, None]; k = 1 + len(np.unique(d))
    else:
        X = np.c_[np.ones(len(x)), x]; k = 2
    n = len(y)
    XtXi = np.linalg.inv(X.T @ X)
    beta = XtXi @ X.T @ y
    e = y - X @ beta
    ug = np.unique(g); G = len(ug)
    meat = np.zeros((X.shape[1],) * 2)
    for u in ug:
        s = X[g == u].T @ e[g == u]
        meat += np.outer(s, s)
    adj = (G / (G - 1.0)) * ((n - 1.0) / (n - k)) if G > 1 and n > k else float("nan")
    V = adj * XtXi @ meat @ XtXi
    b = beta[-1]; se = math.sqrt(V[-1, -1])
    t = b / se if se > 0 else float("nan")
    pv = 2 * (1 - stats.t.cdf(abs(t), max(G - 1, 1))) if se > 0 else float("nan")
    return b, se, n, G, t, pv


def agg(obs):
    """nested rungs of one event count once: one observation per (event, frame) = equal-weight mean over that event's rungs."""
    g = collections.defaultdict(list)
    for o in obs:
        g[(o["ev"], o["t"])].append(o)
    return [{"ev": ev, "und": v[0]["und"], "t": t, "n": len(v), **{k: float(np.mean([o[k] for o in v])) for k in ("gap", "dL", "dP", "path")}}
            for (ev, t), v in sorted(g.items())]


def report(key, label):
    P("\n" + "=" * 110)
    P("SPEC " + label)
    data = build(key)
    for h in HS:
        P("\n-- h = %d frame(s) (~%.0f min) --" % (h, h * MED / 60))
        obs = data[h]
        evs = sorted({o["ev"] for o in obs})
        P("  pairs %d, rungs %d, events %d, underlyings %d, distinct frames %d" % (
            len(obs), len({o["id"] for o in obs}), len(evs), len({o["und"] for o in obs}), len({o["t"] for o in obs})))
        if len(obs) < 20:
            continue
        for name, S in (("rung-level pooled", obs), ("event-frame aggregated (nested rungs = 1 bet)", agg(obs))):
            g_ = [o["gap"] for o in S]; dL = [o["dL"] for o in S]; dP = [o["dP"] for o in S]
            ev = [o["ev"] for o in S]; un = [o["und"] for o in S]
            P("  [%s] n=%d sd(gap)=%.3f sd(dL)=%.3f sd(dP)=%.3f" % (name, len(S), np.std(g_), np.std(dL), np.std(dP)))
            for tag, fe in (("no FE", None), ("event FE", ev)):
                bL = cl_ols(g_, dL, ev, fe); bP = cl_ols(g_, dP, ev, fe)
                P("     %-8s dL~gap slope %+.4f (se %.4f t %+.2f p %.2f) | dP~gap slope %+.4f (se %.4f t %+.2f p %.2f) | G=%d events" % (
                    tag, bL[0], bL[1], bL[4], bL[5], bP[0], bP[1], bP[4], bP[5], bL[3]))
            bL = cl_ols(g_, dL, un); bP = cl_ols(g_, dP, un)
            P("     cluster by underlying (G=%d, SE unreliable): dL~gap %+.4f (se %.4f) | dP~gap %+.4f (se %.4f)" % (bL[3], bL[0], bL[1], bP[0], bP[1]))
        P("  per-event slopes (event-frame aggregated, OLS with intercept, unclustered):")
        ag = agg(obs)
        for ev in evs:
            s = [o for o in ag if o["ev"] == ev]
            gg = np.array([o["gap"] for o in s])
            if len(s) < 15 or gg.std() < 1e-9:
                P("     %-26s n=%d (skipped: too few / no gap variation)" % (ev, len(s))); continue
            r1 = stats.linregress(gg, [o["dL"] for o in s]); r2 = stats.linregress(gg, [o["dP"] for o in s])
            P("     %-26s n=%3d dL~gap %+.3f  dP~gap %+.3f  sd(gap)=%.3f" % (ev, len(s), r1.slope, r2.slope, gg.std()))
    return data


dA = report("impl", "A (primary): ladder-implied = LEAVE-ONE-OUT probit interpolation of the terminal-ladder mids")
dB = report("exact", "B (robustness): ladder rung at exactly K, no interpolation, where it exists")

P("\n" + "=" * 110)
P("Noise-bias caveat. Error in the interpolated ladder value (prior LOO audit: 6.5c gas, 15.3c diesel) enters gap with a minus sign and the next")
P("ladder change with a minus sign too (mean reversion), which fakes 'path leads' (dL~gap > 0). Error in the thin path mid (median spread %.1fc) enters" % (
    100 * np.median([2 * r["hw_p"] for r in rows.values()])))
P("gap with a plus sign and dP with a minus sign, which fakes 'ladder leads' (dP~gap < 0). Both slopes can therefore be positive/negative by")
P("construction; spec B (no interpolation) removes the first, not the second.")

# ---------------------------------------------------------------- causal trading rule vs fee wall
P("\n" + "=" * 110)
P("FEE WALL. Taker cost per contract = 0.07*p*(1-p) + half spread of the book traded (cents). Rule: signal = gap minus the rung's own PAST median gap")
P("(only frames < t, >= 8 of them; no look-ahead). Enter at t at mid-with-cost, mark to mid at t+h; entry-side cost only (an exit crossing the spread doubles the spread part).")
P("path-leads trade = move the ladder in the sign of the signal (trade the ladder rung book); ladder-leads trade = fade the path mid (trade the path book).")
def rule(key, data, label):
    P("\n##### causal rule, spec %s" % label)
    by = collections.defaultdict(list)
    for (mid, t), r in sorted(rows.items(), key=lambda kv: kv[0][1]):
        if r[key] is not None:
            by[mid].append((t, r["path"] - r[key]))
    dev = {}
    for mid, lst in by.items():
        past = []
        for t, g in lst:
            if len(past) >= 8:
                dev[(mid, t)] = g - float(np.median(past))
            past.append(g)
    for h in HS:
        obs = [o for o in data[h] if (o["id"], o["t"]) in dev]
        P("\n-- h=%d (signal available on %d pairs)" % (h, len(obs)))
        for thr in (0.03, 0.05, 0.10):
            S = [o for o in obs if abs(dev[(o["id"], o["t"])]) >= thr]
            if len(S) < 10:
                P("  |signal|>=%.2f: n=%d too few" % (thr, len(S))); continue
            sg = np.array([np.sign(dev[(o["id"], o["t"])]) for o in S])
            ev = np.array([o["ev"] for o in S])
            legs = (("path-leads/trade ladder", sg * np.array([o["dL"] for o in S]),
                     np.array([0.07 * o["path"] * (1 - o["path"]) + (o["hw_l"] or 0.01) for o in S])),
                    ("ladder-leads/trade path", -sg * np.array([o["dP"] for o in S]),
                     np.array([0.07 * o["path"] * (1 - o["path"]) + o["hw_p"] for o in S])))
            txt = []
            for nm, gg, ww in legs:
                m = gg.mean(); ug = sorted(set(ev)); G = len(ug)
                sc = [(gg[ev == u] - m).sum() for u in ug]
                se = math.sqrt((G / (G - 1.0)) * sum(x * x for x in sc)) / len(gg) if G > 1 else float("nan")
                txt.append("%s: gross %+.2fc (cl.se %.2f) wall %.2fc net %+.2fc" % (nm, 100 * m, 100 * se, 100 * ww.mean(), 100 * (m - ww.mean())))
            P("  |sig|>=%.2f n=%d events=%d rungs=%d | %s | %s" % (thr, len(S), len(set(ev)), len({o["id"] for o in S}), txt[0], txt[1]))


rule("impl", dA, "A (LOO-interp)")
rule("exact", dB, "B (exact rung)")
w_all = np.array([0.07 * r["path"] * (1 - r["path"]) + r["hw_p"] for r in rows.values() if r["impl"] is not None])
P("\nPath-book wall over all usable spec-A rows: mean %.2fc median %.2fc p10 %.2fc p90 %.2fc" % (
    100 * w_all.mean(), 100 * np.median(w_all), 100 * np.percentile(w_all, 10), 100 * np.percentile(w_all, 90)))
P("\nSlope x sd(gap) (event-frame aggregated, no FE, event-clustered; 95% interval uses t_5 = 2.57, a stand-in for the few clusters) vs the wall above:")
for key, data in (("A", dA), ("B", dB)):
    for h in HS:
        ag = agg(data[h])
        if len(ag) < 20:
            continue
        g_ = np.array([o["gap"] for o in ag]); ev = [o["ev"] for o in ag]
        bL = cl_ols(g_, [o["dL"] for o in ag], ev); bP = cl_ols(g_, [o["dP"] for o in ag], ev)
        sd = g_.std()
        P("  spec %s h=%d G=%d sd(gap)=%.1fc: ladder move %+.2fc [%+.2f, %+.2f] | path move %+.2fc [%+.2f, %+.2f]" % (
            key, h, bL[3], 100 * sd, 100 * bL[0] * sd, 100 * (bL[0] - 2.57 * bL[1]) * sd, 100 * (bL[0] + 2.57 * bL[1]) * sd,
            100 * bP[0] * sd, 100 * (bP[0] - 2.57 * bP[1]) * sd, 100 * (bP[0] + 2.57 * bP[1]) * sd))


# ---------------------------------------------------------------- supplementary: cross-lagged changes (does a past move in one book predict the other's next move?)
P("\n" + "=" * 110)
P("SUPPLEMENT cross-lagged 1-frame changes, spec B exact rung (no interpolation). Past = frame t-1 -> t, next = t -> t+1; consecutive frames only.")
P("path leads <=> dL_next ~ dP_past > 0 ; ladder leads <=> dP_next ~ dL_past > 0. Event-frame aggregated, CR1 by event, no FE. Bid-ask bounce in a thin path mid makes dP_next~dP_past < 0 on its own.")
for key, nm in (("exact", "B exact"), ("impl", "A LOO")):
    X = []
    for (mid, t), r in rows.items():
        r0, r2 = rows.get((mid, t - 1)), rows.get((mid, t + 1))
        if r0 is None or r2 is None or r[key] is None or r0[key] is None or r2[key] is None:
            continue
        if ts[t + 1] - ts[t - 1] > 3.0 * MED:
            continue
        X.append({"ev": r["ev"], "und": r["und"], "t": t, "dLp": r[key] - r0[key], "dPp": r["path"] - r0["path"],
                  "dLn": r2[key] - r[key], "dPn": r2["path"] - r["path"]})
    g = collections.defaultdict(list)
    for o in X:
        g[(o["ev"], o["t"])].append(o)
    ag = [{"ev": k[0], **{f: float(np.mean([o[f] for o in v])) for f in ("dLp", "dPp", "dLn", "dPn")}} for k, v in sorted(g.items())]
    ev = [o["ev"] for o in ag]
    P("  spec %s: n=%d event-frames, events=%d, sd(dLp)=%.4f sd(dPp)=%.4f" % (nm, len(ag), len(set(ev)), np.std([o["dLp"] for o in ag]), np.std([o["dPp"] for o in ag])))
    for lab, xk, yk in (("dL_next ~ dP_past (path leads if >0)", "dPp", "dLn"), ("dP_next ~ dL_past (ladder leads if >0)", "dLp", "dPn"),
                        ("dP_next ~ dP_past (own-book bounce/momentum)", "dPp", "dPn"), ("dL_next ~ dL_past (own-book bounce/momentum)", "dLp", "dLn")):
        b = cl_ols([o[xk] for o in ag], [o[yk] for o in ag], ev)
        P("     %-48s slope %+.3f (se %.3f, t %+.2f, G=%d)" % (lab, b[0], b[1], b[4], b[3]))

# ---------------------------------------------------------------- worked example
P("\n" + "=" * 110)
TID = "K:KXDIESELMINY-26DEC31-T4.90"
P("WORKED EXAMPLE: %s (diesel NO buy of 4 @0.10 at 12-24 07:34Z, the losing leg). P(YES) = P(running min <= 4.90)." % TID)
P("Ladder-implied = P(terminal diesel < 4.90) from KXDIESELMON/YE (LOO = interpolated without the 4.90 rung; exact = the 4.90 rung mid).")
lo_t = datetime.datetime(2026, 12, 23, 12, tzinfo=datetime.timezone.utc).timestamp()
hi_t = datetime.datetime(2026, 12, 24, 16, tzinfo=datetime.timezone.utc).timestamp()
P("UTC        path yb/ya  path mid | ladder LOO  exact | gap LOO  gap exact | next-day-ladder level S")
for t, d in enumerate(frames):
    if not lo_t <= d["ts"] <= hi_t:
        continue
    m = next((x for x in d["markets"] if x["id"] == TID), None)
    if m is None:
        continue
    r = rows.get((TID, t))
    c = C(); c.markets = [wrap(x) for x in d["markets"]]
    lv = a.level(c, A.UND["dsl"][1])
    yb, ya = m.get("yb"), m.get("ya")
    f = lambda v, fmt="%.3f": (fmt % v) if v is not None else "  -  "
    P("%s  %s/%s   %s  |  %s  %s | %s  %s | %s" % (
        utc(d["ts"]), f(yb, "%.2f"), f(ya, "%.2f"), f(0.5 * (yb + ya) if yb is not None and ya is not None else None),
        f(r["impl"] if r else None), f(r["exact"] if r else None),
        f(r["path"] - r["impl"] if r and r["impl"] is not None else None, "%+.3f"),
        f(r["path"] - r["exact"] if r and r["exact"] is not None else None, "%+.3f"), f(lv[0] if lv else None, "%.4f")))
P("\nafter the entry, last frame of each UTC day:")
last = {}
for t, d in enumerate(frames):
    last[utc(d["ts"])[:5]] = t
for day, t in sorted(last.items()):
    if day < "12-24":
        continue
    m = next((x for x in frames[t]["markets"] if x["id"] == TID), None)
    r = rows.get((TID, t))
    if m:
        P("  %s  yb %s ya %s nb %s na %s | LOO %s exact %s" % (utc(ts[t]), m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"),
          ("%.3f" % r["impl"]) if r and r["impl"] is not None else "-", ("%.3f" % r["exact"]) if r and r["exact"] is not None else "-"))
sv = json.load(open(ROOT + "/data/meta/settle_values.json"))
P("HINDSIGHT (not a signal): AAA diesel daily settle values, KXDIESELD:", {k[-5:]: v["v"] for k, v in sorted(sv.items()) if k.startswith("K:KXDIESELD-26DEC2")})
sj = json.load(open(ROOT + "/data/meta/settled.json"))
P("settled.json entry for this market:", sj.get(TID), "(None = not settled; the window ends 2026-12-31)")
t0 = min(range(len(frames)), key=lambda t: abs(ts[t] - datetime.datetime(2026, 12, 24, 7, 34, tzinfo=datetime.timezone.utc).timestamp()))
P("entry frame:", utc(ts[t0]))
r0 = rows.get((TID, t0))
for h in (1, 2, 4, 8, 16, 32):
    r1 = rows.get((TID, t0 + h))
    if r0 and r1:
        P("  +%2d frames (%s): path mid %+.3f ; exact ladder %s ; LOO ladder %s" % (
            h, utc(ts[t0 + h]), r1["path"] - r0["path"],
            ("%+.3f" % (r1["exact"] - r0["exact"])) if r0["exact"] is not None and r1["exact"] is not None else "-",
            ("%+.3f" % (r1["impl"] - r0["impl"])) if r0["impl"] is not None and r1["impl"] is not None else "-"))
# first frames at which each book reached 0.95
for nm, key in (("path mid", "path"), ("exact ladder", "exact"), ("LOO ladder", "impl")):
    hit = next((utc(ts[t]) for (mid, t) in sorted(rows, key=lambda k: k[1]) if mid == TID and rows[(mid, t)][key] is not None and rows[(mid, t)][key] >= 0.95), None)
    P("first frame with %s >= 0.95: %s" % (nm, hit))
