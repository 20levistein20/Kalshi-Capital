"""LADDERFAIR-110: is a crude threshold-ladder rung's price off the normal fitted to its OWN neighbours (leave-one-out)?

Research only; reads data/snaps and data/meta/settled.json, writes nothing. Run:
    python3 -I research/notes/ladderfair-110-loo-2026-12-25.py > research/notes/ladderfair-110-loo-2026-12-25.out.txt

PRE-DECLARED DESIGN (fixed before any outcome was joined to a price; nothing below was tuned after seeing results)
  universe : series KXWTI, KXWTIW, KXBRENTD, KXBRENTW (m['series'] compared exactly), strike type 'greater' only.
             KXWTIW in the ledger is strike type 'between' (brackets) so it has no 'greater' rung: it contributes 0 events.
  frame    : every recorded frame (about 30 min). A (frame, event) group qualifies if >= 8 rungs have a two-sided book
             (yb and ya both present, ya - yb <= 0.06) and >= 4 of those have mid in [0.08, 0.92].
             Frames at or after the settle clock are dropped (settle = close - 4 h for KXWTI*, = close for KXBRENT*;
             the 19:30Z WTI clock is the LADDERFAIR-104 inference, LESSONS P1-03).
  fit      : for each two-sided rung k, the OTHER two-sided rungs' mids are fitted by P(S>K) = 1 - Phi((K-c)/w), weighted least
             squares in probability space, weight_i = 4 m_i (1-m_i) + 0.02 (heaviest at mid 0.5), needs >= 3 other mids in the
             band. fair_k = model at K_k. r_k = fair_k - mid_k. A rung is evaluated only if 0.10 <= fair_k <= 0.90.
  signal   : buy YES if fair - ya - fee >= m;  buy NO if (1-fair) - (1-yb) - fee >= m;  fee per contract =
             ceil(0.07 * mult * C * P * (1-P) to the cent) / C at the price paid P, C = 10 (headline) and C = 100.
             m in {0.02, 0.04, 0.06}, all three reported, no others. Top-of-book size >= 1 contract; no depth walked.
  trade    : hold to settlement, no exit. Outcome = settled result inferred from the last frame of the event (below).
  units    : one ladder-day (series-day event) = one cluster; its number is the mean net P&L of its FIRST-signal trades
             (first lift-able frame per rung per side). Bootstrap = resample ladder-days, 10,000 draws, seed 110, 90% interval.
  placebo  : (A) literal: rung k gets the fitted fair of a random OTHER eligible rung of the same ladder and frame;
             (B) matched: rung k gets mid_k + r_j of a random other eligible rung j of the same frame (keeps the size of
             displacement, breaks which rung is displaced). Same signal rule, same first-signal and cluster logic.
             1,000 shuffles, seed 110. The real signal must beat B (and A) to count.
  verdict  : supported only if, for all three margins at C = 10, n signal ladder-days >= 5 and the ladder-day mean net > 0 with
             the bootstrap 5th percentile > 0 and the real mean exceeds the placebo-B 95th percentile (one-sided p <= 0.05
             over the 1,000 shuffles); insufficient if n < 5 at the m = 0.02 margin; otherwise not supported.
Look-ahead: build_rows() sees ONE frame at a time (yb, ya, strike, close only). Outcomes are joined after, from the last frame.
audit() re-runs build_rows on truncated histories and asserts identical rows for every frame in the kept prefix.
"""
import datetime as dt
import glob
import gzip
import json
import math
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr, ndtri

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SERIES = ("KXWTI", "KXWTIW", "KXBRENTD", "KXBRENTW")
MARGINS = (0.02, 0.04, 0.06)
CS = (10, 100)
SPREAD_MAX = 0.06
BAND = (0.08, 0.92)
FAIR_BAND = (0.10, 0.90)
NBOOT = 10000
NPLAC = 1000
SEED = 110
SENS = len(sys.argv) > 1 and sys.argv[1] == "sens"
fmt = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")  # noqa: E731


def load_frames():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, ValueError):
            pass
    out = [s for s in out if s.get("ok")]
    out.sort(key=lambda s: s["ts"])
    return out


def settle_clock(series, close):
    return close - 14400.0 if series in ("KXWTI", "KXWTIW") else close


def fee_pc(p, C, mult=1.0):
    """engine/fees.py: round_up_to_cent(0.07 * M * C * P * (1-P)), per contract."""
    raw = 0.07 * mult * C * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0) / C


def fit_cw(K, m):
    """WLS fit of 1-Phi((K-c)/w) to mids m at strikes K. Returns (c, w) or None."""
    K = np.asarray(K, float)
    m = np.asarray(m, float)
    inb = (m >= BAND[0]) & (m <= BAND[1])
    if inb.sum() < 3:
        return None
    z = ndtri(1.0 - m[inb])
    A = np.vstack([K[inb], np.ones(inb.sum())]).T
    sl, ic = np.linalg.lstsq(A, z, rcond=None)[0]
    if not (sl > 0):
        return None
    c0, w0 = -ic / sl, 1.0 / sl
    wt = np.sqrt(4.0 * m * (1.0 - m) + 0.02)

    def res(p):
        return (1.0 - ndtr((K - p[0]) / math.exp(p[1])) - m) * wt

    try:
        sol = least_squares(res, [c0, math.log(w0)], method="lm")
    except Exception:
        return None
    c, w = float(sol.x[0]), math.exp(float(sol.x[1]))
    if not (np.isfinite(c) and np.isfinite(w)) or w < 1e-4 or w > 1e4:
        return None
    return c, w


def build_rows(frames):
    """One row per (frame, event, two-sided rung) with a LOO fit. Uses only that frame's own quotes. No outcomes."""
    rows = []
    stats = {"groups_seen": 0, "groups_ok": 0, "post_settle_dropped": 0}
    for fi, s in enumerate(frames):
        byev = {}
        for m in s["markets"]:
            if m["series"] in SERIES and (m.get("strike") or {}).get("type") == "greater" and m.get("status") == "active":
                byev.setdefault(m["event"], []).append(m)
        for ev, ms in byev.items():
            stats["groups_seen"] += 1
            ser = ms[0]["series"]
            close = ms[0]["close"]
            if s["ts"] >= settle_clock(ser, close):
                stats["post_settle_dropped"] += 1
                continue
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= SPREAD_MAX + 1e-9]
            mids = np.array([(m["yb"] + m["ya"]) / 2.0 for m in two])
            if len(two) < 8 or int(((mids >= BAND[0]) & (mids <= BAND[1])).sum()) < 4:
                continue
            stats["groups_ok"] += 1
            K = np.array([m["strike"]["floor"] for m in two], float)
            for i, m in enumerate(two):
                keep = np.arange(len(two)) != i
                f = fit_cw(K[keep], mids[keep])
                if f is None:
                    continue
                c, w = f
                fair = 1.0 - float(ndtr((K[i] - c) / w))
                rows.append({
                    "fi": fi, "ts": s["ts"], "id": m["id"], "ev": ev, "series": ser, "K": float(K[i]), "close": close,
                    "tts": (settle_clock(ser, close) - s["ts"]) / 3600.0, "ttc": (close - s["ts"]) / 3600.0,
                    "yb": m["yb"], "ya": m["ya"], "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0,
                    "mid": float(mids[i]), "fair": fair, "r": fair - float(mids[i]), "c": c, "w": w,
                    "z": (K[i] - c) / w, "mult": (m.get("fee") or ["k", 1.0])[1], "n_two": len(two),
                })
    return rows, stats


def events_outcomes(frames):
    """Settled outcome per rung id, inferred from the LAST frame of each event (as wti-m2-replay-2026-12-24.py).
    Rung classes in the last frame: YES if yb >= 0.90 ; NO if ya <= 0.10 (or yb absent and ya <= 0.10) ; else unclassified.
    Event is 'settled' if its last frame is within 15 min before, or after, the settle clock, max(YES strike) < min(NO strike)
    and every unclassified rung lies strictly between them. Rungs of the event: YES iff strike <= lo, NO iff strike >= hi,
    UNKNOWN (outcome None, rung dropped from every table) in between. SENS (argv 'sens'): the one unknown rung, Brent 12-22
    T91.5, is set to YES from the repo note ladderfair-109-favourites.py INTERVAL (public get_market, not the synced ledger)."""
    evs = {}
    for s in frames:
        for m in s["markets"]:
            if m["series"] in SERIES and (m.get("strike") or {}).get("type") == "greater":
                e = evs.setdefault(m["event"], {"series": m["series"], "close": m["close"], "rungs": {}, "last": s})
                e["rungs"][m["id"]] = m["strike"]["floor"]
                e["last"] = s
    for ev, e in evs.items():
        s = e["last"]
        sc = settle_clock(e["series"], e["close"])
        q = [m for m in s["markets"] if m["event"] == ev and m["series"] == e["series"] and (m.get("strike") or {}).get("type") == "greater"]
        yes = [m["strike"]["floor"] for m in q if (m.get("yb") or 0) >= 0.9]
        no = [m["strike"]["floor"] for m in q if (m.get("yb") is None or m["yb"] <= 0.1) and m.get("ya") is not None and m["ya"] <= 0.1]
        unc = len(q) - len(yes) - len(no)
        lo, hi = (max(yes) if yes else None), (min(no) if no else None)
        e["last_ts"], e["settle_ts"], e["unclassified"] = s["ts"], sc, unc
        e["lo"], e["hi"] = lo, hi
        e["min_before_settle"] = (sc - s["ts"]) / 60.0
        unc_ks = [m["strike"]["floor"] for m in q if m["strike"]["floor"] not in yes and m["strike"]["floor"] not in no]
        e["settled"] = bool(s["ts"] >= sc - 900 and lo is not None and hi is not None and lo < hi and all(lo < k < hi for k in unc_ks))
        e["unc_strikes"] = unc_ks
        e["outcome"] = {}
        if e["settled"]:
            for i, k in e["rungs"].items():
                e["outcome"][i] = 1.0 if k <= lo else (0.0 if k >= hi else None)
        e["date"] = fmt(sc)[:5]
        if SENS and ev == "K:KXBRENTD-26DEC2217" and e["settled"]:
            for i, k in e["rungs"].items():
                if k == 91.5:
                    e["outcome"][i] = 1.0
    return evs


def boot(vals, rng):
    v = np.asarray(vals, float)
    if len(v) == 0:
        return (float("nan"),) * 3
    idx = rng.integers(0, len(v), size=(NBOOT, len(v)))
    bm = v[idx].mean(axis=1)
    return float(v.mean()), float(np.percentile(bm, 5)), float(np.percentile(bm, 95))


def signal_arrays(T, C, m, fair=None):
    """Vectorised signal at frame t from that row's own quotes. Returns (yes_sig, no_sig, yes_net, no_net) (per-contract, $)."""
    fair = T["fair"] if fair is None else fair
    fy = np.array([fee_pc(a, C, mu) for a, mu in zip(T["ya"], T["mult"])])
    fn = np.array([fee_pc(1.0 - b, C, mu) for b, mu in zip(T["yb"], T["mult"])])
    ey = fair - T["ya"] - fy
    en = (1.0 - fair) - (1.0 - T["yb"]) - fn
    ys = (ey >= m - 1e-12) & (T["yas"] >= 1.0)
    ns = (en >= m - 1e-12) & (T["ybs"] >= 1.0)
    return ys, ns, fy, fn


def first_flags(key, sig):
    """key: int array sorted ascending in row order (rows are time ordered inside key). first True of sig per key."""
    order = np.lexsort((np.arange(len(key)), key))
    ks, ss = key[order], sig[order]
    cs = np.cumsum(ss)
    starts = np.r_[0, np.flatnonzero(np.diff(ks)) + 1]
    base = np.where(starts > 0, cs[np.maximum(starts - 1, 0)], 0)
    gid = np.repeat(np.arange(len(starts)), np.diff(np.r_[starts, len(ks)]))
    within = cs - base[gid]
    out = np.zeros(len(key), bool)
    out[order] = ss & (within == 1)
    return out


def trades_for(T, C, m, fair=None):
    """Return dict of per-row arrays for FIRST-signal trades: cost, side_out, stated, net, ev idx."""
    ys, ns, fy, fn = signal_arrays(T, C, m, fair)
    fr = T["fair"] if fair is None else fair
    n = len(T["fair"])
    kid = T["rid"]
    fy1 = first_flags(kid * 2, ys)
    fn1 = first_flags(kid * 2 + 1, ns)
    out = {}
    for name, flag, cost, fee, pwin, stated in (
        ("Y", fy1, T["ya"], fy, T["out"], fr - T["ya"]),
        ("N", fn1, 1.0 - T["yb"], fn, 1.0 - T["out"], (1.0 - fr) - (1.0 - T["yb"])),
    ):
        idx = np.flatnonzero(flag)
        out[name] = {"idx": idx, "cost": cost[idx], "gross": pwin[idx] - cost[idx], "net": pwin[idx] - cost[idx] - fee[idx], "stated": stated[idx]}
    return ys, ns, out


def cluster_stats(evidx, net, nev):
    """per-ladder-day mean of net (in $), only clusters with >= 1 trade. Returns (cluster ids, means)."""
    if len(net) == 0:
        return np.array([], int), np.array([])
    cnt = np.bincount(evidx, minlength=nev)
    sm = np.bincount(evidx, weights=net, minlength=nev)
    ok = cnt > 0
    return np.flatnonzero(ok), sm[ok] / cnt[ok]


def main():
    frames = load_frames()
    print("LADDERFAIR-110 leave-one-out ladder fair%s; frames %d, %s .. %s" % (" [SENSITIVITY: Brent 12-22 T91.5 set YES from repo note]" if SENS else "", len(frames), fmt(frames[0]["ts"]), fmt(frames[-1]["ts"])))
    rows, bstats = build_rows(frames)
    evs = events_outcomes(frames)
    settled_json = json.load(open(ROOT / "data" / "meta" / "settled.json"))

    # ---------------- 0. outcomes ----------------
    print("\n== 0. events, settle inference ==")
    print("%-24s %-9s %-13s %-13s %5s %-8s %-6s %-6s %-6s" % ("event", "series", "settle clock", "last frame", "rungs", "settled", "lo", "hi", "uncl"))
    for ev, e in sorted(evs.items(), key=lambda kv: (kv[1]["series"], kv[1]["close"])):
        print("%-24s %-9s %-13s %-13s %5d %-8s %-6s %-6s %-6d (last frame %+.0f min vs settle clock)" % (
            ev, e["series"], fmt(e["settle_ts"]), fmt(e["last_ts"]), len(e["rungs"]), e["settled"], e["lo"], e["hi"], e["unclassified"], -e["min_before_settle"]))
    agree = dis = skip = 0
    dis_list = []
    for ev, e in evs.items():
        for i in e["rungs"]:
            if i in settled_json:
                o = e["outcome"].get(i) if e["settled"] else None
                if o is None:
                    skip += 1
                elif float(settled_json[i][0]) == o:
                    agree += 1
                else:
                    dis += 1
                    dis_list.append((i, settled_json[i][0], o))
    print("data/meta/settled.json rungs that sit in these events: %d; inference agrees on %d, disagrees on %d, not inferable %d %s" % (agree + dis + skip, agree, dis, skip, dis_list))

    # join outcomes AFTER the rows were built
    keep = []
    n_unsettled = 0
    for r in rows:
        e = evs[r["ev"]]
        if not e["settled"]:
            n_unsettled += 1
            continue
        o = e["outcome"].get(r["id"])
        if o is None:
            continue
        r["out"] = o
        r["date"] = e["date"]
        keep.append(r)
    print("\ngroups seen %d, qualifying %d, dropped as at/after settle clock %d; rung-frames with a LOO fit %d, of which on unsettled events %d (dropped); kept %d" % (
        bstats["groups_seen"], bstats["groups_ok"], bstats["post_settle_dropped"], len(rows), n_unsettled, len(keep)))
    rows = keep
    # --------------- arrays ---------------
    evlist = sorted({r["ev"] for r in rows})
    evi = {e: i for i, e in enumerate(evlist)}
    rid = {i: k for k, i in enumerate(sorted({r["id"] for r in rows}))}
    T_all = {k: np.array([r[k] for r in rows]) for k in ("ts", "K", "tts", "ttc", "yb", "ya", "ybs", "yas", "mid", "fair", "r", "c", "w", "z", "out", "mult", "fi")}
    T_all["rid"] = np.array([rid[r["id"]] for r in rows])
    T_all["ev"] = np.array([evi[r["ev"]] for r in rows])
    T_all["series"] = np.array([r["series"] for r in rows])
    T_all["date"] = np.array([r["date"] for r in rows])
    T_all["frame_group"] = np.array([r["fi"] * 1000 + evi[r["ev"]] for r in rows])
    elig = (T_all["fair"] >= FAIR_BAND[0]) & (T_all["fair"] <= FAIR_BAND[1])
    T = {k: v[elig] for k, v in T_all.items()}
    N = len(T["fair"])
    nev = len(evlist)
    ev_series = {evi[e]: evs[e]["series"] for e in evlist}
    print("evaluable rung-frames (LOO fit and 0.10 <= fair <= 0.90): %d in %d ladder-days (settled events with a qualifying frame: %d)" % (N, len(set(T["ev"])), nev))
    for ser in SERIES:
        k = T["series"] == ser
        print("   %-9s rung-frames %5d ladder-days %2d  frames %3d" % (ser, k.sum(), len(set(T["ev"][k])), len(set(T["fi"][k]))))
    print("   mean |r| (cents) %.2f, median %.2f, p90 %.2f; mean fitted w (USD) by series: %s" % (
        100 * np.abs(T["r"]).mean(), 100 * np.median(np.abs(T["r"])), 100 * np.percentile(np.abs(T["r"]), 90),
        {s: round(float(T["w"][T["series"] == s].mean()), 2) for s in SERIES if (T["series"] == s).any()}))
    print("   |r| diagnostics (cents): p99 %.2f, max %.2f; share |r| > 5c %.2f%%; fitted w (USD) p5 %.2f p50 %.2f p95 %.2f" % (
        100 * np.percentile(np.abs(T["r"]), 99), 100 * np.abs(T["r"]).max(), 100 * (np.abs(T["r"]) > 0.05).mean(), *np.percentile(T["w"], [5, 50, 95])))
    print("   top-of-book on the lifted side for every evaluable rung-frame: yas>=1 %.1f%%, ybs>=1 %.1f%%" % (100 * (T["yas"] >= 1).mean(), 100 * (T["ybs"] >= 1).mean()))

    rng = np.random.default_rng(SEED)

    # ---------------- 1-3 main table ----------------
    results = {}
    for C in CS:
        print("\n" + "=" * 100 + "\n== C = %d ==" % C)
        for m in MARGINS:
            ys, ns, tr = trades_for(T, C, m)
            n_sig = int(ys.sum() + ns.sum())
            first = {s: tr[s] for s in "YN"}
            evidx = np.concatenate([T["ev"][first[s]["idx"]] for s in "YN"])
            net = np.concatenate([first[s]["net"] for s in "YN"])
            gross = np.concatenate([first[s]["gross"] for s in "YN"])
            stated = np.concatenate([first[s]["stated"] for s in "YN"])
            cl_id, cl_mean = cluster_stats(evidx, net, nev)
            mean, lo, hi = boot(100 * cl_mean, rng)
            results[(C, m)] = {"ys": ys, "ns": ns, "tr": tr, "evidx": evidx, "net": net, "gross": gross, "stated": stated, "cl_id": cl_id, "cl_mean": cl_mean, "mean": mean, "lo": lo, "hi": hi}
            elig_ld = len(set(T["ev"]))
            sig_ld = len(set(T["ev"][ys | ns]))
            print("\n-- margin m = %.2f, C = %d --" % (m, C))
            print("(1) signal rung-frames %d (YES %d, NO %d); first-signal rung-sides %d (YES %d, NO %d); evaluable ladder-days %d; ladder-days with >=1 signal %d; ladder-days with >=1 first-signal trade %d" % (
                n_sig, ys.sum(), ns.sum(), len(net), len(first["Y"]["net"]), len(first["N"]["net"]), elig_ld, sig_ld, len(cl_id)))
            if len(net):
                print("    first-signal trades: net/contract mean %+.2fc, sum %+.1fc (sum over %d trades; 1 contract each); gross (outcome-cost) mean %+.2fc; stated edge (fair-cost) mean %+.2fc; fee mean %.2fc; cost mean %.3f" % (
                    100 * net.mean(), 100 * net.sum(), len(net), 100 * gross.mean(), 100 * stated.mean(), 100 * (gross - net).mean(),
                    np.mean(np.concatenate([first[s]["cost"] for s in "YN"]))))
                print("(2) by ladder-day (cluster mean of first-signal trades, net cents/contract):")
                for ci, cm in zip(cl_id, cl_mean):
                    k = evidx == ci
                    print("      %-24s trades %3d  mean net %+7.2fc  win rate %.2f  (YES %d / NO %d)" % (
                        evlist[ci], k.sum(), 100 * cm, ((gross[k] + np.concatenate([first[s]["cost"] for s in "YN"])[k]) > 0.5).mean(),
                        int(((evidx == ci) & (np.arange(len(net)) < len(first["Y"]["net"]))).sum()), int(((evidx == ci) & (np.arange(len(net)) >= len(first["Y"]["net"]))).sum())))
                sd = float(np.std(100 * cl_mean, ddof=1)) if len(cl_mean) > 1 else float("nan")
                print("    mean over %d ladder-days %+.2fc; bootstrap 90%% interval [%+.2f, %+.2f]c (10,000 draws over ladder-days); sd across ladder-days %.2fc; min %+.2f max %+.2f; sum of trades' net/contract %+.1fc" % (
                    len(cl_id), mean, lo, hi, sd, 100 * cl_mean.min(), 100 * cl_mean.max(), 100 * net.sum()))
                # date-level
                dts = np.concatenate([T["date"][first[s]["idx"]] for s in "YN"])
                ds_ = sorted(set(str(x) for x in dts))
                print("    by settle date (all series pooled, trade mean, cents): %s ; ladder-days per date with signals: %s" % (
                    {d: round(float(100 * net[dts == d].mean()), 2) for d in ds_}, {d: len({int(evidx[i]) for i in np.flatnonzero(dts == d)}) for d in ds_}))
                print("(3) realised-minus-stated: realised mean(outcome-cost) %+.2fc vs stated mean(fair-cost) %+.2fc -> gap %+.2fc (trade-pooled); ladder-day means: realised %+.2fc vs stated %+.2fc" % (
                    100 * gross.mean(), 100 * stated.mean(), 100 * (gross.mean() - stated.mean()),
                    100 * np.mean([gross[evidx == ci].mean() for ci in cl_id]), 100 * np.mean([stated[evidx == ci].mean() for ci in cl_id])))
                allg = np.concatenate([np.where(T["out"][np.flatnonzero(ys)] == 1, 1.0, 0.0) - T["ya"][np.flatnonzero(ys)], (1 - T["out"][np.flatnonzero(ns)]) - (1 - T["yb"][np.flatnonzero(ns)])])
                alls = np.concatenate([T["fair"][np.flatnonzero(ys)] - T["ya"][np.flatnonzero(ys)], (1 - T["fair"][np.flatnonzero(ns)]) - (1 - T["yb"][np.flatnonzero(ns)])])
                print("    all %d signal rung-frames (not first-only, same rung repeated): realised %+.2fc vs stated %+.2fc" % (len(allg), 100 * allg.mean(), 100 * alls.mean()))
                sz = np.concatenate([T["yas"][first["Y"]["idx"]], T["ybs"][first["N"]["idx"]]])
                print("    top-of-book size of the first-signal trades: median %.0f, share >= 10: %.2f, share >= 100: %.2f" % (np.median(sz), (sz >= 10).mean(), (sz >= 100).mean()))

    # ---------------- 4. splits ----------------
    def first_table(C, m, mask_fn, label):
        r_ = results[(C, m)]
        idxs = np.concatenate([r_["tr"][s]["idx"] for s in "YN"])
        if len(idxs) == 0:
            print("   %-22s no signal" % label)
            return
        mk = mask_fn(idxs)
        if mk.sum() == 0:
            print("   %-22s trades   0 ladder-days  0" % label)
            return
        ev_ = r_["evidx"][mk]
        net_ = r_["net"][mk]
        gro_ = r_["gross"][mk]
        sta_ = r_["stated"][mk]
        cid, cm = cluster_stats(ev_, net_, nev)
        mean, lo, hi = boot(100 * cm, np.random.default_rng(SEED))
        flag = "" if len(cid) >= 5 else "  [n<5 ladder-days: insufficient]"
        print("   %-22s trades %3d ladder-days %2d | net: trade-mean %+6.2fc, ladder-day mean %+6.2fc [%+6.2f, %+6.2f] | realised %+6.2fc stated %+6.2fc%s" % (
            label, mk.sum(), len(cid), 100 * net_.mean(), mean, lo, hi, 100 * gro_.mean(), 100 * sta_.mean(), flag))

    print("\n" + "=" * 100 + "\n== (4) splits, C = 10, first-signal trades; the ladder-day mean is the mean of ladder-day cluster means inside the cell (interval: bootstrap over those ladder-days) ==")
    for m in MARGINS:
        print("\n-- margin m = %.2f --" % m)
        for ser in SERIES:
            first_table(10, m, lambda ix, ser=ser: T["series"][ix] == ser, "series " + ser)
        for lab, lo_, hi_ in ((">6h to settle", 6, 1e9), ("2-6h to settle", 2, 6), ("<2h to settle", 0, 2)):
            first_table(10, m, lambda ix, lo_=lo_, hi_=hi_: (T["tts"][ix] >= lo_) & (T["tts"][ix] < hi_) if lo_ > 0 else (T["tts"][ix] < hi_), lab)
        for lab, lo_, hi_ in ((">6h to close", 6, 1e9), ("2-6h to close", 2, 6), ("<2h to close", 0, 2)):
            first_table(10, m, lambda ix, lo_=lo_, hi_=hi_: (T["ttc"][ix] >= lo_) & (T["ttc"][ix] < hi_) if lo_ > 0 else (T["ttc"][ix] < hi_), lab)
        first_table(10, m, lambda ix: np.abs(T["z"][ix]) <= 1.0, "within 1 w of c")
        first_table(10, m, lambda ix: np.abs(T["z"][ix]) > 1.0, "beyond 1 w of c")

    # ---------------- 5. placebo ----------------
    print("\n" + "=" * 100 + "\n== (5) placebo: %d shuffles per cell, seed %d ==" % (NPLAC, SEED))
    # groups: rows of the same (frame, event); rows are time ordered, group id = frame_group
    gkey = T["frame_group"]
    order0 = np.argsort(gkey, kind="stable")
    gs = gkey[order0]
    starts = np.r_[0, np.flatnonzero(np.diff(gs)) + 1]
    sizes = np.diff(np.r_[starts, len(gs)])
    gid = np.repeat(np.arange(len(starts)), sizes)
    posr = np.arange(N) - np.repeat(starts, sizes)
    ok_g = sizes >= 2
    prng = np.random.default_rng(SEED)

    def partners():
        keys = prng.random(N)
        o = np.lexsort((keys, gs))          # random order within each group (groups contiguous after order0)
        # o indexes into the order0-sorted arrays
        pos = np.arange(N) - np.repeat(starts, sizes)
        shift = 1 + np.floor(prng.random(len(starts)) * np.maximum(sizes - 1, 1)).astype(int)
        part_pos = (pos + shift[gid]) % sizes[gid]
        partner_sorted = o[starts[gid] + part_pos]          # sorted-index of the partner of each sorted row
        part = np.empty(N, int)
        part[order0] = order0[partner_sorted]
        return part

    has_pair = np.zeros(N, bool)
    has_pair[order0] = ok_g[gid]
    plac = {}
    for C in CS:
        for m in MARGINS:
            realm = results[(C, m)]["mean"]
            vals = {"A": [], "B": []}
            nclu = {"A": [], "B": []}
            for _ in range(NPLAC):
                part = partners()
                for kind in "AB":
                    if kind == "A":
                        fp = T["fair"][part]
                    else:
                        fp = T["mid"] + T["r"][part]
                    okf = has_pair & (fp >= FAIR_BAND[0]) & (fp <= FAIR_BAND[1])
                    fpp = np.where(okf, fp, 0.5)
                    ys_, ns_, fy_, fn_ = signal_arrays(T, C, m, fpp)
                    ys_ &= okf
                    ns_ &= okf
                    f1y = first_flags(T["rid"] * 2, ys_)
                    f1n = first_flags(T["rid"] * 2 + 1, ns_)
                    netv = np.concatenate([(T["out"] - T["ya"] - fy_)[f1y], ((1 - T["out"]) - (1 - T["yb"]) - fn_)[f1n]])
                    evv = np.concatenate([T["ev"][f1y], T["ev"][f1n]])
                    cid, cm = cluster_stats(evv, netv, nev)
                    vals[kind].append(100 * cm.mean() if len(cm) else np.nan)
                    nclu[kind].append(len(cid))
            for kind in "AB":
                v = np.array(vals[kind])
                good = v[~np.isnan(v)]
                p_ge = float((good >= realm).mean()) if len(good) else float("nan")
                plac[(C, m, kind)] = (good.mean() if len(good) else float("nan"), np.percentile(good, 5) if len(good) else float("nan"), np.percentile(good, 95) if len(good) else float("nan"), p_ge)
                print("C=%-3d m=%.2f placebo %s: ladder-day mean net %+7.2fc (5th %+7.2f, 95th %+7.2f), mean signal ladder-days %.1f | REAL %+7.2fc (%d ladder-days) | share of placebo >= real: %.3f" % (
                    C, m, kind, plac[(C, m, kind)][0], plac[(C, m, kind)][1], plac[(C, m, kind)][2], np.mean(nclu[kind]), realm, len(results[(C, m)]["cl_id"]), p_ge))

    # ---------------- 6. persistence ----------------
    print("\n" + "=" * 100 + "\n== (6) persistence of the sign of r_k over the next 3 frames (same rung id, consecutive frames, group qualifying and a LOO fit present) ==")
    lookup = {(r["id"], r["fi"]): r for r in rows}
    for lab, mask in (("ALL evaluable rung-frames with |r| > 0", np.ones(N, bool)),) + tuple(
            ("signal rung-frames m=%.2f C=10" % m, results[(10, m)]["ys"] | results[(10, m)]["ns"]) for m in MARGINS):
        idxs = np.flatnonzero(mask)
        rows_el = [rr for rr, e in zip(rows, elig) if e]
        print("-- %s: n %d" % (lab, len(idxs)))
        for j in (1, 2, 3):
            same = tot = 0
            fl = 0
            rr_ratio = []
            for ix in idxs:
                r0 = rows_el[ix]
                r1 = lookup.get((r0["id"], r0["fi"] + j))
                if r1 is None:
                    continue
                tot += 1
                if np.sign(r1["r"]) == np.sign(r0["r"]):
                    same += 1
                rr_ratio.append(r1["r"] / r0["r"])
            print("     t+%d: rung present with a LOO fit %d of %d (%.0f%%); sign of r same %d (%.1f%% of present); median r(t+j)/r(t) %.2f" % (
                j, tot, len(idxs), 100 * tot / max(1, len(idxs)), same, 100 * same / max(1, tot), np.median(rr_ratio) if rr_ratio else float("nan")))
        # all three same and signal still on, plus markout of the held side's mid
        three = tot3 = 0
        mk = {1: [], 2: [], 3: []}
        still = {1: [0, 0], 2: [0, 0], 3: [0, 0]}
        m_ = float(lab.split("m=")[1].split()[0]) if "m=" in lab else None
        rows_idx = idxs
        for ix in rows_idx:
            r0 = rows_el[ix]
            side_yes = r0["r"] > 0
            cost = r0["ya"] if side_yes else 1 - r0["yb"]
            seq = [lookup.get((r0["id"], r0["fi"] + j)) for j in (1, 2, 3)]
            if all(x is not None for x in seq):
                tot3 += 1
                if all(np.sign(x["r"]) == np.sign(r0["r"]) for x in seq):
                    three += 1
            for j, x in zip((1, 2, 3), seq):
                if x is not None:
                    mid_side = x["mid"] if side_yes else 1 - x["mid"]
                    mk[j].append(mid_side - cost)
                    if m_ is not None:
                        # still a signal at t+j for the same side?
                        still[j][1] += 1
                        ys_, ns_, _, _ = signal_arrays({k: np.array([x[k]]) for k in ("ya", "yb", "yas", "ybs", "fair", "mult")}, 10, m_)
                        still[j][0] += int(ys_[0] if side_yes else ns_[0])
        print("     sign same at all of t+1..t+3: %d of %d with all three present (%.1f%%)" % (three, tot3, 100 * three / max(1, tot3)))
        print("     markout of the held side's MID vs the entry ask/NO ask, cents: " + ", ".join("t+%d %+.2f (n %d)" % (j, 100 * np.mean(mk[j]) if mk[j] else float('nan'), len(mk[j])) for j in (1, 2, 3)))
        if m_ is not None:
            print("     signal still on, same side, at t+j: " + ", ".join("t+%d %.1f%% of %d" % (j, 100 * still[j][0] / max(1, still[j][1]), still[j][1]) for j in (1, 2, 3)))

    # ---------------- 7. cost wall ----------------
    print("\n" + "=" * 100 + "\n== (7) cost wall: spread/2 + taker fee at the mid price per contract, vs |r_k| (evaluable rung-frames) ==")
    spread = T["ya"] - T["yb"]
    for C in CS:
        fee_mid = np.array([fee_pc(p, C, mu) for p, mu in zip(T["mid"], T["mult"])])
        wall = spread / 2 + fee_mid
        print("C=%d: mean spread/2 %.2fc + mean fee %.2fc = mean wall %.2fc (median %.2fc); mean |r| %.2fc; share |r| > own wall %.1f%% (%d of %d); share |r| > wall + 0.02/0.04/0.06: %.1f%% / %.1f%% / %.1f%%" % (
            C, 100 * (spread / 2).mean(), 100 * fee_mid.mean(), 100 * wall.mean(), 100 * np.median(wall), 100 * np.abs(T["r"]).mean(),
            100 * (np.abs(T["r"]) > wall).mean(), int((np.abs(T["r"]) > wall).sum()), N,
            *[100 * (np.abs(T["r"]) > wall + m).mean() for m in MARGINS]))
        for ser in SERIES:
            k = T["series"] == ser
            if k.any():
                print("      %-9s mean wall %.2fc, mean |r| %.2fc, share |r| > wall %.1f%% (n %d)" % (ser, 100 * wall[k].mean(), 100 * np.abs(T["r"][k]).mean(), 100 * (np.abs(T["r"][k]) > wall[k]).mean(), k.sum()))
    # consistency: signal at m=0 side count equals |r| > wall (approximately; fee is at ask not mid)
    ys0, ns0, _ = signal_arrays(T, 10, 0.0)[:3]
    print("consistency: signal rung-frames at m=0 (C=10): %d (= |r| > spread/2 + fee at the ask)" % (ys0.sum() + ns0.sum()))

    # ---------------- verdict ----------------
    print("\n" + "=" * 100 + "\n== verdict ==")
    flags = []
    for m in MARGINS:
        r_ = results[(10, m)]
        n = len(r_["cl_id"])
        pB = plac[(10, m, "B")][3]
        pA = plac[(10, m, "A")][3]
        ok = n >= 5 and r_["mean"] > 0 and r_["lo"] > 0 and pB <= 0.05 and pA <= 0.05
        sd = float(np.std(100 * r_["cl_mean"], ddof=1)) if n > 1 else float("nan")
        need = ((1.645 + 0.842) * sd / 1.0) ** 2 if n > 1 else float("nan")
        print("m=%.2f: n ladder-days %d, mean %+.2fc, 90%% [%+.2f, %+.2f], placebo-B share>=real %.3f, placebo-A %.3f, sd per ladder-day %.1fc -> ladder-days needed for a +1c effect (one-sided 5%%, 80%% power): %.0f, i.e. %.0f more than the %d now -> %s" % (
            m, n, r_["mean"], r_["lo"], r_["hi"], pB, pA, sd, need, need - n, n, "SUPPORTED" if ok else ("INSUFFICIENT (n<5)" if n < 5 else "not supported")))
        flags.append((ok, n))
    n02 = flags[0][1]
    verdict = "supported" if all(f[0] for f in flags) else ("insufficient" if n02 < 5 else "not supported")
    print("VERDICT (pooled over the three pre-declared margins, C=10): %s (n ladder-days with a signal: m0.02 %d, m0.04 %d, m0.06 %d; evaluable ladder-days %d)" % (verdict, flags[0][1], flags[1][1], flags[2][1], len(set(T["ev"]))))

    audit(frames, evs)


def audit(frames, evs):
    print("\n" + "=" * 100 + "\n== look-ahead audit ==")
    full, _ = build_rows(frames)
    sig = lambda r: (r["id"], r["ts"], round(r["fair"], 12), round(r["c"], 9), round(r["w"], 9), r["yb"], r["ya"])  # noqa: E731
    n_ok = 0
    for cut in (60, 120, 180, len(frames) - 1):
        part, _ = build_rows(frames[: cut + 1])
        a = [sig(r) for r in part]
        b = [sig(r) for r in full if r["fi"] <= cut]
        assert a == b, "rows for frames <= %d differ when later frames are removed" % cut
        n_ok += 1
        print("   history truncated at frame %d (%s): %d rows identical to the full run's rows for the same frames" % (cut, fmt(frames[cut]["ts"]), len(a)))
    print("   build_rows reads only yb, ya, ybs, yas, strike.floor, close, series, event, status, fee of the SAME frame; outcomes (last frame of the event) are joined after the rows exist: PASS (%d truncations)" % n_ok)


if __name__ == "__main__":
    main()
