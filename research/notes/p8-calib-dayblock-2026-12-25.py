#!/usr/bin/env python3
"""P8 day-block audit of five scripts/calibration.py cells (YES side, taker net per contract).  READ-ONLY.

  python3 -I research/notes/p8-calib-dayblock-2026-12-25.py > research/notes/p8-calib-dayblock-2026-12-25.out.txt

Cells (ALL series, YES side): 2-6h 75-90, 2-6h 90-100, 6-24h 90-100, 6-24h 75-90, 72h+ 90-100.
Observations, cell definitions, the fee and the per-event clustering are imported UNCHANGED from
scripts/calibration.py (calibration.build_observations / make_cell / observe / HORIZONS / PRICES).  No account tool,
no network, nothing under data/ is written; only stdout.

Rules fixed BEFORE any outcome was joined to a price (they use only the recorded quotes and the cell label):
  settle day         UTC calendar date of min(scheduled close, earliest settle_ts of the event's in-cell rungs in
                     settled.json): an early-resolving market (the AAA state-gas 'LI'/'LD' ladders) counts on the day it
                     resolved, not on its scheduled close days later.  The date of the scheduled close is printed beside it.
  underlying         the frame record's `und`; where it is empty, the series (EIA crude stocks, Hormuz).
  representative rung  per event and cell, the in-cell rung whose mid is nearest the cell's midpoint (82.5 for 75-90,
                     95.0 for 90-100); ties -> smaller market id.  Uses mid only.
  null               the representative YES side wins with probability = its own ask `ya` (the recorded best ask).
  day shock null     Gaussian one-factor copula: event e wins iff sqrt(rho)*M_d + sqrt(1-rho)*eps_e < Phi^-1(ask_e),
                     M_d ~ N(0,1) independent across days, so every marginal is exactly the ask.  rho is NOT
                     estimable from these data, so it is swept (0, .1, .25, .5, .75, 1).  Exact via quadrature over
                     M_d per day and convolution across days (rho = 1: comonotone within a day, exact closed form).
  ladder fit         per event at the representative rung's frame: all 'greater' rungs of that event in that frame with
                     two-sided mid in [.03,.97] and spread <= 5c; need >= 4 anchors; P(YES at K) = 1 - Phi((K-c)/w)
                     fitted by least squares on mids (nested grid zoom); accepted if rms residual <= 3c.
  realised move      z = (settle print - c) / w, with the settle print from data/meta/settle_values.json.
"""
import bisect
import glob
import gzip
import json
import math
import pathlib
import random
import sys
import time

sys.dont_write_bytecode = True
ROOT = pathlib.Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import calibration as C  # noqa: E402  (unchanged cell definitions)

DATA = ROOT / "data"
SEED = 20261225
B = 20000
CELLS = (("2-6h", "75-90"), ("2-6h", "90-100"), ("6-24h", "90-100"), ("6-24h", "75-90"), ("72h+", "90-100"))
CELL_MID = {"75-90": 82.5, "90-100": 95.0}
RHOS = (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)
FAMILY = {"WTI": "crude", "BRENT": "crude", "EIACRUDE": "crude", "HORMUZ": "crude", "GOLD": "metals",
          "SILVER": "metals", "COPPER": "metals", "NG": "gas", "TTF": "gas", "AAAGAS": "retail", "AAADSL": "retail"}
POWER_Z = 1.645 + 0.842      # one-sided 5%, 80% power (the convention of LADDERFAIR-109)


# ------------------------------------------------------------------------------------------- numerics
def Phi(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def phi(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _betacf(a, b, x):
    tiny, qab, qap, qam = 1e-300, a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < 1e-14:
            break
    return h


def betainc(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_cdf(x, df):
    p = 0.5 * betainc(df / 2.0, 0.5, df / (df + x * x))
    return 1.0 - p if x > 0 else p


def t_ppf(p, df):
    lo, hi = -1e3, 1e3
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def pb_pmf(ps):
    """Exact Poisson-binomial pmf."""
    pmf = [1.0]
    for p in ps:
        nxt = [0.0] * (len(pmf) + 1)
        for k, v in enumerate(pmf):
            nxt[k] += v * (1.0 - p)
            nxt[k + 1] += v * p
        pmf = nxt
    return pmf


def convolve(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return out


def inv_phi(p):
    return C.inv_norm(min(max(p, 1e-12), 1.0 - 1e-12))


_GRID = [(-8.0 + 16.0 * i / 640.0) for i in range(641)]
_W = [phi(m) for m in _GRID]
_WS = sum(_W)
_W = [w / _WS for w in _W]


def day_pmf(ps, rho):
    """pmf of the wins among one day's events: Gaussian one-factor copula with common-shock correlation rho."""
    if rho <= 0.0:
        return pb_pmf(ps)
    if rho >= 1.0:                                  # comonotone: wins = #{e: p_e > U}
        q = sorted(ps)
        n = len(q)
        pmf = [0.0] * (n + 1)
        prev = 0.0
        for j, v in enumerate(q):                   # U in (prev, v): events j..n-1 win
            pmf[n - j] += v - prev
            prev = v
        pmf[0] += 1.0 - prev
        return pmf
    a = [inv_phi(p) for p in ps]
    sr, s1 = math.sqrt(rho), math.sqrt(1.0 - rho)
    tot = [0.0] * (len(ps) + 1)
    for m, w in zip(_GRID, _W):
        pm = pb_pmf([Phi((x - sr * m) / s1) for x in a])
        for k, v in enumerate(pm):
            tot[k] += w * v
    return tot


def null_pmf(day_ps, rho):
    pmf = [1.0]
    for d in sorted(day_ps):
        pmf = convolve(pmf, day_pmf(day_ps[d], rho))
    return pmf


def pmf_mean_var(pmf):
    m = sum(k * v for k, v in enumerate(pmf))
    return m, sum((k - m) ** 2 * v for k, v in enumerate(pmf))


def exact_mde(day_ps, rho, alpha=0.05, power=0.80):
    """Exact test 'wins >= k' at level <= alpha under the null (copula rho); the smallest uniform lift delta in every event's
    win probability (p -> min(p + delta, 1)) giving power >= `power`.  Returns (k_crit, tail_all_win, MEAN lift actually applied
    over the events after the cap at 1, or None)."""
    pm0 = null_pmf(day_ps, rho)
    n = len(pm0) - 1
    tails = [sum(pm0[k:]) for k in range(n + 1)]
    kc = next((k for k in range(n + 1) if tails[k] <= alpha), None)
    if kc is None:
        return None, tails[n], None

    def pw(delta):
        sh = {d: [min(p + delta, 1.0 - 1e-9) for p in v] for d, v in day_ps.items()}
        return sum(null_pmf(sh, rho)[kc:])
    if pw(1.0) < power:
        return kc, tails[n], None
    lo, hi = 0.0, 1.0
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        if pw(mid) >= power:
            hi = mid
        else:
            lo = mid
    allp = [p for v in day_ps.values() for p in v]
    return kc, tails[n], math.fsum(min(hi, 1.0 - p) for p in allp) / len(allp)      # mean lift actually applied


def mc_p(day_ps, rho, k_obs, reps, rng):
    ge = 0
    for _ in range(reps):
        w = 0
        for d in sorted(day_ps):
            m = rng.gauss(0, 1)
            for p in day_ps[d]:
                if math.sqrt(rho) * m + math.sqrt(1 - rho) * rng.gauss(0, 1) < inv_phi(p):
                    w += 1
        ge += w >= k_obs
    return ge / reps


# ------------------------------------------------------------------------------------------- data
def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def hhmm(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def load_frames():
    frames = {}
    for path in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            f = json.load(fh)
        if not f.get("ok"):
            continue
        rows = []
        for m in f.get("markets") or []:
            rows.append({k: m.get(k) for k in ("id", "event", "series", "close", "yb", "ya", "na", "fee", "strike", "und")})
        frames[float(f["ts"])] = rows
    return frames


def underlying(ev_markets):
    for m in ev_markets:
        if m.get("und"):
            return m["und"]
    s = ev_markets[0].get("series") or "?"
    if s.startswith("KXAAAGASCD"):
        return "AAAGAS-STATE:" + s[len("KXAAAGASCD"):]
    return "EIACRUDE" if s.startswith("KXEIACRUDE") else ("HORMUZ" if s.startswith("KXHORMUZ") else s)


def fit_ladder(rungs):
    """rungs [(K, mid, spread)] -> (c, w, rms, n_anchor) or None."""
    pts = [(k, mid) for k, mid, sp in rungs if 0.03 <= mid <= 0.97 and sp <= 0.05 + 1e-9]
    if len(pts) < 4:
        return None
    ks = [p[0] for p in pts]
    span = max(ks) - min(ks)
    if span <= 0:
        return None
    c0 = sum(ks) / len(ks)
    w0 = span / 2.0
    best = (1e99, c0, w0)
    c_lo, c_hi, w_lo, w_hi = min(ks) - span, max(ks) + span, span / 200.0, span * 4.0
    for _ in range(9):
        nc = 25
        cs = [c_lo + (c_hi - c_lo) * i / (nc - 1) for i in range(nc)]
        ws = [math.exp(math.log(w_lo) + (math.log(w_hi) - math.log(w_lo)) * i / (nc - 1)) for i in range(nc)]
        for c in cs:
            for w in ws:
                sse = math.fsum((1.0 - Phi((k - c) / w) - m) ** 2 for k, m in pts)
                if sse < best[0]:
                    best = (sse, c, w)
        _, cb, wb = best
        dc, lw = (c_hi - c_lo) / (nc - 1) * 2.0, (math.log(w_hi) - math.log(w_lo)) / (nc - 1) * 2.0
        c_lo, c_hi = cb - dc, cb + dc
        w_lo, w_hi = math.exp(math.log(wb) - lw), math.exp(math.log(wb) + lw)
    sse, c, w = best
    rms = math.sqrt(sse / len(pts))
    return (c, w, rms, len(pts)) if rms <= 0.03 else None


def ladder_z(frames, ts, event, v):
    rows = [m for m in frames[ts] if m["event"] == event]
    rungs = []
    for m in rows:
        st = m.get("strike") or {}
        yb, ya = m.get("yb"), m.get("ya")
        if st.get("type") != "greater" or st.get("floor") is None or yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        rungs.append((float(st["floor"]), (yb + ya) / 2.0, ya - yb))
    fit = fit_ladder(rungs)
    if fit is None or v is None:
        return None
    c, w, rms, na = fit
    return {"c": c, "w": w, "rms": rms, "na": na, "z": (v - c) / w}


def cluster_by(vals_by_event, key):
    """ratio estimator of the pooled event mean with clusters by key: (mean, se, G, N)."""
    evs = list(vals_by_event)
    n = len(evs)
    m = math.fsum(vals_by_event[e] for e in evs) / n
    g = {}
    for e in evs:
        g.setdefault(key[e], []).append(vals_by_event[e] - m)
    G = len(g)
    if G < 2:
        return m, None, G, n
    se = math.sqrt(G / (G - 1.0) * math.fsum(math.fsum(v) ** 2 for v in g.values())) / n
    return m, se, G, n


def pooled_boot(by_day, rng, reps=B):
    """by_day {day: [event values]}; resample days; pooled event-weighted mean. -> (lo, hi, distinct)."""
    days = sorted(by_day)
    sums = [math.fsum(by_day[d]) for d in days]
    cnt = [len(by_day[d]) for d in days]
    out, seen = [], set()
    G = len(days)
    for _ in range(reps):
        idx = [rng.randrange(G) for _ in range(G)]
        seen.add(tuple(sorted(idx)))
        out.append(sum(sums[i] for i in idx) / sum(cnt[i] for i in idx))
    out.sort()
    return out[int(0.05 * reps)], out[int(0.95 * reps) - 1], len(seen)


# ------------------------------------------------------------------------------------------- main
def main():
    out = print
    out("P8 day-block audit of calibration.py cells -- 2026-12-25 (read-only; stdout only)")
    obs, info = C.build_observations(DATA)
    frames = load_frames()
    fmap = {ts: {m["id"]: m for m in rows} for ts, rows in frames.items()}
    settled = C.rj(DATA / "meta" / "settled.json", {}) or {}
    outcomes, _ = C.binary_outcomes(settled)
    svals = C.rj(DATA / "meta" / "settle_values.json", {}) or {}
    latest = C.rj(ROOT / "research" / "calibration" / "latest.json", {}) or {}
    lcells = {(c["series"], c["horizon"], c["price"]): c for c in latest.get("cells", [])}
    out(f"frames {len(frames)} ({hhmm(min(frames))} to {hhmm(max(frames))}); observations {len(obs)}; "
        f"events {len({o['event'] for o in obs})}; calibration.py dropped {info['dropped']}")
    out(f"latest.json generated_ts frames_read {latest.get('meta', {}).get('frames_read')} vs {info['frames_read']} now; "
        f"last_ts {latest.get('meta', {}).get('last_ts')} vs {info['last_ts']}")

    ev_meta = {}                                     # event -> dict(und, family, close, day)
    by_ev_markets = {}
    for ts in sorted(frames):
        for m in frames[ts]:
            by_ev_markets.setdefault(m["event"], {})[m["id"]] = m
    for ev, ms in by_ev_markets.items():
        ml = list(ms.values())
        close = next((m["close"] for m in ml if m.get("close")), None)
        u = underlying(ml)
        ev_meta[ev] = {"und": u, "fam": FAMILY.get(u, "retail" if u.startswith("AAAGAS-STATE") else "other"), "close": close,
                       "day": day_of(close) if close else None, "series": ml[0].get("series")}

    results = {}
    for h, p in CELLS:
        label = f"ALL {h} {p}"
        out("\n" + "=" * 118 + f"\nCELL {label}  (YES side, taker net per contract, cents)\n" + "=" * 118)
        rows = [o for o in obs if o["horizon"] == h and o["price"] == p]
        cell = C.make_cell("ALL", h, p, rows)
        lc = lcells.get(("ALL", h, p))
        out(f"replicated from calibration.make_cell: obs {cell['n_obs']}, events {cell['n_events']}, hit {cell['hit']:.2f}, "
            f"YES net obs-weighted {cell['yes_net']:+.2f}, event-weighted {cell['yes_net_ev']:+.2f}, event-clustered t "
            f"{cell['yes_net_t']:.2f}, no-losing-event flag {cell['yes_no_losing_event']}")
        if lc:
            same = (lc["n_events"] == cell["n_events"] and abs(lc["yes_net_ev"] - cell["yes_net_ev"]) < 1e-9)
            out(f"  vs research/calibration/latest.json: events {lc['n_events']}, YES net/event {lc['yes_net_ev']:+.4f}, "
                f"t {lc['yes_net_t']:.2f} -> {'IDENTICAL' if same else 'DIFFERS'}")
        else:
            out("  (cell not in latest.json)")

        # ---- events
        byev = {}
        for o in rows:
            byev.setdefault(o["event"], []).append(o)
        ev_net, ev_rep, ev_anyloss = {}, {}, {}
        for ev, rs in byev.items():
            ev_net[ev] = math.fsum(r["yes_net"] for r in rs) / len(rs)
            rep = min(rs, key=lambda r: (abs(r["mid"] - CELL_MID[p]), r["id"]))    # rule: mid only, no outcome
            ev_rep[ev] = rep
            ev_anyloss[ev] = any(r["hit"] == 0.0 for r in rs)
        for ev, rep in ev_rep.items():                                          # sanity: ask/fee from the frame
            m = fmap[rep["ts"]][rep["id"]]
            fee = (m.get("fee") or [None, 1.0])
            mult = fee[1] if len(fee) > 1 and fee[1] is not None else 1.0
            net = (rep["hit"] - m["ya"] - C.fee_per_contract(m["ya"], mult)) * 100.0
            assert abs(net - rep["yes_net"]) < 1e-6, (ev, net, rep["yes_net"])
        evs = sorted(byev)
        first_settle = {e: min(outcomes[r["id"]][1] for r in byev[e]) for e in evs}
        day = {e: day_of(min(ev_meta[e]["close"], first_settle[e])) for e in evs}
        close_day = {e: ev_meta[e]["day"] for e in evs}
        und = {e: ev_meta[e]["und"] for e in evs}
        N = len(evs)
        days = sorted(set(day.values()))
        G = len(days)
        und_day = {e: (und[e], day[e]) for e in evs}
        out(f"\n(1) COUNTS: events {N}; distinct settle days (UTC date of min(close, first settle_ts)) {G}: {', '.join(days)}; distinct underlyings "
            f"{len(set(und.values()))} ({', '.join(sorted(set(und.values())))}); families {len({ev_meta[e]['fam'] for e in evs})}"
            f" ({', '.join(sorted({ev_meta[e]['fam'] for e in evs}))}); events per day {N / G:.1f}")
        # settle-identical duplicates (daily and weekly sharing one close and one print)
        sig = {}
        for e in evs:
            sig.setdefault((und[e], day[e], ev_meta[e]["close"], (svals.get(e) or {}).get("v")), []).append(e)
        out(f"    distinct (underlying, day) pairs {len(set(und_day.values()))}; distinct (underlying, close, settle print) "
            f"{len(sig)}  -> events that merely repeat another event's close and print: {N - len(sig)}")
        for k, v in sorted(sig.items(), key=lambda kv: str(kv[0])):
            if len(v) > 1:
                out(f"      same close+print: {', '.join(x.replace('K:', '') for x in v)}")
        per_day = {d: [e for e in evs if day[e] == d] for d in days}
        out(f"    distinct days by SCHEDULED close instead: {len({close_day[e] for e in evs})} "
            f"({', '.join(sorted({close_day[e] for e in evs}))}); events resolved more than 1 h before their scheduled close: "
            f"{sum(first_settle[e] < ev_meta[e]['close'] - 3600 for e in evs)}")
        hrs = sorted((first_settle[e] - ev_rep[e]["ts"]) / 3600.0 for e in evs)
        out(f"    hours from the decision frame (representative rung) to first settle_ts: min {hrs[0]:.1f}, median {hrs[len(hrs) // 2]:.1f}, "
            f"max {hrs[-1]:.1f}  (bucket label is hours to SCHEDULED close)")
        out("    events per day: " + ", ".join(f"{d} {len(per_day[d])}" for d in days) +
            f";  per day, distinct underlyings: " + ", ".join(f"{d} {len({und[e] for e in per_day[d]})}" for d in days))

        # ---- (2) net, cluster by day, bootstrap, per-day means, LOO
        m, se_day, g, n = cluster_by(ev_net, day)
        _, se_ud, gu, _ = cluster_by(ev_net, und_day)
        _, se_ev, _, _ = cluster_by(ev_net, {e: e for e in evs})
        dm = {d: math.fsum(ev_net[e] for e in per_day[d]) / len(per_day[d]) for d in days}
        dmean = math.fsum(dm.values()) / G
        dse = (math.sqrt(math.fsum((x - dmean) ** 2 for x in dm.values()) / (G - 1) / G) if G > 1 else None)
        out(f"\n(2) NET PER CONTRACT (event-weighted mean of rung nets, as calibration.py): mean {m:+.2f}c")
        out(f"    SE by event (script's)      {se_ev:.3f}c  t {m / se_ev:.2f}" if se_ev else "    SE by event: n/a")
        if se_ud:
            out(f"    SE cluster by (und, day)    {se_ud:.3f}c  ({gu} clusters)  t {m / se_ud:.2f}  [sensitivity]")
        if se_day:
            tq = t_ppf(0.95, G - 1)
            out(f"    SE cluster by DAY           {se_day:.3f}c  ({G} days)  t {m / se_day:.2f} on {G - 1} df "
                f"(one-sided p {1 - t_cdf(m / se_day, G - 1):.4f}); t-based 90% interval {m - tq * se_day:+.2f} to {m + tq * se_day:+.2f}")
        else:
            out(f"    SE cluster by DAY: cannot be computed with {G} day")
        if not any(ev_anyloss.values()):
            out("    NOTE: no event lost, so every SE/t above measures only the dispersion of the asks paid, not outcome risk; "
                "the null SE in (4) is the relevant scale.")
        out(f"    mean of the {G} day means {dmean:+.2f}c" + (f", SE sd/sqrt(G) {dse:.3f}c" if dse is not None else ""))
        rng = random.Random(SEED)
        lo, hi, dist = pooled_boot({d: [ev_net[e] for e in per_day[d]] for d in days}, rng)
        out(f"    day-block bootstrap (seed {SEED}, {B} resamples of days, pooled event mean): 90% interval {lo:+.2f} to {hi:+.2f}c; "
            f"{dist} distinct resampled day-multisets occurred (of {math.comb(2 * G - 1, G)} possible with {G} days)")
        mn = min(ev_net.values())
        out(f"    lowest single event mean net {mn:+.2f}c; events with any in-cell rung that lost: "
            f"{sum(ev_anyloss.values())} of {N}")
        out("    per-day means (event-weighted within the day):")
        out("      day         events  mean net(c)  mean rep ask(c)  rep wins/losses  events with an in-cell loser")
        for d in days:
            es = per_day[d]
            w_ = sum(ev_rep[e]["hit"] for e in es)
            out(f"      {d}  {len(es):5d}   {dm[d]:+9.2f}     {math.fsum(fmap[ev_rep[e]['ts']][ev_rep[e]['id']]['ya'] for e in es) / len(es) * 100:9.1f}"
                f"       {int(w_):3d} / {int(len(es) - w_):d}        {sum(ev_anyloss[e] for e in es)}")
        out("    leave-one-day-out pooled mean (c):")
        loo = []
        for d in days:
            rest = [ev_net[e] for e in evs if day[e] != d]
            loo.append(math.fsum(rest) / len(rest) if rest else float("nan"))
            out(f"      without {d}: {loo[-1]:+.2f}   (events left {len(rest)})")
        out(f"    range of LOO means {min(loo):+.2f} to {max(loo):+.2f}")

        # ---- (4) calibrated nulls
        asks = {e: fmap[ev_rep[e]["ts"]][ev_rep[e]["id"]]["ya"] for e in evs}
        wins = {e: int(ev_rep[e]["hit"]) for e in evs}
        k_obs = sum(wins.values())
        day_ps = {d: [asks[e] for e in per_day[d]] for d in days}
        ps = [asks[e] for e in evs]
        pmf0 = pb_pmf(ps)
        out(f"\n(4) CALIBRATED NULL: one representative rung per event (nearest mid {CELL_MID[p]} in the cell), YES at its own ask")
        out(f"    events {N}, rep wins {k_obs}, rep losses {N - k_obs}; mean rep ask {math.fsum(ps) / N * 100:.1f}c; expected wins under null "
            f"{math.fsum(ps):.2f}; null sd of wins (independent) {math.sqrt(math.fsum(q * (1 - q) for q in ps)):.2f}")
        rep_net = math.fsum((wins[e] - asks[e]) * 100.0 - C.fee_per_contract(asks[e],
                  ((fmap[ev_rep[e]['ts']][ev_rep[e]['id']].get('fee') or [0, 1.0])[1] or 1.0)) * 100.0 for e in evs) / N
        out(f"    representative-rung mean net {rep_net:+.2f}c (the cell mean above uses every in-cell rung)")
        out(f"    exact Poisson-binomial P(wins >= {k_obs}) , events independent (rho 0): {sum(pmf0[k_obs:]):.4f}")
        out("    day-level common shock (Gaussian copula, exact by quadrature; rho is a sensitivity label, NOT estimated):")
        max_gain_c = math.fsum((1.0 - asks[e]) * 100.0 for e in evs) / N
        out("      rho    P(wins >= obs)  null sd of wins  null SE pooled mean net(c)  k for 5% test  P(all N win|null)  exact MDE, 80% power (c)")
        mde = {}
        for rho in RHOS:
            pm = null_pmf(day_ps, rho)
            pv = sum(pm[k_obs:])
            mean_w, var_w = pmf_mean_var(pm)
            se_null = 100.0 * math.sqrt(var_w) / N
            kc, tail_all, dl = exact_mde(day_ps, rho)
            mde[rho] = dl
            kc_s = f"{kc}/{N}" if kc is not None else "none"
            dl_s = f"{dl * 100:7.1f}  ({dl * 100 / max_gain_c:3.0%} of the all-win ceiling)" if dl is not None else "  none: 80% power unreachable even at win prob 1"
            out(f"      {rho:4.2f}   {pv:12.4f}   {math.sqrt(var_w):13.2f}   {se_null:20.2f}      {kc_s:>9s}      {tail_all:12.4f}        {dl_s}")
        out("      (exact MDE = mean rise in the win probability over each event's own ask, in cents of gross edge per contract (a uniform "
            "lift capped at 1), that an exact one-sided 5% test on the win count detects with 80% power; 'none' = even all-wins cannot reach 5%.)")
        mc_rng = random.Random(SEED + 1)
        mcp = mc_p(day_ps, 0.5, k_obs, 20000, mc_rng)
        out(f"    check: Monte-Carlo (seed {SEED + 1}, 20000 draws) P(wins >= obs) at rho 0.5 = {mcp:.4f} vs quadrature "
            f"{sum(null_pmf(day_ps, 0.5)[k_obs:]):.4f}")
        max_gain = math.fsum((1.0 - asks[e]) * 100.0 for e in evs) / N
        out(f"    ceiling: if every event won, the mean gross gain per contract would be {max_gain:.2f}c (before fee); "
            f"that is the largest edge this cell can show")
        out(f"    -> at rho 0 the 80%-power MDE is {'UNREACHABLE (even 100% wins gives p > 5%)' if mde[0.0] is None else f'{mde[0.0] * 100:.1f}c'} "
            f"against an all-win ceiling of {max_gain:.2f}c")

        # ---- (5) per-day outcomes and realised move
        out("\n(5) PER DAY: events, rep wins/losses, realised move of the underlying in units of the ladder's own implied sd")
        out("    method: ladder fit at the representative rung's frame (see docstring); z = (settle print - fitted centre c)/fitted w;")
        out("    a calibrated ladder has z ~ N(0,1): mean 0, rms 1.  rms < 1 means the day moved LESS than the ladder priced.")
        zrows = {}
        miss = {"no_fit": 0, "no_value": 0}
        for e in evs:
            v = (svals.get(e) or {}).get("v")
            if v is None:
                miss["no_value"] += 1
                continue
            r = ladder_z(frames, ev_rep[e]["ts"], e, v)
            if r is None:
                miss["no_fit"] += 1
                continue
            zrows[e] = r
        out(f"    fitted {len(zrows)} of {N} events (no settle print {miss['no_value']}, ladder fit failed or < 4 anchors {miss['no_fit']})")
        out("      day         events fitted  rep W/L   mean z   rms z    z by event (underlying: z)")
        for d in days:
            es = per_day[d]
            zs = [(und[e], zrows[e]["z"]) for e in es if e in zrows]
            w_ = sum(wins[e] for e in es)
            if zs:
                mz = math.fsum(z for _, z in zs) / len(zs)
                rz = math.sqrt(math.fsum(z * z for _, z in zs) / len(zs))
                out(f"      {d}  {len(es):4d}   {len(zs):4d}      {w_:3d}/{len(es) - w_:<3d}  {mz:+7.2f}  {rz:6.2f}    "
                    + ", ".join(f"{u}:{z:+.1f}" for u, z in sorted(zs)))
            else:
                out(f"      {d}  {len(es):4d}   {len(zs):4d}      {w_:3d}/{len(es) - w_:<3d}      n/a     n/a    (no ladder of this day fits)")
        fe = [e for e in evs if e in zrows]
        if len(fe) < 3:
            out("    too few fitted ladders (< 3) for a pooled statement")
        if len(fe) >= 3:
            zv = {e: zrows[e]["z"] for e in fe}
            z2 = {e: zrows[e]["z"] ** 2 for e in fe}
            mz, sez, gz, nz = cluster_by(zv, day)
            rms = math.sqrt(math.fsum(z2.values()) / len(fe))
            rb = random.Random(SEED + 2)
            dd = sorted({day[e] for e in fe})
            s2 = {d: [z2[e] for e in fe if day[e] == d] for d in dd}
            lo2, hi2, _ = pooled_boot(s2, rb)
            mg = sorted(((svals[e]["v"] - float((fmap[ev_rep[e]["ts"]][ev_rep[e]["id"]].get("strike") or {}).get("floor") or 0.0)) / zrows[e]["w"])
                        for e in fe)
            out(f"    cushion of the representative rung at settle, (settle print - strike)/w, over fitted events: min {mg[0]:+.2f}, "
                f"median {mg[len(mg) // 2]:+.2f}, max {mg[-1]:+.2f}; events with cushion < 0.5 sd: {sum(x < 0.5 for x in mg)} of {len(mg)}; "
                f"< 0 (a loss): {sum(x < 0 for x in mg)}")
            loo_rms = []
            for d in sorted({day[e] for e in fe}):
                rest = [z2[e] for e in fe if day[e] != d]
                if rest:
                    loo_rms.append((d, math.sqrt(math.fsum(rest) / len(rest)), len(rest)))
            out("    rms z leaving one day out: " + ", ".join(f"without {d}: {r:.2f} (n {n_})" for d, r, n_ in loo_rms))
            out(f"    pooled over fitted events: mean z {mz:+.2f} (day-cluster SE {sez:.2f})" if sez else f"    pooled mean z {mz:+.2f}",
                end="")
            out(f"; rms z {rms:.2f} with day-bootstrap 90% interval {math.sqrt(lo2):.2f} to {math.sqrt(hi2):.2f}; "
                f"share of events with |z|<1: {sum(abs(zz) < 1 for zz in zv.values())}/{len(fe)}")
            # did the representative favourite win because it was in the money at the decision frame or because of the move?
            pfit = {}
            for e in fe:
                kk = float((fmap[ev_rep[e]["ts"]][ev_rep[e]["id"]].get("strike") or {}).get("floor") or 0.0)
                pfit[e] = 1.0 - Phi((kk - zrows[e]["c"]) / zrows[e]["w"])
            out(f"    price-only check (no outcome): over the {len(fe)} fitted events the ladder's own smooth fit gives the rep rung a win "
                f"probability of {math.fsum(pfit.values()) / len(fe) * 100:.1f}c vs mean ask {math.fsum(asks[e] for e in fe) / len(fe) * 100:.1f}c "
                f"(fit - ask {math.fsum(pfit[e] - asks[e] for e in fe) / len(fe) * 100:+.2f}c; the fee is {math.fsum(C.fee_per_contract(asks[e]) for e in fe) / len(fe) * 100:.2f}c)")
            out("    fitted-event detail (rep rung K, ladder centre c, width w, settle v, z, win):")
            for e in fe:
                rep = ev_rep[e]
                st = (fmap[rep["ts"]][rep["id"]].get("strike") or {})
                out(f"      {e.replace('K:', ''):26s} {day[e]} frame {hhmm(rep['ts'])} K {st.get('floor')} c {zrows[e]['c']:.4g} "
                    f"w {zrows[e]['w']:.3g} v {svals[e]['v']} z {zrows[e]['z']:+.2f} ask {asks[e] * 100:.0f}c win {wins[e]} "
                    f"(anchors {zrows[e]['na']}, rms {zrows[e]['rms'] * 100:.1f}c)")
        results[(h, p)] = {"N": N, "G": G, "k": k_obs, "pmf0": sum(pmf0[k_obs:]), "m": m, "se_day": se_day,
                           "sum_net": math.fsum(ev_net.values())}

    # ---------------------------------------------------------------- control: all ladders of the same series at 4h and 12h
    out("\n" + "=" * 118 + "\nCONTROL for (5): realised move of EVERY ladder (not only the cell's favourites) of the same series, "
        "fitted at the frame nearest the horizon target\n" + "=" * 118)
    ser = {o["series"] for o in obs if (o["horizon"], o["price"]) in set(CELLS)}
    ser_in_cells = set()
    for h, p in CELLS:
        ser_in_cells |= {o["series"] for o in obs if o["horizon"] == h and o["price"] == p}
    ts_sorted = sorted(frames)
    for hl, target in (("4h", 4.0), ("12h", 12.0)):
        zs_by_day = {}
        n_ev = n_fit = 0
        for ev, em in sorted(ev_meta.items()):
            if em["series"] not in ser_in_cells or em["close"] is None or ev not in svals:
                continue
            n_ev += 1
            goal = em["close"] - target * 3600.0
            i = bisect.bisect_left(ts_sorted, goal)
            cand = [t for t in ts_sorted[max(0, i - 1):i + 1] if t < em["close"] and abs(t - goal) <= 1.5 * 3600.0]
            if not cand:
                continue
            t = min(cand, key=lambda x: abs(x - goal))
            r = ladder_z(frames, t, ev, svals[ev]["v"])
            if r is None:
                continue
            n_fit += 1
            zs_by_day.setdefault(em["day"], []).append((em["und"], r["z"]))
        allz = [z for v in zs_by_day.values() for _, z in v]
        out(f"\n  lead {hl}: events of the cells' series with a settle print {n_ev}, fitted {n_fit}")
        if allz:
            out(f"    all fitted: mean z {math.fsum(allz) / len(allz):+.2f}, rms z {math.sqrt(math.fsum(z * z for z in allz) / len(allz)):.2f}")
        for d in sorted(zs_by_day):
            zz = [z for _, z in zs_by_day[d]]
            out(f"    {d}: n {len(zz):2d}  mean z {math.fsum(zz) / len(zz):+6.2f}  rms z {math.sqrt(math.fsum(z * z for z in zz) / len(zz)):5.2f}")
        if len(zs_by_day) >= 2 and allz:
            out("    rms z leaving one day out: " + ", ".join(
                f"without {d}: {math.sqrt(math.fsum(z * z for dd, v in zs_by_day.items() if dd != d for _, z in v) / sum(len(v) for dd, v in zs_by_day.items() if dd != d)):.2f}"
                for d in sorted(zs_by_day)))
            rb = random.Random(SEED + 3)
            lo2, hi2, _ = pooled_boot({d: [z * z for _, z in v] for d, v in zs_by_day.items()}, rb)
            out(f"    day-bootstrap 90% interval of rms z: {math.sqrt(lo2):.2f} to {math.sqrt(hi2):.2f} over {len(zs_by_day)} days "
                f"(calibrated ladder: rms 1)")

    # ---------------------------------------------------------------- (6) one-sided books dropped
    out("\n" + "=" * 118 + "\n(6) SELECTION: markets dropped because no two-sided YES quote existed in the horizon bucket\n" + "=" * 118)
    out("    Replicates calibration.build_observations' slot logic (frame counts if ts < close and ts < settle_ts; slot = "
        "(market, horizon bucket); kept if any frame of the bucket is two-sided, via calibration.observe).")
    slots, best_ts, onesided_pick = set(), set(), {}
    meta_m = {}
    for ts in sorted(frames):
        for m in frames[ts]:
            mid = m["id"]
            if mid not in outcomes or not m.get("close"):
                continue
            if ts >= m["close"] or ts >= outcomes[mid][1]:
                continue
            hours = (m["close"] - ts) / 3600.0
            lab, target = C.horizon_of(hours)
            key = (mid, lab)
            slots.add(key)
            meta_m[mid] = m
            if C.observe(m, 0.0) is not None:
                best_ts.add(key)
            else:
                d_ = abs(hours - target)
                if key not in onesided_pick or d_ < onesided_pick[key][0]:
                    onesided_pick[key] = (d_, ts, m)
    dropped = sorted(slots - best_ts)
    out(f"    my dropped slots (all series, all horizons): {len(dropped)}  vs calibration.py info['dropped']"
        f"['one_sided_or_missing_quote'] {info['dropped']['one_sided_or_missing_quote']} -> "
        f"{'MATCH' if len(dropped) == info['dropped']['one_sided_or_missing_quote'] else 'MISMATCH'}")
    kept = best_ts
    for h in ("2-6h", "6-24h", "72h+"):
        sers = set()
        for hh, p in CELLS:
            if hh == h:
                sers |= {o["series"] for o in obs if o["horizon"] == h and o["price"] == p}
        d_h = [k for k in dropped if k[1] == h and meta_m[k[0]].get("series") in sers]
        k_h = [k for k in kept if k[1] == h and meta_m[k[0]].get("series") in sers]
        out(f"\n  horizon {h}: series in the cells' events: {', '.join(sorted(s.replace('KX', '') for s in sers))}")
        out(f"    market-slots kept (two-sided) {len(k_h)}, dropped {len(d_h)}")
        cat = {}
        for k in d_h:
            _, ts_, m = onesided_pick[k]
            yb, ya = m.get("yb"), m.get("ya")
            has_b = yb is not None and yb > 0.0
            has_a = ya is not None and ya < 1.0
            if has_b and not has_a:
                lvl = "bid>=90" if yb >= 0.90 else ("bid 75-90" if yb >= 0.75 else "bid<75")
                c_ = "no ask, " + lvl
            elif has_a and not has_b:
                lvl = "ask>=90" if ya >= 0.90 else ("ask 75-90" if ya >= 0.75 else "ask<75")
                c_ = "no bid, " + lvl
            elif not has_a and not has_b:
                c_ = "no quote either side"
            else:
                c_ = "crossed/locked"
            pay = outcomes[k[0]][0]
            cat.setdefault(c_, [0, 0])[int(pay)] += 1
        out("    quote state at the frame nearest the bucket target      resolved NO  resolved YES")
        for c_, (n0, n1) in sorted(cat.items()):
            out(f"      {c_:50s} {n0:8d} {n1:12d}")
        # events whose every in-cell favourite rung was dropped
        evs_drop = {meta_m[k[0]]["event"] for k in d_h}
        out(f"    distinct events with >=1 dropped market in this horizon: {len(evs_drop)}; of which also in a cell here: "
            f"{len(evs_drop & {o['event'] for o in obs if o['horizon'] == h and (h, o['price']) in set(CELLS)})}")
        # the only mechanism that hides a LOSING favourite: no ask, high bid, resolved NO
        hidden = [k for k in d_h if (onesided_pick[k][2].get('yb') or 0) >= 0.75 and (onesided_pick[k][2].get('ya') is None or onesided_pick[k][2]['ya'] >= 1.0)
                  and outcomes[k[0]][0] == 0.0]
        out(f"    dropped, no ask and bid >= 75c, resolved NO (a favourite that lost but could not be bought): {len(hidden)}")
        for k in hidden[:10]:
            m = onesided_pick[k][2]
            out(f"      {k[0]} bid {m.get('yb')} close {hhmm(m['close'])}")
    out("\n  ALL series (the cells are 'ALL'): dropped slots by horizon and quote state / outcome")
    for h in ("2-6h", "6-24h", "72h+"):
        cat = {}
        for k in dropped:
            if k[1] != h:
                continue
            m = onesided_pick[k][2]
            yb, ya = m.get("yb"), m.get("ya")
            has_b, has_a = (yb is not None and yb > 0.0), (ya is not None and ya < 1.0)
            c_ = ("bid, no ask" if has_b and not has_a else "ask, no bid" if has_a and not has_b else "neither" if not has_a else "crossed")
            cat.setdefault(c_, [0, 0])[int(outcomes[k[0]][0])] += 1
        out(f"    {h}: kept {sum(1 for k in kept if k[1] == h)}, dropped {sum(v[0] + v[1] for v in cat.values())}: "
            + "; ".join(f"{c_}: {v[0]} NO / {v[1]} YES" for c_, v in sorted(cat.items())))
    out("\n  WHAT-IF for each cell (price band by ASK, which is an upper bound on the unobservable mid of a market with no bid): every dropped "
        "market with no bid, quoted ask inside the cell's band, added as its own event bought at that ask, held to settlement")
    for h, p in CELLS:
        lo_, hi_ = {"75-90": (75.0, 90.0), "90-100": (90.0, 101.0)}[p]
        add = []
        for k in dropped:
            m = onesided_pick[k][2]
            ya, yb = m.get("ya"), m.get("yb")
            if k[1] == h and ya is not None and ya < 1.0 and not (yb or 0) > 0 and lo_ <= ya * 100.0 < hi_:
                fee = (m.get("fee") or [None, 1.0])
                mult = fee[1] if len(fee) > 1 and fee[1] is not None else 1.0
                add.append((k[0], ya, outcomes[k[0]][0], (outcomes[k[0]][0] - ya - C.fee_per_contract(ya, mult)) * 100.0))
        r = results[(h, p)]
        if not add:
            out(f"    ALL {h} {p}: none (0 markets): the cell is unchanged")
            continue
        newm = (r["sum_net"] + math.fsum(a[3] for a in add)) / (r["N"] + len(add))
        out(f"    ALL {h} {p}: {len(add)} market(s), {int(sum(a[2] for a in add))} resolved YES / {int(len(add) - sum(a[2] for a in add))} NO; "
            f"mean net {r['m']:+.2f}c over {r['N']} events -> {newm:+.2f}c over {r['N'] + len(add)} if they counted as events; "
            + ", ".join(f"{a[0].replace('K:', '')} ask {a[1]} -> {'YES' if a[2] else 'NO'}" for a in add))
    out("\n  every dropped slot (any horizon above) with a quoted ask >= 75c and no bid, i.e. a YES favourite price with no resting bid:")
    for k in dropped:
        m = onesided_pick[k][2]
        if k[1] in ("2-6h", "6-24h", "72h+") and (m.get("ya") or 0) >= 0.75 and (m.get("ya") or 1) < 1.0 and not (m.get("yb") or 0) > 0:
            out(f"      {k[0]} {k[1]} ask {m.get('ya')} resolved {'YES' if outcomes[k[0]][0] else 'NO'} (frame {hhmm(onesided_pick[k][1])}, close {hhmm(m['close'])})")
    cl = {}
    for ts in frames:
        for m in frames[ts]:
            if m.get("close") and m["close"] < info["last_ts"] and m.get("series") in ser_in_cells:
                cl[m["id"]] = m["series"]
    no_res = [i for i in cl if i not in outcomes]
    out(f"\n  closed recorded markets of the cells' series: {len(cl)}; without a result in settled.json: {len(no_res)} (never measured at all)")
    cnt = {}
    for i in no_res:
        cnt[cl[i]] = cnt.get(cl[i], 0) + 1
    out("    by series: " + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())))
    pend = (C.rj(DATA / "meta" / "outcomes_pending.json", {}) or {}).get("ids", {})
    out(f"    of these, listed in data/meta/outcomes_pending.json: {sum(i in pend for i in no_res)}")
    for i in sorted(no_res)[:30]:
        mm = meta_m.get(i) or next((m for ts in frames for m in frames[ts] if m['id'] == i), None)
        out(f"      {i} close {hhmm(mm['close']) if mm and mm.get('close') else '?'}")
    out("\nDONE")


if __name__ == "__main__":
    main()
