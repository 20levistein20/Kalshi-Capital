"""P8-07 two-leg pair fills vs the recorder's trade prints and books (read-only on data/episodes).

For each P8-07 fill pair, prints (1) every trade print on either leg within +-W s, and (2) the recorder's book
snapshot nearest the fill on each leg (best YES bid / best NO bid -> implied asks), so the paid pair cost can be
compared with what the tape and the books say was available at the same moment.
Usage: python3 pods/P8/analysis/p8_07_pair_vintage_check.py

Result (run 12-11 ~06:58Z, PM P8):
- P8-07 never calls ctx.watch, so both legs fill at the SUMMARY quote of one tick (no depth `lv`).
- Part 1: the recorder covers none of the three pairs well. No book within 14 min, one print: NASDAQ T26429.99 traded
  yes 0.43 at -88 s, and P8-07 sold its YES at 0.52 (bought N @0.48) while buying T26419.99 YES @0.46. That is the
  shape of a one-leg-moved cross, but one print proves nothing. Not falsified, not cleared.
- Part 2/3: on light ticks the summary is re-quoted 100 tickers per GET in -vol24 order (kalshi.py:300, 415-426), so
  85-92% of same-event ladder pairs sit in DIFFERENT GETs: median ~0.5-1.3 s apart, p90 2-5 s, max ~10 s.
  On full-scan ticks (series-paginated) the legs share a page. That is 10-50x tighter than the depth path (14-80 s)
  that killed P8-10, but not zero, and 3 of P8-07's 4 pairs are crypto/index hourlies minutes before close.
"""
import gzip
import json

W = 180
PAIRS = [  # (fill ts, episode day, [(ticker, side, paid px)])
    (1796836300.61, "2026-12-09", [("KXBTCD-26DEC0913-T51499.99", "Y", 0.06), ("KXBTCD-26DEC0913-T51599.99", "N", 0.92)]),
    (1796875144.43, "2026-12-09", [("KXETH-26DEC0923-B1477", "N", 0.84), ("KXETH-26DEC0923-B1482", "N", 0.13)]),
    (1796875144.43, "2026-12-10", [("KXETH-26DEC0923-B1477", "N", 0.84), ("KXETH-26DEC0923-B1482", "N", 0.13)]),
    (1796916938.90, "2026-12-10", [("KXNASDAQ100U-26DEC10H1100-T26419.99", "Y", 0.46), ("KXNASDAQ100U-26DEC10H1100-T26429.99", "N", 0.48)]),
]


def scan(day, tks, F):
    prints, books = [], {t: None for t in tks}
    with gzip.open(f"data/episodes/{day}/steps.jsonl.gz", "rt") as fh:
        for line in fh:
            s = json.loads(line)
            for t in s.get("trades") or []:
                if t.get("t") in tks and F - W <= t["ts"] <= F + W:
                    prints.append((round(t["ts"] - F, 1), t["t"][-8:], t["yp"], t["n"], t["side"]))
            for tk in tks:
                b = (s.get("books") or {}).get(tk)
                if b is None:
                    continue
                d = abs(s["ts"] - F)
                if books[tk] is None or d < books[tk][0]:
                    yb = b["yes"][0][0] if b.get("yes") else None
                    nb = b["no"][0][0] if b.get("no") else None
                    books[tk] = (d, round(s["ts"] - F, 1), yb, nb)
    return sorted(prints), books


for F, day, legs in PAIRS:
    tks = [t for t, _, _ in legs]
    print(f"== fill {F} day {day}  paid {[(t[-8:], s, p) for t, s, p in legs]} sum {sum(p for _, _, p in legs):.2f}")
    try:
        prints, books = scan(day, tks, F)
    except FileNotFoundError:
        print("   no episode file")
        continue
    for tk, b in books.items():
        if b:
            print(f"   book {tk[-8:]} nearest {b[1]:+}s: yes_bid {b[2]} no_bid {b[3]} -> yes_ask {None if b[3] is None else round(1-b[3],2)} no_ask {None if b[2] is None else round(1-b[2],2)}")
        else:
            print(f"   book {tk[-8:]}: none recorded")
    for p in prints:
        print("   print", p)


# ---- Part 2: fetch-batch gap between the two legs on the light re-quote (engine/adapters/kalshi.py:415-426, 249-266).
# fetch_light re-quotes the last full universe 100 tickers per GET, in universe order, which _finish sorts by
# -vol24 (kalshi.py:300), not by event; http_workers=2 (config/fund.json). So two legs of one event usually sit
# in different batches. Position in the nearest earlier slow-tick snap approximates position in that universe.
import glob, os  # noqa: E402


def snap_positions(F, tks):
    best = None
    for f in glob.glob("data/snaps/*/*.json.gz"):
        day, hm = f.split("/")[-2], os.path.basename(f)[:4]
        import calendar, time as _t
        ts = calendar.timegm(_t.strptime(day + hm, "%Y-%m-%d%H%M"))
        if ts <= F and (best is None or ts > best[0]):
            best = (ts, f)
    if best is None:
        return None
    ids = [m["id"] for m in json.load(gzip.open(best[1], "rt"))["markets"]]
    return best[1], round(F - best[0]), len(ids), {t[-8:]: (ids.index("K:" + t) if "K:" + t in ids else None) for t in tks}


print("\n== Part 2: light re-quote batch of each leg (pos // 100) in the nearest earlier snap")
for F, day, legs in PAIRS[:2] + PAIRS[3:]:
    r = snap_positions(F, [t for t, _, _ in legs])
    if r:
        f, age, n, pos = r
        print(f"   fill {F}: snap {f} ({age}s before, {n} mkts) pos {pos} batches {[None if p is None else p // 100 for p in pos.values()]}")


# ---- Part 3: how far apart same-event ladder legs sit in the light re-quote, across today's snaps.
# Effective fetch rate on a fast tick is ~6.3 req/s (596 requests / 95 s, P8 notes 12-10 21:49), so a gap of g
# batches is roughly g * 0.16 s between the two legs' quotes.
LADDERS = ("KXBTCD", "KXETHD", "KXBTC-", "KXETH-", "KXINXU", "KXNASDAQ100U", "KXHIGH", "KXLOWT")
print("\n== Part 3: batch gap between same-event ladder legs (pairs within 10 strikes), per snap")
for f in sorted(glob.glob("data/snaps/2026-12-1[01]/*.json.gz"))[-12:]:
    ids = [m["id"][2:] for m in json.load(gzip.open(f, "rt"))["markets"]]
    ev = {}
    for i, t in enumerate(ids):
        if t.startswith(LADDERS):
            ev.setdefault(t.rsplit("-", 1)[0], []).append((t, i // 100))
    gaps = []
    for legs in ev.values():
        legs.sort()
        for a in range(len(legs)):
            for b in range(a + 1, min(len(legs), a + 11)):
                gaps.append(abs(legs[a][1] - legs[b][1]))
    if gaps:
        gaps.sort()
        same = sum(g == 0 for g in gaps) / len(gaps)
        print(f"   {f[-20:]} pairs {len(gaps):5d}  same batch {same:5.1%}  median gap {gaps[len(gaps)//2]:3d}"
              f"  p90 {gaps[int(len(gaps)*.9)]:3d}  max {gaps[-1]:3d} batches (~{gaps[len(gaps)//2]*0.16:.1f}s / {gaps[int(len(gaps)*.9)]*0.16:.1f}s)")
