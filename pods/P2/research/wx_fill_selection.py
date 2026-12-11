"""Fill-selection audit of every MAKER BUY on daily weather ladders (KXHIGH*/KXLOW*), fund-wide. READ-ONLY.

Applies the CRO's 2026-12-11 P8-08 lesson ("a favourite-side maker fill is a selected sample, its hit rate runs below
the price paid") to the weather makers, P2-06 above all (shoulder NO bids at 0.82-0.87, fair = price + an assumed 1.9%).

For each fill: side price bucket, UTC fill hour bucket, h60 markout (side mid in the first snapshot >= fill + 60 min,
minus px, cents), and the outcome:
  * SETTLED  = a settlement row for that market in data/fills (any bot), converted to the filled side;
  * BOOK     = no settlement row yet, but the latest snapshot that lists the market shows the book decided
               (YES bid >= 0.97 or YES ask <= 0.03): provisional, labelled as such;
  * OPEN     = neither.
Paid rate = contract-weighted share of filled contracts whose side won; compare with the mean price paid.
Model-run window ("MR"): fills at 00-03Z or 12-15Z, the hours when 00Z/12Z guidance lands; the rest is "off".
Small, settled-and-provisional, event-correlated sample: this is a monitor, not a proof.
Usage: python3 pods/P2/research/wx_fill_selection.py
"""
import collections
import datetime
import glob
import gzip
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WX = ("KXHIGH", "KXLOW")


def is_wx(inst):
    t = inst.split(":", 2)[1]
    return t.startswith(WX)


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


def bucket_px(p):
    return "<0.50" if p < 0.5 else ("0.50-0.75" if p < 0.75 else ">=0.75")


def bucket_hr(ts):
    h = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).hour
    return "MR" if (0 <= h < 3 or 12 <= h < 15) else "off"


def main():
    rows = load_fills()
    buys = [r for r in rows if r["side"] == "buy" and r.get("maker") and is_wx(r["inst"])]
    yes_res = {}
    for r in rows:
        if r["side"] == "settle" and is_wx(r["inst"]):
            mid, s = r["inst"].rsplit(":", 1)
            yes_res[mid] = r["px"] if s == "Y" else 1.0 - r["px"]
    ids = {r["inst"].rsplit(":", 1)[0] for r in buys}
    snaps = load_snaps(ids)
    last_seen = {}
    for ts, ms in snaps:
        for k, m in ms.items():
            last_seen[k] = m
    out = []
    for r in buys:
        mid, s = r["inst"].rsplit(":", 1)
        src, won = "OPEN", None
        if mid in yes_res:
            y = yes_res[mid]
            src, won = "SETTLED", (y if s == "Y" else 1.0 - y)
        else:
            m = last_seen.get(mid)
            if m is not None:
                yb, ya = m.get("yb"), m.get("ya")
                if yb is not None and yb >= 0.97:
                    src, won = "BOOK", (1.0 if s == "Y" else 0.0)
                elif ya is not None and ya <= 0.03:
                    src, won = "BOOK", (0.0 if s == "Y" else 1.0)
        h60 = None
        for ts, ms in snaps:
            if ts >= r["ts"] + 3600:
                m = ms.get(mid)
                if m and m.get("yb") is not None and m.get("ya") is not None:
                    ym = (m["yb"] + m["ya"]) / 2.0
                    h60 = 100.0 * ((ym if s == "Y" else 1.0 - ym) - r["px"])
                break
        out.append(dict(bot=r["bot"], inst=r["inst"][2:], qty=r["qty"], px=r["px"], pb=bucket_px(r["px"]),
                        hb=bucket_hr(r["ts"]), src=src, won=won, h60=h60,
                        when=datetime.datetime.fromtimestamp(r["ts"], datetime.timezone.utc).strftime("%m-%d %H:%MZ")))

    def summ(label, xs):
        q = sum(x["qty"] for x in xs)
        dec = [x for x in xs if x["won"] is not None]
        qd = sum(x["qty"] for x in dec)
        px = sum(x["px"] * x["qty"] for x in dec) / qd if qd else None
        paid = sum(x["won"] * x["qty"] for x in dec) / qd if qd else None
        pnl = sum((x["won"] - x["px"]) * x["qty"] for x in dec)
        hm = [x for x in xs if x["h60"] is not None]
        qh = sum(x["qty"] for x in hm)
        h60 = sum(x["h60"] * x["qty"] for x in hm) / qh if qh else None
        f = lambda v, d=3: "-" if v is None else ("%.*f" % (d, v))
        print("%-28s fills %3d  ct %5.0f | decided ct %5.0f  px %s  paid %s  gap %s c  pnl $%7.2f | h60 %s c (ct %.0f)"
              % (label, len(xs), q, qd, f(px), f(paid), f(None if px is None else 100 * (paid - px), 1), pnl,
                 f(h60, 2), qh))

    print("== weather maker buys, fund-wide: %d fills, %d decided (%d settled, %d book-decided provisional)" % (
        len(out), sum(x["won"] is not None for x in out), sum(x["src"] == "SETTLED" for x in out),
        sum(x["src"] == "BOOK" for x in out)))
    summ("ALL", out)
    for pb in ("<0.50", "0.50-0.75", ">=0.75"):
        summ("px " + pb, [x for x in out if x["pb"] == pb])
    for hb in ("MR", "off"):
        summ("hour " + hb, [x for x in out if x["hb"] == hb])
    for pb in ("<0.50", "0.50-0.75", ">=0.75"):
        for hb in ("MR", "off"):
            summ("px %s x %s" % (pb, hb), [x for x in out if x["pb"] == pb and x["hb"] == hb])
    for b in sorted({x["bot"] for x in out}):
        summ("bot " + b, [x for x in out if x["bot"] == b])
    print("\n== favourite side (px >= 0.75), every fill")
    for x in sorted((x for x in out if x["pb"] == ">=0.75"), key=lambda x: x["when"]):
        print("  %s %-6s %-30s %3.0f @%.2f %-3s %-7s won=%s h60=%s" % (
            x["when"], x["bot"], x["inst"], x["qty"], x["px"], x["hb"], x["src"], x["won"],
            "-" if x["h60"] is None else "%.1f" % x["h60"]))


if __name__ == "__main__":
    main()
