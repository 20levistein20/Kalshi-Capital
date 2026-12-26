#!/usr/bin/env python3
"""P8 (flow and market making): what the RECORDED books and tape show in the last hours before the 5 PM ET close of
the daily commodity ladders, for a post-only buy-NO (= sell-YES) maker on the 10-25c rungs.

Reads (never writes) data/ through engine.panel (quote frames, outcomes) and data/episodes (recorder books and prints).
Deterministic; no network; stdout only.   Run: python3 -I research/notes/p8-lasthour-recorded-books-2026-12-26.py

Conventions
  ttc = (market close - frame ts) in hours. A frame is used for horizon h when its ts is the nearest one to close-h
  and within +-15 min of it. Rung = one market id. Qualifying rung-frame: yes mid (yb+ya)/2 in [0.10, 0.25) and
  ya - yb <= 0.05, both sides quoted. All price arithmetic is on integer 1e-4 units to avoid float edges.
  A NO bid at price p is a YES offer at 1-p, so the best NO bid is nb = 1-ya and the size resting there is the
  YES ASK size `yas` (the adapter sets nbs = yas, nas = ybs; the compact frame drops nbs/nas, checked below).
"""
import gzip
import json
import os
import sys
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, "data")
PRIMARY = ["KXBRENTD", "KXNATGASD"]
COMPARE = ["KXWTI", "KXGOLDD"]
SERIES = PRIMARY + COMPARE
HORIZONS = [3.0, 2.0, 1.5, 1.0, 0.5]
TOL_S = 900.0
WINDOW_H = 3.0
DYN_H = 3.25          # frames of the 3 h horizon sit up to 15 min before T-3h; Q4/Q5 paths include them
VOLWIN_H = 2.0


# ----------------------------------------------------------------------------------------------- helpers
def u4(x):
    return None if x is None else int(round(x * 10000))


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def utcs(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%M:%S")


def sfx(mid):
    return mid.split("-", 2)[-1] if mid.count("-") >= 2 else mid


def f2(x):
    return "  - " if x is None else f"{x:.2f}"


def f1(x):
    """a size in contracts: two decimals when below 1 (dust orders of 0.01 contract exist), else one"""
    if x is None:
        return "-"
    return f"{x:.2f}" if x < 1 else f"{x:.1f}"


def med(xs):
    return statistics.median(xs) if xs else None


def spread4(m):
    if m.get("yb") is None or m.get("ya") is None:
        return None
    return u4(m["ya"]) - u4(m["yb"])


def qualifies(m):
    """mid in [0.10, 0.25) and spread <= 0.05, both sides quoted (1e-4 units: yb+ya in [2000, 5000), ya-yb <= 500)."""
    if m.get("yb") is None or m.get("ya") is None:
        return False
    s = u4(m["yb"]) + u4(m["ya"])
    return 2000 <= s < 5000 and (u4(m["ya"]) - u4(m["yb"])) <= 500


def hdr(t):
    print()
    print("=" * 118)
    print(t)
    print("=" * 118)


def table(rows, head, widths=None):
    rows = [[str(c) for c in r] for r in rows]
    head = [str(c) for c in head]
    w = [max(len(head[i]), *(len(r[i]) for r in rows)) if rows else len(head[i]) for i in range(len(head))]
    print("  ".join(head[i].ljust(w[i]) for i in range(len(head))))
    print("  ".join("-" * w[i] for i in range(len(head))))
    for r in rows:
        print("  ".join(r[i].ljust(w[i]) for i in range(len(head))))


# ----------------------------------------------------------------------------------------------- load
FT = []                                  # every frame ts, in order
ROWS = defaultdict(dict)                 # rung id -> frame ts -> market record (series of interest only)
EVENT = {}                               # event id -> {series, close, ids}
DUP = 0
KEYS = Counter()
for fr in panel.frames(DATA):
    ts = fr["ts"]
    FT.append(ts)
    seen = set()
    for m in fr["markets"]:
        if m.get("series") not in SERIES:
            continue
        if m["id"] in seen:
            DUP += 1
        seen.add(m["id"])
        KEYS.update(m.keys())
        ROWS[m["id"]][ts] = m
        e = EVENT.setdefault(m["event"], {"series": m["series"], "close": m["close"], "ids": set()})
        e["ids"].add(m["id"])
FT.sort()
FIDX = {t: i for i, t in enumerate(FT)}
OUT = panel.outcomes(DATA)

# recorder episodes (books top-5 and prints), read-only
STEPS = {}                               # step ts -> {"books":..., "trades": {ticker: [prints]}}
EPI_DAYS = []
for d in sorted(Path(DATA, "episodes").iterdir()):
    p = d / "steps.jsonl.gz"
    if not p.exists():
        continue
    EPI_DAYS.append(d.name)
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            s = json.loads(ln)
            if "frame" in s:
                continue
            tr = defaultdict(list)
            for t in s.get("trades") or []:
                tr[t["t"]].append(t)
            STEPS[round(s["ts"], 3)] = {"books": s.get("books") or {}, "trades": tr}


def step_of(ts):
    return STEPS.get(round(ts, 3))


def book_of(mid, ts):
    s = step_of(ts)
    return None if s is None else s["books"].get(mid[2:])


def prints_of(mid, ts):
    s = step_of(ts)
    return [] if s is None else s["trades"].get(mid[2:], [])


def ttc_h(m, ts):
    return (m["close"] - ts) / 3600.0


def event_closed(ev):
    return ev["close"] <= FT[-1] or all(i in OUT for i in ev["ids"])


EV_LIST = sorted(EVENT.items(), key=lambda kv: (SERIES.index(kv[1]["series"]), kv[1]["close"]))
# an event is analysable when it has frames inside its last WINDOW_H hours and every rung has a recorded outcome
ANALYSED = [(k, e) for k, e in EV_LIST if all(i in OUT for i in e["ids"])
            and any(0 < (e["close"] - t) / 3600.0 <= WINDOW_H for t in FT)]
ANALYSED_IDS = {k for k, _ in ANALYSED}


def horizon_frame(close, h):
    target = close - h * 3600.0
    best = None
    for t in FT:
        d = abs(t - target)
        if d <= TOL_S and t < close and (best is None or d < best[0]):
            best = (d, t)
    return None if best is None else best[1]


# ----------------------------------------------------------------------------------------------- 0. data inventory
hdr("0. DATA INVENTORY (what exists)")
print(f"frames (engine.panel.frames): {len(FT)} from {utc(FT[0])} to {utc(FT[-1])} UTC; spacing minutes "
      f"{dict(sorted(Counter(round((b - a) / 60) for a, b in zip(FT, FT[1:])).items()))}")
print(f"rows read for {SERIES}: {sum(len(v) for v in ROWS.values())}; duplicate (rung, frame) rows: {DUP}")
print("market-record fields seen in frames: " + ", ".join(sorted(KEYS)))
print(f"  -> nbs/nas present in frames: {'nbs' in KEYS or 'nas' in KEYS} (frames carry only yb ya ybs yas nb na; "
      f"nb = 1-ya and na = 1-yb are the same quotes seen from the NO side)")
print(f"  -> tick values: {sorted({m['tick'] for r in ROWS.values() for m in r.values()})}")
print(f"outcomes known for {sum(1 for i in ROWS if i in OUT)} of {len(ROWS)} recorded rungs of these series")
print(f"episodes (recorder): days {EPI_DAYS[0]}..{EPI_DAYS[-1]}, {len(STEPS)} slow steps; every step ts equals a frame ts: "
      f"{sum(1 for t in FT if round(t, 3) in STEPS)}/{len(FT)}")
n_tr = sum(len(v) for s in STEPS.values() for v in s["trades"].values())
print(f"  prints recorded in all steps (all markets, all series): {n_tr}; recorded as {{t, ts, yp, n, side}} per market, "
      f"attached to the step that fetched them (prints since the previous step). Books: top-5 levels where the recorder "
      f"had a depth fetch, else best level only.")
print(f"  prints for the four series: " + ", ".join(
    f"{s}={sum(len(v) for st in STEPS.values() for k, v in st['trades'].items() if k.startswith(s + '-'))}" for s in SERIES))
lev = Counter()
for t, s in STEPS.items():
    for k, b in s["books"].items():
        if k.split("-")[0] in PRIMARY:
            lev[(len(b.get("yes", [])), len(b.get("no", [])))] += 1
print(f"  book depth (n yes levels, n no levels) -> count, for KXBRENTD/KXNATGASD books: {dict(sorted(lev.items()))}")
# ticks.jsonl 'rs' field (targets, fetched, deadline_skipped, errors, ms): only the last ~39 slow ticks carry it
rs = {}
for ln in open(os.path.join(DATA, "ticks.jsonl"), encoding="utf-8"):
    try:
        r = json.loads(ln)
    except ValueError:
        continue
    if r.get("slow") and "rs" in r:
        rs[int(r["ts"])] = r["rs"]
print(f"  slow ticks that carry the recorder's per-tick fetch tally (rs) in data/ticks.jsonl: {len(rs)} "
      f"(first {utc(min(rs)) if rs else '-'}); earlier ticks: unknown how many per-market trade fetches were skipped")

hdr("1. EVENTS: close, rungs, and qualifying rungs at 3 / 2 / 1.5 / 1 / 0.5 h before the close")
print(f"qualifying = yes mid in [0.10, 0.25) and spread <= 0.05, both sides quoted; frame = nearest to close-h within "
      f"+-{int(TOL_S / 60)} min. 'f' = offset of the frame used (minutes before close), 'rows' = rungs of the event in that "
      f"frame, '2s' = rungs with both sides quoted, 'q' = qualifying.")
print(f"close ET = UTC-5 (EST). Events listed = every event recorded; 'open' = not closed / no outcome yet, not analysed.")
for ser in SERIES:
    print(f"\n--- {ser}")
    rows = []
    tot = {h: [0, 0, 0, 0] for h in HORIZONS}   # events with frame, rows, 2s, q
    for k, e in [(k, e) for k, e in EV_LIST if e["series"] == ser]:
        status = "settled" if all(i in OUT for i in e["ids"]) else "open"
        cl = e["close"]
        ncs = len(e["ids"])
        two_ever = len({i for i in e["ids"] if any(m.get("yb") is not None and m.get("ya") is not None for m in ROWS[i].values())})
        cells = []
        for h in HORIZONS:
            if status == "open":
                cells.append("-")
                continue
            ft = horizon_frame(cl, h)
            if ft is None:
                cells.append("no frame")
                continue
            ms = [ROWS[i][ft] for i in e["ids"] if ft in ROWS[i]]
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None]
            q = [m for m in ms if qualifies(m)]
            cells.append(f"f={round((cl - ft) / 60)} rows={len(ms)} 2s={len(two)} q={len(q)}")
            t = tot[h]
            t[0] += 1
            t[1] += len(ms)
            t[2] += len(two)
            t[3] += len(q)
        last_f = max((t for i in e["ids"] for t in ROWS[i] if t < cl), default=None)
        rows.append([k[2:], utc(cl), status, ncs, two_ever, f"{round((cl - last_f) / 60)}m" if last_f else "-"] + cells)
    table(rows, ["event", "close UTC", "status", "rungs", "2-sided ever", "last frame"] + [f"{h:g}h" for h in HORIZONS])
    done = [(k, e) for k, e in EV_LIST if e["series"] == ser and k in ANALYSED_IDS]
    print(f"analysed events (settled, frames in the last {WINDOW_H:g} h): {len(done)}; close days: "
          f"{len({utc(e['close'])[:10] for _, e in done})}; rungs in them: {sum(len(e['ids']) for _, e in done)}")
    print("totals by horizon (events with a frame / rung rows / two-sided rows / QUALIFYING rung-frames): " +
          "; ".join(f"{h:g}h: {tot[h][0]}/{tot[h][1]}/{tot[h][2]}/{tot[h][3]}" for h in HORIZONS))

hdr("1b. WHAT ELSE SITS IN THE 10-25c BAND at the horizon frames (so the qualifying counts are read against the whole band)")
print("Band price = mid when two-sided, else the one quote there is. Categories per rung row of the frame: Q = two-sided, spread <= 5c "
      "(qualifying); W = two-sided, spread > 5c; A = ask only (no YES bid, so no NO ask: any NO bid below 1.00 would rest); "
      "B = bid only (no YES ask). Counts are rung rows summed over the analysed events.")
rows = []
for ser in SERIES:
    for h in HORIZONS:
        c = Counter()
        nev = 0
        for k, e in ANALYSED:
            if e["series"] != ser:
                continue
            ft = horizon_frame(e["close"], h)
            if ft is None:
                continue
            nev += 1
            for i in e["ids"]:
                m = ROWS[i].get(ft)
                if m is None:
                    continue
                yb, ya = m.get("yb"), m.get("ya")
                if yb is not None and ya is not None:
                    if 2000 <= u4(yb) + u4(ya) < 5000:
                        c["Q" if u4(ya) - u4(yb) <= 500 else "W"] += 1
                elif ya is not None and 1000 <= u4(ya) < 2500:
                    c["A"] += 1
                elif yb is not None and 1000 <= u4(yb) < 2500:
                    c["B"] += 1
        rows.append([ser, f"{h:g}h", nev, c["Q"], c["W"], c["A"], c["B"]])
table(rows, ["series", "h", "events", "Q two-sided <=5c", "W two-sided >5c", "A ask-only", "B bid-only"])
nbchk = sum(1 for r in ROWS.values() for m in r.values() if m.get("ya") is not None and m.get("nb") is not None
            and abs(m["nb"] - (1 - m["ya"])) > 1e-9)
nachk = sum(1 for r in ROWS.values() for m in r.values() if m.get("yb") is not None and m.get("na") is not None
            and abs(m["na"] - (1 - m["yb"])) > 1e-9)
print(f"check: rows where nb != 1-ya: {nbchk}; rows where na != 1-yb: {nachk}")

# ----------------------------------------------------------------------------------------------- qualifying set
QUAL = []   # dicts for each qualifying rung-frame at a horizon frame
for k, e in ANALYSED:
    for h in HORIZONS:
        ft = horizon_frame(e["close"], h)
        if ft is None:
            continue
        for i in sorted(e["ids"]):
            m = ROWS[i].get(ft)
            if m is not None and qualifies(m):
                QUAL.append({"ser": e["series"], "ev": k, "id": i, "h": h, "ts": ft, "m": m, "close": e["close"]})
CAND = defaultdict(list)    # rung id -> horizons at which it qualifies
for q in QUAL:
    CAND[q["id"]].append(q["h"])


def res_of(i):
    return OUT[i][0] if i in OUT else None


hdr("2. THE QUALIFYING RUNGS: tick, spread in ticks, displayed sizes (all qualifying rung-frames, listed in full)")
print("Sizes: ybs = YES bid size (= size of the NO ASK at 1-yb); yas = YES ask size = size resting AT the best NO bid "
      "nb = 1-ya (the price a NO buyer queues at). nbs/nas are not in the frame; by the adapter nbs = yas, nas = ybs.")
for ser in SERIES:
    qs = [q for q in QUAL if q["ser"] == ser]
    print(f"\n--- {ser}: {len(qs)} qualifying rung-frames, {len({q['id'] for q in qs})} distinct rungs, "
          f"{len({q['ev'] for q in qs})} events, {len({utc(q['close'])[:10] for q in qs})} close days")
    rows = []
    for q in qs:
        m = q["m"]
        sp = spread4(m)
        tick4 = u4(m["tick"])
        b = book_of(q["id"], q["ts"])
        eq = "-" if b is None else ("ok" if (b["no"] and abs(b["no"][0][0] - m["nb"]) < 1e-9 and abs(b["no"][0][1] - m["yas"]) < 1e-9 and b["yes"]
                                           and abs(b["yes"][0][1] - m["ybs"]) < 1e-9) else "DIFF")
        rows.append([q["ev"].split("-")[1][2:], sfx(q["id"]), f"{q['h']:g}", f"{round((q['close'] - q['ts']) / 60)}",
                     f2(m["yb"]), f2(m["ya"]), f"{m['tick']:g}", sp // tick4, f1(m["ybs"]), f1(m["yas"]),
                     f1(m["yas"]), f1(m["ybs"]), "y" if b is not None else "n", eq, f2(m.get("last")), res_of(q["id"])])
    table(rows, ["event", "rung", "h", "min", "yb", "ya", "tick", "spr_ticks", "ybs", "yas", "NO bid sz(nbs)@nb", "NO ask sz(nas)",
                 "ep book", "book==frame", "last", "YES payout"])
    if qs:
        st = Counter(spread4(q["m"]) // u4(q["m"]["tick"]) for q in qs)
        print(f"spread in ticks -> rung-frames: {dict(sorted(st.items()))};  ticks: {sorted({q['m']['tick'] for q in qs})}")
        for nm, key in (("ybs", "ybs"), ("yas", "yas")):
            v = [q["m"][key] for q in qs]
            print(f"  {nm}: min {min(v):.1f}  p25 {sorted(v)[len(v) // 4]:.1f}  median {med(v):.1f}  p75 {sorted(v)[(3 * len(v)) // 4]:.1f}  max {max(v):.1f}"
                  f"   (<=5 contracts: {sum(1 for x in v if x <= 5)}, <=20: {sum(1 for x in v if x <= 20)}, >=100: {sum(1 for x in v if x >= 100)})")
        nb = sum(1 for q in qs if book_of(q["id"], q["ts"]) is not None)
        lv = Counter(len(book_of(q["id"], q["ts"])["no"]) for q in qs if book_of(q["id"], q["ts"]) is not None)
        print(f"  episode book exists at the same step for {nb}/{len(qs)} rung-frames; NO-side levels recorded in those books: {dict(sorted(lv.items()))}")

hdr("2b. By horizon: qualifying rung-frames, spread in ticks, median sizes")
rows = []
for ser in SERIES:
    for h in HORIZONS:
        qs = [q for q in QUAL if q["ser"] == ser and q["h"] == h]
        evs = len({q["ev"] for q in qs})
        sp = Counter(spread4(q["m"]) // u4(q["m"]["tick"]) for q in qs)
        rows.append([ser, f"{h:g}h", len(qs), evs, " ".join(f"{k}t:{v}" for k, v in sorted(sp.items())) or "-",
                     f1(med([q["m"]["ybs"] for q in qs])), f1(med([q["m"]["yas"] for q in qs])),
                     f1(min([q["m"]["yas"] for q in qs]) if qs else None), f1(max([q["m"]["yas"] for q in qs]) if qs else None)])
table(rows, ["series", "h", "q rung-frames", "events with >=1", "spread ticks", "med ybs", "med yas", "min yas", "max yas"])

print("\nSize buckets at the touch over all qualifying rung-frames (contracts; fractional contracts exist, 0.01-0.1 is dust):")
rows = []
for ser in SERIES:
    qs = [q for q in QUAL if q["ser"] == ser]
    if not qs:
        continue
    for nm, key in (("yas (queue at nb)", "yas"), ("ybs (NO ask size)", "ybs")):
        v = [q["m"][key] for q in qs]
        rows.append([ser, nm, len(v), sum(1 for x in v if x < 1), sum(1 for x in v if 1 <= x < 10), sum(1 for x in v if 10 <= x < 100),
                     sum(1 for x in v if 100 <= x < 400), sum(1 for x in v if x >= 400), min(v), max(v)])
table(rows, ["series", "size", "rung-frames", "<1 (dust)", "1-10", "10-100", "100-400", ">=400", "min", "max"])
print("Sizes seen as exact values: " + ", ".join(f"{k:g}x{v}" for k, v in Counter(round(q["m"]["yas"], 2) for q in QUAL if q["ser"] in PRIMARY).most_common(10)) + " (yas, Brent+natgas)")

# ----------------------------------------------------------------------------------------------- 3. queue
hdr("3. THE QUEUE: a post-only NO bid one tick inside the best NO bid")
print("Best NO bid nb = 1-ya (size yas). One tick inside = nb+tick = a YES offer at ya-tick. It must stay below the NO ask 1-yb, "
      "i.e. ya-tick > yb, i.e. spread >= 2 ticks. With a 1-tick spread the only post-only price is nb itself (join the queue, "
      "yas contracts displayed ahead). At nb+tick nothing is displayed ahead (the level is empty); the old queue sits behind us.")
rows = []
for ser in SERIES:
    for h in HORIZONS:
        qs = [q for q in QUAL if q["ser"] == ser and q["h"] == h]
        if not qs:
            rows.append([ser, f"{h:g}h", 0, "-", "-", "-", "-", "-"])
            continue
        imp = [q for q in qs if spread4(q["m"]) >= 2 * u4(q["m"]["tick"])]
        one = [q for q in qs if spread4(q["m"]) < 2 * u4(q["m"]["tick"])]
        for q in imp:   # assert the stay-below-NO-ask rule on the actual numbers
            p4 = u4(q["m"]["nb"]) + u4(q["m"]["tick"])
            assert p4 < u4(q["m"]["na"]), q["id"]
        rows.append([ser, f"{h:g}h", len(qs), len(imp), len(one),
                     f1(med([q["m"]["yas"] for q in one])) if one else "-",
                     f1(med([q["m"]["yas"] for q in imp])) if imp else "-",
                     f1(med([(spread4(q["m"]) // u4(q["m"]["tick"])) - 1 for q in imp])) if imp else "-"])
table(rows, ["series", "h", "q rung-frames", "improvable (>=2 ticks)", "1-tick (must join)", "med queue ahead if join (yas)",
             "med size at old nb if improved (yas, behind us)", "med ticks of room below ask"])
print("\nAll improvable rung-frames (the price a maker would post and what it gives up), NO price p = nb+tick, YES-equivalent offer = 1-p:")
rows = []
for q in QUAL:
    m = q["m"]
    if spread4(m) >= 2 * u4(m["tick"]):
        p = round(m["nb"] + m["tick"], 4)
        rows.append([q["ser"], q["ev"].split("-")[1][2:], sfx(q["id"]), f"{q['h']:g}", f"{f2(m['yb'])}/{f2(m['ya'])}",
                     spread4(m) // u4(m["tick"]), f"{p:.2f}", f"{1 - p:.2f}", f"{m['nb']:.2f}", f1(m["yas"])])
table(rows, ["series", "event", "rung", "h", "yb/ya", "spr ticks", "our NO bid p", "= YES offer", "old nb", "size at old nb"])

# ----------------------------------------------------------------------------------------------- 4. dynamics
hdr("4. DYNAMICS in the last 3 hours of each candidate rung; and where the rungs finished")
print(f"Candidate rung = a rung that qualifies at >=1 of the five horizon frames (chosen on quotes only). Transition = two "
      f"consecutive frames, both with ttc in (0, {DYN_H:g}] h (the last 3 h plus the 3 h horizon frame, which can sit up to 15 min earlier), both holding the rung. Change in cents per 30 min = "
      f"d(price)*100 * 1800 / dt.")
TR = defaultdict(list)    # rung id -> list of transition dicts
for i in sorted(CAND):
    ser = ROWS[i][next(iter(ROWS[i]))]["series"]
    ts_in = [t for t in sorted(ROWS[i]) if 0 < ttc_h(ROWS[i][t], t) <= DYN_H]
    for a, b in zip(ts_in, ts_in[1:]):
        if FIDX[b] != FIDX[a] + 1:
            continue
        ma, mb = ROWS[i][a], ROWS[i][b]
        dt = b - a
        tr = {"a": a, "b": b, "dt": dt, "ma": ma, "mb": mb}
        for k in ("yb", "ya"):
            if ma.get(k) is not None and mb.get(k) is not None:
                tr["d" + k] = (u4(mb[k]) - u4(ma[k])) / 100.0 * 1800.0 / dt     # cents per 30 min
        tr["ask_gone"] = ma.get("ya") is not None and mb.get("ya") is None
        tr["ask_new"] = ma.get("ya") is None and mb.get("ya") is not None
        tr["bid_gone"] = ma.get("yb") is not None and mb.get("yb") is None
        TR[i].append(tr)
for ser in SERIES:
    ids = sorted(i for i in CAND if ROWS[i][next(iter(ROWS[i]))]["series"] == ser)
    trs = [t for i in ids for t in TR[i]]
    if not ids:
        print(f"\n--- {ser}: no candidate rungs")
        continue
    nev = len({ROWS[i][next(iter(ROWS[i]))]["event"] for i in ids})
    print(f"\n--- {ser}: {len(ids)} candidate rungs in {nev} events, {len(trs)} frame-to-frame transitions")
    for k, nm in (("dya", "YES ask"), ("dyb", "YES bid")):
        v = [t[k] for t in trs if k in t]
        if not v:
            continue
        up = sum(1 for x in v if x > 1e-9)
        dn = sum(1 for x in v if x < -1e-9)
        print(f"  {nm}: transitions with both quotes {len(v)}; up {up} ({100 * up / len(v):.0f}%), down {dn} ({100 * dn / len(v):.0f}%), "
              f"flat {len(v) - up - dn};  cents/30min mean {statistics.mean(v):+.2f} median {statistics.median(v):+.2f} "
              f"min {min(v):+.2f} max {max(v):+.2f}  mean |move| {statistics.mean(abs(x) for x in v):.2f}")
    print(f"  ask disappeared (ya None next frame): {sum(t['ask_gone'] for t in trs)};  ask reappeared: {sum(t['ask_new'] for t in trs)};  "
          f"bid disappeared: {sum(t['bid_gone'] for t in trs)}")
    # ask up AND volume rose in the same interval: the only lifter evidence frames give
    ups = [t for t in trs if t.get("dya", 0) > 1e-9]
    ups_v = [t for t in ups if (t["mb"].get("vol") or 0) - (t["ma"].get("vol") or 0) > 1e-9]
    allv = [t for t in trs if (t["mb"].get("vol") or 0) - (t["ma"].get("vol") or 0) > 1e-9]
    print(f"  lifetime volume rose in {len(allv)} of all {len(trs)} transitions (base rate)")
    print(f"  asks that moved UP: {len(ups)}; of them with lifetime volume also up over that interval: {len(ups_v)} "
          f"(an ask can also rise because the offer was cancelled, so 'up' alone is not a lifter)")
    # outcomes
    ys = [i for i in ids if res_of(i) == 1.0]
    other = [i for i in ids if res_of(i) not in (0.0, 1.0)]
    print(f"  finished YES: {len(ys)} of {len(ids)} candidate rungs; non-binary payouts: {len(other)}")
    q_all = [q for q in QUAL if q["ser"] == ser]
    print(f"  qualifying rung-frames {len(q_all)}: ended YES {sum(1 for q in q_all if res_of(q['id']) == 1.0)}; "
          f"per horizon (YES/frames): " + ", ".join(
              f"{h:g}h {sum(1 for q in q_all if q['h'] == h and res_of(q['id']) == 1.0)}/{sum(1 for q in q_all if q['h'] == h)}" for h in HORIZONS))
    print(f"  --- per-rung paths (ttc min: yb/ya ybs/yas; * = qualifies) and result ---")
    for i in ids:
        path = []
        for t in sorted(ROWS[i]):
            m = ROWS[i][t]
            c = (m["close"] - t) / 60
            if 0 < c <= DYN_H * 60:
                path.append(f"{c:.0f}:{f2(m.get('yb')).strip()}/{f2(m.get('ya')).strip()} {f1(m.get('ybs')).rstrip('0').rstrip('.') if m.get('ybs', 0) < 1 else f1(m.get('ybs'))}/{f1(m.get('yas'))}{'*' if qualifies(m) else ''}")
        print(f"  {i[2:]:<28} qual@{','.join(f'{h:g}' for h in sorted(CAND[i], reverse=True)):<12} YES-payout={res_of(i)}   " + " | ".join(path))

print()
print("EVERY candidate rung that ended YES (all four series):")
rows = []
for i in sorted(CAND):
    if res_of(i) == 1.0:
        m0 = ROWS[i][next(iter(ROWS[i]))]
        last = max(t for t in ROWS[i] if t < m0["close"])
        ml = ROWS[i][last]
        rows.append([m0["series"], i[2:], utc(m0["close"]), ",".join(f"{h:g}" for h in sorted(CAND[i], reverse=True)),
                     f"{round((m0['close'] - last) / 60)}m", f"{f2(ml.get('yb'))}/{f2(ml.get('ya'))}", f2(ml.get("last"))])
table(rows, ["series", "rung", "close UTC", "qualified at h", "last frame", "last yb/ya", "last"])
print(f"({len(rows)} rungs)")

# ----------------------------------------------------------------------------------------------- tape coverage
hdr("5a. TRADE TAPE COVERAGE in the last 3 h before each close (analysed events)")
print("A print exists only for a market the recorder chose as a target at that slow step (held/resting/watched first, then every "
      "active two-sided rung with mid in 3..97c up to reserve_max, then by vol24); it is fetched per ticker (3 pages x 1000) since the previous "
      "step. A market with no book in the step has NO print information (not 'zero prints'). A target whose fetch was cut by the deadline "
      "looks the same as zero prints (tally of such cuts exists only for the last slow ticks).")
rows = []
recon = []
for ser in SERIES:
    for k, e in [(k, e) for k, e in ANALYSED if e["series"] == ser]:
        cl = e["close"]
        win = [t for t in FT if 0 < (cl - t) / 3600.0 <= WINDOW_H]
        rung_in = {i for i in e["ids"] if any(t in ROWS[i] for t in win)}
        rung_frames = sum(1 for i in rung_in for t in win if t in ROWS[i])
        rung_frames_two = sum(1 for i in rung_in for t in win if t in ROWS[i] and ROWS[i][t].get("yb") is not None and ROWS[i][t].get("ya") is not None)
        with_book = [(i, t) for i in rung_in for t in win if t in ROWS[i] and book_of(i, t) is not None]
        rung_book = {i for i, _ in with_book}
        inwin = lambda p: p["ts"] > cl - WINDOW_H * 3600.0      # noqa: E731  (print time inside the last 3 h)
        npr = sum(1 for i in rung_in for t in win for p in prints_of(i, t) if inwin(p))
        ncon = sum(p["n"] for i in rung_in for t in win for p in prints_of(i, t) if inwin(p))
        nrung_pr = len({i for i in rung_in for t in win for p in prints_of(i, t) if inwin(p)})
        lv = max((len(book_of(i, t)["no"]) for i, t in with_book), default=0)
        rows.append([ser, k[2:], len(win), len(rung_in), rung_frames, rung_frames_two, len(with_book), len(rung_book),
                     npr, f"{ncon:.1f}", nrung_pr, lv])
table(rows, ["series", "event", "frames", "rungs in frames", "rung-frames", "two-sided rung-frames", "rung-frames w/ ep book",
             "rungs w/ ep book", "prints", "contracts", "rungs w/ prints", "max NO levels"])
print("(window = frames with 0 < ttc <= 3 h; the last frame of every event is 5-14 min before the close: nothing is recorded "
      "for the final minutes, and the tape holds no print after the last step)")
for ser in SERIES:
    last = [(e["close"] - max(t for t in FT if t < e["close"])) / 60 for k, e in ANALYSED if e["series"] == ser]
    print(f"  {ser}: minutes between the last frame and the close, per analysed event: {[round(x) for x in last]}")

hdr("5b. TAPE vs VOLUME CHECK: does the recorded tape account for the lifetime-volume change between frames?")
print("For each rung-frame in the last 3 h that has an episode book at BOTH this step and the previous one (so prints for the interval were "
      "requested) and whose lifetime volume rose, compare the sum of print counts recorded at this step with vol(this)-vol(prev) from the frame. "
      "Equality (ratio ~1) would mean a complete tape for that interval.")
rows = []
for ser in SERIES:
    n = 0
    sv = st_ = 0.0
    bk = Counter()
    for k, e in [(k, e) for k, e in ANALYSED if e["series"] == ser]:
        for i in sorted(e["ids"]):
            ts_in = [t for t in sorted(ROWS[i]) if 0 < ttc_h(ROWS[i][t], t) <= WINDOW_H]
            for a, b in zip(ts_in, ts_in[1:]):
                if FIDX[b] != FIDX[a] + 1 or book_of(i, a) is None or book_of(i, b) is None:
                    continue
                n += 1
                dv = (ROWS[i][b].get("vol") or 0) - (ROWS[i][a].get("vol") or 0)
                if dv <= 1e-9:
                    continue
                tp = sum(p["n"] for p in prints_of(i, b))
                sv += dv
                st_ += tp
                r = tp / dv
                bk["no prints" if tp == 0 else "<50%" if r < 0.5 else "50-95%" if r < 0.95 else "95-105%" if r <= 1.05 else ">105%"] += 1
    rows.append([ser, n, sum(bk.values()), f"{sv:.1f}", f"{st_:.1f}", f"{100 * st_ / sv:.0f}%" if sv else "-",
                 bk["no prints"], bk["<50%"], bk["50-95%"], bk["95-105%"], bk[">105%"]])
table(rows, ["series", "rung-intervals checked", "of which vol rose", "sum vol rise", "sum tape contracts", "tape/vol",
             "tape=0", "tape<50% of vol", "50-95%", "95-105% (complete)", ">105%"])

# ----------------------------------------------------------------------------------------------- 5. volume
hdr("5. VOLUME / LAST CHANGES between consecutive frames in the last 2 hours (rung-frame = a frame with 0 < ttc <= 2 h, rung present "
    "in it and in the previous frame)")
print("vol = lifetime contracts traded (changes only when something printed); vol24 = rolling 24 h volume (can fall as old prints age out); "
      "last = last trade price. 'Any' = vol or last changed. Sets: CAND = candidate rungs (qualify at >=1 horizon, chosen from quotes); "
      "QNOW = rung-frames whose PREVIOUS frame qualifies (no hindsight); ALL2S = every two-sided rung of the series (context).")


def vol_rows(sel):
    out = []
    for ser in SERIES:
        n = nv = nv24 = nl = nany = 0
        dvsum = 0.0
        rungs = set()
        evs = set()
        days = set()
        for k, e in [(k, e) for k, e in ANALYSED if e["series"] == ser]:
            for i in sorted(e["ids"]):
                ts_all = sorted(ROWS[i])
                for a, b in zip(ts_all, ts_all[1:]):
                    if FIDX[b] != FIDX[a] + 1:
                        continue
                    mb, ma = ROWS[i][b], ROWS[i][a]
                    if not (0 < ttc_h(mb, b) <= VOLWIN_H):
                        continue
                    if not sel(i, ma, mb):
                        continue
                    n += 1
                    rungs.add(i)
                    evs.add(k)
                    days.add(utc(e["close"])[:10])
                    dv = round((mb.get("vol") or 0) - (ma.get("vol") or 0), 4)
                    ch_v = abs(dv) > 1e-9
                    ch_24 = abs((mb.get("vol24") or 0) - (ma.get("vol24") or 0)) > 1e-9
                    ch_l = mb.get("last") != ma.get("last")
                    nv += ch_v
                    nv24 += ch_24
                    nl += ch_l
                    nany += (ch_v or ch_l)
                    dvsum += max(dv, 0)
        out.append([ser, len(evs), len(days), len(rungs), n, nv, nv24, nl, nany, f"{dvsum:.1f}"])
    return out


heads = ["series", "events", "days", "rungs", "rung-frames", "vol changed", "vol24 changed", "last changed", "any (vol|last)", "sum vol increase"]
print("\n[CAND] candidate rungs, every frame in the last 2 h")
table(vol_rows(lambda i, ma, mb: i in CAND), heads)
print("\n[QNOW] rung-frames whose previous frame qualifies")
table(vol_rows(lambda i, ma, mb: qualifies(ma)), heads)
print("\n[ALL2S] every rung with both sides quoted in the previous frame")
table(vol_rows(lambda i, ma, mb: ma.get("yb") is not None and ma.get("ya") is not None), heads)

# ----------------------------------------------------------------------------------------------- 6. fills through the bid
hdr("6. WOULD ANYTHING HAVE TRADED THROUGH A NO BID? Recorded prints in the interval after each qualifying rung-frame")
print("A resting NO bid at NO price p is a YES offer at Y = 1-p. It is filled by a taker who BUYS YES (side 'yes'): a print at YES price "
      "yp == Y is at our level, a print at yp > Y means the taker paid up THROUGH our level (we were hit first). Prints at yp < Y trade against "
      "offers cheaper than ours and do not touch us. For each qualifying rung-frame at a horizon frame (ts_k, ask ya, tick) take the yes-side prints "
      "recorded at the NEXT step (the prints since ts_k):\n"
      "  IMP  (spread >= 2 ticks) bid one tick inside, Y = ya-tick, first in line at that level: contracts at yp == Y, and contracts at yp > Y\n"
      "  JOIN bid at the old best nb, Y = ya, behind the displayed queue yas: contracts at yp == ya (must exceed yas to reach us), "
      "and contracts at yp > ya (clears the whole level)\n"
      "  yp range = lowest..highest yes-side print price in the interval.   '(no tape)' = the rung had no episode book at ts_k+1: nothing known "
      "about its prints (NOT zero prints).\n"
      "The interval is 30 min and the book moved inside it; the volume check (5b) shows the tape misses most contracts: read these as LOWER bounds.")
rows = []
agg = defaultdict(lambda: Counter())
for q in QUAL:
    i, m, ts = q["id"], q["m"], q["ts"]
    j = FIDX[ts] + 1
    nxt = FT[j] if j < len(FT) and FT[j] < q["close"] else None
    if nxt is None:
        rows.append([q["ser"], q["ev"].split("-")[1][2:], sfx(i), f"{q['h']:g}", "-", "-", "no next frame before the close"] + [""] * 8)
        continue
    mn = ROWS[i].get(nxt)
    tape_ok = book_of(i, nxt) is not None
    pr = prints_of(i, nxt) if tape_ok else []
    tick4 = u4(m["tick"])
    ya4 = u4(m["ya"])
    yes_pr = [p for p in pr if p["side"] == "yes"]
    improvable = spread4(m) >= 2 * tick4
    at_i = sum(p["n"] for p in yes_pr if u4(p["yp"]) == ya4 - tick4) if improvable else None
    th_i = sum(p["n"] for p in yes_pr if u4(p["yp"]) > ya4 - tick4) if improvable else None
    at_j = sum(p["n"] for p in yes_pr if u4(p["yp"]) == ya4)
    th_j = sum(p["n"] for p in yes_pr if u4(p["yp"]) > ya4)
    volup = None if mn is None else round((mn.get("vol") or 0) - (m.get("vol") or 0), 2)
    rng = f"{min(p['yp'] for p in yes_pr):.2f}..{max(p['yp'] for p in yes_pr):.2f}" if yes_pr else "-"
    a = agg[(q["ser"], q["h"])]
    a["n"] += 1
    a["tape"] += tape_ok
    a["volup"] += (volup or 0) > 1e-9
    if tape_ok:
        a["imp_n"] += improvable
        a["imp_hit"] += bool(improvable and (at_i + th_i) > 0)
        a["join_reach"] += bool(th_j > 0 or at_j > m["yas"])     # the displayed queue would be cleared
        a["join_touch"] += bool(at_j + th_j > 0)
    rows.append([q["ser"], q["ev"].split("-")[1][2:], sfx(i), f"{q['h']:g}", f"{f2(m['yb'])}/{f2(m['ya'])}",
                 f1(m["yas"]), "yes" if tape_ok else "(no tape)", len(yes_pr), rng,
                 "n/a" if at_i is None else f"{at_i:.1f}", "n/a" if th_i is None else f"{th_i:.1f}",
                 f"{at_j:.1f}", f"{th_j:.1f}", "-" if volup is None else f"{volup:+.1f}"])
table(rows, ["series", "event", "rung", "h", "yb/ya@k", "queue yas", "tape?", "yes prints", "yp range", "IMP at", "IMP through",
             "JOIN at ya", "JOIN through", "vol delta (frames)"])
print("\nAggregate by series and horizon: rung-frames | with tape at the next step | improvable (with tape) | of them with >=1 contract at/through the "
      "improved level | JOIN: queue (yas) would be cleared | JOIN: any print at/through ya | lifetime volume rose (frames)")
for (ser, h), a in sorted(agg.items(), key=lambda kv: (SERIES.index(kv[0][0]), -kv[0][1])):
    print(f"  {ser:<10} {h:>3g}h  {a['n']:>3} | {a['tape']:>3} | {a['imp_n']:>3} | {a['imp_hit']:>3} | {a['join_reach']:>3} | {a['join_touch']:>3} | {a['volup']:>3}")
tot = Counter()
for (ser, h), a in agg.items():
    if ser in PRIMARY:
        tot.update(a)
print(f"  KXBRENTD+KXNATGASD all horizons (rung-frames overlap across horizons, they are not independent): {tot['n']} rung-frames, "
      f"{tot['tape']} with tape, {tot['imp_n']} improvable with tape, {tot['imp_hit']} of those with a print at/through the improved level, "
      f"{tot['join_reach']} where a join queue would be cleared, {tot['volup']} with lifetime volume up")

# whole-window print census for the candidate rungs
print("\nPrint census on the candidate rungs, frames with ttc <= 3.25 h (every print recorded at those steps, by taker side):")
rows = []
for ser in SERIES:
    n_pr = n_con = n_yes = n_no = 0
    c_yes = c_no = 0.0
    n_at = 0
    rungs_with = set()
    for i in sorted(CAND):
        if ROWS[i][next(iter(ROWS[i]))]["series"] != ser:
            continue
        ts_in = [t for t in sorted(ROWS[i]) if 0 < ttc_h(ROWS[i][t], t) <= DYN_H]
        for t in ts_in:
            for p in prints_of(i, t):
                n_pr += 1
                rungs_with.add(i)
                if p["side"] == "yes":
                    n_yes += 1
                    c_yes += p["n"]
                else:
                    n_no += 1
                    c_no += p["n"]
    rows.append([ser, len([i for i in CAND if ROWS[i][next(iter(ROWS[i]))]["series"] == ser]), len(rungs_with), n_pr, n_yes, f"{c_yes:.1f}", n_no, f"{c_no:.1f}"])
table(rows, ["series", "candidate rungs", "rungs with a print", "prints", "yes-side (taker buys YES) prints", "contracts", "no-side prints", "contracts"])

# ----------------------------------------------------------------------------------------------- 7. gross, descriptive
hdr("7. DESCRIPTIVE ONLY: gross result per contract of SELLING YES at the posted price on the qualifying rung-frames, if filled (no fee, no fill model)")
print("Joined at the old ask ya, or one tick inside (ya-tick) when the spread is >= 2 ticks. Value = price - YES payout. NOT an edge estimate: "
      "no fill probability, no adverse-selection, rungs of one event are nested (one print decides the whole ladder), "
      "and the sample is a handful of close days.")
rows = []
for ser in SERIES:
    for h in HORIZONS:
        qs = [q for q in QUAL if q["ser"] == ser and q["h"] == h]
        if not qs:
            continue
        g_join = [q["m"]["ya"] - res_of(q["id"]) for q in qs]
        g_imp = [(q["m"]["ya"] - q["m"]["tick"]) - res_of(q["id"]) for q in qs if spread4(q["m"]) >= 2 * u4(q["m"]["tick"])]
        rows.append([ser, f"{h:g}h", len(qs), len({q["ev"] for q in qs}), sum(1 for q in qs if res_of(q["id"]) == 1.0),
                     f"{100 * statistics.mean(g_join):+.1f}c", len(g_imp), (f"{100 * statistics.mean(g_imp):+.1f}c" if g_imp else "-")])
table(rows, ["series", "h", "q rung-frames", "events", "ended YES", "mean gross @ya (join)", "n improvable", "mean gross @ya-tick"])
print("\nDone. All numbers above come from this script's run over data/ as synced; nothing in data/ was modified.")
