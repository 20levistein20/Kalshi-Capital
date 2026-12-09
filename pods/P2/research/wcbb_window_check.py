"""Read-only window check for strategies/p2_maker/p2_wcbb_pregame_maker.py on the engine's compact snapshots.

For every snapshot in data/snaps/2026-12-02 and data/snaps/2026-12-09 it uses the strategy's OWN schedule()
(so the branch logic tested is the shipped one) and prints:
  (i)  which branch determined the tip per event: primary / skipped-disagree / skipped-missing / skipped-date
       (events with only one leg in the snapshot are counted apart: the recorder drops vol24 == 0 markets,
       so a missing leg there is a snapshot artifact, not a live condition);
  (ii) in-window markets (would be quoted) by hours-to-tip, and how many quotes the stateless rule posts.
Quote count = the quote() price rule without inventory skew, fades, pulls or fills. Snapshots hold no depth
(lv), so the queue <= 300 rule is checked only where our price is the touch (queue = ybs or yas); a level
behind the touch is reported as 'queue unknown' (live, the bot needs depth there). max_events and the
1c-wide quiet rule are applied in order across snapshots. Also prints the window without the 12:00 ET stop
(tip - 60 min only), for the PM. Usage: python3 pods/P2/research/wcbb_window_check.py [-v]
"""
import collections
import glob
import gzip
import json
import math
import pathlib
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.model import Market  # noqa: E402
from strategies.p2_maker.p2_wcbb_pregame_maker import WcbbPregameMaker, pair_fair, et_offset_h  # noqa: E402

BUCKETS = [(0, 1), (1, 3), (3, 6), (6, 12), (12, 24), (24, 36), (36, 48), (48, 1e9)]


def bucket(h):
    for lo, hi in BUCKETS:
        if lo <= h < hi:
            return f"{lo}-{hi if hi < 1e8 else 'inf'}h"
    return "past-tip"


def fmt(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%MZ")


def main(verbose):
    bot = WcbbPregameMaker()
    p = bot.p
    guard = p.ttl_s + p.ttl_pad_s
    files = sorted(glob.glob(str(ROOT / "data/snaps/2026-12-02/*.json.gz")) +
                   glob.glob(str(ROOT / "data/snaps/2026-12-09/*.json.gz")))
    ev_branch = collections.defaultdict(collections.Counter)
    ev_tip = {}
    tot = collections.Counter()
    win_b, alt_b, q_b = collections.Counter(), collections.Counter(), collections.Counter()
    quiet = 0.0
    print("snap           mkts ev  1leg prim dis miss date | inwin alt | quotes qok q>300 qunk | quiet")
    for f in files:
        s = json.load(gzip.open(f))
        now = s["ts"]
        evs = collections.defaultdict(list)
        for m in s["markets"]:
            if m.get("series") in p.series:
                fee = m.get("fee") or []
                if len(fee) >= 3 and not fee[2]:
                    evs[m["event"]].append(Market(m))
        row = collections.Counter(mkts=sum(len(v) for v in evs.values()), ev=len(evs))
        window = []
        for ev in sorted(evs):
            ms = sorted(evs[ev], key=lambda m: m.id)
            if len(ms) != 2:
                row["1leg"] += 1
                ev_branch[ev]["one-leg-in-snap"] += 1
                continue
            tip, cutoff, branch = bot.schedule(ms)
            row[branch] += 1
            ev_branch[ev][branch] += 1
            if tip is None:
                continue
            ev_tip[ev] = tip
            h = (tip - now) / 3600.0
            if tip - p.pre_tip_s - p.lead_s <= now < tip - p.pre_tip_s - guard:
                alt_b[bucket(h)] += 2
                row["alt"] += 2
            if not (cutoff - p.lead_s <= now < cutoff - guard):
                continue
            if any(m.yb is None or m.ya is None for m in ms):
                row["oneside"] += 1
                continue
            win_b[bucket(h)] += 2
            row["inwin"] += 2
            window.append((ev, ms, h))
        books = [m for _, ms, _ in window for m in ms]
        tight = sum(1 for m in books if m.ya - m.yb <= 0.01 + 1e-9)
        if len(books) >= p.tight_min_books and tight > p.tight_share * len(books):
            y, mo, d = datetime.fromtimestamp(now, timezone.utc).timetuple()[:3]
            off = et_offset_h(y, mo, d) * 3600.0
            quiet = (math.floor((now - off) / 86400.0) + 1) * 86400.0 + off
        window.sort(key=lambda x: (-sum(m.ya - m.yb for m in x[1]), x[0]))
        live = [] if now < quiet else window[: p.max_events]
        for ev, (a, b), h in live:
            fa, gap = pair_fair(a, b)
            if gap > p.pair_tol + 1e-9:
                row["pairgap"] += 1
                continue
            if not (p.band[0] <= fa <= p.band[1]):
                row["band"] += 1
                continue
            for m, fair in ((a, fa), (b, 1.0 - fa)):
                tk = m.tick or 0.01
                if m.ya - m.yb < p.min_spread - 1e-9:
                    row["narrow"] += 1
                    continue
                bid = round(min(math.floor(min(m.yb, fair - p.edge) / tk + 1e-9) * tk, m.ya - tk), 4)
                ask = round(max(math.ceil(max(m.ya, fair + p.edge) / tk - 1e-9) * tk, m.yb + tk), 4)
                for px, touch, size in ((bid, m.yb, m.ybs), (ask, m.ya, m.yas)):
                    if not 0 < px < 1:
                        continue
                    row["quotes"] += 1
                    q_b[bucket(h)] += 1
                    if abs(px - touch) < 1e-9:
                        row["qok" if (size or 0) <= p.max_queue else "q>300"] += 1
                    else:
                        row["qunk"] += 1
                rows_fm.append(round(100 * (fair - (m.yb + m.ya) / 2.0), 2))
        tot.update(row)
        print(f"{pathlib.Path(f).parent.name[5:]}/{pathlib.Path(f).name[:4]}  {row['mkts']:4d} {row['ev']:3d} "
              f"{row['1leg']:4d} {row['primary']:4d} {row['skipped-disagree']:3d} {row['skipped-missing']:4d} "
              f"{row['skipped-date']:4d} | {row['inwin']:5d} {row['alt']:3d} | {row['quotes']:6d} {row['qok']:3d} "
              f"{row['q>300']:5d} {row['qunk']:4d} | {'Y' if now < quiet else '-'}")
    print("\nTOTAL", dict(sorted(tot.items())))
    print("\n(i) branch per distinct event (an event counts once per branch it ever took):")
    per = collections.Counter()
    for ev, c in ev_branch.items():
        for k in c:
            per[k] += 1
    print("   distinct events", len(ev_branch), dict(per))
    print("   events that took more than one non-artifact branch:",
          sum(1 for c in ev_branch.values() if len([k for k in c if k != "one-leg-in-snap"]) > 1))
    if verbose:
        for ev in sorted(ev_branch):
            print(f"   {ev[2:]:40s} {dict(ev_branch[ev])}  tip {fmt(ev_tip[ev]) if ev in ev_tip else '-'}")
    print("\n(ii) market-observations by hours-to-tip:")
    print("   bucket     in-window(noon ET or tip-60)  in-window(tip-60 only)  quotes posted")
    for lo, hi in BUCKETS:
        k = f"{lo}-{hi if hi < 1e8 else 'inf'}h"
        print(f"   {k:10s} {win_b[k]:28d} {alt_b[k]:23d} {q_b[k]:14d}")
    if rows_fm:
        rows_fm.sort()
        n = len(rows_fm)
        print(f"\n   fair - own mid (c) over {n} quoted markets: p10 {rows_fm[n // 10]}, p50 {rows_fm[n // 2]}, "
              f"p90 {rows_fm[9 * n // 10]}; share exactly 0: {sum(1 for x in rows_fm if x == 0) / n:.2f}")


rows_fm = []
if __name__ == "__main__":
    main("-v" in sys.argv)
