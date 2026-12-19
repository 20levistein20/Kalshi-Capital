"""Index sibling study (read-only): can KXINX / KXNASDAQ100 brackets be priced off the same-close
KXINXU / KXNASDAQ100U threshold ladder (bracket [lo, hi] = T(>= lo) - T(>= hi + tick)), as P3-04 does
for KXBTC/KXETH off KXBTCD/KXETHD, and is there enough bracket flow for a maker?

Inputs (never written): data/snaps/<day>/<HHMM>.json.gz (engine compact snapshots; NOTE the engine keeps
only markets with vol24 > 0 or held/watched by a bot, see engine/runner.py `_compact` filter), and
data/episodes/<day>/steps.jsonl.gz (recorder: trade prints with taker side for up to 150 markets/step).

Sections printed:
  1 coverage   bracket events vs same-close threshold events; bracket observations with both bounding
               threshold rungs present / two-sided / passing P3-04's sibling filter (spread, size)
  2 anchor     threshold spreads at the bounding rungs; fair band width = spread(T_lo) + spread(T_hi)
               (= [ask(T_lo) - bid(T_hi)] - [bid(T_lo) - ask(T_hi)]); bracket's own spread for comparison
  3 mispricing bracket mid - sibling mid; bracket bid above band top / ask below band bottom; by hours to close
  4 flow       prints on index brackets between consecutive snapshots (vol / vol24 deltas) and episode
               prints with side; those while the bracket was in a sibling maker's universe; those at a price
               a quote at sibling mid -/+ edge would have been at or better than (engine _hits rule)
Usage: python3 pods/P3/research/index_sibling_study.py [--edge 0.01] [--sib-spread 0.03,0.05,0.10,0.20]
"""
import argparse
import collections
import glob
import gzip
import json
import os
import statistics
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PAIRS = {"KXINX": "KXINXU", "KXNASDAQ100": "KXNASDAQ100U"}
TSERIES = set(PAIRS.values())
GAP_MAX = 40 * 60          # consecutive snapshots must be <= 40 min apart to count a delta window


def load_snaps():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        out.append((float(d["ts"]), f, {m["id"]: m for m in d.get("markets") or []}))
    out.sort(key=lambda r: r[0])
    return out


def load_prints():
    """{market id 'K:...': [print]} from every episode day (deduped by (ts, yp, n, side))."""
    pr, seen = collections.defaultdict(list), set()
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "episodes", "*", "steps.jsonl.gz"))):
        for line in gzip.open(f):
            s = json.loads(line)
            for p in s.get("trades") or []:
                t = p.get("t") or ""
                if not (t.startswith("KXINX-") or t.startswith("KXNASDAQ100-")):
                    continue
                k = (t, p["ts"], p["yp"], p["n"], p["side"])
                if k in seen:
                    continue
                seen.add(k)
                pr["K:" + t].append(p)
    return pr


def et_hour(ts):
    d = datetime.fromtimestamp(ts, timezone.utc)

    def sunday(month, n):
        first = datetime(d.year, month, 1, tzinfo=timezone.utc)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    dst = sunday(3, 2) + timedelta(hours=7) <= d < sunday(11, 1) + timedelta(hours=6)
    loc = d + timedelta(hours=-4 if dst else -5)
    return loc.weekday(), loc.hour + loc.minute / 60.0


def rth(ts):
    wd, h = et_hour(ts)
    return wd < 5 and 9.5 <= h < 16.0


def two_sided(m):
    return m is not None and m.get("yb") is not None and m.get("ya") is not None


def ladders(snap):
    """{(und, close): {floor: market}} for threshold series, and [(key, bracket)] for bracket series."""
    lad, brs = collections.defaultdict(dict), []
    for m in snap.values():
        s, st = m.get("series"), m.get("strike") or {}
        if not m.get("und") or m.get("close") is None:
            continue
        key = (m["und"], m["close"])
        if s in TSERIES and st.get("type") in ("greater", "greater_or_equal") and st.get("floor") is not None:
            lad[key][float(st["floor"])] = m
        elif s in PAIRS and st.get("type") == "between" and st.get("floor") is not None and st.get("cap") is not None:
            brs.append((key, m))
    return lad, brs


def sib(lad, x, tol):
    best = None
    for fl, m in lad.items():
        if abs(fl - x) <= tol and (best is None or abs(fl - x) < abs(best[0] - x)):
            best = (fl, m)
    return None if best is None else best[1]


def pct(xs, qs=(0.1, 0.25, 0.5, 0.75, 0.9)):
    if not xs:
        return "n=0"
    s = sorted(xs)
    return "n=%d " % len(s) + " ".join("p%d=%.3f" % (int(q * 100), s[min(len(s) - 1, int(q * len(s)))]) for q in qs) + \
        " mean=%.3f" % statistics.mean(s)


def tau_bucket(h):
    return "<1h" if h < 1 else "1-6h" if h < 6 else "6-12h" if h < 12 else "12-24h" if h < 24 else ">=24h"


def obs_for(snap, ts, lad_all, key, b, tol_frac=0.05):
    lo, hi = float(b["strike"]["floor"]), float(b["strike"]["cap"])
    w = hi - lo
    lad = lad_all.get(key) or {}
    L, H = sib(lad, lo, tol_frac * w), sib(lad, hi, tol_frac * w)
    o = {"id": b["id"], "event": b["event"], "series": b["series"], "ts": ts, "tau_h": (b["close"] - ts) / 3600.0,
         "lad": bool(lad), "L": L, "H": H, "b": b, "rth": rth(ts)}
    if L is not None and H is not None and L["id"] != H["id"] and two_sided(L) and two_sided(H):
        o["sL"], o["sH"] = L["ya"] - L["yb"], H["ya"] - H["yb"]
        o["fair"] = (L["yb"] + L["ya"]) / 2.0 - (H["yb"] + H["ya"]) / 2.0
        o["band"] = (L["yb"] - H["ya"], L["ya"] - H["yb"])
        o["bw"] = o["band"][1] - o["band"][0]
        o["szmin"] = min(L.get("ybs") or 0, L.get("yas") or 0, H.get("ybs") or 0, H.get("yas") or 0)
    return o


def good(o, max_spread, min_size=50):
    return "fair" in o and o["sL"] <= max_spread + 1e-9 and o["sH"] <= max_spread + 1e-9 and o["szmin"] >= min_size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--edge", type=float, default=0.01)
    ap.add_argument("--sib-spread", default="0.03,0.05,0.10,0.20")
    a = ap.parse_args()
    spreads = [float(x) for x in a.sib_spread.split(",")]
    snaps = load_snaps()
    prints = load_prints()
    print("snapshots: %d (%s .. %s UTC), days %s" % (
        len(snaps), datetime.fromtimestamp(snaps[0][0], timezone.utc).strftime("%m-%d %H:%M"),
        datetime.fromtimestamp(snaps[-1][0], timezone.utc).strftime("%m-%d %H:%M"),
        sorted({os.path.basename(os.path.dirname(f)) for _, f, _ in snaps})))
    print("snapshots inside US cash hours (09:30-16:00 ET, Mon-Fri): %d" % sum(rth(t) for t, _, _ in snaps))
    fees = collections.Counter()
    for _, _, snap in snaps:
        for m in snap.values():
            if m.get("series") in PAIRS or m.get("series") in TSERIES:
                fees[(m["series"], tuple(m.get("fee") or ()))] += 1
    print("fee field ['k', multiplier, maker-fee flag] by series (market-observations):", dict(fees))

    # ---------------------------------------------------------------- 1 coverage
    print("\n== 1 coverage ==")
    ev_b, ev_pair = set(), set()
    obs = []
    per_snap = []
    for ts, f, snap in snaps:
        lad, brs = ladders(snap)
        n = 0
        for key, b in brs:
            ev_b.add((b["series"], b["event"], key))
            if key in lad:
                ev_pair.add((b["series"], b["event"], key))
            o = obs_for(snap, ts, lad, key, b)
            obs.append(o)
            n += "fair" in o
        per_snap.append(n)
    print("bracket events seen: %d; with a same-close threshold event in the same snapshot: %d" % (len(ev_b), len(ev_pair)))
    for s, e, k in sorted(ev_b):
        print("   %-34s %-12s close %s  same-close ladder: %s" % (e, s, datetime.fromtimestamp(k[1], timezone.utc).strftime(
            "%Y-%m-%d %H:%MZ"), "yes" if (s, e, k) in ev_pair else "NO"))
    by_s = collections.defaultdict(collections.Counter)
    for o in obs:
        c = by_s[o["series"]]
        c["obs"] += 1
        c["ids"] += 0
        c["ladder"] += o["lad"]
        c["L"] += o["L"] is not None
        c["H"] += o["H"] is not None
        c["both"] += o["L"] is not None and o["H"] is not None
        c["both2"] += "fair" in o
        c["b2"] += two_sided(o["b"])
        for sp in spreads:
            c["good%.2f" % sp] += good(o, sp)
            c["any%.2f" % sp] += good(o, sp, 0)
    for s, c in sorted(by_s.items()):
        ids = {o["id"] for o in obs if o["series"] == s}
        ids2 = {o["id"] for o in obs if o["series"] == s and "fair" in o}
        print("%-12s bracket-observations %d (distinct markets %d; with both rungs two-sided ever: %d)" % (s, c["obs"], len(ids), len(ids2)))
        print("   same-close ladder present %d | lower rung %d | upper rung %d | both %d | both two-sided %d | bracket two-sided %d"
              % (c["ladder"], c["L"], c["H"], c["both"], c["both2"], c["b2"]))
        print("   pass P3-04 sibling filter (both rungs spread <= x, all four touch sizes >= 50): " +
              ", ".join("x=%.2f: %d" % (sp, c["good%.2f" % sp]) for sp in spreads))
        print("   same with NO size floor (spread only): " + ", ".join("x=%.2f: %d" % (sp, c["any%.2f" % sp]) for sp in spreads))
    # ---------------------------------------------------------------- 2 anchor
    print("\n== 2 anchor quality (bracket obs with both bounding rungs two-sided) ==")
    pair = [o for o in obs if "fair" in o]
    for s in sorted({o["series"] for o in pair}):
        ps = [o for o in pair if o["series"] == s]
        print(s)
        print("   rung spreads (T_lo and T_hi):", pct([o["sL"] for o in ps] + [o["sH"] for o in ps]))
        print("   fair band width spread(T_lo)+spread(T_hi):", pct([o["bw"] for o in ps]))
        print("   share with band width >= 0.15: %d/%d; >= 0.30: %d/%d" % (
            sum(o["bw"] >= 0.15 - 1e-9 for o in ps), len(ps), sum(o["bw"] >= 0.30 - 1e-9 for o in ps), len(ps)))
        bb = [o["b"]["ya"] - o["b"]["yb"] for o in ps if two_sided(o["b"])]
        print("   the bracket's OWN spread on the same observations:", pct(bb))
        tighter = sum(1 for o in ps if two_sided(o["b"]) and o["b"]["ya"] - o["b"]["yb"] < o["bw"] - 1e-9)
        print("   bracket book tighter than the sibling band: %d/%d" % (tighter, len(bb)))
        print("   min touch size over the 4 sibling quotes:", pct([o["szmin"] for o in ps]))
    # ---------------------------------------------------------------- 3 mispricing
    print("\n== 3 mispricing: bracket book vs sibling value ==")
    for s in sorted({o["series"] for o in pair}):
        ps = [o for o in pair if o["series"] == s and two_sided(o["b"])]
        print(s, "(bracket two-sided)")
        for bk in ("<1h", "1-6h", "6-12h", "12-24h", ">=24h"):
            q = [o for o in ps if tau_bucket(o["tau_h"]) == bk]
            if not q:
                continue
            d = [(o["b"]["yb"] + o["b"]["ya"]) / 2.0 - o["fair"] for o in q]
            above = sum(o["b"]["yb"] > o["band"][1] + 1e-9 for o in q)
            below = sum(o["b"]["ya"] < o["band"][0] - 1e-9 for o in q)
            print("   tau %-6s n=%3d  mid-fair %s | bid>band top %d | ask<band bottom %d | |mid-fair|>=5c %d" % (
                bk, len(q), pct(d, (0.1, 0.5, 0.9)), above, below, sum(abs(x) >= 0.05 for x in d)))
        one = [o for o in obs if o["series"] == s and "fair" in o and not two_sided(o["b"])]
        print("   one-sided bracket obs with a sibling value: %d" % len(one))
    # 3-leg lock check: bracket YES + T_hi YES + T_lo NO pays 1; bracket NO + T_lo YES + T_hi NO pays 2 (gross, before fees)
    lk = 0
    for o in pair:
        b, L, H = o["b"], o["L"], o["H"]
        if b.get("ya") is not None and L.get("na") is not None and H.get("ya") is not None and b["ya"] + H["ya"] + L["na"] < 1 - 1e-9:
            lk += 1
        if b.get("na") is not None and L.get("ya") is not None and H.get("na") is not None and b["na"] + L["ya"] + H["na"] < 2 - 1e-9:
            lk += 1
    print("3-leg locks with gross > 0 before fees (either direction): %d of %d obs" % (lk, len(pair)))

    # ---------------------------------------------------------------- 4 flow
    print("\n== 4 flow on index brackets ==")
    win_total = 0.0
    windows = []
    for i in range(1, len(snaps)):
        t0, _, s0 = snaps[i - 1]
        t1, _, s1 = snaps[i]
        if t1 - t0 > GAP_MAX:
            continue
        win_total += t1 - t0
        lad0, _ = ladders(s0)
        for mid, m1 in s1.items():
            st = m1.get("strike") or {}
            if m1.get("series") not in PAIRS or st.get("type") != "between":
                continue
            m0 = s0.get(mid)
            if m0 is not None:
                dv = (m1.get("vol") or 0) - (m0.get("vol") or 0)
                how = "vol delta"
            elif (m1.get("open") or 0) < t0:
                dv = m1.get("vol24") or 0                 # absent before = vol24 was 0 then (compact filter)
                how = "first appearance (vol24)"
            else:
                continue
            if dv <= 1e-9:
                continue
            key = (m1["und"], m1["close"])
            o = obs_for(s0, t0, lad0, key, m0 or m1)      # sibling value at the START of the window
            o.update({"dv": dv, "how": how, "last": m1.get("last"), "t1": t1})
            windows.append(o)
    hrs = win_total / 3600.0
    print("delta windows: %.1f h of consecutive snapshots (gap <= 40 min)" % hrs)
    print("windows with bracket volume: %d, contracts %.1f (by series: %s)" % (
        len(windows), sum(w["dv"] for w in windows),
        dict(collections.Counter(w["series"] for w in windows))))
    for w in sorted(windows, key=lambda w: (w["ts"], w["id"])):
        f = w.get("fair")
        print("   %s %-34s +%7.2f (%s) last %s | sibling fair %s band %s | tau %.1fh rth=%s" % (
            datetime.fromtimestamp(w["t1"], timezone.utc).strftime("%m-%d %H:%M"), w["id"][2:], w["dv"], w["how"], w["last"],
            "%.3f" % f if f is not None else "none", "%.2f..%.2f" % w["band"] if f is not None else "-", w["tau_h"], w["rth"]))
    inu = [w for w in windows if "fair" in w and 10 / 60.0 <= w["tau_h"] <= 48]
    print("windows in a sibling universe (both rungs two-sided, 10 min..48 h to close): %d, contracts %.1f" % (
        len(inu), sum(w["dv"] for w in inu)))
    for sp in spreads:
        g = [w for w in inu if good(w, sp)]
        g0 = [w for w in inu if good(w, sp, 0)]
        print("   ... and passing sibling filter spread<=%.2f/size>=50: %d windows, %.1f contracts (no size floor: %d, %.1f)" % (
            sp, len(g), sum(w["dv"] for w in g), len(g0), sum(w["dv"] for w in g0)))
    reach = [w for w in inu if w["last"] is not None and abs(w["last"] - w["fair"]) >= a.edge - 1e-9]
    print("   last print at least %.0fc from sibling fair (a fair -/+ %.0fc quote would be at or better): %d windows, %.1f contracts" % (
        100 * a.edge, 100 * a.edge, len(reach), sum(w["dv"] for w in reach)))

    # episode prints with taker side, valued at the latest snapshot at or before the print
    print("\nepisode prints on index brackets (taker side known):")
    snap_ts = [t for t, _, _ in snaps]
    n_all = n_in = n_hit = 0
    c_all = c_in = c_hit = 0.0
    for mid in sorted(prints):
        for p in sorted(prints[mid], key=lambda p: p["ts"]):
            j = max([k for k, t in enumerate(snap_ts) if t <= p["ts"]], default=None)
            n_all += 1
            c_all += p["n"]
            fair, txt = None, "no snapshot before"
            if j is not None and p["ts"] - snap_ts[j] <= GAP_MAX:
                s0 = snaps[j][2]
                lad0, _ = ladders(s0)
                b = s0.get(mid)
                if b is None:                      # bracket not in the snapshot: rebuild its strike from a later one
                    b = next((sn[2][mid] for sn in snaps if mid in sn[2]), None)
                if b is not None:
                    o = obs_for(s0, snap_ts[j], lad0, (b["und"], b["close"]), b)
                    fair = o.get("fair")
                    txt = "fair %.3f band %.2f..%.2f" % (fair, *o["band"]) if fair is not None else "no two-sided sibling pair"
            hit = False
            if fair is not None:
                n_in += 1
                c_in += p["n"]
                # engine _hits: YES bid at fair-edge hit by a 'no' taker at yp <= bid; NO bid (YES ask fair+edge) by 'yes' at yp >= ask
                hit = (p["side"] == "no" and p["yp"] <= fair - a.edge + 1e-9) or (p["side"] == "yes" and p["yp"] >= fair + a.edge - 1e-9)
                n_hit += hit
                c_hit += p["n"] * hit
            print("   %s %-34s %s %.2f x%.2f | %s%s" % (
                datetime.fromtimestamp(p["ts"], timezone.utc).strftime("%m-%d %H:%M:%S"), mid[2:], p["side"], p["yp"], p["n"], txt,
                " | WOULD FILL a fair-/+%.0fc quote" % (100 * a.edge) if hit else ""))
    print("episode prints: %d (%.1f contracts); with a sibling fair: %d (%.1f); at/through fair-/+%.0fc on the right side: %d (%.1f)" % (
        n_all, c_all, n_in, c_in, 100 * a.edge, n_hit, c_hit))
    if hrs > 0:
        rate = len(reach) / hrs
        print("\nfill-opportunity rate from snapshot windows: %.3f windows/h -> %.1f per 30 days at 24h/day (upper bound: "
              "a window can be one print; the engine fills maker_print_fraction=0.5 of each print)" % (rate, rate * 24 * 30))


# Live check, transcribed from Kalshi connector get_market results fetched 2026-12-09 12:10:57-12:13:18Z
# (yes_bid, yes_ask). Kept here so the arithmetic can be re-run; re-pull before relying on it.
LIVE = {
    "KXINX-26DEC09H1600-B7187": (0.09, 0.10), "KXINXU-26DEC09H1600-T7174.9999": (0.65, 0.76),
    "KXINXU-26DEC09H1600-T7199.9999": (0.54, 0.63),
    "KXINX-26DEC09H1600-B7212": (0.11, 0.14), "KXINXU-26DEC09H1600-T7224.9999": (0.41, 0.49),
    "KXINX-26DEC09H1600-B7237": (0.11, 0.15), "KXINXU-26DEC09H1600-T7249.9999": (0.28, 0.40),
    "KXNASDAQ100-26DEC09H1600-B26350": (0.06, 0.10), "KXNASDAQ100U-26DEC09H1600-T26299.99": (0.52, 0.72),
    "KXNASDAQ100U-26DEC09H1600-T26399.99": (0.43, 0.62),
    "KXNASDAQ100-26DEC09H1600-B26450": (0.06, 0.13), "KXNASDAQ100U-26DEC09H1600-T26499.99": (0.34, 0.54),
}
LIVE_TRIPLES = [("KXINX-26DEC09H1600-B7187", "KXINXU-26DEC09H1600-T7174.9999", "KXINXU-26DEC09H1600-T7199.9999"),
                ("KXINX-26DEC09H1600-B7212", "KXINXU-26DEC09H1600-T7199.9999", "KXINXU-26DEC09H1600-T7224.9999"),
                ("KXINX-26DEC09H1600-B7237", "KXINXU-26DEC09H1600-T7224.9999", "KXINXU-26DEC09H1600-T7249.9999"),
                ("KXNASDAQ100-26DEC09H1600-B26350", "KXNASDAQ100U-26DEC09H1600-T26299.99", "KXNASDAQ100U-26DEC09H1600-T26399.99"),
                ("KXNASDAQ100-26DEC09H1600-B26450", "KXNASDAQ100U-26DEC09H1600-T26399.99", "KXNASDAQ100U-26DEC09H1600-T26499.99")]


def live_check():
    print("\n== live check (connector quotes 2026-12-09 ~12:11Z, 07:11 ET pre-market) ==")
    for b, lo, hi in LIVE_TRIPLES:
        bb, L, H = LIVE[b], LIVE[lo], LIVE[hi]
        fair = (L[0] + L[1]) / 2 - (H[0] + H[1]) / 2
        band = (L[0] - H[1], L[1] - H[0])
        print("   %-32s book %.2f/%.2f (spread %.2f) | rungs %.2f/%.2f, %.2f/%.2f | sibling mid %.3f band %.2f..%.2f width %.2f" % (
            b, bb[0], bb[1], bb[1] - bb[0], L[0], L[1], H[0], H[1], fair, band[0], band[1], band[1] - band[0]))


if __name__ == "__main__":
    main()
    live_check()
