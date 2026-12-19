"""P3-06 fill-conditional markout (read-only). The 12-11 LESSONS line: a favourite-side maker fill is a selected
sample, and fund-wide its hit rate runs below the price paid (456 non-lock contracts @0.927 paid 0.862). P3-06 is
the purest favourite-side maker in the fund (NO bids at 0.89-0.97), so it is the bot this question decides.

For every P3-06 NO buy fill: the NO mid (1 - YES mid, two-sided books only) in the last engine snapshot BEFORE the
fill (pre), and in the first snapshot at least +30 m / +60 m / +120 m after it; then the latest snapshot that is
still before the market's close (no look-ahead past what the ledger holds), and the settlement payout from the
engine's own settle fills. Markout = NO value - price paid, in cents per contract.

Subject = underlying x close (the tail brackets of one ladder move together). Reported per fill, contract-weighted
and subject-mean (the pre-registered metric, as with P3-04). A fill whose pre mid is BELOW the price paid was
picked off on the way down (YES rising into the bid): that share is the selection signature.

Usage: python3 pods/P3/research/markout_p306.py
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import statistics

ROOT = "/home/claude/kalshi-capital"
BOT = "P3-06"


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M")


def load_snaps(ids):
    out = []
    for f in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
        s = json.load(gzip.open(f))
        row = {}
        for m in s["markets"]:
            if m["id"] in ids:
                row[m["id"]] = m
        out.append((s["ts"], row))
    out.sort(key=lambda r: r[0])
    return out


def no_mid(m):
    if m is None or m.get("yb") is None or m.get("ya") is None:
        return None
    return 1.0 - (m["yb"] + m["ya"]) / 2.0


def subject(mid):
    ev = mid.split(":")[1].rsplit("-", 1)[0]          # KXBTC-26DEC0917
    ser, tail = ev.split("-", 1)
    und = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH",
           "KXINX": "SPX", "KXNASDAQ100": "NDX"}.get(ser, ser)
    return f"{und}@{tail}"


def tstat(xs):
    if len(xs) < 2:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else float("nan")


def main():
    rows = []
    for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") == BOT:
                rows.append(r)
    buys = [r for r in rows if r["side"] == "buy"]
    settle = {r["inst"]: r["px"] for r in rows if r["side"] == "settle"}
    ids = {r["inst"].rsplit(":", 1)[0] for r in buys}
    snaps = load_snaps(ids)
    print(f"{BOT}: {len(buys)} buy fills ({sum(r['qty'] for r in buys):.0f} contracts) on {len(ids)} markets; "
          f"snapshots {len(snaps)} ({hm(snaps[0][0])} .. {hm(snaps[-1][0])}); settled markets {len(settle)}\n")
    H = [("pre", None), ("+30m", 1800), ("+60m", 3600), ("+120m", 7200)]
    print(f"{'fill':11} {'market':36} {'qty':>4} {'px':>5} " + " ".join(f"{h:>6}" for h, _ in H)
          + f" {'last':>6} {'settle':>6}")
    per = collections.defaultdict(list)     # horizon -> [(subject, qty, markout_c)]
    for r in sorted(buys, key=lambda r: r["ts"]):
        mid = r["inst"].rsplit(":", 1)[0]
        close = next((s[1][mid]["close"] for s in snaps if mid in s[1]), None)
        vals = {}
        before = [s for s in snaps if s[0] < r["ts"]]
        vals["pre"] = no_mid(before[-1][1].get(mid)) if before else None
        for h, d in H[1:]:
            s = next((s for s in snaps if s[0] >= r["ts"] + d and (close is None or s[0] < close)), None)
            vals[h] = no_mid(s[1].get(mid)) if s else None
        live = [s for s in snaps if s[0] > r["ts"] and (close is None or s[0] < close) and no_mid(s[1].get(mid))]
        vals["last"] = no_mid(live[-1][1].get(mid)) if live else None
        vals["settle"] = settle.get(r["inst"])
        sub = subject(r["inst"])
        cells = []
        for h in [h for h, _ in H] + ["last", "settle"]:
            v = vals.get(h)
            if v is None:
                cells.append(f"{'—':>6}")
                continue
            mk = (v - r["px"]) * 100
            cells.append(f"{mk:+6.1f}")
            per[h].append((sub, r["qty"], mk))
        print(f"{hm(r['ts']):11} {mid[2:]:36} {r['qty']:4.0f} {r['px']:5.2f} " + " ".join(cells))
    print("\nmarkout = NO value - price paid, cents/contract (pre = before the fill: < 0 means bought above the mid)")
    print(f"{'horizon':8} {'fills':>5} {'subj':>4} {'per-fill':>8} {'qty-wt':>7} {'subj-mean':>9} {'t(subj)':>7} "
          f"{'share<0':>7}")
    for h in [h for h, _ in H] + ["last", "settle"]:
        xs = per[h]
        if not xs:
            continue
        bys = collections.defaultdict(list)
        for s, q, m in xs:
            bys[s].append((q, m))
        smeans = [sum(q * m for q, m in v) / sum(q for q, m in v) for v in bys.values()]
        qw = sum(q * m for _, q, m in xs) / sum(q for _, q, m in xs)
        neg = sum(1 for _, _, m in xs if m < -1e-9) / len(xs)
        print(f"{h:8} {len(xs):5d} {len(bys):4d} {statistics.mean(m for *_, m in xs):+8.2f} {qw:+7.2f} "
              f"{statistics.mean(smeans):+9.2f} {tstat(smeans):+7.2f} {neg:7.0%}")


if __name__ == "__main__":
    main()
