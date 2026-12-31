"""P7 perp-jump study: INDEPENDENT hand re-computation of two variant-A entries of the taker test (does not import p7_pjump_lib's scoring,
model, vol, fee or outcome code; it reads the raw readers directly).  Compares with the lib's score_entry.  Run: python3 -I research/notes/code/p7_pjump_handcheck.py
Entry 1 (recorded frames): Brent perp jump -1.55% ending 2026-12-28 16:00Z, ladder KXBRENTD-26DEC2817, quote at 17:00Z, perp candle ending 16:00Z.
Entry 2 (history frames):  silver perp jump +1.97% ending 2026-09-16 03:00Z, ladder KXSILVERD-26SEP1617, quote at 04:00Z, perp candle ending 03:00Z.
"""
import datetime as dt
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from engine import panel  # noqa: E402

DATA = str(Path(__file__).resolve().parents[3] / "data")


def U(*a):
    return dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def fee(px):                                  # 100 lots, taker 7%, multiplier 1, rounded up to the cent
    return math.ceil(0.07 * 100 * px * (1 - px) * 100 - 1e-9) / 100 / 100


def check(label, perp, cs, ev, H, st_ts, src):
    print(f"=== {label}")
    cand = {r[0]: r for r in panel.perp_candles(DATA)[perp]}
    c = cand[H - 3600][4]
    lvl = c / cs
    rets = []
    for k in range(24):
        T = H - 3600 - k * 3600
        if T in cand and (T - 3600) in cand:
            rets.append(math.log(cand[T][4] / cand[T - 3600][4]))
    vol = math.sqrt(sum(r * r for r in rets) / len(rets))
    # open hours: this ladder's day has no perp closure inside the window: calendar hours
    ho = (st_ts - H) / 3600.0
    s = vol * math.sqrt(ho)
    print(f"perp candle ended {dt.datetime.fromtimestamp(H-3600, dt.timezone.utc):%m-%d %H:%MZ} close {c} / cs {cs} = level {lvl:.4f}; {len(rets)} returns, hourly vol {vol*1e4:.1f} bp, hours to settle {ho:.2f}, s {s:.5f}")
    res = panel.outcomes(DATA)
    if src == "recorded":
        best = None
        for fr in panel.frames(DATA, start=H - 1800, end=H + 120):
            best = fr
        rows = {m["id"]: m for m in best["markets"] if m.get("event") == ev}
        print(f"frame ts {dt.datetime.fromtimestamp(best['ts'], dt.timezone.utc):%m-%d %H:%M:%SZ}")
    else:
        rows = {}
        for fr in panel.history_frames(DATA, start=H, end=H):
            rows = {m["id"]: m for m in fr["markets"] if m.get("event") == ev}
    nets = []
    for rid, m in sorted(rows.items(), key=lambda kv: kv[1]["strike"]["floor"]):
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya - yb > 0.10 + 1e-9:
            continue
        K = m["strike"]["floor"]
        p = ncdf((math.log(lvl) - math.log(K) - 0.5 * s * s) / s)
        na = round(1 - yb, 6)
        r = res.get(rid)
        side = None
        if 0.03 <= ya <= 0.97 and p - ya > 0.03:
            side, ask, win = "YES", ya, r[0]
        elif 0.03 <= na <= 0.97 and (1 - p) - na > 0.03:
            side, ask, win = "NO", na, 1 - r[0]
        if side:
            net = (win - ask - fee(ask)) * 100
            nets.append(net)
            print(f"  K {K:<8} yb {yb:.2f} ya {ya:.2f} p {p:.3f} -> buy {side} @ {ask:.2f} fee {fee(ask)*100:.2f}c result YES={r[0]} net {net:+.2f}c")
    print(f"  rungs taken {len(nets)}; mean net {sum(nets)/len(nets) if nets else float('nan'):+.2f}c")


check("Brent 12-28", "KXBRENTFUTURE", 0.01, "K:KXBRENTD-26DEC2817", U(2026, 12, 28, 17), U(2026, 12, 28, 22), "recorded")
check("silver 09-16", "KXSILVERPERP", 0.1, "K:KXSILVERD-26SEP1617", U(2026, 9, 16, 4), U(2026, 9, 16, 21), "history")
