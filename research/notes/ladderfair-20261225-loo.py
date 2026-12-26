#!/usr/bin/env python3
"""LADDERFAIR: is the last-hour NO-favourite cell a RUNG mispricing (the rung disagrees with its own ladder) or a
LADDER-WIDE tail overpricing (the whole ladder is too wide at 1 h)? Read-only on data/. 2026-12-25.

Per event, at the frame nearest 1.0 h before close (|h-1| <= 0.5 h, one frame per MARKET; frames of one event can differ
by market, so the ladder is rebuilt from the markets whose chosen frame has the same timestamp as the rung's):
  - ladder points = two-sided markets (spread <= 0.06) with strike type 'greater', mid in (0.02, 0.98);
  - probit-linear fit  z = Phi^-1(mid) = a + b*K  (ordinary least squares on at least 3 points (LOO needs 3 others, i.e. 4), b < 0 for a greater-than ladder); centre c = -a/b, sd = -1/b.
  - LEAVE-ONE-OUT fair of a rung: fit without it, p_loo = Phi(a_-i + b_-i*K_i).
  - width z: (print - c)/sd, from the fit on all points of the event, print from panel.prints.
Nothing here uses the outcome before the fit (the print and the payout are joined afterwards).
Pre-declared reading: if the cell's LOO NO edge (1 - p_loo - NO ask - fee) is <= 0.5c the rung is NOT mispriced against
its own ladder and the idea is a LADDER-WIDTH claim, not a rung claim.
"""
import collections
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                         # noqa: E402
from engine.fees import kalshi_fee               # noqa: E402

DATA = ROOT / "data"
SQ2 = math.sqrt(2.0)


def Phi(x):
    return 0.5 * (1 + math.erf(x / SQ2))


def inv(p):
    lo, hi = -9.0, 9.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if Phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ols(pts):
    n = len(pts)
    xm = math.fsum(x for x, _ in pts) / n
    ym = math.fsum(y for _, y in pts) / n
    sxx = math.fsum((x - xm) ** 2 for x, _ in pts)
    if sxx < 1e-12:
        return None
    b = math.fsum((x - xm) * (y - ym) for x, y in pts) / sxx
    a = ym - b * xm
    return a, b


def fee_c(px):
    return kalshi_fee(px, 100, 1.0) / 100


def main():
    outcomes = panel.outcomes(DATA)
    binary = {k: (float(v[0]), float(v[1])) for k, v in outcomes.items()
              if isinstance(v, (list, tuple)) and len(v) >= 2 and v[0] in (0.0, 1.0) and v[1] is not None}
    prints = panel.prints(DATA)
    best, meta = {}, {}

    def eat(frame, src):
        if not frame.get("ok"):
            return
        ts = float(frame["ts"])
        for m in frame.get("markets") or []:
            mid = m.get("id")
            if mid not in binary:
                continue
            close = m.get("close")
            if close is None or ts >= close or ts >= binary[mid][1]:
                continue
            h = (close - ts) / 3600.0
            if not 0.5 <= h < 1.5:
                continue
            d = abs(h - 1.0)
            if mid in best and best[mid][0] <= d:
                continue
            best[mid] = (d, ts, m.get("yb"), m.get("ya"), m.get("na"), src)
            st = m.get("strike") or {}
            meta[mid] = {"event": m.get("event") or mid, "series": m.get("series") or "?", "close": close,
                         "type": st.get("type"), "K": st.get("floor")}

    for f in panel.history_frames(DATA):
        eat(f, "candles")
    for f in panel.frames(DATA):
        eat(f, "recorded")

    by_ev = collections.defaultdict(list)
    for mid, (d, ts, yb, ya, na, src) in best.items():
        by_ev[meta[mid]["event"]].append(mid)

    rows, zs = [], []
    n_ev_fit = 0
    for ev, mids in by_ev.items():
        # a ladder = markets of the event whose chosen frames sit at one timestamp (the modal one)
        cnt = collections.Counter(best[m][1] for m in mids)
        t0, _ = cnt.most_common(1)[0]
        grp = [m for m in mids if best[m][1] == t0]
        pts = {}
        for m in grp:
            _, ts, yb, ya, na, src = best[m]
            mt = meta[m]
            if mt["type"] != "greater" or mt["K"] is None or yb is None or ya is None:
                continue
            if not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9:
                continue
            mid_p = (yb + ya) / 2
            if 0.02 < mid_p < 0.98:
                pts[m] = (mt["K"], inv(mid_p))
        # width z needs the event's print
        pr = prints.get(ev)
        if len(pts) >= 3 and pr and pr.get("v") is not None:
            fit = ols(list(pts.values()))
            if fit and fit[1] < 0:
                a, b = fit
                c, sd = -a / b, -1.0 / b
                zs.append({"event": ev, "series": meta[grp[0]]["series"], "z": (pr["v"] - c) / sd, "src": best[grp[0]][5],
                           "day": time.strftime("%F", time.gmtime(meta[grp[0]]["close"])), "n": len(pts)})
                n_ev_fit += 1
        # rows: the cell members (NO ask 0.90-0.99, two-sided spread <= 0.06) and their LOO fair
        for m in grp:
            _, ts, yb, ya, na, src = best[m]
            mt = meta[m]
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9:
                continue
            nask = na if na is not None else 1.0 - yb
            if not 0.90 <= nask <= 0.99:
                continue
            pay_no = 1.0 - binary[m][0]
            p_loo = None
            if mt["type"] == "greater" and mt["K"] is not None:
                others = [v for k, v in pts.items() if k != m]
                if len(others) >= 3:
                    fit = ols(others)
                    if fit and fit[1] < 0:
                        p_loo = Phi(fit[0] + fit[1] * mt["K"])
            rows.append({"id": m, "event": ev, "series": mt["series"], "src": src, "ask": nask, "pay": pay_no,
                         "fee": fee_c(nask), "p_loo": p_loo, "yb": yb,
                         "day": time.strftime("%F", time.gmtime(mt["close"]))})

    print(f"events with a >=3-point ladder and a print: {n_ev_fit}; cell rows {len(rows)}; with a LOO fair {sum(1 for r in rows if r['p_loo'] is not None)}")

    print("\n=== LOO check of the cell (rows that have a LOO fair) ===")
    L = [r for r in rows if r["p_loo"] is not None]
    if L:
        mean_yb = math.fsum(r["yb"] for r in L) / len(L)
        mean_ploo = math.fsum(r["p_loo"] for r in L) / len(L)
        frac_yes = math.fsum(1 - r["pay"] for r in L) / len(L)
        loo_edge = math.fsum(((1 - r["p_loo"]) - r["ask"] - r["fee"]) * 100 for r in L) / len(L)
        real_edge = math.fsum((r["pay"] - r["ask"] - r["fee"]) * 100 for r in L) / len(L)
        print(f"  rows {len(L)} events {len({r['event'] for r in L})}: mean YES bid {mean_yb*100:.2f}c; mean LOO P(YES) {mean_ploo*100:.2f}c; "
              f"realised YES rate {frac_yes*100:.2f}% ({int(frac_yes*len(L)+0.5)} of {len(L)})")
        print(f"  NO edge at the ask, net of fee: by the ladder's LOO fair {loo_edge:+.2f}c; realised {real_edge:+.2f}c")
        # LOO fair vs the bid in sub-buckets
        for lo, hi in ((0.90, 0.95), (0.95, 0.98), (0.98, 0.995)):
            S = [r for r in L if lo <= r["ask"] < hi]
            if S:
                print(f"  NO ask [{lo:.2f},{hi:.3f}): n {len(S)} mean YES bid {math.fsum(r['yb'] for r in S)/len(S)*100:5.2f}c "
                      f"mean LOO P(YES) {math.fsum(r['p_loo'] for r in S)/len(S)*100:5.2f}c realised YES {math.fsum(1-r['pay'] for r in S)/len(S)*100:5.2f}% "
                      f"LOO NO edge {math.fsum(((1-r['p_loo'])-r['ask']-r['fee'])*100 for r in S)/len(S):+.2f}c "
                      f"realised {math.fsum((r['pay']-r['ask']-r['fee'])*100 for r in S)/len(S):+.2f}c")
        # does a rung-level LOO gate (LOO edge >= 1c) select the winners?
        for thr in (0.0, 0.01, 0.02):
            S = [r for r in L if (1 - r["p_loo"]) - r["ask"] - r["fee"] >= thr]
            if S:
                print(f"  rows with LOO edge >= {thr*100:.0f}c: n {len(S)} events {len({r['event'] for r in S})} realised net {math.fsum((r['pay']-r['ask']-r['fee'])*100 for r in S)/len(S):+.2f}c losers {sum(1 for r in S if r['pay']==0.0)}")

    print("\n=== LADDER WIDTH at ~1 h: z = (print - ladder centre)/ladder sd, one z per event (greater-than ladders, >= 3 points) ===")
    print("    if the ladder were calibrated std(z) = 1; below 1 the ladder is too WIDE (tails overpriced)")
    def zline(label, Z):
        if len(Z) < 2:
            return
        m = math.fsum(z["z"] for z in Z) / len(Z)
        v = math.fsum((z["z"] - m) ** 2 for z in Z) / (len(Z) - 1)
        rms = math.sqrt(math.fsum(z["z"] ** 2 for z in Z) / len(Z))
        # chi-square style 90% band for rms with n events (rms^2 * n ~ chi2_n): normal approx
        se = rms / math.sqrt(2 * len(Z))
        days = len({z["day"] for z in Z})
        print(f"  {label:28s} events {len(Z):4d} days {days:3d} mean z {m:+5.2f} std z {math.sqrt(v):4.2f} rms z {rms:4.2f} (se of rms ~{se:.2f})")
    zline("ALL", zs)
    for s in ("candles", "recorded"):
        zline(f"source {s}", [z for z in zs if z["src"] == s])
    by = collections.defaultdict(list)
    for z in zs:
        by[z["series"]].append(z)
    for s in sorted(by):
        if len(by[s]) >= 10:
            zline(f"series {s}", by[s])
    mon = collections.defaultdict(list)
    for z in zs:
        mon[z["day"][:7]].append(z)
    for k in sorted(mon):
        zline(f"month {k}", mon[k])


if __name__ == "__main__":
    main()
