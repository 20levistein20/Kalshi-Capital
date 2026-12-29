"""How far are the volume-step prints of `backtest.py --mode fine --prints volume|strict` from real prints?

The fine frames hold no prints; the replay makes one print per market per tick from the step in `vol` and the price
`last` (scripts/backtest.py volume_print, imported here so this check and the tool cannot drift apart). The ledger's
episode tape (data/episodes/*/steps.jsonl.gz) holds REAL prints for the markets the recorder followed. This script
takes every pair of consecutive frames of one market at most 200 s apart whose volume step equals the contracts of the
real prints between them (within 2%: the tape is complete there), and asks for a hypothetical resting order what the
real prints would have filled against what each rule says:
  Yjoin  a YES bid at the previous best bid        Yimp  one tick better
  Njoin  a NO bid at the previous best NO bid      Nimp  one tick better
"contracts" = contracts of prints that hit the order (before the queue and the fund's share); "hit" = intervals with any.
Read-only. Run from the repo root after `bash scripts/sync_data.sh`:
    python3 research/notes/code/synthetic_prints_vs_tape.py [--since 2026-12-27]
The tape is not complete for every market (pages are capped), which is why only matched intervals are used; they are
the liquid, recorder-followed markets, so this is a sample, not the universe."""
import argparse
import collections
import glob
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT            # noqa: E402
from engine import panel         # noqa: E402

GAP_S, OFFSETS = 200.0, (-10.0, -5.0, 0.0, 5.0, 10.0)      # the quote's volume field against the print clock


def real_prints(data):
    real, seen = collections.defaultdict(list), set()
    for f in sorted(glob.glob(str(data / "episodes" / "*" / "steps.jsonl.gz"))):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                for t in json.loads(line).get("trades") or []:
                    key = (t["t"], t["ts"], t["yp"], t["n"], t["side"])
                    if key not in seen:
                        seen.add(key)
                        real["K:" + t["t"]].append(t)
    for v in real.values():
        v.sort(key=lambda p: p["ts"])
    return real


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--since", default="2026-12-27")
    a = ap.parse_args()
    data = Path(a.data)
    real = real_prints(data)
    print(f"real tape: {sum(map(len, real.values()))} prints on {len(real)} markets")
    prev, tot, n_steps, n_match, multi, nprints = {}, collections.Counter(), 0, 0, 0, []
    for fr in panel.frames(data, start=panel._day_ts(a.since), fine=True):
        ts = fr["ts"]
        for m in fr.get("markets") or []:
            mid = m.get("id")
            if mid not in real or m.get("vol") is None:
                continue
            p = prev.get(mid)
            prev[mid] = (ts, float(m["vol"]), m.get("yb"), m.get("ya"))
            if p is None or ts - p[0] > GAP_S or m["vol"] - p[1] <= 1e-9:
                continue
            n_steps += 1
            dv, best = m["vol"] - p[1], None
            for off in OFFSETS:
                ins = [x for x in real[mid] if p[0] + off < x["ts"] <= ts + off]
                rv = sum(x["n"] for x in ins)
                if ins and abs(dv - rv) <= 0.02 * max(dv, rv) + 0.05:
                    best = ins
                    break
            if not best:
                continue
            n_match += 1
            nprints.append(len(best))
            multi += len({(x["yp"], x["side"]) for x in best}) > 1
            tot["last_is_last_print"] += m.get("last") is not None and abs(best[-1]["yp"] - m["last"]) < 1e-9
            syn = {mode: BT.volume_print(p, m, ts, mode)[0] for mode in ("volume", "strict")}
            if syn["volume"]:
                tot["side_n"] += 1
                tot["side_is_last_print"] += syn["volume"]["side"] == best[-1]["side"]
            yb0, ya0, tick = p[2], p[3], float(m.get("tick") or 0.01)
            for name, lim, tok in (("Yjoin", yb0, "Y"), ("Yimp", None if yb0 is None else yb0 + tick, "Y"),
                                   ("Njoin", ya0, "N"), ("Nimp", None if ya0 is None else ya0 - tick, "N")):
                if lim is None:
                    continue
                if tok == "Y":       # a YES bid at lim is hit by a taker selling YES at or under it
                    hit = lambda x: x["side"] == "no" and x["yp"] <= lim + 1e-9
                else:                # a NO bid at 1 - lim (a YES offer at lim) is hit by a taker buying YES at or over it
                    hit = lambda x: x["side"] == "yes" and x["yp"] >= lim - 1e-9
                r = sum(x["n"] for x in best if hit(x))
                tot[name, "real"] += r
                tot[name, "real_hit"] += r > 0
                for mode, pr in syn.items():
                    s = pr["n"] if pr and hit(pr) else 0.0
                    tot[name, mode] += s
                    tot[name, mode + "_hit"] += s > 0
                    tot[name, mode + "_false"] += s > 0 and r == 0
    print(f"volume steps between frames at most {GAP_S:.0f} s apart on taped markets: {n_steps}; the tape is complete "
          f"(contracts equal within 2%) on {n_match}")
    if not n_match:
        return
    print(f"of those {n_match}: prints at more than one price or side in {multi}; median prints per interval "
          f"{sorted(nprints)[len(nprints) // 2]}; the frame's `last` is the last print's price in "
          f"{tot['last_is_last_print']}; the side read from `last` is the last print's side in "
          f"{tot['side_is_last_print']} of {tot['side_n']}")
    print(f"{'order':6s} {'real contracts':>15s} {'volume':>10s} {'%':>5s} {'strict':>10s} {'%':>5s} | "
          f"{'real hits':>9s} {'volume':>7s} {'false':>5s} {'strict':>7s} {'false':>5s}")
    for name in ("Yjoin", "Yimp", "Njoin", "Nimp"):
        r = tot[name, "real"]
        print(f"{name:6s} {r:15.0f} {tot[name, 'volume']:10.0f} {100 * tot[name, 'volume'] / r if r else 0:5.0f} "
              f"{tot[name, 'strict']:10.0f} {100 * tot[name, 'strict'] / r if r else 0:5.0f} | "
              f"{tot[name, 'real_hit']:9d} {tot[name, 'volume_hit']:7d} {tot[name, 'volume_false']:5d} "
              f"{tot[name, 'strict_hit']:7d} {tot[name, 'strict_false']:5d}")


if __name__ == "__main__":
    main()
