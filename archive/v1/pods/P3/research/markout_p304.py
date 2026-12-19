"""P3-04 (p3_sibling_maker) fill markout and settlement edge, from the ledger (read-only).

For every P3-04 maker BUY fill (tag "quote"; locks and offers reported separately) it values the bought token
  - at fill: the bot's own logged fair (sibling mid difference at decision time),
  - at +30 m and +60 m: the sibling value in the first engine snapshot at least that long after the fill
    (bracket YES = mid(T_lo) - mid(T_hi), nearest KXBTCD/KXETHD rungs within 5% of the bracket width, both
    rungs <= 5c wide); if the market had closed by then, its settlement outcome instead,
  - at settlement: the outcome from P3-04's own settlement rows (any side of the same market).
Markout = value - fill price, per contract, in the bought token's terms. Positive = the fill was good.
Inference is clustered by SUBJECT (underlying x close): fills inside one ladder share one outcome.

--complete (added 2026-12-10 16:1xZ, PM): also take outcomes from data/meta/settled.json and from
pods/P3/research/p304_exit_outcomes.csv (connector get_market, finalized results). Without it, a market that
P3-04 fully exited through an offer before settlement has no own settlement row and drops out of the
settlement and late-markout legs; offers fill when the price has moved our way, so the default read is
biased against the bot (LESSONS 12-10: fetch outcomes for every closed market in the sample).

Usage: python3 pods/P3/research/markout_p304.py [--since HH:MM] [--complete]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import statistics
import sys

ROOT = "/home/claude/kalshi-capital"
BOT = "P3-04"
SINCE = None
if "--since" in sys.argv:
    hh, mm = sys.argv[sys.argv.index("--since") + 1].split(":")
    SINCE = dt.datetime(2026, 12, 9, int(hh), int(mm), tzinfo=dt.timezone.utc).timestamp()


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M")


def load_snaps():
    out = []
    for f in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
        s = json.load(gzip.open(f))
        lad, br = collections.defaultdict(list), {}
        for m in s["markets"]:
            st = m.get("strike") or {}
            if m.get("series") in ("KXBTCD", "KXETHD") and st.get("type") in ("greater", "greater_or_equal"):
                if m.get("yb") is not None and m.get("ya") is not None:
                    lad[(m["und"], m["close"])].append((float(st["floor"]), m["yb"], m["ya"]))
            elif m.get("series") in ("KXBTC", "KXETH") and st.get("type") == "between":
                br[m["id"]] = m
        out.append((s["ts"], lad, br))
    out.sort(key=lambda r: r[0])
    return out


def sib_value(snap, mid):
    _, lad, br = snap
    m = br.get(mid)
    if m is None:
        return None
    lo, hi = float(m["strike"]["floor"]), float(m["strike"]["cap"])
    tol = 0.05 * (hi - lo)
    rungs = lad.get((m["und"], m["close"])) or []

    def near(x):
        c = [r for r in rungs if abs(r[0] - x) <= tol and r[2] - r[1] <= 0.05 + 1e-9]
        return min(c, key=lambda r: abs(r[0] - x)) if c else None

    L, H = near(lo), near(hi)
    if L is None or H is None or L is H:
        return None
    return (L[1] + L[2]) / 2.0 - (H[1] + H[2]) / 2.0


def main():
    rows = [json.loads(line) for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")) for line in open(f)]
    rows = [r for r in rows if r.get("bot") == BOT]
    outcome = {}                              # market id -> YES outcome
    for r in rows:
        if r.get("tag") == "settlement":
            mid, side = r["inst"][:-2], r["inst"][-1]
            outcome[mid] = r["px"] if side == "Y" else 1.0 - r["px"]
    if "--complete" in sys.argv:
        import csv
        n0 = len(outcome)
        for mid, v in json.load(open(f"{ROOT}/data/meta/settled.json")).items():
            outcome.setdefault(mid, float(v[0]))
        for row in csv.DictReader(open(f"{ROOT}/pods/P3/research/p304_exit_outcomes.csv")):
            if row["result"] in ("yes", "no"):
                outcome.setdefault("K:" + row["market"], 1.0 if row["result"] == "yes" else 0.0)
        print(f"--complete: outcomes {n0} own-settlement + {len(outcome) - n0} from settled.json/connector CSV")
    snaps = load_snaps()
    buys = [r for r in rows if r.get("side") == "buy" and r.get("tag") in ("quote", "lock")]
    if SINCE:
        buys = [r for r in buys if r["ts"] >= SINCE]
    print(f"{BOT}: {len(buys)} buy fills ({sum(r['qty'] for r in buys):.0f} contracts); snapshots {len(snaps)} "
          f"({hm(snaps[0][0])} .. {hm(snaps[-1][0])}); settled markets {len(outcome)}")
    res = []
    for r in buys:
        mid, side = r["inst"][:-2], r["inst"][-1]
        close = None
        for s in snaps:
            if mid in s[2]:
                close = s[2][mid]["close"]
                break
        rec = {"r": r, "mid": mid, "side": side, "q": float(r["qty"]), "px": float(r["px"]),
               "subj": mid.split("-")[0] + "-" + mid.split("-")[1], "edge": None, "m30": None, "m60": None, "set": None}
        tok = (lambda y: y) if side == "Y" else (lambda y: 1.0 - y)
        if r.get("fair") is not None and r.get("tag") == "quote":
            rec["edge"] = tok(float(r["fair"])) - rec["px"]
        for key, lag in (("m30", 1800), ("m60", 3600)):
            t = r["ts"] + lag
            if close is not None and t >= close:
                if mid in outcome:
                    rec[key] = tok(outcome[mid]) - rec["px"]
                continue
            s = next((s for s in snaps if s[0] >= t), None)
            if s is not None:
                v = sib_value(s, mid)
                if v is not None:
                    rec[key] = tok(v) - rec["px"]
        if mid in outcome:
            rec["set"] = tok(outcome[mid]) - rec["px"]
        res.append(rec)

    def summ(label, recs, key):
        xs = [(x[key], x["q"], x["subj"]) for x in recs if x[key] is not None]
        if not xs:
            print(f"  {label:<26} n=0")
            return
        q = sum(w for _, w, _ in xs)
        mean = sum(v * w for v, w, _ in xs) / q
        cl = collections.defaultdict(lambda: [0.0, 0.0])
        for v, w, s in xs:
            cl[s][0] += v * w
            cl[s][1] += w
        cm = [a / b for a, b in cl.values()]
        se = statistics.pstdev(cm) / math.sqrt(len(cm)) if len(cm) > 1 else float("nan")
        cmean = statistics.mean(cm)
        neg = sum(1 for v, _, _ in xs if v < 0)
        print(f"  {label:<26} fills {len(xs):>3} contracts {q:>6.0f}  qty-wtd {100 * mean:+6.2f}c  "
              f"subject-mean {100 * cmean:+6.2f}c (SE {100 * se:.2f}c, t {cmean / se if se else float('nan'):+.2f}, "
              f"{len(cm)} subjects)  neg {neg}/{len(xs)}  $ {sum(v * w for v, w, _ in xs):+.2f}")

    for tag in ("quote", "lock"):
        recs = [x for x in res if x["r"]["tag"] == tag]
        print(f"\n[{tag}] {len(recs)} fills")
        for key, lab in (("edge", "edge at fill (logged)"), ("m30", "markout +30m"), ("m60", "markout +60m"),
                         ("set", "settlement (outcome-px)")):
            summ(lab, recs, key)

    q = [x for x in res if x["r"]["tag"] == "quote"]
    print("\n[quote] by side and price band (settlement edge, qty-weighted)")
    for side in ("Y", "N"):
        for lo, hi in ((0, .2), (.2, .5), (.5, .8), (.8, 1.01)):
            recs = [x for x in q if x["side"] == side and lo <= x["px"] < hi]
            summ(f"{side} px {lo:.1f}-{hi:.1f}", recs, "set")
    print("\n[quote] by fill hour (UTC), settlement and +30m markout")
    for h0 in range(0, 24, 4):
        recs = [x for x in q if h0 <= dt.datetime.fromtimestamp(x["r"]["ts"], dt.timezone.utc).hour < h0 + 4]
        summ(f"{h0:02d}-{h0 + 4:02d}Z settle", recs, "set")
        summ(f"{h0:02d}-{h0 + 4:02d}Z +30m", recs, "m30")
    print("\n[quote] by minutes to close at fill")
    for lo, hi in ((0, 30), (30, 60), (60, 180), (180, 100000)):
        recs = []
        for x in q:
            c = next((s[2][x["mid"]]["close"] for s in snaps if x["mid"] in s[2]), None)
            if c is not None and lo <= (c - x["r"]["ts"]) / 60 < hi:
                recs.append(x)
        summ(f"{lo}-{hi} min settle", recs, "set")
        summ(f"{lo}-{hi} min +30m", recs, "m30")


if __name__ == "__main__":
    main()
