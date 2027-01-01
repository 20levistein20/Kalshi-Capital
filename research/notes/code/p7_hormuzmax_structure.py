#!/usr/bin/env python3
"""P7 structural study of KXHORMUZMAX (which weekday has the most Hormuz transit calls).  PAPER ONLY, read-only.

Reads only `engine.panel` (frames, outcomes, prints; default hold-out, i.e. nothing before 2026-08-22) and
`data/meta/rules.json`; fees from the repo's own engine/fees.py.  No network, no order tool.  Deterministic: frames are
cut at CUTOFF (the last frame on file when the script was written) so a re-run prints the same bytes.
Every number printed comes from this code; the only typed-in text is RULE_SECONDARY (quoted from the Kalshi public
get_market read tool, because data/meta/rules.json keeps rules_primary only) and is printed as a quote, never used as data
except to state the payout convention (1/N on ties), which the lock arithmetic relies on.
Run:  cd /home/claude/kalshi-capital && python3 research/notes/code/p7_hormuzmax_structure.py
"""
import sys, os, re, json, math, datetime, statistics, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, ROOT)
from engine import panel, fees          # noqa: E402

D = os.path.join(ROOT, "data")
CUTOFF = datetime.datetime(2027, 1, 1, 6, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
SER = "KXHORMUZMAX"
RULE_SECONDARY = ("Daily counts will be evaluated from Dec 28, 2026 to Jan 3, 2027. If multiple days tie for the highest "
                  "number of transit calls, the market for each tied day will resolve to 1/N, where N is the number of "
                  "tied days.")
TRIED = collections.OrderedDict()       # cell family -> count, printed at the end


def tried(fam, n=1):
    TRIED[fam] = TRIED.get(fam, 0) + n


def hdr(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


def tsf(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


# ----------------------------------------------------------------------------------------------- load
rules = json.load(open(os.path.join(D, "data", "meta", "rules.json"))) if False else json.load(open(os.path.join(D, "meta", "rules.json")))
outcomes = panel.outcomes(D)
prints = panel.prints(D)
FR = []                                   # frames cut at CUTOFF, only the series we need
WANT = ("KXHORMUZMAX", "KXHORMUZWEEKLY", "KXHORMUZPEAK")
nfr_all = 0
for fr in panel.frames(D):
    if fr["ts"] > CUTOFF:
        continue
    nfr_all += 1
    ms = [m for m in fr["markets"] if m.get("series") in WANT]
    if ms:
        FR.append((fr["ts"], ms))
print(f"frames read (ts <= {tsf(CUTOFF)}): {nfr_all}; frames holding a Hormuz MAX/WEEKLY/PEAK market: {len(FR)}")

MAXEV = sorted({m["event"] for _, ms in FR for m in ms if m["series"] == SER}, key=lambda e: e.split("-")[1][:2] + "")
MAXEV = sorted(MAXEV, key=lambda e: min(ts for ts, ms in FR for m in ms if m["event"] == e))


def suffix(e):       # 'K:KXHORMUZMAX-26DEC20' -> '26DEC20'
    return e.split("-", 1)[1]


def sib(e, series):  # same week, other series
    return "K:" + series + "-" + suffix(e)


# rung metadata from titles: week span and weekday of every rung
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
meta = {}
for ts, ms in FR:
    for m in ms:
        if m["series"] != SER or m["id"] in meta:
            continue
        t = re.search(r"\((\d+)/(\d+) - (\d+)/(\d+)\)", m["title"])
        sm, sd, em, ed = map(int, t.groups())
        ey = 2000 + int(suffix(m["event"])[:2])
        end = datetime.date(ey, em, ed)
        start = datetime.date(ey if sm <= em else ey - 1, sm, sd)
        rm, rd = MON[m["id"].rsplit("-", 1)[1][:3]], int(m["id"].rsplit("-", 1)[1][3:])
        ry = ey if rm <= em else ey - 1
        day = datetime.date(ry, rm, rd)
        meta[m["id"]] = {"event": m["event"], "day": day, "wd": day.strftime("%a"), "start": start, "end": end,
                         "close": m["close"], "fee": m.get("fee"), "tick": m.get("tick")}
RUNGS = {e: sorted([i for i in meta if meta[i]["event"] == e], key=lambda i: meta[i]["day"]) for e in MAXEV}

# ------------------------------------------------------------------------------------------------ Q1
hdr("Q1  SETTLEMENT RULE")
print("rules.json rules_primary, one line per event (first rung shown; all rungs differ only in the date):")
for e in MAXEV:
    k = RUNGS[e][0]
    r = rules.get(k)
    print(f"  {e}: rules.json {'holds' if r else 'has NO entry for'} {k}")
    if r:
        print(f"      \"{r}\"")
allrules = [k for k in rules if "HORMUZMAX" in k]
print(f"  rules.json has {len(allrules)} HORMUZMAX entries; text mentions 'tie' in {sum(1 for k in allrules if 'tie' in str(rules[k]).lower())} of them")
print("rules_secondary (NOT in rules.json; quoted from the Kalshi public get_market read tool, KXHORMUZMAX-27JAN03-JAN03, 2027-01-01):")
print(f"  \"{RULE_SECONDARY}\"")
print("week structure from the titles (start, end, weekday of start/end):")
for e in MAXEV:
    r0 = RUNGS[e]
    print(f"  {e}: {meta[r0[0]]['start']} ({meta[r0[0]]['start'].strftime('%a')}) .. {meta[r0[0]]['end']} "
          f"({meta[r0[0]]['end'].strftime('%a')}); rung weekdays " + ",".join(meta[i]["wd"] for i in r0)
          + f"; close {tsf(meta[r0[0]]['close'])}")
print("settled payouts on file (panel.outcomes):")
for e in MAXEV:
    res = [outcomes.get(i) for i in RUNGS[e]]
    if all(r is not None for r in res):
        pay = [r[0] for r in res]
        print(f"  {e}: payouts " + " ".join(f"{meta[i]['wd']}{meta[i]['day'].day}={p:g}" for i, p in zip(RUNGS[e], pay))
              + f"  sum={sum(pay):g}  n_yes={sum(1 for p in pay if p > 0)}  fractional payouts seen: {any(0 < p < 1 for p in pay)}"
              + f"  settle {tsf(res[0][1])}")
    else:
        print(f"  {e}: not settled ({sum(r is not None for r in res)} of {len(res)} rungs have a result)")
print("settlement prints on file for the MAX events:", {suffix(e): prints.get(e) for e in MAXEV})
print("settlement prints of the sibling WEEKLY/PEAK events (total calls, highest single day):")
for e in MAXEV:
    print(f"  {suffix(e)}: WEEKLY {prints.get(sib(e, 'KXHORMUZWEEKLY'), {}).get('v')}  PEAK {prints.get(sib(e, 'KXHORMUZPEAK'), {}).get('v')}")
print("READING: the primary rule names no tie; the secondary rule pays 1/N to each of N tied days, so the seven YES always pay")
print("exactly 1 in total (tie or not) and the seven NO always pay exactly 6.  Both settled weeks had one winner (no tie seen, n=2).")

# ------------------------------------------------------------------------------------------------ Q2
hdr("Q2  PARTITION SUMS AND FEE-INCLUSIVE LOCKS, EVERY RECORDED FRAME")
REAL = {}   # frame ts -> {rung id: market record} for MAX
for ts, ms in FR:
    REAL[ts] = {m["id"]: m for m in ms if m["series"] == SER}


def leg_fee(variant, rid, px, q):
    """fee per contract of one leg bought at px (taker), repo function engine.fees.fee."""
    mk = {"fee": meta[rid]["fee"]}
    if variant == "raw":
        return 0.07 * px * (1 - px)                        # 0.07 p (1-p), no rounding
    if variant == "lot1":
        return fees.fee(None, mk, px, 1)                   # one contract, rounded UP to the cent (worst case)
    if variant == "lot100":
        return fees.fee_per_contract(None, mk, px, lot=100)  # rounding spread over 100 contracts
    if variant == "lotq":
        return fees.fee(None, mk, px, q) / q               # lot = the tightest displayed leg (>=1 contract)
    raise ValueError(variant)


def frame_rows_d(e, r):
    return [r["d"][i] for i in RUNGS[e]]


VARS = ("raw", "lot100", "lotq", "lot1")
chk_na = [0, 0]
frame_rows = {}
for e in MAXEV:
    rows = []
    for ts in sorted(REAL):
        d = {i: REAL[ts][i] for i in RUNGS[e] if i in REAL[ts]}
        if not d:
            continue
        r = {"ts": ts, "n": len(d), "d": d}
        if len(d) == 7:
            ya = [d[i].get("ya") for i in RUNGS[e]]
            yb = [d[i].get("yb") for i in RUNGS[e]]
            yas = [d[i].get("yas") or 0.0 for i in RUNGS[e]]
            ybs = [d[i].get("ybs") or 0.0 for i in RUNGS[e]]
            na = []
            for i in RUNGS[e]:
                b, n = d[i].get("yb"), d[i].get("na")
                if b is not None and n is not None:
                    chk_na[0] += 1
                    chk_na[1] += abs(n - (1 - b)) > 1e-9
                na.append(n if n is not None else (1 - b if b is not None else None))
            r["yes_ok"] = all(x is not None for x in ya)
            r["no_ok"] = all(x is not None for x in na)
            r["bid_ok"] = all(x is not None for x in yb)
            r["Sya"] = sum(ya) if r["yes_ok"] else None
            r["Syb"] = sum(yb) if r["bid_ok"] else None
            r["Sna"] = sum(na) if r["no_ok"] else None
            r["ya"], r["na"], r["yb"] = ya, na, yb
            r["szY"] = min(yas) if r["yes_ok"] else None          # smallest displayed YES-ask leg
            r["szN"] = min(ybs) if r["no_ok"] else None           # NO ask size = YES bid size (buying NO hits the YES bid)
            r["two"] = r["yes_ok"] and r["bid_ok"]
        rows.append(r)
    frame_rows[e] = rows
print(f"check: recorded NO ask na equals 1 - YES bid on {chk_na[0] - chk_na[1]} of {chk_na[0]} rung-quotes that have both")
print("fee function: engine/fees.py  fee = ceil_cent(0.07 * qty * p * (1-p)) per leg, multiplier from the market's fee field (k, 1.0).")
print("variants: raw = 0.07p(1-p) unrounded; lot100 = leg fee on 100 contracts / 100; lotq = leg fee on a lot of the tightest")
print("displayed leg (floored to >=1) / lot; lot1 = one contract, rounded up to the cent per leg (most punishing).")
print("SIZE NOTE: 'size' below is the SMALLEST displayed leg of the seven (the whole lock can only be as big as that one leg).")

lock_summary = {}
for e in MAXEV:
    rows = frame_rows[e]
    n_any = len(rows)
    n7 = sum(1 for r in rows if r["n"] == 7)
    nY = sum(1 for r in rows if r["n"] == 7 and r["yes_ok"])
    nN = sum(1 for r in rows if r["n"] == 7 and r["no_ok"])
    n2 = sum(1 for r in rows if r["n"] == 7 and r.get("two"))
    print(f"\n{e}  (close {tsf(meta[RUNGS[e][0]]['close'])})  frames with >=1 rung {n_any}; with all 7 rungs present {n7}; "
          f"all 7 YES asks {nY}; all 7 NO asks {nN}; all 7 two-sided {n2}")
    print("  rung-count histogram of frames:", dict(sorted(collections.Counter(r["n"] for r in rows).items())))
    # per-frame table of sums (every frame with all 7 legs two-sided)
    print("  ts            hrs_to_close  sum_yb  sum_ya  sum_na(=7-sum_yb)  size_yes_leg  size_no_leg")
    cl = meta[RUNGS[e][0]]["close"]
    for r in rows:
        if r["n"] == 7 and r.get("two"):
            print(f"  {tsf(r['ts'])}  {(cl - r['ts']) / 3600:10.1f}  {r['Syb']:6.3f}  {r['Sya']:6.3f}  {r['Sna']:9.3f}"
                  f"          {r['szY']:12.2f}  {r['szN']:11.2f}")
    # locks
    for side, key, payout, szk in (("YES x7", "Sya", 1.0, "szY"), ("NO x7", "Sna", 6.0, "szN")):
        cand = [r for r in rows if r["n"] == 7 and r[{"Sya": "yes_ok", "Sna": "no_ok"}[key]]]
        print(f"  --- {side}: guaranteed payout {payout:g} (1/N tie rule); frames testable {len(cand)}")
        if not cand:
            continue
        for var in VARS:
            tried(f"Q2 lock {side} {var} x event")
            best = None; nlock = 0
            for r in cand:
                px = r["ya"] if side == "YES x7" else r["na"]
                q = max(1, int(r[szk])) if r[szk] is not None else 1
                fee_tot = sum(leg_fee(var, RUNGS[e][k], px[k], q) for k in range(7))
                cost = r[key] + fee_tot
                edge = payout - cost
                nlock += edge > 1e-12
                if best is None or cost < best[0]:
                    best = (cost, r, fee_tot, edge)
            cost, r, ft, edge = best
            print(f"    fee {var:7s}: frames with a lock {nlock:3d} of {len(cand)}; min total cost {cost:7.4f} "
                  f"(ask sum {r[key]:.4f} + fees {ft:.4f}) vs payout {payout:g}: edge {edge:+.4f} at {tsf(r['ts'])}, "
                  f"smallest displayed leg {r[szk]:.2f} contracts")
            lock_summary[(e, side, var)] = (nlock, len(cand), cost, edge, r[szk], r["ts"])
            if var in ("raw", "lot100"):
                for thr in (1, 10, 100):
                    sub = []
                    for r2 in cand:
                        if r2[szk] is not None and r2[szk] >= thr:
                            px2 = r2["ya"] if side == "YES x7" else r2["na"]
                            ft2 = sum(leg_fee(var, RUNGS[e][k], px2[k], max(1, int(r2[szk]))) for k in range(7))
                            sub.append((r2[key] + ft2, r2, ft2))
                    if sub:
                        c2_, r2, ft2 = min(sub, key=lambda x: x[0])
                        print(f"        smallest leg >= {thr:3d}: {len(sub):3d} frames, min cost {c2_:7.4f} (ask sum {r2[key]:.4f} + fees {ft2:.4f}), "
                              f"edge {payout - c2_:+.4f}, smallest leg {r2[szk]:.2f} at {tsf(r2['ts'])}")
                    else:
                        print(f"        smallest leg >= {thr:3d}:   0 frames")
                if var == "raw":
                    for r2 in cand:
                        px2 = r2["ya"] if side == "YES x7" else r2["na"]
                        ft2 = sum(0.07 * x * (1 - x) for x in px2)
                        if payout - (r2[key] + ft2) > 1e-12:
                            legsz = [d_.get("yas" if side == "YES x7" else "ybs") for d_ in (frame_rows_d(e, r2))]
                            print(f"        LOCK FRAME {tsf(r2['ts'])}: prices " + " ".join(f"{x:.3f}" for x in px2) + f" sum {r2[key]:.4f} fees {ft2:.4f} "
                                  f"edge {payout - r2[key] - ft2:+.4f}; displayed leg sizes " + " ".join(f"{x:g}" for x in legsz)
                                  + f"; $ at smallest leg {(payout - r2[key] - ft2) * r2[szk]:.4f}")
    # fee-free distance of the sums
    c2 = [r for r in rows if r["n"] == 7 and r.get("two")]
    if c2:
        print(f"  fee-free: min sum_ya {min(r['Sya'] for r in c2):.4f} (payout 1); max sum_yb {max(r['Syb'] for r in c2):.4f} "
              f"(YES-bid sum >1 is the NO lock: cost 7 - sum_yb < 6); median sum_ya {statistics.median(r['Sya'] for r in c2):.4f}, "
              f"median sum_yb {statistics.median(r['Syb'] for r in c2):.4f}; fee-free locks: sum_ya<1 in {sum(1 for r in c2 if r['Sya'] < 1)} of {len(c2)} frames, sum_yb>1 in {sum(1 for r in c2 if r['Syb'] > 1)} of {len(c2)}")
print("\nLOCK SUMMARY: frames with a fee-inclusive lock, all events, all fee variants:",
      sum(v[0] for v in lock_summary.values()), "of", sum(v[1] for v in lock_summary.values()), "frame-tests")

# ------------------------------------------------------------------------------------------------ Q3
hdr("Q3  SETTLED EVENTS: RUNG MIDS AT THE LAST PRE-CLOSE FRAME, ~24 h AND ~6 h OUT vs THE RESULT")


TOL_H = 4.0     # a horizon snapshot is used only if a frame with all 7 rungs two-sided lies within +-TOL_H hours of the target


def pick(e, target_ts, before):
    """frame with all 7 rungs two-sided nearest to target_ts (ts < close)."""
    c = [r for r in frame_rows[e] if r["n"] == 7 and r.get("two") and r["ts"] < before]
    return min(c, key=lambda r: abs(r["ts"] - target_ts)) if c else None


settled = [e for e in MAXEV if all(outcomes.get(i) is not None for i in RUNGS[e])]
live = [e for e in MAXEV if e not in settled]
uni = sum((1 / 7 - y) ** 2 for y in [1] + [0] * 6) / 7
print(f"settled events: {[suffix(e) for e in settled]}; live: {[suffix(e) for e in live]}; uniform-1/7 Brier per rung {uni:.4f}; horizon tolerance +-{TOL_H:g} h")
pooled = []
for e in settled:
    cl = meta[RUNGS[e][0]]["close"]
    ysets = [outcomes[i][0] for i in RUNGS[e]]
    assert all(outcomes[i][1] > cl - 1 for i in RUNGS[e])     # results settle at/after the close: no look-ahead in the join
    win = [meta[i]["wd"] + str(meta[i]["day"].day) for i, y in zip(RUNGS[e], ysets) if y > 0]
    wk = [k for k, y in enumerate(ysets) if y > 0][0]
    print(f"\n{e}: winner {win}")
    # (A) the very last recorded frame before the close, as recorded
    lastf = max(frame_rows[e], key=lambda r: r["ts"] if r["ts"] < cl else -1)
    print(f"  (A) last recorded frame before close: {tsf(lastf['ts'])} = {(cl - lastf['ts']) / 3600:.2f} h to close, AS RECORDED (a missing side is a one-sided book, so no mid):")
    print("      rung        bid    ask   last   bid_size ask_size  result")
    for k, i in enumerate(RUNGS[e]):
        m = lastf["d"][i]
        f3 = lambda x: "  --  " if x is None else f"{x:6.3f}"
        print(f"      {meta[i]['wd']} {meta[i]['day'].day:>2d}   {f3(m.get('yb'))} {f3(m.get('ya'))} {f3(m.get('last'))} {m.get('ybs') or 0:9.2f} {m.get('yas') or 0:9.2f}   {ysets[k]:g}")
    # first frame where the eventual winner traded >= 0.90 (a proxy for the result becoming public)
    fr90 = [r for r in sorted(frame_rows[e], key=lambda r: r["ts"]) if r["n"] == 7 and (r["d"][RUNGS[e][wk]].get("last") or 0) >= 0.90 and r["ts"] < cl]
    dayend = datetime.datetime.combine(meta[RUNGS[e][wk]]["day"] + datetime.timedelta(days=1), datetime.time(0, 0), datetime.timezone.utc).timestamp()
    if fr90:
        print(f"  info proxy: winner's last trade first >= 0.90 in the frame {tsf(fr90[0]['ts'])}: {(cl - fr90[0]['ts']) / 3600:.2f} h before close, "
              f"{(fr90[0]['ts'] - dayend) / 3600:.1f} h after the end of the winning day, {(outcomes[RUNGS[e][0]][1] - fr90[0]['ts']) / 3600:.2f} h before the settle time")
    else:
        print("  info proxy: the winner's last trade never reached 0.90 before the close")
    # (B) snapshots with all 7 rungs two-sided
    for hz, lab in ((0, "last all-7-two-sided frame"), (24, "~24 h out"), (6, "~6 h out")):
        if hz == 0:
            r = max((x for x in frame_rows[e] if x["n"] == 7 and x.get("two") and x["ts"] < cl), key=lambda x: x["ts"])
        else:
            r = pick(e, cl - hz * 3600, cl)
            if r is None or abs(r["ts"] - (cl - hz * 3600)) > TOL_H * 3600:
                print(f"  (B) {lab}: no all-7-two-sided frame within +-{TOL_H:g} h of the target (nearest {(cl - r['ts']) / 3600:.1f} h out): n/a")
                continue
        mids = [(r["yb"][k] + r["ya"][k]) / 2 for k in range(7)]
        sp = [r["ya"][k] - r["yb"][k] for k in range(7)]
        S = sum(mids)
        q = [m / S for m in mids]
        br_raw = sum((m - y) ** 2 for m, y in zip(mids, ysets)) / 7
        br_n = sum((m - y) ** 2 for m, y in zip(q, ysets)) / 7
        wq = q[wk]
        rank = 1 + sum(1 for x in q if x > wq)
        tried(f"Q3 mid snapshot {lab} x event")
        print(f"  (B) {lab}: frame {tsf(r['ts'])} = {(cl - r['ts']) / 3600:.2f} h to close (target {hz} h); sum of mids {S:.3f}")
        print("      rung        bid    ask   mid  norm.mid  spread  result")
        for k, i in enumerate(RUNGS[e]):
            print(f"      {meta[i]['wd']} {meta[i]['day'].day:>2d}   {r['yb'][k]:6.3f} {r['ya'][k]:6.3f} {mids[k]:6.3f} {q[k]:7.3f}  {sp[k]:6.3f}  {ysets[k]:g}")
        print(f"      Brier raw mid {br_raw:.4f}, normalised {br_n:.4f} (uniform {uni:.4f}); winner's normalised mid {wq:.3f}, rank {rank} of 7, "
              f"-ln(p_win) {-math.log(wq):.3f} (uniform {math.log(7):.3f})")
        for k in range(7):
            pooled.append((hz, mids[k], ysets[k]))
print("\npooled calibration of raw mids (events x rungs; NOT independent: exactly one YES per event):")
for hz, lab in ((0, "last 2-sided"), (24, "~24 h"), (6, "~6 h")):
    pts = [(m, y) for h, m, y in pooled if h == hz]
    if not pts:
        continue
    for lo, hi in ((0, 0.10), (0.10, 0.25), (0.25, 1.01)):
        b = [(m, y) for m, y in pts if lo <= m < hi]
        if b:
            print(f"  {lab:14s} mid in [{lo:.2f},{min(hi, 1):.2f}): n={len(b):2d} mean mid {sum(m for m, _ in b) / len(b):.3f} "
                  f"hit rate {sum(y for _, y in b) / len(b):.3f} wins {int(sum(y for _, y in b))}")
print("READING: 2 events = 2 independent outcomes. Any Brier or hit-rate line above has n_eff 2; it is a description, not evidence.")

# ------------------------------------------------------------------------------------------------ Q4
hdr("Q4  WEEKDAY PREFERENCE AND THE WEEKLY LADDER'S IMPLIED TOTAL")
print("Time-average of the normalised mid per weekday (frames with all 7 rungs two-sided), all frames and frames >= 48 h before close:")
wd_avg = collections.defaultdict(list)
for e in MAXEV:
    cl = meta[RUNGS[e][0]]["close"]
    for lab, cut in (("all frames", 1e18), (">=48h out", 48)):
        c = [r for r in frame_rows[e] if r["n"] == 7 and r.get("two") and (cl - r["ts"]) / 3600 >= (0 if cut == 1e18 else cut)]
        if not c:
            continue
        avg = [0.0] * 7
        for r in c:
            mids = [(r["yb"][k] + r["ya"][k]) / 2 for k in range(7)]
            S = sum(mids)
            for k in range(7):
                avg[k] += mids[k] / S / len(c)
        fav = max(range(7), key=lambda k: avg[k])
        tried(f"Q4 weekday average {lab} x event")
        print(f"  {suffix(e)} {lab:10s} n={len(c):3d}: " + " ".join(f"{meta[RUNGS[e][k]]['wd']}{avg[k]:.3f}" for k in range(7))
              + f"  favourite {meta[RUNGS[e][fav]]['wd']}{meta[RUNGS[e][fav]]['day'].day}")
        if lab == "all frames":
            for k in range(7):
                wd_avg[meta[RUNGS[e][k]]["wd"]].append(avg[k])
print("  pooled over the events above (all frames), mean normalised mid by weekday: " +
      " ".join(f"{w}{sum(v) / len(v):.3f}" for w, v in sorted(wd_avg.items(), key=lambda kv: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].index(kv[0]))))
print("  latest frame of each event (normalised mids):")
for e in MAXEV:
    r = [x for x in frame_rows[e] if x["n"] == 7 and x.get("two")][-1]
    mids = [(r["yb"][k] + r["ya"][k]) / 2 for k in range(7)]
    S = sum(mids)
    print(f"    {suffix(e)} {tsf(r['ts'])}: " + " ".join(f"{meta[RUNGS[e][k]]['wd']}{mids[k] / S:.3f}" for k in range(7)))


print("\nTimeline: normalised mids at the end (00:00Z) of each day of the week, frame with all 7 rungs two-sided nearest to that instant (within 2 h), and the first such frame:")
for e in MAXEV:
    cl = meta[RUNGS[e][0]]["close"]
    cands = [r for r in frame_rows[e] if r["n"] == 7 and r.get("two")]
    wk_ = [k for k, i in enumerate(RUNGS[e]) if (outcomes.get(i) or [0])[0] > 0]
    print(f"  {suffix(e)} (winner: {meta[RUNGS[e][wk_[0]]]['wd'] + str(meta[RUNGS[e][wk_[0]]]['day'].day) if wk_ else 'not settled'})")
    rows_t = [("first", cands[0])] if cands else []
    for i in RUNGS[e]:
        t0 = datetime.datetime.combine(meta[i]["day"] + datetime.timedelta(days=1), datetime.time(0, 0), datetime.timezone.utc).timestamp()
        near = min(cands, key=lambda r: abs(r["ts"] - t0)) if cands else None
        if near is not None and abs(near["ts"] - t0) <= 2 * 3600 and near["ts"] < cl:
            rows_t.append((f"end {meta[i]['wd']}", near))
        else:
            rows_t.append((f"end {meta[i]['wd']}", None))
    for lab, r in rows_t:
        if r is None:
            print(f"    {lab:8s}: no such frame")
            continue
        mids = [(r["yb"][k] + r["ya"][k]) / 2 for k in range(7)]
        S = sum(mids)
        print(f"    {lab:8s} {tsf(r['ts'])} ({(cl - r['ts']) / 3600:6.1f} h to close): " + " ".join(f"{meta[RUNGS[e][k]]['wd']}{mids[k] / S:.3f}" for k in range(7)))


def implied_mean(ms):
    """sum_K P(X>K) from two-sided rung mids; P=1 below the lowest rung; linear between rungs; 0 above the highest rung.
    Returns (mean, n rungs, lowest rung mid, highest rung ask) or None (<4 two-sided rungs)."""
    d = {}
    for m in ms:
        K = (m.get("strike") or {}).get("floor")
        yb, ya = m.get("yb"), m.get("ya")
        if K is None and m.get("title"):
            t = re.search(r"\[Above (\d+)\]", m["title"])
            K = float(t.group(1)) if t else None
        if K is None or yb is None or ya is None or not ya > yb or ya <= 0:
            continue
        if yb <= 0 and ya > 0.05:
            continue
        d[int(K)] = ((yb + ya) / 2, ya)
    ks = sorted(d)
    if len(ks) < 4:
        return None
    lo, hi = ks[0], ks[-1]
    tot = 0.0
    for K in range(lo, hi):
        a = max(k for k in ks if k <= K)
        b = min(k for k in ks if k >= K)
        pa, pb = d[a][0], d[b][0]
        tot += pa if a == b else pa + (pb - pa) * (K - a) / (b - a)
    return lo + tot, len(ks), d[lo][0], d[hi][1]


LAD = collections.defaultdict(list)     # (series, event) -> [(ts, [markets])]
for ts, ms in FR:
    bys = collections.defaultdict(list)
    for m in ms:
        if m["series"] in ("KXHORMUZWEEKLY", "KXHORMUZPEAK"):
            bys[(m["series"], m["event"])].append(m)
    for k, v in bys.items():
        LAD[k].append((ts, v))


def pois_max(lam):
    """iid Poisson(lam) on 7 days: E[max], P(unique max), P(tie for the max)."""
    f = [math.exp(-lam)]
    for n in range(1, 400):
        f.append(f[-1] * lam / n)
    F = []
    s = 0.0
    for x in f:
        s += x
        F.append(s)
    Emax = sum(1 - F[m] ** 7 for m in range(400))
    uniq = sum(7 * f[m] * (F[m - 1] if m > 0 else 0.0) ** 6 for m in range(400))
    return Emax, uniq, 1 - uniq


print("\nWeekly-ladder implied total N (KXHORMUZWEEKLY) vs the MAX ladder, at the frame nearest each horizon (frames of the WEEKLY ladder):")
print("  method: implied_mean() in this file (own code; mid of two-sided rungs, P=1 below lowest rung, 0 above highest; wings shown).")
print("  'iid Poisson ref' is a MODEL (7 exchangeable days with mean N/7), not data: it gives what a weekday-blind market would price.")
print("  event   h_out  frame       E[N]  rungs lowmid highask | lam=N/7  E[max]pois  P(uniq)pois  P(tie)pois | PEAK E[M]  | MAX sum q^2  eff.days")
for e in MAXEV:
    cl = meta[RUNGS[e][0]]["close"]
    wk = LAD.get(("KXHORMUZWEEKLY", sib(e, "KXHORMUZWEEKLY")), [])
    pk = LAD.get(("KXHORMUZPEAK", sib(e, "KXHORMUZPEAK")), [])
    for hz in ((120, 72, 48, 24, 6) if e in settled else (None,)):
        if hz is None:
            t = wk[-1][0] if wk else None
        else:
            t = min((x[0] for x in wk if x[0] < cl), key=lambda u: abs(u - (cl - hz * 3600)), default=None)
            if t is not None and abs(t - (cl - hz * 3600)) > TOL_H * 3600:
                print(f"  {suffix(e)} {hz:>4d}h: no WEEKLY frame within +-{TOL_H:g} h of the target (nearest {(cl - t) / 3600:.1f} h out): n/a")
                continue
        if t is None:
            continue
        wm = dict(wk)[t] if False else [v for u, v in wk if u == t][0]
        im = implied_mean(wm)
        if im is None:
            print(f"  {suffix(e)} frame {tsf(t)}: <4 two-sided WEEKLY rungs")
            continue
        pt = min((x[0] for x in pk if x[0] <= t + 1e-6), key=lambda u: abs(u - t), default=None) if pk else None
        pim = implied_mean([v for u, v in pk if u == pt][0]) if pt is not None else None
        mr = min((r for r in frame_rows[e] if r["n"] == 7 and r.get("two")), key=lambda r: abs(r["ts"] - t))
        mids = [(mr["yb"][k] + mr["ya"][k]) / 2 for k in range(7)]
        S = sum(mids)
        q = [x / S for x in mids]
        ss = sum(x * x for x in q)
        lam = im[0] / 7
        em, un, tie = pois_max(lam)
        tried("Q4 weekly-implied vs MAX concentration x event x horizon")
        print(f"  {suffix(e)} {'live ' if hz is None else f'{hz:>4d}h'} {tsf(t)} {im[0]:6.2f} {im[1]:5d} {im[2]:6.2f} {im[3]:6.2f} | {lam:6.3f}  {em:9.2f}  {un:10.3f}  {tie:9.3f} |"
              f" {('%.2f (%d rungs)' % (pim[0], pim[1])) if pim else 'n/a':>14s} | {ss:9.4f}  {1 / ss:7.2f}  (MAX frame {tsf(mr['ts'])})")
print("  settled prints for comparison: " + "; ".join(f"{suffix(e)} total {prints[sib(e, 'KXHORMUZWEEKLY')]['v']:g}, highest day {prints[sib(e, 'KXHORMUZPEAK')]['v']:g}" for e in settled))
print("  WHAT THE PRINTS IMPLY (arithmetic on printed numbers, no daily data):")
for e in settled:
    N, M = prints[sib(e, "KXHORMUZWEEKLY")]["v"], prints[sib(e, "KXHORMUZPEAK")]["v"]
    w = [meta[i]["wd"] + str(meta[i]["day"].day) for i, y in zip(RUNGS[e], [outcomes[i][0] for i in RUNGS[e]]) if y > 0][0]
    lam = N / 7
    em, un, tie = pois_max(lam)
    print(f"    {suffix(e)}: N={N:g}, peak M={M:g} (on the MAX winner {w} if the PEAK and MAX sources agree), the other 6 days sum to {N - M:g} "
          f"(mean {(N - M) / 6:.2f}/day, each <= {M - 1:g} because the max was unique); consistency N <= 7M: {N <= 7 * M}, unique-max bound N <= 7M-6: {N <= 7 * M - 6}; "
          f"iid-Poisson(lam={lam:.2f}) reference E[max] {em:.2f}, P(unique max) {un:.2f}")
print("  MISSING: the seven daily counts of each week (IMF PortWatch daily series; not a feed here, its licence forbids automated bulk fetch)."
      " Without them the weekly total and the peak cannot say WHICH day is the maximum; both ladders are invariant to permuting the days.")

# ------------------------------------------------------------------------------------------------ Q5
hdr("Q5  RELATIVE-VALUE LINKS: WHAT IS STRUCTURAL, WHAT IS MODEL, HOW MANY WEEKS")
print("(a) Structural locks available from the three ladders of one week (each is a payoff identity, fee-inclusive, taker):")
print("    MAX partition      : 7 YES pay 1 / 7 NO pay 6 -> tested in Q2.")
print("    WEEKLY>K vs PEAK>k : W>K implies M>=ceil((K+1)/7), so YES(M>k)+NO(W>K) pays >=1 with k=ceil((K+1)/7)-1;")
print("    PEAK>k vs WEEKLY>k : M>k implies W>k (daily counts are >=0), so YES(W>k)+NO(M>k) pays >=1.")
print("    Assumes both ladders settle on the same PortWatch window and integer counts (same wording: 'above K from <start> to <end>').")
SER2 = ("KXHORMUZWEEKLY", "KXHORMUZPEAK")
best_link = {}
nfr_link = collections.Counter()
for ts, ms in FR:
    bys = collections.defaultdict(dict)
    for m in ms:
        if m["series"] in SER2:
            K = (m.get("strike") or {}).get("floor")
            if K is None:
                t = re.search(r"\[Above (\d+)\]", m.get("title", ""))
                K = float(t.group(1)) if t else None
            if K is not None:
                bys[(m["event"][2:].split("-")[0], suffix(m["event"]))][int(K)] = m
    for (s, suf), d in bys.items():
        pass
    evs = collections.defaultdict(lambda: {"KXHORMUZWEEKLY": {}, "KXHORMUZPEAK": {}})
    for m in ms:
        if m["series"] in SER2:
            K = (m.get("strike") or {}).get("floor")
            if K is None:
                t = re.search(r"\[Above (\d+)\]", m.get("title", ""))
                K = float(t.group(1)) if t else None
            if K is not None:
                evs[suffix(m["event"])][m["series"]][int(K)] = m
    for suf, dd in evs.items():
        Wd, Pd = dd["KXHORMUZWEEKLY"], dd["KXHORMUZPEAK"]
        pairs = []
        for K, wm in Wd.items():
            k = -(-(K + 1) // 7) - 1
            if k in Pd:
                pairs.append(("W>K,P>k", wm, Pd[k], K, k, "no_w_yes_p"))
        for k, pm in Pd.items():
            if k in Wd:
                pairs.append(("P>k,W>k", Wd[k], pm, k, k, "yes_w_no_p"))
        for fam, wm, pm, K, k, kind in pairs:
            nfr_link[fam] += 1
            if kind == "no_w_yes_p":
                ask_no_w = (1 - wm["yb"]) if wm.get("yb") is not None else None
                yes_p = pm.get("ya")
                legs = [(ask_no_w, wm), (yes_p, pm)]
                sz = min(wm.get("ybs") or 0.0, pm.get("yas") or 0.0)
            else:
                yes_w = wm.get("ya")
                ask_no_p = (1 - pm["yb"]) if pm.get("yb") is not None else None
                legs = [(yes_w, wm), (ask_no_p, pm)]
                sz = min(wm.get("yas") or 0.0, pm.get("ybs") or 0.0)
            if any(px is None for px, _ in legs):
                continue
            for var in ("raw", "lot1"):
                ft = 0.0
                for px, mm in legs:
                    if var == "raw":
                        ft += 0.07 * px * (1 - px)
                    else:
                        ft += fees.fee(None, {"fee": mm.get("fee")}, px, 1)
                cost = sum(px for px, _ in legs) + ft
                key = (suf, fam, var)
                if key not in best_link or cost < best_link[key][0]:
                    best_link[key] = (cost, ts, K, k, sz, sum(px for px, _ in legs))
for fam, n in sorted(nfr_link.items()):
    tried(f"Q5 W/P bound {fam} x event x fee variant", 0)
print("    rung-pair quotes scanned per family (all frames, all events):", dict(sorted(nfr_link.items())))
print("    cheapest cost found per event/family/fee variant (payout >= 1; edge = 1 - cost):")
for (suf, fam, var), (c, ts, K, k, sz, raw) in sorted(best_link.items()):
    tried("Q5 W/P bound cell")
    print(f"      {suf} {fam} fee {var:4s}: min cost {c:.4f} (legs {raw:.4f}) edge {1 - c:+.4f}  rungs W/P K={K},k={k}  at {tsf(ts)}  smaller displayed leg {sz:.2f}")
print("    locks found (edge > 0):", sum(1 for v in best_link.values() if 1 - v[0] > 1e-12), "of", len(best_link), "cells")
print()
print("(b) MAX rungs vs the weekly/peak ladders, beyond the partition: the WEEKLY and PEAK ladders are symmetric in the seven days,")
print("    so no payoff identity ties one weekday's MAX rung to them. The only link is a MODEL one: a weekday-blind market prices")
print("    each rung at 1/7 (Q4's iid reference), and the MAX ladder's concentration (sum q^2 vs 1/7) is then a view about WHICH day,")
print("    which only the daily counts could check. Verdict on a weekday-blind tilt is in the note.")
print()
print("(c) Weeks needed (fund bar: t 3.02, one-sided 0.05; power 80%) to confirm a per-contract mean edge e on one rung bet per week at p=1/7:")
sd = math.sqrt(1 / 7 * 6 / 7)
print(f"    per-contract sd at p=1/7: {sd:.3f}")
for edge in (0.01, 0.02, 0.05, 0.10):
    n = ((3.02 + 0.84) * sd / edge) ** 2
    print(f"    edge {edge * 100:4.0f}c net of fees: {n:8.0f} weeks  ({n / 52:6.1f} years)")
print("    (with one event a week and a single winner among seven rungs, weeks = independent events; we have 2 settled.)")

# ------------------------------------------------------------------------------------------------ end
hdr("TRIED CELLS (every test family run by this script; the count is what a reader should deflate significance by)")
tot = 0
for k, v in TRIED.items():
    if v:
        print(f"  {v:3d}  {k}")
        tot += v
print(f"  total tried cells: {tot}")
