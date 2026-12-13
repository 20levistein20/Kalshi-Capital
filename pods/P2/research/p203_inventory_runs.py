"""P2-03 inventory-run audit: does a repeat same-side fill on the same strike (inventory building one way) carry worse
markouts than a first fill? READ-ONLY, no look-ahead in the classification (a fill's label uses only earlier fills).

Trigger: 2026-12-13 CCL HOLL. P2-03 bought NO 1+2+1+1+15 = 20 ct at 0.42-0.44 between 16:28Z and 18:27Z, never a YES
fill; by 19:50Z the book was YES 71/74 (NO bid 0.26). KMX MAXC did the same (NO 1+15+2 = 33 ct at 0.60-0.67).

For each P2-03 maker buy (tag mm-mention):
  * run position k = 1 + number of earlier P2-03 fills on the SAME strike and SAME side since the last opposite-side fill
    (k=1 is a "first" fill; k>=2 is "repeat": the quote is being hit again on the side it already holds);
  * h60 / h180 markout = filled-side mid in the first snapshot >= fill + 60 / 180 min, minus px (cents);
  * end value = settlement payout if a settlement row exists, else the filled-side mid in the latest snapshot listing
    the market (labelled MARK). The end P&L per contract is end value - px.
Contract-weighted means. Small, event-correlated sample: a monitor, not a proof.
Usage: python3 pods/P2/research/p203_inventory_runs.py
"""
import collections
import datetime
import glob
import gzip
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BOT = "P2-03"


def load_fills():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl"))):
        for line in open(f):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def load_snaps(ids):
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f) as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        out.append((d["ts"], {m["id"]: m for m in d.get("markets", []) if m.get("id") in ids}))
    out.sort(key=lambda s: s[0])
    return out


def side_mid(m, side):
    if not m or m.get("yb") is None or m.get("ya") is None:
        return None
    ym = (m["yb"] + m["ya"]) / 2.0
    return ym if side == "Y" else 1.0 - ym


def main():
    rows = load_fills()
    yes_res = {}
    for r in rows:
        if r.get("side") == "settle":
            mid, s = r["inst"].rsplit(":", 1)
            yes_res[mid] = r["px"] if s == "Y" else 1.0 - r["px"]
    buys = [r for r in rows if r.get("bot") == BOT and r.get("side") == "buy"]
    buys.sort(key=lambda r: r["ts"])
    ids = {r["inst"].rsplit(":", 1)[0] for r in buys}
    snaps = load_snaps(ids)

    run = {}  # market -> (side, k)
    out = []
    for r in buys:
        mid, side = r["inst"].rsplit(":", 1)
        prev = run.get(mid)
        k = prev[1] + 1 if prev and prev[0] == side else 1
        run[mid] = (side, k)
        rec = {"t": r["ts"], "mid": mid, "side": side, "q": r["qty"], "px": r["px"], "k": k, "fair": r.get("fair")}
        for h in (60, 180):
            m = next((ms.get(mid) for ts, ms in snaps if ts >= r["ts"] + h * 60 and ms.get(mid)), None)
            v = side_mid(m, side)
            rec["h%d" % h] = None if v is None else 100.0 * (v - r["px"])
        if mid in yes_res:
            y = yes_res[mid]
            rec["end"], rec["src"] = (y if side == "Y" else 1.0 - y), "SETTLED"
        else:
            last = next((ms.get(mid) for ts, ms in reversed(snaps) if ms.get(mid)), None)
            v = side_mid(last, side)
            rec["end"], rec["src"] = v, "MARK"
        out.append(rec)

    def agg(sel, key):
        num = sum(x["q"] * x[key] for x in sel if x.get(key) is not None)
        den = sum(x["q"] for x in sel if x.get(key) is not None)
        n = sum(1 for x in sel if x.get(key) is not None)
        return (num / den if den else float("nan")), den, n

    print("P2-03 maker buys: %d fills, %d contracts, %d strikes" % (len(out), sum(x["q"] for x in out), len(ids)))
    for x in out:
        x["endc"] = None if x["end"] is None else 100.0 * (x["end"] - x["px"])
    groups = collections.OrderedDict([
        ("first (k=1)", [x for x in out if x["k"] == 1]),
        ("repeat (k>=2)", [x for x in out if x["k"] >= 2]),
        ("repeat (k>=3)", [x for x in out if x["k"] >= 3]),
    ])
    print("%-15s %18s %18s %26s" % ("group", "h60 c (ct, n)", "h180 c (ct, n)", "end c (ct, n) [settled n]"))
    for g, sel in groups.items():
        a, b, c = agg(sel, "h60"), agg(sel, "h180"), agg(sel, "endc")
        ns = sum(1 for x in sel if x["src"] == "SETTLED")
        print("%-15s %7.2f (%4d,%3d) %7.2f (%4d,%3d) %9.2f (%4d,%3d) [%d]" % (g, a[0], a[1], a[2], b[0], b[1], b[2],
                                                                          c[0], c[1], c[2], ns))
    # dollars at stake: end P&L of repeat fills vs first fills
    for g, sel in groups.items():
        d = sum(x["q"] * (x["end"] - x["px"]) for x in sel if x["end"] is not None)
        print("  %-15s end P&L $%+.2f" % (g, d))
    print("\nruns of length >= 3 (strike, side, fills, contracts, avg px, end, src):")
    byrun = collections.defaultdict(list)
    rid = {}
    for x in out:
        if x["k"] == 1:
            rid[x["mid"]] = rid.get(x["mid"], 0) + 1
        byrun[(x["mid"], rid[x["mid"]])].append(x)
    for (mid, n), xs in byrun.items():
        if len(xs) >= 3:
            q = sum(x["q"] for x in xs)
            ap = sum(x["q"] * x["px"] for x in xs) / q
            t0 = datetime.datetime.fromtimestamp(xs[0]["t"], datetime.timezone.utc).strftime("%m-%d %H:%MZ")
            print("  %-42s %s k=%d %3d ct avg %.3f end %s %s from %s" % (mid.split(":", 1)[1], xs[0]["side"], len(xs), q,
                                                                     ap, "%.2f" % xs[-1]["end"] if xs[-1]["end"] is not None else "-",
                                                                     xs[-1]["src"], t0))


if __name__ == "__main__":
    main()
