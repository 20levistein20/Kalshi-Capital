"""P8 passive-quote markout on the AAA gasoline and diesel ladders (read-only; prints to stdout only).

Run from the repo root:  python3 -I research/notes/p8-aaa-markout-2026-12-22.py
Design is frozen in research/notes/p8-aaa-markout-2026-12-22.md section 1 (pre-registration), written before this
script was first run. Fill rule, cluster bootstrap and bar follow research/notes/p8-ladder-flow-markout-2026-12-22.py.
Deterministic: fixed seeds (crc32 of a label), sorted inputs. Reads only data/. Writes nothing.
"""
import glob
import gzip
import json
import math
import os
import sys
import zlib
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

SERIES = ["KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXDIESELD", "KXDIESELW", "KXDIESELMON"]
DAILY = ["KXAAAGASD", "KXDIESELD"]
BUCKETS = [">24h", "6-24h", "<6h"]
MAX_GAP = 2700.0
QTY = 10
PRINT_FRACTION = 0.5          # config/fund.json execution.maker_print_fraction (as in the earlier P8 note)
TAKER_RATE, MAKER_RATE = 0.07, 0.0175      # engine/fees.py (verified by reading it; fee schedule 2026-07-07)
EPS = 1e-9
DRAWS = 20000
ALPHA = 0.05
F1, F2, FALL = 18, 6, 24
MIN_CLUSTERS = 5
NARROW_TOD = 5 * 3600 + 30 * 60          # 05:30Z, identified EX POST from the evidence table below; descriptive only
VARIANTS = {   # name: (offset ticks, strictly-through only)
    "A (at or through, offset 1)": (1, False),
    "B (strictly through, offset 1)": (1, True),
    "C (at or through, offset 2)": (2, False),
}


def lv(a):
    return (100 * a / 2, 100 - 100 * a / 2)


LEVELS = {"raw": lv(ALPHA), "f18": lv(ALPHA / F1), "f6": lv(ALPHA / F2), "f24": lv(ALPHA / FALL)}


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def bucket(h):
    return ">24h" if h > 24 else ("6-24h" if h >= 6 else "<6h")


def tfmt(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%MZ")


def taker_fee(px, q, mult=1.0):
    raw = TAKER_RATE * mult * q * max(0.0, px * (1.0 - px))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


def maker_fee(px, q, mult, flag):
    if not flag:
        return 0.0
    raw = MAKER_RATE * mult * q * max(0.0, px * (1.0 - px))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


def two_sided(m):
    return m.get("yb") is not None and m.get("ya") is not None


def mid_of(m):
    return 0.5 * (m["yb"] + m["ya"])


# ------------------------------------------------------------------ load
snap_files = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = [load_gz(p) for p in snap_files]
frames.sort(key=lambda d: d["ts"])
ts_list = [d["ts"] for d in frames]
fmk = [{m["id"]: m for m in d["markets"] if m.get("series") in SERIES} for d in frames]

steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
assert [float(s["ts"]) for s in steps] == ts_list, "episode step timestamps differ from snap frame timestamps"
step_ts = ts_list

prints_all = {}
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        if p["t"].split("-")[0] not in SERIES:
            continue
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        if key not in prints_all:
            prints_all[key] = (p["t"], p["ts"], p["yp"], p["n"], p["side"], set())
        prints_all[key][5].add(k)
prints = defaultdict(list)
for key, v in prints_all.items():
    prints["K:" + v[0]].append((v[1], v[2], v[3], v[4], v[5]))
for v in prints.values():
    v.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

settled = {k: float(v[0]) for k, v in json.load(open("data/meta/settled.json")).items()}
ser = json.load(open("data/cache/kalshi_series.json"))["v"]
intervals = [k for k in range(len(frames) - 1) if ts_list[k + 1] - ts_list[k] <= MAX_GAP]

print("P8 AAA GAS/DIESEL LADDER PASSIVE-QUOTE MARKOUT")
print(f"numpy {np.__version__}, python {sys.version.split()[0]}; frames {len(frames)}; first {tfmt(ts_list[0])}, last {tfmt(ts_list[-1])}; "
      f"intervals (gap <= {MAX_GAP:.0f}s): {len(intervals)} of {len(frames) - 1}")
print("fee table (data/cache/kalshi_series.json):", {s: ser.get(s) for s in SERIES})
print("settled.json rungs of the six series:", sorted(k for k in settled if k[2:].split("-")[0] in SERIES) or "none")
print(f"unique prints of the six series in the tape: {len(prints_all)}; listed in an earlier step than their window end: "
      f"{sum(1 for v in prints_all.values() if v[1] > step_ts[min(v[5])])}")
for s in SERIES:
    print(f"  prints {s}: {sum(len(v) for t, v in prints.items() if t[2:].split('-')[0] == s)}")

# ------------------------------------------------------------------ census
print("\n" + "=" * 170)
print("SECTION 2: DATA CENSUS (all frames; quotes below use only intervals with a next frame)")
allm = [(k, m) for k in range(len(frames)) for m in fmk[k].values()]
ticks = sorted({m.get("tick") for _, m in allm})
print(f"tick values in the six series: {ticks}; status values: {sorted({m.get('status') for _, m in allm})}; "
      f"stale flags: {sorted({bool(m.get('stale')) for _, m in allm})}; fee flags by series: "
      f"{ {s: sorted({str(m.get('fee')) for _, m in allm if m['series'] == s}) for s in SERIES} }")
assert ticks == [0.01], ticks
gaps = sorted({round((ts_list[k + 1] - ts_list[k]) / 60) for k in range(len(frames) - 1)})
print(f"frame spacing in minutes (rounded) present: {gaps}; the one gap > 2700 s: "
      f"{[(tfmt(ts_list[k]), tfmt(ts_list[k + 1])) for k in range(len(frames) - 1) if ts_list[k + 1] - ts_list[k] > MAX_GAP]}")
# daily ladder close/open clock times (for the structural print window)
tods = defaultdict(set)
for _, m in allm:
    if m["series"] in DAILY:
        tods["close"].add(int(m["close"]) % 86400)
        tods["open"].add(int(m["open"]) % 86400)
print("daily ladders (KXAAAGASD, KXDIESELD) close time-of-day (s) and open time-of-day (s):", sorted(tods["close"]), sorted(tods["open"]))
assert len(tods["close"]) == 1 and len(tods["open"]) == 1
GAP_START, GAP_END = list(tods["close"])[0], list(tods["open"])[0]
print(f"  => structural print gap [{GAP_START // 3600:02d}:{GAP_START % 3600 // 60:02d}Z, {GAP_END // 3600:02d}:{GAP_END % 3600 // 60:02d}Z] each UTC day "
      f"(close of the day's daily ladders to open of the next); expiry (exp) clock times: "
      f"{ {s: sorted({int(m['exp']) % 86400 for _, m in allm if m['series'] == s}) for s in SERIES} }")

print("\nevents (distinct), rung-frames and rungs per frame, by series")
print(f"{'series':<12}{'events':>7}{'frames':>7}{'rungf':>7}{'rungs/f':>8}{'2sided':>7}{'2s%':>6}{'1c%':>6}{'sprd mean/med/p90 (ticks, 2-sided)':>38}"
      f"{'2s & mid.10-.90':>17}{'ev':>4}{'quote-univ rf':>14}{'ev':>4}")
cen = {}
for s in SERIES:
    rows = [(k, m) for k, m in allm if m["series"] == s]
    evs = {m["event"] for _, m in rows}
    fr = {k for k, _ in rows}
    two = [(k, m) for k, m in rows if two_sided(m)]
    spr = np.array([round((m["ya"] - m["yb"]) / m["tick"]) for _, m in two]) if two else np.array([0])
    inb = [(k, m) for k, m in two if 0.10 - 1e-9 <= mid_of(m) <= 0.90 + 1e-9]
    qu = [(k, m) for k, m in two if (m["ya"] - m["yb"]) / m["tick"] >= 2 - 1e-6 and 0.05 - 1e-9 <= mid_of(m) <= 0.95 + 1e-9]
    cen[s] = (len(rows), len(two), len(inb), len(qu))
    print(f"{s:<12}{len(evs):>7}{len(fr):>7}{len(rows):>7}{len(rows) / max(1, len(fr)):>8.1f}{len(two):>7}{100 * len(two) / max(1, len(rows)):>6.1f}"
          f"{100 * float(np.mean(spr == 1)):>6.1f}{'   %.2f / %.1f / %.1f' % (float(np.mean(spr)), float(np.median(spr)), float(np.percentile(spr, 90))):>35}"
          f"{len(inb):>17}{len({m['event'] for _, m in inb}):>4}{len(qu):>14}{len({m['event'] for _, m in qu}):>4}")
tot = [sum(cen[s][i] for s in SERIES) for i in range(4)]
print(f"{'ALL':<12}{len({m['event'] for _, m in allm}):>7}{len(frames):>7}{tot[0]:>7}{'':>8}{tot[1]:>7}{100 * tot[1] / tot[0]:>6.1f}{'':>6}{'':>35}{tot[2]:>17}{'':>4}{tot[3]:>14}")
print("  rungf = listed rung-frames; 2s = both yb and ya present; '2s & mid.10-.90' = two-sided with mid in [0.10, 0.90] (the only place a quote can earn); "
      "quote-univ = two-sided, spread >= 2 ticks, mid in [0.05, 0.95] (before the interval and bucket filters).")
print("  events by series: " + "; ".join(f"{s}: {sorted({m['event'][2:] for _, m in allm if m['series'] == s})}" for s in SERIES))
# rung-frames per hours bucket in the 0.10-0.90 two-sided set
print("\ntwo-sided rung-frames with mid in [0.10, 0.90], by series x hours-to-close")
print(f"{'series':<12}" + "".join(f"{b:>8}" for b in BUCKETS))
for s in SERIES:
    cnt = defaultdict(int)
    for k, m in allm:
        if m["series"] == s and two_sided(m) and 0.10 - 1e-9 <= mid_of(m) <= 0.90 + 1e-9:
            cnt[bucket((m["close"] - ts_list[k]) / 3600.0)] += 1
    print(f"{s:<12}" + "".join(f"{cnt[b]:>8}" for b in BUCKETS))

# cross-check of the P4 note's census (its window: frames up to 2026-12-21 02:20Z, four series, 'in band' = mid in [0.15, 0.85])
P4_END = datetime(2026, 12, 21, 2, 20, tzinfo=timezone.utc).timestamp() + 60
p4s = ["KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"]
p4f = [k for k in range(len(frames)) if ts_list[k] <= P4_END]
print(f"\ncross-check of research/notes/p4-ladder-maker-economics-2026-12-21.md section 2 on its own window: {len(p4f)} frames up to {tfmt(ts_list[p4f[-1]])}")
tot_rf = tot_2s = tot_in = 0
spr_hist = defaultdict(int)
for s in p4s:
    rows = [m for k in p4f for m in fmk[k].values() if m["series"] == s]
    two = [m for m in rows if two_sided(m)]
    inb = [m for m in two if 0.15 - 1e-9 <= mid_of(m) <= 0.85 + 1e-9]
    for m in inb:
        spr_hist[min(5, round((m["ya"] - m["yb"]) * 100))] += 1
    tot_rf += len(rows)
    tot_2s += len(two)
    tot_in += len(inb)
    print(f"  {s:<12} rung-frames {len(rows):>5}  two-sided {len(two):>4} ({100 * len(two) / max(1, len(rows)):.1f}%)  two-sided with mid 0.15-0.85: {len(inb)}")
print(f"  total rung-frames {tot_rf}, two-sided {tot_2s} ({100 * tot_2s / tot_rf:.1f}%), in band {tot_in}; spreads (cents) of the in-band rung-frames: "
      f"{dict(sorted(spr_hist.items()))} (5 = 5 or more).  P4 note: 1,558 / 19.7% / 81; 1c 15, 2c 20, 3c 26, 4c 8, 5c+ 12")

# tape coverage
print("\ntape coverage: contracts in recorded prints in valid intervals / change in cumulative `vol` of the same markets over the same intervals")
for s in SERIES:
    tape = 0.0
    vold = 0.0
    for k in intervals:
        t0, t1 = ts_list[k], ts_list[k + 1]
        for mid_id, m in fmk[k].items():
            if m["series"] != s:
                continue
            nm = fmk[k + 1].get(mid_id)
            if nm is not None:
                vold += max(0.0, (nm.get("vol") or 0.0) - (m.get("vol") or 0.0))
            tape += sum(n for ts, yp, n, side, ls in prints.get(mid_id, []) if t0 < ts <= t1)
    print(f"  {s:<12} tape {tape:>10.0f}  vol change {vold:>11.0f}  coverage {100 * tape / vold if vold else float('nan'):>6.1f}%")

# ------------------------------------------------------------------ print-window evidence
print("\n" + "=" * 170)
print("PRINT-WINDOW EVIDENCE (identified ex post from this ledger; no fill or markout used)")
print("Per interval starting 04:00Z-14:00Z, pooled over the long-lived ladders alive in the gap: sum |change in mid| (cents) over rungs two-sided at both ends with mid in "
      "[0.03,0.97] at either end, and the change in cumulative vol (contracts), gas = KXAAAGASW+KXAAAGASM, diesel = KXDIESELW+KXDIESELMON. Full overnights: 12-20 and 12-21.")
print(f"{'interval':<22}{'gas rungs':>10}{'gas sum|d|c':>12}{'gas vol':>9}{'dsl rungs':>10}{'dsl sum|d|c':>12}{'dsl vol':>9}  daily ladders listed at k+1")
for k in intervals:
    t0 = ts_list[k]
    tod = t0 % 86400
    if not (4 * 3600 <= tod < 14 * 3600) or datetime.fromtimestamp(t0, timezone.utc).strftime("%m-%d") not in ("12-20", "12-21"):
        continue
    out = []
    for grp in (("KXAAAGASW", "KXAAAGASM"), ("KXDIESELW", "KXDIESELMON")):
        n = 0
        tt = 0.0
        dv = 0.0
        for mid_id, m in fmk[k].items():
            if m["series"] not in grp:
                continue
            nm = fmk[k + 1].get(mid_id)
            if nm is None:
                continue
            dv += (nm.get("vol") or 0.0) - (m.get("vol") or 0.0)
            if two_sided(m) and two_sided(nm):
                a, b = mid_of(m), mid_of(nm)
                if 0.03 <= a <= 0.97 or 0.03 <= b <= 0.97:
                    n += 1
                    tt += abs(b - a) * 100
        out += [n, tt, dv]
    nd = sum(1 for m in fmk[k + 1].values() if m["series"] in DAILY)
    print(f"{tfmt(t0) + '->' + tfmt(ts_list[k + 1])[6:]:<22}{out[0]:>10}{out[1]:>12.1f}{out[2]:>9.0f}{out[3]:>10}{out[4]:>12.1f}{out[5]:>9.0f}  {nd}")


def centre(ms):
    pts = sorted((m["strike"]["floor"], mid_of(m)) for m in ms if two_sided(m) and m["strike"].get("floor") is not None)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 != p1:
            return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None


print("\nladder-centre steps (0.5 crossing between adjacent two-sided rungs, linear; cents per gallon), per interval and event, both ends defined")
steps_c = defaultdict(list)
for k in intervals:
    for ev in sorted({m["event"] for m in fmk[k].values()}):
        a = centre([m for m in fmk[k].values() if m["event"] == ev])
        b = centre([m for m in fmk[k + 1].values() if m["event"] == ev])
        if a is not None and b is not None:
            s_ = [m for m in fmk[k].values() if m["event"] == ev][0]["series"]
            steps_c[s_].append((abs(b - a) * 100, ts_list[k], ev))
allst = []
for s in SERIES:
    v = steps_c[s]
    if not v:
        print(f"  {s:<12} no interval with a centre at both ends")
        continue
    a = np.array([x[0] for x in v])
    print(f"  {s:<12} intervals {len(v):>4}  median |step| {np.median(a):.3f}c  p90 {np.percentile(a, 90):.3f}c  max {a.max():.3f}c at {tfmt(max(v)[1])}")
    allst += [(x[0], x[1], x[2]) for x in v]
print("  ten largest centre steps across all events (cents/gal, interval start, event): " +
      "; ".join(f"{x[0]:.2f} {tfmt(x[1])} {x[2][2:]}" for x in sorted(allst, reverse=True)[:10]))
print("\nladder-centre drift over each event's life (first and last frame at which the centre is defined from two-sided rungs; cents per gallon)")
for ev in sorted({m["event"] for k in range(len(frames)) for m in fmk[k].values()}):
    cs = [(ts_list[k], centre([m for m in fmk[k].values() if m["event"] == ev])) for k in range(len(frames))]
    cs = [(t, c) for t, c in cs if c is not None]
    if len(cs) >= 2:
        print(f"  {ev[2:]:<22} centre defined in {len(cs):>3} frames; first {tfmt(cs[0][0])} {cs[0][1]:.4f}; last {tfmt(cs[-1][0])} {cs[-1][1]:.4f}; change {100 * (cs[-1][1] - cs[0][1]):+.2f}c")


def has_narrow(k):
    t0, t1 = ts_list[k], ts_list[k + 1]
    d0 = t0 - (t0 % 86400)
    return any(t0 < d0 + NARROW_TOD + dd <= t1 for dd in (0, 86400))


nar = [k for k in intervals if has_narrow(k)]
print(f"  narrow window (descriptive; ex post clock time {NARROW_TOD // 3600:02d}:{NARROW_TOD % 3600 // 60:02d}Z) intervals: "
      f"{[tfmt(ts_list[k]) + '->' + tfmt(ts_list[k + 1])[6:] for k in nar]}")
NARROW = set(nar)


def in_gap(k):
    t0, t1 = ts_list[k], ts_list[k + 1]
    for t in (t0, t1):
        d0 = t - (t % 86400)
        if t0 < d0 + GAP_END and t1 > d0 + GAP_START:
            return True
    return False


GAPK = {k for k in intervals if in_gap(k)}
print(f"  structural print-window intervals (overlap the daily-ladder gap): {len(GAPK)} of {len(intervals)}; "
      f"daily-ladder rungs listed at their frame k in those intervals: "
      f"{sum(1 for k in GAPK for m in fmk[k].values() if m['series'] in DAILY)} (0 means no daily ladder can be quoted in the window)")


# ------------------------------------------------------------------ simulation
def eligible_qty(plist, ts0, ts1, side_q, L, strict, only_step=None):
    tot = 0.0
    for ts, yp, n, side, listed in plist:
        if ts <= ts0 or ts > ts1:
            continue
        if only_step is not None and only_step not in listed:
            continue
        if side_q == "bid":
            ok = side == "no" and (yp < L - EPS if strict else yp <= L + EPS)
        else:
            ok = side == "yes" and (yp > L + EPS if strict else yp >= L - EPS)
        if ok:
            tot += PRINT_FRACTION * n
    return tot


def marks(nm, mid_id, side_q, L):
    """(M_mid, M_bid, M_settle, exit_px) in dollars per contract (before fees), None where unavailable."""
    pay = settled.get(mid_id)
    m_settle = None if pay is None else ((pay - L) if side_q == "bid" else (L - pay))
    if nm is None:
        if pay is None:
            return None, None, m_settle, None
        return m_settle, m_settle, m_settle, 0.0 * L        # settled: no exit fee (exit_px None would mean unmarked)
    yb, ya, nb, last = nm.get("yb"), nm.get("ya"), nm.get("nb"), nm.get("last")
    m_mid = None
    if yb is not None and ya is not None:
        mid1 = 0.5 * (yb + ya)
        m_mid = (mid1 - L) if side_q == "bid" else (L - mid1)
    if side_q == "bid":
        b = yb if (yb is not None and yb > 0) else (0.9 * last if last is not None else None)
        m_bid = None if b is None else b - L
        xp = b
    else:
        nbb = nb if (nb is not None and nb > 0) else (1.0 - ya if (ya is not None and ya < 1) else None)
        if nbb is None and last is not None:
            nbb = 0.9 * (1.0 - last)
        m_bid = None if nbb is None else nbb - (1.0 - L)
        xp = nbb
    return m_mid, m_bid, m_settle, xp


rung_frames = defaultdict(list)           # market id -> sorted frame indexes at which it is listed
for k in range(len(frames)):
    for mid_id in fmk[k]:
        rung_frames[mid_id].append(k)


def mark_end(mid_id, k, side_q, L):
    """Hold to the end of the window: settlement if known, else last two-sided mid at or after k+1 (M_mid) and the
    best-bid mark at the last listed frame at or after k+1 (M_bid)."""
    pay = settled.get(mid_id)
    if pay is not None:
        v = (pay - L) if side_q == "bid" else (L - pay)
        return v, v, "settled"
    later = [j for j in rung_frames[mid_id] if j >= k + 1]
    if not later:
        return None, None, "none"
    m_bid = marks(fmk[later[-1]][mid_id], mid_id, side_q, L)[1]
    two = [j for j in later if two_sided(fmk[j][mid_id])]
    m_mid = None
    if two:
        mid1 = mid_of(fmk[two[-1]][mid_id])
        m_mid = (mid1 - L) if side_q == "bid" else (L - mid1)
    return m_mid, m_bid, "last"


def simulate(offset, strict):
    recs, nq = [], defaultdict(int)
    for k in intervals:
        t0, t1 = ts_list[k], ts_list[k + 1]
        for mid_id, m in sorted(fmk[k].items()):
            s = m["series"]
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                continue
            tick = m["tick"]
            spread_ticks = (ya - yb) / tick
            if spread_ticks < (offset + 1) - 1e-6:
                continue
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            h = (m["close"] - t0) / 3600.0
            bk = bucket(h)
            fee = m.get("fee") or ["k", 1.0, 0]
            mult, mflag = fee[1], fee[2]
            nm = fmk[k + 1].get(mid_id)
            nm2 = fmk[k + 2].get(mid_id) if (k + 2 < len(frames) and ts_list[k + 2] - ts_list[k + 1] <= MAX_GAP) else None
            has2 = k + 2 < len(frames) and ts_list[k + 2] - ts_list[k + 1] <= MAX_GAP
            for side_q in ("bid", "ask"):
                L = round(yb + offset * tick, 6) if side_q == "bid" else round(ya - offset * tick, 6)
                nq[(s, bk)] += 1
                tot = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L, strict)
                q = math.floor(min(QTY, tot) + 1e-9)
                if q < 1:
                    continue
                tot_v = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L, strict, only_step=k + 1)
                q_v = math.floor(min(QTY, tot_v) + 1e-9)
                mf = maker_fee(L, q, mult, mflag) / q                      # dollars per contract
                m_mid, m_bid, m_set, xp = marks(nm, mid_id, side_q, L)
                xf = None if xp is None else taker_fee(xp, q, mult) / q    # exit leg taker fee, dollars per contract
                if has2:
                    a2, b2, s2, _ = marks(nm2, mid_id, side_q, L)
                else:
                    a2 = b2 = None
                ae, be, kind_e = mark_end(mid_id, k, side_q, L)
                sub = lambda v: None if v is None else v - mf
                static = (mid0 - L) if side_q == "bid" else (L - mid0)
                dt = datetime.fromtimestamp(t0, timezone.utc)
                recs.append(dict(series=s, bucket=bk, k=k, event=m["event"], mid=mid_id, side=side_q, L=L, q=q, q_visible=q_v,
                                 m_mid=sub(m_mid), m_bid=sub(m_bid), m_set=m_set, m_mid2=sub(a2), m_bid2=sub(b2),
                                 m_mid_e=sub(ae), m_bid_e=sub(be), kind_e=kind_e, static=static, mfee=mf, xfee=xf,
                                 date=dt.date().isoformat(), spread=spread_ticks, mid0=mid0, gap=(k in GAPK), narrow=(k in NARROW),
                                 touch=(m.get("ybs") if side_q == "bid" else m.get("yas"))))
    # cluster ids. C2 = (event, frame). C1 = (rung, frame-run): consecutive interval indexes with a fill on that rung.
    byr = defaultdict(set)
    for r in recs:
        byr[r["mid"]].add(r["k"])
    run_start = {}
    for mid_id, ks in byr.items():
        prev, start = None, None
        for kk in sorted(ks):
            if prev is None or kk != prev + 1:
                start = kk
            run_start[(mid_id, kk)] = start
            prev = kk
    for r in recs:
        r["c1"] = (r["mid"], run_start[(r["mid"], r["k"])])
        r["c2"] = (r["event"], r["k"])
    return recs, nq


# ------------------------------------------------------------------ statistics
def seed_of(*parts):
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0x7FFFFFFF


def boot(recs, key, ckey, seed):
    """Contract-weighted mean of recs[key] (marked only) with cluster-bootstrap percentile CIs (cents per contract)."""
    rr = [r for r in recs if r[key] is not None]
    if not rr:
        return None
    cl = {}
    for r in rr:
        c = cl.setdefault(r[ckey], [0.0, 0.0])
        c[0] += r["q"] * r[key]
        c[1] += r["q"]
    num = np.array([v[0] for v in cl.values()])
    den = np.array([v[1] for v in cl.values()])
    mean = num.sum() / den.sum()
    rng = np.random.default_rng(seed)
    C = len(num)
    ests, left = [], DRAWS
    while left > 0:
        b = min(2000, left)
        idx = rng.integers(0, C, size=(b, C))
        ests.append(num[idx].sum(1) / den[idx].sum(1))
        left -= b
    ests = np.concatenate(ests)
    cis = {lab: (100 * float(np.percentile(ests, lo)), 100 * float(np.percentile(ests, hi))) for lab, (lo, hi) in LEVELS.items()}
    return dict(mean=100 * mean, n=len(rr), n_ctr=int(sum(r["q"] for r in rr)), C=C, cis=cis)


def ci(b, lab):
    if b is None:
        return "        n/a        "
    lo, hi = b["cis"][lab]
    return f"[{lo:+7.2f},{hi:+7.2f}]"


def mean_c(rr, key):
    x = [r for r in rr if r[key] is not None]
    return float("nan") if not x else 100 * sum(r["q"] * r[key] for r in x) / sum(r["q"] for r in x)


def describe(rr):
    return (len(rr), int(sum(r["q"] for r in rr)), len({r["c1"] for r in rr}), len({r["c2"] for r in rr}),
            len({r["event"] for r in rr}), len({r["date"] for r in rr}))


def sett_txt(rr):
    st = [r for r in rr if r["m_set"] is not None]
    return (f"{len(st)}/{int(sum(r['q'] for r in st))}/{100 * sum(r['q'] * r['m_set'] for r in st) / sum(r['q'] for r in st):+.2f}") if st else "0"


HDR = (f"{'cell':<22}{'quotes':>7}{'fills':>6}{'ctrcts':>7}{'cl C1':>6}{'cl C2':>6}{'ev':>4}{'dt':>3}{'static':>7}{'mkfee':>6} | "
       f"{'M_mid c/ctr':>8} {'raw95 (C1)':<19}{'adj (C1)':<19}{'adj (C2)':<19}| {'M_bid':>7} {'raw95 (C1)':<19}{'adj (C1)':<19}{'adj (C2)':<19}| {'exfee':>6} {'unmk':>5} | settled n/ctr/mean")


def cell_line(label, rr, nqc, lab, vtag):
    """Print one cell line; return a record for the bar test. lab = family level label ('f18', 'f6')."""
    if not rr:
        print(f"{label:<22}{nqc:>7}{0:>6}   (no fills)")
        return dict(label=label, ok=False, C1=0, C2=0)
    nf, nc, c1, c2, nev, ndt = describe(rr)
    res = {}
    for key in ("m_mid", "m_bid"):
        for ck in ("c1", "c2"):
            res[(key, ck)] = boot(rr, key, ck, seed_of(vtag, label, key, ck))
    stat = mean_c(rr, "static")
    mkf = 100 * sum(r["q"] * r["mfee"] for r in rr) / sum(r["q"] for r in rr)
    xf = [r for r in rr if r["xfee"] is not None]
    xfm = 100 * sum(r["q"] * r["xfee"] for r in xf) / sum(r["q"] for r in xf) if xf else float("nan")
    unm = sum(1 for r in rr if r["m_mid"] is None)
    bm, bb = res[("m_mid", "c1")], res[("m_bid", "c1")]

    def fmtb(b):
        return f"{'n/a':>8} {'':<19}{'':<19}{'':<19}" if b is None else None
    mid_c1, mid_c2, bid_c1, bid_c2 = res[("m_mid", "c1")], res[("m_mid", "c2")], res[("m_bid", "c1")], res[("m_bid", "c2")]
    flag = "" if (c1 >= MIN_CLUSTERS and c2 >= MIN_CLUSTERS) else "  untestable(<5 cl)"
    left = (f"{mid_c1['mean']:>+8.2f} {ci(mid_c1, 'raw'):<19}{ci(mid_c1, lab):<19}{ci(mid_c2, lab):<19}") if mid_c1 else f"{'n/a':>8} {'':<57}"
    right = (f"{bid_c1['mean']:>+7.2f} {ci(bid_c1, 'raw'):<19}{ci(bid_c1, lab):<19}{ci(bid_c2, lab):<19}") if bid_c1 else f"{'n/a':>7} {'':<57}"
    print(f"{label:<22}{nqc:>7}{nf:>6}{nc:>7}{c1:>6}{c2:>6}{nev:>4}{ndt:>3}{stat:>+7.2f}{mkf:>6.2f} | {left}| {right}| {xfm:>6.2f} {unm:>5} | {sett_txt(rr)}{flag}")
    lowers = lambda b: None if b is None else b["cis"][lab][0]
    lo24 = lambda b: None if b is None else b["cis"]["f24"][0]
    rawlo = lambda b: None if b is None else b["cis"]["raw"][0]
    ok = c1 >= MIN_CLUSTERS and c2 >= MIN_CLUSTERS
    mid_pass = ok and all(lowers(b) is not None and lowers(b) > 0 for b in (mid_c1, mid_c2))
    bid_pass = mid_pass and all(lowers(b) is not None and lowers(b) > 0 for b in (bid_c1, bid_c2))
    return dict(label=label, ok=ok, C1=c1, C2=c2, mid_pass=mid_pass, bid_pass=bid_pass,
                strict24=ok and all(lo24(b) is not None and lo24(b) > 0 for b in (mid_c1, mid_c2)),
                raw_mid=(rawlo(mid_c1) is not None and rawlo(mid_c1) > 0),
                literal=(lowers(mid_c1) is not None and lowers(mid_c1) > 0),
                raw_bid=(rawlo(bid_c1) is not None and rawlo(bid_c1) > 0))


def verdict_block(rows, fam):
    print(f"  cells with fills: {sum(1 for r in rows if r['C1'] > 0)} of {len(rows)}; testable (>= {MIN_CLUSTERS} clusters under C1 and C2): {sum(1 for r in rows if r['ok'])}")
    print(f"  raw-95% lower bound on M_mid (C1) > 0, any cluster count: {[r['label'] for r in rows if r.get('raw_mid')]}")
    print(f"  raw-95% lower bound on M_bid (C1) > 0, any cluster count: {[r['label'] for r in rows if r.get('raw_bid')]}")
    print(f"  LITERAL earlier-note bar (adjusted lower bound on M_mid > 0 under C1 only, any cluster count): {[(r['label'], r['C1']) for r in rows if r.get('literal')]}")
    print(f"  PRE-REGISTERED bar (adjusted {fam} lower bound on M_mid > 0 under C1 and C2, >= {MIN_CLUSTERS} clusters in each): {[r['label'] for r in rows if r.get('mid_pass')]}")
    print(f"  BANKABLE (also adjusted lower bound on M_bid > 0 under C1 and C2): {[r['label'] for r in rows if r.get('bid_pass')]}")
    print(f"  strict 24-cell level (0.05/24) on M_mid under C1 and C2, >= {MIN_CLUSTERS} clusters: {[r['label'] for r in rows if r.get('strict24')]}")


def pooled_row(label, rr, vtag, with_xfee=True):
    if not rr:
        print(f"  {label:<26}{0:>6}   (no fills)")
        return
    nf, nc, c1, c2, nev, ndt = describe(rr)
    b1, b2 = boot(rr, "m_mid", "c1", seed_of(vtag, label, "m_mid", "c1")), boot(rr, "m_mid", "c2", seed_of(vtag, label, "m_mid", "c2"))
    d1, d2 = boot(rr, "m_bid", "c1", seed_of(vtag, label, "m_bid", "c1")), boot(rr, "m_bid", "c2", seed_of(vtag, label, "m_bid", "c2"))
    xf = [r for r in rr if r["xfee"] is not None]
    xfm = 100 * sum(r["q"] * r["xfee"] for r in xf) / sum(r["q"] for r in xf) if xf else float("nan")
    st = mean_c(rr, "static")
    f = lambda b: "   n/a" if b is None else f"{b['mean']:+7.2f} {ci(b, 'raw')}"
    print(f"  {label:<26}{nf:>5}{nc:>7}{c1:>5}{c2:>5}{nev:>4}{ndt:>3}{st:>+7.2f} | M_mid C1 {f(b1)} | C2 {f(b2)} | M_bid C1 {f(d1)} | C2 {f(d2)} | exfee {xfm:5.2f} | settled {sett_txt(rr)}")


survivors = {}
results_A = None
for vi, (vname, (off, strict)) in enumerate(VARIANTS.items()):
    vtag = vname[0]
    recs, nq = simulate(off, strict)
    print("\n" + "=" * 170)
    print(f"VARIANT {vname}: quote-sides posted {sum(nq.values())}; fills {len(recs)}; contracts {int(sum(r['q'] for r in recs))}")
    lost = [r for r in recs if r["q_visible"] < 1]
    print(f"  diagnostic: fills whose prints were all listed only in the step BEFORE their window end (engine/replay.py would drop them): {len(lost)} of {len(recs)} fills, "
          f"{int(sum(r['q'] for r in lost))} of {int(sum(r['q'] for r in recs))} contracts; contracts if only replay-visible prints counted: {int(sum(r['q_visible'] for r in recs))}")
    n2 = sum(1 for r in recs if abs(r["spread"] - 2) < 1e-6)
    print(f"  filled quotes at spread exactly 2 ticks (bid and ask are the same price; one maker could not rest both): {n2} of {len(recs)} fills; "
          f"fills where both sides are postable at once (spread >= 3 ticks): {len(recs) - n2}")
    print(f"  marks: H1 unmarked fills {sum(1 for r in recs if r['m_mid'] is None)} ({int(sum(r['q'] for r in recs if r['m_mid'] is None))} ctrcts); "
          f"M_bid unmarked {sum(1 for r in recs if r['m_bid'] is None)}; H2 marked {sum(1 for r in recs if r['m_mid2'] is not None)}; "
          f"HE mid marked {sum(1 for r in recs if r['m_mid_e'] is not None)} (settlement {sum(1 for r in recs if r['kind_e'] == 'settled')}, last observed {sum(1 for r in recs if r['kind_e'] == 'last')})")
    print("-" * 170)
    print("F1: series x hours-to-close (verdict family, H1 next frame; M_mid and M_bid net of maker fee; cents per contract; exfee = taker fee on the exit leg at the bid mark, NOT deducted)")
    print(HDR)
    rows = []
    for si, s in enumerate(SERIES):
        for bi, bk in enumerate(BUCKETS):
            cell = [r for r in recs if r["series"] == s and r["bucket"] == bk]
            rows.append(cell_line(f"{s} {bk}", cell, nq.get((s, bk), 0), "f18", vtag))
    print("-" * 170)
    verdict_block(rows, "18-cell")
    if vname.startswith("A"):
        survivors["F1"] = [r["label"] for r in rows if r.get("mid_pass")]
        survivors["F1literal"] = [(r["label"], r["C1"]) for r in rows if r.get("literal")]
        survivors["F1bank"] = [r["label"] for r in rows if r.get("bid_pass")]
        results_A = recs
    # F2
    print("\nF2: print window x hours-to-close, pooled over the six series (structural window = interval overlaps the daily-ladder close-to-open gap; verdict family of 6)")
    print(HDR)
    rows2 = []
    nqw = defaultdict(int)
    # quote-sides by window x bucket need recount: derive from the quote universe directly
    for k in intervals:
        for mid_id, m in fmk[k].items():
            if m.get("status") not in (None, "active") or m.get("stale") or not m.get("close") or m["close"] <= ts_list[k] or not two_sided(m):
                continue
            if (m["ya"] - m["yb"]) / m["tick"] < (off + 1) - 1e-6 or not (0.05 - 1e-9 <= mid_of(m) <= 0.95 + 1e-9):
                continue
            nqw[("print" if k in GAPK else "non-print", bucket((m["close"] - ts_list[k]) / 3600.0))] += 2
    for wname, wflag in (("print", True), ("non-print", False)):
        for bk in BUCKETS:
            cell = [r for r in recs if r["gap"] == wflag and r["bucket"] == bk]
            rows2.append(cell_line(f"{wname} {bk}", cell, nqw.get((wname, bk), 0), "f6", vtag))
    print("-" * 170)
    verdict_block(rows2, "6-cell")
    if vname.startswith("A"):
        survivors["F2"] = [r["label"] for r in rows2 if r.get("mid_pass")]
        survivors["F2literal"] = [(r["label"], r["C1"]) for r in rows2 if r.get("literal")]
        survivors["F2bank"] = [r["label"] for r in rows2 if r.get("bid_pass")]

    # pooled descriptive rows
    print("\ndescriptive pooled rows (raw 95% CIs only, under C1 and C2; not part of the verdict families)")
    print(f"  {'row':<26}{'fills':>5}{'ctrcts':>7}{'cl1':>5}{'cl2':>5}{'ev':>4}{'dt':>3}{'static':>7} | cents per contract, [raw 95% CI]")
    prow = [(s, [r for r in recs if r["series"] == s]) for s in SERIES] + \
           [(bk, [r for r in recs if r["bucket"] == bk]) for bk in BUCKETS] + \
           [("print window", [r for r in recs if r["gap"]]), ("non-print window", [r for r in recs if not r["gap"]]),
            ("narrow 05:30Z (cond. not met)", [r for r in recs if r["narrow"]]),
            ("spread >= 3 ticks", [r for r in recs if r["spread"] >= 3 - 1e-6]), ("spread == 2 ticks", [r for r in recs if abs(r["spread"] - 2) < 1e-6]),
            ("mid in [0.10, 0.90]", [r for r in recs if 0.10 - 1e-9 <= r["mid0"] <= 0.90 + 1e-9]),
            ("bid-side quotes", [r for r in recs if r["side"] == "bid"]), ("ask-side quotes", [r for r in recs if r["side"] == "ask"])
            ] + [("UTC date " + d, [r for r in recs if r["date"] == d]) for d in sorted({r["date"] for r in recs})] + [("ALL", recs)]
    for lab, rr in prow:
        pooled_row(lab, rr, vtag)
    if recs:
        print(f"  ALL, dollars (10-lot fills, sum of q x M): mid mark ${sum(r['q'] * r['m_mid'] for r in recs if r['m_mid'] is not None):+.2f}, bid mark ${sum(r['q'] * r['m_bid'] for r in recs if r['m_bid'] is not None):+.2f}, "
              f"exit taker fee ${sum(r['q'] * r['xfee'] for r in recs if r['xfee'] is not None):.2f}, maker fee ${sum(r['q'] * r['mfee'] for r in recs):.2f}, contracts {int(sum(r['q'] for r in recs))}")

    if vname.startswith("A"):
        # horizons H2 and HE, descriptive
        for hname, km, kb in (("H2 (+2 frames)", "m_mid2", "m_bid2"), ("HE (hold to end of window)", "m_mid_e", "m_bid_e")):
            print(f"\n{hname}, series x hours (descriptive; raw 95% CI, C1 clusters; M net of maker fee)")
            print(f"  {'cell':<22}{'fills':>6}{'marked':>7}{'ctrcts':>7}{'cl C1':>6} | {'M_mid':>7} {'raw95 (C1)':<19}| {'M_bid':>7} {'raw95 (C1)':<19}")
            for s in SERIES:
                for bk in BUCKETS:
                    cell = [r for r in recs if r["series"] == s and r["bucket"] == bk]
                    if not cell:
                        continue
                    b1 = boot(cell, km, "c1", seed_of(vtag, hname, s, bk, km))
                    b2 = boot(cell, kb, "c1", seed_of(vtag, hname, s, bk, kb))
                    nmk = sum(1 for r in cell if r[km] is not None)
                    f = lambda b: f"{'n/a':>7} {'':<19}" if b is None else f"{b['mean']:>+7.2f} {ci(b, 'raw'):<19}"
                    print(f"  {s + ' ' + bk:<22}{len(cell):>6}{nmk:>7}{(b1['n_ctr'] if b1 else 0):>7}{(b1['C'] if b1 else 0):>6} | {f(b1)}| {f(b2)}")
            allr = [r for r in recs]
            b1, b2 = boot(allr, km, "c1", seed_of(vtag, hname, "ALL", km)), boot(allr, kb, "c1", seed_of(vtag, hname, "ALL", kb))
            print(f"  {'ALL':<22}{len(allr):>6}{sum(1 for r in allr if r[km] is not None):>7}{b1['n_ctr'] if b1 else 0:>7}{b1['C'] if b1 else 0:>6} | "
                  f"{b1['mean']:>+7.2f} {ci(b1, 'raw'):<19}| {b2['mean']:>+7.2f} {ci(b2, 'raw'):<19}" if b1 and b2 else "  ALL n/a")

    if vname.startswith("A") and recs:
        # capacity: touch sizes of the displayed level we jumped ahead of, filled contracts per fill
        print("\ncapacity context (variant A fills): displayed size at the touch we jumped (ybs for bids, yas for asks), contracts filled per fill, fills per UTC date")
        tz = [r["touch"] for r in recs if r["touch"] is not None]
        print(f"  touch size at posting: median {np.median(tz):.0f}, mean {np.mean(tz):.0f}, p10 {np.percentile(tz, 10):.0f}, p90 {np.percentile(tz, 90):.0f} (n {len(tz)}); "
              f"contracts per fill: median {np.median([r['q'] for r in recs]):.0f}, mean {np.mean([r['q'] for r in recs]):.1f} (cap {QTY}); "
              f"fills per UTC date: {dict(sorted(defaultdict(int, {d: sum(1 for r in recs if r['date'] == d) for d in sorted({r['date'] for r in recs})}).items()))}")
        for s in SERIES:
            tz = [r["touch"] for r in recs if r["series"] == s and r["touch"] is not None]
            if tz:
                print(f"  {s:<12} touch median {np.median(tz):>7.0f} mean {np.mean(tz):>8.0f}  fills {len(tz):>4}  distinct rungs filled {len({r['mid'] for r in recs if r['series'] == s}):>3}")

print("\n" + "=" * 170)
print("VERDICT INPUT (variant A, H1). F1 pre-registered bar passes:", survivors.get("F1") or "NO CELL SURVIVES",
      "| F1 literal earlier-note bar passes (C1 only, any cluster count):", survivors.get("F1literal") or "none",
      "| F1 bankable:", survivors.get("F1bank") or "none")
print("                        F2 pre-registered bar passes:", survivors.get("F2") or "NO CELL SURVIVES",
      "| F2 literal passes:", survivors.get("F2literal") or "none", "| F2 bankable:", survivors.get("F2bank") or "none")
print("Levels used (percentiles):", {k: tuple(round(x, 4) for x in v) for k, v in LEVELS.items()},
      f"; bootstrap draws {DRAWS}; hypothetical size {QTY}; print fraction {PRINT_FRACTION}; min clusters {MIN_CLUSTERS}")
