#!/usr/bin/env python3
"""P8 (flow / market making): where do >= 4-tick books live on the KXGOLDD / KXSILVERD / KXCOPPERD ladders?

Read only. Data comes from engine.panel (recorded 30-minute frames and Kalshi's hourly candle history, reported SEPARATELY).
No network, no account tools, nothing written to data/. Every number in the .md report is printed by this script.

Definitions (fixed here, before reading results):
  frame           one frame of panel.frames (recorded) or panel.history_frames (history: ONE closing quote per hour per rung,
                  only rungs that have a candle that hour, sizes 0).
  lead            (market close - frame ts) / 3600 h. Only lead >= 12 h is evaluated. Lead buckets: [12,24), [24,48), [48,inf).
                  Memo bucket "36+" (>=36 h) is shown only to compare with the earlier committee note.
  valid rung      yb and ya both present, yb > 0, ya < 1 (0 / 1 are "no real quote" sentinels), ya > yb (locked or crossed
                  books are excluded and counted as defects). mid = (yb+ya)/2, width = round((ya-yb)*100) ticks (tick 0.01).
  nearest rung    of one event in one frame: the valid rung with 0.30 <= mid <= 0.70 and the smallest |mid-0.50| (ties: lower strike).
  mid bands       central 0.30-0.70; wings 0.05<=mid<0.30 and 0.70<mid<=0.95; tails (<0.05, >0.95) shown as a memo only.
  event           the 'event' field of the market (one underlying close). Shares are always shown beside the number of events;
                  a share with fewer than 10 events is flagged UNINFORMATIVE.
  persistence     recorded frames only: event's nearest rung width >=4 at frame t -> is the event's nearest rung (recomputed) >=4
                  at the very next recorded frame t+1 (gap <= 40 min, and that frame still has lead >=12 and a valid nearest rung)?
Usage: python3 -I research/notes/p8-gold-ticks-2026-12-26.py > research/notes/p8-gold-ticks-2026-12-26.out.txt   (from the repo root)
"""
from __future__ import annotations

import collections
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
SERIES = ["KXGOLDD", "KXSILVERD", "KXCOPPERD"]
MIN_LEAD = 12.0
BUCKETS = [("12-24h", 12, 24), ("24-48h", 24, 48), ("48+h", 48, 1e9)]
MEMO_BUCKETS = [("36+h (memo)", 36, 1e9), ("all 12+h", 12, 1e9)]
MIN_EV = 10
GAP_MAX = 40 * 60


def bname(lead):
    for n, a, b in BUCKETS:
        if a <= lead < b:
            return n
    return None


def in_bucket(lead, a, b):
    return a <= lead < b


def band(mid):
    if 0.30 <= mid <= 0.70:
        return "central"
    if 0.05 <= mid < 0.30 or 0.70 < mid <= 0.95:
        return "wings"
    return "tails"


def wbin(w):
    return str(w) if w <= 5 else "6+"


def scan(frames, source):
    """-> (list of frame dicts, defect Counter). Frame dict: ts, ev: {(series, event): [rung tuples]}.
    rung tuple = (strike, mid, width, lead, id, listed-life in h = close - open)."""
    out, d = [], collections.Counter()
    for fr in frames:
        ev = collections.defaultdict(list)
        seen = set()
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in SERIES:
                continue
            d[(s, "rung records")] += 1
            mid_id = m.get("id")
            if mid_id in seen:
                d[(s, "duplicate id in a frame")] += 1
                continue
            seen.add(mid_id)
            if m.get("tick") != 0.01:
                d[(s, "tick != 0.01")] += 1
            if (m.get("strike") or {}).get("type") != "greater":
                d[(s, "strike type != greater")] += 1
            if m.get("status") != "active":
                d[(s, "status != active")] += 1
            close = m.get("close")
            if close is None:
                d[(s, "no close")] += 1
                continue
            lead = (close - fr["ts"]) / 3600.0
            if lead < MIN_LEAD:
                d[(s, "lead < 12h (not evaluated)")] += 1
                continue
            d[(s, "evaluated (lead>=12h)")] += 1
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                d[(s, "one side missing")] += 1
                continue
            if yb <= 0 or ya >= 1:
                d[(s, "sentinel yb<=0 or ya>=1")] += 1
                continue
            if ya <= yb:
                d[(s, "locked/crossed")] += 1
                continue
            na, nb = m.get("na"), m.get("nb")
            if na is not None and abs((1 - na) - yb) > 0.0051:
                d[(s, "yb vs na inconsistent")] += 1
            if nb is not None and abs((1 - nb) - ya) > 0.0051:
                d[(s, "ya vs nb inconsistent")] += 1
            w = round((ya - yb) * 100)
            if abs((ya - yb) * 100 - w) > 0.01:
                d[(s, "width not whole ticks")] += 1
            d[(s, "valid rung")] += 1
            strike = (m.get("strike") or {}).get("floor")
            life = (close - m["open"]) / 3600.0 if m.get("open") is not None else None
            ev[(s, m.get("event"))].append((strike, (yb + ya) / 2, w, lead, mid_id, life))
        out.append({"ts": fr["ts"], "ev": dict(ev), "n_markets": len(fr.get("markets") or [])})
    return out, d


def nearest(rungs):
    c = [r for r in rungs if 0.30 <= r[1] <= 0.70]
    if not c:
        return None, 0
    best = min(c, key=lambda r: (abs(r[1] - 0.5), r[0] if r[0] is not None else 0))
    ties = sum(1 for r in c if abs(abs(r[1] - 0.5) - abs(best[1] - 0.5)) < 1e-9)
    return best, ties


def flag(n):
    return " UNINFORMATIVE(<10 events)" if n < MIN_EV else ""


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def all_buckets():
    return [(n, a, b) for n, a, b in BUCKETS] + MEMO_BUCKETS


def table_nearest(frames, s, label):
    print(f"\n#### {s} nearest-50c rung, {label}\n")
    print("| lead | frames | events | w=1 | w=2 | w=3 | w=4 | w=5 | w=6+ | share >=4 (frames) | events with >=4 ever | share of events | note |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, a, b in all_buckets():
        cnt = collections.Counter()
        evs, evs4 = set(), set()
        nf = 0
        for fr in frames:
            for (ss, e), rungs in fr["ev"].items():
                if ss != s:
                    continue
                nr, _ = nearest(rungs)
                if nr is None or not in_bucket(nr[3], a, b):
                    continue
                nf += 1
                cnt[wbin(nr[2])] += 1
                evs.add(e)
                if nr[2] >= 4:
                    evs4.add(e)
        n4 = cnt["4"] + cnt["5"] + cnt["6+"]
        print(f"| {name} | {nf} | {len(evs)} | " + " | ".join(str(cnt[k]) for k in ["1", "2", "3", "4", "5", "6+"]) +
              f" | {pct(n4, nf)} | {len(evs4)} | {pct(len(evs4), len(evs))} |{flag(len(evs)) if nf else ' no data'} |")


def table_bands(frames, s, label):
    print(f"\n#### {s} all rungs by mid band, {label}\n")
    print("| band | lead | rung-frames | share >=4 | frames | frames with >=1 rung >=4 | events | events with >=4 ever | note |")
    print("|---|---|---|---|---|---|---|---|---|")
    for bd in ["central", "wings", "tails"]:
        for name, a, b in all_buckets():
            nrf = n4 = 0
            fr_all = fr_any = 0
            evs, evs4 = set(), set()
            for fr in frames:
                f_has = f_any = False
                for (ss, e), rungs in fr["ev"].items():
                    if ss != s:
                        continue
                    for r in rungs:
                        if band(r[1]) != bd or not in_bucket(r[3], a, b):
                            continue
                        nrf += 1
                        f_has = True
                        evs.add(e)
                        if r[2] >= 4:
                            n4 += 1
                            f_any = True
                            evs4.add(e)
                fr_all += f_has
                fr_any += f_any
            print(f"| {bd}{' (memo)' if bd == 'tails' else ''} | {name} | {nrf} | {pct(n4, nrf)} | {fr_all} | {fr_any} ({pct(fr_any, fr_all)}) | "
                  f"{len(evs)} | {len(evs4)} ({pct(len(evs4), len(evs))}) |{flag(len(evs)) if nrf else ' no data'} |")


def table_regime(frames, s, label):
    """Supplementary: the nearest-rung >=4 share by listing regime (life = close - open: ~36 h or ~84 h) and 6-h lead bin."""
    print(f"\n#### {s} nearest-50c rung by listing life x 6-h lead bin, {label}\n")
    print("| life | lead bin | frames | events | share >=4 (frames) | events with >=4 ever | note |")
    print("|---|---|---|---|---|---|---|")
    cells = collections.defaultdict(lambda: [0, 0, set(), set()])
    for fr in frames:
        for (ss, e), rungs in fr["ev"].items():
            if ss != s:
                continue
            nr, _ = nearest(rungs)
            if nr is None or nr[5] is None:
                continue
            reg = "<=40h" if nr[5] <= 40 else ">40h"
            c = cells[(reg, int(nr[3] // 6) * 6)]
            c[0] += 1
            c[2].add(e)
            if nr[2] >= 4:
                c[1] += 1
                c[3].add(e)
    for (reg, lo), c in sorted(cells.items()):
        print(f"| {reg} | {lo}-{lo + 6}h | {c[0]} | {len(c[2])} | {pct(c[1], c[0])} | {len(c[3])} | {flag(len(c[2]))} |")


def persistence(frames, s):
    print(f"\n#### {s} persistence of nearest-rung width >=4 (recorded frames)\n")
    tr = collections.Counter()
    evs = collections.defaultdict(set)
    skipped = collections.Counter()
    for i, fr in enumerate(frames[:-1]):
        nx = frames[i + 1]
        gap = nx["ts"] - fr["ts"]
        for (ss, e), rungs in fr["ev"].items():
            if ss != s:
                continue
            nr, _ = nearest(rungs)
            if nr is None:
                continue
            if gap > GAP_MAX:
                skipped["gap > 40 min"] += 1
                continue
            nn, _ = nearest(nx["ev"].get((s, e), []))
            if nn is None:
                skipped["next frame: event gone / lead<12h / no valid nearest"] += 1
                continue
            cur4 = nr[2] >= 4
            nxt4 = nn[2] >= 4
            same = [r for r in nx["ev"].get((s, e), []) if r[4] == nr[4]]
            same4 = bool(same) and same[0][2] >= 4
            tr[(cur4, nxt4)] += 1
            evs[cur4].add(e)
            if cur4:
                tr["same_rung_denominator"] += 1
                tr["same_rung_still4"] += same4
    n_hi = tr[(True, True)] + tr[(True, False)]
    n_lo = tr[(False, True)] + tr[(False, False)]
    print(f"- transitions t->t+1 where nearest width >=4 at t: n={n_hi} in {len(evs[True])} events;"
          f" P(nearest >=4 at t+1) = {pct(tr[(True, True)], n_hi)}{flag(len(evs[True]))}")
    print(f"- same rung still >=4 at t+1: {tr['same_rung_still4']}/{tr['same_rung_denominator']} = "
          f"{pct(tr['same_rung_still4'], tr['same_rung_denominator'])}")
    print(f"- baseline: transitions where width <4 at t: n={n_lo} in {len(evs[False])} events; "
          f"P(>=4 at t+1 | <4 at t) = {pct(tr[(False, True)], n_lo)}")
    print(f"- unconditional share of >=4 over all t+1 transitions: {pct(tr[(True, True)] + tr[(False, True)], n_hi + n_lo)} (n={n_hi + n_lo})")
    print(f"- transitions skipped: {dict(skipped)}")


def per_day(frames, s):
    print(f"\n#### {s} recorded: >=4-tick book availability per UTC day (30-min frames, lead >=12 h)\n")
    print("| day | frames evaluated | nearest >=4 | any central rung >=4 | any rung mid 0.05-0.95 >=4 | any rung incl. tails >=4 | mean # rungs>=4 (0.05-0.95) per frame |")
    print("|---|---|---|---|---|---|---|")
    rows = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for fr in frames:
        day = time.strftime("%Y-%m-%d", time.gmtime(fr["ts"]))
        rs = [r for (ss, e), rungs in fr["ev"].items() if ss == s for r in rungs]
        if not rs:
            continue
        row = rows[day]
        row[0] += 1
        near = [nearest(rungs)[0] for (ss, e), rungs in fr["ev"].items() if ss == s]
        row[1] += any(n is not None and n[2] >= 4 for n in near)
        row[2] += any(band(r[1]) == "central" and r[2] >= 4 for r in rs)
        k = sum(1 for r in rs if band(r[1]) != "tails" and r[2] >= 4)
        row[3] += k > 0
        row[4] += any(r[2] >= 4 for r in rs)
        row[5] += k
    tot = [0] * 6
    for day in sorted(rows):
        r = rows[day]
        print(f"| {day} | {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5] / r[0]:.2f} |")
        tot = [a + b for a, b in zip(tot, r)]
    if tot[0]:
        print(f"| TOTAL | {tot[0]} | {tot[1]} ({pct(tot[1], tot[0])}) | {tot[2]} ({pct(tot[2], tot[0])}) | {tot[3]} ({pct(tot[3], tot[0])}) | {tot[4]} ({pct(tot[4], tot[0])}) | {tot[5] / tot[0]:.2f} |")
        print(f"\n(first/last UTC days are partial. A 30-min frame = 1/48 of a day, so 'frames/day' below is a count of 30-min windows.)")
        print(f"- 48-frame-day equivalents: nearest >=4: {48 * tot[1] / tot[0]:.2f} windows/day; any central >=4: {48 * tot[2] / tot[0]:.2f}; "
              f"any 0.05-0.95 >=4: {48 * tot[3] / tot[0]:.2f}; incl. tails: {48 * tot[4] / tot[0]:.2f}")


def main():
    t0 = time.time()
    rec, drec = scan(panel.frames(DATA), "recorded")
    his, dhis = scan(panel.history_frames(DATA), "history")
    print("# p8-gold-ticks-2026-12-26: output of research/notes/p8-gold-ticks-2026-12-26.py\n")
    ts = lambda t: time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))
    gaps = collections.Counter(round((b["ts"] - a["ts"]) / 60) for a, b in zip(rec, rec[1:]))
    print(f"recorded frames: {len(rec)} from {ts(rec[0]['ts'])} to {ts(rec[-1]['ts'])} UTC; gaps in minutes (value: count): {dict(sorted(gaps.items()))}")
    print(f"history frames: {len(his)} from {ts(his[0]['ts'])} to {ts(his[-1]['ts'])} UTC (hourly, closing quotes)")
    hev = {e for f in his for (s, e) in f["ev"]}
    rev = {e for f in rec for (s, e) in f["ev"]}
    print(f"events with >=1 valid evaluated rung: history {len(hev)}, recorded {len(rev)}, in BOTH sources {len(hev & rev)}; "
          f"overlap in time: history last ts {ts(his[-1]['ts'])} vs recorded first ts {ts(rec[0]['ts'])}")
    for s in SERIES:
        for lab, fl in (("recorded", rec), ("history", his)):
            evs = {e for f in fl for (ss, e) in f["ev"] if ss == s}
            leads = [r[3] for f in fl for (ss, e), rs in f["ev"].items() if ss == s for r in rs]
            nrg = [len(rs) for f in fl for (ss, e), rs in f["ev"].items() if ss == s]
            ndist = [abs(nearest(rs)[0][1] - 0.5) for f in fl for (ss, e), rs in f["ev"].items() if ss == s and nearest(rs)[0]]
            if leads:
                print(f"- {s} {lab}: events {len(evs)}, lead range of valid rungs {min(leads):.1f}-{max(leads):.1f} h, "
                      f"mean valid rungs per event-frame {sum(nrg) / len(nrg):.1f}, mean |nearest mid - 0.5| {sum(ndist) / max(1, len(ndist)):.3f}")
    lifes = collections.defaultdict(set)
    for lab, fl in (("recorded", rec), ("history", his)):
        for f in fl:
            for (sr, e), rs in f["ev"].items():
                for r in rs:
                    if r[5] is not None:
                        lifes[(sr, lab, "life<=40h" if r[5] <= 40 else "life>40h")].add(e)
    print("events by listing life (close-open): " + "; ".join(f"{k[0]} {k[1]} {k[2]}: {len(v)}" for k, v in sorted(lifes.items())))
    print("\n## DATA DEFECT / FILTER COUNTERS (rung records)\n")
    print("| series | source | " + " | ".join(["rung records", "lead < 12h (not evaluated)", "evaluated (lead>=12h)", "one side missing", "sentinel yb<=0 or ya>=1",
                                               "locked/crossed", "valid rung", "yb vs na inconsistent", "ya vs nb inconsistent", "width not whole ticks",
                                               "duplicate id in a frame", "tick != 0.01", "strike type != greater", "status != active", "no close"]) + " |")
    keys = ["rung records", "lead < 12h (not evaluated)", "evaluated (lead>=12h)", "one side missing", "sentinel yb<=0 or ya>=1", "locked/crossed", "valid rung",
            "yb vs na inconsistent", "ya vs nb inconsistent", "width not whole ticks", "duplicate id in a frame", "tick != 0.01", "strike type != greater",
            "status != active", "no close"]
    print("|" + "---|" * (len(keys) + 2))
    for s in SERIES:
        for lab, d in (("recorded", drec), ("history", dhis)):
            print(f"| {s} | {lab} | " + " | ".join(str(d[(s, k)]) for k in keys) + " |")
    nfr_no_central = collections.Counter()
    for lab, fl in (("recorded", rec), ("history", his)):
        for f in fl:
            for (s, e), rs in f["ev"].items():
                if nearest(rs)[0] is None:
                    nfr_no_central[(s, lab)] += 1
    print(f"\nevent-frames with valid rungs but NO valid rung in mid 0.30-0.70 (excluded from nearest tables): {dict(nfr_no_central)}")
    ties = collections.Counter()
    for lab, fl in (("recorded", rec), ("history", his)):
        for f in fl:
            for (s, e), rs in f["ev"].items():
                nr, t = nearest(rs)
                if nr and t > 1:
                    ties[(s, lab)] += 1
    print(f"event-frames with a tie for nearest rung (broken to lower strike): {dict(ties)}")

    for s in SERIES:
        print(f"\n\n## {s}")
        print("\n### (1) NEAREST-50c RUNG\n(frames/events = nearest-rung observations with lead in bucket; 'events' counts distinct events with >=1 such frame)")
        table_nearest(rec, s, "RECORDED 30-min frames")
        table_nearest(his, s, "HISTORY hourly closing quotes")
        print("\n### (2) ALL RUNGS BY MID BAND")
        table_bands(rec, s, "RECORDED 30-min frames")
        table_bands(his, s, "HISTORY hourly closing quotes")
        print("\n### (2b) SUPPLEMENT: nearest rung by listing life and lead (the 24-48 h bucket mixes two listing regimes)")
        table_regime(rec, s, "RECORDED 30-min frames")
        table_regime(his, s, "HISTORY hourly closing quotes")
        print("\n### (3) PERSISTENCE")
        persistence(rec, s)
        print("\n### (4) FREQUENCY")
        per_day(rec, s)
    print(f"\n(runtime {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
