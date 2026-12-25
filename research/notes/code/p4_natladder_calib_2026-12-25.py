#!/usr/bin/env python3
"""P4 research (read-only): do the national AAA gasoline / diesel ladders show any measurable mispricing net of the
taker fee and the half-spread, with the EVENT as the unit of evidence?  (2026-12-25)

Run from the repo root:   python3 -I research/notes/code/p4_natladder_calib_2026-12-25.py > research/notes/p4-natladder-calib-2026-12-25.out.txt
Deterministic: no clock, no randomness (the self-test uses a fixed grid, not random numbers).
Reads only data/snaps, data/meta/settled.json, data/meta/settle_values.json.  Writes nothing.

Series (exact match on the market's `series`): KXAAAGASD, KXAAAGASW, KXDIESELD, KXDIESELW; strike type `greater`.
Design. Fixed after reading the event inventory (section 0: D events are listed only ~15.7 h before the close) and BEFORE any
calibration, centre or leave-one-out result was looked at, except the items marked POST-RUN, which were added after the first run
and are descriptive only and NOT in the test ledger: the Part 1c zero-loss bound, the minimum detectable bias, the pooled D row,
the placebo, the n_fit >= 5 sensitivity, the depth-filtered variant, the maker context, and the reworded Part 1 labels.
  PART 1  calibration per series x time-to-close bucket x price bucket, same conventions as scripts/calibration.py
          (one observation per market per horizon bucket: the two-sided frame nearest the bucket target, ts < close and
          ts < settle ts), event-clustered (event mean first, then mean across events), YES/NO taker net at the recorded
          ask/bid minus ceil(0.07*q*p*(1-p)) on a 100 lot.  Cells with < 10 events are DESCRIPTIVE ONLY.
  PART 2  one-day-ahead centre error log for settled D events: centre = strike where the mid crosses 0.5 (linear between
          adjacent TWO-SIDED rung mids), from the LAST frame with a computable centre in the window 20-30 h before the
          close (spec; D events are listed only about 15.6 h before the close, so it is empty) and 2-6 h before (spec);
          added: 10-16 h before (the earliest window the D ladders actually have).  Error = centre - print.  Naive
          forecast = the previous day's print (D-1), and the latest print the engine had recorded before the frame.
  PART 3  leave-one-out: drop each two-sided rung, fit the other two-sided rungs' mids (mid in 0.03..0.97, >= 3 of them,
          straddling 0.5) with a normal and with a logistic survival curve by unweighted least squares on mids, score the
          dropped rung.  Flag = (fit - mid) beyond the half-spread plus the fee at the execution price (YES at the ask or NO
          at the NO ask).  Core = dropped mid in 0.05..0.95 and strike inside the span of the fitted rungs.
          Evidence = first flag per rung, held to settlement, event-clustered.  Tail rungs: descriptive only.
  TESTS   every t-test actually run is listed in section 4 with the Bonferroni m over ALL of them (Student-t p-values).
"""
import glob
import gzip
import json
import math
import pathlib
import sys

import numpy as np
from scipy import stats
from scipy.special import ndtr

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW")
FAMILY = {"KXAAAGASD": "gas", "KXAAAGASW": "gas", "KXDIESELD": "diesel", "KXDIESELW": "diesel"}
LOT = 100
MIN_EVENTS = 10
HORIZONS = (("0-2h", 2.0, 1.0), ("2-6h", 6.0, 4.0), ("6-24h", 24.0, 12.0), ("24-72h", 72.0, 48.0),
            ("72h+", math.inf, 120.0))
PRICES = (("0-10", 10.0), ("10-25", 25.0), ("25-50", 50.0), ("50-75", 75.0), ("75-90", 90.0), ("90-100", math.inf))
WINDOWS = (("A 20-30h", 20.0, 30.0), ("A' 10-16h", 10.0, 16.0), ("B 2-6h", 2.0, 6.0))
MAX_GAP = 0.03          # widest strike gap (dollars) a centre interpolation may span
FIT_BAND = (0.03, 0.97)
CORE_BAND = (0.05, 0.95)
MIN_FIT = 3
DEPTH_MIN = 10.0        # contracts at the touch for the secondary (depth-filtered) count
OUT = []


def p(s=""):
    OUT.append(s)


def fmt(x, nd=2, plus=True):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "-"
    return f"{x:+.{nd}f}" if plus else f"{x:.{nd}f}"


def hhmm(ts):
    import time
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def fee_pc(px, mult=1.0):
    """taker fee per contract on a 100 lot (dollars)."""
    return kalshi_fee(px, LOT, mult) / LOT


# ------------------------------------------------------------------------------------------------ data
def load():
    settled = json.loads((DATA / "meta" / "settled.json").read_text())
    sv = json.loads((DATA / "meta" / "settle_values.json").read_text())
    events = {}      # event -> dict(series, close, frames=[(ts, [mk...])])
    n_frames = n_bad = 0
    first = last = None
    for path in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                fr = json.load(fh)
            if not fr.get("ok"):
                n_bad += 1
                continue
            ts = float(fr["ts"])
        except (OSError, EOFError, ValueError, KeyError, TypeError):
            n_bad += 1
            continue
        n_frames += 1
        first = ts if first is None else min(first, ts)
        last = ts if last is None else max(last, ts)
        by_event = {}
        for m in fr.get("markets") or []:
            if m.get("series") not in SERIES:
                continue
            st = m.get("strike") or {}
            if st.get("type") != "greater" or st.get("floor") is None:
                continue
            f = m.get("fee") or []
            mk = {"id": m["id"], "floor": float(st["floor"]), "yb": m.get("yb"), "ya": m.get("ya"),
                  "ybs": m.get("ybs"), "yas": m.get("yas"), "na": m.get("na"), "close": m.get("close"),
                  "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0}
            e = events.setdefault(m["event"], {"series": m["series"], "close": m.get("close"), "frames": []})
            by_event.setdefault(m["event"], []).append(mk)
        for ev, mks in by_event.items():
            events[ev]["frames"].append((ts, sorted(mks, key=lambda x: x["floor"])))
    return settled, sv, events, {"frames": n_frames, "bad": n_bad, "first": first, "last": last}


def two_sided(mk):
    yb, ya = mk.get("yb"), mk.get("ya")
    return yb is not None and ya is not None and 0.0 < yb < ya < 1.0


def na_of(mk):
    na = mk.get("na")
    return na if na is not None else 1.0 - mk["yb"]


def horizon_of(h):
    for lab, up, tgt in HORIZONS:
        if h < up:
            return lab, tgt


def price_of(mid_c):
    mid_c = round(mid_c, 6)
    for lab, up in PRICES:
        if mid_c < up:
            return lab


# ------------------------------------------------------------------------------------------------ stats helpers
def cluster(pairs):
    """pairs [(event, value)] -> (mean of event means, se, t, n_events, event means dict)"""
    by = {}
    for ev, v in pairs:
        by.setdefault(ev, []).append(v)
    em = {ev: math.fsum(v) / len(v) for ev, v in sorted(by.items())}
    n = len(em)
    mean = math.fsum(em.values()) / n
    se = t = None
    if n >= 2:
        se = math.sqrt(math.fsum((x - mean) ** 2 for x in em.values()) / (n - 1) / n)
        t = mean / se if se > 1e-12 else None
    return mean, se, t, n, em


def pval(t, n):
    return None if t is None or n < 2 else float(2 * stats.t.sf(abs(t), n - 1))


TESTS = []     # (name, n_events, t, p)


def register(name, n, t):
    TESTS.append({"name": name, "n": n, "t": t, "p": pval(t, n)})


# ------------------------------------------------------------------------------------------------ PART 1
def build_obs(events, settled):
    """One obs per market per horizon bucket: two-sided frame nearest the target; ts < close and ts < settle ts."""
    best = {}
    for ev in sorted(events):
        e = events[ev]
        for ts, mks in e["frames"]:
            for mk in mks:
                s = settled.get(mk["id"])
                if s is None or s[0] not in (0.0, 1.0):
                    continue
                if mk["close"] is None or ts >= mk["close"] or ts >= s[1] or not two_sided(mk):
                    continue
                h = (mk["close"] - ts) / 3600.0
                lab, tgt = horizon_of(h)
                key = (mk["id"], lab)
                d = abs(h - tgt)
                if key not in best or d < best[key][0]:
                    best[key] = (d, ts, mk, ev, e["series"], float(s[0]), h)
    obs = []
    for (mid, lab), (d, ts, mk, ev, series, pay, h) in sorted(best.items()):
        yb, ya = mk["yb"], mk["ya"]
        na = na_of(mk)
        mult = mk["mult"]
        mid_p = (yb + ya) / 2.0
        fy, fn = fee_pc(ya, mult), fee_pc(na, mult)
        obs.append({"id": mid, "event": ev, "series": series, "horizon": lab, "price": price_of(mid_p * 100.0),
                    "mid": mid_p * 100.0, "hit": pay, "hs": (ya - yb) / 2.0 * 100.0, "cal": (pay - mid_p) * 100.0,
                    "fee_y": fy * 100.0, "fee_n": fn * 100.0,
                    "yes_net": (pay - ya - fy) * 100.0, "no_net": ((1.0 - pay) - na - fn) * 100.0, "ts": ts, "h": h})
    return obs


def make_cell(key, rows):
    series, hz, pr = key
    cell = {"key": key, "n_obs": len(rows)}
    for k in ("mid", "hit", "hs", "fee_y", "fee_n"):
        cell[k] = math.fsum(r[k] for r in rows) / len(rows)
    for k in ("cal", "yes_net", "no_net"):
        mean, se, t, n, em = cluster([(r["event"], r[k]) for r in rows])
        cell[k] = {"mean": mean, "se": se, "t": t, "n": n, "pos": sum(1 for v in em.values() if v > 0),
                   "neg": sum(1 for v in em.values() if v < 0)}
    cell["n_events"] = cell["cal"]["n"]
    cell["n_prints"] = len({(FAMILY[r["series"]], r["event"].split("-")[1]) for r in rows})
    return cell


def part1(obs):
    groups = {}
    for o in obs:
        for s in (o["series"], "ALL4"):
            for hz, pr in ((o["horizon"], o["price"]), (o["horizon"], "ALL"), ("ALL", "ALL")):
                groups.setdefault((s, hz, pr), []).append(o)
    ho = {h[0]: i for i, h in enumerate(HORIZONS)}
    ho["ALL"] = 99
    po = {x[0]: i for i, x in enumerate(PRICES)}
    po["ALL"] = 99
    keys = sorted(groups, key=lambda k: (k[0] == "ALL4", SERIES.index(k[0]) if k[0] in SERIES else 9, ho[k[1]], po[k[2]]))
    return [make_cell(k, groups[k]) for k in keys]


# ------------------------------------------------------------------------------------------------ PART 2
def centre_of(mks):
    """(centre, gap, info) strike where the mid crosses 0.5 (first crossing, linear between adjacent two-sided rung mids)."""
    ts_ = [(m["floor"], (m["yb"] + m["ya"]) / 2.0) for m in mks if two_sided(m)]
    if len(ts_) < 2:
        return None, None, "lt2_two_sided"
    mono = all(ts_[i][1] >= ts_[i + 1][1] - 1e-12 for i in range(len(ts_) - 1))
    for i in range(len(ts_) - 1):
        k0, m0 = ts_[i]
        k1, m1 = ts_[i + 1]
        if m0 >= 0.5 > m1:
            gap = k1 - k0
            if gap > MAX_GAP + 1e-9:
                return None, gap, "gap_too_wide"
            c = k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0)
            return c, gap, "ok" if mono else "ok_nonmonotone"
    return None, None, "no_crossing"


def part2(events, sv):
    prints = {}      # (family) -> list of (close, v, ts, event) for D events
    for ev, v in sv.items():
        s = v.get("series")
        if s in ("KXAAAGASD", "KXDIESELD"):
            prints.setdefault(FAMILY[s], []).append((v["close"], v["v"], v["ts"], ev))
    for k in prints:
        prints[k].sort()
    rows = []
    for ev in sorted(events):
        e = events[ev]
        svv = sv.get(ev)
        if svv is None:
            continue
        fam = FAMILY[e["series"]]
        close, pr, pts = e["close"], svv["v"], svv["ts"]
        for wname, lo, hi in WINDOWS:
            cand = [(ts, mks) for ts, mks in e["frames"] if lo <= (close - ts) / 3600.0 < hi and ts < close and ts < pts]
            cand.sort()
            chosen, n_win, n_fail = None, len(cand), 0
            for ts, mks in reversed(cand):
                c, gap, info = centre_of(mks)
                if c is not None:
                    chosen = (ts, c, gap, info)
                    break
                n_fail += 1
            row = {"event": ev, "series": e["series"], "fam": fam, "window": wname, "n_frames": n_win,
                   "n_skipped_later": n_fail, "print": pr, "close": close}
            if chosen is None:
                row["status"] = "no frame in window" if n_win == 0 else "no computable centre in " + str(n_win) + " frames"
                rows.append(row)
                continue
            ts, c, gap, info = chosen
            row.update(ts=ts, lead=(close - ts) / 3600.0, centre=c, gap=gap, info=info, status="ok", err=c - pr)
            # naive forecasts
            prev = [x for x in prints.get(fam, []) if abs(x[0] - (close - 86400.0)) < 1.0]
            row["prev"] = prev[0][1] if prev else None
            row["prev_avail"] = bool(prev) and prev[0][2] < ts
            avail = [x for x in prints.get(fam, []) if x[0] < close and x[2] < ts]
            row["last_known"] = avail[-1][1] if avail else None
            row["last_known_close"] = avail[-1][0] if avail else None
            rows.append(row)
    return rows


def err_stats(errs):
    n = len(errs)
    if n == 0:
        return None
    mean = math.fsum(errs) / n
    sd = math.sqrt(math.fsum((x - mean) ** 2 for x in errs) / (n - 1)) if n >= 2 else None
    se = sd / math.sqrt(n) if sd is not None else None
    t = mean / se if se and se > 1e-12 else None
    return {"n": n, "mean": mean, "sd": sd, "se": se, "t": t, "pos": sum(1 for x in errs if x > 0),
            "neg": sum(1 for x in errs if x < 0), "mae": math.fsum(abs(x) for x in errs) / n,
            "rmse": math.sqrt(math.fsum(x * x for x in errs) / n)}


# ------------------------------------------------------------------------------------------------ PART 3
def surv(dist, K, mu, s):
    z = (K - mu) / s
    return 1.0 - ndtr(z) if dist == "normal" else 1.0 / (1.0 + np.exp(np.clip(z, -60, 60)))


def fit(dist, K, P):
    """Unweighted least squares on probabilities; nested grid zoom over (mu, ln s); deterministic."""
    K = np.asarray(K, float)
    P = np.asarray(P, float)
    mlo, mhi = K.min() - 0.02, K.max() + 0.02
    llo, lhi = math.log(0.0005), math.log(0.15)
    best = None
    for _ in range(9):
        mus = np.linspace(mlo, mhi, 41)
        ls = np.linspace(llo, lhi, 41)
        MU, L = np.meshgrid(mus, ls, indexing="ij")
        S = np.exp(L)
        pred = surv(dist, K[None, None, :], MU[:, :, None], S[:, :, None])
        sse = ((pred - P[None, None, :]) ** 2).sum(axis=2)
        i, j = np.unravel_index(np.argmin(sse), sse.shape)
        best = (mus[i], math.exp(ls[j]), float(sse[i, j]))
        dm, dl = (mhi - mlo) / 40.0, (lhi - llo) / 40.0
        mlo, mhi = mus[i] - 2 * dm, mus[i] + 2 * dm
        llo, lhi = max(math.log(0.0002), ls[j] - 2 * dl), min(math.log(0.5), ls[j] + 2 * dl)
    return best


def loo_records(tsd, ts, close, ev, series, settled=None, synthetic=False):
    """Leave-one-out records for one frame. tsd = two-sided rungs sorted by strike.  If synthetic, the mids are replaced by the
    full-ladder fit of the same dist (the placebo: a ladder that IS the model, same strikes and spreads, 1c quote ticks)."""
    recs = []
    mid0 = {m["id"]: (m["yb"] + m["ya"]) / 2.0 for m in tsd}
    for dist in ("normal", "logistic"):
        if synthetic:
            inf = [m for m in tsd if FIT_BAND[0] <= mid0[m["id"]] <= FIT_BAND[1]]
            if len(inf) < MIN_FIT + 1 or not (min(mid0[m["id"]] for m in inf) < 0.5 <= max(mid0[m["id"]] for m in inf)):
                continue
            mu0, sc0, _ = fit(dist, [m["floor"] for m in inf], [mid0[m["id"]] for m in inf])
            rows = []
            for m in tsd:
                sp = m["ya"] - m["yb"]
                pm = float(surv(dist, np.array([m["floor"]]), mu0, sc0)[0])
                yb = round(pm - sp / 2.0, 2)
                yb = min(max(yb, 0.01), 0.98)
                ya = round(yb + sp, 2)
                if not (0.0 < yb < ya < 1.0):
                    continue
                rows.append(dict(m, yb=yb, ya=ya))
            use = rows
        else:
            use = tsd
        mid = {m["id"]: (m["yb"] + m["ya"]) / 2.0 for m in use}
        for m in use:
            if settled is not None:
                s_ = settled.get(m["id"])
                if s_ is None or s_[0] not in (0.0, 1.0) or ts >= s_[1]:
                    continue
            rest = [r for r in use if r["id"] != m["id"] and FIT_BAND[0] <= mid[r["id"]] <= FIT_BAND[1]]
            if len(rest) < MIN_FIT:
                continue
            pm = [mid[r["id"]] for r in rest]
            if not (min(pm) < 0.5 <= max(pm)):
                continue
            Kf = [r["floor"] for r in rest]
            inside = min(Kf) <= m["floor"] <= max(Kf)
            mp = mid[m["id"]]
            core = inside and CORE_BAND[0] <= mp <= CORE_BAND[1]
            yb, ya, na = m["yb"], m["ya"], 1.0 - m["yb"] if synthetic else na_of(m)
            hs = (ya - yb) / 2.0
            mu, sc, sse = fit(dist, Kf, pm)
            ph = float(surv(dist, np.array([m["floor"]]), mu, sc)[0])
            gy, gn = ph - mp, mp - ph
            wall_y = hs + fee_pc(ya, m["mult"])
            wall_n = hs + fee_pc(na, m["mult"])
            rec = {"event": ev, "series": series, "id": m["id"], "ts": ts, "lead": (close - ts) / 3600.0, "dist": dist,
                   "core": core, "mid": mp, "ph": ph, "hs": hs, "n_fit": len(rest), "gy": gy, "gn": gn, "wall_y": wall_y,
                   "wall_n": wall_n, "flag_y": gy > wall_y, "flag_n": gn > wall_n,
                   "dep_y": m.get("yas") or 0.0, "dep_n": m.get("ybs") or 0.0, "resid_c": (mp - ph) * 100.0}
            if settled is not None:
                pay = settled[m["id"]][0]
                rec.update(pay=pay, net_y=(pay - ya - fee_pc(ya, m["mult"])) * 100.0,
                           net_n=((1.0 - pay) - na - fee_pc(na, m["mult"])) * 100.0)
            recs.append(rec)
    return recs


def part3(events, settled):
    recs, plac = [], []
    n_frames_scored = {}
    for ev in sorted(events):
        e = events[ev]
        for ts, mks in e["frames"]:
            if ts >= e["close"]:
                continue
            tsd = [m for m in mks if two_sided(m)]
            if len(tsd) < MIN_FIT + 2:
                continue
            if sv_has_settle(settled, tsd):
                r = loo_records(tsd, ts, e["close"], ev, e["series"], settled)
                if r:
                    recs += r
                    n_frames_scored[ev] = n_frames_scored.get(ev, 0) + 1
                    plac += loo_records(tsd, ts, e["close"], ev, e["series"], None, synthetic=True)
    return recs, n_frames_scored, plac


def sv_has_settle(settled, tsd):
    return any(m["id"] in settled for m in tsd)


def maker_context(events):
    """Descriptive only: for consecutive frames <= 45 min apart, two-sided core rungs: spread and the next-frame mid change."""
    out = {}
    for ev in sorted(events):
        e = events[ev]
        fr = e["frames"]
        for (t0, m0), (t1, m1) in zip(fr, fr[1:]):
            if t1 - t0 > 2700 or t1 >= e["close"]:
                continue
            d1 = {m["id"]: m for m in m1 if two_sided(m)}
            for m in m0:
                if not two_sided(m) or m["id"] not in d1:
                    continue
                mp = (m["yb"] + m["ya"]) / 2.0
                if not (CORE_BAND[0] <= mp <= CORE_BAND[1]):
                    continue
                q = d1[m["id"]]
                out.setdefault(e["series"], []).append((ev, (m["ya"] - m["yb"]) * 100.0, ((q["yb"] + q["ya"]) / 2.0 - mp) * 100.0))
    return out


def self_test():
    """Synthetic normal ladder with mu 3.3500, sigma 0.0100 (strikes every 0.005, quotes mid +- 0.5c)."""
    out = []
    K = [round(3.30 + 0.005 * i, 3) for i in range(21)]
    mks = []
    for k in K:
        pm = float(surv("normal", np.array([k]), 3.35, 0.01)[0])
        pm = round(pm, 2)
        yb, ya = max(0.01, pm - 0.005), min(0.99, pm + 0.005)
        if 0.0 < yb < ya < 1.0:
            mks.append({"id": str(k), "floor": k, "yb": yb, "ya": ya})
    c, gap, info = centre_of(mks)
    out.append(f"self-test centre on a synthetic N(3.3500, 0.0100) ladder: {c:.5f} (gap {gap}, {info}); error {1e4 * (c - 3.35):+.2f} bp-of-dollar x1e-4")
    Kf = [m["floor"] for m in mks if 0.03 <= (m["yb"] + m["ya"]) / 2 <= 0.97]
    Pf = [(m["yb"] + m["ya"]) / 2 for m in mks if 0.03 <= (m["yb"] + m["ya"]) / 2 <= 0.97]
    for dist in ("normal", "logistic"):
        mu, sc, sse = fit(dist, Kf, Pf)
        out.append(f"self-test fit {dist}: mu {mu:.5f} scale {sc:.5f} sse {sse:.6f} (truth mu 3.35000, sigma 0.01000; logistic scale ~ sigma*0.5513)")
    return out


# ------------------------------------------------------------------------------------------------ main
def main():
    settled, sv, events, meta = load()
    ev_ids = sorted(events)
    p("P4 natladder calibration, 2026-12-25 (script research/notes/code/p4_natladder_calib_2026-12-25.py)")
    p(f"frames read {meta['frames']} (not ok / unreadable {meta['bad']}), first {hhmm(meta['first'])}, last {hhmm(meta['last'])}")
    p(f"settled.json entries {len(settled)}, settle_values.json entries {len(sv)}")
    p("")
    # ---- event inventory
    p("== 0. EVENT INVENTORY AND DATA CHECKS ==")
    p("event | series | close | frames | first frame lead h | last frame lead h | rungs seen | rungs settled | print | print recorded | rungs ever two-sided pre-close | outcome vs (print > floor) mismatches")
    settled_events = []
    for ev in ev_ids:
        e = events[ev]
        fr = e["frames"]
        ids = {m["id"] for _, mks in fr for m in mks}
        n_set = sum(1 for i in ids if i in settled)
        ts_ids = {m["id"] for ts, mks in fr for m in mks if two_sided(m) and ts < e["close"]}
        svv = sv.get(ev)
        mism = None
        if svv is not None:
            mism = 0
            for _, mks in fr[-1:]:
                pass
            fl = {}
            for _, mks in fr:
                for m in mks:
                    fl[m["id"]] = m["floor"]
            for i, f in fl.items():
                if i in settled and settled[i][0] in (0.0, 1.0):
                    if (settled[i][0] == 1.0) != (svv["v"] > f):
                        mism += 1
            settled_events.append(ev)
        p(f"{ev} | {e['series']} | {hhmm(e['close'])} | {len(fr)} | {(e['close'] - fr[0][0]) / 3600:.1f} | {(e['close'] - fr[-1][0]) / 3600:.2f} | {len(ids)} | {n_set} | "
          f"{svv['v'] if svv else 'unsettled'} | {hhmm(svv['ts']) if svv else '-'} | {len(ts_ids)} | {mism if mism is not None else '-'}")
    n_d = {s: sum(1 for ev in settled_events if events[ev]["series"] == s) for s in SERIES}
    prints_cl = {(FAMILY[events[ev]["series"]], events[ev]["close"]) for ev in settled_events}
    p(f"settled events per series: {n_d}; settled events {len(settled_events)}; independent prints (family, close) {len(prints_cl)} "
      f"(gas {sum(1 for f, c in prints_cl if f == 'gas')}, diesel {sum(1 for f, c in prints_cl if f == 'diesel')}); a D and a W event with the same close share one print")
    p("Unsettled (excluded everywhere): " + ", ".join(ev for ev in ev_ids if ev not in settled_events))
    p("")
    # ---- cross-check with scripts/calibration.py
    try:
        import calibration as cal
        cobs, _ = cal.build_observations(DATA, None)
        cmap = {(o["id"], o["horizon"]): o for o in cobs if o["series"] in SERIES}
    except Exception as ex:      # pragma: no cover
        cmap = None
        p(f"cross-check with scripts/calibration.py failed to run: {ex!r}")
    obs = build_obs(events, settled)
    if cmap is not None:
        mine = {(o["id"], o["horizon"]): o for o in obs}
        same_keys = set(mine) == set(cmap)
        maxdiff = max((abs(mine[k][f] - cmap[k][f]) for k in set(mine) & set(cmap) for f in ("mid", "cal", "yes_net", "no_net", "spread" if False else "mid")), default=0.0)
        p(f"cross-check vs scripts/calibration.py build_observations (series filtered by exact match): my observations {len(mine)}, theirs {len(cmap)}, "
          f"same (market, horizon) keys: {same_keys}, max |diff| of mid/cal/yes_net/no_net: {maxdiff:.9f} cents")
    p("")

    # ---- PART 1
    cells = part1(obs)
    for c in cells:
        if c["n_events"] >= MIN_EVENTS:
            for side in ("yes_net", "no_net"):
                register(f"P1 {c['key'][0]} {c['key'][1]} {c['key'][2]} {side}", c[side]["n"], c[side]["t"])
    # ---- PART 2
    rows2 = part2(events, sv)
    summ2 = {}
    for fam, ser in (("gas", "KXAAAGASD"), ("diesel", "KXDIESELD")):
        for wname, lo, hi in WINDOWS:
            rr = [r for r in rows2 if r["series"] == ser and r["window"] == wname and r["status"] == "ok"]
            e_l = [r["err"] for r in rr]
            both = [r for r in rr if r["prev"] is not None]
            e_prev = [r["prev"] - r["print"] for r in both]
            e_l_b = [r["err"] for r in both]
            both_av = [r for r in rr if r["last_known"] is not None]
            e_lk = [r["last_known"] - r["print"] for r in both_av]
            e_l_lk = [r["err"] for r in both_av]
            d_prev = [abs(a) - abs(b) for a, b in zip(e_l_b, e_prev)]       # ladder |err| minus naive |err|
            d_lk = [abs(a) - abs(b) for a, b in zip(e_l_lk, e_lk)]
            summ2[(ser, wname)] = {"ladder": err_stats(e_l), "prev": err_stats(e_prev), "ladder_on_prev": err_stats(e_l_b),
                                   "dprev": err_stats(d_prev), "lk": err_stats(e_lk), "ladder_on_lk": err_stats(e_l_lk),
                                   "dlk": err_stats(d_lk), "rows": rr, "n_prev_avail": sum(1 for r in both if r["prev_avail"])}
            if wname != "A 20-30h":
                s = summ2[(ser, wname)]
                if s["ladder"] and s["ladder"]["n"] >= 2:
                    register(f"P2 {ser} {wname} ladder bias (centre-print = 0)", s["ladder"]["n"], s["ladder"]["t"])
                if s["dprev"] and s["dprev"]["n"] >= 2:
                    register(f"P2 {ser} {wname} |ladder err| - |prev-day-print err| = 0", s["dprev"]["n"], s["dprev"]["t"])
    # ---- PART 3
    recs, nfs, plac = part3(events, settled)
    mk_ctx = maker_context(events)
    first = {}      # (dist, event, id) -> first flagged record with side
    for r in sorted(recs, key=lambda r: (r["ts"], r["id"], r["dist"])):
        if not r["core"]:
            continue
        side = "y" if r["flag_y"] else ("n" if r["flag_n"] else None)
        if side is None:
            continue
        k = (r["dist"], r["event"], r["id"])
        if k not in first:
            first[k] = (side, r)
    trade_stats = {}
    for dist in ("normal", "logistic"):
        pairs = [(k[1], r["net_y"] if side == "y" else r["net_n"]) for k, (side, r) in sorted(first.items()) if k[0] == dist]
        if pairs:
            mean, se, t, n, em = cluster(pairs)
            trade_stats[dist] = {"pairs": pairs, "mean": mean, "se": se, "t": t, "n": n, "em": em}
            if n >= 2:
                register(f"P3 LOO first-flag core trades, {dist} fit, per-event mean net", n, t)
    m = len(TESTS)
    for t_ in TESTS:
        t_["p_adj"] = None if t_["p"] is None else min(1.0, t_["p"] * m)

    # ================================================================ print Part 1
    p("== 1. CALIBRATION: series x time-to-close x price bucket (EVENT-clustered; cents per contract) ==")
    p("one observation per market per horizon bucket (two-sided frame nearest the bucket target, ts < close, ts < settle ts); mid, hit in 0-1; cal = payout - mid; hs = half-spread; fee = taker fee per contract on a 100 lot at the ask (YES) / NO ask (NO);")
    p("YES net = payout - ask - fee, NO net = (1-payout) - NO ask - fee (both already contain the half-spread); 'ev+/ev-' = events with positive/negative event-mean; t over event means (Student-t p in section 4 for the tested cells).")
    p("label: INSUFFICIENT = fewer than 10 events (descriptive only, nothing may be called edge); NEGATIVE NET = event-mean net <= 0; UNPROVEN = positive mean but no event has lost yet on that side (a lead to keep recording, never edge); NOT SIGNIFICANT = positive but Bonferroni-adjusted p >= 0.05 (not evidence of no edge either); CANDIDATE needs n >= 10, adjusted p < 0.05 and a losing event.")
    p(f"cells shown: {len(cells)} non-empty (incl. horizon/price totals); tested cells (>= {MIN_EVENTS} events): {sum(1 for c in cells if c['n_events'] >= MIN_EVENTS)}")
    p("series | horizon | price | obs | events (prints) | mid c | hit | cal c (t) | hs c | fee yes/no c | YES net c (t) ev+/ev- | NO net c (t) ev+/ev- | label YES | label NO")
    padj = {t_["name"]: t_ for t_ in TESTS}

    def label(c, side):
        d = c[side]
        if c["n_events"] < MIN_EVENTS:
            return "INSUFFICIENT"
        if d["mean"] <= 0:
            return "NEGATIVE NET"
        tt = padj.get(f"P1 {c['key'][0]} {c['key'][1]} {c['key'][2]} {side}")
        sig = bool(tt and tt["p_adj"] is not None and tt["p_adj"] < 0.05)
        if d["neg"] == 0:
            return "UNPROVEN (no event lost" + (", nominally significant)" if sig else ")")
        return "CANDIDATE" if sig else "NOT SIGNIFICANT"
    for c in cells:
        k = c["key"]
        cl = c["cal"]
        y, n_ = c["yes_net"], c["no_net"]
        p(f"{k[0]} | {k[1]} | {k[2]} | {c['n_obs']} | {c['n_events']} ({c['n_prints']}) | {c['mid']:.1f} | {c['hit']:.2f} | {fmt(cl['mean'])} ({fmt(cl['t'])}) | {c['hs']:.2f} | "
          f"{c['fee_y']:.2f}/{c['fee_n']:.2f} | {fmt(y['mean'])} ({fmt(y['t'])}) {y['pos']}/{y['neg']} | {fmt(n_['mean'])} ({fmt(n_['t'])}) {n_['pos']}/{n_['neg']} | {label(c, 'yes_net')} | {label(c, 'no_net')}")
    p("")
    tested = [c for c in cells if c["n_events"] >= MIN_EVENTS]
    p(f"Part 1 tested cells: {len(tested)}; YES/NO labels CANDIDATE: {sum(1 for c in cells for s in ('yes_net', 'no_net') if label(c, s) == 'CANDIDATE')}; "
      f"UNPROVEN: {sum(1 for c in cells for s in ('yes_net', 'no_net') if label(c, s).startswith('UNPROVEN'))}")
    # headline per series x horizon, all prices
    p("")
    p("-- Part 1b: any-sign check, per series and per horizon (price buckets pooled), events with positive taker net / events --")
    for c in cells:
        if c["key"][2] == "ALL" and c["key"][1] != "ALL":
            y, n_ = c["yes_net"], c["no_net"]
            p(f"{c['key'][0]} {c['key'][1]}: events {c['n_events']}, cal {fmt(c['cal']['mean'])}c, hs {c['hs']:.2f}c, YES net {fmt(y['mean'])}c (ev+ {y['pos']}/{c['n_events']}), NO net {fmt(n_['mean'])}c (ev+ {n_['pos']}/{c['n_events']})")
    p("")

    p("-- Part 1c (POST-RUN): the deep-in-the-money cells that look best (YES at mid 90-100c), what zero losses can and cannot mean --")
    p("null = every quote is calibrated (YES wins with probability = mid). Rungs of one event are positively dependent, so prod(mid) is a LOWER bound on P(no losing rung | null); sum(1-mid) is the expected number of losing rungs; the 95% upper bound on the per-print loss rate after k loss-free prints is 1-0.05^(1/k).")
    for c in cells:
        if c["key"][2] == "90-100" and c["key"][0] == "ALL4":
            rows = [o for o in obs if o["horizon"] == c["key"][1] and o["price"] == "90-100"]
            lb = math.prod(o["mid"] / 100.0 for o in rows)
            exp_loss = math.fsum(1 - o["mid"] / 100.0 for o in rows)
            k = c["n_prints"]
            ub = 1.0 - 0.05 ** (1.0 / k)
            loss_pc = math.fsum(100.0 - o["mid"] for o in rows) / len(rows)
            p(f"ALL4 {c['key'][1]} 90-100: {len(rows)} rungs, {c['n_events']} events, {k} prints, losing rungs {sum(1 for o in rows if o['hit'] == 0.0)}; expected losing rungs under the null {exp_loss:.2f}; "
              f"P(no loss | null) >= {lb:.2f}; 95% upper bound on per-print loss rate {100 * ub:.0f}%; mean YES net {fmt(c['yes_net']['mean'])}c vs mean (100 - mid) {loss_pc:.2f}c; selected sample: one-sided rungs (no ask) are not in the table")
    p("")

    # ================================================================ print Part 2
    p("== 2. ONE-DAY-AHEAD CENTRE-ERROR LOG (ladder centre vs the settlement print; dollars; error = centre - print) ==")
    p("centre = strike where the two-sided mids cross 0.5, linear between adjacent two-sided rungs, widest allowed strike gap $%.2f; last frame in the window with a computable centre; no frame at or after the close or after the print was recorded." % MAX_GAP)
    p("naive 1 = previous day's print (the D event one day earlier; 'avail' = its record time precedes the frame); naive 2 = the latest print the engine had recorded before the frame (strictly available).")
    p("window | event | frame (lead h) | frames in window | centre | gap | print | err c | prev-day print (avail) | naive1 err c | latest known print | naive2 err c")
    for r in rows2:
        if r["status"] != "ok":
            p(f"{r['window']} | {r['event']} | {r['status']}")
            continue
        n1 = (r["prev"] - r["print"]) * 100 if r["prev"] is not None else None
        n2 = (r["last_known"] - r["print"]) * 100 if r["last_known"] is not None else None
        p(f"{r['window']} | {r['event']} | {hhmm(r['ts'])} ({r['lead']:.2f}) | {r['n_frames']} (+{r['n_skipped_later']} later frames without centre) | {r['centre']:.5f} | {r['gap']:.3f} {'' if r['info'] == 'ok' else r['info']} | {r['print']:.4f} | "
          f"{fmt(r['err'] * 100)} | {('%.4f' % r['prev']) if r['prev'] is not None else '-'} ({'yes' if r['prev_avail'] else 'no'}) | {fmt(n1)} | "
          f"{('%.4f' % r['last_known']) if r['last_known'] is not None else '-'} | {fmt(n2)}")
    p("")
    p("-- Part 2 summary (D series; one row per series x window; events are D events with a computable centre; cents) --")
    for (ser, wname), s in summ2.items():
        L = s["ladder"]
        if L is None:
            p(f"{ser} {wname}: n = 0 events with a ladder centre")
            continue

        def st(x):
            return "n=0" if x is None else (f"n={x['n']} mean {fmt(x['mean'] * 100)} sd {fmt(x['sd'] * 100, 2, False) if x['sd'] is not None else '-'} se {fmt(x['se'] * 100, 2, False) if x['se'] is not None else '-'} t {fmt(x['t'])} "
                                           f"(+{x['pos']}/-{x['neg']}) MAE {x['mae'] * 100:.2f} RMSE {x['rmse'] * 100:.2f}")
        p(f"{ser} {wname}: LADDER {st(L)}")
        if L["sd"] is not None and L["n"] >= 2:
            df = L["n"] - 1
            mde = (stats.t.ppf(0.975, df) + stats.t.ppf(0.80, df)) * L["sd"] / math.sqrt(L["n"])
            p(f"    minimum detectable bias (two-sided 5%, 80% power, this sd, n={L['n']}): {mde * 100:.2f} c   [sd of a single error is {L['sd'] * 100:.2f} c; the strike grid is 0.5 c]")
        p(f"    naive 1 prev-day print (events with D-1 print: {s['prev']['n'] if s['prev'] else 0}, strictly available at the frame: {s['n_prev_avail']}): {st(s['prev'])}")
        p(f"        ladder on those same events: {st(s['ladder_on_prev'])}")
        p(f"        |ladder err| - |naive1 err| (negative = ladder better): {st(s['dprev'])}")
        p(f"    naive 2 latest recorded print before the frame: {st(s['lk'])}")
        p(f"        ladder on those same events: {st(s['ladder_on_lk'])}")
        p(f"        |ladder err| - |naive2 err|: {st(s['dlk'])}")
    p("")
    # weekly rows summary
    for wname, lo, hi in WINDOWS:
        pooled = [r["err"] * 100 for (ser, w), s_ in summ2.items() if w == wname for r in s_["rows"]]
        if pooled:
            q = err_stats(pooled)
            p(f"pooled gas D + diesel D {wname} (descriptive, not tested; different commodities): n={q['n']} mean {fmt(q['mean'])} sd {q['sd']:.2f} (+{q['pos']}/-{q['neg']}) MAE {q['mae']:.2f}")
    p("-- weekly (W) events with the same close as a D event are the SAME print; shown in the log above, not tested (n = 1 per series) --")
    p("D events are first listed 15.7-15.9 h before the close (first frame of each D event above), so the 20-30 h window is empty for every D event; the only 20-30 h observations are the two weekly (W) events of 12-21 (one print each).")
    p("")

    # ================================================================ print Part 3
    p("== 3. LEAVE-ONE-OUT RUNG TEST ==")
    p("for every event frame with >= %d two-sided rungs: drop one two-sided rung, fit survival curve to the other two-sided rungs' mids (0.03..0.97, >= %d of them, with at least one mid below and one at or above 0.5), score the dropped rung." % (MIN_FIT + 2, MIN_FIT))
    p("flag YES: fit - mid > half-spread + fee(ask); flag NO: mid - fit > half-spread + fee(NO ask)  (identical to net edge > 0 at the recorded ask/bid on a 100 lot).  core = dropped mid 0.05..0.95 and strike inside the fitted rungs' span.")
    p(f"scored (event, frame) pairs per event: " + ", ".join(f"{ev.split(':')[1]} {n}" for ev, n in sorted(nfs.items())))
    for dist in ("normal", "logistic"):
        for grp, nm in ((True, "CORE"), (False, "TAIL / extrapolated")):
            rr = [r for r in recs if r["dist"] == dist and r["core"] == grp]
            if not rr:
                p(f"{dist} {nm}: no rung-frames")
                continue
            absr = sorted(abs(r["resid_c"]) for r in rr)
            q = lambda f: absr[min(len(absr) - 1, int(f * len(absr)))]
            fy = [r for r in rr if r["flag_y"]]
            fn = [r for r in rr if r["flag_n"]]
            fl = [r for r in rr if r["flag_y"] or r["flag_n"]]
            dep = [r for r in fl if (r["dep_y"] if r["flag_y"] else r["dep_n"]) >= DEPTH_MIN]
            rungs = {(r["event"], r["id"]) for r in fl}
            rungs_all = {(r["event"], r["id"]) for r in rr}
            events_fl = {r["event"] for r in fl}
            wall = sorted((r["wall_y"] + r["wall_n"]) / 2 * 100 for r in rr)
            p(f"{dist} {nm}: rung-frames {len(rr)} over {len(rungs_all)} rungs / {len({r['event'] for r in rr})} events; mean residual (mid - fit) {fmt(math.fsum(r['resid_c'] for r in rr) / len(rr))}c; |resid| median {q(0.5):.2f}c, p90 {q(0.9):.2f}c, max {absr[-1]:.2f}c; "
              f"median wall (hs + fee) {wall[len(wall) // 2]:.2f}c")
            p(f"    flagged rung-frames {len(fl)} (YES {len(fy)}, NO {len(fn)}) = {100.0 * len(fl) / len(rr):.1f}%; distinct rungs flagged {len(rungs)} of {len(rungs_all)}; events with a flag {len(events_fl)}; "
              f"with touch depth >= {DEPTH_MIN:.0f} contracts: {len(dep)} rung-frames")
            for mg in (0.01, 0.02):
                p(f"    flagged beyond wall + {mg * 100:.0f}c: " + str(sum(1 for r in rr if r['gy'] > r['wall_y'] + mg or r['gn'] > r['wall_n'] + mg)))
            p(f"    flagged by lead: " + ", ".join(f"{lo}-{hi}h {sum(1 for r in fl if lo <= r['lead'] < hi)}" for lo, hi in ((0, 2), (2, 6), (6, 12), (12, 24), (24, 99))))
            tmed = sorted((r["touch"] if "touch" in r else (r["dep_y"] if r["flag_y"] else r["dep_n"])) for r in fl)
            if tmed:
                p(f"    touch depth of flagged side (contracts): median {tmed[len(tmed) // 2]:.1f}, min {tmed[0]:.1f}, max {tmed[-1]:.1f}")
    p("")
    p("-- how much information each LOO fit has: informative rungs (two-sided, mid 0.03..0.97) left after dropping one --")
    nfit = sorted(r["n_fit"] for r in recs if r["dist"] == "normal")
    p(f"scored rung-frames {len(nfit)}: n_fit min {nfit[0]}, median {nfit[len(nfit) // 2]}, max {nfit[-1]}; share with n_fit <= 4: {sum(1 for x in nfit if x <= 4) / len(nfit):.2f}; "
      f"two parameters are fitted, so degrees of freedom = n_fit - 2")
    for dist in ("normal", "logistic"):
        rr = [r for r in recs if r["dist"] == dist and r["core"]]
        r5 = [r for r in rr if r["n_fit"] >= 5]
        if r5:
            p(f"{dist} CORE with n_fit >= 5 (descriptive sensitivity): rung-frames {len(r5)}, flagged {sum(1 for r in r5 if r['flag_y'] or r['flag_n'])} ({100.0 * sum(1 for r in r5 if r['flag_y'] or r['flag_n']) / len(r5):.1f}%), median |resid| {sorted(abs(r['resid_c']) for r in r5)[len(r5) // 2]:.2f}c")
    p("-- placebo (POST-RUN; method noise floor): same frames, same strikes and spreads, mids REPLACED by the full-ladder fit of the same distribution rounded to 1c quote ticks; the flag rate here is the false-flag rate of the method itself --")
    for dist in ("normal", "logistic"):
        rr = [r for r in plac if r["dist"] == dist and r["core"]]
        if rr:
            p(f"{dist} placebo CORE: rung-frames {len(rr)}, flagged {sum(1 for r in rr if r['flag_y'] or r['flag_n'])} ({100.0 * sum(1 for r in rr if r['flag_y'] or r['flag_n']) / len(rr):.1f}%), median |resid| {sorted(abs(r['resid_c']) for r in rr)[len(rr) // 2]:.2f}c, p90 {sorted(abs(r['resid_c']) for r in rr)[int(0.9 * len(rr))]:.2f}c")
    p("-- evidence rule: first flag per rung (core only), taker, held to settlement, net of fee; per-event mean then mean across events --")
    for dist in ("normal", "logistic"):
        ts_ = trade_stats.get(dist)
        if not ts_:
            p(f"{dist}: no trades")
            continue
        p(f"{dist}: trades {len(ts_['pairs'])}, events {ts_['n']}, mean per event {fmt(ts_['mean'])}c, se {fmt(ts_['se'], 2, False)}, t {fmt(ts_['t'])}; events positive {sum(1 for v in ts_['em'].values() if v > 0)}, negative {sum(1 for v in ts_['em'].values() if v < 0)}; "
          f"trade-level: wins {sum(1 for _, v in ts_['pairs'] if v > 0)} of {len(ts_['pairs'])}, total {math.fsum(v for _, v in ts_['pairs']):+.1f}c over the trades")
        for ev, v in ts_["em"].items():
            nt = sum(1 for e_, _ in ts_["pairs"] if e_ == ev)
            p(f"    {ev}: {nt} trades, mean {fmt(v)}c")
    p("-- secondary (POST-RUN, descriptive, NOT in the test ledger): same rule but the flag also needs touch depth >= %d contracts; and how many first flags sit in the first frame of the event --" % DEPTH_MIN)
    for dist in ("normal", "logistic"):
        fd = {}
        for r in sorted((r for r in recs if r["dist"] == dist and r["core"]), key=lambda r: (r["ts"], r["id"])):
            for side in ("y", "n"):
                if r["flag_" + side] and (r["dep_" + side] >= DEPTH_MIN):
                    k = (r["event"], r["id"])
                    if k not in fd:
                        fd[k] = r["net_" + side]
                    break
        pairs = sorted((k[0], v) for k, v in fd.items())
        if pairs:
            mean, se, t, n, em = cluster(pairs)
            p(f"{dist} depth-filtered: trades {len(pairs)}, events {n}, mean per event {fmt(mean)}c, t {fmt(t)}, events positive {sum(1 for v in em.values() if v > 0)}, negative {sum(1 for v in em.values() if v < 0)}")
        ff = [r for k, (side, r) in first.items() if k[0] == dist]
        p(f"{dist}: first flags {len(ff)}, of which with lead >= 15 h (the first hour after listing) {sum(1 for r in ff if r['lead'] >= 15)}, touch depth < 10 contracts {sum(1 for k, (side, r) in first.items() if k[0] == dist and (r['dep_y'] if side == 'y' else r['dep_n']) < DEPTH_MIN)}")
    p("")
    p("-- maker context (POST-RUN, DESCRIPTIVE ONLY; frames carry no trade tape, so fills and adverse selection cannot be measured; includes the unsettled 12-25 events, quotes only): core two-sided rungs, consecutive frames <= 45 min apart --")
    for ser in SERIES:
        v = mk_ctx.get(ser, [])
        if v:
            sp = sorted(x[1] for x in v)
            dm = [x[2] for x in v]
            mean_abs = math.fsum(abs(x) for x in dm) / len(dm)
            sd_ = math.sqrt(math.fsum(x * x for x in dm) / len(dm))
            p(f"{ser}: rung-pairs {len(v)} over {len({x[0] for x in v})} events; spread median {sp[len(sp) // 2]:.1f}c, mean half-spread {math.fsum(sp) / len(sp) / 2:.2f}c; next-frame mid change: mean |d| {mean_abs:.2f}c, rms {sd_:.2f}c ({sd_ / (math.fsum(sp) / len(sp) / 2):.1f}x the mean half-spread)")
    p("")
    p("-- first-flag trades (core), listing: dist | event | rung | side | frame (lead h) | mid | fit | edge over wall c | depth | outcome | net c --")
    for k, (side, r) in sorted(first.items(), key=lambda kv: (kv[0][0], kv[1][1]["ts"], kv[0][2])):
        g = (r["gy"] - r["wall_y"]) if side == "y" else (r["gn"] - r["wall_n"])
        p(f"{k[0]} | {k[1]} | {k[2].split('-')[-1]} | {'YES' if side == 'y' else 'NO'} | {hhmm(r['ts'])} ({r['lead']:.1f}) | {r['mid']:.3f} | {r['ph']:.3f} | {g * 100:+.2f} | {(r['dep_y'] if side == 'y' else r['dep_n']):.0f} | {int(r['pay'])} | {fmt(r['net_y'] if side == 'y' else r['net_n'])}")
    p("")

    # ================================================================ section 4 tests ledger
    p("== 4. TEST LEDGER (every t-test run; Bonferroni over all of them) ==")
    p(f"m = {m} tests run. Part 1 tested cells have >= {MIN_EVENTS} events (both sides counted). Student-t two-sided p, df = events - 1; adjusted p = min(1, m * p).")
    for t_ in TESTS:
        p(f"{t_['name']} | n {t_['n']} | t {fmt(t_['t'])} | p {('%.4f' % t_['p']) if t_['p'] is not None else '-'} | p_adj {('%.4f' % t_['p_adj']) if t_['p_adj'] is not None else '-'}")
    p(f"tests with p_adj < 0.05: {sum(1 for t_ in TESTS if t_['p_adj'] is not None and t_['p_adj'] < 0.05)}; smallest raw p: {min((t_['p'] for t_ in TESTS if t_['p'] is not None), default=None)}")
    p("")
    p("== 5. SELF-TESTS ==")
    for line in self_test():
        p(line)
    print("\n".join(OUT))


if __name__ == "__main__":
    main()
