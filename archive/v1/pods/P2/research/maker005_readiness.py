"""MAKER-005 (KXNCAAWBGAME pre-tip maker) replay-readiness census. Read-only over data/snaps and data/meta/settled.json.

The idea's seat test needs a replay over snaps that cover 12:00 ET -> tip on >= 5 game days and Kalshi results for
>= 100 games. This counts, per tip date (ET), the games whose tip (close - 48 h, the idea's rule) falls on that date,
whether the snap archive covers 12:00 ET -> tip with no gap > 60 min, whether both legs were in the last snap <= 1 h
before tip (the markout reference), and whether a result is known:
  official = data/meta/settled.json (engine's store; only markets the fund touched),
  proxy    = a leg seen at last >= 0.97 (or yb >= 0.97) after tip in the snaps; NOT a Kalshi result, readiness only.
Usage: python3 pods/P2/research/maker005_readiness.py
"""
import collections
import glob
import gzip
import json
import pathlib
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
SER = "KXNCAAWBGAME"


def et(ts):  # ET = UTC-5 in December
    return datetime.fromtimestamp(ts, timezone.utc) - timedelta(hours=5)


def main():
    files = sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz")))
    snap_ts = []
    ev = collections.defaultdict(lambda: {"tip": None, "seen": collections.defaultdict(set), "post": {}})
    for f in files:
        s = json.load(gzip.open(f))
        t = s["ts"]
        snap_ts.append(t)
        for m in s["markets"]:
            if m.get("series") != SER:
                continue
            e = ev[m["event"]]
            e["tip"] = m["close"] - 48 * 3600
            e["seen"][t].add(m["id"])
            if t > e["tip"] + 1800 and max(m.get("last") or 0, m.get("yb") or 0) >= 0.97:
                e["post"][m["id"]] = 1.0
    snap_ts.sort()
    settled = json.load(open(ROOT / "data/meta/settled.json"))
    settled_ev = {k.rsplit("-", 1)[0] for k in settled if SER in k}
    last_snap = snap_ts[-1]
    rows = collections.defaultdict(collections.Counter)
    for eid, e in ev.items():
        tip = e["tip"]
        if tip is None or tip > last_snap:
            continue
        d = et(tip).date()
        start = datetime(d.year, d.month, d.day, 17, tzinfo=timezone.utc).timestamp()  # 12:00 ET
        w = [t for t in snap_ts if start - 1800 <= t <= tip]
        gaps = [b - a for a, b in zip(w, w[1:])]
        cov = bool(w) and w[0] <= start + 1800 and tip - w[-1] <= 3600 and (not gaps or max(gaps) <= 3600)
        pre = [t for t in e["seen"] if tip - 3600 <= t <= tip]
        both = bool(pre) and len(e["seen"][max(pre)]) == 2
        off = eid in settled_ev
        r = rows[str(d)]
        r["games"] += 1
        r["covered"] += cov
        r["covered_both_legs_last_hour"] += cov and both
        r["result_official"] += off
        r["result_proxy"] += bool(e["post"])
        r["usable"] += cov and both and (off or bool(e["post"]))
    print(f"snaps {len(snap_ts)} from {datetime.fromtimestamp(snap_ts[0], timezone.utc):%m-%d %H:%MZ} "
          f"to {datetime.fromtimestamp(last_snap, timezone.utc):%m-%d %H:%MZ}")
    print("tip date (ET) | games covered cov+2legs official proxy usable")
    tot = collections.Counter()
    for d in sorted(rows):
        r = rows[d]
        tot.update(r)
        print(f"{d} | {r['games']:5d} {r['covered']:7d} {r['covered_both_legs_last_hour']:9d} "
              f"{r['result_official']:8d} {r['result_proxy']:5d} {r['usable']:6d}")
    full = [d for d in rows if rows[d]["covered"] >= 0.8 * rows[d]["games"] and rows[d]["games"] >= 10]
    print("TOTAL |", dict(tot))
    print("game days with >= 80% of games covered 12:00 ET -> tip:", sorted(full), len(full))


if __name__ == "__main__":
    main()
