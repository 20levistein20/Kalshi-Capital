"""p3-shoulder-sell-history-2026-12-25: buy NO on KXNATGASD rungs whose YES mid is 10-50c, 0.5-2h before the close, on Kalshi's own history (hourly candle
closes) plus the recorded frames. Measurement only: no bot, no edge claimed unless the pre-registered tests T1-T5 say so.
stdlib only (plus the repo's scripts/calibration.py and engine/), deterministic (seeded), read-only on data/, no network.
Run from the repo root:  python3 -I research/notes/p3-shoulder-sell-history-2026-12-25.py
Every rule is fixed in p3-shoulder-sell-history-2026-12-25.prereg.txt (written before any outcome statistic existed).
"""
import sys, math, random, datetime, collections, pathlib, statistics as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402
import calibration                            # noqa: E402

DATA = ROOT / "data"
UTC = datetime.timezone.utc
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
PRIMARY = "KXNATGASD"
PLACEBOS = ["KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXDIESELD", "KXWTI", "KXAAAGASD"]
SERIES = [PRIMARY] + PLACEBOS
H_LO, H_HI, H_TARGET = 0.5, 2.0, 1.0
MID_LO, MID_HI = 10.0, 50.0
CAP_PRIMARY, CAP_VARIANT = 5.0, 10.0
B = 10000
BUDGET = 150.0
POD, ROOKIE = 94800.0, 5000.0
SEED = dict(full=20261225, h1=20261226, h2=20261227, rec=20261228, can=20261229, placebo=20261230, pooled=20261240,
            diff=20261241, slope=20261242, offset=20261243, hitmid=20261244, loo=20261245)

COUNT = collections.Counter()


def S(group, text):
    """a counted statistic line"""
    COUNT[group] += 1
    print(text)


def W(text=""):
    print(text)


def fmt_ts(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%MZ")


def f2(x):
    return "n/a" if x is None else f"{x:+.2f}"


def ci(lo_hi):
    return "n/a" if lo_hi is None else f"[{lo_hi[0]:+.2f}, {lo_hi[1]:+.2f}]"


# ------------------------------------------------------------------------------------------ bootstrap
def boot_means(vals, seed):
    rng = random.Random(seed)
    n = len(vals)
    out = []
    for _ in range(B):
        out.append(math.fsum(vals[rng.randrange(n)] for _ in range(n)) / n)
    out.sort()
    return out


def boot_ci(vals, seed):
    if len(vals) < 2:
        return None
    r = boot_means(vals, seed)
    return (r[499], r[9499])


def mean(v):
    return math.fsum(v) / len(v) if v else None


# ------------------------------------------------------------------------------------------ Nelder-Mead normal fit (earlier desk notes' code)
def nm(f, x0, step, it=600):
    n = len(x0)
    Sx = [list(x0)] + [[x0[j] + (step[j] if j == i else 0) for j in range(n)] for i in range(n)]
    V = [f(s) for s in Sx]
    for _ in range(it):
        o = sorted(range(n + 1), key=lambda i: V[i]); Sx = [Sx[i] for i in o]; V = [V[i] for i in o]
        c = [sum(Sx[i][j] for i in range(n)) / n for j in range(n)]
        r = [c[j] + (c[j] - Sx[-1][j]) for j in range(n)]; fr = f(r)
        if fr < V[0]:
            e = [c[j] + 2 * (c[j] - Sx[-1][j]) for j in range(n)]; fe = f(e)
            Sx[-1], V[-1] = (e, fe) if fe < fr else (r, fr)
        elif fr < V[-2]:
            Sx[-1], V[-1] = r, fr
        else:
            k = [c[j] + 0.5 * (Sx[-1][j] - c[j]) for j in range(n)]; fk = f(k)
            if fk < V[-1]:
                Sx[-1], V[-1] = k, fk
            else:
                for i in range(1, n + 1):
                    Sx[i] = [Sx[0][j] + 0.5 * (Sx[i][j] - Sx[0][j]) for j in range(n)]; V[i] = f(Sx[i])
    i = min(range(n + 1), key=lambda i: V[i])
    return Sx[i], V[i]


def fit_normal(pts):
    pts = sorted(pts); K = [k for k, _ in pts]; P = [p for _, p in pts]
    mu0 = K[0]
    if P[0] >= 0.5 >= P[-1]:
        for i in range(len(K) - 1):
            if P[i] >= 0.5 >= P[i + 1]:
                mu0 = K[i] if P[i] == P[i + 1] else K[i] + (P[i] - 0.5) / (P[i] - P[i + 1]) * (K[i + 1] - K[i]); break
    elif P[0] < 0.5:
        mu0 = K[0]
    else:
        mu0 = K[-1]
    sd0 = max((K[-1] - K[0]) / 3, 1e-9); best = None
    for s0 in (sd0 * .3, sd0, sd0 * 3):
        f = lambda x: sum((1 - Phi((k - x[0]) / max(abs(x[1]), 1e-9)) - p) ** 2 for k, p in zip(K, P))
        x, v = nm(f, [mu0, s0], [sd0 * .2, sd0 * .2])
        if best is None or v < best[1]:
            best = (x, v)
    return best[0][0], abs(best[0][1]), math.sqrt(best[1] / len(K))


# ------------------------------------------------------------------------------------------ logistic regression
def sig(z):
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def logit_fit(xs, ys, ws, offset_only=False):
    """weighted logistic regression; returns (a, b, ok) or (c, 1.0, ok) for the offset-only fit; ridge 1e-6; |coef| <= 20."""
    if not (any(w * y > 0 for y, w in zip(ys, ws)) and any(w * (1 - y) > 0 for y, w in zip(ys, ws))):
        return None
    ridge = 1e-6
    a, b = 0.0, (1.0 if offset_only else 0.0)
    ok = False
    for _ in range(100):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y, w in zip(xs, ys, ws):
            p = sig(a + b * x)
            r = w * (y - p); v = w * p * (1 - p)
            g0 += r; g1 += r * x; h00 += v; h01 += v * x; h11 += v * x * x
        if offset_only:
            g0 -= ridge * a; h00 += ridge
            da, db = g0 / h00, 0.0
        else:
            g0 -= ridge * a; g1 -= ridge * b; h00 += ridge; h11 += ridge
            det = h00 * h11 - h01 * h01
            if abs(det) < 1e-18:
                return None
            da = (h11 * g0 - h01 * g1) / det; db = (-h01 * g0 + h00 * g1) / det
        a = max(-20.0, min(20.0, a + da)); b = max(-20.0, min(20.0, b + db))
        if max(abs(da), abs(db)) < 1e-9:
            ok = True
            break
    return a, b, ok


def logit(p):
    return math.log(p / (1 - p))


# ------------------------------------------------------------------------------------------ frame scan (the only data read)
def scan():
    settled = panel.outcomes(DATA)
    outcomes, non_binary = calibration.binary_outcomes(settled)
    cand = {}                                   # event -> {(ts, src): [rec]}
    info = collections.Counter()
    seen_series = set(SERIES)
    for frame, src in _frames():
        info["frames_" + src] += 1
        ts = float(frame["ts"])
        for m in frame.get("markets") or []:
            s = m.get("series")
            if s not in seen_series:
                continue
            mid = m.get("id")
            if mid not in outcomes:
                continue
            close = m.get("close")
            if close is None or ts >= close or ts >= outcomes[mid][1]:
                continue
            hours = (close - ts) / 3600.0
            if not (H_LO <= hours < H_HI):
                continue
            stk = m.get("strike") or {}
            floor = stk.get("floor") if stk.get("type") == "greater" else None
            rec = dict(id=mid, event=m.get("event") or mid, series=s, close=close, ts=ts, hours=hours, src=src,
                       yb=m.get("yb"), ya=m.get("ya"), ybs=m.get("ybs"), yas=m.get("yas"), na=m.get("na"),
                       fee=m.get("fee"), floor=floor, payout=outcomes[mid][0])
            cand.setdefault(rec["event"], {}).setdefault((ts, src), []).append(rec)
    return cand, outcomes, non_binary, info


def _frames():
    for f in panel.history_frames(DATA):
        if f.get("ok"):
            yield f, "candle"
    for f, s in panel.frames(DATA, with_source=True):
        if f.get("ok"):
            yield f, "recorded"


def make_events(cand):
    """per event: the one chosen frame and all its settled rungs, with the per-rung figures."""
    events = {s: {} for s in SERIES}
    na_mismatch = 0
    for ev, frames in cand.items():
        best = None
        for (ts, src), recs in frames.items():
            if not any(calibration.observe(r, r["payout"]) for r in recs):
                continue
            key = (abs(recs[0]["hours"] - H_TARGET), 0 if src == "recorded" else 1, ts)
            if best is None or key < best[0]:
                best = (key, ts, src, recs)
        if best is None:
            continue
        _, ts, src, recs = best
        rungs, oneside = [], []
        for r in recs:
            o = calibration.observe(r, r["payout"])
            if o is None:
                oneside.append(r)
                continue
            na = r["na"] if r["na"] is not None else 1.0 - r["yb"]
            if abs(na - (1.0 - r["yb"])) > 1e-9:
                na_mismatch += 1
            f = r["fee"] or []
            mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
            fee = calibration.fee_per_contract(na, mult)
            rungs.append(dict(id=r["id"], floor=r["floor"], mid=o["mid"], spread=o["spread"], yb=r["yb"], ya=r["ya"], na=na,
                              mult=mult, fee=fee, payout=r["payout"], ybs=r["ybs"],
                              net=((1.0 - r["payout"]) - na - fee) * 100.0))
        events[recs[0]["series"]][ev] = dict(event=ev, series=recs[0]["series"], close=recs[0]["close"], ts=ts, src=src,
                                             hours=recs[0]["hours"], rungs=sorted(rungs, key=lambda x: x["mid"]), oneside=oneside)
    return events, na_mismatch


def kept(rungs, cap):
    return [r for r in rungs if MID_LO <= round(r["mid"], 6) < MID_HI and r["spread"] <= cap + 1e-9]


def cell_events(evs, cap):
    """events with >= 1 kept rung, ordered by (close, id); x = event mean net."""
    out = []
    for e in evs.values():
        k = kept(e["rungs"], cap)
        if not k:
            continue
        out.append(dict(e, kept=k, x=mean([r["net"] for r in k]), hits=sum(1 for r in k if r["payout"] == 1.0),
                        hitrate=mean([r["payout"] for r in k]), midmean=mean([r["mid"] for r in k]) / 100.0,
                        half=mean([r["spread"] for r in k]) / 2.0, feec=mean([r["fee"] for r in k]) * 100.0))
    out.sort(key=lambda e: (e["close"], e["event"]))
    return out


def winloss(evs):
    xs = [e["x"] for e in evs]
    wins = [x for x in xs if x > 0]
    loss = [-x for x in xs if x < 0]
    nl = len(loss)
    share = nl / len(xs)
    if wins and loss:
        be = mean(wins) / (mean(wins) + mean(loss))
    else:
        be = None
    return nl, share, be, (mean(wins) if wins else None), (mean(loss) if loss else None)


# ------------------------------------------------------------------------------------------ LOO
def loo(evs):
    pools_ge6 = 0
    per_event = []
    rms_all = []
    n_rungs_kept = n_rungs_scored = n_no_pool = n_no_straddle = 0
    for e in evs:
        pool = [r for r in e["rungs"] if r["floor"] is not None and 3.0 < round(r["mid"], 6) < 97.0 and r["spread"] <= 10.0 + 1e-9]
        if len(pool) >= 6:
            pools_ge6 += 1
        scored = []
        for r in e["kept"]:
            n_rungs_kept += 1
            others = [p for p in pool if p["id"] != r["id"]]
            if r["floor"] is None or len(others) < 5:
                n_no_pool += 1
                continue
            if not (any(p["mid"] < 50.0 for p in others) and any(p["mid"] >= 50.0 for p in others)):
                n_no_straddle += 1
                continue
            mu, sd, rms = fit_normal([(p["floor"], p["mid"] / 100.0) for p in others])
            pno = Phi((r["floor"] - mu) / max(sd, 1e-9))
            n_rungs_scored += 1
            rms_all.append(rms)
            scored.append(dict(loo=(pno - r["na"] - r["fee"]) * 100.0, real=r["net"],
                               fit_err=((1.0 - r["payout"]) - pno) * 100.0, mkt_err=((1.0 - r["payout"]) - (1.0 - r["mid"] / 100.0)) * 100.0))
        if scored:
            per_event.append(dict(event=e["event"], loo=mean([s["loo"] for s in scored]), real=mean([s["real"] for s in scored]),
                                  fit_err=mean([s["fit_err"] for s in scored]), mkt_err=mean([s["mkt_err"] for s in scored]), n=len(scored)))
    return dict(pools_ge6=pools_ge6, per_event=per_event, rungs_kept=n_rungs_kept, rungs_scored=n_rungs_scored,
                no_pool=n_no_pool, no_straddle=n_no_straddle, rms=rms_all)


# ------------------------------------------------------------------------------------------ sizing
def pct(sorted_vals, q):
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos)); hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def size_event(e):
    k = len(e["kept"])
    per = BUDGET / k
    pnl = cost = fees = 0.0
    contracts = skipped = 0
    max_rung = 0.0
    rows = []
    for r in e["kept"]:
        c = int(math.floor(per / r["na"] + 1e-9))
        if c <= 0:
            skipped += 1
            rows.append((r, 0))
            continue
        fee = kalshi_fee(r["na"], c, r["mult"])
        pnl += c * ((1.0 - r["payout"]) - r["na"]) - fee
        cost += c * r["na"]; fees += fee; contracts += c
        max_rung = max(max_rung, c * r["na"] + fee)
        rows.append((r, c))
    return dict(pnl=pnl, cost=cost, fees=fees, contracts=contracts, skipped=skipped, max_rung=max_rung, rows=rows)


# ------------------------------------------------------------------------------------------ analysis
def analyse(label, group, cap, events, detail):
    W()
    W("=" * 150)
    W(f"{label}: series {PRIMARY}, rule: YES mid in [{MID_LO:g},{MID_HI:g})c two-sided, spread <= {cap:g}c, frame nearest {H_TARGET:g}h in "
      f"[{H_LO:g},{H_HI:g})h before close, buy NO at the ask, fee ceil(0.07*C*P*(1-P)), hold")
    W("=" * 150)
    nat = events[PRIMARY]
    E = cell_events(nat, cap)
    n = len(E)
    W(f"events with a usable frame {len(nat)}; events in the cell (>= 1 kept rung) {n}; usable-frame events with no kept rung {len(nat) - n}; "
      f"kept rungs {sum(len(e['kept']) for e in E)}; first close {fmt_ts(E[0]['close'])}, last {fmt_ts(E[-1]['close'])}")
    xs = [e["x"] for e in E]
    res = {}
    # a. headline
    r_full = boot_ci(xs, SEED["full"])
    res["full"] = (mean(xs), r_full)
    S(group, f"[{group}] HEADLINE net cents per contract (mean over {n} events of the event-mean): {f2(mean(xs))}  90% event-bootstrap {ci(r_full)}")
    # per-rung pooled, descriptive
    allk = [r for e in E for r in e["kept"]]
    S(group, f"[{group}] rung-pooled net {f2(mean([r['net'] for r in allk]))}c over {len(allk)} rungs (descriptive; rungs of one event are not independent)")
    # b. hit vs mid
    hit_ev = mean([e["hitrate"] for e in E]); mid_ev = mean([e["midmean"] for e in E])
    hm = [(e["hitrate"] - e["midmean"]) * 100.0 for e in E]
    r_hm = boot_ci(hm, SEED["hitmid"])
    S(group, f"[{group}] event-weighted YES hit rate {hit_ev:.4f} vs mean mid {mid_ev:.4f}: hit-minus-mid {f2(mean(hm))}c  90% bootstrap {ci(r_hm)}")
    S(group, f"[{group}] rung-pooled YES hits {sum(1 for r in allk if r['payout'] == 1.0)}/{len(allk)} = {mean([r['payout'] for r in allk]):.4f}, mean mid "
             f"{mean([r['mid'] for r in allk]) / 100.0:.4f}")
    hs = mean([e["half"] for e in E]); fe = mean([e["feec"] for e in E])
    S(group, f"[{group}] identity (event-weighted cents): net {f2(mean(xs))} = -(hit-mid) {f2(-mean(hm))} - half-spread {-hs:+.2f} - fee {-fe:+.2f} "
             f"(sum {(-mean(hm) - hs - fe):+.2f})")
    for lo, hi, nm_ in ((10.0, 25.0, "[10,25)"), (25.0, 50.0, "[25,50)")):
        sub = []
        for e in E:
            k = [r for r in e["kept"] if lo <= round(r["mid"], 6) < hi]
            if k:
                sub.append((e, k))
        if sub:
            S(group, f"[{group}] bucket {nm_}: events {len(sub)}, rungs {sum(len(k) for _, k in sub)}, YES hits {sum(sum(1 for r in k if r['payout'] == 1.0) for _, k in sub)}, "
                     f"mean mid {mean([mean([r['mid'] for r in k]) for _, k in sub]):.2f}c, event-weighted net {f2(mean([mean([r['net'] for r in k]) for _, k in sub]))}c")
    # c. slope
    if detail:
        def build(ev_list):
            X, Y, Wt = [], [], []
            for e in ev_list:
                k = e["kept"]
                for r in k:
                    X.append(logit(r["mid"] / 100.0)); Y.append(r["payout"]); Wt.append(1.0 / len(k))
            return X, Y, Wt
        X, Y, Wt = build(E)
        fitab = logit_fit(X, Y, Wt)
        fito = logit_fit(X, Y, Wt, offset_only=True)
        for nm_, off, seed in (("slope", False, SEED["slope"]), ("offset", True, SEED["offset"])):
            rng = random.Random(seed)
            vals = []; bad = 0
            for _ in range(B):
                samp = [E[rng.randrange(n)] for _ in range(n)]
                x2, y2, w2 = build(samp)
                f = logit_fit(x2, y2, w2, offset_only=off)
                if f is None or not f[2]:
                    bad += 1
                    continue
                vals.append(f[1] if not off else f[0])
            vals.sort()
            lo_hi = (vals[int(0.05 * len(vals))], vals[min(len(vals) - 1, int(0.95 * len(vals)))]) if len(vals) > 100 else None
            if not off:
                S(group, f"[{group}] logistic YES ~ logit(mid): intercept {fitab[0]:+.3f}, slope {fitab[1]:+.3f} (converged {fitab[2]}); slope 90% bootstrap {ci(lo_hi)} "
                         f"(percentiles of the {len(vals)} usable resamples; {bad} excluded)")
            else:
                S(group, f"[{group}] offset-only logit(p) = logit(mid) + c: c {fito[0]:+.3f} (converged {fito[2]}); c 90% bootstrap {ci(lo_hi)} "
                         f"({len(vals)} usable resamples; {bad} excluded)")
    # d. halves
    h = (n + 1) // 2
    E1, E2 = E[:h], E[h:]
    for nm_, EE, seed in (("first half", E1, SEED["h1"]), ("second half", E2, SEED["h2"])):
        x_ = [e["x"] for e in EE]
        r_ = boot_ci(x_, seed)
        res[nm_] = (mean(x_), r_)
        S(group, f"[{group}] {nm_}: {len(EE)} events {fmt_ts(EE[0]['close'])[:10]}..{fmt_ts(EE[-1]['close'])[:10]}: net {f2(mean(x_))}c  90% bootstrap {ci(r_)}  "
                 f"hit {mean([e['hitrate'] for e in EE]):.3f} vs mid {mean([e['midmean'] for e in EE]):.3f}")
    if detail:
        for nm_, src, seed in (("recorded-frame events", "recorded", SEED["rec"]), ("candle-frame events", "candle", SEED["can"])):
            EE = [e for e in E if e["src"] == src]
            if not EE:
                S(group, f"[{group}] {nm_}: 0 events")
                continue
            x_ = [e["x"] for e in EE]
            r_ = boot_ci(x_, seed) if len(EE) >= 5 else None
            S(group, f"[{group}] {nm_}: {len(EE)} events, rungs {sum(len(e['kept']) for e in EE)}: net {f2(mean(x_))}c  90% bootstrap "
                     f"{ci(r_) if len(EE) >= 5 else 'n < 5'}")
    # e. worst events and win/loss
    srt = sorted(E, key=lambda e: e["x"])
    for i, e in enumerate(srt[:3]):
        S(group, f"[{group}] worst #{i + 1}: {e['event']} close {fmt_ts(e['close'])[:10]} x_e {e['x']:+.2f}c, kept rungs {len(e['kept'])}, YES hits {e['hits']}")
    nl, share, be, aw, al = winloss(E)
    res["loss"] = (nl, share, be)
    S(group, f"[{group}] losing events {nl}/{n} = loss share {share:.4f}; avg win {f2(aw)}c, avg loss {f2(-al if al is not None else None)}c; break-even loss share "
             f"{'n/a' if be is None else f'{be:.4f}'}; worst three events mean {f2(mean([e['x'] for e in srt[:3]]))}c")
    if detail:
        W("   weekday table (descriptive only):")
        by = collections.defaultdict(list)
        for e in E:
            by[datetime.datetime.fromtimestamp(e["close"], UTC).weekday()].append(e)
        for d in range(7):
            if d in by:
                EE = by[d]
                S(group, f"[{group}]   {['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][d]}: events {len(EE)}, net {f2(mean([e['x'] for e in EE]))}c, losing {sum(1 for e in EE if e['x'] < 0)}")
    # 4. LOO
    L = loo(E)
    pe = L["per_event"]
    S(group, f"[{group}] LOO: events whose fit pool has >= 6 rungs (every rung has >= 5 others) {L['pools_ge6']}/{n}; kept rungs {L['rungs_kept']}, "
             f"unscored (< 5 others) {L['no_pool']}, unscored (others do not straddle 50c) {L['no_straddle']}, scored {L['rungs_scored']}; events scored {len(pe)}")
    if pe:
        loo_x = [p["loo"] for p in pe]
        r_l = boot_ci(loo_x, SEED["loo"])
        res["loo"] = (mean(loo_x), r_l)
        S(group, f"[{group}] LOO net per contract (P(NO)_fit - NO ask - fee, event-weighted over {len(pe)} events): {f2(mean(loo_x))}c  90% bootstrap {ci(r_l)}")
        S(group, f"[{group}]   same scored rungs: realised net {f2(mean([p['real'] for p in pe]))}c; mean (NO outcome - fit P(NO)) {f2(mean([p['fit_err'] for p in pe]))}c; "
                 f"mean (NO outcome - market (1-mid)) {f2(mean([p['mkt_err'] for p in pe]))}c; median LOO-fit rms {st.median(L['rms']):.4f}")
    else:
        res["loo"] = (None, None)
        S(group, f"[{group}] LOO: no event scored")
    # 5. executability and 7. sizing
    if detail:
        pop = [r for e in nat.values() for r in e["rungs"] if MID_LO <= round(r["mid"], 6) < MID_HI]
        sp = [r["spread"] for r in pop]
        S(group, f"[{group}] executability (all usable-frame events): two-sided rungs with mid in [10,50): {len(pop)}; spread <= 5c {sum(1 for s in sp if s <= 5 + 1e-9) / len(pop):.3f}; "
                 f"<= 10c {sum(1 for s in sp if s <= 10 + 1e-9) / len(pop):.3f}; median spread {st.median(sp):.1f}c, mean {mean(sp):.2f}c; "
                 f"NO ask present (0 < na < 1) {sum(1 for r in pop if 0 < r['na'] < 1) / len(pop):.3f}")
        one = [r for e in nat.values() for r in e["oneside"] if r["ya"] is not None and 0.10 <= r["ya"] <= 0.50 and (r["yb"] is None or r["yb"] <= 0)]
        n_one = sum(len(e["oneside"]) for e in nat.values())
        S(group, f"[{group}]   one-sided settled rungs in the chosen frames {n_one}; of those with a YES ask in [10c,50c] and no YES bid (no NO ask exists) {len(one)}")
        recs_ev = [e for e in E if e["src"] == "recorded"]
        sz = [size_event(e) for e in E]
        if recs_ev:
            sizes, fill_ok, fill_n = [], 0, 0
            for e, s in zip(E, sz):
                if e["src"] != "recorded":
                    continue
                for r, c in s["rows"]:
                    sizes.append(r["ybs"] or 0.0)
                    fill_n += 1
                    if c > 0 and math.floor(0.5 * (r["ybs"] or 0.0)) >= c:
                        fill_ok += 1
            S(group, f"[{group}]   recorded frames: {len(recs_ev)} events, {fill_n} kept rungs; displayed NO-ask size (YES bid size) median {st.median(sizes):.0f}, min {min(sizes):.0f}, "
                     f"max {max(sizes):.0f}; kept rungs where floor(0.5*displayed) >= sized contracts: {fill_ok}/{fill_n}")
        else:
            S(group, f"[{group}]   recorded frames: no events in the cell")
        S(group, f"[{group}]   candle frames: displayed size is 0 (unknown); nothing is claimed about depth")
        pn = sorted(s["pnl"] for s in sz)
        W(f"   SIZING: ${BUDGET:.0f} of NO cost per event split equally over the event's kept rungs; contracts = floor(share / ask); fee on the actual lot")
        S(group, f"[{group}] sizing: contracts per event mean {mean([s['contracts'] for s in sz]):.1f}, min {min(s['contracts'] for s in sz)}, max {max(s['contracts'] for s in sz)}; "
                 f"rungs skipped (0 contracts) {sum(s['skipped'] for s in sz)}")
        worst_cost = max(s["cost"] + s["fees"] for s in sz)
        S(group, f"[{group}] sizing: NO cost + fees per event mean ${mean([s['cost'] + s['fees'] for s in sz]):.2f}, max ${worst_cost:.2f} (= worst-case event loss if every rung resolved YES); "
                 f"largest single rung cost+fee ${max(s['max_rung'] for s in sz):.2f}; limit per market ${0.005 * POD:.0f}; budget at which the largest worst-case event loss = $470: ${BUDGET * 470.0 / worst_cost:.0f}")
        for nm_, v in (("mean", mean(pn)), ("worst", pn[0]), ("5th percentile", pct(pn, 0.05))):
            S(group, f"[{group}] sizing: event P&L {nm_} ${v:+.2f} = {v / ROOKIE * 100:+.2f}% of a ${ROOKIE:.0f} Rookie, {v / POD * 100:+.3f}% of ${POD:.0f}")
        S(group, f"[{group}] sizing: event-sum over {n} events ${math.fsum(pn):+.2f}; events with P&L < 0: {sum(1 for p in pn if p < 0)}")
    return dict(res=res, E=E)


def placebo(events, cap, group, detail):
    W()
    W(f"--- PLACEBO (same rule, spread <= {cap:g}c) ---")
    allx = {}
    qual = []
    for i, s in enumerate(PLACEBOS):
        E = cell_events(events[s], cap)
        n = len(E)
        if n == 0:
            S(group, f"[{group}] placebo {s}: usable-frame events {len(events[s])}, events in the cell 0")
            continue
        xs = [e["x"] for e in E]
        r_ = boot_ci(xs, SEED["placebo"] + i) if n >= 2 else None
        nl, share, be, _, _ = winloss(E)
        hm = mean([(e["hitrate"] - e["midmean"]) * 100.0 for e in E])
        ok = n >= 10
        if ok:
            qual.append(s)
            allx[s] = xs
        S(group, f"[{group}] placebo {s}: usable-frame events {len(events[s])}, events in the cell {n}, rungs {sum(len(e['kept']) for e in E)}: net {f2(mean(xs))}c "
                 f"90% bootstrap {ci(r_)}; hit-minus-mid {f2(hm)}c; loss share {share:.3f}; {'IN pooled placebo' if ok else 'EXCLUDED (< 10 events)'}")
    pooled = [x for s in qual for x in allx[s]]
    return qual, pooled


def diff_ci(a, b, seed):
    rng = random.Random(seed)
    na, nb = len(a), len(b)
    out = []
    for _ in range(B):
        ma = math.fsum(a[rng.randrange(na)] for _ in range(na)) / na
        mb = math.fsum(b[rng.randrange(nb)] for _ in range(nb)) / nb
        out.append(ma - mb)
    out.sort()
    return out[499], out[9499]


def verdict(group, label, ana, qual, pooled, events):
    res = ana["res"]
    E = ana["E"]
    xs = [e["x"] for e in E]
    W()
    W(f"--- {label}: POOLED PLACEBO AND VERDICT ---")
    if not pooled:
        W("no qualifying placebo series")
        return None
    r_p = boot_ci(pooled, SEED["pooled"])
    S(group, f"[{group}] pooled placebo ({', '.join(qual)}): events {len(pooled)}, net {f2(mean(pooled))}c  90% bootstrap {ci(r_p)}")
    d = mean(xs) - mean(pooled)
    r_d = diff_ci(xs, pooled, SEED["diff"])
    S(group, f"[{group}] natgas minus pooled placebo: {f2(d)}c  90% bootstrap {ci(r_d)}")
    t1 = res["first half"][1] is not None and res["first half"][1][0] > 0
    t2 = res["second half"][1] is not None and res["second half"][1][0] > 0
    t3 = res["loo"][0] is not None and res["loo"][0] > 0
    nl, share, be = res["loss"]
    t4 = be is not None and share < be
    t5 = r_d[0] > 0
    tests = [("T1 first-half bootstrap lower bound > 0", t1, f"lower {res['first half'][1][0]:+.2f}" if res["first half"][1] else "n/a"),
             ("T2 second-half bootstrap lower bound > 0", t2, f"lower {res['second half'][1][0]:+.2f}" if res["second half"][1] else "n/a"),
             ("T3 LOO net per contract > 0", t3, f"LOO {f2(res['loo'][0])}"),
             ("T4 loss share < break-even loss share", t4, f"{share:.4f} vs {'n/a' if be is None else f'{be:.4f}'}"),
             ("T5 natgas minus pooled placebo, bootstrap lower bound > 0", t5, f"lower {r_d[0]:+.2f}")]
    for name, ok, detail_ in tests:
        S(group, f"[{group}] {name}: {'PASS' if ok else 'FAIL'} ({detail_})")
    allp = all(t[1] for t in tests)
    W(f"[{group}] VERDICT ({label}): {'SUPPORTED FOR A FORWARD TEST' if allp else 'NOT SUPPORTED'} ({sum(1 for t in tests if t[1])}/5 tests pass)")
    return allp


# ------------------------------------------------------------------------------------------ reconciliation
def reconcile(events):
    W()
    W("--- RECONCILIATION to the lead (scripts/calibration.py --history cells; per-market frame, no spread filter) ---")
    obs, info = calibration.build_observations(DATA, PRIMARY, True)
    ob = [o for o in obs if o["series"] == PRIMARY and o["horizon"] == "0-2h"]
    for price in ("10-25", "25-50"):
        sub = [o for o in ob if o["price"] == price]
        mean_, _, _, nev, _ = calibration.cluster_stats([(o["event"], o["no_net"]) for o in sub])
        S("recon", f"[recon] calibration.py cell NATGASD 0-2h {price}: events {nev}, rungs {len(sub)}, YES hits {sum(1 for o in sub if o['hit'] == 1.0)}, "
                   f"mean mid {mean([o['mid'] for o in sub]):.1f}c, NO net event mean {f2(mean_)}c")
    nat = events[PRIMARY]
    for cap, name in ((1000.0, "my event-frame rule, no spread filter"), (CAP_VARIANT, "my rule, spread <= 10c"), (CAP_PRIMARY, "my rule, spread <= 5c (primary)")):
        E = cell_events(nat, cap)
        for lo, hi in ((10.0, 25.0), (25.0, 50.0), (10.0, 50.0)):
            sub = [(e, [r for r in e["kept"] if lo <= round(r["mid"], 6) < hi]) for e in E]
            sub = [(e, k) for e, k in sub if k]
            if sub:
                S("recon", f"[recon] {name}, mid [{lo:g},{hi:g}): events {len(sub)}, rungs {sum(len(k) for _, k in sub)}, YES hits {sum(sum(1 for r in k if r['payout'] == 1.0) for _, k in sub)}, "
                           f"NO net event mean {f2(mean([mean([r['net'] for r in k]) for _, k in sub]))}c")


# ------------------------------------------------------------------------------------------ main
def main():
    W("p3-shoulder-sell-history-2026-12-25: buy NO on the 10-50c YES shoulders of KXNATGASD 0.5-2h before the close (history candles + recorded frames)")
    W(f"repo data: {DATA}; seeds {SEED}; B = {B}")
    cand, outcomes, non_binary, info = scan()
    events, na_mismatch = make_events(cand)
    W(f"frames scanned: candle {info['frames_candle']}, recorded {info['frames_recorded']}; settled binary markets {len(outcomes)}, non-binary outcomes excluded {non_binary}")
    W(f"records where na differs from 1 - yb by > 1e-9: {na_mismatch}")
    W("events with a usable frame per series (frame section; no outcome statistic below this line until the sections that say so):")
    for s in SERIES:
        ev = events[s]
        srcs = collections.Counter(e["src"] for e in ev.values())
        W(f"  {s}: {len(ev)} events (candle {srcs['candle']}, recorded {srcs['recorded']}), rungs two-sided in frame {sum(len(e['rungs']) for e in ev.values())}")
    nat = events[PRIMARY]
    W("KXNATGASD events, chosen frame (event, close, source, hours before close, two-sided rungs):")
    for e in sorted(nat.values(), key=lambda e: (e["close"], e["event"])):
        W(f"  {e['event']} close {fmt_ts(e['close'])} {e['src']:8s} {e['hours']:.3f}h two-sided rungs {len(e['rungs'])}")
    bad_floor = sum(1 for e in nat.values() for r in e["rungs"] if r["floor"] is None)
    W(f"KXNATGASD two-sided rungs without a numeric floor: {bad_floor}")

    reconcile(events)

    ana = analyse("PRIMARY", "primary", CAP_PRIMARY, events, True)
    W("   per-event list (event, source, kept rungs, YES hits, x_e cents):")
    for e in ana["E"]:
        W(f"   {e['event']} {e['src']:8s} k={len(e['kept'])} hits={e['hits']} x_e={e['x']:+.2f}")
    qual, pooled = placebo(events, CAP_PRIMARY, "primary", True)
    v_primary = verdict("primary", "PRIMARY", ana, qual, pooled, events)

    ana_v = analyse("EXPLORATORY VARIANT (spread <= 10c; does not change the verdict)", "variant", CAP_VARIANT, events, False)
    qual_v, pooled_v = placebo(events, CAP_VARIANT, "variant", False)
    v_variant = verdict("variant", "EXPLORATORY VARIANT", ana_v, qual_v, pooled_v, events)

    W()
    W("=" * 150)
    W("MULTIPLE-TESTING COUNT (statistic lines routed through the counter; each carries one estimate, its interval or its p, or one table row)")
    for g in ("recon", "primary", "variant"):
        W(f"  {g}: {COUNT[g]}")
    W(f"  total statistic lines: {sum(COUNT.values())}; decision tests T1-T5: 5 (primary); exploratory variants run: 1 (spread <= 10c); bootstrap resamples per interval {B}")
    W(f"FINAL (primary, pre-registered): {'SUPPORTED FOR A FORWARD TEST' if v_primary else 'NOT SUPPORTED'}")
    W(f"(variant, exploratory, for information only): {'all five pass' if v_variant else 'not all five pass'}")


if __name__ == "__main__":
    main()
