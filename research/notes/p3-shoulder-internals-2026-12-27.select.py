#!/usr/bin/env python3
"""Stage 1 of p3-shoulder-internals-2026-12-27 (see the .prereg.txt): QUOTES ONLY.

Replays the entry filter of strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py (l.38-107) on every KXNATGASD event in
Kalshi's hourly history (H) and in the engine's recorded frames (R), freezes which rungs it takes and every other rung of
the cell with its class, and writes research/notes/p3-shoulder-internals-2026-12-27.taken.frozen.json.

This file never reads an outcome: it does not import or call panel.outcomes / panel.prints / settled.json.

  python3 -I research/notes/p3-shoulder-internals-2026-12-27.select.py > research/notes/p3-shoulder-internals-2026-12-27.select.out.txt
"""
import hashlib
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import panel                      # noqa: E402
from engine.fees import fee as engine_fee      # noqa: E402

DATA = ROOT / "data"
OUT = pathlib.Path(__file__).with_name("p3-shoulder-internals-2026-12-27.taken.frozen.json")
SERIES = "KXNATGASD"
# the seated parameters of P3-03 (PARAMS in the bot file)
P = {"h_lo": 0.6, "h_hi": 1.25, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25, "shrink": 0.55,
     "edge_min": 0.04, "max_rungs": 3, "px_cap": 0.92}
HIST_DEPTH = 20.0

CFG = json.loads((ROOT / "config" / "fund.json").read_text())


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(ts))


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def cell_rungs(rungs):
    """The bot's per-rung arithmetic, line for line, then the classes. `rungs` are the event's market dicts of one
    frame in frame order. Returns (list of rung records with class, number of TAKEN)."""
    cands = []
    for m in rungs:
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            continue
        if round(ya - yb, 4) > P["max_spread"] + 1e-9:
            continue
        mid = 0.5 * (yb + ya)
        if not (P["mid_lo"] <= mid < P["mid_hi"]):
            continue
        na = round(1.0 - yb, 4)
        p_yes = P["shrink"] * mid
        cost_per = na + engine_fee(CFG, m, na, 100) / 100.0     # ctx.cost_per
        fee = cost_per - na
        edge = (1.0 - p_yes) - na - fee
        f = m.get("fee") or []
        cands.append({"id": m["id"], "strike_type": (m.get("strike") or {}).get("type"),
                      "strike": (m.get("strike") or {}).get("floor"), "yb": yb, "ya": ya, "mid": mid, "na": na,
                      "fee": fee, "edge": edge, "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0,
                      "ybs": float(m.get("ybs") or 0.0), "cls": None, "rank": None})
    passers = []
    for c in cands:
        if c["edge"] < P["edge_min"]:
            c["cls"] = "REJ_EDGE"
        elif c["na"] > P["px_cap"]:
            c["cls"] = "REJ_PX"
        else:
            passers.append(c)
    passers.sort(key=lambda c: -c["edge"])           # stable, as the bot's list.sort
    for i, c in enumerate(passers):
        c["rank"] = i + 1
        c["cls"] = "TAKEN" if i < int(P["max_rungs"]) else "REJ_MAXR"
    return cands, sum(1 for c in cands if c["cls"] == "TAKEN")


def scan(frames, src):
    """{event: {"close", "frames": [(ts, h, cands, n_taken)]}} for the frames inside the bot's window."""
    ev = {}
    n_frames = n_used = 0
    last_ts = None
    for fr in frames:
        n_frames += 1
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        last_ts = ts
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") != SERIES or m.get("stale"):
                continue
            close = m.get("close")
            if not close or close <= ts:
                continue
            per.setdefault((m["event"], close), []).append(m)
        for (e, close), rungs in per.items():
            h = (close - ts) / 3600.0
            rec = ev.setdefault(e, {"close": close, "frames": [], "seen": 0})
            rec["seen"] += 1
            if not (P["h_lo"] <= h <= P["h_hi"]):
                continue
            cands, n_taken = cell_rungs(rungs)
            n_used += 1
            rec["frames"].append((ts, h, cands, n_taken, len(rungs)))
    return ev, n_frames, n_used, last_ts


def pick(rec):
    """(status, primary frame tuple or None, first eligible frame tuple or None)."""
    frs = rec["frames"]
    if not frs:
        return "no_window_frame", None, None
    elig = [f for f in frs if f[3] > 0]
    if elig:
        return "eligible", elig[-1], elig[0]
    return "no_eligible_frame", frs[-1], None


def frame_json(f):
    ts, h, cands, n_taken, n_rungs = f
    return {"ts": ts, "ts_utc": utc(ts), "h": h, "rungs_in_frame": n_rungs, "cell": cands, "n_taken": n_taken}


def main():
    hist, hn, hu, hlast = scan(panel.history_frames(str(DATA)), "H")
    rec, rn, ru, rlast = scan(panel.frames(str(DATA)), "R")
    overlap = sorted(set(hist) & set(rec))
    events = []
    for src, ev in (("H", hist), ("R", rec)):
        for e, r in ev.items():
            if src == "H" and e in rec:
                continue                                  # counted once, in R
            status, prim, first = pick(r)
            row = {"src": src, "event": e, "close": r["close"], "day": day_of(r["close"]), "status": status,
                   "frames_in_window": len(r["frames"]), "primary": frame_json(prim) if prim else None,
                   "first": frame_json(first) if (first and src == "R") else None}
            events.append(row)
    events.sort(key=lambda x: (x["close"], x["src"]))
    frozen = {"series": SERIES, "params": P, "hist_depth_assumed": HIST_DEPTH, "events": events}
    blob = json.dumps(frozen, sort_keys=True, indent=1)
    OUT.write_text(blob + "\n", encoding="utf-8")
    sha = hashlib.sha256((blob + "\n").encode("utf-8")).hexdigest()

    print("P3-03 shoulder internals, stage 1 (select): quotes only, no outcome is read here")
    print("Entry filter replayed from strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py l.38-107, params " + json.dumps(P))
    print("H = Kalshi history candles: yb/ya are the CLOSING bid/ask of the hour, one quote an hour, size 0 / unknown;"
          f" displayed depth ASSUMED = {HIST_DEPTH:g} per side (as backtest.py --mode history).")
    print("R = engine recorded frames (panel.frames, no fine), real displayed size.")
    print(f"H: {hn} history frames scanned, {hu} KXNATGASD event-frames inside the window 0.6-1.25 h; last history frame {utc(hlast) if hlast else 'n/a'}")
    print(f"R: {rn} recorded frames scanned, {ru} KXNATGASD event-frames inside the window; last recorded frame {utc(rlast) if rlast else 'n/a'}")
    print(f"events in both H and R (counted once, in R): {len(overlap)} {overlap}")
    print(f"frozen file: {OUT.name}  sha256 {sha}")
    print()
    by = {}
    for x in events:
        by.setdefault((x["src"], x["status"]), []).append(x)
    for k in sorted(by):
        print(f"events {k[0]} status {k[1]}: {len(by[k])}")
    nonG = sum(1 for x in events if x["primary"] for c in x["primary"]["cell"] if c["cls"] == "TAKEN" and c["strike_type"] != "greater")
    print(f"TAKEN rungs whose strike type is not 'greater' (the rule never reads it): {nonG}")
    hs = sorted({round(x["primary"]["h"], 3) for x in events if x["primary"]})
    print(f"hours to close of the primary frames: {hs}")
    print()
    print("A. THE LIST (primary = LAST eligible frame in the window; rungs TAKEN, best edge first; mid, NO ask, fee are per contract)")
    print("src  close day   frame (UTC)        h     cell rungs  taken  rungs: strike  YESmid  NOask  fee   edge   shown")
    for x in events:
        p = x["primary"]
        if p is None:
            print(f"{x['src']}    {x['day']}  (no frame in the window; {x['status']})")
            continue
        taken = sorted((c for c in p["cell"] if c["cls"] == "TAKEN"), key=lambda c: c["rank"])
        txt = "; ".join(f"T{c['strike']:.3f} {c['mid'] * 100:.1f}c {c['na']:.2f} {c['fee']:.4f} {c['edge']:+.3f} {c['ybs']:g}" for c in taken)
        print(f"{x['src']}    {x['day']}  {p['ts_utc']}  {p['h']:.3f}  {len(p['cell']):>3}        {len(taken)}      {txt if txt else '-'}")
    print()
    print("A2. R events: FIRST eligible frame (the live bot's first tick in the window; descriptive variant, never pooled with the primary)")
    for x in events:
        if x["first"] is None:
            continue
        p, q = x["first"], x["primary"]
        taken = sorted((c for c in p["cell"] if c["cls"] == "TAKEN"), key=lambda c: c["rank"])
        txt = "; ".join(f"T{c['strike']:.3f} {c['mid'] * 100:.1f}c {c['na']:.2f} {c['edge']:+.3f} {c['ybs']:g}" for c in taken)
        same = [c["id"] for c in taken] == [c["id"] for c in sorted((c for c in q["cell"] if c["cls"] == "TAKEN"), key=lambda c: c["rank"])]
        print(f"R    {x['day']}  first {p['ts_utc']} h {p['h']:.3f}  taken {len(taken)}  {txt}   (same rungs as primary: {same})")
    print()
    print("Class counts of the cell rungs at the primary frame (rungs in the 10-25c band with spread <= 5c):")
    cnt = {}
    for x in events:
        if x["primary"] is None:
            continue
        for c in x["primary"]["cell"]:
            cnt[(x["src"], c["cls"])] = cnt.get((x["src"], c["cls"]), 0) + 1
    for k in sorted(cnt):
        print(f"  {k[0]} {k[1]}: {cnt[k]}")


if __name__ == "__main__":
    main()
