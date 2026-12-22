"""LADDERFAIR-104 evidence: every number in research/ideas/LADDERFAIR-104.md comes from one of these commands.
Read-only on data/ (the ledger); runs strategies through the real engine in a temporary sandbox (like
scripts/backtest.py). Evaluation code only: it uses what happened after the frames (the settled daily), so it is
never a strategy input.

  python3 research/notes/ladderfair104_evidence.py centre            # ladder centre vs the perp ref, 12-21 daily
  python3 research/notes/ladderfair104_evidence.py close-check       # `close` per series vs the settle (rule text)
  python3 research/notes/ladderfair104_evidence.py replay <file> [--params JSON] [--quiet]
  python3 research/notes/ladderfair104_evidence.py reprice live      # live P1-03 buys re-priced at the settle clock
  python3 research/notes/ladderfair104_evidence.py reprice replay <file> [--params JSON]
  python3 research/notes/ladderfair104_evidence.py vols <file> [--params JSON]   # entries re-priced at fixed vols
  python3 research/notes/ladderfair104_evidence.py implied           # ladder-implied vol on the settle clock
"""
import argparse
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import pathlib
import re
import shutil
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from engine.sdk import prob_above, YEAR_S  # noqa: E402

DAY = "26DEC2118"            # evaluation only: the 12-21 KXWTI daily event code
SETTLED_AT = 81.49           # evaluation only: that daily settled in [81.49, 81.99) (data/meta/settled.json)
SETTLE_LAG = 14400.0
fmt = lambda ts, f="%H:%MZ": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime(f)  # noqa: E731


def load_snaps():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p)))
        except (OSError, ValueError):
            pass
    return out


def centre(snaps):
    print("frame  ladder-centre  perp-ref  ref-minus-centre")
    pre = []
    for d in snaps:
        if fmt(d["ts"], "%Y-%m-%d") != "2026-12-21":
            continue
        ms = [m for m in d["markets"] if m["series"] == "KXWTI" and DAY in m["id"] and m.get("yb") is not None and m.get("ya") is not None]
        pts = sorted((m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in ms)
        c = None
        for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
            if p0 >= 0.5 >= p1 and p0 > p1:
                c = k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
                break
        q = d["perps"].get("P:KXWTIFUTURE") or {}
        ref = q["ref"] / q["cs"] if q.get("ref") else None
        diff = None if (c is None or ref is None) else ref - c
        print(fmt(d["ts"]), "n=%d" % len(pts), None if c is None else round(c, 3), None if ref is None else round(ref, 3), None if diff is None else round(diff, 3))
        if diff is not None and d["ts"] <= dt.datetime(2026, 12, 21, 19, 15, tzinfo=dt.timezone.utc).timestamp():
            pre.append(abs(diff))
    print("frames up to 19:12Z with a centre:", len(pre), "mean |ref-centre| %.3f median %.3f max %.3f" % (statistics.mean(pre), statistics.median(pre), max(pre)))
    print("81.49 rung mid per frame (yb+ya)/2:")
    for d in snaps:
        if fmt(d["ts"], "%Y-%m-%d") == "2026-12-21" and "18:42Z" <= fmt(d["ts"]) <= "21:16Z":
            for m in d["markets"]:
                if m["series"] == "KXWTI" and DAY in m["id"] and m["strike"]["floor"] == 81.49 and m.get("yb") is not None and m.get("ya") is not None:
                    q = d["perps"].get("P:KXWTIFUTURE") or {}
                    print("  ", fmt(d["ts"]), "mid", round((m["yb"] + m["ya"]) / 2, 3), "perp ref", round(q["ref"] / q["cs"], 3))


def close_check(snaps):
    seen = {}
    for d in snaps:
        for m in d["markets"]:
            if m["series"] in ("KXWTI", "KXWTIW", "KXWTIDIRY", "KXWTIMAX", "KXWTIMIN"):
                seen.setdefault((m["series"], m["id"].split("-")[1], (m.get("strike") or {}).get("type")), set()).add(m["close"])
    for k, v in sorted(seen.items()):
        print(k, [fmt(c, "%Y-%m-%d %H:%MZ") for c in sorted(v)])
    rules = json.load(open(ROOT / "data" / "meta" / "rules.json"))
    shown = set()
    for k, v in rules.items():
        s = re.match(r"K:(KX[A-Z]+)-", k)
        if s and s.group(1) in ("KXWTI", "KXWTIW", "KXWTIDIRY") and s.group(1) not in shown:
            shown.add(s.group(1))
            print(s.group(1), "rule text:", v)


def run_replay(path, params, alloc=10000.0):
    import backtest as B
    from engine.runner import run_tick
    from engine.store import read_lines
    modname, cls = B._load(path)
    snaps = B.ledger_snaps(str(ROOT / "data"), 14)
    tmp = B._sandbox(modname, cls.POD, params, alloc)
    rows = []
    try:
        for s in snaps:
            run_tick(tmp / "root", tmp / "data", now=s["ts"], snapshot=s, build_site=False, record=False)
            acc = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
            mem = acc.get("mem") or {}
            rows.append({"ts": s["ts"], "last": dict(mem.get("last") or {}), "next": mem.get("next_settle_min"), "memsize": len(json.dumps(mem))})
        fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
        fills = [f for f in fills if f.get("bot") == "BT-1"]
        acc = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return snaps, rows, fills, acc


def replay(path, params, quiet):
    snaps, rows, fills, A = run_replay(path, params)
    print("file", path, "params", params, "frames", len(snaps), fmt(snaps[0]["ts"], "%Y-%m-%d %H:%MZ"), "->", fmt(snaps[-1]["ts"], "%Y-%m-%d %H:%MZ"))
    byday = collections.OrderedDict()
    for r in rows:
        c = byday.setdefault(fmt(r["ts"], "%Y-%m-%d"), collections.Counter())
        c["frames"] += 1
        for k, v in r["last"].items():
            c[k] += v
    for d, c in byday.items():
        print(d, dict(c))
    lad = [f for f in fills if f["side"] == "buy" and not f.get("perp")]
    sells = [f for f in fills if f["side"] == "sell" and not f.get("perp")]
    perp = [f for f in fills if f.get("perp")]
    print("ladder buys", len(lad), "lots", sum(f["qty"] for f in lad), "ladder sells", len(sells), "perp fills", len(perp))
    for d in byday:
        print(d, "ladder buy fills", sum(1 for f in lad if fmt(f["ts"], "%Y-%m-%d") == d), "lots", sum(f["qty"] for f in lad if fmt(f["ts"], "%Y-%m-%d") == d))
    settle = dt.datetime(2026, 12, 21, 19, 30, tzinfo=dt.timezone.utc).timestamp()
    on_day = [f for f in lad if DAY in f["inst"]]
    print("12-21 daily buys: in the last 60 min before the 19:30Z settle:", sum(1 for f in on_day if 0 < settle - f["ts"] < 3600),
          "lots", sum(f["qty"] for f in on_day if 0 < settle - f["ts"] < 3600), "| after the settle:", sum(1 for f in on_day if f["ts"] >= settle),
          "lots", sum(f["qty"] for f in on_day if f["ts"] >= settle), "| earliest-to-latest minutes before settle:",
          (min(round((settle - f["ts"]) / 60) for f in on_day), max(round((settle - f["ts"]) / 60) for f in on_day)) if on_day else None)
    first_meas = next((r["ts"] for r in rows if r["last"].get("vol_measured")), None)
    if first_meas:
        pre = [f for f in lad if f["ts"] < first_meas]
        print("first frame on measured vol (>= 12 active bars):", fmt(first_meas), "| ladder buys before it (0.32 fallback vol):", len(pre), "lots", sum(f["qty"] for f in pre),
              "| after it:", len(lad) - len(pre), "lots", sum(f["qty"] for f in lad) - sum(f["qty"] for f in pre))
    if not quiet:
        for f in lad:
            print("BUY ", fmt(f["ts"]), f["inst"], f["qty"], f["px"], "fair", f.get("fair"), "edge", round(f.get("edge", 0), 4))
        for f in sells:
            print("SELL", fmt(f["ts"]), f["inst"], f["qty"], f["px"], f.get("tag"))
    pos = A.get("pos", {})
    print("max memory json bytes", max(r["memsize"] for r in rows), "| open ladder positions at end", len(pos), "| open perp", len(A.get("perp") or {}))
    wq = sum(f["qty"] for f in lad)
    print("cash", round(A["cash"], 2), "on start", A.get("start"), "| ladder buys qty-weighted logged edge", round(sum(f.get("edge", 0) * f["qty"] for f in lad) / max(wq, 1), 4),
          "| fees all", round(sum(f["fee"] for f in fills), 2), "fees on buys", round(sum(f["fee"] for f in lad), 2), "| rej", A.get("rej"), "last_error", A.get("last_error"))
    return fills


def _mix(spot, K, t, vol, u=0.15):
    return 0.5 * (prob_above(spot, K, t, vol * (1 - u)) + prob_above(spot, K, t, vol * (1 + u)))


def _solve(spot, K, t, fair):
    if not (0.012 < fair < 0.988):
        return None
    grid = [0.03 + 0.002 * i for i in range(1500)]
    v = min(grid, key=lambda x: abs(_mix(spot, K, t, x) - fair))
    return v if abs(_mix(spot, K, t, v) - fair) < 2e-3 else None


def reprice(fills, snaps, label):
    pts = [(d["ts"], (d["perps"].get("P:KXWTIFUTURE") or {})) for d in snaps]
    keep = [(ts, q["ref"] / q["cs"], {m["id"]: m for m in d["markets"]}) for (ts, q), d in zip(pts, snaps) if q.get("ref")]
    tl = [k[0] for k in keep]
    tot_old = tot_new = 0.0
    n = lots = skipped = 0
    for f in fills:
        m = re.match(r"K:KXWTI-" + DAY + r"-T([0-9.]+):([YN])", f["inst"])
        if not m or f["side"] != "buy" or f.get("perp"):
            continue
        K, side = float(m.group(1)), m.group(2)
        i = bisect.bisect_left(tl, f["ts"] - 5)
        if i >= len(keep):
            continue
        ts, spot, mk = keep[i]
        mm = mk.get(f["inst"][:-2])
        if not mm:
            continue
        t_close = (mm["close"] - f["ts"]) / YEAR_S
        t_settle = max((mm["close"] - SETTLE_LAG - f["ts"]) / YEAR_S, 60.0 / YEAR_S)
        v = _solve(spot, K, t_close, f["fair"]) if t_close > 0 else None
        if v is None:
            skipped += 1
            continue
        fy2 = min(0.99, max(0.01, _mix(spot, K, t_settle, v)))
        old = ((f["fair"] if side == "Y" else 1 - f["fair"]) - f["px"]) * f["qty"]
        new = ((fy2 if side == "Y" else 1 - fy2) - f["px"]) * f["qty"]
        tot_old += old
        tot_new += new
        n += 1
        lots += f["qty"]
        print("  ", fmt(f["ts"]), K, side, f["qty"], f["px"], "yes-fair m1 clock", round(f["fair"], 3), "settle clock", round(fy2, 3), "vol back-solved", round(v, 3), "edge $", round(old, 2), "->", round(new, 2),
              "min to settle", round((mm["close"] - SETTLE_LAG - f["ts"]) / 60))
    print(label, "buys re-priced", n, "lots", lots, "skipped", skipped, "| logged edge $ on the close clock", round(tot_old, 2), "-> on the settle clock", round(tot_new, 2))


def vols(fills, snaps):
    c = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))["candles"]["KXWTIFUTURE"]
    cut = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc).timestamp()
    rows = [r for r in c if r[0] < cut and r[4]]
    rvs = {}
    for days in (7, 14, 30):
        rs = [x for x in rows if x[0] >= cut - days * 86400]
        acc = span = 0
        for a, b in zip(rs, rs[1:]):
            if b[0] - a[0] != 3600 or a[4] == b[4]:
                continue
            acc += math.log(b[4] / a[4]) ** 2
            span += 3600
        rvs[days] = math.sqrt(acc / span * YEAR_S)
        print("trailing active-hour realised vol, hourly candles to 12-21 00:00Z,", days, "d:", round(rvs[days], 3))
    keep = [(d["ts"], d["perps"]["P:KXWTIFUTURE"]["ref"] / d["perps"]["P:KXWTIFUTURE"]["cs"], {m["id"]: m for m in d["markets"]}) for d in snaps if (d["perps"].get("P:KXWTIFUTURE") or {}).get("ref")]
    tl = [k[0] for k in keep]
    buys = [f for f in fills if f["side"] == "buy" and not f.get("perp")]
    res = {v: 0.0 for v in (0.25, round(rvs[7], 3), round(rvs[14], 3), round(rvs[30], 3))}
    logged = 0.0
    for f in buys:
        m = re.match(r"K:KXWTI-" + DAY + r"-T([0-9.]+):([YN])", f["inst"])
        K, side = float(m.group(1)), m.group(2)
        ts, spot, mk = keep[bisect.bisect_left(tl, f["ts"] - 5)]
        t = max((mk[f["inst"][:-2]]["close"] - SETTLE_LAG - f["ts"]) / YEAR_S, 60.0 / YEAR_S)
        logged += ((f["fair"] if side == "Y" else 1 - f["fair"]) - f["px"]) * f["qty"]
        for v in res:
            fy = min(0.99, max(0.01, _mix(spot, K, t, v)))
            res[v] += ((fy if side == "Y" else 1 - fy) - f["px"]) * f["qty"]
    print("buys", len(buys), "lots", sum(f["qty"] for f in buys), "logged edge $", round(logged, 2), "| the same lots at a fixed vol -> edge $:", {k: round(v, 2) for k, v in res.items()})


def implied(snaps):
    grid = [0.05 + 0.005 * i for i in range(200)]
    out = []
    for d in snaps:
        if fmt(d["ts"], "%Y-%m-%d") != "2026-12-21":
            continue
        q = d["perps"].get("P:KXWTIFUTURE") or {}
        if not q.get("ref") or not q.get("open"):
            continue
        spot = q["ref"] / q["cs"]
        vs = []
        for m in d["markets"]:
            if m["series"] != "KXWTI" or DAY not in m["id"] or m.get("yb") is None or m.get("ya") is None:
                continue
            mid = (m["yb"] + m["ya"]) / 2
            t = (m["close"] - SETTLE_LAG - d["ts"]) / YEAR_S
            if t * YEAR_S < 5400 or not (0.15 <= mid <= 0.85):
                continue
            K = m["strike"]["floor"]
            best = min(grid, key=lambda v: abs(prob_above(spot, K, t, v) - mid))
            if abs(prob_above(spot, K, t, best) - mid) < 0.01:
                vs.append(best)
        if vs:
            out.append((fmt(d["ts"]), round(statistics.median(vs), 3), len(vs)))
    print(out)
    print("per-frame median implied vol on the settle clock (rungs with mid in [0.15, 0.85], >= 90 min to settle): median %.3f min %.3f max %.3f over %d frames" % (
        statistics.median(x[1] for x in out), min(x[1] for x in out), max(x[1] for x in out), len(out)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["centre", "close-check", "replay", "reprice", "vols", "implied"])
    ap.add_argument("arg", nargs="*")
    ap.add_argument("--params")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    params = json.loads(a.params) if a.params else None
    snaps = load_snaps()
    if a.cmd == "centre":
        centre(snaps)
    elif a.cmd == "close-check":
        close_check(snaps)
    elif a.cmd == "replay":
        replay(a.arg[0], params, a.quiet)
    elif a.cmd == "reprice":
        if a.arg[0] == "live":
            fills = []
            for p in sorted(glob.glob(str(ROOT / "data" / "fills" / "*.jsonl"))):
                for line in open(p):
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    if x.get("bot") == "P1-03":
                        fills.append(x)
            reprice(fills, snaps, "live P1-03")
        else:
            _, _, fills, _ = run_replay(a.arg[1], params)
            reprice(fills, snaps, "replay of " + a.arg[1])
    elif a.cmd == "vols":
        _, _, fills, _ = run_replay(a.arg[0], params)
        vols(fills, snaps)
    elif a.cmd == "implied":
        implied(snaps)


if __name__ == "__main__":
    main()
