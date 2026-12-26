#!/usr/bin/env python3
"""P6 quant: the FORWARD TEST pre-registered in the 'Kill condition' of research/ideas/LADDERFAIR-616.md.

Question: is the gold/silver DAILY ladder's centre L above the settlement print at 8 h and 24 h before the close
(mean z = (ln print - ln L) / sd < 0), on RECORDED frames with depth? Read-only, deterministic, numpy + scipy.

Run from the repo root:   python3 -I research/notes/code/p6_ladderfair616_forward.py > research/notes/p6_ladderfair616_forward.out.txt
(`--no-selftest` skips the 10-second agreement test against the history script.)
Reads only data/ through engine.panel (frames(fine=True), prints, history_* for the self-test). Writes nothing.

REUSE: the fit and the z definition are NOT re-written: `fit_ladder`, `filt`, `two_sided`, `cstats`, `clusters`, `halves`
are imported from research/notes/code/p6_hist_pit_v2.py (importlib, by path), the script whose fit and z the LADDERFAIR-616
lean was measured with. `ladder_z` below only collects the rungs of one recorded frame and calls v2.fit_ladder, then forms
z = (ln print - ln L)/sd exactly as v2.per_event does. `selftest()` proves the wrapper equals v2.per_event on 3 history closes.

PRE-REGISTRATION (LADDERFAIR-616 'Kill condition', quoted):
  "on recorded frames with depth (13:30Z near-close frames and the 30-minute frames, `panel.frames`), once 30 recorded
   gold+silver close days exist (about 2027-01-25), mean z at the 8 h and 24 h frames must be negative in both halves
   at |t| >= 3.34 with the placebo (KXWTI) at |t| < 2 and the rung chosen has >= 20 contracts displayed at the touch;
   otherwise the lean is closed as a sample effect."
Choices made where that text is ambiguous (all fixed in code, before any recorded z was looked at, and listed in the output):
  A1 frame: of the frames (panel.frames(data, fine=True), full 30-min and near-close alike) that carry >= 1 rung of the
     event, the one with the smallest |ts - (close - h)|; a tie goes to the EARLIER frame; none within 15 min => skipped
     ('no frame'). The frame actually used (its ts, its offset in minutes and whether it is a fine frame) is printed per event.
     If that single frame has fewer than 5 filtered rungs the event is skipped ('few rungs'); no other frame is tried.
  A2 close day = UTC date of the event's close. Gold and silver of one day share the cluster (value = mean of their z's),
     as p6_hist_pit_v2 row DAILY. t = mean / (sd / sqrt(n)) over close-day clusters (v2.cstats). Placebo: same code on KXWTI.
  A3 halves: the clusters sorted by close time, first floor(n/2) vs the rest (v2.halves); "negative in both halves" = both
     half means < 0 and both halves non-empty.
  A4 horizons: the verdict needs the conditions at BOTH 8 h and 24 h (AND), each on its own cluster set.
  A5 "30 gold+silver close days" = the smaller, over the two horizons, of the number of close-day clusters that have a valid z
     (settled with a print, a frame within 15 min, >= 5 filtered rungs, fit not at a bound).
  A6 |t| >= 3.34 is on the pooled gold+silver cluster series of each horizon; placebo |t| < 2 on the KXWTI series of each
     horizon (an undefined placebo t, n < 2, counts as NOT passing).
  A7 depth: the rung "nearest the money" = the rung of the used frame, among two-sided rungs, whose mid is nearest 0.5 (tie: lower
     strike). Displayed size is printed for both touches: ybs (YES bid size, which is the NO ask size, i.e. what a NO buyer
     takes: the side the lean, print < L, would trade) and yas (YES ask size). The >= 20 gate is on ybs. The verdict needs the MEDIAN
     over the metal events with a fit of that ybs to be >= 20 at each horizon (and, as a stricter display only, the share
     of metal-days >= 20 is printed).
  A8 an event is skipped and COUNTED when: no print (unsettled / missing), no frame, too few rungs, fit at a bound.
Verdict: LEAN CONFIRMED only if >= 30 days and mean z < 0 in both halves at both horizons, |t| >= 3.34 at both, placebo |t| < 2
at both and the depth gate holds; CLOSED AS SAMPLE EFFECT if >= 30 days and that fails; else NOT ENOUGH DAYS: n of 30.
Below 30 days every number is a small-n description and NOT evidence.
"""
import collections
import datetime
import importlib.util
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
METALS = ("KXGOLDD", "KXSILVERD")
PLACEBO = ("KXWTI",)
HORIZONS = (8, 24)
WINDOW_S = 900.0          # +-15 minutes
MIN_DAYS = 30
BAR_T = 3.34
PLACEBO_T = 2.0
MIN_SIZE = 20.0
MIN_RUNGS = 5


def _load_v2():
    p = ROOT / "research" / "notes" / "code" / "p6_hist_pit_v2.py"
    spec = importlib.util.spec_from_file_location("p6_hist_pit_v2", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V2 = _load_v2()


def utc(ts, fmt="%Y-%m-%d %H:%MZ"):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(fmt)


# ------------------------------------------------------------------ the fit / z helper (wraps v2)
def rungs_of(markets):
    """records of 'greater' rungs with a numeric floor, each copied with `_K`, sorted by strike (v2.per_event's rung rule,
    minus its need for a result, which a recorded frame of an unsettled rung does not have)."""
    out = []
    for m in markets:
        st = m.get("strike") or {}
        if st.get("type") != "greater" or st.get("floor") is None:
            continue
        mm = dict(m)
        mm["_K"] = float(st["floor"])
        out.append(mm)
    out.sort(key=lambda m: m["_K"])
    return out


def ladder_z(markets, print_v):
    """One frame of one event + its settlement print -> dict(skip=reason | None, n_rungs, L, sd, z, gap_bp, rungs) using
    v2.filt, v2.fit_ladder and v2's z = (ln print - ln L)/sd. No outcome of a rung is used."""
    rg = rungs_of(markets)
    two = [m for m in rg if V2.two_sided(m)]
    flt = [m for m in two if V2.filt(m)]
    rec = dict(skip=None, n_all=len(rg), n_two=len(two), n_flt=len(flt), rungs=two)
    if len(flt) < MIN_RUNGS:
        rec["skip"] = "few rungs"
        return rec
    f = V2.fit_ladder([m["_K"] for m in flt], [(m["yb"] + m["ya"]) / 2 for m in flt])
    rec.update(L=f["L"], sd=f["sd"], atbound=f["atbound"])
    if f["atbound"]:
        rec["skip"] = "fit at a bound"
        return rec
    rec["z"] = (math.log(print_v) - math.log(f["L"])) / f["sd"]
    rec["gap_bp"] = (f["L"] - print_v) / print_v * 1e4
    return rec


def near_money(rungs):
    """rung with mid nearest 0.5 among the two-sided rungs (tie: lower strike). rungs sorted by strike."""
    best = None
    for m in rungs:
        d = abs((m["yb"] + m["ya"]) / 2 - 0.5)
        if best is None or d < best[0] - 1e-12:
            best = (d, m)
    return best[1] if best else None


# ------------------------------------------------------------------ data
def collect():
    """Stream panel.frames(fine=True) once: per event of the studied series, [(ts, is_fine, {id: record})]."""
    want = set(METALS) | set(PLACEBO)
    ev = {}
    nfr = nfine = 0
    first = last = None
    for fr, src in panel.frames(DATA, fine=True, with_source=True):
        nfr += 1
        nfine += src == "fine"
        ts = float(fr["ts"])
        first = ts if first is None else first
        last = ts
        per = collections.defaultdict(dict)
        for m in fr.get("markets") or []:
            if m.get("series") in want and m.get("event"):
                per[m["event"]][m["id"]] = m
        for eid, d in per.items():
            e = ev.setdefault(eid, dict(series=next(iter(d.values()))["series"], closes=set(), frames=[]))
            for m in d.values():
                if m.get("close") is not None:
                    e["closes"].add(float(m["close"]))
            e["frames"].append((ts, src == "fine", d))
    return ev, dict(nfr=nfr, nfine=nfine, first=first, last=last)


def pick(frames, close, h):
    """closest frame to close - h hours (tie: earlier), within WINDOW_S. -> (frame | None, reason)."""
    tgt = close - 3600.0 * h
    best = None
    for fr in frames:
        d = abs(fr[0] - tgt)
        if best is None or d < best[0] - 1e-9 or (abs(d - best[0]) <= 1e-9 and fr[0] < best[1][0]):
            best = (d, fr)
    if best is None or best[0] > WINDOW_S:
        return None, "no frame"
    assert best[1][0] < close, "look-ahead guard: frame at or after the close"
    return best[1], "ok"


def per_event(eid, e, pr):
    """dict h -> record (skip reason or z and depth)."""
    out = {}
    close = max(e["closes"])
    pv = pr.get(eid, {}).get("v")
    for h in HORIZONS:
        if len(e["closes"]) > 1:
            out[h] = dict(skip="close times disagree")
            continue
        if pv is None or not (float(pv) > 0):
            out[h] = dict(skip="no print (unsettled)")
            continue
        fr, why = pick(e["frames"], close, h)
        if fr is None:
            out[h] = dict(skip=why)
            continue
        ts, is_fine, d = fr
        r = ladder_z(list(d.values()), float(pv))
        r.update(ts=ts, fine=is_fine, off_min=(ts - (close - 3600.0 * h)) / 60.0, close=close, print_v=float(pv))
        nm = near_money(r["rungs"])
        if nm is not None:
            r["nm"] = dict(K=nm["_K"], mid=(nm["yb"] + nm["ya"]) / 2, yb=nm["yb"], ya=nm["ya"],
                           ybs=float(nm.get("ybs") or 0.0), yas=float(nm.get("yas") or 0.0))
        out[h] = r
    return out


# ------------------------------------------------------------------ report
def sgn(x, nd=2):
    return "-" if x is None else ("inf" if x == math.inf else "-inf" if x == -math.inf else f"{x:+.{nd}f}")


def day_of(close):
    return utc(close, "%Y-%m-%d")


def cluster_series(R, ev, series, h):
    """close-day clusters of z for the series -> sorted [(close, day, mean z)]."""
    items = []
    for eid, rec in R.items():
        if ev[eid]["series"] not in series:
            continue
        r = rec[h]
        if r.get("z") is None:
            continue
        items.append((day_of(r["close"]), r["close"], [r["z"]]))
    return V2.clusters(items)


def summarize(cl):
    st = V2.cstats([v for _, _, v in cl])
    a, b = V2.halves(cl)
    return st, a, b


def fm(x, nd=2):
    return "-" if x is None else f"{x:+.{nd}f}"


def selftest(out):
    """Agreement of ladder_z with v2.per_event on the 3 latest KXGOLDD history closes with a frame, at 8 h and 24 h."""
    ev, frames, _ = V2.load()
    pool = sorted((e["close"], eid) for eid, e in ev.items()
                  if e["series"] == "KXGOLDD" and eid in frames and e["print"] is not None)
    chosen = [eid for _, eid in pool[-3:]]
    out.append("### Self-test: ladder_z against p6_hist_pit_v2.per_event on 3 KXGOLDD history closes (panel.history_frames)\n")
    out.append("Method: v2.load() reads panel.history_markets / prints / history_frames; for each of the 3 latest KXGOLDD closes with a "
               "print and frames, v2.per_event(...) gives its z, fit L and sd at h = 8 and 24 (its frame rule: last hourly frame <= close - h). "
               "ladder_z() is then called on THE SAME frame's market records (v2.pick_frame) and the print. Pass = |dz|, |dL|/L, |dsd|/sd all <= 1e-9.\n")
    out.append("| event | h | v2 frame | v2 z | ladder_z z | |dz| | |dL|/L | |dsd|/sd | pass |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    ok = True
    n = 0
    for eid in chosen:
        e = ev[eid]
        res = V2.per_event(eid, e, frames[eid])
        for h in (8, 24):
            r2 = res[h]
            fr, _ = V2.pick_frame(frames[eid], e["close"], h)
            if fr is None or r2.get("z") is None:
                out.append(f"| {eid} | {h} | - | - | - | - | - | - | n/a (v2 has no z) |")
                continue
            mine = ladder_z(list(fr[1].values()), e["print"])
            dz = abs(mine["z"] - r2["z"])
            dL = abs(mine["L"] - r2["fit"]["L"]) / r2["fit"]["L"]
            ds = abs(mine["sd"] - r2["fit"]["sd"]) / r2["fit"]["sd"]
            p = dz <= 1e-9 and dL <= 1e-9 and ds <= 1e-9
            ok &= p
            n += 1
            out.append(f"| {eid} | {h} | {utc(fr[0])} | {r2['z']:+.9f} | {mine['z']:+.9f} | {dz:.1e} | {dL:.1e} | {ds:.1e} | {'PASS' if p else 'FAIL'} |")
    out.append("")
    out.append(f"Self-test result: {'PASS' if ok and n >= 3 else 'FAIL'} ({n} comparisons; tolerance 1e-9).")
    out.append("")
    return ok and n >= 3


def main():
    run_self = "--no-selftest" not in sys.argv
    out = []
    P = out.append
    P("# P6 forward test of LADDERFAIR-616 (script p6_ladderfair616_forward.py)\n")
    P("Pre-registered in the 'Kill condition' of research/ideas/LADDERFAIR-616.md. Read-only, deterministic. Fit and z = research/notes/code/p6_hist_pit_v2.py "
      "(IMPORTED: fit_ladder, filt, two_sided, cstats, clusters, halves; z = (ln print - ln L)/sd as in v2.per_event).")
    P("Data: RECORDED frames with depth, `panel.frames(data, fine=True)` (30-minute frames + near-close frames; NOT history_frames); settlement print `panel.prints(data)`. "
      "Frame rule: the frame closest to close - h (h = 8, 24 h), tie -> earlier, window +-15 min, else skipped. Rungs: v2.filt (two-sided, spread <= 0.10, mid in [0.02, 0.98]), >= 5.")
    P("Near-close (fine) frames only cover the last 3 h before a close, so at 8 h and 24 h every frame used is a 30-minute frame; fine frames are read but cannot be picked.")
    P("")
    st_ok = None
    if run_self:
        st_ok = selftest(out)

    ev, info = collect()
    pr = panel.prints(DATA)
    R = {eid: per_event(eid, e, pr) for eid, e in sorted(ev.items(), key=lambda kv: (max(kv[1]["closes"]) if kv[1]["closes"] else 0, kv[0]))}

    P("## 0. Data actually available\n")
    P(f"- frames read: {info['nfr']} ({info['nfine']} near-close fine frames), from {utc(info['first']) if info['first'] else '-'} to {utc(info['last']) if info['last'] else '-'}.")
    for s in METALS + PLACEBO:
        es = sorted((max(e["closes"]), eid) for eid, e in ev.items() if e["series"] == s and e["closes"])
        settled = [eid for _, eid in es if pr.get(eid, {}).get("v") is not None]
        P(f"- {s}: {len(es)} recorded events ({len(settled)} with a settlement print); closes: " + (", ".join(f"{utc(c, '%m-%d %H:%MZ')}{'' if eid in settled else ' (unsettled)'}" for c, eid in es) or "none"))
    mdays = sorted({day_of(max(e['closes'])) for eid, e in ev.items() if e['series'] in METALS and e['closes'] and pr.get(eid, {}).get('v') is not None})
    P(f"- recorded gold+silver daily CLOSE DAYS with a settlement print: {len(mdays)} ({', '.join(mdays) or 'none'}).")
    P("")

    P("## 1. Per event (frame used, fit, z, depth at the rung nearest the money)\n")
    P("`off` = minutes of the frame after (+) or before (-) close - h. `NM` = rung nearest 0.5 mid: strike, mid, YES bid / ask, ybs = YES bid size (= NO ask size: the side a NO buyer takes, the lean's side), yas = YES ask size. `>=20` is on ybs.\n")
    P("| series | close (UTC) | h | status | frame used (ts, kind, off min) | rungs all/two/flt | L | sd | print | z | gap bp | NM strike | NM mid | NM yb/ya | ybs | yas | ybs>=20 |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    skips = collections.Counter()
    for eid, rec in R.items():
        e = ev[eid]
        for h in HORIZONS:
            r = rec[h]
            if r.get("skip"):
                skips[(e["series"], h, r["skip"])] += 1
                extra = ""
                if "ts" in r:
                    extra = f"{utc(r['ts'])} {'fine' if r['fine'] else '30m'} {r['off_min']:+.0f}"
                P(f"| {e['series']} | {utc(max(e['closes'])) if e['closes'] else '-'} | {h} | SKIP: {r['skip']} | {extra or '-'} | " + " | ".join(["-"] * 12) + " |")
                continue
            nm = r.get("nm")
            P(f"| {e['series']} | {utc(r['close'])} | {h} | ok | {utc(r['ts'])} {'fine' if r['fine'] else '30m'} {r['off_min']:+.0f} | {r['n_all']}/{r['n_two']}/{r['n_flt']} | "
              f"{r['L']:.2f} | {r['sd']:.5f} | {r['print_v']:.2f} | {r['z']:+.2f} | {r['gap_bp']:+.1f} | "
              f"{nm['K']:.2f} | {nm['mid']:.3f} | {nm['yb']:.2f}/{nm['ya']:.2f} | {nm['ybs']:.1f} | {nm['yas']:.1f} | {'yes' if nm['ybs'] >= MIN_SIZE else 'NO'} |")
    P("")
    P("Skipped (and counted): " + ("; ".join(f"{s} h{h} {why}: {c}" for (s, h, why), c in sorted(skips.items())) or "none") + ".")
    P("")

    # ---------------- summary
    summ = {}
    P("## 2. Per horizon: close days, mean z, t on close-day clusters, halves, placebo, depth  (NOT EVIDENCE below 30 days)\n")
    P("| h | metal close days n | mean z | t | first half mean z (n) | second half mean z (n) | placebo WTI days n | placebo mean z | placebo t | metal events with depth | median ybs | share ybs >= 20 | median yas |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        cl = cluster_series(R, ev, METALS, h)
        st, a, b = summarize(cl)
        pcl = cluster_series(R, ev, PLACEBO, h)
        pst = V2.cstats([v for _, _, v in pcl])
        ms = [r[h]["nm"] for r in R.values() if r[h].get("z") is not None and r[h].get("nm")]
        ybs = [x["ybs"] for x in ms]
        yas = [x["yas"] for x in ms]
        summ[h] = dict(n=st["n"], st=st, a=a, b=b, pst=pst, ybs=ybs)
        P(f"| {h} | {st['n']} | {fm(st['mean'])} | {sgn(st['t'])} | {fm(float(np.mean(a))) if a else '-'} ({len(a)}) | {fm(float(np.mean(b))) if b else '-'} ({len(b)}) | "
          f"{pst['n']} | {fm(pst['mean'])} | {sgn(pst['t'])} | {len(ms)} | {statistics.median(ybs) if ybs else '-'} | "
          f"{('%.2f' % (sum(1 for x in ybs if x >= MIN_SIZE) / len(ybs))) if ybs else '-'} | {statistics.median(yas) if yas else '-'} |")
    P("")
    P("Clusters per horizon (gold+silver mean z per UTC close day): " + "; ".join(
        f"h{h}: " + (", ".join(f"{d} {v:+.2f}" for _, d, v in cluster_series(R, ev, METALS, h)) or "none") for h in HORIZONS))
    P("Placebo clusters (KXWTI): " + "; ".join(
        f"h{h}: " + (", ".join(f"{d} {v:+.2f}" for _, d, v in cluster_series(R, ev, PLACEBO, h)) or "none") for h in HORIZONS))
    P("")

    # ---------------- verdict (fixed in advance)
    n_days = min(summ[h]["n"] for h in HORIZONS)
    if n_days < MIN_DAYS:
        verdict = f"NOT ENOUGH DAYS: {n_days} of {MIN_DAYS}"
        checks = None
    else:
        checks = {}
        for h in HORIZONS:
            s = summ[h]
            t = s["st"]["t"]
            pt = s["pst"]["t"]
            checks[h] = dict(
                halves=bool(s["a"]) and bool(s["b"]) and float(np.mean(s["a"])) < 0 and float(np.mean(s["b"])) < 0,
                t=t is not None and s["st"]["mean"] < 0 and abs(t) >= BAR_T,
                placebo=pt is not None and abs(pt) < PLACEBO_T,
                depth=bool(s["ybs"]) and statistics.median(s["ybs"]) >= MIN_SIZE)
        verdict = "LEAN CONFIRMED" if all(all(c.values()) for c in checks.values()) else "CLOSED AS SAMPLE EFFECT"
    P("## 3. Pre-registered verdict\n")
    P(f"close days with a valid z (smaller over the two horizons): {n_days}; recorded close days with a print: {len(mdays)}; threshold {MIN_DAYS}.")
    if checks:
        for h, c in checks.items():
            P(f"- h{h}: " + ", ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in c.items()))
    else:
        P(f"- fewer than {MIN_DAYS} close days: every number above is a small-n description of {n_days} days and is NOT evidence; no pass/fail on the other conditions is formed.")
    if st_ok is not None:
        P(f"- self-test vs p6_hist_pit_v2: {'PASS' if st_ok else 'FAIL'}.")
    P("")
    P(f"VERDICT: {verdict}")
    print("\n".join(out))


if __name__ == "__main__":
    main()
