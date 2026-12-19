"""P3 read-only: can CRYPTOVOL-005's pre-declared seat test (12-12 08:00Z) still pass?

The test (research/ideas/CRYPTOVOL-005.md): seat only if, for some KXBTCY bracket,
bid - max(reflection, DVOL-lognormal) >= +1.5c in >= 80% of the snapshots after 12-10 04:00Z.
Since max(refl, dvol) >= refl, the share of snapshots with bid - refl >= 1.5c is an UPPER BOUND on the
test's pass share. If even assuming every snapshot still to come before the deadline passes cannot lift
that bound to 80%, the test is already failed by its own rule, so no DVOL leg is needed.
Reuses year_ladder_touch.load()/mid() so the reflection value is computed exactly as in the original study.
Usage: python3 pods/P3/research/cv005_killcheck.py   (reads data/snaps, writes nothing)
"""
import glob, os, sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from year_ladder_touch import LOWS, load, mid  # noqa: E402

START = datetime(2026, 12, 10, 4, 0, tzinfo=timezone.utc).timestamp()
DEADLINE = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc).timestamp()
BAR, SHARE = 0.015, 0.80


def main():
    rows = {lo: [] for lo in LOWS}
    last_ts = None
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        ts, br, _, touch, _ = load(f)
        if ts < START:
            continue
        last_ts = ts
        for lo in LOWS:
            hi = lo + 5000
            if lo in br and lo in touch and hi in touch:
                tl, th, b = mid(touch[lo]), mid(touch[hi]), br[lo]
                if None in (tl, th) or b.get("yb") is None:
                    continue
                rows[lo].append((ts, b["yb"] - (th - tl) / 2))
    hm = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M")
    # snapshots still to come: the engine records about 2 per hour
    remaining = max(0, int((DEADLINE - last_ts) / 1800) + 1) if last_ts else 0
    print(f"window {hm(START)}Z .. last snapshot {hm(last_ts)}Z; deadline {hm(DEADLINE)}Z; "
          f"~{remaining} snapshots still to come (2/h)")
    alive = []
    for lo in LOWS:
        r = rows[lo]
        name = f"B{lo // 1000}-{lo // 1000 + 5}k"
        if not r:
            print(f"{name}: no snapshot with both touch rungs since 12-10 04:00Z")
            continue
        n, p = len(r), sum(1 for _, g in r if g >= BAR)
        best = (p + remaining) / (n + remaining)
        neg = sum(1 for _, g in r if g < 0)
        lastp = max((t for t, g in r if g >= BAR), default=None)
        print(f"{name}: {n} snaps, bid-refl >= 1.5c in {p} ({p / n:.0%}, an upper bound on the test), "
              f"< 0 in {neg}; last pass {hm(lastp) + 'Z' if lastp else 'never'}; "
              f"best case at deadline {best:.0%} vs {SHARE:.0%} -> {'STILL POSSIBLE' if best >= SHARE else 'FAILED'}")
        if best >= SHARE:
            alive.append(name)
    print("VERDICT:", "pre-declared test can still pass for " + ", ".join(alive) if alive
          else "pre-declared test is already failed for every bracket (kill by its own rule)")


if __name__ == "__main__":
    main()
