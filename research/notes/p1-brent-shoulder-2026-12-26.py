#!/usr/bin/env python3
"""P1 blind validator: is the Brent last-hour shoulder (buy NO, YES mid 10-25c, 0.5-1.5 h before the close) an edge?

Frozen by p1-brent-shoulder-2026-12-26.prereg.txt (written before any number of this study existed).
stdlib + numpy only. Read-only on data/ (through engine.panel). Deterministic (fixed bootstrap seed, grid search).
Run from the repo root:  python3 research/notes/p1-brent-shoulder-2026-12-26.py > research/notes/p1-brent-shoulder-2026-12-26.out.txt
It does NOT import scripts/cell.py (own code path); engine.fees is imported only for a self-check of my fee function.
"""
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = str(ROOT / "data")
BAND = (10.0, 25.0)
MAX_SPREAD = 5.0
WINDOW = (0.5, 1.5)
SEED = 20261226
NBOOT = 10000
MIN_REMAIN = 4
LOOKS = []


def look(name):
    LOOKS.append(name)
    print(f"\n[look {len(LOOKS)}] {name}")


# ------------------------------------------------------------------------------------------------ small helpers
def fee_pc(p, mult=1.0):
    """taker fee per contract on a 100 lot, round up to the cent: my own implementation."""
    raw = 0.07 * mult * 100 * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100 / 100) if raw > 0 else 0.0


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def hhmm(ts):
    return time.strftime("%H:%MZ", time.gmtime(ts))


def tstr(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def tstat(vals):
    n = len(vals)
    if n < 3:
        return None
    sd = statistics.stdev(vals)
    return None if sd == 0 else statistics.fmean(vals) / (sd / math.sqrt(n))


def fmt(x, f="{:+.2f}"):
    return "n/a" if x is None else f.format(x)


def boot(vals, rng, stat=np.mean):
    a = np.asarray(vals, float)
    n = len(a)
    if n == 0:
        return None
    idx = rng.integers(0, n, size=(NBOOT, n))
    s = np.array([stat(a[i]) for i in idx]) if stat is not np.mean else a[idx].mean(axis=1)
    return float(np.percentile(s, 5)), float(np.percentile(s, 95))


# ------------------------------------------------------------------------------------------------ data collection
def rec_row(m, prev):
    return {"id": m["id"], "K": m["strike"]["floor"], "yb": m["yb"], "ya": m["ya"], "mult": (m.get("fee") or [0, 1.0])[1] or 1.0,
            "ybs": m.get("ybs"), "yas": m.get("yas"), "volh": m.get("volh"), "last": m.get("last"), "prev": prev,
            "hist": m.get("hist")}


def collect(frames, series, results, keep_all=False, sanity=None):
    """Per (series, event): the frames with h in WINDOW holding >= 1 eligible rung.  Each kept frame: ts, close, rows
    (EVERY two-sided greater rung of that event at that frame; `pay` None if no binary result).  keep_all keeps every frame of the
    window (for the recorded books); otherwise only the newest."""
    series = set(series)
    got = {}
    prevq = {}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") not in series:
                continue
            mid = m.get("id")
            yb, ya = m.get("yb"), m.get("ya")
            close = m.get("close")
            prev = prevq.get(mid)
            prevq[mid] = (yb, ya)
            if not close:
                continue
            if ((m.get("strike") or {}).get("type")) != "greater":
                continue
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            if sanity is not None and m["series"] == "KXBRENTD":
                h = (close - ts) / 3600.0
                if -0.01 <= h <= 3.01:
                    sanity.setdefault(round(h), []).append(abs((yb + ya) / 2 - 0.5))
            if close <= ts:
                continue
            row = rec_row(m, prev)
            row["pay"] = results.get(mid)
            per.setdefault((m["series"], m.get("event"), close), []).append(row)
        for (s, ev, close), rows in per.items():
            h = (close - ts) / 3600.0
            if not WINDOW[0] <= h <= WINDOW[1]:
                continue
            if not any(r["pay"] is not None for r in rows):
                continue
            ent = got.setdefault((s, ev), {"close": close, "frames": []})
            ent["frames"].append({"ts": ts, "rows": rows})
            if not keep_all:
                ent["frames"] = [max(ent["frames"], key=lambda f: f["ts"])]
    return got


def binary(outcomes):
    return {k: float(v[0]) for k, v in (outcomes or {}).items() if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0)}


# ------------------------------------------------------------------------------------------------ cell scoring
def mid_of(r):
    return (r["yb"] + r["ya"]) * 50.0


def qualifies(r, band=BAND, side="no"):
    if r["pay"] is None:
        return False
    if round((r["ya"] - r["yb"]) * 100.0, 6) > MAX_SPREAD + 1e-9:
        return False
    key = mid_of(r) if side == "no" else mid_of(r)
    return band[0] - 1e-9 <= key < band[1] - 1e-9


def net_no(r):
    px = 1.0 - r["yb"]
    return ((1.0 - r["pay"]) - px - fee_pc(px, r["mult"])) * 100.0


def net_yes(r):
    px = r["ya"]
    return (r["pay"] - px - fee_pc(px, r["mult"])) * 100.0


def cell_events(obs, band=BAND, side="no", pick=None):
    """list of event dicts for the cell. pick(ent) -> the frame; default newest."""
    out = []
    for (s, ev), ent in obs.items():
        fr = pick(ent) if pick else max(ent["frames"], key=lambda f: f["ts"])
        rows = [r for r in fr["rows"] if qualifies(r, band, side)]
        if not rows:
            continue
        f = net_no if side == "no" else net_yes
        nets = [f(r) for r in rows]
        out.append({"series": s, "event": ev, "close": ent["close"], "day": day_of(ent["close"]), "ts": fr["ts"], "frame": fr,
                    "rows": rows, "nets": nets, "net": statistics.fmean(nets), "mid": statistics.fmean(mid_of(r) for r in rows),
                    "hits": sum(r["pay"] for r in rows) if side == "no" else sum(1 - r["pay"] for r in rows)})
    return sorted(out, key=lambda e: (e["close"], e["series"]))


def by_day(events, key="net"):
    d = {}
    for e in events:
        d.setdefault(e["day"], []).append(e[key])
    return [(k, statistics.fmean(v)) for k, v in sorted(d.items())]


def summarize(events, label):
    days = [v for _, v in by_day(events)]
    k = len(days) // 2
    h1 = statistics.fmean(days[:k]) if days[:k] else None
    h2 = statistics.fmean(days[k:]) if days[k:] else None
    nr = sum(len(e["rows"]) for e in events)
    hits = sum(e["hits"] for e in events)
    mids = [mid_of(r) for e in events for r in e["rows"]]
    print(f"{label}: events {len(events)}, close days {len(days)}, rungs {nr}, "
          f"mean net/event {fmt(statistics.fmean([e['net'] for e in events]) if events else None)}c, "
          f"mean net/close day {fmt(statistics.fmean(days) if days else None)}c, t(by day) {fmt(tstat(days), '{:.2f}')}, "
          f"losing events {sum(1 for e in events if e['net'] < 0)}, losing days {sum(1 for v in days if v < 0)}, "
          f"worst event {fmt(min([e['net'] for e in events]) if events else None, '{:+.1f}')}c, "
          f"halves {fmt(h1)}c / {fmt(h2)}c, rung hit {hits:.0f}/{nr} = {hits / nr if nr else 0:.3f} vs mean mid {statistics.fmean(mids) / 100 if mids else 0:.3f}")
    return {"days": days, "mean_day": statistics.fmean(days) if days else None, "t": tstat(days)}


def print_events(events):
    print("  date(close)  closeZ  rungs  mean_mid  hits  net/event  rungs(K:mid:net)")
    for e in events:
        det = " ".join(f"{r['K']:g}:{mid_of(r):.1f}:{n:+.1f}" for r, n in zip(e["rows"], e["nets"]))
        print(f"  {e['day']}  {hhmm(e['close'])}  {len(e['rows']):>4}  {e['mid']:7.1f}  {e['hits']:4.0f}  {e['net']:+9.2f}  {det}")


# ------------------------------------------------------------------------------------------------ ladder fit
_verf = np.vectorize(math.erf, otypes=[float])


def ncdf(z):
    return 0.5 * (1.0 + _verf(z / math.sqrt(2.0)))


def fit_ladder(Ks, mids, lognormal=False, rounds=9, n=31):
    """Least-squares (mu, sigma) of P(YES at K) = 1 - Phi((x - mu)/sigma), x = K or ln K, to the YES mids (0-1).
    Deterministic zoomed grid search. Returns (mu, sigma, sse)."""
    x = np.log(np.asarray(Ks, float)) if lognormal else np.asarray(Ks, float)
    y = np.asarray(mids, float)
    span = float(x.max() - x.min())
    if span <= 0:
        return None
    mu_lo, mu_hi = float(x.min() - 0.5 * span), float(x.max() + 0.5 * span)
    ls_lo, ls_hi = math.log(span / 100.0), math.log(span * 3.0)
    best = None
    for _ in range(rounds):
        mus = np.linspace(mu_lo, mu_hi, n)
        lss = np.linspace(ls_lo, ls_hi, n)
        M, S = np.meshgrid(mus, np.exp(lss), indexing="ij")
        P = 1.0 - ncdf((x[None, None, :] - M[..., None]) / S[..., None])
        sse = ((P - y) ** 2).sum(-1)
        i, j = np.unravel_index(int(np.argmin(sse)), sse.shape)
        best = (float(mus[i]), float(math.exp(lss[j])), float(sse[i, j]))
        dm, dl = (mu_hi - mu_lo) / (n - 1), (ls_hi - ls_lo) / (n - 1)
        mu_lo, mu_hi = float(mus[i] - 2 * dm), float(mus[i] + 2 * dm)
        ls_lo, ls_hi = float(lss[j] - 2 * dl), float(lss[j] + 2 * dl)
    return best


def p_yes(K, mu, sigma, lognormal=False):
    x = math.log(K) if lognormal else K
    return float(1.0 - 0.5 * (1.0 + math.erf((x - mu) / sigma / math.sqrt(2.0))))


def loo(ev, lognormal=False):
    """For each qualifying rung of the event: drop it, fit the rest of the ladder at the same frame, p_fit at the dropped K.
    Returns list of per-rung dicts (or None entries counted as skips)."""
    rows_all = ev["frame"]["rows"]
    out, skipped = [], 0
    for r in ev["rows"]:
        rest = [q for q in rows_all if q["id"] != r["id"]]
        if len(rest) < MIN_REMAIN:
            skipped += 1
            continue
        f = fit_ladder([q["K"] for q in rest], [(q["yb"] + q["ya"]) / 2 for q in rest], lognormal)
        if f is None:
            skipped += 1
            continue
        pf = p_yes(r["K"], f[0], f[1], lognormal)
        px = 1.0 - r["yb"]
        fee = fee_pc(px, r["mult"])
        out.append({"row": r, "p_fit": pf, "mu": f[0], "sigma": f[1], "edge": ((1 - pf) - px - fee) * 100.0,
                    "real": ((1.0 - r["pay"]) - px - fee) * 100.0, "vs_fit": ((1.0 - r["pay"]) - (1 - pf)) * 100.0,
                    "vs_mkt": ((1.0 - r["pay"]) - (1 - (r["yb"] + r["ya"]) / 2)) * 100.0, "nrest": len(rest)})
    return out, skipped


def t2(events, rng, lognormal, label):
    res = {}
    skipped_total, ev_vals, ev_days, rows_all = 0, [], [], []
    ev_skipped = 0
    for e in events:
        rr, sk = loo(e, lognormal)
        skipped_total += sk
        if not rr:
            ev_skipped += 1
            e["loo"] = None
            continue
        e["loo"] = rr
        e["edge_loo"] = statistics.fmean(x["edge"] for x in rr)
        rows_all += rr
    scored = [e for e in events if e.get("loo")]
    days = [v for _, v in by_day(scored, "edge_loo")]
    vals = [e["edge_loo"] for e in scored]
    print(f"{label}: events scored {len(scored)} of {len(events)} (events skipped {ev_skipped}), rungs scored {len(rows_all)}, rungs skipped (<{MIN_REMAIN} remaining) {skipped_total}")
    if not scored:
        return None
    mean_ev = statistics.fmean(vals)
    mean_day = statistics.fmean(days)
    ci_e = boot(vals, rng)
    ci_d = boot(days, rng)
    frac = sum(1 for v in vals if v > 0) / len(vals)
    print(f"  edge_loo mean by event {mean_ev:+.2f}c, mean by close day {mean_day:+.2f}c (n days {len(days)}), t(by day) {fmt(tstat(days), '{:.2f}')}")
    print(f"  90% event bootstrap [{ci_e[0]:+.2f}, {ci_e[1]:+.2f}]c ({NBOOT} resamples, seed {SEED}); 90% close-day bootstrap [{ci_d[0]:+.2f}, {ci_d[1]:+.2f}]c")
    print(f"  fraction of events with edge_loo > 0: {frac:.3f} ({sum(1 for v in vals if v > 0)}/{len(vals)})")
    rn = lambda k: statistics.fmean(x[k] for x in rows_all)
    print(f"  same rungs, rung-pooled: realised net {rn('real'):+.2f}c | (NO outcome - fitted P(NO)) {rn('vs_fit'):+.2f}c | (NO outcome - market 1-mid) {rn('vs_mkt'):+.2f}c | edge_loo {rn('edge'):+.2f}c")
    mk = statistics.fmean((1 - (x['row']['yb'] + x['row']['ya']) / 2) * 100 for x in rows_all)
    fp = statistics.fmean((1 - x['p_fit']) * 100 for x in rows_all)
    print(f"  mean market P(NO) {mk:.2f}c vs mean fitted P(NO) {fp:.2f}c (fitted minus market {fp - mk:+.2f}c); mean NO ask+fee {statistics.fmean(((1 - x['row']['yb']) + fee_pc(1 - x['row']['yb'], x['row']['mult'])) * 100 for x in rows_all):.2f}c")
    pas = mean_day > 0 and ci_e[0] > 0 and frac >= 0.5
    print(f"  PRE-REGISTERED RULE (mean>0 and lower bound>0 and frac>=0.5): {'PASS (LOO supports)' if pas else 'FAIL (LOO does not support)'}")
    res.update(mean_day=mean_day, mean_ev=mean_ev, ci=ci_e, ci_d=ci_d, frac=frac, passed=pas, scored=scored, rows=rows_all)
    return res


def width_check(events_all_obs, prints, rng, lognormal=False, label=""):
    """Full-ladder fit per observed event; z = |print - mu|/sigma. `events_all_obs`: dict (s,ev)->ent with the newest frame."""
    out = []
    for (s, ev), ent in sorted(events_all_obs.items(), key=lambda kv: kv[1]["close"]):
        fr = max(ent["frames"], key=lambda f: f["ts"])
        rows = fr["rows"]
        if len(rows) < MIN_REMAIN:
            out.append({"event": ev, "close": ent["close"], "why": f"only {len(rows)} two-sided rungs"})
            continue
        f = fit_ladder([q["K"] for q in rows], [(q["yb"] + q["ya"]) / 2 for q in rows], lognormal)
        pv = (prints.get(ev) or {}).get("v")
        if f is None or pv is None:
            out.append({"event": ev, "close": ent["close"], "why": "no print" if pv is None else "no fit"})
            continue
        mu, sg = (math.exp(f[0]), f[1]) if lognormal else (f[0], f[1])
        z = (math.log(pv) - f[0]) / f[1] if lognormal else (pv - f[0]) / f[1]
        out.append({"event": ev, "close": ent["close"], "mu": mu if not lognormal else f[0], "sigma": f[1], "print": pv, "z": z,
                    "n": len(rows), "sse": f[2], "ts": fr["ts"]})
    ok = [o for o in out if "z" in o]
    print(f"{label}: events with a full-ladder fit and a print {len(ok)} of {len(out)}")
    for o in out:
        if "z" in o:
            print(f"  {o['event'][2:]}  obs {tstr(o['ts'])}  rungs {o['n']:>2}  centre {o['mu']:.3f}  sigma {o['sigma']:.3f}  print {o['print']:.3f}  (print-centre)/sigma {o['z']:+.2f}")
        else:
            print(f"  {o['event'][2:]}  not fitted: {o['why']}")
    if ok:
        za = np.array([abs(o["z"]) for o in ok])
        rms = float(np.sqrt(np.mean(za ** 2)))
        ci = boot(za, rng, stat=lambda a: float(np.sqrt(np.mean(a ** 2))))
        sg = np.array([o["sigma"] for o in ok])
        print(f"  mean |z| {za.mean():.3f} (calibrated normal 0.798) | RMS z {rms:.3f} [90% event bootstrap {ci[0]:.3f}, {ci[1]:.3f}] (calibrated 1.0) | median |z| {np.median(za):.3f} (calibrated 0.674) | share |z|<1 {np.mean(za < 1):.3f} (calibrated 0.683)")
        print(f"  signed z mean {np.mean([o['z'] for o in ok]):+.3f} (centre bias in sigma units; 0 = unbiased)")
        flag = "WIDTH ERROR (RMS z < 0.8)" if rms < 0.8 else ("calibrated (0.8-1.25)" if rms <= 1.25 else "too narrow (RMS z > 1.25)")
        print(f"  PRE-REGISTERED READING OF RMS z: {flag}; mean sigma {sg.mean():.3f}")
        return {"rms": rms, "ci": ci, "mean": float(za.mean()), "rows": ok}
    return None


ND = statistics.NormalDist()


def pb_cdf(ps, k):
    """P(X <= k) for a sum of independent Bernoulli(p) (Poisson-binomial)."""
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for i, d in enumerate(dist):
            new[i] += d * (1 - p)
            new[i + 1] += d * p
        dist = new
    return sum(dist[: k + 1])


def pairwise_probit(rows, lo=0.03, hi=0.97):
    """Tail-robust (mu, sigma): adjacent-rung probit spacing, median over pairs (no least squares, no tails)."""
    pts = sorted((r["K"], ND.inv_cdf(1.0 - (r["yb"] + r["ya"]) / 2)) for r in rows if lo <= (r["yb"] + r["ya"]) / 2 <= hi)
    sig = []
    for (k1, z1), (k2, z2) in zip(pts, pts[1:]):
        if z2 > z1 and k2 > k1:
            sig.append((k2 - k1) / (z2 - z1))
    if not sig:
        return None
    s = statistics.median(sig)
    mu = statistics.median(k - z * s for k, z in pts)
    return mu, s, len(pts)


def rms_report(label, zs, rng):
    za = np.array([abs(z) for z in zs])
    if len(za) < 2:
        print(f"  {label}: n {len(za)}")
        return None
    ci = boot(za, rng, stat=lambda a: float(np.sqrt(np.mean(a ** 2))))
    print(f"  {label}: n {len(za)}  RMS z {np.sqrt(np.mean(za ** 2)):.3f} [90% bootstrap {ci[0]:.3f}, {ci[1]:.3f}]  mean|z| {za.mean():.3f}  median|z| {np.median(za):.3f}  share|z|<1 {np.mean(za < 1):.3f}")
    return float(np.sqrt(np.mean(za ** 2)))


def posthoc(hist, rec, brent, wti, ev1, ev1n, ev_m, evw, wc, prints, rng):
    print("\n" + "=" * 100)
    print("POST-HOC SECTION. Everything below was added AFTER the pre-registered numbers above were seen. It is labelled, counted as looks,")
    print("and none of it changes the pre-registered verdict. It exists to say what the negative LOO means and whether the lead's width story survives.")

    look("POST-HOC P1: how surprising is the hit count? Poisson-binomial P(hits <= observed) if every rung's YES probability were its market mid")
    for name, evs, side in (("Brent cell (buy NO)", ev1, "no"), ("Brent mirror (buy YES 75-90)", ev_m, "yes"), ("WTI placebo cell", evw, "no")):
        ps = []
        obs = 0
        for e in evs:
            for r in e["rows"]:
                m = mid_of(r) / 100.0
                if side == "no":
                    ps.append(m)
                    obs += int(r["pay"] == 1.0)
                else:
                    ps.append(1.0 - m)
                    obs += int(r["pay"] == 0.0)
        print(f"  {name}: rungs {len(ps)}, expected losses at market mids {sum(ps):.2f}, observed {obs}, P(X <= observed) = {pb_cdf(ps, obs):.4f}")

    look("POST-HOC P2: width ratio (RMS z) stability: halves in time, by close hour (EDT/EST), by month; Brent full-ladder normal fit")
    rows = sorted(wc["rows"], key=lambda o: o["close"])
    k = len(rows) // 2
    rms_report("first half (" + day_of(rows[0]["close"]) + " to " + day_of(rows[k - 1]["close"]) + ")", [o["z"] for o in rows[:k]], rng)
    rms_report("second half (" + day_of(rows[k]["close"]) + " to " + day_of(rows[-1]["close"]) + ")", [o["z"] for o in rows[k:]], rng)
    for hh in sorted({hhmm(o["close"]) for o in rows}):
        rms_report("close " + hh, [o["z"] for o in rows if hhmm(o["close"]) == hh], rng)
    for mo in sorted({day_of(o["close"])[:7] for o in rows}):
        rms_report("month " + mo, [o["z"] for o in rows if day_of(o["close"])[:7] == mo], rng)
    print("  in dollars (realised RMS of print - centre, versus the ladder's own fitted sigma), by month:")
    for mo in sorted({day_of(o["close"])[:7] for o in rows}):
        sub = [o for o in rows if day_of(o["close"])[:7] == mo]
        print(f"    {mo}: n {len(sub)}  realised RMS move ${math.sqrt(statistics.fmean((o['print'] - o['mu']) ** 2 for o in sub)):.3f}  mean fitted sigma ${statistics.fmean(o['sigma'] for o in sub):.3f}")
    print("  the traded cell (T1) split the same ways:")
    for hh in sorted({hhmm(e["close"]) for e in ev1}):
        sub = [e for e in ev1 if hhmm(e["close"]) == hh]
        print(f"    close {hh}: events {len(sub)}  net/event {statistics.fmean(e['net'] for e in sub):+.2f}c  losing {sum(1 for e in sub if e['net'] < 0)}")
    for mo in sorted({e["day"][:7] for e in ev1}):
        sub = [e for e in ev1 if e["day"][:7] == mo]
        print(f"    month {mo}: events {len(sub)}  net/event {statistics.fmean(e['net'] for e in sub):+.2f}c  losing {sum(1 for e in sub if e['net'] < 0)}")
    print("  note: the pre-registered RMS z uses all 41 fitted events; the 30 traded events are a subset of the 51 observed.")

    look("POST-HOC P3: is the width ratio an artefact of least-squares fitting to floored tails? Two tail-robust re-estimates, Brent candle events with a print")
    zt, zp, zo = [], [], []
    for (s, ev), ent in sorted(brent.items(), key=lambda kv: kv[1]["close"]):
        fr = max(ent["frames"], key=lambda f: f["ts"])
        pv = (prints.get(ev) or {}).get("v")
        if pv is None:
            continue
        trimmed = [r for r in fr["rows"] if 0.05 <= (r["yb"] + r["ya"]) / 2 <= 0.95]
        if len(trimmed) >= 3:
            f = fit_ladder([r["K"] for r in trimmed], [(r["yb"] + r["ya"]) / 2 for r in trimmed])
            zt.append((pv - f[0]) / f[1])
        pw = pairwise_probit(fr["rows"])
        if pw:
            zp.append((pv - pw[0]) / pw[1])
        if len(fr["rows"]) >= 4:
            f = fit_ladder([r["K"] for r in fr["rows"]], [(r["yb"] + r["ya"]) / 2 for r in fr["rows"]])
            zo.append((pv - f[0]) / f[1])
    rms_report("pre-registered: all two-sided rungs, least squares (>=4 rungs)", zo, rng)
    rms_report("trimmed: only rungs with mid 5-95c, least squares (>=3 rungs)", zt, rng)
    rms_report("pairwise probit: median adjacent-rung spacing, rungs with mid 3-97c (>=2 rungs)", zp, rng)

    look("POST-HOC P4: LOCAL leave-one-out: price the dropped rung by probit-linear interpolation between its two nearest remaining neighbours (no global shape)")
    out_e, out_r, skip = [], [], 0
    gaps = []
    for e in ev1:
        rest = sorted(e["frame"]["rows"], key=lambda q: q["K"])
        vals = []
        for r in e["rows"]:
            lo = [q for q in rest if q["id"] != r["id"] and q["K"] < r["K"]]
            hi = [q for q in rest if q["id"] != r["id"] and q["K"] > r["K"]]
            if not lo or not hi:
                skip += 1
                continue
            a, b = lo[-1], hi[0]
            za = ND.inv_cdf(1 - (a["yb"] + a["ya"]) / 2)
            zb = ND.inv_cdf(1 - (b["yb"] + b["ya"]) / 2)
            zk = za + (zb - za) * (r["K"] - a["K"]) / (b["K"] - a["K"])
            pl = 1 - ND.cdf(zk)
            px = 1 - r["yb"]
            vals.append(((1 - pl) - px - fee_pc(px, r["mult"])) * 100)
            gaps.append(b["K"] - a["K"])
            out_r.append((1 - pl) * 100 - (1 - (r["yb"] + r["ya"]) / 2) * 100)
        if vals:
            out_e.append({"day": e["day"], "v": statistics.fmean(vals)})
    dv = {}
    for o in out_e:
        dv.setdefault(o["day"], []).append(o["v"])
    days = [statistics.fmean(v) for _, v in sorted(dv.items())]
    ci = boot([o["v"] for o in out_e], rng)
    print(f"  events scored {len(out_e)} of {len(ev1)}, rungs skipped (no neighbour on one side) {skip}, median neighbour gap ${statistics.median(gaps):.2f}")
    print(f"  local edge_loo mean by close day {statistics.fmean(days):+.2f}c, 90% event bootstrap [{ci[0]:+.2f}, {ci[1]:+.2f}], fraction>0 {sum(1 for o in out_e if o['v'] > 0) / len(out_e):.3f}")
    print(f"  mean (interpolated P(NO) - market mid P(NO)) {statistics.fmean(out_r):+.2f}c; the half-spread plus fee a taker pays is about {statistics.fmean([((r['ya'] - r['yb']) * 50 + fee_pc(1 - r['yb'], r['mult']) * 100) for e in ev1 for r in e['rows']]):.2f}c")

    look("POST-HOC P5: does the cell still trade? Brent candle events by month: observed, two-sided rungs at the frame, qualifying rungs")
    rowsm = {}
    for (s, ev), ent in sorted(brent.items(), key=lambda kv: kv[1]["close"]):
        fr = max(ent["frames"], key=lambda f: f["ts"])
        mo = day_of(ent["close"])[:7]
        q = sum(1 for r in fr["rows"] if qualifies(r))
        rowsm.setdefault(mo, []).append((len(fr["rows"]), q))
    for mo, v in sorted(rowsm.items()):
        print(f"  {mo}: events observed {len(v)}, with a qualifying rung {sum(1 for a, q in v if q)}, median two-sided rungs at the frame {statistics.median(a for a, q in v):.0f}, events with >=5 two-sided rungs {sum(1 for a, q in v if a >= 5)}")
    print("  recorded books (the engine's own frames), every Brent rung at the two frames, INCLUDING one-sided rungs (a NO buyer needs a YES bid):")
    want = {}
    for (s, ev), ent in rec.items():
        if s != "KXBRENTD":
            continue
        fl = max(ent["frames"], key=lambda f: f["ts"])
        f1 = min(ent["frames"], key=lambda f: abs((ent["close"] - f["ts"]) / 3600.0 - 1.0))
        want[(ev, fl["ts"])] = "last-in-window"
        want[(ev, f1["ts"])] = "nearest-1.0h"
    tss = {t for _, t in want}
    for fr in panel.frames(DATA, start=min(tss) - 1, end=max(tss) + 1):
        if fr["ts"] not in tss:
            continue
        evs = {}
        for m in fr.get("markets") or []:
            if m.get("series") == "KXBRENTD" and (m["event"], fr["ts"]) in want and (m.get("strike") or {}).get("type") == "greater":
                evs.setdefault(m["event"], []).append(m)
        for ev, ms in sorted(evs.items()):
            close = ms[0]["close"]
            print(f"   {ev[2:]} frame {tstr(fr['ts'])} (h {(close - fr['ts']) / 3600:.2f}, {want[(ev, fr['ts'])]}): {len(ms)} greater rungs listed")
            for m in sorted(ms, key=lambda m: m["strike"]["floor"]):
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None and ya is None and not m.get("last"):
                    continue
                print(f"     K{m['strike']['floor']:g}: yes bid {fmt(None if yb is None else yb * 100, '{:.0f}')}c x{m.get('ybs') or 0:.0f} | yes ask {fmt(None if ya is None else ya * 100, '{:.0f}')}c x{m.get('yas') or 0:.0f} | last {fmt(None if m.get('last') is None else m['last'] * 100, '{:.0f}')}c")

    look("POST-HOC P6: candle rows at h = 1.0 for Brent: two-sided vs one-sided, and traded vs no-trade hours (what the closing-quote sample can and cannot see)")
    cnt = {}
    for fr in panel.history_frames(DATA):
        for m in fr["markets"]:
            if m.get("series") != "KXBRENTD" or (m.get("strike") or {}).get("type") != "greater" or not m.get("close"):
                continue
            h = (m["close"] - fr["ts"]) / 3600.0
            if abs(h - 1.0) > 0.01:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            kind = "two-sided" if (yb is not None and ya is not None) else ("bid only" if yb is not None else ("ask only" if ya is not None else "no quote"))
            tr = "traded" if (m.get("volh") or 0) > 0 else "no trade"
            cnt[(kind, tr)] = cnt.get((kind, tr), 0) + 1
    for kk, v in sorted(cnt.items()):
        print(f"  {kk[0]:10s} {kk[1]:9s} {v}")

    look("POST-HOC P7: what a width-corrected fair would have said: walk-forward k = RMS z of events SETTLED BEFORE the observation (>=10), applied to the LOO centre and sigma")
    wrows = sorted(wc["rows"], key=lambda o: o["close"])
    res_e = []
    ks = []
    for e in ev1n:
        if not e.get("loo"):
            continue
        prior = [o for o in wrows if o["close"] < e["ts"]]
        if len(prior) < 10:
            continue
        kk = math.sqrt(statistics.fmean(o["z"] ** 2 for o in prior))
        vals = []
        for x in e["loo"]:
            r = x["row"]
            pw = p_yes(r["K"], x["mu"], kk * x["sigma"])
            px = 1 - r["yb"]
            vals.append(((1 - pw) - px - fee_pc(px, r["mult"])) * 100)
        ks.append(kk)
        res_e.append({"day": e["day"], "v": statistics.fmean(vals), "real": e["net"]})
    dv, dr = {}, {}
    for o in res_e:
        dv.setdefault(o["day"], []).append(o["v"])
        dr.setdefault(o["day"], []).append(o["real"])
    days = [statistics.fmean(v) for _, v in sorted(dv.items())]
    daysr = [statistics.fmean(v) for _, v in sorted(dr.items())]
    ci = boot([o["v"] for o in res_e], rng)
    print(f"  events {len(res_e)}, k range {min(ks):.3f}-{max(ks):.3f} (mean {statistics.fmean(ks):.3f}); edge under the width-corrected fair {statistics.fmean(days):+.2f}c by close day, 90% event bootstrap [{ci[0]:+.2f}, {ci[1]:+.2f}], fraction>0 {sum(1 for o in res_e if o['v'] > 0) / len(res_e):.3f}")
    print(f"  realised net of the same events {statistics.fmean(daysr):+.2f}c by close day (the width-corrected fair is a model; the realised figure is what happened)")
    kall = wc["rms"]
    vals_all = []
    for e in ev1n:
        if not e.get("loo"):
            continue
        vv = []
        for x in e["loo"]:
            r = x["row"]
            pw = p_yes(r["K"], x["mu"], kall * x["sigma"])
            px = 1 - r["yb"]
            vv.append(((1 - pw) - px - fee_pc(px, r["mult"])) * 100)
        vals_all.append(statistics.fmean(vv))
    print(f"  for reference, the IN-SAMPLE k = {kall:.3f} on all 24 scored events: {statistics.fmean(vals_all):+.2f}c (circular, shown only so the walk-forward number has a scale)")

# ------------------------------------------------------------------------------------------------ main
def main():
    print("P1 blind validator, Brent last-hour shoulder.  Run", time.strftime("%Y-%m-%d %H:%MZ", time.gmtime()))
    print("prereg: research/notes/p1-brent-shoulder-2026-12-26.prereg.txt")
    rng = np.random.default_rng(SEED)
    out = panel.outcomes(DATA)
    results = binary(out)
    prints = panel.prints(DATA)
    health = (ROOT / "data" / "health.json")
    import json
    print("data synced to tick time:", json.load(open(health)).get("iso"))

    # fee self-check against the engine's function (read only)
    bad = 0
    for c in range(1, 100):
        p = c / 100.0
        if abs(fee_pc(p) - kalshi_fee(p, 100, 1.0) / 100.0) > 1e-12:
            bad += 1
    print(f"fee self-check vs engine.fees on 99 prices: {bad} differences")

    series = ["KXBRENTD", "KXWTI"]
    sanity = {}
    hist = collect(panel.history_frames(DATA), series, results, keep_all=False, sanity=sanity)
    rec = collect(panel.frames(DATA), series, results, keep_all=True)
    print(f"candle observations: {sum(1 for k in hist if k[0] == 'KXBRENTD')} Brent events, {sum(1 for k in hist if k[0] == 'KXWTI')} WTI events")
    print(f"recorded observations (frames in window): {sum(1 for k in rec if k[0] == 'KXBRENTD')} Brent events, {sum(1 for k in rec if k[0] == 'KXWTI')} WTI events")
    ov = [k for k in rec if k in hist]
    print(f"events observed on both a candle and a recorded frame: {len(ov)}")
    rec_only = {k: v for k, v in rec.items() if k not in hist}

    # ---------------- sample description
    look("sample: every KXBRENTD event with a frame in the window, by source and close hour")
    for s in series:
        for name, d in (("candle", hist), ("recorded", rec)):
            evs = sorted(((k[1], v["close"], max(v["frames"], key=lambda f: f["ts"])) for k, v in d.items() if k[0] == s), key=lambda t: t[1])
            hrs = {}
            for _, c, _f in evs:
                hrs[hhmm(c)] = hrs.get(hhmm(c), 0) + 1
            hs = {}
            for _, c, f in evs:
                h = round((c - f["ts"]) / 3600.0, 2)
                hs[h] = hs.get(h, 0) + 1
            print(f"{s} {name}: {len(evs)} events; first {day_of(evs[0][1]) if evs else '-'} last {day_of(evs[-1][1]) if evs else '-'}; close hours {hrs}; obs horizon h {dict(sorted(hs.items()))}")
    nopr = [k[1] for k in hist if k[0] == "KXBRENTD" and k[1] not in prints]
    print(f"Brent candle events without a settlement print in panel.prints: {len(nopr)} {nopr[:5]}")

    # ---------------- T1
    look("T1 Brent candle pool: the cell (buy NO, YES mid 10-25c, spread<=5c, newest frame 0.5-1.5h)")
    brent = {k: v for k, v in hist.items() if k[0] == "KXBRENTD"}
    ev1 = cell_events(brent)
    s1 = summarize(ev1, "T1 Brent candle cell")
    print_events(ev1)
    dd = by_day(ev1)
    print("  by close day:", " ".join(f"{d[5:]}:{v:+.1f}" for d, v in dd))
    losers = [e for e in ev1 if e["net"] < 0]
    print("  losing events:", [(e["day"], round(e["net"], 1), e["hits"]) for e in losers])
    print(f"  events that qualified: {len(ev1)}; events observed but with no qualifying rung: {len(brent) - len(ev1)}")
    # caution: rung count at frame
    print("  rungs on the ladder at the observation frame (two-sided greater): min/median/max", min(len(e['frame']['rows']) for e in ev1), statistics.median(len(e['frame']['rows']) for e in ev1), max(len(e['frame']['rows']) for e in ev1))
    ci = boot([v for _, v in dd], rng)
    print(f"  90% close-day bootstrap of mean net/day: [{ci[0]:+.2f}, {ci[1]:+.2f}]c")
    print(f"  T1 pass bar 'the cell pays' (>=20 days, mean>0, t>=2): {'PASS' if len(dd) >= 20 and s1['mean_day'] > 0 and (s1['t'] or 0) >= 2 else 'FAIL'}")

    look("T1 Brent RECORDED pool (events with no candle observation), same rule, own row, never pooled")
    rbrent = {k: v for k, v in rec_only.items() if k[0] == "KXBRENTD"}
    ev1r = cell_events(rbrent)
    summarize(ev1r, "T1 Brent recorded cell") if ev1r else print("none")
    print_events(ev1r)

    look("MIRROR: buy YES on rungs with a YES mid 75-90c, same frame (descriptive)")
    ev_m = cell_events(brent, band=(75.0, 90.0), side="yes")
    summarize(ev_m, "mirror Brent candle cell")

    # ---------------- T2
    look("T2 LOO ladder fit, Brent candle pool, NORMAL fit (primary)")
    ev1n = cell_events(brent)
    r2n = t2(ev1n, rng, False, "T2 Brent normal")
    print("  per event (edge_loo mean over scored rungs; rungs K:mid:p_fit%:edge):")
    for e in ev1n:
        if e.get("loo"):
            det = " ".join(f"{x['row']['K']:g}:{mid_of(x['row']):.1f}:{x['p_fit'] * 100:.1f}:{x['edge']:+.1f}" for x in e["loo"])
            print(f"  {e['day']}  edge_loo {e['edge_loo']:+7.2f}  realised {e['net']:+7.2f}  {det}")
        else:
            print(f"  {e['day']}  skipped (fewer than {MIN_REMAIN} remaining rungs)")

    look("T2 LOO ladder fit, Brent candle pool, LOGNORMAL fit (secondary, reported not selected)")
    ev1l = cell_events(brent)
    r2l = t2(ev1l, rng, True, "T2 Brent lognormal")

    look("T2 WIDTH CHECK, Brent, full-ladder normal fit vs the settlement print")
    wc = width_check(brent, prints, rng, False, "T2 width Brent normal")

    look("T2 LOO residual by YES-mid bucket, ALL rungs of ALL Brent candle ladders (descriptive: is a shoulder rung cheap vs the rest of its ladder?)")
    buckets = [(0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 100.01)]
    acc = {b: [] for b in buckets}
    for (s, ev), ent in sorted(brent.items(), key=lambda kv: kv[1]["close"]):
        fr = max(ent["frames"], key=lambda f: f["ts"])
        rows = fr["rows"]
        for r in rows:
            if r["pay"] is None:
                continue
            rest = [q for q in rows if q["id"] != r["id"]]
            if len(rest) < MIN_REMAIN:
                continue
            f = fit_ladder([q["K"] for q in rest], [(q["yb"] + q["ya"]) / 2 for q in rest])
            pf = p_yes(r["K"], f[0], f[1])
            m = (r["yb"] + r["ya"]) / 2
            for b in buckets:
                if b[0] <= m * 100 < b[1]:
                    acc[b].append((m - pf, r["pay"] - m, r["pay"] - pf, r["ya"] - r["yb"]))
    print("  bucket   rungs  mean(mid - p_fit)c  mean(YES outcome - mid)c  mean(YES outcome - p_fit)c  mean spread c")
    for b in buckets:
        a = acc[b]
        if a:
            print(f"  {b[0]:>3}-{min(b[1], 100):<3} {len(a):>6}  {statistics.fmean(x[0] for x in a) * 100:+10.2f}        {statistics.fmean(x[1] for x in a) * 100:+10.2f}               {statistics.fmean(x[2] for x in a) * 100:+10.2f}             {statistics.fmean(x[3] for x in a) * 100:6.2f}")

    # ---------------- placebo
    look("PLACEBO KXWTI candle pool: T1 and T2 (normal), identical rules")
    wti = {k: v for k, v in hist.items() if k[0] == "KXWTI"}
    evw = cell_events(wti)
    sw = summarize(evw, "T1 WTI candle cell")
    hrs = {}
    for e in evw:
        hrs[hhmm(e["close"])] = hrs.get(hhmm(e["close"]), 0) + 1
    print("  WTI qualifying events by close hour:", hrs, "| obs horizon h:", sorted({round((e['close'] - e['ts']) / 3600, 2) for e in evw}))
    r2w = t2(evw, rng, False, "T2 WTI normal")
    look("PLACEBO KXWTI: width check")
    width_check(wti, prints, rng, False, "T2 width WTI normal")
    look("PLACEBO KXWTI: lognormal LOO")
    evwl = cell_events(wti)
    t2(evwl, rng, True, "T2 WTI lognormal")

    # ---------------- T3
    look("T3a anatomy: every Brent candle event with a YES hit on a qualifying rung or the print within 1% of a qualifying strike")
    fits = {o["event"]: o for o in (wc["rows"] if wc else [])}
    print("  date  rung K  mid  NO ask  hit?  print  centre(mu, full ladder)  sigma  move (print-mu)/sigma   [event net]")
    n_anat = 0
    for e in ev1:
        pr = (prints.get(e["event"]) or {}).get("v")
        fz = fits.get(e["event"])
        flagged = []
        for r, n in zip(e["rows"], e["nets"]):
            near = pr is not None and abs(pr - r["K"]) / r["K"] < 0.01
            if r["pay"] == 1.0 or near:
                flagged.append((r, n, near))
        if flagged:
            n_anat += 1
            for r, n, near in flagged:
                print(f"  {e['day']}  {r['K']:g}  {mid_of(r):.1f}c  {(1 - r['yb']) * 100:.0f}c  {'YES HIT' if r['pay'] == 1.0 else 'no hit'}{' (print within 1% of K)' if near else ''}  "
                      f"{fmt(pr, '{:.2f}')}  {fmt(fz['mu'] if fz else None, '{:.2f}')}  {fmt(fz['sigma'] if fz else None, '{:.2f}')}  {fmt(fz['z'] if fz else None, '{:+.2f}')}   [{e['net']:+.1f}c, rung net {n:+.1f}c]")
    print(f"  events listed: {n_anat} of {len(ev1)}  (the 1% rule is $1 on a $100 price and the rung spacing is $0.5, so it lists nearly every event)")
    near = []
    for e in ev1:
        pr = (prints.get(e["event"]) or {}).get("v")
        fz = fits.get(e["event"])
        for r in e["rows"]:
            if pr is not None:
                near.append(((r["K"] - pr), (r["K"] - pr) / fz["sigma"] if fz else None, e["day"], r, fz))
    near.sort(key=lambda t: t[0])
    print("  the same rungs sorted by how close the print came to a hit (K - print, in $ and in fitted sigmas; negative = the print was above K = YES hit):")
    for d, dz, day, r, fz in near[:10]:
        print(f"    {day} K {r['K']:g} mid {mid_of(r):.1f}c  K-print {d:+.2f}$  = {fmt(dz, '{:+.2f}')} sigma  (full-ladder sigma {fmt(fz['sigma'] if fz else None, '{:.2f}')})")

    look("T3b stale quotes on the candle observations (flag A: no trade in the observation hour; flag B: quote identical to the previous candle)")
    fa_r = fb_r = nr = 0
    stale_events = 0
    have_field = 0
    for e in ev1:
        flagsA = []
        for r in e["rows"]:
            nr += 1
            if r["volh"] is not None:
                have_field += 1
            a = (r["volh"] or 0.0) == 0.0
            b = r["prev"] is not None and r["prev"] == (r["yb"], r["ya"])
            fa_r += a
            fb_r += b
            flagsA.append(a)
        if all(flagsA):
            stale_events += 1
    print(f"  field `volh` (volume of the observation hour) present on {have_field} of {nr} qualifying rungs; field `last` also carried (null = no trade that hour)")
    print(f"  qualifying rungs with NO trade in the observation hour (volh==0): {fa_r} of {nr}; quote identical to previous candle: {fb_r} of {nr}")
    print(f"  events where EVERY qualifying rung had no trade in its hour: {stale_events} of {len(ev1)}; events where AT LEAST ONE did: {sum(1 for e in ev1 if any((r['volh'] or 0) == 0 for r in e['rows']))} of {len(ev1)}")
    print(f"  pass bar (<=20% of events stale): {'PASS' if stale_events / max(1, len(ev1)) <= 0.20 else 'FAIL'}")
    tr = [n for e in ev1 for r, n in zip(e["rows"], e["nets"]) if (r["volh"] or 0) > 0]
    nt = [n for e in ev1 for r, n in zip(e["rows"], e["nets"]) if (r["volh"] or 0) == 0]
    print(f"  rung net, traded hour: n {len(tr)} mean {fmt(statistics.fmean(tr) if tr else None)}c; no-trade hour: n {len(nt)} mean {fmt(statistics.fmean(nt) if nt else None)}c (descriptive, rungs not independent)")
    vh = sorted((r["volh"] or 0.0) for e in ev1 for r in e["rows"])
    print(f"  observation-hour volume per qualifying rung (contracts): min {vh[0]:.1f} median {statistics.median(vh):.1f} max {vh[-1]:.1f}")

    look("T3c SIZE on recorded Brent frames: every recorded KXBRENTD event, rungs with mid 10-25c (no spread filter on the listing)")
    rb = {k: v for k, v in rec.items() if k[0] == "KXBRENTD"}
    sizes_last, sizes_h1 = [], []
    for (s, ev), ent in sorted(rb.items(), key=lambda kv: kv[1]["close"]):
        fl = max(ent["frames"], key=lambda f: f["ts"])
        f1 = min(ent["frames"], key=lambda f: abs((ent["close"] - f["ts"]) / 3600.0 - 1.0))
        pr = (prints.get(ev) or {}).get("v")
        print(f"  {ev[2:]} close {tstr(ent['close'])} print {fmt(pr, '{:.2f}')} frames in window {len(ent['frames'])}")
        for tag, fr, store in (("last-in-window", fl, sizes_last), ("nearest-1.0h", f1, sizes_h1)):
            h = (ent["close"] - fr["ts"]) / 3600.0
            rows = [r for r in fr["rows"] if 10.0 <= mid_of(r) < 25.0]
            items = []
            for r in sorted(rows, key=lambda r: r["K"]):
                sp = (r["ya"] - r["yb"]) * 100
                items.append(f"K{r['K']:g} mid{mid_of(r):.1f} bid{r['yb'] * 100:.0f}/ask{r['ya'] * 100:.0f} sp{sp:.0f} NOask{(1 - r['yb']) * 100:.0f}c size_NOask(=YES bid size){r['ybs']:.0f} YESask_size{r['yas']:.0f}{'' if r['pay'] is None else ' pay' + str(int(r['pay']))}")
                if sp <= MAX_SPREAD + 1e-9:
                    store.append(r["ybs"] or 0.0)
            print(f"    {tag} frame {tstr(fr['ts'])} (h {h:.2f}): {len(rows)} in-band rungs" + ("" if not items else ":"))
            for it in items:
                print("      " + it)
    for tag, st in (("last-in-window", sizes_last), ("nearest-1.0h", sizes_h1)):
        if st:
            st = sorted(st)
            print(f"  displayed NO-ask size on in-band rungs with spread<=5c, {tag}: n {len(st)} min {st[0]:.0f} median {statistics.median(st):.0f} max {st[-1]:.0f}; pass bar median>=100: {'PASS' if statistics.median(st) >= 100 else 'FAIL'}")
    # recorded events scored with the same rule (rows already printed in the T1 recorded block if no candle overlap)
    look("T1/T2 on ALL recorded Brent events (those also on candles are the same events), newest-in-window frame")
    ev_rec_all = cell_events(rb)
    summarize(ev_rec_all, "recorded Brent cell") if ev_rec_all else print("none")
    t2(ev_rec_all, rng, False, "T2 recorded Brent normal") if ev_rec_all else None
    wcr = width_check(rb, prints, rng, False, "T2 width recorded Brent normal") if rb else None

    look("timestamp sanity: median |mid-0.5| of Brent candle rungs by hours-to-close (a start-stamped candle would look settled at h=1)")
    for h in (3, 2, 1, 0):
        v = sanity.get(h, [])
        if v:
            print(f"  h={h}: n {len(v)} median |mid-0.5| {statistics.median(v):.3f}  share of rungs with mid <5c or >95c {np.mean(np.array(v) > 0.45):.3f}")

    print("\n================= SUMMARY")
    print(f"T1 candle cell: {len(ev1)} events / {len(dd)} days, net/day {s1['mean_day']:+.2f}c, t {fmt(s1['t'], '{:.2f}')}")
    if r2n:
        print(f"T2 Brent normal: edge_loo {r2n['mean_day']:+.2f}c by day, 90% event bootstrap [{r2n['ci'][0]:+.2f}, {r2n['ci'][1]:+.2f}], fraction>0 {r2n['frac']:.3f} -> {'supports' if r2n['passed'] else 'does not support'}")
    if r2l:
        print(f"T2 Brent lognormal: edge_loo {r2l['mean_day']:+.2f}c by day, [{r2l['ci'][0]:+.2f}, {r2l['ci'][1]:+.2f}], fraction>0 {r2l['frac']:.3f}")
    if wc:
        print(f"width: RMS z {wc['rms']:.3f} [{wc['ci'][0]:.3f}, {wc['ci'][1]:.3f}], mean |z| {wc['mean']:.3f}")
    if r2w:
        print(f"placebo WTI T2 normal: edge_loo {r2w['mean_day']:+.2f}c, [{r2w['ci'][0]:+.2f}, {r2w['ci'][1]:+.2f}], fraction>0 {r2w['frac']:.3f}")
    posthoc(hist, rec, brent, wti, ev1, ev1n, ev_m, evw, wc, prints, rng)
    print(f"\nLOOKS TAKEN IN THIS SCRIPT: {len(LOOKS)}")
    for i, l in enumerate(LOOKS, 1):
        print(f"  {i}. {l}")


if __name__ == "__main__":
    main()
