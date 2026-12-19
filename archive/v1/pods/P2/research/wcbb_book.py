"""KXNCAAWBGAME (women's college basketball game winner) maker study. READ-ONLY: reads data/snaps only.

Question: would a post-only, pre-tip maker on this maker-free series earn the spread or get picked off?

Conventions
  * scheduled tip = close - 48 h (Kalshi's 48 h postponement clause; close - exp = 45 h on every market in sample).
  * hours-to-tip (htt) is measured at the snapshot ts. "pre-tip" = htt > 0.
  * two-sided = yb and ya both present (> 0).
  * consecutive-snap windows only when the gap is < 45 min (the 12-02 -> 12-09 gap is excluded).
  * no-vig value of leg A (both legs two-sided): nv_A = mid_A / (mid_A + mid_B). Fallback for an event with one
    two-sided leg: own mid (reported separately as 'own').
  * markout (cents, per contract) of a hypothetical touch-joining quote at snap t:
        bid at yb_t:  nv_later - yb_t       ask at ya_t:  ya_t - nv_later       (+ = earned, - = picked off)
  * pick-off test: a window "printed" if vol rose. The print is classed by `last` at t+1 vs the t touch:
    last >= ya_t -> ask lifted (a resting ask at ya_t would have filled), last <= yb_t -> bid hit.
    The markout of the quote that print would have filled is the fill-conditional markout.
Usage: python3 pods/P2/research/wcbb_book.py
"""
import collections
import glob
import gzip
import json
import os
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SERIES = "KXNCAAWBGAME"
MAXGAP = 45 * 60
HBUCKETS = [(-1e9, 0, "post-tip"), (0, 1, "<1h"), (1, 6, "1-6h"), (6, 24, "6-24h"), (24, 48, "24-48h"),
            (48, 96, "48-96h"), (96, 1e9, ">96h")]


def hb(h):
    for lo, hi, name in HBUCKETS:
        if lo <= h < hi:
            return name
    return "?"


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    i = int(k)
    j = min(i + 1, len(xs) - 1)
    return xs[i] + (xs[j] - xs[i]) * (k - i)


def fmt(xs, scale=100.0):
    if not xs:
        return "n=0"
    return "n=%d p10=%.1f p50=%.1f p90=%.1f mean=%.2f" % (
        len(xs), q(xs, .1) * scale, q(xs, .5) * scale, q(xs, .9) * scale, statistics.mean(xs) * scale)


def load():
    snaps = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "2026-12-0[29]", "*.json.gz"))):
        with gzip.open(f) as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        ms = {m["id"]: m for m in d.get("markets", []) if m.get("series") == SERIES}
        snaps.append((d["ts"], f[len(ROOT) + 1:], ms))
    snaps.sort(key=lambda s: s[0])
    return snaps


def two(m):
    return bool(m.get("yb")) and bool(m.get("ya")) and m["yb"] > 0 and m["ya"] > 0


def tip(m):
    return m["close"] - 48 * 3600


def htt(m, ts):
    return (tip(m) - ts) / 3600.0


def mid(m):
    return (m["yb"] + m["ya"]) / 2.0


def nv_of(ms, mid_id):
    """(value, kind) for market mid_id in snapshot dict ms."""
    m = ms.get(mid_id)
    if not m or not two(m):
        return None, None
    legs = [x for x in ms.values() if x["event"] == m["event"] and x["id"] != mid_id]
    if len(legs) == 1 and two(legs[0]):
        a, b = mid(m), mid(legs[0])
        return a / (a + b), "nv"
    return mid(m), "own"


def main():
    snaps = load()
    print("snapshots:", len(snaps), snaps[0][1], "->", snaps[-1][1])
    fees = collections.Counter(tuple(m.get("fee") or ()) for _, _, ms in snaps for m in ms.values())
    print("fee tuples:", dict(fees))
    print("results present:", sum(1 for _, _, ms in snaps for m in ms.values() if m.get("result")))
    print("close-exp (h):", sorted({round((m["close"] - m["exp"]) / 3600, 2) for _, _, ms in snaps for m in ms.values()}))

    # ---------- 1. coverage
    print("\n== 1. coverage per snap: markets, events, events with both legs, two-sided, two-sided pre-tip")
    htt_two = collections.Counter()
    for ts, f, ms in snaps:
        ev = collections.Counter(m["event"] for m in ms.values())
        ts2 = [m for m in ms.values() if two(m)]
        pre = [m for m in ts2 if htt(m, ts) > 0]
        print("%s mk=%d ev=%d ev2legs=%d two=%d two_pre=%d" % (
            f[-22:], len(ms), len(ev), sum(1 for v in ev.values() if v == 2), len(ts2), len(pre)))
        for m in ts2:
            htt_two[hb(htt(m, ts))] += 1
    print("pooled two-sided market-obs by hours-to-tip:", {b[2]: htt_two[b[2]] for b in HBUCKETS})

    # ---------- 2. book quality pre-tip
    print("\n== 2. pre-tip book quality (two-sided obs)")
    for label, sel in (("12-02", "2026-12-02"), ("12-09", "2026-12-09"), ("pooled", "")):
        spr, bs, asz, v24 = [], [], [], []
        for ts, f, ms in snaps:
            if sel not in f:
                continue
            for m in ms.values():
                if two(m) and htt(m, ts) > 0:
                    spr.append(m["ya"] - m["yb"])
                    bs.append(m.get("ybs") or 0)
                    asz.append(m.get("yas") or 0)
                    v24.append(m.get("vol24") or 0)
        if not spr:
            continue
        print("[%s] spread(c) %s" % (label, fmt(spr)))
        print("[%s] share spread>=2c %.1f%%  ==1c %.1f%%  >=5c %.1f%%" % (
            label, 100 * sum(s >= 0.015 for s in spr) / len(spr), 100 * sum(abs(s - .01) < .005 for s in spr) / len(spr),
            100 * sum(s >= 0.045 for s in spr) / len(spr)))
        print("[%s] bid size %s" % (label, fmt(bs, 1)))
        print("[%s] ask size %s" % (label, fmt(asz, 1)))
        print("[%s] vol24 %s ; share vol24<1: %.1f%%" % (label, fmt(v24, 1), 100 * sum(v < 1 for v in v24) / len(v24)))

    # template check: last snap of 12-09 and pooled distinct (ybs,yas)/spread signatures across events
    print("\n-- template check (pre-tip two-sided, per snapshot: most common size at either touch and its event count)")
    for ts, f, ms in snaps:
        pre = [m for m in ms.values() if two(m) and htt(m, ts) > 0]
        if len(pre) < 10:
            continue
        sizes = collections.Counter()
        for m in pre:
            for s in (m.get("ybs"), m.get("yas")):
                sizes[round(s or 0, 2)] += 1
        top = sizes.most_common(3)
        pairs = collections.Counter((round(m["ybs"], 2), round(m["yas"], 2)) for m in pre).most_common(1)
        sprc = collections.Counter(round((m["ya"] - m["yb"]) * 100) for m in pre).most_common(3)
        rnd = sum(1 for m in pre for s in (m["ybs"], m["yas"]) if s and abs(s - round(s / 100) * 100) < 1e-6) / (2 * len(pre))
        print("%s n=%d top touch sizes=%s top (ybs,yas)=%s spreads(c)=%s round-100 share=%.0f%%" % (
            f[-22:], len(pre), top, pairs, sprc, 100 * rnd))

    # ---------- 3. flow by hours-to-tip
    print("\n== 3. flow: dvol between consecutive snaps (gap<45m), bucketed by htt at the START snap")
    flow = collections.defaultdict(lambda: [0, 0, 0.0, []])  # windows, printed, contracts, per-window positives
    pairs = [(snaps[i], snaps[i + 1]) for i in range(len(snaps) - 1) if snaps[i + 1][0] - snaps[i][0] < MAXGAP]
    for (t0, f0, a), (t1, f1, b) in pairs:
        for mid_id, m0 in a.items():
            m1 = b.get(mid_id)
            if not m1:
                continue
            dv = (m1.get("vol") or 0) - (m0.get("vol") or 0)
            k = hb(htt(m0, t0))
            r = flow[k]
            r[0] += 1
            if dv > 0.5:
                r[1] += 1
                r[3].append(dv)
            r[2] += max(dv, 0)
    for lo, hi, name in HBUCKETS:
        r = flow.get(name)
        if not r:
            continue
        print("%-8s windows=%4d printed=%4d (%.0f%%) contracts=%10.0f per-window=%8.1f median|printed=%.0f" % (
            name, r[0], r[1], 100 * r[1] / r[0], r[2], r[2] / r[0], statistics.median(r[3]) if r[3] else 0))

    # ---------- 4. two-leg consistency
    print("\n== 4. two-leg consistency (pre-tip, both legs two-sided)")
    sums, bidsum, asksum, mirror = [], [], [], 0
    through_bid = through_ask = n_legs = room = 0
    nleg2 = 0
    for ts, f, ms in snaps:
        byev = collections.defaultdict(list)
        for m in ms.values():
            byev[m["event"]].append(m)
        for ev, legs in byev.items():
            if len(legs) != 2 or not all(two(x) for x in legs) or htt(legs[0], ts) <= 0:
                continue
            nleg2 += 1
            A, B = legs
            sums.append(mid(A) + mid(B))
            bidsum.append(A["yb"] + B["yb"])
            asksum.append(A["ya"] + B["ya"])
            if abs(A["yb"] + B["ya"] - 1) < 1e-6 and abs(A["ya"] + B["yb"] - 1) < 1e-6:
                mirror += 1
            for X, Y in ((A, B), (B, A)):
                other = 1 - mid(Y)  # other leg's value for X
                n_legs += 1
                if X["ya"] - X["yb"] >= 0.015:
                    room += 1
                    if X["yb"] + 0.01 > other + 1e-9:
                        through_bid += 1
                    if X["ya"] - 0.01 < other - 1e-9:
                        through_ask += 1
    print("event-obs=%d  midA+midB %s" % (nleg2, fmt(sums)))
    print("ybA+ybB %s ; share >1 (cross-leg arb): %d" % (fmt(bidsum), sum(x > 1.0001 for x in bidsum)))
    print("yaA+yaB %s ; share <1: %d" % (fmt(asksum), sum(x < 0.9999 for x in asksum)))
    print("mirror books (ybA = 1-yaB and yaA = 1-ybB): %d/%d" % (mirror, nleg2))
    print("leg-obs=%d with room (spread>=2c)=%d ; 1c-inside bid above other leg's value: %d ; 1c-inside ask below it: %d" % (
        n_legs, room, through_bid, through_ask))

    # ---------- 5. markouts
    print("\n== 5. markouts of touch-joining quotes (cents; + = maker earned). value = no-vig (nv) or own mid")
    rows = []  # (kind, side, htt bucket, printed class, mo_next, mo_last, edge0)
    idx = {s[0]: i for i, s in enumerate(snaps)}
    for i, (t0, f0, a) in enumerate(snaps):
        if i + 1 >= len(snaps) or snaps[i + 1][0] - t0 >= MAXGAP:
            continue
        t1, f1, b = snaps[i + 1]
        for mid_id, m0 in a.items():
            if not two(m0) or htt(m0, t0) <= 0:
                continue
            v0, k0 = nv_of(a, mid_id)
            v1, k1 = nv_of(b, mid_id)
            if v1 is None or htt(m0, t1) <= 0:
                continue
            # last pre-tip snap in the same contiguous block
            vl = None
            hl = None
            j = i + 1
            while j < len(snaps) and snaps[j][0] - snaps[j - 1][0] < MAXGAP and htt(m0, snaps[j][0]) > 0:
                vv, kk = nv_of(snaps[j][2], mid_id)
                if vv is not None:
                    vl = vv
                    hl = htt(m0, snaps[j][0])
                j += 1
            m1 = b[mid_id]
            dv = (m1.get("vol") or 0) - (m0.get("vol") or 0)
            last1 = m1.get("last")
            cls = "none"
            if dv > 0.5:
                cls = "other"
                if last1 is not None and last1 >= m0["ya"] - 1e-9:
                    cls = "lift"
                elif last1 is not None and last1 <= m0["yb"] + 1e-9:
                    cls = "hit"
            kind = "nv" if (k0 == "nv" and k1 == "nv") else "own"
            for side, px in (("bid", m0["yb"]), ("ask", m0["ya"])):
                sgn = 1 if side == "bid" else -1
                mo1 = sgn * (v1 - px)
                mol = sgn * (vl - px) if vl is not None else None
                e0 = sgn * (v0 - px)
                rows.append((kind, side, hb(htt(m0, t0)), cls, mo1, mol, e0, v1 - v0, hl))

    def summ(sel, label):
        xs = [r[4] for r in rows if sel(r)]
        ls = [r[5] for r in rows if sel(r) and r[5] is not None]
        es = [r[6] for r in rows if sel(r)]
        if not xs:
            print("%-40s n=0" % label)
            return
        print("%-40s n=%4d  edge@t mean=%5.2f | next: mean=%6.2f med=%6.2f | last-pre-tip: n=%4d mean=%6.2f med=%6.2f" % (
            label, len(xs), 100 * statistics.mean(es), 100 * statistics.mean(xs), 100 * statistics.median(xs),
            len(ls), 100 * statistics.mean(ls) if ls else float("nan"), 100 * statistics.median(ls) if ls else float("nan")))

    for kind in ("nv", "own"):
        for side in ("bid", "ask"):
            summ(lambda r, k=kind, s=side: r[0] == k and r[1] == side, "%s %s all" % (kind, side))
    print("-- fill-conditional (would this print have filled the touch quote?), nv+own pooled")
    summ(lambda r: r[1] == "ask" and r[3] == "lift", "ask | ask lifted (filled)")
    summ(lambda r: r[1] == "bid" and r[3] == "hit", "bid | bid hit (filled)")
    summ(lambda r: r[1] == "ask" and r[3] == "none", "ask | no print")
    summ(lambda r: r[1] == "bid" and r[3] == "none", "bid | no print")
    summ(lambda r: r[3] == "other", "both | printed, last inside touch")
    print("-- fill-conditional nv only")
    summ(lambda r: r[0] == "nv" and r[1] == "ask" and r[3] == "lift", "nv ask | lifted")
    summ(lambda r: r[0] == "nv" and r[1] == "bid" and r[3] == "hit", "nv bid | hit")
    print("-- by hours-to-tip (both sides, nv+own)")
    for lo, hi, name in HBUCKETS[1:]:
        summ(lambda r, n=name: r[2] == n, "htt %s" % name)
        summ(lambda r, n=name: r[2] == n and ((r[1] == "ask" and r[3] == "lift") or (r[1] == "bid" and r[3] == "hit")),
             "htt %s filled-only" % name)
    cls = collections.Counter(r[3] for r in rows if r[1] == "bid")
    print("window print classes (per market-window):", dict(cls))
    # |value move| in printed vs unprinted windows
    pm = [abs(r[7]) for r in rows if r[1] == "bid" and r[3] != "none"]
    nm = [abs(r[7]) for r in rows if r[1] == "bid" and r[3] == "none"]
    hls = [r[8] for r in rows if r[1] == "bid" and r[8] is not None]
    print("hours-to-tip at the 'last pre-tip' snap actually used: p10=%.1f p50=%.1f p90=%.1f ; share <=2h: %.1f%%" % (
        q(hls, .1), q(hls, .5), q(hls, .9), 100 * sum(h <= 2 for h in hls) / len(hls)))
    print("|value move| next snap (c): printed %s ; unprinted %s" % (fmt(pm), fmt(nm)))

    # ---------- 6. settlement
    print("\n== 6. settlement")
    res = [(m["id"], m["result"]) for _, _, ms in snaps for m in ms.values() if m.get("result")]
    print("markets with result in snaps: %d" % len(set(res)))


if __name__ == "__main__":
    main()
