#!/usr/bin/env python3
"""P6 quant: FROZEN, outcome-free-until-the-print scorer for the 2026-12-31 22:00Z metals close (read-only, markdown).

Seven ladders settle on two prints (gold 5 PM EST close: KXGOLDD, KXGOLDW, KXGOLDMON, KXGOLDDIRY; silver: KXSILVERD,
KXSILVERW, KXSILVERMON).  Pre-registration: research/notes/p6-yearend-1231-prereg-2026-12-31.md (read it first).

    python3 -I research/notes/code/p6_yearend_1231_score.py                      # the registered run (from the repo root)
    python3 -I research/notes/code/p6_yearend_1231_score.py --dry-run [--offsets 180 120 90 60 30 10] [--entry-offset 180]   # SMOKE, NOT A RESULT
    python3 -I research/notes/code/p6_yearend_1231_score.py --selftest
    python3 -I research/notes/code/p6_yearend_1231_score.py --rehearse                     # SYNTHETIC mechanics check, not data

Reads ONLY: data/snaps/<UTC day>/*.json.gz (the close day and the days back to the earliest context offset) and
data/fine/<close day>/*.json.gz (its last 3.5 h; raw fine days are deleted 2 days after they are filed, so run within 48 h of the
close) -- files whose name time is after the close are never opened and every frame with ts > close is dropped --, then
data/meta/settle_values.json (the print), data/meta/settled.json (rung results) and, for the hash line, this file and the prereg.
Never data/meta/panel, never the hold-out, never the connector, never a clock: the same ledger prints the same text.  Writes
nothing.  stdlib only.  Exit 0 whenever the ledger has no print yet.

Definitions (fixed before any print exists; nothing is tuned afterwards):
  FRAME for offset m = the LATEST recorded frame with close-60m-900s <= ts <= close-60m (at or before the offset instant, never
    after it, never after the close) that holds at least one row of the event (rows that carry `pv` are volume-step rows and are
    ignored).  Frames in that window that hold no row of the event are skipped and counted.  No frame -> said, nothing computed.
    REGISTERED offsets: 60, 30, 10 minutes before the close (tolerance 15 min).  CONTEXT offsets 8700, 4320, 1440, 360 (= 120, 72, 24, 6 trading hours of the 12-25 note), 180, 120 are printed with the same code and
    never vote in the 612 tally (they exist because the ladders are thin in the last hour: the prereg explains); tolerance 35 min there
    because only 30.5-minute frames exist more than 3 h before a close.  A frame is never replaced by another once chosen (no fall-back on the median).
  RUNG TYPES.  greater (YES iff S > floor): CDF point (floor, mid).  less (YES iff S < cap): CDF point (cap, 1 - mid).  between
    (floor <= S < cap): no CDF point (not a threshold), kept for the calibration only.  Any other type: ignored and counted.
    (Every recorded rung of these seven series is `greater`: the script prints the tally it saw.)
  LADDER RUNGS = two-sided (yb and ya present, ya >= yb), spread <= 0.10 (rounded to 1e-6), mid = (yb+ya)/2 in [0.02, 0.98].
  MEDIAN = strike where mid crosses 0.5, linear between the first adjacent pair (sorted by strike) with mid_i >= 0.5 > mid_{i+1}
    (the definition of p6_yearend_median_gap.py; non-monotone pairs are counted, never repaired).  Q25 / Q75 = the same rule at
    mid 0.75 / 0.25.  WIDTH = Q75 - Q25.
  THIN = fewer than 5 ladder rungs: flagged, still used.
  SPOT = perp ref / cs of the frame.  Stale = `stale_ref` set, or ref_ts older than 600 s: flagged, excluded from the benchmark.
  PIT(S) = 1 - (mids linearly interpolated at S); S outside the ladder's strikes -> censored (PIT <= or >= the edge value).
  CALIBRATION (per event, per offset) = mean over the LADDER RUNGS of (settled payout - mid), cents.  One event = ONE bet.
  CELLS (information only), entry = the close-60 frame, TAKER, as scripts/cell.py: two-sided rungs with 0 < yb < ya < 1, spread
    <= 5c, YES mid in [10, 25)c -> buy NO at 1 - yb; YES mid in [75, 90)c -> buy YES at ya.  Fee = engine/fees.py kalshi_fee(px,
    100, mult) / 100 at the price paid.  net = (payoff - price - fee) * 100 cents; one number per event = mean over its rungs.
  Outcomes: the print S is data/meta/settle_values.json[event]['v']; rung payouts are data/meta/settled.json.  Nothing is
    derived from S when settled.json lacks a rung (it is reported as pending).  No print -> 'NO PRINT YET: nothing scored'.
"""
import argparse
import collections
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
import gzip

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
PREREG = "research/notes/p6-yearend-1231-prereg-2026-12-31.md"
PERP = {"gold": "P:KXGOLDPERP", "silver": "P:KXSILVERPERP"}
LIVE = [("K:KXGOLDD-26DEC3117", "gold", "GOLDD"), ("K:KXGOLDW-26DEC3117", "gold", "GOLDW"),
        ("K:KXGOLDMON-26DEC3117", "gold", "GOLDMON"), ("K:KXGOLDDIRY-26DEC31H1700", "gold", "GOLDDIRY"),
        ("K:KXSILVERD-26DEC3117", "silver", "SILVERD"), ("K:KXSILVERW-26DEC3117", "silver", "SILVERW"),
        ("K:KXSILVERMON-26DEC3117", "silver", "SILVERMON")]
CLOSE_LIVE = 1798754400.0          # 2026-12-31 22:00:00Z = 5 PM EST
DRY = [("K:KXGOLDD-26DEC3017", "gold", "GOLDD"), ("K:KXSILVERD-26DEC3017", "silver", "SILVERD")]
CLOSE_DRY = 1798668000.0           # 2026-12-30 22:00:00Z
REG = (60, 30, 10)                 # the registered offsets (minutes before the close): the only ones that can vote
CTX = (8700, 4320, 1440, 360, 180, 120)  # CONTEXT offsets: printed, never a vote. 8700 / 4320 / 1440 / 360 min = 120 / 72 / 24 / 6 TRADING hours of the
                                   # 12-25 note (weekend closure only, p6_yearend_median_gap.py convention); 180 and 120 min are extra.
OFFSETS = tuple(sorted(set(REG) | set(CTX), reverse=True))
TOL = 900.0                        # registered offsets: 15 min
TOL_CTX = 2100.0                   # context offsets: 35 min (only 30.5-minute frames exist more than 3 h before a close)
STALE_AGE = 600.0
THIN = 5                           # fewer ladder rungs than this is flagged THIN (still used, never hidden)
FINE_CAP = 600                     # config/fund.json fine.max_rows
SPREAD_LADDER = 0.10
MID_LO, MID_HI = 0.02, 0.98
CELL_SPREAD_C = 5.0
CELLS = (("NO on YES mid 10-25c", 10.0, 25.0, "no"), ("YES on YES mid 75-90c", 75.0, 90.0, "yes"))
VERDICT = "ONE CLOSE: LEAD OR NULL, NOT EVIDENCE"
NOT_EVIDENCE = "n=1, not evidence"
REGISTERED_GAP_SIGN = "+"          # DIRY median above MON median (research/notes/p6-yearend-median-gap-2026-12-25.md)


# ------------------------------------------------------------------------------------------------ small helpers
def olab(o):
    return f"close-{o}" + ("" if o in REG else " (context)")


def utc(ts):
    return "n/a" if ts is None else datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%M:%SZ")


def day_of(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def day_start(day):
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def fnum(x, d=2, sign=False):
    if x is None:
        return "n/a"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def sha256_of(path):
    p = Path(path)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def read_json(rel):
    p = DATA / "meta" / rel
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return {}


def fee_pc(px, mult=1.0):
    """engine/fees.py kalshi_fee(px, 100, mult) / 100: dollars per contract on a 100-lot, rounded up to the cent on the lot."""
    qty = 100
    raw = 0.07 * (mult if mult is not None else 1.0) * qty * max(0.0, px * (1.0 - px))
    f = math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0
    return f / float(qty)


def crossing(rungs, level):
    """(value, (k0, k1)) strike where mid crosses `level`: first adjacent pair with m_i >= level > m_{i+1}; else (None, None)."""
    for (k0, m0), (k1, m1) in zip(rungs, rungs[1:]):
        if m0 >= level > m1:
            return k0 + (m0 - level) / (m0 - m1) * (k1 - k0), (k0, k1)
    return None, None


def n_nonmono(rungs):
    return sum(1 for a, b in zip(rungs, rungs[1:]) if b[1] > a[1] + 1e-9)


def cdf_at(rungs, s):
    """(PIT, flag): the ladder's own CDF at s = 1 - interpolated mid.  flag 'low'/'high' = s outside the strikes (censored)."""
    if len(rungs) < 2:
        return None, "n/a"
    if s < rungs[0][0]:
        return 1.0 - rungs[0][1], "low"
    if s > rungs[-1][0]:
        return 1.0 - rungs[-1][1], "high"
    for (k0, m0), (k1, m1) in zip(rungs, rungs[1:]):
        if k0 <= s <= k1:
            m = m0 if k1 == k0 else m0 + (m1 - m0) * (s - k0) / (k1 - k0)
            return 1.0 - m, ""
    return None, "n/a"


# ------------------------------------------------------------------------------------------------ ledger reading
def load_frames(close, eids, pids, back=None):
    """Frames of the close day(s), ts <= close only.  Returns (frames, info).  A frame keeps only the rows of the wanted events."""
    lo = close - 3.5 * 3600.0          # fine frames exist only in the last 3 h of a market
    back = (max(OFFSETS) * 60.0 + TOL_CTX) if back is None else back
    days = sorted({day_of(close - k * 3600.0) for k in range(0, int(back // 3600) + 2)} | {day_of(close - back)})
    frames, info = [], collections.Counter()
    for day in days:
        base = day_start(day)
        for kind in ("snaps", "fine"):
            d = DATA / kind / day
            if not d.is_dir():
                continue
            for p in sorted(d.glob("*.json.gz")):
                stamp = p.name[:-len(".json.gz")]
                if not stamp.isdigit() or len(stamp) not in (4, 6):
                    continue
                fts = base + int(stamp[:2]) * 3600 + int(stamp[2:4]) * 60 + (int(stamp[4:6]) if len(stamp) == 6 else 0)
                if fts > close:
                    info["files_not_opened_after_close"] += 1
                    continue
                if (kind == "fine" and fts < lo - 120) or (kind == "snaps" and fts < close - back - 1900.0):
                    continue
                try:
                    fr = json.load(gzip.open(p, "rt"))
                except (OSError, ValueError, EOFError):
                    info["unreadable"] += 1
                    continue
                ts = fr.get("ts")
                if ts is None or ts > close or fr.get("ok") is False:
                    info["dropped_after_close_or_not_ok"] += 1
                    continue
                rows = {e: [] for e in eids}
                n_rows = n_at = 0
                for m in fr.get("markets") or []:
                    if "pv" in m:
                        continue
                    n_rows += 1
                    n_at += 1 if m.get("close") == close else 0
                    if m.get("event") in rows:
                        rows[m["event"]].append(m)
                perps = {k: v for k, v in (fr.get("perps") or {}).items() if k in pids}
                frames.append({"ts": float(ts), "src": kind, "path": str(p.relative_to(ROOT)), "rows": rows, "n_rows": n_rows, "n_at": n_at,
                               "perps": perps})
                info[kind] += 1
    frames.sort(key=lambda f: (f["ts"], 0 if f["src"] == "snaps" else 1))
    return frames, info


def rung_of(m):
    """Normalise one market row.  cdf = (strike, P(S > strike)) for greater / less rungs, else None."""
    st = m.get("strike") or {}
    t, fl, cp = st.get("type"), st.get("floor"), st.get("cap")
    yb, ya = m.get("yb"), m.get("ya")
    two = yb is not None and ya is not None and ya >= yb
    mid = (yb + ya) / 2.0 if two else None
    fee = m.get("fee") or []
    mult = fee[1] if len(fee) > 1 and fee[1] is not None else 1.0
    cdf = None
    if two and t == "greater" and fl is not None:
        cdf = (float(fl), mid)
    elif two and t == "less" and cp is not None:
        cdf = (float(cp), 1.0 - mid)
    return {"id": m.get("id"), "type": t, "floor": fl, "cap": cp, "yb": yb, "ya": ya, "two": two, "mid": mid, "cdf": cdf,
            "ybs": m.get("ybs"), "yas": m.get("yas"), "mult": mult}


def ladder_of(rungs):
    """The LADDER RUNGS of the definition: sorted [(strike, P(S>strike))]."""
    out = []
    for r in rungs:
        if r["cdf"] is None or round(r["ya"] - r["yb"], 6) > SPREAD_LADDER:
            continue
        if MID_LO - 1e-9 <= r["mid"] <= MID_HI + 1e-9:
            out.append(r["cdf"])
    return sorted(out)


def tol_of(offset):
    return TOL if offset in REG else TOL_CTX


def pick_frame(frames, eid, target, tol):
    """Latest frame with target-tol <= ts <= target that holds >=1 row of the event.  Returns (frame, skipped_empty)."""
    skipped = 0
    for f in reversed(frames):
        if f["ts"] > target:
            continue
        if f["ts"] < target - tol:
            break
        if f["rows"][eid]:
            return f, skipped
        skipped += 1
    return None, skipped


def spot_of(frame, pid):
    p = frame["perps"].get(pid)
    if not p or not p.get("ref") or not p.get("cs"):
        return None, "no perp record"
    flag = ""
    if p.get("stale_ref"):
        flag = "STALE(stale_ref)"
    elif p.get("ref_ts") and frame["ts"] - p["ref_ts"] > STALE_AGE:
        flag = f"STALE(ref_ts {frame['ts'] - p['ref_ts']:.0f}s old)"
    return p["ref"] / p["cs"], flag


# ------------------------------------------------------------------------------------------------ one event
def snapshot(frames, ev, offset, close):
    """Everything computed from the frame of one offset (no outcome)."""
    eid, metal = ev[0], ev[1]
    target = close - 60.0 * offset
    f, skipped = pick_frame(frames, eid, target, tol_of(offset))
    out = {"offset": offset, "target": target, "frame": f, "skipped_empty": skipped}
    if f is None:
        return out
    rungs = [rung_of(m) for m in f["rows"][eid]]
    lad = ladder_of(rungs)
    med, br = crossing(lad, 0.5)
    q25, _ = crossing(lad, 0.75)
    q75, _ = crossing(lad, 0.25)
    spot, sflag = spot_of(f, PERP[metal])
    out.update(rungs=rungs, ladder=lad, median=med, bracket=br, q25=q25, q75=q75,
               width=(q75 - q25) if q25 is not None and q75 is not None else None, nonmono=n_nonmono(lad),
               n_two=sum(1 for r in rungs if r["two"]), spot=spot, sflag=sflag, lag=(target - f["ts"]) / 60.0)
    why = None
    if med is None:
        if len(lad) < 2:
            why = f"only {len(lad)} ladder rung(s)"
        elif lad[0][1] < 0.5:
            why = "every ladder mid < 0.5 (S priced below the lowest ladder strike)"
        elif lad[-1][1] >= 0.5:
            why = "every ladder mid >= 0.5 (S priced above the highest ladder strike)"
        else:
            why = "no 0.5 crossing in strike order (non-monotone)"
    out["why_no_median"] = why
    return out


def scoring(snap, ev, S, results):
    """Outcome-dependent numbers of one snapshot, given the print S and the settled.json results."""
    out = {}
    med, spot = snap.get("median"), snap.get("spot")
    ok_spot = spot is not None and not snap.get("sflag")
    out["err"] = med - S if med is not None else None
    out["err_bp"] = out["err"] / S * 1e4 if out["err"] is not None else None
    out["perp_err"] = spot - S if ok_spot else None
    out["perp_err_bp"] = out["perp_err"] / S * 1e4 if out["perp_err"] is not None else None
    out["pit"], out["pit_flag"] = cdf_at(snap["ladder"], S)
    # calibration over the LADDER RUNGS (same filter as the median), results from settled.json only
    diffs, pend, mism = [], 0, 0
    for r in snap["rungs"]:
        if r["two"] and round(r["ya"] - r["yb"], 6) <= SPREAD_LADDER and MID_LO - 1e-9 <= r["mid"] <= MID_HI + 1e-9:
            res = results.get(r["id"])
            if res is None:
                pend += 1
                continue
            diffs.append(float(res[0]) - r["mid"])
            if r["type"] == "greater" and r["floor"] is not None and (1.0 if S > r["floor"] else 0.0) != float(res[0]):
                mism += 1
    out["calib"] = sum(diffs) / len(diffs) * 100.0 if diffs else None
    out["calib_n"], out["calib_pending"], out["result_mismatch"] = len(diffs), pend, mism
    return out


def cell_rows(snap, results, side, lo, hi):
    """Rungs of the cell at the entry frame: [(id, mid_c, px, net_c or None, payoff or None)]."""
    rows = []
    for r in snap["rungs"]:
        yb, ya = r["yb"], r["ya"]
        if r["type"] != "greater" or yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        if round((ya - yb) * 100.0, 6) > CELL_SPREAD_C + 1e-9:
            continue
        mid = (yb + ya) * 50.0
        if not lo - 1e-9 <= mid < hi - 1e-9:
            continue
        px = (1.0 - yb) if side == "no" else ya
        res = results.get(r["id"])
        net = None
        if res is not None:
            win = (1.0 - float(res[0])) if side == "no" else float(res[0])
            net = (win - px - fee_pc(px, r["mult"])) * 100.0
        rows.append((r["id"], mid, px, net, None if res is None else float(res[0])))
    return rows


def rehearsal_inputs():
    """SYNTHETIC: the live-mode paths that need a print (612 table, per-metal table, calibration) cannot run before 22:00Z, so
    rehearse them on the settled 12-30 daily rows relabelled as the seven 12-31 events (DIRY shifted +10 dollars by construction),
    with the 12-30 prints and results re-keyed.  In memory only; mechanics, not data."""
    import copy
    frames, info = load_frames(CLOSE_DRY, [e[0] for e in DRY], set(PERP.values()))
    prints, settled = read_json("settle_values.json"), read_json("settled.json")
    src = {"gold": DRY[0][0], "silver": DRY[1][0]}
    fp, fs = {}, {}
    out = []
    for f in frames:
        g = dict(f)
        g["rows"] = {}
        for eid, metal, _ in LIVE:
            dx = 10.0 if eid.startswith("K:KXGOLDDIRY") else 0.0
            S = float(prints[src[metal]]["v"])
            fp[eid] = {"v": S, "ts": CLOSE_DRY + 55, "close": CLOSE_DRY}
            rows = []
            for m in f["rows"][src[metal]]:
                m = copy.deepcopy(m)
                fl = m["strike"]["floor"] + dx
                m.update(event=eid, id=f"{eid}-T{fl}", close=CLOSE_DRY)
                m["strike"]["floor"] = fl
                fs[m["id"]] = [1.0 if S > fl else 0.0, 0]
                rows.append(m)
            g["rows"][eid] = rows
        out.append(g)
    return out, info, fp, fs


# ------------------------------------------------------------------------------------------------ report
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--dry-run", action="store_true", help="SMOKE: the identical code path on the settled 2026-12-30 daily events")
    ap.add_argument("--offsets", nargs="+", type=int, default=None, help="dry-run only; must include 60 (default: 8700 4320 1440 360 180 120 60 30 10)")
    ap.add_argument("--entry-offset", type=int, default=60, help="dry-run only: the offset of the cells' entry frame (registered: 60)")
    ap.add_argument("--rehearse", action="store_true", help="SYNTHETIC mechanics rehearsal of the live paths on relabelled 12-30 rows (not data)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if (a.offsets is not None or a.entry_offset != 60) and not a.dry_run:
        ap.error("--offsets / --entry-offset are allowed only with --dry-run: the registered run uses 8700 4320 1440 360 180 120 (context) and 60 30 10 (registered) and nothing else")
    offsets = tuple(sorted(a.offsets, reverse=True)) if a.offsets else OFFSETS
    entry = a.entry_offset
    if entry not in offsets:
        ap.error(f"--offsets must include the entry offset {entry} (the frame the cells are entered at)")
    if a.rehearse and (a.dry_run or a.offsets is not None or a.entry_offset != 60):
        ap.error("--rehearse takes no other option")
    events, close = (DRY, CLOSE_DRY) if a.dry_run else ((LIVE, CLOSE_DRY) if a.rehearse else (LIVE, CLOSE_LIVE))
    eids = [e[0] for e in events]
    me = Path(__file__).resolve()
    me_sha = sha256_of(me)
    pre = ROOT / PREREG
    pre_txt = pre.read_text() if pre.exists() else ""
    m = re.search(r"script sha256:\s*`?([0-9a-f]{64})", pre_txt)
    pre_sha = m.group(1) if m else None

    print("# P6 year-end 12-31 close scorer (frozen)")
    if a.rehearse:
        print("\n> **SYNTHETIC REHEARSAL: the seven 12-31 events are CLONES of the settled 12-30 daily rows (DIRY shifted +10 dollars by "
              "construction), with the 12-30 prints and results re-keyed, in memory only. It exercises the live-mode print paths (612 table, "
              "per-metal table, calibration). NOT DATA, NOT A RESULT, says nothing about any ladder.**")
    if a.dry_run:
        print("\n> **DRY-RUN SMOKE MODE: the identical code path on the already-settled 2026-12-30 events "
              "KXGOLDD-26DEC3017 and KXSILVERD-26DEC3017. NOT A RESULT. Nothing below is a finding about 12-31 or about LADDERFAIR-612.**")
        if offsets != OFFSETS:
            print(f"> Offsets overridden to {list(offsets)} minutes (the registered run uses {list(OFFSETS)}).")
        if entry != 60:
            print(f"> Cells entered at close-{entry} instead of the registered close-60 (smoke only: more rungs sit in the bands earlier).")
    print("\nscript sha256 is frozen in research/notes/p6-yearend-1231-prereg-2026-12-31.md")
    print(f"- this script's sha256 now : {me_sha}")
    if pre_sha is None:
        print("- sha256 recorded in the prereg: NONE YET (placeholder; the PM freezes the hash when the files are committed)")
    else:
        print(f"- sha256 recorded in the prereg: {pre_sha} -> {'MATCH' if pre_sha == me_sha else '!!! MISMATCH: the script was edited after the freeze, read the diff before trusting it'}")
    print(f"- prereg file sha256       : {sha256_of(pre) or 'MISSING FILE'}")

    if a.rehearse:
        frames, info, prints, settled = rehearsal_inputs()
    else:
        prints = read_json("settle_values.json")
        settled = read_json("settled.json")
        frames, info = load_frames(close, eids, set(PERP.values()), max(offsets) * 60.0 + TOL_CTX)
    last_ts = frames[-1]["ts"] if frames else None
    print(f"\nclose = {utc(close)}; frames read: snaps {info['snaps']}, fine {info['fine']}; last recorded frame at or before the close: "
          f"{utc(last_ts)}; files not opened because their name time is after the close: {info['files_not_opened_after_close']}; "
          f"frames dropped (ts after close / not ok): {info['dropped_after_close_or_not_ok']}; unreadable: {info['unreadable']}")
    nst = sum(1 for f in frames for p in f["perps"].values() if p.get("stale_ref"))
    print(f"gold / silver perp records flagged stale_ref in all the frames read (older days included; a flagged record matters only if its frame is chosen below): {nst}")
    print(f"offsets {list(offsets)} min before the close (registered: {[o for o in offsets if o in REG]}; the others are CONTEXT and never vote), frame = latest at-or-before the offset instant within {TOL / 60:.0f} min (context offsets {TOL_CTX / 60:.0f} min); "
          f"fine-frame row cap {FINE_CAP}: engine/fine.py keeps the {FINE_CAP} nearest-to-close quoted rows ordered by (time left, market id), so if the "
          f"rows closing at this close alone reach the cap (GROUP-CUT?) the highest market ids (KXSILVER* before KXGOLD*) can be missing.")

    # ---- per event pre-print part
    S_of, res_ev = {}, {}
    for ev in events:
        eid = ev[0]
        pv = prints.get(eid)
        if isinstance(pv, dict) and isinstance(pv.get("v"), (int, float)):
            S_of[eid] = float(pv["v"])
    print("\n## 0. Print status")
    for ev in events:
        eid = ev[0]
        pv = prints.get(eid)
        if eid in S_of:
            note = "" if abs(pv.get("close", close) - close) < 1 else f" !!! print close {utc(pv.get('close'))} differs from the event close"
            lag = (pv["ts"] - close) / 60.0 if pv.get("ts") else None
            print(f"- {ev[2]:<10} {eid}: PRINT PRESENT S = {S_of[eid]}  (settle_values ts {utc(pv.get('ts'))}, {fnum(lag, 1)} min after the close){note}")
        else:
            print(f"- {ev[2]:<10} {eid}: NO PRINT YET: nothing scored")
    for metal in ("gold", "silver"):
        vs = sorted({S_of[e[0]] for e in events if e[1] == metal and e[0] in S_of})
        if len(vs) > 1:
            print(f"- !!! {metal}: the ladders carry DIFFERENT prints {vs}: each event is scored on its own print, the cross-ladder tests are not comparable")
        elif len(vs) == 1:
            print(f"- {metal}: all printed ladders carry the same print {vs[0]}")

    snaps = {}
    types = {}
    for ev in events:
        eid = ev[0]
        tc = collections.Counter()
        mx = collections.Counter()
        for f in frames:
            c = collections.Counter(((m.get("strike") or {}).get("type")) for m in f["rows"][eid])
            for k, v in c.items():
                mx[k] = max(mx[k], v)
            tc.update(c)
        types[eid] = (tc, mx)
        snaps[eid] = {off: snapshot(frames, ev, off, close) for off in offsets}

    # latest frame (information; not an offset): the latest frame holding the event, at or before the close
    for ev in events:
        eid, metal = ev[0], ev[1]
        f = next((f for f in reversed(frames) if f["rows"][eid]), None)
        if f is None:
            snaps[eid]["latest"] = {"frame": None}
            continue
        rungs = [rung_of(m) for m in f["rows"][eid]]
        lad = ladder_of(rungs)
        med, br = crossing(lad, 0.5)
        q25, _ = crossing(lad, 0.75)
        q75, _ = crossing(lad, 0.25)
        spot, sflag = spot_of(f, PERP[metal])
        snaps[eid]["latest"] = {"offset": None, "frame": f, "rungs": rungs, "ladder": lad, "median": med, "bracket": br,
                                "q25": q25, "q75": q75, "width": (q75 - q25) if q25 is not None and q75 is not None else None,
                                "nonmono": n_nonmono(lad), "n_two": sum(1 for r in rungs if r["two"]), "spot": spot, "sflag": sflag,
                                "lag": (close - f["ts"]) / 60.0, "why_no_median": None if med is not None else "see ladder rungs"}

    print("\n## 1. Pre-print part: frames, ladders, medians (no outcome used)")
    for ev in events:
        eid, metal, name = ev
        d = 3 if metal == "silver" else 2
        tc, mx = types[eid]
        print(f"\n### {name}  {eid}  ({metal})")
        print("- rung types in the frames read (rows summed over frames / max rows in one frame): "
              + (", ".join(f"{k}: {tc[k]} / {mx[k]}" for k in sorted(tc, key=str)) or "no row of this event in any frame read")
              + ("; only `greater` rungs: CDF point = (floor, mid)" if set(tc) <= {"greater"} else "; NON-greater types present: `less` -> (cap, 1-mid), `between` -> calibration only"))
        win = [f for f in frames if close - 3600 <= f["ts"] <= close and f["rows"][eid]]
        win3 = [f for f in frames if close - 3 * 3600 <= f["ts"] <= close and f["rows"][eid]]
        ok3 = [f for f in win if len(ladder_of([rung_of(m) for m in f["rows"][eid]])) >= 3]
        print(f"- coverage: frames holding the event in the last 3 h before the close: {len(win3)}; in the last 60 min: {len(win)} "
              f"(of which with >= 3 ladder rungs: {len(ok3)}; last such frame {utc(ok3[-1]['ts']) if ok3 else 'none'})")
        print("\n| offset | target (UTC) | frame (UTC) | src | lag min (to target; LATEST: to close) | frame rows (cap) / rows closing at this close | event rows | two-sided | ladder rungs | non-mono | median | bracket | Q25 | Q75 | width | spot (perp ref/cs) | median - spot |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for off in list(offsets) + ["latest"]:
            s = snaps[eid][off]
            lab = olab(off) if off != "latest" else "LATEST (info)"
            tgt = utc(close - 60.0 * off) if off != "latest" else "-"
            f = s.get("frame")
            if f is None:
                if off == "latest":
                    why = "no frame holding this event at or before the close in the ledger read"
                elif last_ts is not None and last_ts < close - 60.0 * off - tol_of(off):
                    why = f"NOT RECORDED YET (the ledger ends {utc(last_ts)}, before the window opens at {utc(close - 60.0 * off - tol_of(off))})"
                else:
                    why = f"NO FRAME WITHIN TOLERANCE ({tol_of(off) / 60:.0f} min; {s['skipped_empty']} frame(s) in the window held no row of this event)"
                print(f"| {lab} | {tgt} | {why} |" + " |" * 14)
                continue
            capf = ("CAP" if f["src"] == "fine" and f["n_rows"] >= FINE_CAP else "") + \
                   (" GROUP-CUT?" if f["src"] == "fine" and f["n_at"] >= FINE_CAP else "")
            mm = s["median"]
            br = s["bracket"]
            print(f"| {lab} | {tgt} | {utc(f['ts'])} | {f['src']} | {fnum(s['lag'], 1)} | {f['n_rows']} {capf} / {f['n_at']} | {len(s['rungs'])} | {s['n_two']} | "
                  f"{len(s['ladder'])}{' THIN' if len(s['ladder']) < THIN else ''} | {s['nonmono']} | {fnum(mm, d)}{'' if mm is not None else ' (' + str(s['why_no_median']) + ')'} | "
                  f"{(fnum(br[0], d) + '-' + fnum(br[1], d)) if br and br[0] is not None else 'n/a'} | {fnum(s['q25'], d)} | {fnum(s['q75'], d)} | "
                  f"{fnum(s['width'], d)} | {fnum(s['spot'], d)} {s['sflag']} | {fnum(mm - s['spot'], d, True) if mm is not None and s['spot'] is not None else 'n/a'} |")
        if any(snaps[eid][o].get("frame") is not None for o in offsets):
            print("\nframe files: " + "; ".join(f"{olab(o)}: {snaps[eid][o]['frame']['path']}" for o in offsets if snaps[eid][o].get("frame") is not None))

    # ---- scoring
    print("\n## 2. Scored against the print (only events with a print; nothing here exists before the print)")
    scored = {}
    for ev in events:
        eid, metal, name = ev
        d = 3 if metal == "silver" else 2
        print(f"\n### {name}  {eid}")
        if eid not in S_of:
            print("NO PRINT YET: nothing scored")
            continue
        S = S_of[eid]
        ids = {r["id"] for o in offsets if snaps[eid][o].get("frame") is not None for r in snaps[eid][o]["rungs"]}
        have = sum(1 for i in ids if i in settled)
        print(f"S = {S}; rung results in settled.json for the rungs seen at the offsets: {have} of {len(ids)}"
              + ("" if have == len(ids) else "  (PENDING: calibration and cells use only the rungs that have a result; rerun later)"))
        print("\n| offset | median | S | median - S $ | bp | perp - S $ | bp | ladder closer than perp? | PIT(S) | censored | calibration c (outcome - mid) | rungs | pending | result != (S>floor) |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        scored[eid] = {}
        for off in offsets:
            s = snaps[eid][off]
            if s.get("frame") is None:
                print(f"| {olab(off)} | no frame within tolerance |" + " |" * 11)
                continue
            sc = scoring(s, ev, S, settled)
            scored[eid][off] = sc
            closer = "n/a"
            if sc["err"] is not None and sc["perp_err"] is not None:
                closer = "LADDER" if abs(sc["err"]) < abs(sc["perp_err"]) else ("PERP" if abs(sc["perp_err"]) < abs(sc["err"]) else "tie")
            pit_txt = "n/a" if sc["pit"] is None else (("<= " if sc["pit_flag"] == "low" else ">= " if sc["pit_flag"] == "high" else "") + fnum(sc["pit"], 3))
            print(f"| {olab(off)} | {fnum(s['median'], d)} | {S} | {fnum(sc['err'], d, True)} | {fnum(sc['err_bp'], 1, True)} | {fnum(sc['perp_err'], d, True)}"
                  f"{' ' + s['sflag'] if s['sflag'] else ''} | {fnum(sc['perp_err_bp'], 1, True)} | {closer} | {pit_txt} | {sc['pit_flag'] or '-'} | "
                  f"{fnum(sc['calib'], 2, True)} | {sc['calib_n']} | {sc['calib_pending']} | {sc['result_mismatch']} |")
        # cells at the entry frame
        s60 = snaps[eid][entry]
        print(f"\nCELLS (information only, taker, entry = the close-{entry} frame {utc(s60['frame']['ts']) if s60.get('frame') else 'n/a'}; {NOT_EVIDENCE}):")
        if s60.get("frame") is None:
            print(f"- no close-{entry} frame: no entry, cells not scored")
        else:
            for lab, lo, hi, side in CELLS:
                rows = cell_rows(s60, settled, side, lo, hi)
                nets = [r[3] for r in rows if r[3] is not None]
                if not rows:
                    print(f"- {lab}: 0 rungs in the cell at the entry frame ({NOT_EVIDENCE})")
                elif not nets:
                    print(f"- {lab}: {len(rows)} rungs, mean entry price {sum(r[2] for r in rows) / len(rows):.3f}; results PENDING in settled.json")
                else:
                    hit = sum(((1.0 - r[4]) if side == "no" else r[4]) for r in rows if r[4] is not None) / len(nets)
                    print(f"- {lab}: {len(rows)} rungs ({len(nets)} with a result), mean entry price {sum(r[2] for r in rows) / len(rows):.3f}, "
                          f"win rate {hit:.2f}, NET {sum(nets) / len(nets):+.2f} cents/contract after the 100-lot fee, mean fee "
                          f"{sum(fee_pc(r[2]) for r in rows) / len(rows) * 100:.2f}c ({NOT_EVIDENCE})")

    # ---- cross ladder
    print("\n## 3. Cross-ladder comparisons (the point of the day)")
    if a.dry_run:
        print("DRY-RUN: no MON / DIRY pair exists for 12-30, so the LADDERFAIR-612 test is not run. The per-metal comparison below runs on one ladder each (trivial).")
    else:
        print("\n### 3(i) gold: LADDERFAIR-612, DIRY median minus MON median (benchmark: 'MON closer than DIRY' is a coin flip)")
        mon, dry_ = "K:KXGOLDMON-26DEC3117", "K:KXGOLDDIRY-26DEC31H1700"
        if mon not in S_of or dry_ not in S_of:
            print("NO PRINT YET: nothing scored")
        else:
            S = S_of[mon]
            if S_of[dry_] != S:
                print(f"!!! MON and DIRY carry different prints ({S} vs {S_of[dry_]}): the test is not defined, nothing scored")
            else:
                print("\n| offset | M_MON | M_DIRY | gap DIRY-MON | sign (registered: +) | S | S - M_MON | S - M_DIRY | S nearer |")
                print("|---|---|---|---|---|---|---|---|---|")
                primary = None
                for off in offsets:
                    sm, sd_ = snaps[mon][off], snaps[dry_][off]
                    mm, md = sm.get("median"), sd_.get("median")
                    if mm is None or md is None:
                        print(f"| {olab(off)} | {fnum(mm)} | {fnum(md)} | n/a | n/a | {S} | n/a | n/a | not computable |")
                        continue
                    gap = md - mm
                    sign = "+" if gap > 0 else ("-" if gap < 0 else "0")
                    dm, dd = abs(S - mm), abs(S - md)
                    near = "MON" if dm < dd else ("DIRY" if dd < dm else "tie")
                    print(f"| {olab(off)} | {mm:.2f} | {md:.2f} | {gap:+.2f} | {sign} | {S} | {S - mm:+.2f} | {S - md:+.2f} | {near} |")
                    if primary is None and off in REG:
                        primary = (off, gap, sign, near)
                print()
                if primary is None:
                    print("PRIMARY OFFSET: none (both medians are not computable at any of the registered 60, 30, 10): this close casts NO vote in the 612 tally. "
                          "Context rows above (8700 ... 120) are information, never a vote.")
                else:
                    off, gap, sign, near = primary
                    flip = sign != REGISTERED_GAP_SIGN
                    print(f"PRIMARY OFFSET = close-{off} (the first of 60, 30, 10 at which both medians exist; chosen on quote availability, not on the print).")
                    print(f"- gap sign at close-{off}: {sign} ({gap:+.2f} dollars): {'FLIPPED against' if flip else 'the same sign as'} the registered {REGISTERED_GAP_SIGN} ($13.6 on 178 frames, 12-25 note).")
                    print(f"- the print S fell nearer {near}'s median: {'MON (outcome leans MON: not the kill side)' if near == 'MON' else 'DIRY (outcome favours DIRY: the kill side)' if near == 'DIRY' else 'neither (tie)'}.")
                    print(f"- tally after this close, for the pre-declared rule (kill if the gap sign flips in 2 of the first 3 closes, or the outcome favours DIRY in 2 of 3): "
                          f"sign flips {1 if flip else 0} of 1, DIRY-favoured outcomes {1 if near == 'DIRY' else 0} of 1. Either kill clause needs 2 of the first 3 closes, so neither can have been met by this close; "
                          f"a seat needs 3 independent closes, so none is possible.")
                    nm, nd = len(snaps[mon][off]["ladder"]), len(snaps[dry_][off]["ladder"])
                    if nm < THIN or nd < THIN:
                        print(f"- CAUTION: THIN ladder at the primary offset (MON {nm} ladder rungs, DIRY {nd}; THIN = fewer than {THIN}): a median interpolated across a wide bracket "
                              f"(MON {snaps[mon][off]['bracket']}, DIRY {snaps[dry_][off]['bracket']}) is weak evidence of where the ladder's centre was.")
                    print(f"- benchmark: a coin flip for 'MON closer than DIRY'; one close cannot reject it.")
                print(f"\nVERDICT (612 gap test): {VERDICT}")

    print("\n### 3(ii) per metal: which ladder had the smallest absolute median error and the smallest width (same CDF, Q75 - Q25)")
    for metal in ("gold", "silver"):
        evs = [e for e in events if e[1] == metal]
        d = 3 if metal == "silver" else 2
        print(f"\n{metal}:")
        if not any(e[0] in S_of for e in evs):
            print("NO PRINT YET: nothing scored")
            continue
        print("| offset | ladder | median | abs(median - S) | width | abs err / width | abs(perp - S) |")
        print("|---|---|---|---|---|---|---|")
        for off in offsets:
            rows = []
            for e in evs:
                if e[0] not in S_of:
                    continue
                s = snaps[e[0]][off]
                sc = scored.get(e[0], {}).get(off)
                if s.get("frame") is None or sc is None or sc["err"] is None:
                    print(f"| {olab(off)} | {e[2]} | n/a (no frame or no median) | | | | |")
                    continue
                w = s["width"]
                rows.append((e[2], abs(sc["err"]), w, sc["perp_err"]))
                print(f"| {olab(off)} | {e[2]} | {s['median']:.{d}f} | {abs(sc['err']):.{d}f} | {fnum(w, d)} | "
                      f"{fnum(abs(sc['err']) / w, 2) if w else 'n/a'} | {fnum(abs(sc['perp_err']), d) if sc['perp_err'] is not None else 'n/a'} |")
            if rows:
                best = min(r[1] for r in rows)
                bn = "/".join(r[0] for r in rows if abs(r[1] - best) < 1e-9)
                ws = [r for r in rows if r[2] is not None]
                nw = min(r[2] for r in ws) if ws else None
                nn = "/".join(r[0] for r in ws if abs(r[2] - nw) < 1e-9) if ws else None
                print(f"| {olab(off)} | **smallest abs error: {bn} ({best:.{d}f})** | | | **smallest width: {nn + ' (' + format(nw, '.' + str(d) + 'f') + ')' if ws else 'n/a'}** | | |")
        print(f"(narrow is not right: one print, {NOT_EVIDENCE})")

    print("\n## 4. Calibration by event (each event counted ONCE; benchmark = zero bias) and the cells, one line per event")
    print("| event | " + " | ".join(f"calib c @-{o}{'' if o in REG else ' ctx'}" for o in offsets) + " | NO 10-25c net c (n rungs) | YES 75-90c net c (n rungs) |")
    print("|---|" + "---|" * (len(offsets) + 2))
    for ev in events:
        eid = ev[0]
        if eid not in S_of:
            print(f"| {ev[2]} | " + " | ".join("NO PRINT YET" for _ in offsets) + " | NO PRINT YET | NO PRINT YET |")
            continue
        cal = []
        for o in offsets:
            sc = scored.get(eid, {}).get(o)
            cal.append("n/a" if not sc or sc["calib"] is None else f"{sc['calib']:+.2f} ({sc['calib_n']})")
        cells = []
        s60 = snaps[eid][entry]
        for lab, lo, hi, side in CELLS:
            if s60.get("frame") is None:
                cells.append("no frame")
                continue
            rows = cell_rows(s60, settled, side, lo, hi)
            nets = [r[3] for r in rows if r[3] is not None]
            cells.append("0 rungs" if not rows else (f"{sum(nets) / len(nets):+.2f} ({len(nets)})" if nets else f"pending ({len(rows)})"))
        print(f"| {ev[2]} | " + " | ".join(cal) + f" | {cells[0]} | {cells[1]} |")
    print(f"\nLadders on one print are one bet each in the sense of one outcome per metal: {NOT_EVIDENCE}. No t-statistic is computed.")
    print("\n## 5. End")
    if a.rehearse:
        print("SYNTHETIC REHEARSAL: NOT DATA, NOT A RESULT.")
    elif a.dry_run:
        print("DRY-RUN SMOKE: NOT A RESULT. The 12-30 events were scored with the same code to exercise it; the 612 verdict is not applicable.")
    else:
        print(f"612 gap test verdict language, fixed in advance: '{VERDICT}' (never a seat, never a kill on one close).")
    return 0


def selftest():
    ok = True

    def chk(name, got, want, tol=1e-9):
        nonlocal ok
        good = (got is None and want is None) or (got is not None and want is not None and abs(got - want) <= tol)
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'} {name}: got {got} want {want}")
    # fee: values of engine.fees.kalshi_fee(p, 100) / 100 recorded when the script was written
    for p, want in ((0.50, 0.0175), (0.10, 0.0063), (0.80, 0.0112), (0.23, 0.0124), (0.99, 0.0007)):
        chk(f"fee_pc({p})", fee_pc(p), want)
    lad = [(100.0, 0.9), (110.0, 0.7), (120.0, 0.4), (130.0, 0.1)]
    med, br = crossing(lad, 0.5)
    chk("median 110->120 at 0.7->0.4", med, 110 + (0.7 - 0.5) / 0.3 * 10)
    chk("Q25 (mid 0.75)", crossing(lad, 0.75)[0], 100 + (0.9 - 0.75) / 0.2 * 10)
    chk("Q75 (mid 0.25)", crossing(lad, 0.25)[0], 120 + (0.4 - 0.25) / 0.3 * 10)
    chk("PIT at 115 = 1 - 0.55", cdf_at(lad, 115.0)[0], 0.45)
    chk("PIT below range is censored low", cdf_at(lad, 90.0)[0], 0.1)
    print("ok   censored flag low" if cdf_at(lad, 90.0)[1] == "low" else "FAIL censored flag")
    r = rung_of({"id": "x", "strike": {"type": "less", "floor": None, "cap": 50.0}, "yb": 0.3, "ya": 0.4})
    chk("less rung -> (cap, 1 - mid)", r["cdf"][1], 0.65)
    r = rung_of({"id": "y", "strike": {"type": "between", "floor": 40.0, "cap": 50.0}, "yb": 0.3, "ya": 0.4})
    print("ok   between rung has no CDF point" if r["cdf"] is None else "FAIL between rung")
    print("SELFTEST " + ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
