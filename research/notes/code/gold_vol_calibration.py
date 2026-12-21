#!/usr/bin/env python3
"""Gold vol calibration for the P6 gold ladder (KXGOLDD / KXGOLDW).  Measurement only; reads data/, writes nothing
unless --out-dir is given.

Run from anywhere:   python3 research/notes/code/gold_vol_calibration.py [--out-dir DIR] [--label end|open]

Sections printed (markdown):  S1 realised vol tables, S2 weekend gap, S3 calibration backtest, S4 ladder implied vol.

Conventions (all stated in the note):
  * candle row = [ts, open, high, low, close, volume].  The data say ts is the candle END time (the candle
    covers [ts-1h, ts)); see S1 'convention evidence'.  --label open re-runs everything with ts = candle START.
  * returns are close-to-close log returns of consecutive hourly candles (pairs with a missing candle are skipped).
  * the weekend closure is Fri 22:00 to Sun 23:00 UTC; an hourly return belongs to the closure if the hour it
    covers lies inside it.  'Trading hours' are all other hours.
  * annualised vol = sqrt(mean(r^2) * 8760): zero-mean, per trading-time year of 365 d (the bot's YEAR_S units),
    so sd of a horizon of h trading hours = vol * sqrt(h / 8760).
  * fair = the bot's prob_above(): P(S_T > K) = N((ln(S/K) - sd^2/2) / sd).
"""
import argparse
import glob
import gzip
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import chi2, kruskal, norm

ROOT = Path(__file__).resolve().parents[3]
HRS_YR = 8760.0
METALS = [("KXGOLDPERP", "Gold"), ("KXSILVERPERP", "Silver"), ("KXPLATINUMPERP", "Platinum"),
          ("KXPALLADIUMPERP", "Palladium")]
DAYN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
RNG = np.random.default_rng(20261220)
OUT = {}


def emit(sec, text=""):
    OUT.setdefault(sec, []).append(text)


def table(sec, header, rows, fmt=None):
    emit(sec, "| " + " | ".join(header) + " |")
    emit(sec, "|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        emit(sec, "| " + " | ".join(str(x) for x in r) + " |")
    emit(sec, "")


def f(x, n=3):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    return ("%." + str(n) + "f") % x


def pc(x, n=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%." + str(n) + "f%%") % (100 * x)


def utc(h):
    """hour index -> 'Mon 12-07 00:00'"""
    t = int(h) * 3600
    wd = (t // 86400 + 3) % 7
    d = np.datetime64(t, "s").astype("datetime64[m]").astype(str).replace("T", " ")
    return "%s %s" % (DAYN[wd], d[5:])


def closed_start(h):
    """True if the hour [h, h+1) (h = hour index since epoch) is inside the weekend closure Fri 22:00 - Sun 23:00."""
    t = int(h) * 3600
    wd = (t // 86400 + 3) % 7
    hr = (t // 3600) % 24
    return (wd == 4 and hr >= 22) or wd == 5 or (wd == 6 and hr < 23)


# ----------------------------------------------------------------------------------------------- data
class Series:
    """Hourly candles of one perp on an hour-index grid. Index e = hour index of the candle END time
    (price 'at time e' = close of the candle ending at e; the covered hour starts at e-1)."""

    def __init__(self, rows, label):
        off = 0 if label == "end" else 1          # label 'open': ts is the START, so end = ts + 1h
        self.e0 = int(rows[0][0] // 3600) + off
        n = int(rows[-1][0] // 3600) + off - self.e0 + 1
        self.o = np.full(n, np.nan)
        self.h = np.full(n, np.nan)
        self.l = np.full(n, np.nan)
        self.c = np.full(n, np.nan)
        self.v = np.full(n, np.nan)
        for ts, o, h, l, c, v in rows:
            i = int(ts // 3600) + off - self.e0
            self.o[i], self.h[i], self.l[i], self.c[i], self.v[i] = o, h, l, c, v
        self.n = n
        self.idx = np.arange(n) + self.e0                # absolute hour index of each slot
        self.present = ~np.isnan(self.c)
        r = np.full(n, np.nan)
        ok = self.present[1:] & self.present[:-1]
        r[1:][ok] = np.log(self.c[1:][ok] / self.c[:-1][ok])
        self.r = r                                        # return of the hour [e-1, e)
        self.closed = np.array([closed_start(e - 1) for e in self.idx])
        self.tradret = ~np.isnan(r) & ~self.closed        # usable trading-hour returns
        r2 = np.where(self.tradret, r * r, 0.0)
        self.cs_r2 = np.concatenate([[0.0], np.cumsum(r2)])          # prefix sums, slot i -> sum over slots < i
        self.cs_n = np.concatenate([[0.0], np.cumsum(self.tradret.astype(float))])
        rc2 = np.where(~np.isnan(r) & self.closed, r * r, 0.0)
        self.cs_c2 = np.concatenate([[0.0], np.cumsum(rc2)])
        self.cs_cn = np.concatenate([[0.0], np.cumsum((~np.isnan(r) & self.closed).astype(float))])
        self.cs_trad = np.concatenate([[0.0], np.cumsum((~self.closed).astype(float))])   # trading hours (clock)
        self.cs_miss = np.concatenate([[0.0], np.cumsum((~self.present).astype(float))])
        self.agg = {}

    def _agg(self, k):
        """prefix sums of squared k-hour log returns ending at each slot, valid only if all k hours are usable trading returns."""
        if k in self.agg:
            return self.agg[k]
        n = self.n
        rk = np.full(n, np.nan)
        cnt = np.concatenate([[0.0], np.cumsum(self.tradret.astype(float))])
        for i in range(k, n):
            if cnt[i + 1] - cnt[i + 1 - k] == k:
                rk[i] = math.log(self.c[i] / self.c[i - k])
        ok = ~np.isnan(rk)
        a = np.concatenate([[0.0], np.cumsum(np.where(ok, rk * rk, 0.0))])
        b = np.concatenate([[0.0], np.cumsum(ok.astype(float))])
        self.agg[k] = (a, b)
        return self.agg[k]

    def trail_volk(self, i, days, k):
        """annualised vol from overlapping k-hour trading-hour returns ending in slots (i-24*days, i]. (vol, n)"""
        a, b = self._agg(k)
        lo = max(0, i - 24 * days) + 1
        n = b[i + 1] - b[lo]
        if n <= 0:
            return float("nan"), 0
        return math.sqrt((a[i + 1] - a[lo]) / n / k * HRS_YR), int(n)

    def slot(self, e):
        return int(e - self.e0)

    def trail_vol(self, i, days):
        """annualised trading-hour vol from returns in slots (i-24*days, i]; uses what exists (burn-in). (vol, n)."""
        lo = max(0, i - 24 * days) + 1               # slots lo..i
        n = self.cs_n[i + 1] - self.cs_n[lo]
        if n <= 0:
            return float("nan"), 0
        return math.sqrt((self.cs_r2[i + 1] - self.cs_r2[lo]) / n * HRS_YR), int(n)

    def closure_var_hr(self, i):
        """mean squared hourly return over all closure hours up to slot i (per hour)."""
        n = self.cs_cn[i + 1]
        return (self.cs_c2[i + 1] / n) if n > 0 else float("nan")


def load(label):
    cd = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
    return {tk: Series(cd[tk], label) for tk, _ in METALS}


def annvol(r2sum, n):
    return math.sqrt(r2sum / n * HRS_YR) if n > 0 else float("nan")


# ----------------------------------------------------------------------------------------------- S1
def section1(S, label):
    sec = "S1"
    g = S["KXGOLDPERP"]
    emit(sec, "#### 1.0 Candle-timestamp convention (evidence)")
    emit(sec, "")
    emit(sec, "Gold, all trading hours (closure hours excluded), by the UTC hour the "
              "candle COVERS if `ts` is the END time (that is the assumption used below). mean range = mean ln(high/low).")
    emit(sec, "")
    rows = []
    for hr in range(24):
        idx = [i for i in range(1, g.n) if g.tradret[i] and ((g.idx[i] - 1) % 24) == hr]
        if not idx:
            continue
        rows.append([hr, len(idx), "%.0f" % np.nanmean(g.v[idx]), "%.1f" % (1e4 * np.nanmean(np.log(g.h[idx] / g.l[idx])))])
    # label-hours: covered hour h
    table(sec, ["covered hour (start, UTC)", "n", "mean volume (contracts)", "mean hi-lo range (bps)"], rows)
    # platinum/palladium stop and restart
    for tk, nm in METALS[2:]:
        s = S[tk]
        gaps = []
        for i in range(1, s.n):
            if s.present[i] and not s.present[i - 1]:
                j = i - 1
                while j >= 0 and not s.present[j]:
                    j -= 1
                if i - j > 4:
                    gaps.append("last %s -> first %s" % (utc(s.idx[j]), utc(s.idx[i])))
        emit(sec, "- %s candle gaps > 4 h (ts as given, `ts` end-labelled=%s): %s" % (nm, label == "end", "; ".join(gaps[:2]) + " ..."))
    emit(sec, "")

    # ---- 1A: by regime x metal
    emit(sec, "#### 1A. Realised vol by regime (annualised, sqrt(mean r^2 x 8760); n = hourly returns)")
    emit(sec, "")
    regimes = ["All hours (all returns)", "Trading hours (excl. closure)", "Mon-Thu (all 24 h)", "Fri before 22:00 UTC",
               "Weekend closure Fri 22:00-Sun 23:00", "Sun 23:00-24:00 (reopen hour)"]

    def cls(s, i):
        h0 = s.idx[i] - 1
        t = int(h0) * 3600
        wd = (t // 86400 + 3) % 7
        hr = (t // 3600) % 24
        out = ["all"]
        if not s.closed[i]:
            out.append("trad")
        if wd <= 3:
            out.append("mt")
        if wd == 4 and hr < 22:
            out.append("fri")
        if s.closed[i]:
            out.append("wk")
        if wd == 6 and hr == 23:
            out.append("reopen")
        return out

    keys = ["all", "trad", "mt", "fri", "wk", "reopen"]
    acc = {tk: {k: [0.0, 0] for k in keys} for tk, _ in METALS}
    for tk, _ in METALS:
        s = S[tk]
        for i in range(1, s.n):
            if np.isnan(s.r[i]):
                continue
            for k in cls(s, i):
                acc[tk][k][0] += s.r[i] ** 2
                acc[tk][k][1] += 1
    rows = []
    for k, nm in zip(keys, regimes):
        row = [nm]
        for tk, _ in METALS:
            a, n = acc[tk][k]
            row.append("%s (n=%d)" % (f(annvol(a, n), 3), n) if n else "no candles")
        rows.append(row)
    table(sec, ["Regime"] + [m for _, m in METALS], rows)
    emit(sec, "Platinum and palladium have no candles during the closure (they stop at the Friday 22:00 close and restart at the "
              "Sun 23:00 reopen), so their closure variance is only the reopen gap measured in S2.")
    emit(sec, "")
    # ratio gold weekend / weekday
    return acc


def section1b(S):
    sec = "S1"
    # ---- by hour of day (trading hours only; covered start hour)
    emit(sec, "#### 1B. Realised vol by UTC hour of day (trading hours only; the hour the return COVERS, start hour). Annualised.")
    emit(sec, "")
    rows = []
    byh = {}
    for tk, _ in METALS:
        s = S[tk]
        a = [[0.0, 0] for _ in range(24)]
        for i in range(1, s.n):
            if s.tradret[i]:
                hr = (s.idx[i] - 1) % 24
                a[hr][0] += s.r[i] ** 2
                a[hr][1] += 1
        byh[tk] = a
    for hr in range(24):
        row = ["%02d:00-%02d:00" % (hr, (hr + 1) % 24)]
        for tk, _ in METALS:
            a, n = byh[tk][hr]
            row.append("%s (%d)" % (f(annvol(a, n), 2), n) if n else "n/a")
        rows.append(row)
    table(sec, ["covered hour UTC"] + ["%s vol (n)" % m for _, m in METALS], rows)
    # seasonality tests (gold + silver): within-day permutation of hour labels
    emit(sec, "Seasonality tests (trading-hour returns, test statistic = ratio of mean r^2 in a block of hours to the mean r^2 "
              "of all other trading hours; p = share of 2000 within-day label shuffles with a ratio at least as large; "
              "Kruskal-Wallis on |r| by hour of day for reference):")
    emit(sec, "")
    rows = []
    for tk, nm in METALS:
        s = S[tk]
        idx = np.array([i for i in range(1, s.n) if s.tradret[i]])
        hrs = (s.idx[idx] - 1) % 24
        day = (s.idx[idx] - 1) // 24
        r2 = s.r[idx] ** 2
        out = [nm]
        for name, blk in (("US session 13:00-17:00 covered", {13, 14, 15, 16}), ("Asia/London open 00:00-04:00", {0, 1, 2, 3}),
                          ("CME break + reopen 21:00-24:00", {21, 22, 23})):
            m = np.isin(hrs, list(blk))
            ratio = r2[m].mean() / r2[~m].mean()
            cnt = 0
            B = 2000
            # within-day shuffles of the hour labels
            order = {d: np.where(day == d)[0] for d in np.unique(day)}
            for _ in range(B):
                hs = hrs.copy()
                for d, ii in order.items():
                    hs[ii] = hrs[RNG.permutation(ii)]
                mm = np.isin(hs, list(blk))
                if r2[mm].mean() / r2[~mm].mean() >= ratio:
                    cnt += 1
            out.append("%.2fx (p=%.3f)" % (ratio, (cnt + 1) / (B + 1)))
        groups = [np.abs(s.r[idx][hrs == h]) for h in range(24) if (hrs == h).sum() > 3]
        H, p = kruskal(*groups)
        out.append("H=%.1f p=%.3f" % (H, p))
        rows.append(out)
    table(sec, ["metal", "US 13-17 vs rest", "00-04 vs rest", "21-24 vs rest", "Kruskal-Wallis |r| by hour"], rows)
    emit(sec, "Share of the trading-hour variance by UTC block of the covered hour (all trading hours; a uniform clock would give the share of hours):")
    emit(sec, "")
    blocks = [(0, 4), (4, 13), (13, 17), (17, 22), (22, 24)]
    rows = []
    for tk, nm in METALS:
        tot = sum(byh[tk][h][0] for h in range(24))
        nn = sum(byh[tk][h][1] for h in range(24))
        row = [nm]
        for lo, hi in blocks:
            sv = sum(byh[tk][h][0] for h in range(lo, hi))
            sn = sum(byh[tk][h][1] for h in range(lo, hi))
            row.append("%.0f%% of var vs %.0f%% of hours" % (100 * sv / tot, 100 * sn / nn))
        rows.append(row)
    table(sec, ["metal"] + ["%02d-%02d UTC" % b for b in blocks], rows)
    return byh


def section1c(S):
    sec = "S1"
    emit(sec, "#### 1C. Realised vol by week (annualised; weeks start Monday 00:00 UTC; trading hours only; n = returns)")
    emit(sec, "")
    mon0 = 4 * 24                       # hour index of first Monday after the epoch
    weeks = {}
    for tk, _ in METALS:
        s = S[tk]
        for i in range(1, s.n):
            if s.tradret[i]:
                h0 = s.idx[i] - 1
                w = (h0 - mon0) // 168
                weeks.setdefault(w, {}).setdefault(tk, [0.0, 0])
                weeks[w][tk][0] += s.r[i] ** 2
                weeks[w][tk][1] += 1
    rows = []
    for w in sorted(weeks):
        lab = np.datetime64(int(mon0 + w * 168) * 3600, "s").astype("datetime64[D]").astype(str)
        row = ["Mon " + lab[5:]]
        for tk, _ in METALS:
            a = weeks[w].get(tk)
            row.append("%s (%d)" % (f(annvol(a[0], a[1]), 3), a[1]) if a else "n/a")
        rows.append(row)
    table(sec, ["week of"] + ["%s (n)" % m for _, m in METALS], rows)
    emit(sec, "First week (Mon Nov 16) holds only the Fri Nov 20 data (Nov 20 00:00-22:00); last week (Mon Dec 14) ends Fri Dec 18 22:00.")
    emit(sec, "")
    # gold closure vol per weekend
    emit(sec, "Gold and silver closure-hour vol per weekend (annualised on the closure hours alone; n hourly returns):")
    emit(sec, "")
    rows = []
    wk = {}
    for tk in ("KXGOLDPERP", "KXSILVERPERP"):
        s = S[tk]
        for i in range(1, s.n):
            if s.closed[i] and not np.isnan(s.r[i]):
                h0 = s.idx[i] - 1
                w = (h0 - (mon0 + 4 * 24 + 22)) // 168     # weekend index counted from Fri 22:00
                wk.setdefault(w, {}).setdefault(tk, [0.0, 0])
                wk[w][tk][0] += s.r[i] ** 2
                wk[w][tk][1] += 1
    for w in sorted(wk):
        lab = np.datetime64(int(mon0 + 4 * 24 + 22 + w * 168) * 3600, "s").astype("datetime64[D]").astype(str)
        row = ["Fri " + lab[5:]]
        for tk in ("KXGOLDPERP", "KXSILVERPERP"):
            a = wk[w].get(tk)
            row.append("%s (%d)" % (f(annvol(a[0], a[1]), 3), a[1]) if a else "n/a")
        rows.append(row)
    table(sec, ["weekend starting", "Gold closure vol (n)", "Silver closure vol (n)"], rows)


# ----------------------------------------------------------------------------------------------- S2
def weekends(s):
    """list of dicts for each weekend whose Friday-22:00 price and Sun-23:00 reopen exist in the candles."""
    out = []
    for e in s.idx:
        t = int(e) * 3600
        wd = (t // 86400 + 3) % 7
        hr = (t // 3600) % 24
        if wd == 4 and hr == 22:                 # price at closure start (close of candle ending Fri 22:00)
            i0 = s.slot(e)
            i_reopen = i0 + 49                    # price at Sun 23:00 (49 h later)
            if i_reopen + 1 >= s.n:
                continue
            if not s.present[i0]:
                continue
            # first candle after the reopen: ends Sun 24:00 (= Mon 00:00); its open = price at reopen
            j = i_reopen + 1
            op = s.o[j] if s.present[j] else float("nan")
            cl_reopen = s.c[i_reopen] if s.present[i_reopen] else float("nan")
            # hourly closure returns
            rr = [s.r[k] for k in range(i0 + 1, i_reopen + 1) if not np.isnan(s.r[k])]
            out.append(dict(e=int(e), i0=i0, fri_close=s.c[i0], reopen_open=op, reopen_close=cl_reopen,
                            g_open=math.log(op / s.c[i0]) if not math.isnan(op) else float("nan"),
                            g_cc=math.log(cl_reopen / s.c[i0]) if not math.isnan(cl_reopen) else float("nan"),
                            sumr=float(sum(rr)), sumr2=float(sum(x * x for x in rr)), nr=len(rr)))
    return out


def section2(S, acc, label):
    sec = "S2"
    emit(sec, "#### 2A. The reopen gap, every weekend in the candles")
    emit(sec, "")
    emit(sec, "Gap A = ln( open of the first candle after the reopen / close of the Friday 22:00 candle ): the log return from the "
              "last price before the closure to the price at the Sun 23:00 UTC reopen. Gap B = ln(close at Sun 23:00 / close at Fri 22:00) "
              "(candles through the closure exist for gold and silver only). sum r^2 = sum of the 49 hourly closure returns squared.")
    emit(sec, "")
    wk = {tk: weekends(S[tk]) for tk, _ in METALS}
    # gold detail
    for tk in ("KXGOLDPERP", "KXSILVERPERP"):
        nm = dict(METALS)[tk]
        rows = []
        for w in wk[tk]:
            rows.append([utc(w["e"]) + " -> " + utc(w["e"] + 49), "%.4f" % w["fri_close"], "%.4f" % w["reopen_open"],
                         "%+.3f%%" % (100 * w["g_open"]), "%+.3f%%" % (100 * w["g_cc"]),
                         "%.2f%%" % (100 * math.sqrt(w["sumr2"])), "%+.3f%%" % (100 * w["sumr"])])
        emit(sec, "**%s**" % nm)
        emit(sec, "")
        table(sec, ["weekend (closure start -> reopen)", "Fri 22:00 close", "reopen open", "Gap A", "Gap B (close-close)",
                    "sqrt(sum r^2) of 49 h", "sum r of 49 h"], rows)
    # platinum / palladium
    for tk in ("KXPLATINUMPERP", "KXPALLADIUMPERP"):
        nm = dict(METALS)[tk]
        rows = []
        for e in S[tk].idx:
            t = int(e) * 3600
            wd = (t // 86400 + 3) % 7
            hr = (t // 3600) % 24
            s = S[tk]
            if wd == 4 and hr == 22 and s.present[s.slot(e)]:
                j = s.slot(e) + 49 + 1
                if j < s.n and s.present[j]:
                    rows.append([utc(e) + " -> " + utc(e + 49), "%.4f" % s.c[s.slot(e)], "%.4f" % s.o[j],
                                 "%+.3f%%" % (100 * math.log(s.o[j] / s.c[s.slot(e)]))])
        emit(sec, "**%s** (no candles in the closure; open of the Mon 00:00-labelled candle = first price after the Sun 23:00 reopen)" % nm)
        emit(sec, "")
        table(sec, ["weekend", "Fri 22:00 close", "reopen open", "Gap A"], rows)
    # literal reading with ts = START: ln(open[ts Sun 23:00] / close[ts Fri 21:00]); equals the end-label numbers shifted by an hour
    cd = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]["KXGOLDPERP"]
    byts = {int(r[0]): r for r in cd}
    rows = []
    for w in wk["KXGOLDPERP"]:
        e = w["e"]                      # hour idx of Fri 22:00 end-label
        ts_fri21 = (e - 1) * 3600        # candle ts Fri 21:00
        ts_sun23 = (e + 49) * 3600       # candle ts Sun 23:00
        if ts_fri21 in byts and ts_sun23 in byts:
            rows.append([utc(e - 1) + " close -> " + utc(e + 49) + " open", "%+.3f%%" % (100 * math.log(byts[ts_sun23][1] / byts[ts_fri21][4]))])
    emit(sec, "**Gold, literal reading (if `ts` were the candle START): ln(open of the Sun 23:00 ts candle / close of the Fri 21:00 ts candle)**")
    emit(sec, "")
    table(sec, ["pair", "gap"], rows)

    # 5th weekend from the ledger bars
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
    emit(sec, "#### 2B. Weekend 5 (Fri Dec 18 22:00 -> Sun Dec 20 23:00): candles end at Dec 19 23:00, so the reopen comes from the 30-min ledger bars")
    emit(sec, "")
    rows = []
    gap5 = {}
    for tk, nm in METALS:
        b = bars.get(tk) or []
        s = S[tk]
        # Friday Dec 18 22:00 close
        e_fri = None
        for e in s.idx[::-1]:
            t = int(e) * 3600
            wd = (t // 86400 + 3) % 7
            hr = (t // 3600) % 24
            if wd == 4 and hr == 22:
                e_fri = int(e)
                break
        cfri = s.c[s.slot(e_fri)]
        sl = {int(r[0]): r for r in b}
        # slots: Sun 22:30 and Sun 23:00 (the 23:00 slot holds the last tick before 23:30)
        sun = [t for t in sorted(sl) if t >= (e_fri + 49 - 1) * 3600 - 3600 and t <= (e_fri + 49) * 3600 + 3600]
        pre = sl.get((e_fri + 48) * 3600 + 1800)      # slot 22:30
        post = sl.get((e_fri + 49) * 3600)            # slot 23:00
        if pre and post:
            gap5[tk] = math.log(post[1] / cfri)
            rows.append([nm, "%.4f" % cfri, "%.4f" % pre[1], "%.4f" % post[1], "%+.3f%%" % (100 * math.log(post[1] / cfri)),
                         "%+.3f%%" % (100 * math.log(post[1] / pre[1])), "%+.3f%%" % (100 * math.log(post[2] / pre[2])) if pre[2] and post[2] else "n/a",
                         "%d/%d" % (post[4] if len(post) > 4 else -1, pre[4] if len(pre) > 4 else -1)])
    table(sec, ["metal", "Fri Dec 18 22:00 candle close", "bar mid Sun 22:30 slot", "bar mid Sun 23:00 slot (<=30 min after reopen)",
                "Gap vs Fri close", "mid jump 22:30->23:00 slot", "ref jump 22:30->23:00 slot", "open flag post/pre"], rows)
    # ref flatness during the closure, from bars (all closure bars)
    emit(sec, "#### 2C. Does the perp `ref` (index) stay flat during the closure? 30-min ledger bars, Sat Dec 19 23:30 -> Sun Dec 20 22:30 slot")
    emit(sec, "")
    rows = []
    for tk, nm in METALS:
        b = bars.get(tk) or []
        e_fri = None
        for e in S[tk].idx[::-1]:
            t = int(e) * 3600
            if ((t // 86400 + 3) % 7) == 4 and (t // 3600) % 24 == 22:
                e_fri = int(e)
                break
        t_lo, t_hi = (e_fri + 24) * 3600, (e_fri + 48) * 3600 + 1800
        sel = [r for r in b if t_lo <= r[0] <= t_hi]
        if len(sel) < 5:
            rows.append([nm, "n/a (%d bars)" % len(sel), "", "", "", ""])
            continue
        ref = np.array([r[2] for r in sel], float)
        mid = np.array([r[1] for r in sel], float)
        dref = np.diff(np.log(ref))
        dmid = np.diff(np.log(mid))
        rows.append([nm, len(sel), "%d of %d" % (int((dref == 0).sum()), len(dref)),
                     "%.2f%%" % (100 * np.sqrt((dref ** 2).mean() * 17520)), "%.2f%%" % (100 * np.sqrt((dmid ** 2).mean() * 17520)),
                     "%+.3f%% / %+.3f%%" % (100 * math.log(ref[-1] / ref[0]), 100 * math.log(mid[-1] / mid[0]))])
    table(sec, ["metal", "bars", "30-min ref changes exactly 0", "ref vol (ann., 30-min)", "mid vol (ann., 30-min)",
                "ref / mid net move over the window"], rows)
    return wk, gap5


def weekend_stats(S, wk, gap5):
    """variance add-on statistics for gold: RMS gap, equivalent weekday trading hours, chi2 CI (dof = n)."""
    sec = "S2"
    emit(sec, "#### 2D. What variance does a trading-time model owe the weekend?")
    emit(sec, "")
    rows = []
    for tk in ("KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP"):
        nm = dict(METALS)[tk]
        s = S[tk]
        gaps = [w["g_open"] for w in wk[tk] if not math.isnan(w["g_open"])]
        # also weekend 5 not included (bars); mention separately
        n = len(gaps)
        rms = math.sqrt(np.mean(np.square(gaps)))
        # trading-hour per-hour variance for the metal (Mon-Thu all hours + Fri<22)
        a = 0.0
        k = 0
        for i in range(1, s.n):
            if s.tradret[i]:
                a += s.r[i] ** 2
                k += 1
        v_hr = a / k
        lo = rms * math.sqrt(n / chi2.ppf(0.975, n))
        hi = rms * math.sqrt(n / chi2.ppf(0.025, n))
        equiv = rms ** 2 / v_hr
        # closure-hourly based: sum of squared hourly closure returns per weekend
        if tk in ("KXGOLDPERP", "KXSILVERPERP"):
            sr2 = np.mean([w["sumr2"] for w in wk[tk]])
            vr = np.mean([w["g_open"] ** 2 for w in wk[tk]]) / sr2
        else:
            sr2, vr = float("nan"), float("nan")
        rows.append([nm, n, "%.3f%%" % (100 * rms), "[%.3f%%, %.3f%%]" % (100 * lo, 100 * hi),
                     "%.1f h" % equiv, "%.1f h" % (equiv * lo ** 2 / rms ** 2), "%.1f h" % (equiv * hi ** 2 / rms ** 2),
                     ("%.3f%% (= %.1f weekday h)" % (100 * math.sqrt(sr2), sr2 / v_hr)) if sr2 == sr2 else "n/a", "%.2f" % vr if vr == vr else "n/a",
                     "%.3f%%" % (100 * math.sqrt(v_hr)), "%.1f%%" % (100 * math.sqrt(v_hr * HRS_YR))])
    emit(sec, "Four candle weekends (Gap A):")
    emit(sec, "")
    table(sec, ["metal", "weekends", "RMS reopen gap (Gap A)", "95% CI of RMS (chi2, dof=n, zero mean)",
                "= weekday trading hours of variance", "CI low (h)", "CI high (h)", "RMS sqrt(sum r^2 of 49 closure h)",
                "variance ratio gap^2 / sum r^2", "trading-hour sd per hour", "trading vol ann."], rows)
    emit(sec, "Five weekends (the four above plus weekend 5 = bar mid 23:00 slot / Fri Dec 18 22:00 candle close from 2B; the bar mid is up to 30 min "
              "after the reopen and a mid, not a trade, so it is a looser measurement):")
    emit(sec, "")
    rows = []
    for tk in ("KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP"):
        nm = dict(METALS)[tk]
        s = S[tk]
        gaps = [w["g_open"] for w in wk[tk] if not math.isnan(w["g_open"])] + [gap5[tk]]
        n = len(gaps)
        rms = math.sqrt(np.mean(np.square(gaps)))
        a = sum(s.r[i] ** 2 for i in range(1, s.n) if s.tradret[i])
        k = int(s.tradret[1:].sum())
        v_hr = a / k
        lo = rms * math.sqrt(n / chi2.ppf(0.975, n))
        hi = rms * math.sqrt(n / chi2.ppf(0.025, n))
        rows.append([nm, n, ", ".join("%+.2f%%" % (100 * g_) for g_ in gaps), "%.3f%%" % (100 * rms), "[%.3f%%, %.3f%%]" % (100 * lo, 100 * hi),
                     "%.2f h" % (rms ** 2 / v_hr), "%.2f h - %.2f h" % (lo ** 2 / v_hr, hi ** 2 / v_hr),
                     "%.2f%%" % (100 * math.sqrt(22 * v_hr)), "%.2f%%" % (100 * math.sqrt(22 * v_hr + rms ** 2))])
    table(sec, ["metal", "weekends", "gaps", "RMS gap", "95% CI of RMS (chi2)", "= weekday trading hours of variance", "CI range",
                "sd of a 22 h move (hourly vol x sqrt(22))", "same with the weekend gap added"], rows)
    return None


# ----------------------------------------------------------------------------------------------- S3
def build_samples(s, h, strict, t_lo_slot, wk_gold, start_trading_only=False):
    """Return list of dict-free arrays for samples with start slot i (price at hour e=idx[i]) and horizon h trading hours."""
    cs = s.cs_trad
    n = s.n
    I, J = [], []
    for i in range(n):
        if i < t_lo_slot or not s.present[i]:
            continue
        if start_trading_only and closed_start(s.idx[i]):
            continue
        # end slot: first j > i with trading hours in (i, j] == h; cs_trad[k] = # trading hours among slots < k -> hours of slots 1..j
        # hour at slot k (interval [e-1, e)) trading <=> not closed[k]
        need = cs[i + 1] + h
        j = int(np.searchsorted(cs, need, side="left")) - 1       # cs[j+1] >= need  -> slots (i, j] contain h trading hours
        if j >= n:
            continue
        # ensure exact count and slot j itself is a trading hour
        if cs[j + 1] - cs[i + 1] != h:
            continue
        if not s.present[j]:
            continue
        if strict and (s.cs_miss[j + 1] - s.cs_miss[i]) > 0:
            continue
        I.append(i)
        J.append(j)
    return np.array(I), np.array(J)


RULES = [("a", "(a) trailing 7 d"), ("b", "(b) trailing 14 d"), ("c", "(c) trailing 30 d (expanding)"),
         ("d", "(d) 0.5*(a)+0.5*0.15, floor 0.12"), ("e", "(e) constant 0.12 (live bot)"),
         ("f", "(f) (a) + weekend add-on from past gaps"), ("g", "(g) (a) + weekend add-on from past closure-hour var"),
         ("h", "(h) EXPLORATORY trailing 14 d vol of overlapping 6-h returns"),
         ("i", "(i) EXPLORATORY 0.5*(h)+0.5*0.15, floor 0.12"),
         ("o", "(o) in-sample best constant vol (NOT leak-free)")]
KS = [-0.015, -0.01, -0.005, 0.0, 0.005, 0.01, 0.015]


def vol_rule(s, i, rule, gold_gaps_past, nclosed):
    """returns (sigma_ann, extra_var) for a rule at slot i."""
    a, _ = s.trail_vol(i, 7)
    if rule == "a":
        return a, 0.0
    if rule == "b":
        return s.trail_vol(i, 14)[0], 0.0
    if rule == "c":
        return s.trail_vol(i, 30)[0], 0.0
    if rule == "d":
        return max(0.12, 0.5 * a + 0.5 * 0.15), 0.0
    if rule == "e":
        return 0.12, 0.0
    if rule == "h":
        return s.trail_volk(i, 14, 6)[0], 0.0
    if rule == "i":
        return max(0.12, 0.5 * s.trail_volk(i, 14, 6)[0] + 0.5 * 0.15), 0.0
    if rule == "f":
        past = [g for (e_reopen, g) in gold_gaps_past if e_reopen <= s.idx[i]]
        W = float(np.mean(np.square(past))) if past else 0.0
        return a, W * nclosed / 49.0
    if rule == "g":
        v = s.closure_var_hr(i)
        return a, (v * nclosed if v == v else 0.0)
    raise ValueError(rule)


def loss_arrays(z_ln, sd, S0):
    """for log-return array z_ln (realised ln(S_T/S_0)), sd (horizon sd), return Brier and NLL per sample (mean over KS),
    plus per-k Brier."""
    ks = np.array(KS)
    # P(S_T > K) with K = S0 (1+k)
    lnK = np.log1p(ks)[None, :]
    p = norm.cdf((-lnK - 0.5 * sd[:, None] ** 2) / sd[:, None])
    y = (z_ln[:, None] > lnK).astype(float)
    pc_ = np.clip(p, 1e-4, 1 - 1e-4)
    br = (p - y) ** 2
    nll = -(y * np.log(pc_) + (1 - y) * np.log(1 - pc_))
    return br, nll


def mbb_idx(n, L, B):
    """moving-block bootstrap index matrix (B x n)."""
    nb = int(math.ceil(n / L))
    st = RNG.integers(0, max(1, n - L + 1), size=(B, nb))
    ix = (st[:, :, None] + np.arange(L)[None, None, :]).reshape(B, -1)[:, :n]
    return np.minimum(ix, n - 1)


def section3(S, wk, label):
    sec = "S3"
    s = S["KXGOLDPERP"]
    gaps = [(w["e"] + 49, w["g_open"]) for w in wk["KXGOLDPERP"] if not math.isnan(w["g_open"])]   # (reopen end-hour idx, gap)
    # gap known only once the reopen candle has finished: reopen at e+49, the open of next candle known at e+49+1 end -> use e+50
    gaps = [(e + 1, g) for e, g in gaps]
    t_start_slot = 7 * 24                    # at least 7 days of history
    last_slot = s.n - 1
    HS = [22, 46, 94]
    res = {}
    emit(sec, "Sample window: price times t from %s (7 days of history) to the last candle %s. Prices at t = close of the candle ending at t; "
              "T = end of the h-th trading hour after t; the realised price at T = close of that candle. "
              "Horizon h counts trading hours only (the closure is skipped), the missing Thursday ~10:00 candle counts as a trading hour." %
         (utc(s.idx[t_start_slot]), utc(s.idx[last_slot])))
    emit(sec, "")
    for strict in (True, False):
        for h in HS:
            I, J = build_samples(s, h, strict, t_start_slot, gaps)
            z_ln = np.log(s.c[J] / s.c[I])
            ncl = (J - I) - h                   # closure hours inside (t, T]
            sd_by = {}
            for rk, _ in RULES:
                if rk == "o":
                    continue
                sig, ex = zip(*[vol_rule(s, i, rk, gaps, nc) for i, nc in zip(I, ncl)])
                sig = np.array(sig)
                ex = np.array(ex)
                sd_by[rk] = np.sqrt(sig ** 2 * h / HRS_YR + ex)
            res[(strict, h)] = dict(I=I, J=J, z=z_ln, ncl=ncl, sd=sd_by, h=h)
    # in-sample oracle constant per (strict, h)
    grid = np.arange(0.05, 0.80001, 0.0025)
    for key, R in res.items():
        strict, h = key
        best, bl = None, 1e9
        for sg in grid:
            sd = np.full(len(R["z"]), sg * math.sqrt(h / HRS_YR))
            br, nll = loss_arrays(R["z"], sd, None)
            m = nll.mean()
            if m < bl:
                bl, best = m, sg
        R["sd"]["o"] = np.full(len(R["z"]), best * math.sqrt(h / HRS_YR))
        R["o_sigma"] = best

    def metrics(R, mask=None, min_slot=None):
        out = {}
        sel = np.ones(len(R["z"]), bool) if min_slot is None else (R["I"] >= min_slot)
        if mask is not None:
            sel &= mask
        for rk, _ in RULES:
            sd = R["sd"][rk][sel]
            br, nll = loss_arrays(R["z"][sel], sd, None)
            z = (R["z"][sel] + 0.5 * sd ** 2) / sd
            out[rk] = dict(eff=float(np.mean(sd) / math.sqrt(R["h"] / HRS_YR)), n=int(sel.sum()), brier=br.mean(), nll=nll.mean(), c68=np.mean(np.abs(z) <= norm.ppf(0.84)),
                           c90=np.mean(np.abs(z) <= norm.ppf(0.95)), zs=z.std(), zm=z.mean(),
                           ratio=np.sqrt(np.mean((R["z"][sel] / (sd)) ** 2)))
        return out

    # ---------- table 3A: main (strict, all t>=7d)
    t_span0 = int(s.cs_trad[last_slot + 1] - s.cs_trad[t_start_slot + 1])
    for strict, title in ((True, "3A. MAIN: pairs with no missing candle between t and T (strict), t >= 7 days of history"),
                          (False, "3A'. SENSITIVITY: only the two endpoint candles must exist (lenient), t >= 7 days of history")):
        emit(sec, "#### " + title)
        emit(sec, "")
        rows = []
        for h in HS:
            R = res[(strict, h)]
            m = metrics(R)
            for rk, nm in RULES:
                x = m[rk]
                ne = max(2, t_span0 // h)
                ci = "[%.2f, %.2f]" % (x["zs"] * math.sqrt(ne / chi2.ppf(0.975, ne)), x["zs"] * math.sqrt(ne / chi2.ppf(0.025, ne)))
                rows.append([h if rk == "a" else "", nm, x["n"], "%.3f" % x["eff"], "%.4f" % x["brier"], "%.4f" % x["nll"], pc(x["c68"], 0), pc(x["c90"], 0),
                             "%.2f" % x["zs"], ci, "%+.2f" % x["zm"]])
        table(sec, ["h (trading hours)", "vol rule", "N samples", "mean forecast vol (ann.)", "mean Brier (7 strikes)", "mean NLL (7 strikes)", "cover 68%",
                    "cover 90%", "std of z", "std z 95%% CI (chi2, independent blocks = %d/%d/%d)" % tuple(t_span0 // h_ for h_ in HS), "mean of z"], rows)
        emit(sec, "")
        if strict:
            emit(sec, "(o): the vol that minimises mean NLL on these very samples: strict " +
                 "; ".join("h=%d: %.3f" % (h, res[(True, h)]["o_sigma"]) for h in HS) + "; lenient " +
                 "; ".join("h=%d: %.3f" % (h, res[(False, h)]["o_sigma"]) for h in HS) + ". z = (ln(S_T/S_t) + sd^2/2)/sd, so std of z = 1 and 68%/90% coverage mean calibrated; std(z) > 1 means vol too low.")
            emit(sec, "")

    # ---------- table 3B: restrict to t >= 14d so rule (b) has a full window
    emit(sec, "#### 3B. Same, strict, restricted to t >= 14 days of history (rule (b) has its full window; (c) still expanding 14-29 d)")
    emit(sec, "")
    rows = []
    for h in HS:
        R = res[(True, h)]
        m = metrics(R, min_slot=14 * 24)
        for rk, nm in RULES:
            x = m[rk]
            rows.append([h if rk == "a" else "", nm, x["n"], "%.4f" % x["brier"], "%.4f" % x["nll"], pc(x["c68"], 0), pc(x["c90"], 0), "%.2f" % x["zs"]])
    table(sec, ["h", "vol rule", "N", "Brier", "NLL", "cover 68%", "cover 90%", "std z"], rows)

    # ---------- table 3C: split by whether the horizon spans the closure
    emit(sec, "#### 3C. Weekend effect: samples whose (t, T] contains closure hours vs samples that do not (strict, t >= 7 d)")
    emit(sec, "")
    rows = []
    for h in HS:
        R = res[(True, h)]
        for lab, mask in (("spans closure", R["ncl"] > 0), ("no closure", R["ncl"] == 0)):
            if mask.sum() < 5:
                continue
            m = metrics(R, mask=mask)
            for rk in ("a", "d", "e", "f", "g"):
                x = m[rk]
                rows.append([h, lab, "(%s)" % rk, x["n"], "%.4f" % x["brier"], "%.4f" % x["nll"], pc(x["c68"], 0), pc(x["c90"], 0), "%.2f" % x["zs"],
                             "%+.2f" % x["zm"]])
    table(sec, ["h", "subset", "rule", "N", "Brier", "NLL", "cover 68%", "cover 90%", "std z", "mean z"], rows)

    # ---------- table 3D: per-strike Brier
    emit(sec, "#### 3D. Brier by strike offset k, h = 22 (strict, t >= 7 d); K = spot x (1+k)")
    emit(sec, "")
    R = res[(True, 22)]
    rows = []
    for rk in ("a", "d", "e", "f", "o"):
        br, _ = loss_arrays(R["z"], R["sd"][rk], None)
        rows.append(["(%s)" % rk] + ["%.4f" % x for x in br.mean(0)])
    # reference: 'no skill' brier of event frequency
    ks = np.array(KS)
    freq = (R["z"][:, None] > np.log1p(ks)[None, :]).mean(0)
    rows.append(["freq event true"] + ["%.2f" % x for x in freq])
    table(sec, ["rule"] + ["k=%+.1f%%" % (100 * k) for k in KS], rows)

    # ---------- table 3E: independence and block bootstrap
    emit(sec, "#### 3E. How many independent samples, and paired block-bootstrap CIs on loss differences (t >= 7 d)")
    emit(sec, "")
    t_span = int(s.cs_trad[last_slot + 1] - s.cs_trad[t_start_slot + 1])
    B = 2000
    for METRIC in ("brier", "nll"):
      rows = []
      for strict in (True, False):
        for h in HS:
            R = res[(strict, h)]
            n = len(R["z"])
            L = int(np.ceil(np.mean(R["J"] - R["I"])))
            ok_boot = n >= 4 * L
            ix = mbb_idx(n, L, B) if ok_boot else None
            out = ["strict" if strict else "lenient", h, n, "%d" % (t_span // h), L]
            for a_, b_ in (("a", "e"), ("d", "e"), ("a", "d"), ("f", "a"), ("b", "a"), ("c", "a"), ("i", "d")):
                br_a, nl_a = loss_arrays(R["z"], R["sd"][a_], None)
                br_b, nl_b = loss_arrays(R["z"], R["sd"][b_], None)
                dd = (br_a.mean(1) - br_b.mean(1)) if METRIC == "brier" else (nl_a.mean(1) - nl_b.mean(1))
                if ok_boot:
                    lo, hi = np.percentile(dd[ix].mean(1), [2.5, 97.5])
                    out.append("%+.4f [%+.4f, %+.4f]" % (dd.mean(), lo, hi))
                else:
                    out.append("%+.4f [CI n/a: < 4 blocks]" % dd.mean())
            rows.append(out)
      table(sec, ["sample", "h", "N overlapping", "independent blocks = trading hours in window / h", "bootstrap block (h)"] +
            ["%s %s" % (METRIC, x) for x in ("a-e", "d-e", "a-d", "f-a", "b-a", "c-a", "i-d")], rows)
    emit(sec, "Entries: mean paired difference in %s of the 7-strike events (first rule minus second; negative = first better) [95%% moving-block bootstrap CI, "
              "block = calendar length of the horizon in hours, 2000 resamples]; no CI is given when the sample holds fewer than 4 blocks." % "Brier and NLL (two tables)")
    emit(sec, "")

    # ---------- table 3F: vol multiplier
    emit(sec, "#### 3F. Scale of the vol: best multiplier m on rule (a) (min mean NLL) with a block-bootstrap range")
    emit(sec, "")
    ms = np.arange(0.2, 2.0001, 0.05)
    best_rows = []
    for strict in (True, False):
        for h in HS:
            R = res[(strict, h)]
            n = len(R["z"])
            nll_m = np.zeros((n, len(ms)))
            for j, m_ in enumerate(ms):
                _, nll = loss_arrays(R["z"], R["sd"]["a"] * m_, None)
                nll_m[:, j] = nll.mean(1)
            j0 = int(np.argmin(nll_m.mean(0)))
            L = int(np.ceil(np.mean(R["J"] - R["I"])))
            if n >= 4 * L:
                ix = mbb_idx(n, L, 1000)
                bm = [ms[int(np.argmin(nll_m[ix[b]].mean(0)))] for b in range(ix.shape[0])]
                lo, hi = np.percentile(bm, [2.5, 97.5])
                rng_ = "[%.2f, %.2f]" % (lo, hi)
            else:
                rng_ = "n/a: < 4 blocks"
            zr = np.sqrt(np.mean(((R["z"] + 0.5 * R["sd"]["a"] ** 2) / R["sd"]["a"]) ** 2))
            best_rows.append(["strict" if strict else "lenient", h, n, "%.2f" % np.mean([vol_rule(s, i, "a", gaps, 0)[0] for i in R["I"]]),
                              "%.2f" % ms[j0], rng_, "%.2f" % zr,
                              "%.4f" % nll_m[:, int(np.argmin(abs(ms - 1.0)))].mean(), "%.4f" % nll_m[:, j0].mean()])
    table(sec, ["sample", "h", "N", "mean sigma of rule (a)", "best m (min NLL)", "95% block-bootstrap range of best m",
                "rms z (moment estimate of m)", "NLL at m=1", "NLL at best m"], best_rows)
    sel_m = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.5, 2.0]
    rows = []
    for h in HS:
        R = res[(True, h)]
        row = [h]
        for m_ in sel_m:
            _, nll = loss_arrays(R["z"], R["sd"]["a"] * m_, None)
            row.append("%.4f" % nll.mean())
        rows.append(row)
    emit(sec, "Mean NLL of rule (a) x m (strict):")
    emit(sec, "")
    table(sec, ["h"] + ["m=%.2f" % m_ for m_ in sel_m], rows)

    # ---------- table 3G: variance ratio / realised vol by horizon
    emit(sec, "#### 3G. Realised vol by horizon: does hourly vol scale with sqrt(time)?")
    emit(sec, "")
    emit(sec, "RMS of ln(S_T/S_t) over h trading hours (windows whose endpoint candles exist, any start from the first candle that is not inside the closure, "
              "closure hours skipped in the clock but their price change included), annualised with sqrt(8760/h); VR = variance ratio vs h x 1-hour variance "
              "(1 = random walk); n independent = trading hours / h; 95% CI by chi-square with that many degrees of freedom (ignores fat tails, so too narrow).")
    emit(sec, "")
    rows = []
    for tk, nm in (("KXGOLDPERP", "Gold"), ("KXSILVERPERP", "Silver")):
        ss = S[tk]
        v1 = None
        for h in (1, 2, 4, 6, 12, 22, 46, 94):
            I, J = build_samples(ss, h, False, 0, None, True)
            z = np.log(ss.c[J] / ss.c[I])
            m2 = np.mean(z ** 2)
            ann = math.sqrt(m2 / h * HRS_YR)
            if h == 1:
                v1 = m2
            neff = int(ss.cs_trad[-1] // h)
            if neff >= 2:
                lo = ann * math.sqrt(neff / chi2.ppf(0.975, neff))
                hi = ann * math.sqrt(neff / chi2.ppf(0.025, neff))
                ci = "[%.3f, %.3f]" % (lo, hi)
            else:
                ci = "n/a"
            rows.append([nm, h, len(z), neff, "%.3f" % ann, ci, "%.2f" % (m2 / (h * v1))])
    table(sec, ["metal", "h (trading hours)", "N windows (overlapping)", "n independent", "realised vol (ann.)", "95% CI (chi2)", "VR"], rows)
    # lag-1 autocorrelation of hourly trading returns
    rows = []
    for tk, nm in METALS:
        ss = S[tk]
        ok = ss.tradret[1:] & ss.tradret[:-1]
        x, y = ss.r[:-1][ok], ss.r[1:][ok]
        rows.append([nm, int(ok.sum()), "%+.3f" % np.corrcoef(x, y)[0, 1], "+/-%.3f" % (1.96 / math.sqrt(ok.sum()))])
    emit(sec, "Lag-1 autocorrelation of consecutive hourly trading returns:")
    emit(sec, "")
    table(sec, ["metal", "pairs", "rho1", "approx 95% band under independence"], rows)

    # ---------- table 3H: effect of vol error on fair (what a 15% bump buys)
    emit(sec, "#### 3H. How far does a relative vol error move the fair? (h = 22, sigma = 0.30, strikes k from spot; fair = bot's prob_above)")
    emit(sec, "")
    rows = []
    sig, h = 0.30, 22
    sd = sig * math.sqrt(h / HRS_YR)
    for k in [-0.015, -0.01, -0.005, 0, 0.005, 0.01, 0.015]:
        def pa(sg):
            sdv = sg * math.sqrt(h / HRS_YR)
            return norm.cdf((-math.log1p(k) - 0.5 * sdv ** 2) / sdv)
        rows.append(["%+.1f%%" % (100 * k), "%.3f" % pa(sig)] + ["%+.1fc" % (100 * (pa(sig * (1 + e)) - pa(sig))) for e in (-0.30, -0.15, +0.15, +0.30)])
    table(sec, ["strike k", "P(above) at 30%", "vol -30%", "vol -15%", "vol +15%", "vol +30%"], rows)
    emit(sec, "(sd of the 22-trading-hour move at 30%% vol = %.2f%%)" % (100 * sd))
    emit(sec, "")
    rows = []
    for sg in (0.20, 0.25, 0.30):
        sdv = sg * math.sqrt(22 / HRS_YR)
        out = ["sigma %.2f, sd %.2f%%" % (sg, 100 * sdv)]
        for W in (0.0019, 0.0030, 0.0043):
            sd2 = math.sqrt(sdv ** 2 + W ** 2)
            dmax = max(abs(norm.cdf((-math.log1p(k) - 0.5 * sd2 ** 2) / sd2) - norm.cdf((-math.log1p(k) - 0.5 * sdv ** 2) / sdv)) for k in KS)
            out.append("sd %.2f%%, max fair shift %.2fc" % (100 * sd2, 100 * dmax))
        rows.append(out)
    emit(sec, "Effect of adding one full weekend of variance (22 h horizon, max over the 7 strikes of |change in fair|):")
    emit(sec, "")
    table(sec, ["base", "add (0.19%)^2", "add (0.30%)^2", "add (0.43%)^2"], rows)
    emit(sec, "")
    # ---------- table 3I: synthetic market test
    emit(sec, "#### 3I. Synthetic-market check (NOT real prices): if the ladder were priced at one constant trading-clock vol, what would each rule's fair have earned?")
    emit(sec, "")
    SIG_M = 0.256
    emit(sec, "The only ladder we observe is KXGOLDD of Dec 21 (S4: trading-clock implied vol median %.3f). Take that as the 'market' vol for every sample "
              "(p_mkt = lognormal fair at %.3f on the same clock), buy the cheaper side with ask = p_mkt (no spread) plus the taker fee 0.07 p (1-p) when "
              "|rule fair - p_mkt| >= 5c (the bot's edge_min), strikes k in the same 7, h = 22 trading hours, strict samples, t >= 7 d. "
              "'bumped' = the bot's rule: buy YES only if the fair at vol x 0.85 beats the ask by 5c, buy NO only if 1 - fair at vol x 1.15 does. "
              "This is a stress test of the rules against a market that is itself a lognormal, not evidence about real mispricing." % (SIG_M, SIG_M))
    emit(sec, "")
    rows = []
    for h in (22, 46):
        R = res[(True, h)]
        n = len(R["z"])
        ks = np.array(KS)
        lnK = np.log1p(ks)[None, :]
        sdm = SIG_M * math.sqrt(h / HRS_YR)
        pm = norm.cdf((-lnK - 0.5 * sdm ** 2) / sdm) * np.ones((n, 1))
        y = (R["z"][:, None] > lnK).astype(float)
        for rk in ("a", "d", "e", "o"):
            sd = R["sd"][rk][:, None]
            for bump in (False, True):
                if bump:
                    sd_lo = sd * 0.85
                    sd_hi = sd * 1.15
                    p_lo = np.minimum.reduce([norm.cdf((-lnK - 0.5 * s_ ** 2) / s_) for s_ in (sd_lo, sd, sd_hi)])
                    p_hi = np.maximum.reduce([norm.cdf((-lnK - 0.5 * s_ ** 2) / s_) for s_ in (sd_lo, sd, sd_hi)])
                    yes_edge = p_lo - pm
                    no_edge = (1 - p_hi) - (1 - pm)
                else:
                    pr = norm.cdf((-lnK - 0.5 * sd ** 2) / sd)
                    yes_edge = pr - pm
                    no_edge = -(pr - pm)
                fee = 0.07 * pm * (1 - pm)
                buy_y = yes_edge >= 0.05
                buy_n = no_edge >= 0.05
                pnl = np.where(buy_y, y - pm - fee, 0.0) + np.where(buy_n, (1 - y) - (1 - pm) - fee, 0.0)
                trades = (buy_y | buy_n)
                per_sample = pnl.sum(1)
                cnt = trades.sum(1)
                L = int(np.ceil(np.mean(R["J"] - R["I"])))
                ix = mbb_idx(n, L, 2000)
                bs = per_sample[ix].sum(1) / np.maximum(cnt[ix].sum(1), 1)
                lo, hi = np.percentile(bs, [2.5, 97.5])
                rows.append([h, "(%s)" % rk, "bumped" if bump else "plain", int(trades.sum()), "%.1f%%" % (100 * trades.mean()),
                             "%+.1fc" % (100 * pnl.sum() / max(trades.sum(), 1)), "[%+.1fc, %+.1fc]" % (100 * lo, 100 * hi)])
    table(sec, ["h", "rule", "entry", "trades (sample x strike, overlapping)", "share of cells traded", "mean P&L per contract incl. fee",
                "95% block-bootstrap range"], rows)
    return res, gaps


# ----------------------------------------------------------------------------------------------- S4
def prob_above(S0, K, hours, vol):
    if hours <= 0:
        return 1.0 if S0 > K else 0.0
    sd = vol * math.sqrt(hours / HRS_YR)
    return float(norm.cdf((math.log(S0 / K) - 0.5 * sd * sd) / sd))


def closed_hours_between(t0, t1):
    """closure seconds in [t0, t1] by iterating hours (exact on hour grid via fractional ends)."""
    tot = 0.0
    h = int(t0 // 3600)
    while h * 3600 < t1:
        a, b = max(t0, h * 3600), min(t1, (h + 1) * 3600)
        if closed_start(h):
            tot += b - a
        h += 1
    return tot / 3600.0


def section4(S, wk, W_rms):
    sec = "S4"
    g = S["KXGOLDPERP"]
    files = sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz")))
    rows_all = []
    for p in files:
        d = json.load(gzip.open(p))
        pq = d["perps"].get("P:KXGOLDPERP") or {}
        if not pq.get("ref"):
            continue
        spot = pq["ref"] / pq["cs"]
        mid_perp = (pq["bid"] + pq["ask"]) / 2 / pq["cs"] if pq.get("bid") and pq.get("ask") else float("nan")
        ts = d["ts"]
        for series in ("KXGOLDD", "KXGOLDW"):
            ms = [m for m in d["markets"] if m["series"] == series and (m.get("strike") or {}).get("type") == "greater"]
            if not ms:
                continue
            close = ms[0]["close"]
            cal_h = (close - ts) / 3600.0
            clo_h = closed_hours_between(ts, close)
            tr_h = cal_h - clo_h
            rungs = []
            for m in ms:
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None or ya is None:
                    continue
                mid = (yb + ya) / 2
                if ya - yb <= 0.05 + 1e-9 and 0.03 <= mid <= 0.97:
                    rungs.append((m["strike"]["floor"], mid, yb, ya))
            if len(rungs) < 3:
                continue
            K = np.array([r[0] for r in rungs])
            mid = np.array([r[1] for r in rungs])

            def sse_vol(sg, hours):
                return float(np.sum([(prob_above(spot, k, hours, sg) - md) ** 2 for k, md in zip(K, mid)]))

            v_cal = minimize_scalar(lambda x: sse_vol(x, cal_h), bounds=(0.02, 1.5), method="bounded").x
            v_tr = minimize_scalar(lambda x: sse_vol(x, tr_h), bounds=(0.02, 1.5), method="bounded").x
            # with weekend add-on W_rms^2 of variance in the closure part: sd^2 = v^2 tr/8760 + W
            def fair_w(k, sg):
                sdv = math.sqrt(sg ** 2 * tr_h / HRS_YR + (W_rms ** 2) * (clo_h / 49.0))
                return float(norm.cdf((math.log(spot / k) - 0.5 * sdv * sdv) / sdv))
            v_trw = minimize_scalar(lambda x: float(np.sum([(fair_w(k, x) - md) ** 2 for k, md in zip(K, mid)])), bounds=(0.02, 1.5),
                                    method="bounded").x
            # free centre: fit vol (calendar) and an offset in $ to spot
            def f2(par):
                sg, off = par
                return float(np.sum([(prob_above(spot + off, k, tr_h, abs(sg)) - md) ** 2 for k, md in zip(K, mid)]))
            r2 = minimize(f2, [v_tr, 0.0], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-10})
            rmse = math.sqrt(sse_vol(v_tr, tr_h) / len(K))
            # trailing realised at this moment: last candle with end <= ts
            e_now = int(ts // 3600)
            i = min(g.n - 1, e_now - g.e0)
            ra, _ = g.trail_vol(i, 7)
            rb, _ = g.trail_vol(i, 14)
            rc, _ = g.trail_vol(i, 30)
            rows_all.append(dict(series=series, ts=ts, close=close, cal_h=cal_h, tr_h=tr_h, clo_h=clo_h, spot=spot, mid_perp=mid_perp,
                                 nr=len(K), v_cal=v_cal, v_tr=v_tr, v_trw=v_trw, off=r2.x[1], v2=abs(r2.x[0]), rmse=rmse,
                                 ra=ra, rb=rb, rc=rc, rd=max(0.12, 0.5 * ra + 0.5 * 0.15), stale=e_now - g.idx[i], rungs=rungs))
    return rows_all


def report4(rows_all, S, W_rms):
    sec = "S4"
    g = S["KXGOLDPERP"]
    import datetime as dtm

    def tl(ts):
        return dtm.datetime.fromtimestamp(ts, dtm.timezone.utc).strftime("%a %m-%d %H:%M")
    for series in ("KXGOLDD", "KXGOLDW"):
        R = [r for r in rows_all if r["series"] == series]
        if not R:
            continue
        emit(sec, "#### 4. %s: ladder-implied vol per snapshot (%d snapshots %s to %s UTC; close %s)" %
             (series, len(R), tl(R[0]["ts"]), tl(R[-1]["ts"]), tl(R[0]["close"])))
        emit(sec, "")
        emit(sec, "Fit: one vol minimising the squared error between rung mids (YES bid/ask mid, spread <= 5c, mid 3c-97c, 'greater' rungs) and the "
                  "lognormal fair, spot = perp ref / 0.001. 'cal' = calendar hours to close; 'trading' = calendar hours minus the Fri 22:00-Sun 23:00 closure; "
                  "'trading + weekend add-on' = trading-clock vol after adding the RMS reopen gap variance (%.3f%%)^2 x closure hours/49." % (100 * W_rms))
        emit(sec, "")
        # print every 4th snapshot + last, plus first
        pick = list(range(0, len(R), 4))
        if (len(R) - 1) not in pick:
            pick.append(len(R) - 1)
        rows = []
        for j in pick:
            r = R[j]
            rows.append([tl(r["ts"]), "%.1f" % r["spot"], "%.1f" % r["mid_perp"], r["nr"], "%.1f" % r["cal_h"], "%.1f" % r["tr_h"],
                         "%.3f" % r["v_cal"], "%.3f" % r["v_tr"], "%.3f" % r["v_trw"], "%.2f" % (100 * r["rmse"]),
                         "%+.1f" % r["off"], "%.3f" % r["v2"]])
        table(sec, ["snapshot UTC", "spot (ref/0.001)", "perp mid/0.001", "rungs", "cal h", "trading h", "implied vol cal",
                    "implied vol trading", "implied vol trading + wknd add-on", "fit rmse (c)", "free-centre offset $", "vol with free centre"], rows)
        v = np.array([r["v_cal"] for r in R])
        vt = np.array([r["v_tr"] for r in R])
        vw = np.array([r["v_trw"] for r in R])
        ra = R[0]["ra"]
        rb = R[0]["rb"]
        rc = R[0]["rc"]
        rd = R[0]["rd"]
        emit(sec, "Across the %d snapshots: implied vol (calendar) median %.3f, min %.3f, max %.3f; trading-clock median %.3f (min %.3f, max %.3f); "
                  "trading clock + weekend add-on median %.3f (min %.3f, max %.3f)." %
             (len(R), np.median(v), v.min(), v.max(), np.median(vt), vt.min(), vt.max(), np.median(vw), vw.min(), vw.max()))
        emit(sec, "")
        emit(sec, "Fit rmse of the one-vol model over the snapshots (cents): median %.2f, max %.2f. Free-centre offset (ladder centre minus perp ref, $/oz): "
                  "median %+.1f, min %+.1f, max %+.1f; perp mid minus ref: median %+.1f." %
             (100 * np.median([r["rmse"] for r in R]), 100 * max(r["rmse"] for r in R), np.median([r["off"] for r in R]),
              min(r["off"] for r in R), max(r["off"] for r in R), np.median([r["mid_perp"] - r["spot"] for r in R])))
        emit(sec, "")
        emit(sec, "Trailing realised trading-hour vol at the moment of the snapshots (latest candle %s; the whole day is closure so it is the same "
                  "number all day): 7d = %.3f, 14d = %.3f, 30d (expanding, all 29.9 d available) = %.3f; live-bot rule (d) on these data = %.3f; live bot's number = 0.120." %
             (utc(g.idx[-1]), ra, rb, rc, rd))
        emit(sec, "")
        rows = []
        for lab, num in (("implied calendar", np.median(v)), ("implied trading clock", np.median(vt)), ("implied trading + wknd add-on", np.median(vw))):
            rows.append([lab, "%.3f" % num, "%.2f" % (num / ra), "%.2f" % (num / rb), "%.2f" % (num / rc), "%.2f" % (num / rd), "%.2f" % (num / 0.12)])
        table(sec, ["median implied", "value", "/ realised 7d", "/ realised 14d", "/ realised 30d", "/ rule (d)", "/ 0.12"], rows)
        # last snapshot detail (only for GOLDD)
        if series == "KXGOLDD":
            r = R[-1]
            emit(sec, "Rung detail at the last snapshot (%s): market mid vs lognormal fair on the trading clock (%.1f trading h, spot %.1f) under several vols; "
                      "positive = market above model." % (tl(r["ts"]), r["tr_h"], r["spot"]))
            emit(sec, "")
            rows = []
            vols = [("realised 7d", r["ra"]), ("rule (d)", r["rd"]), ("0.12", 0.12), ("implied", r["v_tr"])]
            for k, md, yb, ya in sorted(r["rungs"]):
                row = ["%.0f" % k, "%.2f/%.2f" % (yb, ya), "%.3f" % md]
                for nm, sg in vols:
                    row.append("%+.1f" % (100 * (md - prob_above(r["spot"], k, r["tr_h"], sg))))
                rows.append(row)
            table(sec, ["strike", "bid/ask", "mid"] + ["mid - fair (c) at %s %.3f" % (nm, sg) for nm, sg in vols], rows)
            emit(sec, "What the bot's entry rule would take at the last snapshot: buy YES at the ask if fair(vol x (1-bump)) - ask - taker fee >= edge_min, "
                      "buy NO at 1 - bid if (1 - fair(vol x (1+bump))) - cost - fee >= edge_min (these rungs only: spread <= 5c, mid 3c-97c; "
                      "the bot also skips asks outside 4c-96c).")
            emit(sec, "")
            rows = []
            for nm, sg in (("0.12 (live)", 0.12), ("rule (d) now", r["rd"]), ("realised 7d", r["ra"]), ("implied", r["v_tr"])):
                for bump in (0.15, 0.30):
                    for emin in (0.05,):
                        n_take = 0
                        best = 0.0
                        for k, md, yb, ya in r["rungs"]:
                            p_lo = min(prob_above(r["spot"], k, r["tr_h"], sg * m_) for m_ in (1 - bump, 1.0, 1 + bump))
                            p_hi = max(prob_above(r["spot"], k, r["tr_h"], sg * m_) for m_ in (1 - bump, 1.0, 1 + bump))
                            fy = 0.07 * ya * (1 - ya)
                            fn = 0.07 * yb * (1 - yb)
                            ey = p_lo - ya - fy if 0.04 <= ya <= 0.96 else -1
                            en = (1 - p_hi) - (1 - yb) - fn if 0.04 <= 1 - yb <= 0.96 else -1
                            if ey >= emin or en >= emin:
                                n_take += 1
                            best = max(best, ey, en)
                        rows.append([nm, "%.3f" % sg, "+/-%.0f%%" % (100 * bump), "%.2f" % emin, n_take, len(r["rungs"]), "%+.1fc" % (100 * best)])
            table(sec, ["vol rule", "vol", "bump", "edge_min", "rungs taken", "of rungs", "best edge after bump and fee"], rows)
            # same for first snapshot with calendar hours vs trading
        emit(sec, "")
    return None


# ----------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--label", choices=["end", "open"], default="end")
    ap.add_argument("--quick", action="store_true", help="skip the slow permutation / bootstrap pieces' repeats")
    args = ap.parse_args()
    S = load(args.label)
    emit("S0", "Run: label=%s; gold candles %d (first end %s, last end %s)" % (args.label, int(S["KXGOLDPERP"].present.sum()),
                                                                              utc(S["KXGOLDPERP"].idx[0]), utc(S["KXGOLDPERP"].idx[-1])))
    acc = section1(S, args.label)
    section1b(S)
    section1c(S)
    wk, gap5 = section2(S, acc, args.label)
    weekend_stats(S, wk, gap5)
    res, gaps = section3(S, wk, args.label)
    gap_rms = math.sqrt(np.mean([g_ ** 2 for _, g_ in gaps]))
    rows4 = section4(S, wk, gap_rms)
    report4(rows4, S, gap_rms)
    txt = ""
    for sec in sorted(OUT):
        txt += "\n<!-- %s -->\n" % sec + "\n".join(OUT[sec]) + "\n"
        if args.out_dir:
            os.makedirs(args.out_dir, exist_ok=True)
            open(os.path.join(args.out_dir, sec + ".md"), "w").write("\n".join(OUT[sec]) + "\n")
    print(txt)


if __name__ == "__main__":
    main()
