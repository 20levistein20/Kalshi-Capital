#!/usr/bin/env python3
"""OVERREACT-812 K2 (Claim H, halt-day identity) scorer, written 2026-12-24 ~03:45Z, BEFORE any 12-24 halt.

Run:  python3 -I research/notes/overreact-812-k2-halt-scorer-2026-12-24.py            (verdict run, after 22:30Z 12-24)
      python3 -I research/notes/overreact-812-k2-halt-scorer-2026-12-24.py --dry-run  (plumbing only, 12-23 dailies)
Reads only data/snaps/<date>/*.json.gz.  No network, no Kalshi tool, writes nothing.  Deterministic.

It implements K2 of research/ideas/OVERREACT-812.md exactly as written there, with the gaps in that text closed
HERE, before the data exists (every rule below is frozen at registration; a later change needs a new file):
  G1  Event = the series' event whose id contains the day tag 26DEC24 (dry-run: 26DEC23, daily series).
  G2  Baseline frame = last frame with ts <= halt - 30 min in which the event is listed and has >= 3 rungs.
  G3  Rungs.  'greater' ladders: centre c0 and sd s0 from fit_event (two-sided, spread <= 0.05, 0.03 <= mid <= 0.97,
      normal-CDF fit when >= 4 rungs).  'between' brackets (KXWTIW): only brackets with a two-sided baseline mid
      >= 0.05 are used; c0 = sum(w x)/sum(w), s0 = sqrt(sum(w (x-c0)^2)/sum(w) + width^2/12), x = bracket midpoint,
      w = baseline mid.  G3b (closes a gap in K2, which is silent when fit_event can only interpolate): if s0 is None
      (< 4 usable rungs) the near rungs are the 3 rungs, two-sided at baseline, whose strike is closest to c0
      (ties: lower strike), flagged 'fallback-near' in the output; they count like any other event.  If fit_event
      finds no 0.5 crossing at all (no centre) the event is EXCLUDED and listed.
  G4  Near rungs = |x - c0| <= 1.5 s0 (x = strike floor for 'greater', bracket midpoint for 'between'), two-sided at
      baseline (for 'between' also mid >= 0.05).  Fewer than 3 near rungs => event EXCLUDED and listed.
  G5  Decided(rung, frame): YES-decided if mid >= 0.95 or (no ask and bid >= 0.95); NO-decided if mid <= 0.05 or
      (no bid and ask <= 0.05).  A near rung missing from a frame (market closed or delisted) is NOT decided: it counts
      in the denominator.  D = decided near rungs / near rungs.
  G6  "First frame at least 60 (120) min after the halt" must be strictly BEFORE the event's close; if none exists the
      cell is UNTESTED, never a pass.  KXWTIW closes at halt+60 min, so its 60-min cell is UNTESTABLE by construction;
      it is shown at every frame before close for information and does NOT count toward the 3-of-5 (only 4 events
      can count: R1 is then SUPPORTED only if 3 of those 4 reach D >= 0.8).
  G7  R1 killed needs D <= 0.5 at the first frame >= 120 min after the halt for BOTH KXNATGASW and KXBRENTW; a missing
      frame for either is "not tested".  Otherwise MIXED.
  G8  Stale quote = a rung that is decided at frame t (G5) whose decided side is offered below 0.97 with >= 5 contracts
      displayed: YES-decided -> ya < 0.97 and yas >= 5; NO-decided -> NO ask na = 1 - yb < 0.97 and ybs >= 5.  Counted at
      every frame from the halt to the close, all rungs of the event (not only near ones).  Fee-adjusted gap per contract
      = 1 - ask - ceil(7 * 100 * ask * (1-ask)) / 10000 (Kalshi taker fee for a 100-lot, rounded up to the cent).
  Descriptive only (never a verdict input): ladder centre path and perp ref per frame after the halt.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import math
import os
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UTC = dt.timezone.utc
Zm = lambda x: dt.datetime.fromtimestamp(x, UTC).strftime("%m-%d %H:%MZ")
at = lambda day, hm: dt.datetime.strptime(f"2026-{day} {hm}", "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp()

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true", help="plumbing only: 12-23 daily ladders, halt = close - 3 h")
ARGS = ap.parse_args()

PERP = {"COPPER": "KXCOPPERPERP", "SILVER": "KXSILVERPERP", "WTI": "KXWTIFUTURE", "NATGAS": "KXHHGASFUTURE",
        "BRENT": "KXBRENTFUTURE"}
if not ARGS.dry_run:
    TAG, DAYS = "26DEC24", ["2026-12-24"]
    # (name, series, perp key, halt UTC, counts toward the 3-of-5 R1 support)
    EVENTS = [("COPPERW", "KXCOPPERW", "COPPER", at("12-24", "17:00"), True),
              ("SILVERW", "KXSILVERW", "SILVER", at("12-24", "17:25"), True),
              ("WTIW", "KXWTIW", "WTI", at("12-24", "18:30"), False),
              ("NATGASW", "KXNATGASW", "NATGAS", at("12-24", "18:30"), True),
              ("BRENTW", "KXBRENTW", "BRENT", at("12-24", "19:00"), True)]
    KILLPAIR = ("NATGASW", "BRENTW")
else:
    TAG, DAYS = "26DEC23", ["2026-12-23"]
    EVENTS = [("COPPERD", "KXCOPPERD", "COPPER", None, True), ("SILVERD", "KXSILVERD", "SILVER", None, True),
              ("WTI", "KXWTI", "WTI", None, False), ("NATGASD", "KXNATGASD", "NATGAS", None, True),
              ("BRENTD", "KXBRENTD", "BRENT", None, True)]
    KILLPAIR = ("NATGASD", "BRENTD")

# ------------------------------------------------------------------------------------------------ load
FR = []
for day in DAYS:
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", day, "*.json.gz"))):
        d = json.load(gzip.open(f))
        if d.get("ok"):
            FR.append({"ts": d["ts"], "mk": d["markets"], "pp": {v["ticker"]: v for v in d["perps"].values()}})
FR.sort(key=lambda x: x["ts"])
if not FR:
    raise SystemExit("no frames for " + str(DAYS))
print(f"K2 scorer  mode={'DRY-RUN (plumbing only, no verdict)' if ARGS.dry_run else 'VERDICT'}  frames={len(FR)}  "
      f"first {Zm(FR[0]['ts'])} last {Zm(FR[-1]['ts'])}")
# the 12-24 baselines are all on 12-24 UTC day (halts >= 17:00Z, baseline >= 12:00Z, ladders list 30-35 h ahead)


def ev_markets(fr, series):
    return [m for m in fr["mk"] if m["series"] == series and TAG in m["event"]]


def mid_of(m):
    b, a = m.get("yb"), m.get("ya")
    return (b + a) / 2 if b is not None and a is not None else None


def fit_event(q, spread_max=0.05):
    """q = [(strike, yb, ya)] 'greater' rungs.  Returns (centre, sd or None, n)."""
    q = [(k, (b + a) / 2) for k, b, a in q if b is not None and a is not None and b > 0 and a < 1 and (a - b) <= spread_max + 1e-9]
    q = [(k, m) for k, m in q if 0.03 <= m <= 0.97]
    if len(q) < 2:
        return None
    ks = np.array([k for k, _ in q])
    ms = np.minimum.accumulate(np.array([m for _, m in q]))
    cen = None
    for i in range(1, len(ks)):
        if ms[i] < 0.5 <= ms[i - 1]:
            cen = ks[i - 1] + (ks[i] - ks[i - 1]) * (ms[i - 1] - 0.5) / (ms[i - 1] - ms[i])
            break
    if cen is None:
        return None
    if len(q) >= 4:
        s0 = max((ks.max() - ks.min()) / 4, 1e-9)
        r = least_squares(lambda x: 1 - norm.cdf((ks - x[0]) / max(x[1], 1e-12)) - ms, [cen, s0],
                          bounds=([ks.min() - 10 * s0, 1e-9], [ks.max() + 10 * s0, 100 * s0]))
        if r.success and abs(r.x[0] - cen) < 2 * s0:
            return float(r.x[0]), float(r.x[1]), len(q)
    return float(cen), None, len(q)


def greater_q(mk):
    return sorted((m["strike"]["floor"], m.get("yb"), m.get("ya")) for m in mk if (m.get("strike") or {}).get("type") == "greater")


def baseline(mk):
    """-> (kind, c0, s0, near_ids, note).  near_ids None = excluded."""
    kinds = {(m.get("strike") or {}).get("type") for m in mk}
    if kinds == {"greater"}:
        r = fit_event(greater_q(mk))
        if r is None:
            return "greater", None, None, None, "no centre"
        c0, s0, n = r
        if s0 is None:
            two = sorted((m for m in mk if mid_of(m) is not None and (m.get("strike") or {}).get("type") == "greater"),
                         key=lambda m: (abs(m["strike"]["floor"] - c0), m["strike"]["floor"]))
            return "greater", c0, None, [m["id"] for m in two[:3]], f"interpolation ({n} rungs) -> fallback-near (G3b)"
        near = [m["id"] for m in mk if mid_of(m) is not None and abs(m["strike"]["floor"] - c0) <= 1.5 * s0]
        return "greater", c0, s0, near, f"fit n={n}"
    if kinds == {"between"}:
        use = [((m["strike"]["floor"] + m["strike"]["cap"]) / 2, mid_of(m), m["strike"]["cap"] - m["strike"]["floor"], m["id"])
               for m in mk if mid_of(m) is not None and mid_of(m) >= 0.05]
        if len(use) < 3:
            return "between", None, None, None, "fewer than 3 brackets with mid >= 0.05"
        x = np.array([u[0] for u in use]); w = np.array([u[1] for u in use]); wd = float(np.mean([u[2] for u in use]))
        c0 = float((w * x).sum() / w.sum())
        s0 = float(math.sqrt((w * (x - c0) ** 2).sum() / w.sum() + wd ** 2 / 12))
        near = [u[3] for u in use if abs(u[0] - c0) <= 1.5 * s0]
        return "between", c0, s0, near, f"moments n={len(use)}"
    return "?", None, None, None, f"mixed strike types {kinds}"


def decided(m):
    b, a, md = m.get("yb"), m.get("ya"), mid_of(m)
    if md is not None:
        return "Y" if md >= 0.95 else "N" if md <= 0.05 else None
    if a is None and b is not None and b >= 0.95:
        return "Y"
    if b is None and a is not None and a <= 0.05:
        return "N"
    return None


def fee(p):
    return math.ceil(7 * 100 * p * (1 - p) - 1e-9) / 10000


def stale_of(mk):
    out = []
    for m in mk:
        s = decided(m)
        if s == "Y" and m.get("ya") is not None and m["ya"] < 0.97 and (m.get("yas") or 0) >= 5:
            out.append((m["id"], "YES ask", m["ya"], m["yas"], 1 - m["ya"] - fee(m["ya"])))
        if s == "N" and m.get("yb") is not None and (1 - m["yb"]) < 0.97 and (m.get("ybs") or 0) >= 5:
            na = 1 - m["yb"]
            out.append((m["id"], "NO ask", na, m["ybs"], 1 - na - fee(na)))
    return out


# ------------------------------------------------------------------------------------------------ score
res = {}
for name, series, pk, halt, counts in EVENTS:
    print("=" * 110)
    frs = [f for f in FR if ev_markets(f, series)]
    if not frs:
        print(f"{name}: no frame lists a {series} event with tag {TAG}  -> UNTESTED")
        res[name] = {"status": "untested"}
        continue
    close = max(m["close"] for m in ev_markets(frs[-1], series))
    h = halt if halt is not None else close - 3 * 3600
    print(f"{name}: series {series} perp {PERP[pk]}  halt {Zm(h)}  close {Zm(close)}  counts_toward_3of5={counts}")
    base = [f for f in frs if f["ts"] <= h - 1800 and len(ev_markets(f, series)) >= 3]
    if not base:
        print("  no baseline frame (<= halt - 30 min) -> UNTESTED")
        res[name] = {"status": "untested"}
        continue
    bf = base[-1]
    kind, c0, s0, near, note = baseline(ev_markets(bf, series))
    print(f"  baseline frame {Zm(bf['ts'])}  kind={kind}  c0={c0}  s0={s0}  {note}")
    if near is None or len(near) < 3:
        print(f"  near rungs {None if near is None else len(near)} -> EXCLUDED (listed)")
        res[name] = {"status": "excluded"}
        continue
    print(f"  near rungs ({len(near)}): {[i.split('-')[-1] for i in near]}")
    post = [f for f in frs if h <= f["ts"] < close]
    row = {"status": "ok", "D60": None, "D120": None, "stale": [], "counts": counts}

    def D_at(f):
        byid = {m["id"]: m for m in ev_markets(f, series)}
        return sum(1 for i in near if i in byid and decided(byid[i])) / len(near)

    for f in post:
        mk = ev_markets(f, series)
        fit = fit_event(greater_q(mk)) if kind == "greater" else None
        cen = f"{fit[0]:.5g}" if fit else "-"
        ref = f["pp"].get(PERP[pk], {}).get("ref")
        st = stale_of(mk)
        row["stale"] += [(f["ts"],) + s for s in st]
        print(f"  {Zm(f['ts'])}  +{(f['ts'] - h) / 60:5.0f} min  D={D_at(f):.2f}  ladder centre {cen}  perp ref {ref}  stale {len(st)}")
    for key, mins in (("D60", 60), ("D120", 120)):
        c = [f for f in post if f["ts"] >= h + mins * 60]
        row[key] = (D_at(c[0]), c[0]["ts"]) if c else None
        print(f"  first frame >= {mins} min after halt and before close: "
              f"{'NONE -> UNTESTED' if not c else Zm(c[0]['ts']) + '  D=%.2f' % D_at(c[0])}")
    res[name] = row

# ------------------------------------------------------------------------------------------------ verdict
print("=" * 110)
print("K2 VERDICT" + ("  (DRY RUN: plumbing only, discard)" if ARGS.dry_run else ""))
tested = [(n, r) for n, r in res.items() if r.get("status") == "ok" and r["counts"] and r["D60"]]
sup = [n for n, r in tested if r["D60"][0] >= 0.8]
print(f"  R1 support cells (D >= 0.8 at first frame >= 60 min): {len(sup)} of {len(tested)} testable counting events {sup}")
nk = [res.get(n) for n in KILLPAIR]
for n, r in zip(KILLPAIR, nk):
    print(f"  {n}: D120 = {None if not (r and r.get('D120')) else round(r['D120'][0], 2)}")
kill_tested = all(r and r.get("status") == "ok" and r["D120"] for r in nk)
killed = kill_tested and all(r["D120"][0] <= 0.5 for r in nk)
if len(sup) >= 3:
    verdict = "R1 SUPPORTED"
elif killed:
    verdict = "R1 KILLED (keep pricing a live index)"
elif not kill_tested:
    verdict = "MIXED / kill cell not tested (report by event, no claim)"
else:
    verdict = "MIXED (no claim)"
print(f"  VERDICT: {verdict}")
allst = [(n, s) for n, r in res.items() for s in r.get("stale", [])]
print(f"  stale decided quotes (G8): {len(allst)} (frame, rung) observations, all events, halt..close")
first = {}
for n, s in allst:
    first.setdefault((n, s[1], s[2]), []).append(s)
for (n, i, side), v in sorted(first.items()):
    best = max(v, key=lambda s: s[5])
    print(f"    {n} {i.split('-')[-1]} {side}: {len(v)} frames, first {Zm(v[0][0])}, best ask {best[3]:.3f} size {best[4]:.1f} gap/ct {best[5]:+.4f}")
print("  Any stale count > 0 creates NO seat before a second holiday session (12-31), per K2/K3.")
