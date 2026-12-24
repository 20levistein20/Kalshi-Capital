"""OVERREACT-844 - the weekly Thursday 08:00-10:00Z perp-book halt: frozen wide quotes with open=1 and a LIVE ref.

Pre-declared questions (written before the first run; answers are whatever the output says):
  Q1  Is the halt a frozen BOOK with a live INDEX (ref), on every perp, with open still 1 in the snapshots?
  Q2  How big is the phantom (frozen mid minus live ref) in bps, per perp, and how large is it in ladder
      probability for the perps that have a ladder (slope of the live ladder x phantom, model-free)?
  Q3  Can a paper TAKER harvest the stale book (enter at the frozen quote, exit at the first reopened
      quote, 12 bp each way)?  Claim to falsify: yes, on at least one perp.
  Q4  Do the ladders keep tracking ref (index) during the halt, or do they freeze with the perp book?
      Metric: centre - ref/cs, sd of its 30-min change inside the halt vs the same clock frames on 12-21..12-23
      (controls); and sd of centre - mid/cs change inside the halt.  Claim to falsify: the ladders freeze
      (lag ref) in the halt, so a ref-based ladder trade is stale-quote arithmetic.
  Q5  SPREADMR-212 decomposition for platinum/palladium today: m = ln(Pt/Pd) 08:00Z -> 11:00Z in last-trade
      prices (what candles hold) vs in ref (the index).
Read-only: data/meta/perp_tape.json, data/snaps/*, data/cache/perp_candles.json.  python3 -I, stdlib.
"""
import json, gzip, glob, math, datetime, statistics as st, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = lambda p: os.path.join(ROOT, p)
UTC = datetime.timezone.utc
FEE_BP = 12.0


def hhmm(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%M:%S")


tape = json.load(open(D("data/meta/perp_tape.json")))
tape.pop("_spread", None)
HALT0 = datetime.datetime(2026, 12, 24, 8, 0, tzinfo=UTC).timestamp()
HALT1 = datetime.datetime(2026, 12, 24, 10, 0, tzinfo=UTC).timestamp()

print("=" * 100)
print("Q1/Q2  tape rows (2-min) inside the halt window 12-24 08:01Z-09:59Z; row = [ts, bid, ask, last, ref]")
print("perp                 rows  frozen(bid,ask)  ref_changes  spread_bp(frozen)  spread_bp(open median 12-23 12-24 outside halt)"
      "  mid-ref@end(bp)  ref_range_bp")
phantom = {}
reopen = {}
for k, v in sorted(tape.items()):
    rows = [r for r in v if HALT0 < r[0] < HALT1]
    outside = [r for r in v if not (HALT0 - 600 < r[0] < HALT1 + 600) and r[1] and r[2] and r[4]]
    # open-hours spread from rows where bid/ask changed between consecutive rows (live book proxy)
    live = [r for r, p in zip(v[1:], v[:-1]) if (r[1], r[2]) != (p[1], p[2]) and not (HALT0 - 600 < r[0] < HALT1 + 600)]
    sp_live = st.median([(r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 for r in live]) if live else float("nan")
    frozen = {(r[1], r[2]) for r in rows}
    refs = [r[4] for r in rows]
    nchg = sum(1 for a, b in zip(refs, refs[1:]) if a != b)
    b, a = rows[0][1], rows[0][2]
    mid = (b + a) / 2
    sp = (a - b) / mid * 1e4
    ref_end = rows[-1][4]
    ph_end = (mid - ref_end) / ref_end * 1e4
    rng = (max(refs) - min(refs)) / st.mean(refs) * 1e4
    # worst phantom over the window (frozen mid vs live ref)
    ph_max = max(abs((mid - r[4]) / r[4] * 1e4) for r in rows)
    phantom[k] = (mid, ph_end, ph_max, sp)
    print(f"{k:20s} {len(rows):4d}  {len(frozen)} book(s)      {nchg:4d}        {sp:9.1f}        {sp_live:9.1f}"
          f"           {ph_end:8.1f}       {rng:7.1f}   max|mid-ref| {ph_max:6.1f}")
    # first reopened row after halt
    after = [r for r in v if r[0] >= HALT1 and (r[1], r[2]) != (b, a)]
    reopen[k] = after[0] if after else None

print()
print("Snapshot flags (data/snaps, 30-min frames): perp 'open' during 08:05-09:36Z 12-24 vs controls")
snaps = sorted(glob.glob(D("data/snaps/2026-12-2*/*.json.gz")))
frames = {}
for f in snaps:
    d = json.load(gzip.open(f))
    frames[d["ts"]] = d
tsl = sorted(frames)


def frame_near(day, hh, mm, tol=900):
    t0 = datetime.datetime(2026, 12, day, hh, mm, tzinfo=UTC).timestamp()
    best = min(tsl, key=lambda t: abs(t - t0))
    return best if abs(best - t0) <= tol else None


clock = [(8, 5), (8, 36), (9, 6), (9, 36), (10, 7), (10, 37)]
for day in (24, 23, 22, 21):
    row = []
    for hh, mm in clock:
        t = frame_near(day, hh, mm)
        if t is None:
            row.append("   --   ")
            continue
        P = frames[t]["perps"]
        op = sum(1 for q in P.values() if q.get("open"))
        # relative spread of the median perp
        sps = [(q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 1e4 for q in P.values() if q.get("bid") and q.get("ask")]
        row.append(f"{op:2d}/{len(P)} sp{st.median(sps):6.1f}")
    print(f"  12-{day} (" + ("Thu HALT" if day == 24 else "control ") + ")  " + "  ".join(row))

print()
print("=" * 100)
print("Q3  taker harvest of the stale book: enter at the frozen quote, exit at the first reopened quote; net of 2 x 12 bp")
print("perp                 best long net bp   best short net bp   (ref vs frozen at the best tick)")
for k, v in sorted(tape.items()):
    rows = [r for r in v if HALT0 < r[0] < HALT1]
    r1 = reopen[k]
    if not r1:
        print(k, "no reopened row yet")
        continue
    bid1, ask1 = r1[1], r1[2]
    longs = [((bid1 - r[2]) / r[2] * 1e4 - 2 * FEE_BP, r) for r in rows]
    shorts = [((r[1] - ask1) / r[1] * 1e4 - 2 * FEE_BP, r) for r in rows]
    bl = max(longs, key=lambda x: x[0])
    bs = max(shorts, key=lambda x: x[0])
    print(f"{k:20s} {bl[0]:10.1f}         {bs[0]:10.1f}      first reopened row {hhmm(r1[0])} bid/ask {bid1}/{ask1}")

print()
print("Q3b ex-ante version: short at the frozen bid only when bid - ref >= 24 bp, long at the frozen ask only when ref - ask >= 24 bp;")
print("    exit at the first reopened quote; net of 24 bp.  (trigger rows / mean net bp)")
for k, v in sorted(tape.items()):
    rows = [r for r in v if HALT0 < r[0] < HALT1]
    r1 = reopen[k]
    sh = [(r[1] - r1[2]) / r[1] * 1e4 - 2 * FEE_BP for r in rows if (r[1] - r[4]) / r[4] * 1e4 >= 24]
    lg = [(r1[1] - r[2]) / r[2] * 1e4 - 2 * FEE_BP for r in rows if (r[4] - r[2]) / r[4] * 1e4 >= 24]
    f = lambda x: f"{len(x):3d} rows / {sum(x)/len(x):8.1f}" if x else "  0 rows"
    print(f"{k:20s} short {f(sh):24s} long {f(lg)}")

print()
print("=" * 100)
print("Q2b  ladder probability error a perp-MID reader would carry in the halt (model-free: ladder ATM slope x phantom)")

SER = {"KXGOLDD": "KXGOLDPERP", "KXGOLDW": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXSILVERW": "KXSILVERPERP",
       "KXCOPPERD": "KXCOPPERPERP", "KXCOPPERW": "KXCOPPERPERP", "KXBRENTD": "KXBRENTFUTURE", "KXBRENTW": "KXBRENTFUTURE",
       "KXWTI": "KXWTIFUTURE", "KXNATGASD": "KXHHGASFUTURE", "KXNATGASW": "KXHHGASFUTURE"}


def strike_of(mid_id):
    s = mid_id.rsplit("-T", 1)
    try:
        return float(s[1].replace("P", "."))
    except Exception:
        return None


UNDS = {"GOLD": ("KXGOLDPERP", ("KXGOLDD", "KXGOLDW")), "SILVER": ("KXSILVERPERP", ("KXSILVERD", "KXSILVERW")),
        "COPPER": ("KXCOPPERPERP", ("KXCOPPERD", "KXCOPPERW")), "BRENT": ("KXBRENTFUTURE", ("KXBRENTD", "KXBRENTW")),
        "WTI": ("KXWTIFUTURE", ("KXWTI",)), "NATGAS": ("KXHHGASFUTURE", ("KXNATGASD", "KXNATGASW"))}


def centre_slope(frame, sers, min_close_h=1.0, fixed_event=None):
    """Earliest-closing event (>= min_close_h ahead) among `sers` with >= 4 usable rungs: (event, centre, slope, n).
    Usable rung: both sides quoted, spread <= 8c, mid in (0.04, 0.96). Centre = strike where mid crosses 0.5 (linear)."""
    ev = {}
    close = {}
    for m in frame["markets"]:
        if m["series"] not in sers:
            continue
        if m.get("yb") is None or m.get("ya") is None or m["ya"] - m["yb"] > 0.08:
            continue
        if m["close"] - frame["ts"] < min_close_h * 3600:
            continue
        k = strike_of(m["id"])
        if k is None:
            continue
        mid = (m["yb"] + m["ya"]) / 2
        if 0.04 < mid < 0.96:
            ev.setdefault(m["event"], []).append((k, mid))
            close[m["event"]] = m["close"]
    cands = []
    for e, pts in ev.items():
        pts.sort()
        if len(pts) < 4 or (fixed_event and e != fixed_event):
            continue
        for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
            if p0 >= 0.5 >= p1 and p0 != p1:
                c = k0 + (0.5 - p0) / (p1 - p0) * (k1 - k0)
                sl = (p1 - p0) / (k1 - k0)
                cands.append((close[e], e, c, sl, len(pts)))
                break
    if not cands:
        return None
    cands.sort()
    _, e, c, sl, n = cands[0]
    return e, c, sl, n


t_halt = frame_near(24, 9, 6)
print(f"frame {hhmm(t_halt)} (mid-halt)")
print("underlying perp           event                          n  centre   ref/cs   mid/cs  phantom(mid-ref)  slope(prob/unit)  prob error (c)")
for u, (perp, sers) in UNDS.items():
    fr = frames[t_halt]
    cs = centre_slope(fr, sers)
    q = fr["perps"].get("P:" + perp)
    if not cs or not q:
        print(f"{u:10s} {perp:14s} (no usable ladder in this frame)")
        continue
    e, c, sl, n = cs
    cscale = q.get("cs") or 1.0
    S_ref = q["ref"] / cscale
    S_mid = (q["bid"] + q["ask"]) / 2 / cscale
    ph = S_mid - S_ref
    print(f"{u:10s} {perp:14s} {e[2:]:30s} {n:2d} {c:8.3f} {S_ref:8.3f} {S_mid:8.3f}  {ph:+10.3f}      {sl:+9.4f}      {abs(sl * ph) * 100:6.1f}")

print()
print("=" * 100)
print("Q4  ladder health in the halt (all commodity daily/weekly ladders tied to a perp: GOLD/SILVER/COPPER D+W, BRENT D+W, WTI, NATGAS D+W)")
print("    rungs with >= 1h to close; 'two-sided' = bid and ask both present; usable = two-sided, spread <= 8c, mid in (0.04, 0.96)")
LSER = tuple(x for _, (_, ss) in UNDS.items() for x in ss)


def health(t):
    d = frames[t]
    allr = [m for m in d["markets"] if m["series"] in LSER and m["close"] - t > 3600]
    two = [m for m in allr if m.get("yb") is not None and m.get("ya") is not None]
    sp = [m["ya"] - m["yb"] for m in two]
    use = [m for m in two if m["ya"] - m["yb"] <= 0.08 and 0.04 < (m["yb"] + m["ya"]) / 2 < 0.96]
    return len(allr), len(two), (st.median(sp) * 100 if sp else float("nan")), \
        (sum(1 for x in sp if x <= 0.04) / len(sp) if sp else float("nan")), len(use)


def vol_between(t0, t1):
    a = {m["id"]: (m.get("vol") or 0.0) for m in frames[t0]["markets"] if m["series"] in LSER}
    b = {m["id"]: (m.get("vol") or 0.0) for m in frames[t1]["markets"] if m["series"] in LSER}
    ks = [k for k in b if k in a]
    return sum(max(0.0, b[k] - a[k]) for k in ks), sum(1 for k in ks if b[k] - a[k] > 0), len(ks)


seq = [(7, 34), (8, 5), (8, 36), (9, 6), (9, 36), (10, 7), (10, 37)]
print("day    frame  rungs two-sided med_spread(c) share<=4c usable | vol traded since previous frame (contracts) / rungs that traded / rungs compared")
hv = {}
for day in (24, 23, 22, 21):
    prev = None
    for hh, mm in seq:
        t = frame_near(day, hh, mm)
        if t is None:
            continue
        h = health(t)
        v = vol_between(prev, t) if prev else (float("nan"), 0, 0)
        tag = "HALT" if (day == 24 and (8, 5) <= (hh, mm) <= (9, 36)) else "    "
        print(f"12-{day} {hh:02d}:{mm:02d} {tag} {h[0]:4d} {h[1]:5d}   {h[2]:8.1f}   {h[3]:6.2f}  {h[4]:4d} | {v[0]:8.0f} / {v[1]:3d} / {v[2]:3d}")
        hv[(day, hh, mm)] = (h, v)
        prev = t
halt_vol = [hv[(24, h, m)][1][0] for h, m in ((8, 36), (9, 6), (9, 36))]
ctrl_vol = [hv[(d, h, m)][1][0] for d in (23, 22, 21) for h, m in ((8, 36), (9, 6), (9, 36))]
print(f"traded volume per 30-min interval: halt (3 intervals) {halt_vol}; controls (9 intervals) min {min(ctrl_vol):.0f}, median {st.median(ctrl_vol):.0f}, max {max(ctrl_vol):.0f}")

print()
print("Q6  first frames after the 10:00Z reopen: ladder centre minus ref/cs (bp of ref), earliest-closing event, 12-24 vs 12-23 same clock")
print("underlying   12-24 10:07  10:37  11:08  11:39  | 12-23 10:07  10:37  11:08  11:39")
for u, (perp, sers) in UNDS.items():
    row = []
    for day in (24, 23):
        for hh, mm in ((10, 7), (10, 37), (11, 8), (11, 39)):
            t = frame_near(day, hh, mm)
            fr = frames.get(t) if t else None
            cs_ = centre_slope(fr, sers) if fr else None
            q = fr["perps"].get("P:" + perp) if fr else None
            if not cs_ or not q:
                row.append("   --  ")
                continue
            S = q["ref"] / (q.get("cs") or 1.0)
            row.append(f"{(cs_[1] - S) / S * 1e4:7.1f}")
    print(f"{u:10s}  " + " ".join(row[:4]) + "  |  " + " ".join(row[4:]))

print()
print("Q7  phantom of the PAIR series a mid-based spread/ratio bot reads in the halt: ln(midA/midB) - ln(refA/refB), bp, vs the same quantity")
print("    on the live book (all other tape rows, 12-23 11:47Z .. 12-24 11:47Z excluding the halt and the 22:00-23:00Z energy break)")
PAIRS = [("KXBRENTFUTURE", "KXWTIFUTURE"), ("KXRBOBFUTURE", "KXWTIFUTURE"), ("KXDIESELFUTURE", "KXWTIFUTURE"),
         ("KXGOLDPERP", "KXSILVERPERP"), ("KXCOPPERPERP", "KXGOLDPERP"), ("KXPLATINUMPERP", "KXPALLADIUMPERP"),
         ("KXCOPPERPERP", "KXALUMINUMPERP")]
tmap = {k: {int(r[0] // 60): r for r in v} for k, v in tape.items()}
EB0 = datetime.datetime(2026, 12, 23, 21, 55, tzinfo=UTC).timestamp()
EB1 = datetime.datetime(2026, 12, 24, 0, 5, tzinfo=UTC).timestamp()
print("pair                                 live sd(bp)  halt mean  halt max|.|   halt max|.|/live sd")
for A, B in PAIRS:
    live, hlt = [], []
    for m_, ra in tmap[A].items():
        rb = tmap[B].get(m_)
        if not rb:
            continue
        ph = (math.log((ra[1] + ra[2]) / 2 / ((rb[1] + rb[2]) / 2)) - math.log(ra[4] / rb[4])) * 1e4
        t = ra[0]
        if HALT0 < t < HALT1:
            hlt.append(ph)
        elif not (EB0 < t < EB1):
            live.append(ph)
    sd = st.pstdev(live)
    print(f"{A[2:12]:10s}/{B[2:12]:10s}   {sd:10.1f}  {st.mean(hlt):9.1f}  {max(abs(x) for x in hlt):9.1f}    {max(abs(x) for x in hlt) / sd:8.1f}   (rows live {len(live)}, halt {len(hlt)})")

print()
print("=" * 100)
print("Q5  platinum/palladium m = ln(Pt/Pd) from the 08:00Z to the 11:00Z tape row, last-trade vs ref vs frozen mid")


def row_at(k, hh, mm):
    t0 = datetime.datetime(2026, 12, 24, hh, mm, tzinfo=UTC).timestamp()
    return min(tape[k], key=lambda r: abs(r[0] - t0))


for label, idx in (("last", 3), ("ref", 4)):
    a0 = row_at("KXPLATINUMPERP", 8, 0); b0 = row_at("KXPALLADIUMPERP", 8, 0)
    a1 = row_at("KXPLATINUMPERP", 11, 0); b1 = row_at("KXPALLADIUMPERP", 11, 0)
    m = (math.log(a1[idx] / b1[idx]) - math.log(a0[idx] / b0[idx])) * 1e4
    print(f"  m({label}) = {m:+7.1f} bp   (08:00 row {hhmm(a0[0])}, 11:00 row {hhmm(a1[0])})")
a0 = row_at("KXPLATINUMPERP", 8, 0); b0 = row_at("KXPALLADIUMPERP", 8, 0)
a1 = row_at("KXPLATINUMPERP", 11, 0); b1 = row_at("KXPALLADIUMPERP", 11, 0)
mm0 = math.log(((a0[1] + a0[2]) / 2) / ((b0[1] + b0[2]) / 2))
mm1 = math.log(((a1[1] + a1[2]) / 2) / ((b1[1] + b1[2]) / 2))
print(f"  m(mid) = {(mm1 - mm0) * 1e4:+7.1f} bp   (tape bid/ask mid)")
print(f"  platinum last 08:00 {a0[3]} -> 11:00 {a1[3]};  palladium last {b0[3]} -> {b1[3]}")
print(f"  platinum ref  08:00 {a0[4]} -> 11:00 {a1[4]};  palladium ref  {b0[4]} -> {b1[4]}")

print()
print("Hourly candles: Thursday hole check (file ts labels; a halt Thursday lacks the 09:00 and/or 10:00 label; 12-24 is after the file's end)")
c = json.load(open(D("data/cache/perp_candles.json")))["candles"]
for k in ("KXWTIFUTURE", "KXGOLDPERP", "KXCOPPERPERP", "KXPLATINUMPERP"):
    have = {int(r[0]) for r in c[k]}
    out = []
    for day in ("2026-11-26", "2026-12-03", "2026-12-10", "2026-12-17"):
        d0 = datetime.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp()
        miss = [h for h in (8, 9, 10, 11) if int(d0 + h * 3600) not in have]
        out.append(f"{day[5:]}:{miss}")
    print(f"  {k:16s} missing ts-hours  " + "  ".join(out))

print()
print("=" * 100)
print("Q8  riskless strike-monotonicity locks in the halt frames (K1 < K2, same event, 'above' ladders: buy YES(K1) at ask + buy NO(K2) at 1-bid costs ask1+1-bid2 < 1 iff bid2 > ask1)")
print("    paper taker fee = ceil_cent(0.07*C*P*(1-P)) per leg; counts are frame x pair (C = 10, fee on each leg)")


def kfee(C, P):
    return math.ceil(round(0.07 * C * P * (1 - P) * 100, 9)) / 100.0


for day in (24, 23, 22, 21):
    for hh, mm in seq[1:]:
        t = frame_near(day, hh, mm)
        if t is None:
            continue
        evs = {}
        for m in frames[t]["markets"]:
            if m["series"] in LSER and m["series"] != "KXWTIW" and m["close"] - t > 3600:
                k = strike_of(m["id"])
                if k is not None and m.get("yb") is not None or (k is not None and m.get("ya") is not None):
                    evs.setdefault(m["event"], []).append((k, m))
        n = 0
        best = None
        for e, rs in evs.items():
            rs.sort(key=lambda x: x[0])
            for i, (k1, m1) in enumerate(rs):
                for k2, m2 in rs[i + 1:]:
                    if m1.get("ya") is None or m2.get("yb") is None:
                        continue
                    gross = m2["yb"] - m1["ya"]
                    if gross > 0:
                        C = 10
                        net = gross - (kfee(C, m1["ya"]) + kfee(C, 1 - m2["yb"])) / C
                        n += 1
                        if best is None or net > best[0]:
                            best = (net, e[2:], k1, k2, m1["ya"], m2["yb"], gross)
        tag = "HALT" if (day == 24 and (8, 5) <= (hh, mm) <= (9, 36)) else "    "
        print(f"12-{day} {hh:02d}:{mm:02d} {tag} locks (gross>0): {n:3d}  best net per contract at C=10: " + (f"{best[0]*100:6.2f}c  {best[1]} K {best[2]}/{best[3]} ask1 {best[4]} bid2 {best[5]} gross {best[6]*100:.0f}c" if best else "-"))
