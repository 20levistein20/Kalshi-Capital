#!/usr/bin/env python3
"""P7 SCORING KIT: LADDERFAIR-717 Test A (copper horizon-vol vs the ladder's own leave-one-out vol).  READ-ONLY WRAPPER.

  python3 -I research/notes/code/p7_scorekit_copper_horizon.py            # registered test: FRESH closes (after 2026-12-27T23:00Z), rerun after every close
  python3 -I research/notes/code/p7_scorekit_copper_horizon.py --dry      # the development settles through the same scorer; compares with the numbers the idea file reported

The scorer is research/notes/code/p7_horizon_fair_score.py (it imports the bot's own functions).  This wrapper does not re-implement it: it (1) prints the
sha256 of the idea file (the pre-registration), the scorer and the bot, so a changed rule or scorer is visible; (2) runs the scorer as a subprocess and
prints its output UNEDITED; (3) restates the registered decision rule next to it and checks the scorer's verdict line against that rule by recomputing it
from the scorer's own table; (4) prints data readiness (fresh closes, how many rung-frames each settle has, how many settles are still needed).
Registered rule (LADDERFAIR-717.md, Test A; 'do not edit after'): unit = one settle (all events closing at one instant, pooled); a settle needs >= 10 rung-frames
or it is dropped and replaced by the next; at the FIRST 10 settles: KILL if mean per-settle dLL >= -0.005 OR HZN better in <= 5 of 10; CONFIRM if mean <= -0.015 AND
better in >= 8 of 10; otherwise UNDECIDED: extend to 20; at 20: CONFIRM only if mean <= -0.010 AND better in >= 15 of 20, else KILL.  dLL = logloss(HZN) - logloss(FIT), negative = horizon vol better.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

SRC = {
    "research/ideas/LADDERFAIR-717.md": "62764848c419ea3d83ce7937172bced7b10328499c1be060a61fcc5648ffa4fe",
    "research/notes/code/p7_horizon_fair_score.py": "e5f23b7c440a8f9019f5ebd7fc990768892048e08de73c93f1def6555ae548e2",
    "strategies/p7_industrial/p7_copper_horizon_fair.py": "bbb1c06873b237b0a83594edd4307b204fb55871b4f25a941d38e761d9a29616",
}
FRESH_AFTER = "2026-12-27T23:00:00Z"
IDEA_DEV = {"12-21 22:00Z": -0.0503, "12-22 22:00Z": 0.0046, "12-24 18:45Z": -0.0478}     # LADDERFAIR-717.md Results section 4
IDEA_DEV_MEAN = -0.0312
ROW = re.compile(r"^\| (\d\d-\d\d \d\d:\d\dZ) \| (\d+) \| ([+-]\d\.\d+|\(< 10: does not count\)) \|")


def run(dev):
    cmd = [sys.executable, "-I", str(C.ROOT / "research/notes/code/p7_horizon_fair_score.py")] + (["--dev"] if dev else [])
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(C.ROOT))
    return r.returncode, r.stdout, r.stderr


def parse(out):
    rows = []
    for ln in out.splitlines():
        m = ROW.match(ln)
        if m:
            rows.append((m.group(1), int(m.group(2)), None if m.group(3).startswith("(") else float(m.group(3))))
    return rows


def recompute_verdict(rows):
    per = [d for _, _, d in rows if d is not None]
    n_all = len(per)
    if n_all == 0:
        return "no settle with >= 10 rung-frames yet"
    n = n_all if n_all >= 20 else (10 if n_all >= 10 else n_all)
    n = min(n, 20)
    per = per[:n]
    mean = sum(per) / n
    better = sum(1 for x in per if x < 0)
    if n < 10:
        return f"UNDECIDED: only {n} of 10 fresh settles so far (mean {mean:+.4f}, better {better} of {n})"
    if n < 20:
        if mean >= -0.005 or better <= 5:
            return f"KILL (H1 dead) at the first 10: mean {mean:+.4f}, better {better} of 10"
        if mean <= -0.015 and better >= 8:
            return f"CONFIRM (H1) at the first 10: mean {mean:+.4f}, better {better} of 10"
        return f"UNDECIDED: extend to 20 (mean {mean:+.4f}, better {better} of 10)"
    return (f"CONFIRM at 20: mean {mean:+.4f}, better {better} of 20" if mean <= -0.010 and better >= 15 else f"KILL at 20: mean {mean:+.4f}, better {better} of 20")


def readiness():
    """Fresh copper daily/weekly events seen by the ledger and how many scoreable frames they have had (calendar-hour approximation; the scorer's own count is authoritative)."""
    t0 = C.ts_of(FRESH_AFTER)
    ev = {}
    for fr in C.panel.frames(C.DATA, start=t0 - 86400 * 2):
        for m in fr["markets"]:
            if m.get("series") in ("KXCOPPERD", "KXCOPPERW") and m.get("close") and m["close"] > t0 and m["close"] > fr["ts"]:
                e = ev.setdefault(m["event"], {"close": m["close"], "rungs": set(), "frames": {}})
                e["rungs"].add(m["id"])
                h = (m["close"] - fr["ts"]) / 3600.0
                ok = m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= 0.10 + 1e-9 and 0.03 <= (m["yb"] + m["ya"]) / 2 <= 0.97
                if ok and 1.5 <= h <= 12:
                    e["frames"].setdefault(fr["ts"], 0)
                    e["frames"][fr["ts"]] += 1
    print("  DATA READINESS (fresh closes the ledger has seen; 'rung-frames' = rung quotes with both sides, spread <= 10c, mid 0.03-0.97, 1.5-12 CALENDAR hours to close; the scorer additionally needs the perp open, not the Thursday window, a leave-one-out fit with >= 4 other rungs and interpolation, so its own count is smaller)")
    by_close = {}
    for k, e in sorted(ev.items(), key=lambda kv: kv[1]["close"]):
        by_close.setdefault(e["close"], []).append(k)
        print(f"    {k:<24} close {C.utc(e['close'])}  rungs seen {len(e['rungs']):>2}  frames in window {len(e['frames']):>3}  rung-frames (approx) {sum(e['frames'].values()):>4}")
    print(f"  fresh settle instants listed so far: {len(by_close)} ({', '.join(C.utc(c) for c in sorted(by_close))}); the registered test needs 10 that each reach >= 10 scorer rung-frames (the development sample dropped 1 of 4)")


def main():
    dev = "--dev" in sys.argv or "--dry" in sys.argv
    C.banner("P7 SCORE KIT  LADDERFAIR-717 Test A (copper horizon vol vs ladder leave-one-out vol)  " + ("DRY RUN on the DEVELOPMENT settles" if dev else "FRESH closes"))
    print("FROZEN PRE-REGISTRATION (hash-pinned)")
    for p, h in SRC.items():
        C.check_note(p, h)
    print("  Registered rule: LADDERFAIR-717.md 'PRE-REGISTRATION' Test A (restated in this file's docstring): KILL at the first 10 if mean >= -0.005 or better <= 5 of 10; CONFIRM if mean <= -0.015 and better >= 8 of 10; else extend to 20; at 20 confirm only if mean <= -0.010 and >= 15 of 20 better.")
    print(f"  fresh = close after {FRESH_AFTER}; kill condition for the bot (Test B) needs >= 10 entries on >= 6 settles and is NOT scored here")
    rc, out, err = run(dev)
    print("\nSCORER OUTPUT (unedited; return code %d)" % rc)
    print(out.rstrip())
    if err.strip():
        print("  STDERR:\n" + err.rstrip())
    rows = parse(out)
    rv = recompute_verdict(rows)
    print("\nVERDICT CHECK (recomputed by this wrapper from the scorer's table with the registered rule" + ("; DEVELOPMENT sample: the number below is descriptive, it can never confirm or kill):" if dev else "):"))
    print("  " + rv)
    vl = [ln for ln in out.splitlines() if ln.startswith(("KILL", "CONFIRM", "UNDECIDED", "DEVELOPMENT", "no settle"))]
    print("  scorer's own verdict line(s): " + (" | ".join(vl) if vl else "none"))
    if not dev:
        agree = any(rv.split(":")[0].split(" at ")[0].split(" (")[0] in ln for ln in vl)
        print("  wrapper and scorer " + ("AGREE" if agree else "!!! DISAGREE: read the scorer and the registration"))
        counted = [r for r in rows if r[2] is not None]
        print(f"  settles counted so far: {len(counted)} of the 10 the first decision needs ({10 - len(counted)} to go); dropped for < 10 rung-frames: {len(rows) - len(counted)}")
        readiness()
    else:
        print("\n  DEV COMPARISON with LADDERFAIR-717.md 'Results 4' (the figures the idea file reported):")
        got = {r[0]: r[2] for r in rows}
        for k, v in IDEA_DEV.items():
            g = got.get(k)
            print(f"    {k}: idea file {v:+.4f}  kit/scorer now {('%+.4f' % g) if g is not None else 'dropped'}  " + ("REPRODUCED" if g is not None and abs(g - v) <= 0.0005 else "!!! DISCREPANCY " + (format(g - v, "+.4f") if g is not None else "")))
        per = [r[2] for r in rows if r[2] is not None]
        if per:
            print(f"    mean of the counted settles: idea file {IDEA_DEV_MEAN:+.4f}  scorer now {sum(per) / len(per):+.4f}")
        print("    (12-23 22:00Z has 8 rung-frames and is dropped in both)")


if __name__ == "__main__":
    main()
