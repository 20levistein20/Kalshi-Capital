#!/usr/bin/env python3
"""Tables for research/notes/p5-evolve-m3-replay-2026-12-22.md from the replay log (read-only on the log).

  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-m3-replay-2026-12-22-analysis.py > research/backtests/p5-evolve-m3-replay-2026-12-22-analysis.out.md
"""
import collections
import datetime as D
import gzip
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
o = json.load(gzip.open(ROOT / "research" / "backtests" / "p5-evolve-m3-replay-2026-12-22.out.json.gz", "rt"))
frames = o["frames"]
ACCEPT = o["accept"]
ACC_FRAME = min(range(len(frames)), key=lambda i: abs(frames[i] - D.datetime(2026, 12, 21, 23, 20, tzinfo=D.UTC).timestamp()))


def hhmm(ts):
    return D.datetime.fromtimestamp(ts, D.UTC).strftime("%m-%d %H:%M")


def day_s(n):
    return (D.datetime(1970, 1, 1, tzinfo=D.UTC) + D.timedelta(days=n)).strftime("%m-%d")


def short(mid):
    """K:KXBRENTHIGHM-31DEC26-T90 -> BRENT HIGHM T90 (the dated part is dropped from the display)."""
    m = re.match(r"K:KX([A-Z]+?)(HIGHM|LOWM|MAX|MIN)-[0-9A-Z]+-T([0-9P]+)", mid)
    return f"{m.group(1)} {m.group(2)} T{m.group(3).replace('P', '.')}" if m else mid


def best(row, modes=("hit", "clear")):
    """Best gated net edge over not-held, two-sided priced rungs of the tick; (edge, rung label, side)."""
    b = (None, None, None)
    for r in row["rungs"]:
        if r.get("held") or r.get("cls") not in modes or not r.get("quote_ok"):
            continue
        for side, k in (("Y", "ey"), ("N", "en")):
            v = r.get(k)
            if v is not None and (b[0] is None or v > b[0]):
                b = (v, short(r["id"]), side)
    return b


def counts(row):
    c = collections.Counter(r["cls"] for r in row["rungs"] if r["monthly"])
    return c


def orders_by_frame(lg):
    c = collections.Counter(od["frame"] for od in lg["orders"])
    return c


def f(x, n=3):
    return "-" if x is None else f"{x:.{n}f}"


print("# Generated tables (replay log p5-evolve-m3-replay-2026-12-22.out.json.gz)\n")
print(f"frames: {len(frames)}  first {hhmm(frames[0])}Z  last {hhmm(frames[-1])}Z; acceptance frame index {ACC_FRAME} = {hhmm(frames[ACC_FRAME])}Z\n")

# ---- totals
print("## T1 totals per variant and mode\n")
print("| variant | mode | orders | frames with an order | frames with best net edge >= 0.05 | frames with best net edge >= 0.08 | max best net edge (frame, rung) | max best net edge, model-mode rungs only | errors |")
print("|---|---|---|---|---|---|---|---|---|")
for label in ("m1", "m3", "m3_live", "m3_buf3"):
    for mode in ("seq", "iso"):
        lg = o.get(f"{label}_{mode}")
        if not lg or not lg["ticks"] or "rungs" not in lg["ticks"][0]:
            continue
        ob = orders_by_frame(lg)
        be = [(best(t), i) for i, t in enumerate(lg["ticks"])]
        be = [(b, i) for b, i in be if b[0] is not None]
        mx = max(be, key=lambda x: x[0][0]) if be else None
        bc = [(best(t, ("clear",)), i) for i, t in enumerate(lg["ticks"])]
        bc = [(b, i) for b, i in bc if b[0] is not None]
        mc = max(bc, key=lambda x: x[0][0]) if bc else None
        print(f"| {label} | {mode} | {len(lg['orders'])} | {len(ob)} | {sum(1 for b, _ in be if b[0] >= 0.05)} | {sum(1 for b, _ in be if b[0] >= 0.08)} | "
              + (f"{mx[0][0]:.3f} ({hhmm(frames[mx[1]])}, {mx[0][1]} {mx[0][2]})" if mx else "-") + " | "
              + (f"{mc[0][0]:.3f} ({hhmm(frames[mc[1]])}, {mc[0][1]} {mc[0][2]})" if mc else "-") + f" | {len(lg['errors'])} |")
print()

# ---- acceptance
print(f"## T2 acceptance frame {hhmm(frames[ACC_FRAME])}Z, isolated (no position, empty memory), per rung\n")
print("| rung | variant | class | wide extreme (window day >= start) | strict extreme (day >= start+1) | barrier | P(YES) lo-hi | yes bid/ask | YES edge | NO edge | orders on it |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for lab, ser, key, strike in ACCEPT:
    for label in ("m1", "m3"):
        lg = o[f"{label}_iso"]
        row = lg["ticks"][ACC_FRAME]
        rr = [r for r in row["rungs"] if r["series"] == ser and r["B"] == strike]
        if not rr:
            print(f"| {lab} | {label} | not in frame | | | | | | | | |")
            continue
        r = rr[0]
        n_o = sum(1 for od in lg["orders"] if od["frame"] == ACC_FRAME and short(od["inst"].rsplit(":", 1)[0]) == short(r["id"]))
        print(f"| {lab} | {label} | {r['cls']} | {f(r.get('wide'), 3)} | {f(r.get('strict'), 3)} | {strike:g} | "
              + (f"{r['lo']:.3f}-{r['hi']:.3f}" if r.get("lo") is not None else "-") + f" | {f(r.get('yb'), 2)}/{f(r.get('ya'), 2)} | {f(r.get('ey'))} | {f(r.get('en'))} | {n_o} |")
print()
for label in ("m1", "m3", "m3_live", "m3_buf3"):
    for mode in ("iso", "seq"):
        lg = o[f"{label}_{mode}"]
        print(f"* {label} {mode}: orders in the acceptance frame = {sum(1 for od in lg['orders'] if od['frame'] == ACC_FRAME)}")
print()

# ---- per frame
print("## T3 per frame (isolated M3): monthly rungs by class, orders, best net edge\n")
print("| # | frame (UTC) | monthly rungs | hit | ambiguous | clear | unparseable | not evaluated | other none | M3 iso orders | M3 seq orders | M1 iso orders | M3 best net edge (rung, side) | M3 best, model-mode only | M1 best net edge (rung, side) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
o3, o3s, o1 = orders_by_frame(o["m3_iso"]), orders_by_frame(o["m3_seq"]), orders_by_frame(o["m1_iso"])
tot = collections.Counter()
for i, t in enumerate(o["m3_iso"]["ticks"]):
    c = counts(t)
    n = sum(c.values())
    b3, b1, b3c = best(t), best(o["m1_iso"]["ticks"][i]), best(t, ("clear",))
    for k in c:
        tot[k] += c[k]
    print(f"| {i} | {hhmm(frames[i])} | {n} | {c['hit']} | {c['ambiguous']} | {c['clear']} | {c['unparseable']} | {c['not_evaluated']} | {c['other_none']} | {o3.get(i, 0)} | {o3s.get(i, 0)} | {o1.get(i, 0)} | "
          + (f"{b3[0]:.3f} ({b3[1]} {b3[2]})" if b3[0] is not None else "-") + " | " + (f"{b3c[0]:.3f} ({b3c[1]} {b3c[2]})" if b3c[0] is not None else "-") + " | " + (f"{b1[0]:.3f} ({b1[1]} {b1[2]})" if b1[0] is not None else "-") + " |")
print(f"| sum | | {sum(tot.values())} | {tot['hit']} | {tot['ambiguous']} | {tot['clear']} | {tot['unparseable']} | {tot['not_evaluated']} | {tot['other_none']} | {len(o['m3_iso']['orders'])} | {len(o['m3_seq']['orders'])} | {len(o['m1_iso']['orders'])} | | | |")
print()

# ---- the same counts for M1 (class from the same model, no window): changes
print("## T4 M1 vs M3 class counts summed over all frames (monthly rungs, isolated)\n")
print("| variant | hit | ambiguous | clear | unparseable | not evaluated | other none |")
print("|---|---|---|---|---|---|---|")
for label in ("m1", "m3", "m3_buf3"):
    c = collections.Counter()
    for t in o[f"{label}_iso"]["ticks"]:
        c.update(counts(t))
    print(f"| {label} | {c['hit']} | {c['ambiguous']} | {c['clear']} | {c['unparseable']} | {c['not_evaluated']} | {c['other_none']} |")
print()

# ---- monthly rungs at the acceptance frame, M1 vs M3
print(f"## T5 every monthly rung in the acceptance frame {hhmm(frames[ACC_FRAME])}Z: M1 vs M3 (isolated)\n")
print("| rung | perp now | quote yb/ya | M1 class | M1 P(YES) | M3 class | M3 wide | M3 strict | M3 P(YES) | M3 best edge |")
print("|---|---|---|---|---|---|---|---|---|---|")
r1 = {r["id"]: r for r in o["m1_iso"]["ticks"][ACC_FRAME]["rungs"]}
for r in sorted(o["m3_iso"]["ticks"][ACC_FRAME]["rungs"], key=lambda r: (r["series"], r["B"] or 0)):
    if not r["monthly"]:
        continue
    a = r1.get(r["id"], {})
    e = [v for v in (r.get("ey"), r.get("en")) if v is not None]
    print(f"| {short(r['id'])} | {f(r.get('px'), 3)} | {f(r.get('yb'), 2)}/{f(r.get('ya'), 2)} | {a.get('cls', '-')} | "
          + (f"{a['lo']:.3f}-{a['hi']:.3f}" if a.get("lo") is not None else "-") + f" | {r['cls']} | {f(r.get('wide'), 3)} | {f(r.get('strict'), 3)} | "
          + (f"{r['lo']:.3f}-{r['hi']:.3f}" if r.get("lo") is not None else "-") + f" | {f(max(e)) if e else '-'} |")
print()

# ---- M3 orders
print("## T6 every M3 order (isolated and sequential)\n")
print("| mode | frame | rung | side | qty | limit | fair P(YES) | tag |")
print("|---|---|---|---|---|---|---|---|")
for mode in ("seq", "iso"):
    for od in o[f"m3_{mode}"]["orders"]:
        print(f"| {mode} | {hhmm(od['ts'])} | {short(od['inst'])} | {od['inst'][-1]} | {od['qty']} | {od['limit']} | {od['fair']:.3f} | {od['tag']} |")
print()

# ---- hit rungs
print("## T7 rungs in 'hit' mode, per frame (isolated M3): extreme vs barrier, quote\n")
print("| frame | rung | kind | barrier | strict extreme | beyond barrier % | yes bid/ask | P(YES) | edge (YES) |")
print("|---|---|---|---|---|---|---|---|---|")
seen = collections.OrderedDict()
for i, t in enumerate(o["m3_iso"]["ticks"]):
    for r in t["rungs"]:
        if r["cls"] == "hit":
            seen.setdefault(short(r["id"]), []).append((i, r))
for k, lst in seen.items():
    for i, r in lst[:1] + lst[-1:] if len(lst) > 1 else lst:
        beyond = ((r["strict"] / r["B"] - 1) * 100 if r["kind"] == "hi" else (1 - r["strict"] / r["B"]) * 100) if r.get("strict") else None
        print(f"| {hhmm(frames[i])} | {short(r['id'])} ({len(lst)} frames) | {r['kind']} | {r['B']:g} | {f(r.get('strict'), 3)} | {f(beyond, 2)} | {f(r.get('yb'), 2)}/{f(r.get('ya'), 2)} | {r['lo']:.2f}-{r['hi']:.2f} | {f(r.get('ey'))} |")
print()

# ---- memory coverage
print("## T8 memory coverage: first day in the per-day extremes memory at the first frame and at the acceptance frame\n")
print("| variant | frame | first day in memory | days in memory |")
print("|---|---|---|---|")
for label in ("m1", "m3"):
    for i in (0, ACC_FRAME):
        rr = [r for r in o[f"{label}_iso"]["ticks"][i]["rungs"] if r.get("first_day") is not None]
        if rr:
            print(f"| {label} (iso) | {hhmm(frames[i])} | {day_s(min(r['first_day'] for r in rr))} | {max(r['days_in_memory'] for r in rr)} |")
    rr = [r for r in o[f"{label}_seq"]["ticks"][ACC_FRAME]["rungs"] if r.get("first_day") is not None]
    if rr:
        print(f"| {label} (seq) | {hhmm(frames[ACC_FRAME])} | {day_s(min(r['first_day'] for r in rr))} | {max(r['days_in_memory'] for r in rr)} |")
