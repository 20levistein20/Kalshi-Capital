"""LADDERFAIR-722 shared loader (read-only: data/ through engine.panel; writes nothing).

Perp price S(tau): the size-weighted mean of the PUBLIC perp prints (engine.panel.perp_prints, trade timestamps, sub-second)
in (tau-W, tau], W = 20 s, falling back to the last print inside 60 s; None when there is none. Underlying units = price / cs
(cs from the frames' perp rows). A signal read at frame time T_k uses prints at or before T_k only; the ladder quote of frame k is
fetched AFTER T_k (frame ts = the instant the tick started; ticks.jsonl `at`: perps 1.9 s, scan done 12 s on a fast tick since
12-29, perps LAST on the older ticks), so a quote is never older than the signal that is paired with it, and the signal
never contains a print the quote could have contained and the bot not seen. The alternative clock, S_ref, is the frames' own `ref`
stamped at its own `ref_ts` (frames before 12-29 carry a ref newer than ts: it enters only for taus after that ref_ts, i.e. one frame later).
"""
from __future__ import annotations

import bisect
import collections
import json
import math
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
START = 1798329600.0            # 2026-12-27 00:00Z; the print tape starts 12-27 09:13Z
SER = {"KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE", "KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP",
       "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE",
       "KXPLATINUMH": "KXPLATINUMPERP", "KXPALLADIUMH": "KXPALLADIUMPERP"}
SIX = ["KXWTI", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
UND = {"KXWTI": "WTI", "KXBRENTD": "BRENT", "KXGOLDD": "GOLD", "KXSILVERD": "SILVER", "KXCOPPERD": "COPPER",
       "KXNATGASD": "HH", "KXPLATINUMH": "PLAT", "KXPALLADIUMH": "PALL"}
WTI_OFFSET = 14400.0            # config fine.settle_offset_s KXWTI (ICE print 19:30Z; close 23:30Z)


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def hhmm(ts):
    return time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))


def fee_pc(px, qty):
    """taker fee per contract for `qty` contracts at price px (cents-rounded on the lot, engine.fees)."""
    qty = max(1, int(qty))
    return kalshi_fee(px, qty, 1.0) / qty


def pav_nonincreasing(ks, ps):
    """pool-adjacent-violators: the closest non-increasing sequence (YES above K can only fall with K)."""
    blocks = []                       # [sum, n]
    for p in ps:
        blocks.append([p, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            s, n = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += n
    out = []
    for s, n in blocks:
        out += [s / n] * n
    return out


class Perp:
    """Print tape of one perp: S(tau) and the frame-ref clock."""

    def __init__(self, prints):
        prints = sorted(prints, key=lambda p: p["ts"])
        self.ts = [p["ts"] for p in prints]
        self.px = [p["px"] for p in prints]
        self.n = [p["n"] for p in prints]
        cum, a, b = [0.0], [0.0], [0.0]
        for p in prints:
            cum.append(cum[-1] + p["n"])
            a.append(a[-1] + p["n"] * p["px"])
        self.cn, self.cpx = cum, a
        self.ref = []                 # (ref_ts, ref) from frames, filled by load

    def S(self, tau, w=20.0, fb=60.0):
        i1 = bisect.bisect_right(self.ts, tau)
        i0 = bisect.bisect_right(self.ts, tau - w)
        if i1 > i0:
            n = self.cn[i1] - self.cn[i0]
            if n > 0:
                return (self.cpx[i1] - self.cpx[i0]) / n
            return sum(self.px[i0:i1]) / (i1 - i0)
        if i1 > 0 and tau - self.ts[i1 - 1] <= fb:
            return self.px[i1 - 1]
        return None

    def S_ref(self, tau):
        ts = [r[0] for r in self.ref]
        i = bisect.bisect_right(ts, tau) - 1
        if i < 0 or tau - ts[i] > 400:
            return None
        return self.ref[i][1]


def load(series=None, end=None):
    """-> events {(series, event): {"close", "st", "frames": [(ts, fine, {K: (yb, ya, ybs, yas, id)})]}}, perps {ticker: Perp}, cs {ticker: cs}."""
    series = set(series or SER)
    ev = {}
    cs, refs = {}, collections.defaultdict(list)
    for f in panel.frames(DATA, start=START, end=end, fine=True):
        ts = f["ts"]
        for pid, p in (f.get("perps") or {}).items():
            t = p.get("ticker")
            if t and p.get("cs"):
                cs[t] = p["cs"]
                if p.get("ref") and p.get("ref_ts") and p.get("open"):
                    if not refs[t] or refs[t][-1][0] < p["ref_ts"]:
                        refs[t].append((p["ref_ts"], p["ref"]))
        rows = collections.defaultdict(dict)
        meta = {}
        for m in f["markets"]:
            if m["series"] in series and m["strike"]["type"] == "greater" and m["status"] == "active":
                k = (m["series"], m["event"])
                rows[k][m["strike"]["floor"]] = (m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"), m["id"])
                meta[k] = (m["close"], m.get("st"))
        for k, d in rows.items():
            e = ev.setdefault(k, {"close": meta[k][0], "st": meta[k][1], "frames": []})
            if meta[k][1]:
                e["st"] = meta[k][1]
            e["frames"].append((ts, bool(f.get("fine")), d))
    pr = collections.defaultdict(list)
    for p in panel.perp_prints(DATA):
        pr[p["t"]].append({"ts": p["ts"], "px": p["px"], "n": p["n"] or 0.0})
    perps = {}
    for t, v in pr.items():
        P = Perp(v)
        P.ref = refs.get(t, [])
        perps[t] = P
    for (s, _), e in ev.items():
        if s == "KXWTI":
            e["settle"] = e["close"] - WTI_OFFSET
        else:
            e["settle"] = e["st"] or e["close"]
    return ev, perps, cs


def curve(rows, max_spread=0.06):
    """usable two-sided rungs -> (ks, mids) with mids made non-increasing (PAV); rows {K: (yb, ya, ybs, yas, id)}."""
    ks, ps = [], []
    for K in sorted(rows):
        yb, ya = rows[K][0], rows[K][1]
        if yb is None or ya is None or ya <= 0 or yb < 0 or ya < yb or ya - yb > max_spread + 1e-9:
            continue
        ks.append(K)
        ps.append((yb + ya) / 2.0)
    if len(ks) < 3:
        return None
    return ks, pav_nonincreasing(ks, ps)


def interp(ks, ps, x):
    """P(YES above x) read off the curve by linear interpolation; None outside the quoted strikes."""
    if x < ks[0] or x > ks[-1]:
        return None
    i = bisect.bisect_left(ks, x)
    if ks[i] == x:
        return ps[i]
    k0, k1 = ks[i - 1], ks[i]
    w = (x - k0) / (k1 - k0)
    return ps[i - 1] + w * (ps[i] - ps[i - 1])


def centre(ks, ps):
    """the strike where the curve crosses 0.5 (linear), None if it does not cross inside the quoted strikes."""
    for i in range(1, len(ks)):
        if ps[i - 1] >= 0.5 > ps[i]:
            w = (0.5 - ps[i - 1]) / (ps[i] - ps[i - 1])
            return ks[i - 1] + w * (ks[i] - ks[i - 1])
    return None
