#!/usr/bin/env python3
"""P4 / CRACK-210 K2: can the registered rule tell a ladder that IGNORES a 0.66c-1.33c step from one that EMBEDS it?

Paper money, research only. Reads the synced ledger (data/ read-only) through engine.panel. Run from the repo root:
    python3 -I research/notes/p4-k2-power-2026-12-27.py > research/notes/p4-k2-power-2026-12-27.out.txt

K2 as registered (research/ideas/CRACK-210.md): at the first frame where the weekly ladder W-11JAN has >= 4 interior two-sided
rungs, e_hat = (D_w11 - D_w04) / 1.2c, D_w = (centre of that weekly ladder) - (centre of the daily ladder open in the same frame), in
cents, W-04JAN being the no-step control. e_hat >= 0.6  <=>  D_w11 - D_w04 >= +0.72c  =>  "embedded", no probe.
Here: for every consecutive pair of weekly events in the ledger, the same quantity D_w(event) - D_w(previous week) is computed. In the
past there is no step, so its spread is the PURE NOISE of the rule (real week-to-week change in the ladder's expected drift plus the
centre estimator's error). Power and error rates follow from that spread.

PRE-DECLARED CHOICES (written before any number was computed; every deviation is a separate, counted "look" below):
  P1 interior two-sided rung: yb and ya both quoted, 0 < yb <= ya < 1, mid strictly inside (0.04, 0.96) (the band the desk's earlier
     normal-ladder fit used, p4-tax-steps-2026-12-25-ladder.py). No size filter (history frames carry no sizes), no spread filter.
  P2 listing frame of a weekly event = its first frame, before its close, with >= 4 interior two-sided rungs AND lead >= 5.0 days
     (a frame at 1.2 days lead is not a listing frame; see the 12-21 event).
  P3 PRIMARY centre estimator = normal fit by least squares on the rung mids: minimise sum (1 - Phi((K - mu)/sd) - mid)^2 over the
     interior rungs, coarse-to-fine search (the method behind CRACK-210's "normal fit sd 3.63c"). Weekly needs >= 4 points (the K2
     trigger); daily needs >= 3 (two parameters), because a daily ladder often has only 2-6 interior rungs.
  P4 daily ladder "open in the same frame" = the nearest-closing daily event present in that frame (as the P4 bot picks its anchor). If
     its centre cannot be computed in that frame, D_w is missing for that week (no fall-back to another frame or event) = STRICT.
  P5 consecutive weeks = weekly closes 6.5 to 7.5 days apart, both with a D_w.
  P6 K2 verdict thresholds for "usable" (fixed now): the rule is usable only if, with the observed sd, P(false 'embedded' | ladder
     ignores) <= 0.20 AND P(false 'not embedded' | ladder embeds a 0.66c step) <= 0.20, for gas.
Everything else printed (other estimators, band widths, spread filter, joint frame) is a SENSITIVITY, listed in the looks ledger.
"""
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as bot  # noqa: E402  (bot.crossing / rung_value / probit: the P4 bots' own estimator)

DATA = ROOT / "data"
FUELS = {"gas": ("KXAAAGASW", "KXAAAGASD"), "diesel": ("KXDIESELW", "KXDIESELD")}
ALL = {s for p in FUELS.values() for s in p}
THRESH = 0.72                 # 0.6 x 1.2c, cents
STEPS = (0.0, 0.33, 0.66, 1.0, 1.33)
SEED = 20261227
LOOKS = []


def look(label):
    LOOKS.append(label)


def utc(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def Phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ------------------------------------------------------------------------------------------------------ load
def load():
    meta, snap, src = {}, defaultdict(dict), {}
    n = {"hist": 0, "rec": 0}
    skipped = 0
    for tag, it in (("hist", panel.history_frames(DATA)), ("rec", panel.frames(DATA))):
        for fr in it:
            if fr.get("ok") is False:
                continue
            ts = float(fr["ts"])
            n[tag] += 1
            src[ts] = tag
            for m in fr["markets"]:
                ser = m.get("series")
                if ser not in ALL:
                    continue
                st = m.get("strike") or {}
                if st.get("type") not in ("greater", "greater_or_equal") or st.get("floor") is None:
                    skipped += 1
                    continue
                ev, k = m["event"], float(st["floor"])
                mt = meta.setdefault(ev, {"ser": ser, "close": float(m["close"]), "open": m.get("open"), "strikes": set()})
                mt["strikes"].add(k)
                snap[ts].setdefault(ev, {})[k] = (m.get("yb"), m.get("ya"))
    evts = defaultdict(list)
    for ts in sorted(snap):
        for ev in snap[ts]:
            evts[ev].append(ts)
    return meta, snap, src, evts, n, skipped


# ------------------------------------------------------------------------------------------------------ centres
def interior(q, lo=0.04, hi=0.96, smax=None):
    out = []
    for k, (yb, ya) in q.items():
        if yb is None or ya is None or not (0.0 < yb <= ya < 1.0):
            continue
        mid = 0.5 * (yb + ya)
        if lo < mid < hi and (smax is None or ya - yb <= smax + 1e-9):
            out.append((k, mid))
    return sorted(out)


def fit_normal(pts):
    """(mu, sd) minimising sum (P(S > K) - mid)^2, P = 1 - Phi((K-mu)/sd); coarse grid then local pattern search."""
    def sse(mu, sd):
        return sum((0.5 * math.erfc((k - mu) / (sd * math.sqrt(2.0))) - p) ** 2 for k, p in pts)
    ks = [k for k, _ in pts]
    mus = [min(ks) - 0.05 + 0.002 * i for i in range(int((max(ks) - min(ks) + 0.10) / 0.002) + 1)]
    sds = [0.002 * 1.15 ** i for i in range(40)]
    best = min(((sse(mu, sd), mu, sd) for mu in mus for sd in sds))
    _, mu, sd = best
    for step in (0.001, 0.0004, 0.0002, 0.0001, 0.00004, 0.00002):
        for _ in range(4):
            cand = [(sse(mu + i * step, sd + j * step), mu + i * step, sd + j * step)
                    for i in range(-4, 5) for j in range(-4, 5) if sd + j * step > 0.0005]
            b = min(cand)
            if b[1] == mu and b[2] == sd:
                break
            _, mu, sd = b
    return mu, sd


def fit_ols(pts):
    """probit-OLS centre (the p4-wd-anchor 'OLS median'): regress probit(mid) on K, centre = K where it crosses 0."""
    z = [(k, bot.probit(p)) for k, p in pts]
    mx, mz = sum(k for k, _ in z) / len(z), sum(v for _, v in z) / len(z)
    sxx = sum((k - mx) ** 2 for k, _ in z)
    if sxx <= 0:
        return None
    b = sum((k - mx) * (v - mz) for k, v in z) / sxx
    return None if b >= 0 else mx - mz / b


def cross_bot(strikes, q):
    """The P4 bot's own crossing() over the event's FULL strike list (a rung absent from the frame is an unusable rung)."""
    rows = []
    for k in sorted(strikes):
        yb, ya = q.get(k, (None, None))
        m = SimpleNamespace(yb=yb, ya=ya)
        rows.append((k, bot.rung_value(m), m))
    cx = bot.crossing(rows)
    return None if cx is None else cx["x"]


def centre(est, q, strikes, nmin, band=(0.04, 0.96), smax=None):
    pts = interior(q, band[0], band[1], smax)
    if len(pts) < nmin:
        return None
    if est == "normal":
        return fit_normal(pts)[0]
    if est == "ols":
        return fit_ols(pts) if len(pts) >= 3 else None
    if est == "bot":
        return cross_bot(strikes, q)
    raise ValueError(est)


# ------------------------------------------------------------------------------------------------------ K2 quantity
def listing_frame(ev, meta, snap, evts, band, smax):
    """First frame before close with >= 4 interior two-sided rungs; (ts, n_interior) or None."""
    for ts in evts[ev]:
        if ts >= meta[ev]["close"]:
            break
        n = len(interior(snap[ts][ev], band[0], band[1], smax))
        if n >= 4:
            return ts, n
    return None


def daily_at(ts, dser, meta, snap):
    """Nearest-closing daily event of series dser present in frame ts (still open), or None."""
    c = [(meta[e]["close"], e) for e in snap[ts] if meta[e]["ser"] == dser and meta[e]["close"] > ts]
    return min(c)[1] if c else None


def dw_at(ts, wev, dser, est, meta, snap, band, smax):
    """(D_w in cents, why-not) at frame ts."""
    cw = centre(est, snap[ts][wev], meta[wev]["strikes"], 4, band, smax)
    if cw is None:
        return None, "W centre not computable"
    dev = daily_at(ts, dser, meta, snap)
    if dev is None:
        return None, "no daily ladder open in the frame"
    cd = centre(est, snap[ts][dev], meta[dev]["strikes"], 3, band, smax)
    if cd is None:
        return None, f"daily centre not computable ({len(interior(snap[ts][dev], band[0], band[1], smax))} interior)"
    return 100.0 * (cw - cd), ""


def weekly_table(fuel, est, meta, snap, evts, mode="strict", band=(0.04, 0.96), smax=None, min_lead=5.0, joint_h=24.0):
    """{event: row} for every weekly event of the fuel, with the K2 frame and D_w."""
    wser, dser = FUELS[fuel]
    rows = {}
    for ev in sorted((e for e in meta if meta[e]["ser"] == wser), key=lambda e: meta[e]["close"]):
        r = {"close": meta[ev]["close"], "open": meta[ev]["open"], "first_any": evts[ev][0], "lf": None, "n_int": 0, "lead": None,
             "dw": None, "why": "", "ts": None, "jlag_h": None}
        lf = listing_frame(ev, meta, snap, evts, band, smax)
        if lf is None:
            r["why"] = "never >= 4 interior two-sided rungs"
            rows[ev] = r
            continue
        r["lf"], r["n_int"] = lf
        r["lead"] = (meta[ev]["close"] - lf[0]) / 86400.0
        if r["lead"] < min_lead:
            r["why"] = f"first >=4 frame is at {r['lead']:.2f} d lead: no listing frame in the ledger"
            rows[ev] = r
            continue
        ts0 = lf[0]
        dw, why = dw_at(ts0, ev, dser, est, meta, snap, band, smax)
        if dw is not None:
            r.update(dw=dw, ts=ts0, jlag_h=0.0)
        elif mode == "joint":
            for ts in evts[ev]:
                if ts <= ts0 or ts > ts0 + joint_h * 3600.0 or ts >= meta[ev]["close"]:
                    continue
                dw2, _ = dw_at(ts, ev, dser, est, meta, snap, band, smax)
                if dw2 is not None:
                    r.update(dw=dw2, ts=ts, jlag_h=(ts - ts0) / 3600.0)
                    break
        if r["dw"] is None:
            r["why"] = why
        rows[ev] = r
    return rows



def cdets(r, fuel, meta, snap):
    """'W centre $, W sd c, D centre $' of a weekly row at its K2 frame (normal fit), for the table."""
    if r["dw"] is None:
        return "     -        -         -   "
    ts = r["ts"]
    wev = [e for e in snap[ts] if meta[e]["ser"] == FUELS[fuel][0] and abs(meta[e]["close"] - r["close"]) < 1][0]
    mu, sg = fit_normal(interior(snap[ts][wev]))
    dev = daily_at(ts, FUELS[fuel][1], meta, snap)
    cd = fit_normal(interior(snap[ts][dev]))[0]
    return f"{mu:7.4f}   {100 * sg:6.2f}   {cd:7.4f}"


def pairs_of(rows, src_ok=None):
    """Consecutive-week differences D_w(event) - D_w(previous week), cents, in time order: [(event, delta)]."""
    ev = [e for e in sorted(rows, key=lambda e: rows[e]["close"]) if rows[e]["dw"] is not None and (src_ok is None or src_ok(e))]
    out = []
    for a, b in zip(ev, ev[1:]):
        gap = (rows[b]["close"] - rows[a]["close"]) / 86400.0
        if 6.5 <= gap <= 7.5:
            out.append((b, rows[b]["dw"] - rows[a]["dw"]))
    return out


# ------------------------------------------------------------------------------------------------------ statistics
def mean(v):
    return sum(v) / len(v)


def sd(v):
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def mad_sd(v):
    m = median(v)
    return 1.4826 * median([abs(x - m) for x in v])


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def sd_ci(s, n):
    from scipy.stats import chi2
    return s * math.sqrt((n - 1) / chi2.ppf(0.975, n - 1)), s * math.sqrt((n - 1) / chi2.ppf(0.025, n - 1))


def lag1(v):
    m = mean(v)
    num = sum((a - m) * (b - m) for a, b in zip(v, v[1:]))
    den = sum((a - m) ** 2 for a in v)
    return num / den if den else float("nan")


def summarize(label, deltas, dws):
    n = len(deltas)
    if n < 3:
        print(f"  {label}: n pairs = {n} (too few for any statistic)")
        return None
    m, s = mean(deltas), sd(deltas)
    k = sum(1 for x in deltas if x > THRESH)
    lo, hi = wilson(k, n)
    slo, shi = sd_ci(s, n)
    se = s / math.sqrt(n)
    print(f"  {label}")
    print(f"    n pairs {n}   mean {m:+.3f}c (se {se:.3f}, t {m / se:+.2f})   sd {s:.3f}c (95% CI {slo:.2f} to {shi:.2f})   median {median(deltas):+.3f}   robust sd (MAD) {mad_sd(deltas):.3f}")
    print(f"    min {min(deltas):+.2f}  max {max(deltas):+.2f}   sd of D_w itself {sd(dws):.3f}c over {len(dws)} weeks, lag-1 autocorr of D_w {lag1(dws):+.2f}")
    p0 = 1 - Phi(THRESH / s)
    pm = 1 - Phi((THRESH - m) / s)
    print(f"    pairs above +{THRESH}c: {k} of {n} = {k / n:.2f} (Wilson 95% {lo:.2f} to {hi:.2f});  normal, mean 0: {p0:.3f};  normal, observed mean: {pm:.3f}")
    return {"n": n, "m": m, "s": s, "k": k, "p0": p0, "d": deltas}


def power_block(label, st):
    """Error rates for the registered rule from one set of pair differences (sd = single-pair noise)."""
    s, d, m = st["s"], st["d"], st["m"]
    cen = [x - m for x in d]
    print(f"  {label}: noise sd of one pair {s:.3f}c, cut +{THRESH}c")
    z80, z95 = 0.8416212, 1.6448536
    print(f"    minimum detectable step at 80% power, one pair: (a) test at 5% one-sided vs 0: {(z95 + z80) * s:.2f}c;  (b) K2's own cut +{THRESH}c: {THRESH + z80 * s:.2f}c;"
          f"  (c) 90% power at K2's cut: {THRESH + 1.2815516 * s:.2f}c")
    print(f"    the cut sits {THRESH / s:.2f} sd above zero; a step equal to the cut ({THRESH}c, = e 0.6) is called 'embedded' only 50% of the time even when it is there")
    print(f"    ladder IGNORES the step (mean D change 0): P(K2 says 'embedded') = false-embedded rate = normal {1 - Phi(THRESH / s):.3f}, "
          f"empirical (observed pairs, mean removed) {sum(1 for x in cen if x > THRESH) / len(cen):.3f}, empirical raw {sum(1 for x in d if x > THRESH) / len(d):.3f}")
    print("    true step s | noise-free e_hat | ladder EMBEDS s: P(K2 says 'not embedded') = false-not-embedded: normal / empirical (mean removed) / ladder embeds HALF of s: P(says 'embedded') normal")
    for stp in STEPS:
        fn = Phi((THRESH - stp) / s)
        fe = sum(1 for x in cen if x + stp < THRESH) / len(cen)
        half = 1 - Phi((THRESH - 0.5 * stp) / s)
        tag = "(no step: 'embedded' can only be noise)" if stp == 0 else ""
        print(f"      {stp:4.2f}c     |      {stp / 1.2:4.2f}        |  {fn:5.3f} / {fe:5.3f} / {half:5.3f}  {tag}")


# ------------------------------------------------------------------------------------------------------ main
def main():
    t0 = time.time()
    meta, snap, src, evts, n, skipped = load()
    print("P4 K2 power study, run", time.strftime("%Y-%m-%d %H:%MZ", time.gmtime()), "(UTC), repo HEAD data synced as of the ledger's newest frame", utc(max(snap)))
    print(f"frames read: history (hourly closing quotes) {n['hist']}, recorded (30-min) {n['rec']}; rungs skipped (not a 'greater' strike): {skipped}")
    for fuel, (w, d) in FUELS.items():
        we = [e for e in meta if meta[e]["ser"] == w]
        de = [e for e in meta if meta[e]["ser"] == d]
        print(f"  {fuel}: {len(we)} weekly events ({w}), {len(de)} daily events ({d})")
    print()

    # ---- 1. listing frames
    print("=" * 118)
    print("1. LISTING FRAMES: does the registered rule have a frame to run on?  (primary definitions P1-P4, normal-fit centres)")
    print("=" * 118)
    prim = {}
    for fuel in FUELS:
        rows = weekly_table(fuel, "normal", meta, snap, evts)
        prim[fuel] = rows
        look(f"PRIMARY {fuel}: strict same-frame, normal fit, band .04-.96, no spread filter")
        print(f"\n{fuel}: weekly events (src h = hourly history frame, r = recorded 30-min frame)")
        print("  event               src first frame(any)      first>=4 frame   lead d  int.rungs  D open?  D_w(c)   W centre  W sd(c)  D centre  note")
        for ev in sorted(rows, key=lambda e: rows[e]["close"]):
            r = rows[ev]
            s_ = src[r["lf"]] if r["lf"] else "-"
            dev = daily_at(r["lf"], FUELS[fuel][1], meta, snap) if r["lf"] else None
            dnint = len(interior(snap[r["lf"]][dev])) if dev else 0
            print(f"  {ev[2:]:<19} {s_[0]}   {utc(r['first_any'])}           {utc(r['lf']) if r['lf'] else '-':<13}  "
                  f"{r['lead'] if r['lead'] is not None else float('nan'):6.2f}  {r['n_int']:>5}      {('yes/' + str(dnint)) if dev else 'no':<8} "
                  f"{('%+7.2f' % r['dw']) if r['dw'] is not None else '   n/a '}   {cdets(r, fuel, meta, snap)}   {r['why']}")
        have_lf = [e for e in rows if rows[e]["lf"] and rows[e]["lead"] >= 5.0]
        have_dw = [e for e in rows if rows[e]["dw"] is not None]
        print(f"  -> weekly events {len(rows)}; with a listing frame (>=4 interior rungs, lead >= 5 d) {len(have_lf)}; with D_w computable in that same frame {len(have_dw)}")
        leads = [rows[e]["lead"] for e in have_lf]
        ints = [rows[e]["n_int"] for e in have_lf]
        lag_h = [(rows[e]["lf"] - rows[e]["first_any"]) / 3600.0 for e in have_lf]
        if leads:
            print(f"     lead at the listing frame: min {min(leads):.2f} median {median(leads):.2f} max {max(leads):.2f} d;  interior rungs there: min {min(ints)} median {median(ints):.0f} max {max(ints)};"
                  f"  hours from the first frame with any quote to the listing frame: median {median(lag_h):.1f}, max {max(lag_h):.0f}")
        # are the listing frame's "interior two-sided" rungs real quotes?  (a 0.04 bid / 0.97 ask rung has mid 0.50 and counts as interior)
        tight_n, med_sp = [], []
        for e in have_lf:
            q = snap[rows[e]["lf"]][e]
            ip = [(k, q[k][1] - q[k][0]) for k, _ in interior(q)]
            tight_n.append(sum(1 for _, sp in ip if sp <= 0.05 + 1e-9))
            med_sp.append(median([sp for _, sp in ip]))
        few = sum(1 for t in tight_n if t < 4)
        print(f"     quality of the listing frame's interior rungs: median over events of the median rung spread {100 * median(med_sp):.0f}c (min {100 * min(med_sp):.0f}, max {100 * max(med_sp):.0f});"
              f" rungs with spread <= 5c: median {median(tight_n):.0f} (min {min(tight_n)}); events where fewer than 4 interior rungs are tight: {few} of {len(have_lf)}")
        lf6 = {e: listing_frame(e, meta, snap, evts, (0.04, 0.96), 0.05) for e in have_lf}
        lags6 = [(lf6[e][0] - rows[e]["lf"]) / 3600.0 for e in have_lf if lf6[e]]
        if lags6:
            print(f"     first frame with >= 4 TIGHT (<= 5c) interior rungs: exists for {len(lags6)} of {len(have_lf)} events, {median(lags6):.0f} h (median) after the first >= 4 frame, max {max(lags6):.0f} h")
        # daily availability at listing frame: why missing
        why = defaultdict(int)
        for e in have_lf:
            if rows[e]["dw"] is None:
                why[rows[e]["why"].split(" (")[0]] += 1
        print("     D_w missing because:", dict(why) if why else "never")

    # ---- 2. pairs, primary
    print()
    print("=" * 118)
    print("2. D_w(event) - D_w(previous week), PRIMARY (strict same frame, normal fit): the rule's pure noise, cents")
    print("=" * 118)
    prim_stats = {}
    hist_only = lambda e: True
    for fuel in FUELS:
        rows = prim[fuel]
        pr = pairs_of(rows)
        print(f"\n{fuel}: D_w by week, then pair differences")
        evs = [e for e in sorted(rows, key=lambda e: rows[e]["close"]) if rows[e]["dw"] is not None]
        print("   " + "  ".join(f"{e[-5:]}:{rows[e]['dw']:+.1f}" for e in evs))
        print("   pairs: " + "  ".join(f"{e[-5:]}:{x:+.2f}" for e, x in pr))
        st = summarize(f"{fuel} PRIMARY", [x for _, x in pr], [rows[e]["dw"] for e in evs])
        prim_stats[fuel] = st
        # also by source: how many pairs involve a recorded frame
        nrec = sum(1 for e, _ in pr if src[rows[e]["ts"]] == "rec")
        print(f"    pairs whose later event is on a recorded (30-min) frame: {nrec}; the rest are hourly history frames")

    # ---- 2b. stability: first half vs second half of the pairs (post-hoc stability check, counted)
    look("STABILITY: sd of the primary pairs, earlier half vs later half, both fuels (post hoc)")
    print()
    for fuel in FUELS:
        pr = pairs_of(prim[fuel])
        h = len(pr) // 2
        if h >= 3:
            a, b = [x for _, x in pr[:h]], [x for _, x in pr[h:]]
            print(f"  {fuel} stability (post hoc): earlier {h} pairs ({pr[0][0][-5:]}..{pr[h - 1][0][-5:]}) sd {sd(a):.2f}c mean {mean(a):+.2f}; "
                  f"later {len(b)} pairs ({pr[h][0][-5:]}..{pr[-1][0][-5:]}) sd {sd(b):.2f}c mean {mean(b):+.2f}")

    # ---- 3. power
    print()
    print("=" * 118)
    print("3. POWER AND ERROR RATES OF THE REGISTERED RULE (single pair, as K2 uses exactly one)")
    print("=" * 118)
    for fuel in FUELS:
        if prim_stats[fuel]:
            print()
            power_block(f"{fuel} PRIMARY", prim_stats[fuel])

    # ---- 4. sensitivities
    print()
    print("=" * 118)
    print("4. SENSITIVITIES (each is a counted look; none replaces the primary)")
    print("=" * 118)
    sens = [
        ("S1 bot crossing() centre (the P4 bots' own)", dict(est="bot")),
        ("S2 probit-OLS centre", dict(est="ols")),
        ("S3 joint frame: wait up to 24 h for a frame where W and D both have centres", dict(est="normal", mode="joint")),
        ("S4 interior band 0.10-0.90 (fewer, better rungs)", dict(est="normal", band=(0.10, 0.90))),
        ("S5 interior band 0.02-0.98 (more rungs)", dict(est="normal", band=(0.02, 0.98))),
        ("S6 rung spread <= 5c required", dict(est="normal", smax=0.05)),
    ]
    sens_stats = {}
    for lab, kw in sens:
        print(f"\n{lab}")
        for fuel in FUELS:
            look(f"SENS {fuel}: {lab}")
            rows = weekly_table(fuel, **kw, meta=meta, snap=snap, evts=evts)
            pr = pairs_of(rows)
            evs = [e for e in rows if rows[e]["dw"] is not None]
            nlf = sum(1 for e in rows if rows[e]["lf"] and rows[e]["lead"] >= 5.0)
            extra = ""
            if kw.get("mode") == "joint":
                lags = [rows[e]["jlag_h"] for e in evs]
                extra = f"  (frame lag after the listing frame: median {median(lags):.1f} h, max {max(lags):.0f} h)" if lags else ""
            print(f"  [{fuel}] weeks with a listing frame {nlf}, with D_w {len(evs)}{extra}")
            st = summarize(f"{fuel} {lab.split(' ')[0]}", [x for _, x in pr], [rows[e]["dw"] for e in sorted(evs, key=lambda e: rows[e]['close'])]) if len(pr) >= 3 else print(f"    n pairs {len(pr)}: too few")
            sens_stats[(lab.split(' ')[0], fuel)] = st

    # ---- 5. frame-to-frame jitter of D_w inside one event (the estimator's own noise floor)
    print()
    print("=" * 118)
    print("5. HOW MUCH OF THE NOISE IS THE ESTIMATOR?  D_w at consecutive frames of ONE event (first 6 frames from the listing frame, normal fit)")
    print("=" * 118)
    look("JITTER: D_w at consecutive frames inside an event, both fuels")
    jit = {}
    for fuel in FUELS:
        wser, dser = FUELS[fuel]
        steps = []
        for ev in [e for e in meta if meta[e]["ser"] == wser]:
            lf = listing_frame(ev, meta, snap, evts, (0.04, 0.96), None)
            if not lf or (meta[ev]["close"] - lf[0]) / 86400.0 < 5.0:
                continue
            fr = [ts for ts in evts[ev] if ts >= lf[0]][:6]
            vals = [dw_at(ts, ev, dser, "normal", meta, snap, (0.04, 0.96), None)[0] for ts in fr]
            for a, b in zip(vals, vals[1:]):
                if a is not None and b is not None:
                    steps.append(b - a)
        if len(steps) >= 3:
            jit[fuel] = (sd(steps), mad_sd(steps))
            print(f"  {fuel}: {len(steps)} consecutive-frame changes of D_w: sd {sd(steps):.3f}c (mean {mean(steps):+.3f}, MAD sd {mad_sd(steps):.3f}); "
                  f"if the first frame were one hour later the pair noise would add about this much per leg")
        else:
            print(f"  {fuel}: {len(steps)} usable consecutive-frame changes (too few)")

    # ---- 5b. is the noise real drift?  D_w against what the AAA print then did (the ladder's own forecast of the weekly change)
    print()
    print("=" * 118)
    print("5b. IS THE NOISE REAL DRIFT?  D_w (ladder-implied change, daily centre -> weekly centre) against the realised change print(W) - print(D) of the same events")
    print("=" * 118)
    look("REALISED: D_w vs print(W) - print(D event used), primary rows, both fuels")
    prints = panel.prints(DATA)
    for fuel in FUELS:
        rows = prim[fuel]
        xs, ys = [], []
        for ev, r in rows.items():
            if r["dw"] is None:
                continue
            dev = daily_at(r["ts"], FUELS[fuel][1], meta, snap)
            pw, pd_ = prints.get(ev), prints.get(dev)
            if pw and pd_ and pw.get("v") is not None and pd_.get("v") is not None:
                xs.append(r["dw"])
                ys.append(100.0 * (pw["v"] - pd_["v"]))
        if len(xs) >= 5:
            mx, my = mean(xs), mean(ys)
            r_ = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))
            err = [a - b for a, b in zip(xs, ys)]
            print(f"  {fuel}: {len(xs)} weeks with both. sd of D_w {sd(xs):.2f}c, sd of the realised change {sd(ys):.2f}c, correlation {r_:+.2f}; "
                  f"sd of (D_w - realised) {sd(err):.2f}c, mean {mean(err):+.2f}c (ladder's forecast error of the drift)")
        else:
            print(f"  {fuel}: only {len(xs)} weeks with both prints")
    print("  Reading: the correlation says how much of D_w's spread is a move the price then really made (real expected-drift variation, which no better centre estimator removes);")
    print("  the rest is forecast error and fit noise. Either way last week's D_w is not a stable control for this week's.")

    # ---- 5c. best case: only the estimator's own jitter
    print()
    print("=" * 118)
    print("5c. BEST CASE (hypothetical): suppose the ONLY noise were the within-event hourly jitter of section 5 (no real drift variation at all)")
    print("=" * 118)
    for lab, s_ in ((f"{f} sd of 1-frame D_w change", jit[f][0]) for f in FUELS if f in jit):
        fe0 = 1 - Phi(THRESH / s_)
        print(f"  {lab}: noise sd {s_:.2f}c -> false-embedded {fe0:.3f}; false-not-embedded at s = 0.66c {Phi((THRESH - 0.66) / s_):.3f}, 1.0c {Phi((THRESH - 1.0) / s_):.3f}, "
              f"1.33c {Phi((THRESH - 1.33) / s_):.3f}; MDE80 at the cut {THRESH + 0.8416 * s_:.2f}c")
    for f in FUELS:
        if f in jit:
            s_ = jit[f][1]
            print(f"  {f} MAD-robust jitter: noise sd {s_:.2f}c -> false-embedded {1 - Phi(THRESH / s_):.3f}; false-not-embedded at s = 0.66c {Phi((THRESH - 0.66) / s_):.3f}, "
                  f"1.0c {Phi((THRESH - 1.0) / s_):.3f}, 1.33c {Phi((THRESH - 1.33) / s_):.3f}; MDE80 at the cut {THRESH + 0.8416 * s_:.2f}c")
    print("  (arithmetic on section 5's jitter, not a measurement of the weekly pair noise: a lower bound on it)")

    # ---- 6. the 12-28 event: the one recorded listing frame in the ledger (what K2 will see)
    print()
    print("=" * 118)
    print("6. THE ONE RECORDED LISTING FRAME (KXAAAGASW-26DEC28, KXDIESELW-26DEC28) and the 12-21 week")
    print("=" * 118)
    for fuel in FUELS:
        rows = prim[fuel]
        for ev in sorted(rows, key=lambda e: rows[e]["close"]):
            if rows[ev]["close"] >= 1797800000 and (src.get(rows[ev]["lf"]) == "rec" or rows[ev]["lf"] is None or rows[ev]["lead"] < 5):
                r = rows[ev]
                print(f"  {ev[2:]}: listing frame {utc(r['lf']) if r['lf'] else '-'} lead {r['lead'] if r['lead'] else float('nan'):.2f} d, interior rungs {r['n_int']}, "
                      f"D_w {('%+.2f c' % r['dw']) if r['dw'] is not None else 'n/a'} {r['why']}")
    look("RECORDED-FRAME PATH: D_w over the first 8 recorded frames of the 12-28 gas event")
    for fuel in ("gas",):
        wser, dser = FUELS[fuel]
        ev = "K:KXAAAGASW-26DEC28"
        fr = [ts for ts in evts[ev]][:8]
        print("  gas W-26DEC28, first 8 recorded frames (frame, interior W rungs, interior D rungs of the nearest open daily, D_w by normal fit):")
        for ts in fr:
            dev = daily_at(ts, dser, meta, snap)
            nd = len(interior(snap[ts][dev])) if dev else 0
            dw, why = dw_at(ts, ev, dser, "normal", meta, snap, (0.04, 0.96), None)
            print(f"     {utc(ts)}  W {len(interior(snap[ts][ev])):>2}  D {nd:>2}  D_w {('%+.2f c' % dw) if dw is not None else 'n/a (' + why + ')'}")
    print("  The 12-21 week has recorded quotes only from 12-19 23:36Z (1.2 d before its close; the engine's first frame) and never shows 4 interior rungs: no listing frame,")
    print("  and the 12-28 week has no predecessor with one, so NO recorded-frame pair exists yet; the first live pair will be W-04JAN vs W-11JAN itself.")

    # ---- 7. verdict
    print()
    print("=" * 118)
    print("7. VERDICT BY THE PRE-DECLARED RULE P6 (gas primary)")
    print("=" * 118)
    g = prim_stats["gas"]
    if g:
        fe0 = 1 - Phi(THRESH / g["s"])
        fn66 = Phi((THRESH - 0.66) / g["s"])
        ok = fe0 <= 0.20 and fn66 <= 0.20
        print(f"  gas: sd {g['s']:.3f}c over {g['n']} pairs; false-embedded {fe0:.3f}; false-not-embedded at 0.66c {fn66:.3f}; at 1.33c {Phi((THRESH - 1.33) / g['s']):.3f}")
        print(f"  K2 USABLE under P6: {'YES' if ok else 'NO'}")
    d_ = prim_stats["diesel"]
    if d_:
        print(f"  diesel (second fuel, noisier by construction): sd {d_['s']:.3f}c over {d_['n']} pairs; false-embedded {1 - Phi(THRESH / d_['s']):.3f}; false-not-embedded at 0.66c {Phi((THRESH - 0.66) / d_['s']):.3f}")

    # ---- 8. looks
    print()
    print("=" * 118)
    print(f"8. LOOKS LEDGER ({len(LOOKS)} configurations computed end to end; the two PRIMARY rows are the headline, the rest are sensitivities or diagnostics)")
    print("=" * 118)
    for i, l in enumerate(LOOKS, 1):
        print(f"  {i:2d}. {l}")
    print("  Not counted as looks: the unit tables in section 1 (same primary data), the power arithmetic (a function of the primary sd).")
    print(f"\nruntime {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
