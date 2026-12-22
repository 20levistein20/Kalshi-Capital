"""SPREADMR-205 part 2: strictly out-of-sample walk-forward replay of an Engle-Granger z-score rule on the three
pre-declared pairs, with the paper broker's cost (12 bps taker per fill per leg; maker is NOT available, the broker
rejects post-only on perps: engine/broker.py line 219) plus each leg's measured spread.
Parameters were fixed before the first run and are not tuned: window <= 480 consecutive hourly rows ending at the decision
bar (no look-ahead), min 96 consecutive steps, hedge ratio and OU fit re-estimated every bar from that window only,
frozen at entry; z_in in {1.5, 2.0, 2.5} (2.0 is the primary, 1.5 and 2.5 are sensitivity only), z_out 0.4, stop |z| 4.5
against, time stop min(3 half-lives, 336 h), no entries Fri 16:00 UTC to Sun 24:00, flat at Fri 20:00, 8 h cooldown after a
stop; screens b<0, t<=-1.0, half-life 3-300 h, hedge ratio 0.2-5.
Fill lag L=0 is the optimistic fill at the signal bar's close, L=1 is one hour later (the slow tick fills within 30 min of
the bar, so L=1 is conservative and L=0 is not reachable in practice; both printed).
Run from the repo root:  python3 -I research/notes/spreadmr-205-replay.py"""
import importlib.util, os, sys, math, time
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c205", os.path.join(here, "spreadmr-205-common.py"))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)

W, MINSTEPS, Z_OUT, Z_STOP, HL_LO, HL_HI, T_MAX = 480, 96, 0.4, 4.5, 3.0, 300.0, -1.0
cand, bars, tape, cfg = C.load()
assert cfg["perps"]["fees"]["taker_bps"] == 12.0
SPR = {}
for nm in ["PLATINUM", "PALLADIUM", "GOLD", "COPPER", "ALUMINUM"]:
    bs, nb, tsp, nt = C.median_spread_bps(bars, tape, nm)
    SPR[nm] = max(bs, tsp)


def dow_hr(ts):
    days = ts // 86400
    return int((days + 3) % 7), int((ts % 86400) // 3600)     # Mon=0 .. Sun=6, UTC hour


def no_entry(dec):
    d, h = dow_hr(dec)
    return (d == 4 and h >= 16) or d in (5, 6)


def must_flat(dec):
    d, h = dow_hr(dec)
    return (d == 4 and h >= 20) or d in (5, 6)


def fit_at(ts, la, lb, i):
    lo = max(0, i - W + 1)
    c, beta = C.ols(lb[lo:i + 1], la[lo:i + 1])
    x = la[lo:i + 1] - beta * lb[lo:i + 1] - c
    m = np.diff(ts[lo:i + 1]) == 3600
    if m.sum() < MINSTEPS:
        return None
    a, b, t, s = C.ar1(x[:-1][m], np.diff(x)[m])
    ou = C.ou_from_ar1(a, b, s)
    if ou is None or not (t <= T_MAX) or not (HL_LO <= ou[2] <= HL_HI) or not (0.2 <= beta <= 5.0) or not ou[1] > 0:
        return None
    mu, sd, hl = ou
    return dict(c=c, beta=beta, mu=mu, sd=sd, hl=hl, t=t, z=(x[-1] - mu) / sd)


def replay(ts, la, lb, z_in, L, spa, spb, want_log=False):
    n = len(ts)
    pos = None
    trades = []
    cool_until = -1
    nfit = nsig = 0
    for i in range(MINSTEPS, n):
        dec = ts[i] + 3600
        if pos is None:
            if no_entry(dec) or ts[i] < cool_until:
                continue
            f = fit_at(ts, la, lb, i)
            if f is None:
                continue
            nfit += 1
            if abs(f["z"]) >= z_in and abs(f["z"]) < Z_STOP:
                nsig += 1
                j = i + L
                if j >= n or ts[j] - ts[i] != L * 3600:
                    continue
                side = 1 if f["z"] < 0 else -1          # long a / short beta*b when the residual is low
                pos = dict(side=side, i=i, j=j, f=f, ea=la[j], eb=lb[j], ets=ts[j], hold_limit=min(3 * f["hl"], 336.0))
        else:
            f = pos["f"]
            x = la[i] - f["beta"] * lb[i] - f["c"]
            z = (x - f["mu"]) / f["sd"]
            held = (ts[i] - ts[pos["i"]]) / 3600.0
            reason = None
            if pos["side"] * z >= -Z_OUT:
                reason = "revert"
            elif -pos["side"] * z >= 0 and abs(z) >= Z_STOP:
                reason = "stop"
            elif held >= pos["hold_limit"]:
                reason = "time"
            elif must_flat(dec) or (i + 1 < n and ts[i + 1] - ts[i] != 3600):
                reason = "flat"
            if reason is None and i == n - 1:
                reason = "OPEN"
            if reason:
                j = i + L
                if reason == "OPEN" or j >= n or ts[j] - ts[i] != L * 3600:
                    if reason != "OPEN":
                        j = i                      # gap right after the signal: exit at the signal bar
                    else:
                        trades.append(dict(open=True, ets=pos["ets"], side=pos["side"], z0=f["z"]))
                        pos = None
                        continue
                g = pos["side"] * ((la[j] - pos["ea"]) - f["beta"] * (lb[j] - pos["eb"])) * 1e4
                cost = 2 * C.TAKER_BPS * (1 + f["beta"]) + spa + f["beta"] * spb
                trades.append(dict(open=False, ets=pos["ets"], xts=ts[j], side=pos["side"], z0=f["z"], beta=f["beta"],
                                   hl=f["hl"], sd_bps=f["sd"] * 1e4, gross=g, cost=cost, net=g - cost, reason=reason,
                                   hold=(ts[j] - pos["ets"]) / 3600.0))
                if reason == "stop":
                    cool_until = ts[i] + 8 * 3600
                pos = None
    return trades, nfit, nsig


def episodes(trs):
    ids, e, last = [], -1, None
    for t in sorted(trs, key=lambda r: r["ets"]):
        if last is None or t["ets"] - last > 24 * 3600:
            e += 1
        ids.append(e)
        last = t["xts"]
    return ids


def summarize(tag, trs, rng):
    cl = [t for t in trs if not t["open"]]
    op = [t for t in trs if t["open"]]
    if not cl:
        print("  %-26s 0 closed trades (%d open)" % (tag, len(op)))
        return None
    cl = sorted(cl, key=lambda r: r["ets"])
    ids = episodes(cl)
    net = np.array([t["net"] for t in cl]); gr = np.array([t["gross"] for t in cl])
    st = C.trade_stats(net, ids, rng, B=4000)
    print("  %-26s n %2d  episodes %2d  gross %7.1f  cost %5.1f  NET mean %7.1f  [95%% cluster CI %7.1f, %7.1f; 5%% one-sided lb %7.1f]  wins %d/%d  open %d" % (
        tag, len(cl), len(set(ids)), gr.mean(), np.mean([t["cost"] for t in cl]), st[0], st[1], st[2], st[3], int((net > 0).sum()), len(cl), len(op)))
    return cl, ids, st


rng = np.random.default_rng(2050)
allres = {}
for a, b in C.PAIRS:
    ts, la, lb, va, vb = C.pair_grid(cand, a, b)
    print("\n" + "=" * 110)
    print("PAIR %s / %s  (%d rows %s .. %s)  spreads used: %s %.2f bps, %s %.2f bps" % (
        a, b, len(ts), C.FMT(ts[0]), C.FMT(ts[-1]), a, SPR[a], b, SPR[b]))
    first = None
    for L in (0, 1):
        for z_in in (1.5, 2.0, 2.5):
            trs, nfit, nsig = replay(ts, la, lb, z_in, L, SPR[a], SPR[b])
            tag = "z_in %.1f lag %d" % (z_in, L)
            r = summarize(tag, trs, rng)
            allres[(a, b, z_in, L)] = (trs, r)
            if z_in == 2.0 and L == 1:
                print("     (primary cell: %d bars with a usable fit, %d with |z|>=2)" % (nfit, nsig))
    # trade list for the primary cell
    trs, r = allres[(a, b, 2.0, 1)]
    for t in sorted(trs, key=lambda r: r["ets"]):
        if t["open"]:
            print("     OPEN since %s side %+d z0 %.2f" % (C.FMT(t["ets"]), t["side"], t["z0"]))
        else:
            print("     %s -> %s %s %+d z0 %+.2f beta %.2f hl %.1f sd %.0f  held %.0f h  gross %7.1f cost %5.1f net %7.1f" % (
                C.FMT(t["ets"]), C.FMT(t["xts"]), t["reason"].ljust(6), t["side"], t["z0"], t["beta"], t["hl"], t["sd_bps"], t["hold"], t["gross"], t["cost"], t["net"]))
    # in-sample OU implied gross at |z|=2 for the same fit (the number the OU model promises)
    cc, beta, xr = C.eg_series(la, lb)
    m = np.diff(ts) == 3600
    aa, bb, tt, ss = C.ar1(xr[:-1][m], np.diff(xr)[m]); ou = C.ou_from_ar1(aa, bb, ss)
    print("  in-sample OU promise at |z| 2.0 -> 0.4: %.0f bps gross vs primary-cell OOS gross above (full-sample EG beta %.2f sd %.0f bps hl %.1f h)" % (
        (2.0 - Z_OUT) * ou[1] * 1e4, beta, ou[1] * 1e4, ou[2]))

# ---------------------------------------------------------------- null: wild bootstrap of the primary pair (Pt/Pd), primary cell
a, b = C.PAIRS[0]
ts, la, lb, va, vb = C.pair_grid(cand, a, b)
trs, r = allres[(a, b, 2.0, 1)]
obs = [t for t in trs if not t["open"]]
obs_sum = sum(t["net"] for t in obs); obs_mean = np.mean([t["net"] for t in obs]) if obs else float("nan")
print("\n" + "=" * 110)
print("NULL for %s/%s primary cell (z_in 2.0, lag 1): common-sign wild bootstrap of both legs' hourly steps (no cointegration)" % (a, b))
da, db = np.diff(la), np.diff(lb)
rngn = np.random.default_rng(20500)
BN = 250
sums, means, ns = [], [], []
t0 = time.time()
for k in range(BN):
    e = rngn.choice([-1.0, 1.0], size=len(da))
    LA = np.concatenate([[la[0]], la[0] + np.cumsum(e * da)]); LB = np.concatenate([[lb[0]], lb[0] + np.cumsum(e * db)])
    tr, _, _ = replay(ts, LA, LB, 2.0, 1, SPR[a], SPR[b])
    cl = [t for t in tr if not t["open"]]
    ns.append(len(cl)); sums.append(sum(t["net"] for t in cl)); means.append(np.mean([t["net"] for t in cl]) if cl else np.nan)
ns, sums, means = np.array(ns), np.array(sums), np.array(means)
print("  %d draws in %.0f s. trades per draw: mean %.2f, P(0 trades) %.2f. Null mean net per trade (draws with trades): %.1f bps; null sum of net: mean %.1f" % (
    BN, time.time() - t0, ns.mean(), float((ns == 0).mean()), np.nanmean(means), sums.mean()))
print("  observed: n %d, mean net %.1f, sum %.1f.  P(null sum >= observed sum) = %.3f ; P(null mean >= observed mean | trades) = %.3f" % (
    len(obs), obs_mean, obs_sum, float((sums >= obs_sum).mean()), float((means[~np.isnan(means)] >= obs_mean).mean()) if len(obs) else float("nan")))


# ---------------------------------------------------------------- power: how many trades/days would a bot need?
print("\n" + "=" * 110)
print("POWER (per-trade net sd from the primary-cell trades; 80% power, two-sided 5%, to tell +25 bps net from 0)")
for a, b, z in ((C.PAIRS[0][0], C.PAIRS[0][1], 2.0), (C.PAIRS[2][0], C.PAIRS[2][1], 1.5)):
    ts_, la_, lb_, _, _ = C.pair_grid(cand, a, b)
    trs, _ = allres[(a, b, z, 1)]
    nets = np.array([t["net"] for t in trs if not t["open"]])
    days = (ts_[-1] - ts_[0]) / 86400.0 * 5 / 7
    sd = nets.std(ddof=1)
    need = ((1.96 + 0.84) * sd / 25.0) ** 2
    rate = len(nets) / days
    print("  %s/%s z_in %.1f: n %d, net sd %.0f bps, trades per trading day %.2f -> need %.0f trades = %.0f trading days (%.1f years)" % (
        a, b, z, len(nets), sd, rate, need, need / rate, need / rate / 252))
