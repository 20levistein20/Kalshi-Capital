"""Independent re-computation of the headline numbers of p3-03-h-drift-2026-12-26.py (a second code path, on purpose).

 * Table 2 (recorded frames, fallback windows): re-done from the RAW frame files data/snaps/<day>/*.json.gz and data/meta/settled.json with plain gzip/json,
   no engine.panel, no engine.fees: the fee is integer-cent arithmetic (ceil(7*c*(100-c)/100) cents on a 100 lot, c the price in cents).
 * Tables 3/4 (candle frames): compared with the repo's own scripts/cell.py (a different implementation, run read-only with --no-write) on the same cell:
   at the 1.0 h candle (window 0.9-1.1 h) and at the 2.0 h candle (window 1.9-2.1 h) the number of events, rungs and the mean net per event must match.
 * Then every figure is compared with the output file of the main script (research/notes/p3-03-h-drift-2026-12-26.out.txt) and a mismatch is printed loudly.

  python3 -I research/notes/p3-03-h-drift-2026-12-26.check.py > research/notes/p3-03-h-drift-2026-12-26.check.out.txt
"""
import glob
import gzip
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "notes" / "p3-03-h-drift-2026-12-26.out.txt"
BAD = []


def fee_cents_per_contract(c):
    """taker fee per contract in cents on a 100 lot at price c cents: ceil(7*c*(100-c)/100) cents for the lot, / 100 contracts."""
    num = 7 * c * (100 - c)
    return -(-num // 100) / 100.0


def load_raw():
    frames = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        try:
            with gzip.open(p, "rt", encoding="utf-8") as f:
                fr = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(fr, dict) and fr.get("ts") is not None and fr.get("ok", True):
            frames.append(fr)
    frames.sort(key=lambda f: f["ts"])
    return frames


def last_in(frames, lo, hi):
    """event -> (ts, close, {id: market}) of the newest frame with lo <= hours to close <= hi."""
    got = {}
    for fr in frames:
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") == "KXNATGASD" and m.get("close") and m["close"] > fr["ts"] and m.get("event"):
                per.setdefault((m["event"], m["close"]), {})[m["id"]] = m
        for (ev, close), ms in per.items():
            h = (close - fr["ts"]) / 3600.0
            if lo - 1e-9 <= h <= hi + 1e-9:
                got[ev] = (fr["ts"], close, ms)
    return got


def cents(x):
    v = round(x * 100)
    assert abs(v - x * 100) < 1e-6, f"price {x} is not a whole cent"
    return v


def main():
    settled = json.loads((ROOT / "data" / "meta" / "settled.json").read_text(encoding="utf-8"))
    frames = load_raw()
    A = last_in(frames, 1.10, 1.35)
    B = last_in(frames, 0.60, 0.90)
    print(f"raw frames read {len(frames)}; events with A' frame {len(A)}, with B' frame {len(B)}")
    per_event = []
    n_band = n_two = 0
    moves = {"stay": 0, "up": 0, "down": 0, "none": 0}
    allrungs = []
    for ev in sorted(A, key=lambda e: A[e][1]):
        if ev not in B:
            continue
        rows = []
        for rid, m in sorted(A[ev][2].items()):
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not (0 < yb < ya < 1) or (m.get("strike") or {}).get("type") != "greater":
                continue
            cb, ca = cents(yb), cents(ya)
            if ca - cb > 5:
                continue
            mid2 = cb + ca                      # twice the mid in cents
            if not (20 <= mid2 < 50):           # mid in [10, 25) cents
                continue
            res = settled.get(rid)
            if not res or res[0] not in (0, 1):
                continue
            n_band += 1
            mb = B[ev][2].get(rid)
            two = mb is not None and mb.get("yb") is not None and mb.get("ya") is not None and 0 < mb["yb"] < mb["ya"] < 1
            state = "none"
            if two:
                n_two += 1
                db, da = cents(mb["yb"]), cents(mb["ya"])
                m2 = db + da
                state = "up" if m2 >= 50 else ("down" if m2 < 20 else "stay")
            moves[state] += 1
            if not two:
                continue
            fa = (m.get("fee") or ["k", 1.0])[1] or 1.0
            fb = (mb.get("fee") or ["k", 1.0])[1] or 1.0
            assert fa == 1.0 and fb == 1.0, "fee multiplier is not 1: this check assumes 1"
            noA, noB = 100 - cb, 100 - db
            costA, costB = noA + fee_cents_per_contract(noA), noB + fee_cents_per_contract(noB)
            win = 100 * (1 - res[0])
            rows.append({"midA": mid2 / 2.0, "midB": m2 / 2.0, "noA": noA, "noB": noB, "costA": costA, "costB": costB, "netA": win - costA, "netB": win - costB, "hit": res[0]})
        if rows:
            per_event.append((ev, rows))
            allrungs += rows
    mean = lambda v: sum(v) / len(v)
    ev_mean = {k: mean([mean([r[k] for r in rows]) for _, rows in per_event]) for k in ("midA", "midB", "noA", "noB", "costA", "costB", "netA", "netB")}
    rp_mean = {k: mean([r[k] for r in allrungs]) for k in ev_mean}
    print(f"A'-band rungs {n_band}; with a two-sided quote at B' {n_two}; moves {moves}")
    print("independent MEAN OF EVENTS (cents; mids and NO asks in cents):", {k: round(v, 3) for k, v in ev_mean.items()}, "events", len(per_event))
    print("independent RUNG-POOLED  (cents):", {k: round(v, 3) for k, v in rp_mean.items()}, "rungs", len(allrungs), "YES hits", int(sum(r["hit"] for r in allrungs)))

    # ---- compare with the main script's table 2
    text = OUT.read_text(encoding="utf-8")
    t2 = text.split("TABLE 2")[1].split("TABLE 3")[0]
    me = re.search(r"MEAN OF EVENTS +(\d+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([+-][\d.]+) +([+-][\d.]+) +([+-][\d.]+)", t2)
    rp = re.search(r"RUNG-POOLED MEAN +(\d+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([\d.]+) +([+-][\d.]+) +([+-][\d.]+) +([+-][\d.]+)", t2)
    def cmp(name, got, want, tol):
        ok = abs(got - want) <= tol
        print(("MATCH    " if ok else "MISMATCH ") + f"{name}: independent {got:.3f} vs main script {want:.3f}")
        if not ok:
            BAD.append(name)
    me_v = [float(x) for x in me.groups()]
    rp_v = [float(x) for x in rp.groups()]
    cmp("events", len(per_event), me_v[0], 0)
    cmp("rungs (rung-pooled)", len(allrungs), rp_v[0], 0)
    for label, got, v in (("event-mean", ev_mean, me_v), ("rung-pooled", rp_mean, rp_v)):
        cmp(f"{label} YES mid A (c)", got["midA"], v[1] * 100, 0.06)          # the table prints 3 decimals of a dollar
        cmp(f"{label} YES mid B (c)", got["midB"], v[2] * 100, 0.06)
        cmp(f"{label} NO ask A (c)", got["noA"], v[3] * 100, 0.06)
        cmp(f"{label} NO ask B (c)", got["noB"], v[4] * 100, 0.06)
        cmp(f"{label} cost A (c)", got["costA"], v[5], 0.006)
        cmp(f"{label} cost B (c)", got["costB"], v[6], 0.006)
        cmp(f"{label} net A (c)", got["netA"], v[8], 0.006)
        cmp(f"{label} net B (c)", got["netB"], v[9], 0.006)
    left = re.search(r"left the 10-25c mid band by the B-frame: (\d+) of (\d+) rungs \(UP (\d+), DOWN (\d+)\)", t2)
    cmp("rungs that left the band", moves["up"] + moves["down"], float(left.group(1)), 0)
    cmp("  of which UP", moves["up"], float(left.group(3)), 0)
    cmp("  of which DOWN", moves["down"], float(left.group(4)), 0)

    # ---- tables 3/4 against scripts/cell.py (a different implementation)
    t4 = text.split("TABLE 4")[1]
    for lab, h, rx in (("1.0 h candle (B)", "0.9-1.1", r"entering at B: events (\d+), rungs (\d+), YES hits (\d+); mean cost [\d.]+ c, mean net ([+-][\d.]+) c"),
                       ("2.0 h candle (A'')", "1.9-2.1", r"entering at A: events (\d+), rungs (\d+), YES hits (\d+); mean cost [\d.]+ c, mean net ([+-][\d.]+) c")):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "cell.py"), "--series", "KXNATGASD", "--band", "10-25", "--side", "no", "--h", h, "--horizons", "1",
                            "--no-write"], capture_output=True, text=True, cwd=str(ROOT))
        row = re.search(r"\| KXNATGASD \| (\d+) \| (\d+) \| [\d.]+c \| [\d.]+ \| ([+-][\d.]+)c \|", r.stdout)
        mine = re.search(rx, t4)
        print(f"scripts/cell.py --h {h} ({lab}): events {row.group(1)}, rungs {row.group(2)}, net per event {row.group(3)}c")
        cmp(f"{lab}: events", float(mine.group(1)), float(row.group(1)), 0)
        cmp(f"{lab}: rungs", float(mine.group(2)), float(row.group(2)), 0)
        cmp(f"{lab}: net per event (c)", float(mine.group(4)), float(row.group(3)), 0.006)
    # ---- table 5: the bot's selection at its first eligible tick, again from the raw frames with integer-cent arithmetic
    first = {}
    for fr in frames:
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") == "KXNATGASD" and m.get("close") and m["close"] > fr["ts"] and m.get("event"):
                per.setdefault((m["event"], m["close"]), {})[m["id"]] = m
        for (ev, close), ms in per.items():
            h = (close - fr["ts"]) / 3600.0
            if 0.6 - 1e-9 <= h <= 1.25 + 1e-9 and ev not in first:
                first[ev] = (fr["ts"], close, ms)
    tq = tc = tn = 0.0
    nord = 0
    for ev in sorted(first, key=lambda e: first[e][1]):
        ms = first[ev][2]
        c = []
        for rid, m in ms.items():
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not (0 < yb < ya < 1) or (m.get("strike") or {}).get("type") != "greater":
                continue
            cb, ca = cents(yb), cents(ya)
            if ca - cb > 5 or not (20 <= cb + ca < 50):
                continue
            na = 100 - cb
            fee_pc = fee_cents_per_contract(na)
            edge = (100 - 0.55 * (cb + ca) / 2.0) - na - fee_pc          # cents
            if edge >= 4.0 - 1e-9 and na <= 92:
                c.append((edge, rid, m, na, fee_pc))
        c.sort(key=lambda x: -x[0])
        c = c[:3]
        for edge, rid, m, na, fee_pc in c:
            res = settled.get(rid)
            share = 150.0 / len(c)
            q = int(share // ((na + fee_pc) / 100.0))
            q = min(q, int((m.get("ybs") or 0) * 0.5))
            if q < 1:
                continue
            fee_c = -(-(7 * q * na * (100 - na)) // 10000)                 # integer cents, rounded up
            cost = q * na + fee_c                                          # cents
            net = q * 100 * (1 - res[0]) - cost
            tq += q; tc += cost / 100.0; tn += net / 100.0; nord += 1
    print(f"independent table 5: {nord} rung orders, {tq:.0f} contracts, cost ${tc:.2f}, net ${tn:+.2f}")
    m5 = re.search(r"TOTAL over (\d+) events: (\d+) rung orders, (\d+) contracts, cost \$([\d.]+), net \$([+-][\d.]+)", text)
    cmp("table 5 rung orders", nord, float(m5.group(2)), 0)
    cmp("table 5 contracts", tq, float(m5.group(3)), 0)
    cmp("table 5 cost $", tc, float(m5.group(4)), 0.006)
    cmp("table 5 net $", tn, float(m5.group(5)), 0.006)
    print()
    print("ALL MATCH" if not BAD else f"!!! MISMATCHES: {BAD}")
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())
