#!/usr/bin/env python3
"""P4 / CRACK-210: the ladder control K2 lacked. KXAAAGASW-27JAN04 (W-04JAN) listing centre vs the day ladder, vs a carry-forward
drift model, vs the same quantities on the earlier weeklies at the SAME lead hours (the no-step control). 2026-12-29.

Paper money, measurement only: no edge claimed, no trade. Reads the synced ledger (data/, read-only) through engine.panel and
data/meta/settle_values.json (cross-check only). Run from the repo root:
    python3 -I research/notes/p4-w04jan-listing-2026-12-29.py > research/notes/p4-w04jan-listing-2026-12-29.out.txt

CHOICES (fixed in this header before any number was computed):
  C1 interior two-sided rung: yb and ya both quoted, 0 < yb <= ya < 1, mid strictly inside (0.04, 0.96)   [same as p4-k2-power-2026-12-27.py]
  C2 centre/sd = MID-PRICE method: least-squares normal fit to the rung mids, min sum (1-Phi((K-mu)/sd) - mid)^2 over the interior rungs
     (same estimator as p4-k2-power-2026-12-27.py). Weekly needs >= 4 interior rungs; daily >= 3 (two parameters).
     No size or spread filter (the hourly history frames carry no sizes). Dust-size quotes in recorded frames therefore count.
  C3 daily ladder 'open at the same frame' = the nearest-closing KXAAAGASD event with close > frame ts, fitted the same way.
  C4 last settled print at a frame = the newest AAA daily print (panel.prints, series KXAAAGASD) whose recorded settle ts <= frame ts
     (no look-ahead). Print date = UTC date of the event close. h = days from that date to the weekly's print date (its close date).
  C5 CARRY-FORWARD DRIFT MODEL = P_last + h * m. m = mean over the 4 previous weekly cycles (the 4 newest KXAAAGASW events with a
     print settled <= frame ts and close before the target) of [W_print - daily_print(date(W) - h days)] / h, i.e. each cycle's average
     1-day change over the same h-day lead. All 4 cycles needed.
  C6 G = ladder centre - drift model (cents); D = ladder centre - day-ladder centre (cents). Both measured at the same frame.
  C7 CONTROL = every earlier weekly in the ledger (hourly history frames + recorded frames) with a frame within +-1.0 h of the
     W-04JAN first-frame lead (hours before its close), >= 4 interior rungs, computable D and drift model. Strict, no fall-back.
     A wider sensitivity (nearest frame within +-6 h that qualifies) is printed beside it and counted as a look.
  C8 'normal D' = mean and sample sd of D over the controls; z = (W-04JAN value - mean) / sd. n is small; read z as a ruler, not a test.
History-frame caveat (panel.history_frames): yb/ya are the CLOSING best bid/ask of that hour, sizes 0. Recorded frames are 30-minute tops of book.
"""
import json
import math
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
W, DAY = "KXAAAGASW", "KXAAAGASD"
TARGET = "K:KXAAAGASW-27JAN04"
NEXT = "K:KXAAAGASW-27JAN11"
SEC = 3600.0


def utc(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def udate(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def ddays(a, b):
    """whole days from date string a to b."""
    f = lambda s: time.mktime(time.strptime(s, "%Y-%m-%d"))
    return round((f(b) - f(a)) / 86400.0)


def dminus(d, n):
    t = time.mktime(time.strptime(d, "%Y-%m-%d")) - n * 86400
    return time.strftime("%Y-%m-%d", time.localtime(t))


# ---------------------------------------------------------------------------------------------------- load
def load():
    meta, snap, src = {}, defaultdict(dict), {}
    allev = set()
    nfr = {"hist": 0, "rec": 0}
    for tag, it in (("hist", panel.history_frames(DATA)), ("rec", panel.frames(DATA))):
        for fr in it:
            if fr.get("ok") is False:
                continue
            ts = float(fr["ts"])
            nfr[tag] += 1
            for m in fr["markets"]:
                if m.get("event"):
                    allev.add(m["event"])
                if m.get("series") not in (W, DAY):
                    continue
                s = m.get("strike") or {}
                if s.get("type") not in ("greater", "greater_or_equal") or s.get("floor") is None:
                    continue
                ev = m["event"]
                meta.setdefault(ev, {"ser": m["series"], "close": float(m["close"])})
                key = (ts, tag)
                snap[key].setdefault(ev, {})[float(s["floor"])] = (m.get("yb"), m.get("ya"))
    evts = defaultdict(list)
    for key in sorted(snap):
        for ev in snap[key]:
            evts[ev].append(key)
    return meta, snap, evts, nfr, allev


def interior(q, lo=0.04, hi=0.96):
    out = []
    for k, (yb, ya) in q.items():
        if yb is None or ya is None or not (0.0 < yb <= ya < 1.0):
            continue
        mid = 0.5 * (yb + ya)
        if lo < mid < hi:
            out.append((k, mid))
    return sorted(out)


def fit_normal(pts):
    def sse(mu, sd):
        return sum((0.5 * math.erfc((k - mu) / (sd * math.sqrt(2.0))) - p) ** 2 for k, p in pts)
    ks = [k for k, _ in pts]
    mus = [min(ks) - 0.05 + 0.002 * i for i in range(int((max(ks) - min(ks) + 0.10) / 0.002) + 1)]
    sds = [0.002 * 1.15 ** i for i in range(40)]
    _, mu, sd = min(((sse(mu, sd), mu, sd) for mu in mus for sd in sds))
    for step in (0.001, 0.0004, 0.0002, 0.0001, 0.00004, 0.00002):
        for _ in range(4):
            cand = [(sse(mu + i * step, sd + j * step), mu + i * step, sd + j * step)
                    for i in range(-4, 5) for j in range(-4, 5) if sd + j * step > 0.0005]
            b = min(cand)
            if b[1] == mu and b[2] == sd:
                break
            _, mu, sd = b
    return mu, sd


def fit(q, nmin):
    pts = interior(q)
    if len(pts) < nmin:
        return None
    mu, sd = fit_normal(pts)
    return {"mu": mu, "sd": sd, "n": len(pts)}


# ---------------------------------------------------------------------------------------------------- prints / drift
def load_prints():
    p = panel.prints(DATA)
    daily, weekly = {}, {}
    for ev, v in p.items():
        if v.get("series") == DAY:
            daily[udate(v["close"])] = (float(v["v"]), float(v["ts"]), ev)
        elif v.get("series") == W:
            weekly[ev] = (float(v["v"]), float(v["ts"]), v["close"])
    return daily, weekly


def drift(ts, tclose, daily, weekly):
    """(P_last, last_date, h, m_cents_per_day, model, cycles) or None. No print with settle ts > frame ts is used."""
    ok = [(d, v) for d, (v, sts, _) in daily.items() if sts <= ts]
    if not ok:
        return None
    dl, pl = max(ok)
    h = ddays(dl, udate(tclose))
    if h < 1:
        return None
    cyc = sorted(((c, ev, v) for ev, (v, sts, c) in weekly.items() if sts <= ts and c < tclose), reverse=True)[:4]
    if len(cyc) < 4:
        return None
    ch = []
    for c, ev, v in cyc:
        d0 = dminus(udate(c), h)
        if d0 not in daily:
            return None
        ch.append((v - daily[d0][0]) / h)
    m = sum(ch) / 4.0
    return {"pl": pl, "dl": dl, "h": h, "m": m, "model": pl + h * m, "cyc": [e for _, e, _ in cyc], "ch": ch}


# ---------------------------------------------------------------------------------------------------- one frame
def daily_at(key, snap, meta):
    ts = key[0]
    c = [(meta[e]["close"], e) for e in snap[key] if meta[e]["ser"] == DAY and meta[e]["close"] > ts]
    return min(c)[1] if c else None


def measure(key, ev, snap, meta, daily, weekly):
    ts = key[0]
    cw = fit(snap[key][ev], 4)
    if cw is None:
        return None
    dev = daily_at(key, snap, meta)
    cd = fit(snap[key][dev], 3) if dev else None
    dr = drift(ts, meta[ev]["close"], daily, weekly)
    r = {"ts": ts, "src": key[1], "lead_h": (meta[ev]["close"] - ts) / SEC, "n": cw["n"], "mu": cw["mu"], "sd": cw["sd"],
         "dev": dev, "dmu": cd["mu"] if cd else None, "dn": cd["n"] if cd else None, "dr": dr}
    r["D"] = 100 * (cw["mu"] - cd["mu"]) if cd else None
    r["G"] = 100 * (cw["mu"] - dr["model"]) if dr else None
    r["L"] = 100 * (cw["mu"] - dr["pl"]) if dr else None
    return r


def f2(x, w=7, d=2):
    return f"{x:{w}.{d}f}" if x is not None else " " * (w - 3) + "n/a"


def main():
    t0 = time.time()
    meta, snap, evts, nfr, allev = load()
    daily, weekly = load_prints()
    print("P4 / CRACK-210: W-27JAN04 listing centre vs day ladder, drift model and the earlier weeklies (2026-12-29)")
    print(f"frames read: history {nfr['hist']} (hourly closing quotes), recorded {nfr['rec']} (30-min). newest recorded frame "
          f"{utc(max(k[0] for k in snap if k[1] == 'rec'))}")
    print(f"daily AAA prints {len(daily)}, weekly AAA prints {len(weekly)}; newest daily print {max(daily)} = {daily[max(daily)][0]:.4f} "
          f"(settle ts {utc(daily[max(daily)][1])})")
    sv = json.load(open(DATA / "meta" / "settle_values.json"))
    print("cross-check data/meta/settle_values.json: " + ", ".join(
        f"{e.split(':')[1]}={sv[e]['v']}" for e in ("K:KXAAAGASD-26DEC28", "K:KXAAAGASW-26DEC28", "K:KXAAAGASW-26DEC21") if e in sv))
    nxt = [e for e in allev if "KXAAAGASW-27JAN11" in e]
    print(f"KXAAAGASW-27JAN11 in any recorded or history frame (engine.panel): {'YES ' + str(nxt) if nxt else 'NO'}")
    print("recorded weekly/daily AAA gas events newer than 26DEC28:", sorted(e for e in allev if (W in e or DAY in e) and "NJ" not in e
          and any(t in e for t in ("-26DEC29", "-26DEC30", "-26DEC31", "-27JAN")))[:20])

    # ---------------------------------------------------------------- Part 1a: every frame of W-04JAN
    print("\n=== 1. KXAAAGASW-27JAN04, every recorded frame with >= 4 interior two-sided rungs (normal fit to mids; cents) ===")
    close = meta[TARGET]["close"]
    print(f"close {utc(close)}; first frame of any kind {utc(evts[TARGET][0][0])}; frames of the event {len(evts[TARGET])}")
    print("frame time  lead_d  nW   centre   sd_c | day ladder  nD  centre |      D | last print (date) h  m c/d | drift model |     G | centre-last")
    rows = []
    for key in evts[TARGET]:
        r = measure(key, TARGET, snap, meta, daily, weekly)
        if r is None:
            continue
        rows.append(r)
        dr = r["dr"]
        print(f"{utc(r['ts'])}  {r['lead_h']/24:6.3f} {r['n']:3d}  {r['mu']:7.4f} {100*r['sd']:6.2f} | "
              f"{(r['dev'] or 'none').split('-')[-1]:>10s} {r['dn'] or 0:3d}  {f2(r['dmu'],7,4)} | {f2(r['D'])} | "
              f"{dr['pl']:.4f} ({dr['dl'][5:]}) {dr['h']} {100*dr['m']:6.3f} | {dr['model']:.4f}     | {f2(r['G'])} | {f2(r['L'])}")
    first, last = rows[0], rows[-1]
    if rows:
        dr = first["dr"]
        print(f"\nfirst frame {utc(first['ts'])} (lead {first['lead_h']:.2f} h = {first['lead_h']/24:.3f} d): centre {first['mu']:.4f}, sd {100*first['sd']:.2f}c, "
              f"{first['n']} interior rungs")
        print(f"  day ladder {first['dev']}: centre {first['dmu']:.4f} ({first['dn']} interior)  ->  D_w04 = {first['D']:+.2f}c")
        print(f"  last settled print {dr['dl']} = {dr['pl']:.4f}; prior-4-cycle mean 1-day change over h={dr['h']} d "
              f"= {100*dr['m']:+.3f} c/day (cycles {[c.split('-')[-1] for c in dr['cyc']]}: "
              + ", ".join(f"{100*x:+.3f}" for x in dr['ch']) + ")")
        print(f"  drift-model centre {dr['model']:.4f}; ladder centre minus drift model G_w04 = {first['G']:+.2f}c; minus last print {first['L']:+.2f}c")
        lastD = [r for r in rows if r["D"] is not None][-1]
        print(f"  D is computable (day ladder with >= 3 interior rungs) in {sum(1 for r in rows if r['D'] is not None)} of {len(rows)} frames; "
              f"the newest is {utc(lastD['ts'])} (lead {lastD['lead_h']:.1f} h)")
        print(f"  D change over the lead, first -> newest frame with a D ({utc(first['ts'])} -> {utc(lastD['ts'])}, lead {first['lead_h']:.1f} -> {lastD['lead_h']:.1f} h, "
              f"both against {first['dev'].split('-')[-1]}): {first['D']:+.2f}c -> {lastD['D']:+.2f}c = {lastD['D']-first['D']:+.2f}c")
        print(f"  G change over the lead, first -> latest frame ({utc(first['ts'])} -> {utc(last['ts'])}, lead {first['lead_h']:.1f} -> {last['lead_h']:.1f} h): "
              f"{first['G']:+.2f}c -> {last['G']:+.2f}c = {last['G']-first['G']:+.2f}c; ladder centre moved {100*(last['mu']-first['mu']):+.2f}c "
              f"({first['mu']:.4f} -> {last['mu']:.4f}); the drift model did not move (no new print since 12-28 14:20Z)")
        q0 = snap[[k for k in evts[TARGET] if k[0] == first['ts']][0]][first['dev']]
        print("  day-ladder rungs at the first frame (strike yb/ya): " + "  ".join(
            f"{k:.3f}:{b:.2f}/{a:.2f}" for k, (b, a) in sorted(q0.items()) if b is not None and a is not None and 0.0 < b <= a < 1.0 and 0.02 < 0.5 * (a + b) < 0.98))

    # ---------------------------------------------------------------- Part 1b: controls at the same lead
    L0, L1, L1D = first["lead_h"], last["lead_h"], lastD["lead_h"]
    wevs = sorted((e for e in meta if meta[e]["ser"] == W and e != TARGET and e in {x for x in weekly}), key=lambda e: meta[e]["close"])
    print(f"\n=== 2. Controls: earlier weeklies at the SAME lead hours as the W-04JAN first frame ({L0:.2f} h before close) ; also at the lead of the newest frame with a D ({L1D:.2f} h) and of the latest frame ({L1:.2f} h) ===")
    print("strict window +-1.0 h of the target lead; every weekly with a print in the ledger is listed; 'why' says why one is missing")

    def pick(ev, lead, tol, need_d=True):
        tgt = meta[ev]["close"] - lead * SEC
        best = None
        for key in evts[ev]:
            if abs(key[0] - tgt) <= tol * SEC and (best is None or abs(key[0] - tgt) < abs(best[0] - tgt)):
                cand = measure(key, ev, snap, meta, daily, weekly)
                if cand and cand["G"] is not None and (cand["D"] is not None or not need_d):
                    best = (key[0], key, cand)
        return best[2] if best else None

    ctr0, ctr1, ctr1d, wide = {}, {}, {}, {}
    print("event            close      lead_h src   nW  centre  sd_c |  dayev   D(c)  | last print  h   m c/d  drift model |   G(c) | lead_h(latest) D1(c)  G1(c)")
    for ev in wevs:
        r0 = pick(ev, L0, 1.0)
        r1 = pick(ev, L1, 1.0, need_d=False)
        r1d = pick(ev, L1D, 1.0)
        rw = pick(ev, L0, 6.0)
        tag = ev.split(":")[1]
        if r0 is None:
            why = "no qualifying frame within +-1 h"
            print(f"{tag:<16s} {utc(meta[ev]['close'])}   -- {why}" + ("; wide window: " + f"{utc(rw['ts'])} D {rw['D']:+.2f} G {rw['G']:+.2f}" if rw else ""))
            if rw:
                wide[ev] = rw
            continue
        ctr0[ev] = r0
        wide[ev] = rw or r0
        if r1:
            ctr1[ev] = r1
        if r1d:
            ctr1d[ev] = r1d
        dr = r0["dr"]
        s1 = f"{r1['lead_h']:7.2f}  {f2(r1['D'],6)} {r1['G']:+6.2f}" if r1 else "      --      --     --"
        print(f"{tag:<16s} {utc(meta[ev]['close'])} {r0['lead_h']:7.2f} {r0['src']:<4s} {r0['n']:3d} {r0['mu']:7.4f} {100*r0['sd']:5.2f} | "
              f"{r0['dev'].split('-')[-1]:>6s} {r0['D']:+7.2f} | {dr['pl']:.4f} {dr['h']} {100*dr['m']:+6.3f}  {dr['model']:.4f} | {r0['G']:+7.2f} | {s1}")

    def summ(vals):
        return (st.mean(vals), st.stdev(vals), len(vals)) if len(vals) >= 2 else (None, None, len(vals))

    print("\n--- no-step control summary (strict +-1 h) ---")
    out = {}
    for name, key in (("D  (centre - day-ladder centre)", "D"), ("G  (centre - drift model)", "G"), ("L  (centre - last print)", "L")):
        v = [r[key] for r in ctr0.values()]
        m, s, n = summ(v)
        out[key] = (m, s, n)
        print(f"{name:<34s} mean {m:+7.2f}c  sd {s:6.2f}c  n {n}   min {min(v):+.2f}  max {max(v):+.2f}   (W-04JAN first frame: {first[key]:+.2f}c, "
              f"z = {(first[key]-m)/s:+.2f})")
    print(f"W-04JAN G_w04 = {first['G']:+.2f}c is {first['G']/out['D'][1]:+.2f} x the control sd of D ({out['D'][1]:.2f}c), {first['G']/out['G'][1]:+.2f} x the control sd of G ({out['G'][1]:.2f}c); "
          f"above the control mean of G by {first['G']-out['G'][0]:+.2f}c")
    print(f"W-04JAN D_w04 = {first['D']:+.2f}c is {first['D']-out['D'][0]:+.2f}c above the control mean of D ({out['D'][0]:+.2f}c) = {(first['D']-out['D'][0])/out['D'][1]:+.2f} sd")
    vw = {k: [r[k] for r in wide.values()] for k in ("D", "G")}
    for k in ("D", "G"):
        m, s, n = summ(vw[k])
        print(f"   wide window (+-6 h, counted look) {k}: mean {m:+.2f}c sd {s:.2f}c n {n}; W-04JAN z = {(first[k]-m)/s:+.2f}")
    # the same without the W-28DEC event only (newest, recorded) and by half
    ks = sorted(ctr0, key=lambda e: meta[e]["close"])
    if len(ks) >= 4:
        h1, h2 = ks[: len(ks) // 2], ks[len(ks) // 2:]
        for nm, grp in (("earlier half", h1), ("later half", h2)):
            for k in ("D", "G"):
                m, s, n = summ([ctr0[e][k] for e in grp])
                print(f"   {nm} ({ks.index(grp[0])+1}..{ks.index(grp[-1])+1} of {len(ks)}) {k}: mean {m:+.2f}c sd {s:.2f}c n {n}")
    # last 4 and recorded-only
    rec = [e for e in ks if ctr0[e]["src"] == "rec"]
    print(f"   recorded-frame controls (30-min tops of book): {[e.split('-')[-1] for e in rec]}"
          + "".join(f"; {e.split('-')[-1]} D {ctr0[e]['D']:+.2f} G {ctr0[e]['G']:+.2f}" for e in rec))

    # change over the lead
    print("\n--- change over the lead: value at the latest-frame lead minus value at the first-frame lead ---")
    bothD = [e for e in ks if e in ctr1d]
    v = [ctr1d[e]["D"] - ctr0[e]["D"] for e in bothD]
    m, sd_, n = summ(v)
    print(f"controls D(lead {L1D:.1f} h) - D(lead {L0:.1f} h) [needs a D at both leads]: mean {m:+.2f}c sd {sd_:.2f}c n {n};  W-04JAN: {lastD['D']-first['D']:+.2f}c  z = {(lastD['D']-first['D']-m)/sd_:+.2f}")
    bothG = [e for e in ks if e in ctr1]
    v = [ctr1[e]["G"] - ctr0[e]["G"] for e in bothG]
    m, sd_, n = summ(v)
    print(f"controls G(lead {L1:.1f} h) - G(lead {L0:.1f} h): mean {m:+.2f}c sd {sd_:.2f}c n {n};  W-04JAN: {last['G']-first['G']:+.2f}c  z = {(last['G']-first['G']-m)/sd_:+.2f}")
    v = [ctr1[e]["mu"] - ctr0[e]["mu"] for e in bothG]
    m, sd_, n = summ(v)
    print(f"controls centre change over the same lead: mean {100*m:+.2f}c sd {100*sd_:.2f}c n {n};  W-04JAN: {100*(last['mu']-first['mu']):+.2f}c")

    # ---------------------------------------------------------------- sensitivity: is the first frame fragile?
    print("\n=== 3. Sensitivity of the first-frame centre (W-04JAN) ===")
    key0 = evts[TARGET][0]
    q = snap[key0][TARGET]
    pts = interior(q)
    print(f"interior rungs at {utc(key0[0])}: {len(pts)}; rungs quoted both sides {sum(1 for v in q.values() if v[0] is not None and v[1] is not None)} of {len(q)}")
    for lo, hi in ((0.04, 0.96), (0.10, 0.90), (0.02, 0.98)):
        pp = interior(q, lo, hi)
        if len(pp) >= 4:
            mu, sd = fit_normal(pp)
            print(f"  band ({lo:.2f},{hi:.2f}): n {len(pp)}  centre {mu:.4f}  sd {100*sd:.2f}c  -> D {100*(mu-first['dmu']):+.2f}c  G {100*(mu-first['dr']['model']):+.2f}c")
    # tight-spread rungs only
    tight = [(k, 0.5 * (a + b)) for k, (b, a) in q.items() if b is not None and a is not None and 0 < b <= a < 1 and a - b <= 0.03 and 0.04 < 0.5 * (a + b) < 0.96]
    tight.sort()
    if len(tight) >= 4:
        mu, sd = fit_normal(tight)
        print(f"  spread <= 3c rungs only: n {len(tight)} centre {mu:.4f} sd {100*sd:.2f}c -> G {100*(mu-first['dr']['model']):+.2f}c")
    # day ladder fit width
    print("  rung table at first frame (strike: yb/ya):")
    print("   " + "  ".join(f"{k:.2f}:{(v[0] if v[0] is not None else float('nan')):.2f}/{(v[1] if v[1] is not None else float('nan')):.2f}" for k, v in sorted(q.items()) if 0.02 <= (0.5 * ((v[0] or 0) + (v[1] or 0))) <= 0.98 and v[0] is not None and v[1] is not None))

    # ---------------------------------------------------------------- what W-11JAN needs
    print("\n=== 4. What W-11JAN needs ===")
    cl11 = close + 7 * 86400
    print(f"W-11JAN expected close {utc(cl11)}; W-04JAN opened {utc(float(first['ts']))} frame (listing frame lead {L0:.2f} h), so W-11JAN's analogue is a frame near "
          f"{utc(cl11 - L0 * SEC)} (Mon 01-04 about 16:00Z), after the 01-04 print posts (D-04 prints land 12:05-15:50Z in the ledger).")
    print("K2 as registered needs that frame's D_w11 (centre of W-11JAN minus the centre of the day ladder open then); the drift-model gap G_w11 needs the 01-04 print "
          "and the four newest weekly cycles (W-04JAN, 28DEC, 21DEC, 14DEC).")
    print(f"elapsed {time.time()-t0:.0f} s")


if __name__ == "__main__":
    main()
