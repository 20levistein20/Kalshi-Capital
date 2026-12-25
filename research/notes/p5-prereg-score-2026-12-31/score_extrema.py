#!/usr/bin/env python3
"""score_extrema.py - pre-registered scorer for P5's running max/min model (protocol: PROTOCOL_extrema.md).

Paper only. Read-only on data/ (frames and outcomes through engine.panel, the candle cache and the perp tape as files).
Writes only into --out (default: the folder of this file). Needs numpy; nothing else outside the standard library.

Modes
  --dry-run          no outcome needed: per series and event, per horizon (T-48h/24h/6h/1h), is there a frame, how many
                     rung rows, how many two-sided, window_unseeded, stale_ref, no_vol, touched. Block A is the real
                     closes (mostly 'future' before 12-31); block B is a REHEARSAL: the same code with every event's close
                     moved to --pseudo-close, so the plumbing is exercised on recorded frames today.
  --score            scores every event whose rungs ALL have a venue outcome in panel.outcomes (unsettled events are
                     skipped silently); prints the tables and the verdict; writes results_extrema.json / .md
  --rehearsal-score  PLUMBING ONLY: like --score at --pseudo-close, with PSEUDO outcomes computed from the perp's own hourly
                     candles (YES iff a candle high/low crossed the barrier inside the window by the pseudo close). Not
                     venue results, not evidence about the model; writes results_rehearsal.json / .md.
No look-ahead: a row at frame time t reads only candles with period end <= t, tape/frame ticks with ts <= t, frames with
ts <= t. Outcomes are read only after the rows are built.
"""
import argparse
import bisect
import datetime as dt
import glob
import gzip
import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("KC_ROOT", HERE.parents[2]))
sys.path.insert(0, str(ROOT))

PROTOCOL = {
    "horizons_h": [48, 24, 6, 1],
    "max_stale_s": 90 * 60,
    "vol_days": 14,
    "vol_min_points": 100,
    "vol_bracket": [0.75, 1.25],
    "year_s": 365.0 * 86400.0,
    "hurdle": 0.06,
    "fee_rate": 0.07,
    "stale_ref_s": 3 * 3600,
    "tail_max_gap_s": 3 * 3600,
    "boot_n": 4000,
    "boot_seed": 20261231,
    "ci": 0.90,
    "min_events": 6,
    "bgk": 0.5826,
}
YEAR_S = PROTOCOL["year_s"]

# series -> (perp ticker, kind, observed on one daily print?)
FAM = {}
for _name, _tk in [("WTI", "KXWTIFUTURE"), ("BRENT", "KXBRENTFUTURE"), ("GOLD", "KXGOLDPERP"), ("SILVER", "KXSILVERPERP"),
                   ("COPPER", "KXCOPPERPERP"), ("NATGAS", "KXHHGASFUTURE"), ("PLATINUM", "KXPLATINUMPERP"),
                   ("PALLADIUM", "KXPALLADIUMPERP")]:
    FAM["KX%sHIGHM" % _name] = (_tk, "hi", False)
    FAM["KX%sLOWM" % _name] = (_tk, "lo", False)
FAM["KXWTIMAX"] = ("KXWTIFUTURE", "hi", True)        # ICE front-month daily settle prints
FAM["KXWTIMIN"] = ("KXWTIFUTURE", "lo", True)
FAM["KXNGASMAX"] = ("KXHHGASFUTURE", "hi", True)     # EIA Henry Hub spot, perp is a futures proxy
FAM["KXNGASMIN"] = ("KXHHGASFUTURE", "lo", True)
NO_MODEL = {"KXAAAGASMAXM", "KXAAAGASMINM", "KXAAAGASMAX", "KXAAAGASMIN", "KXDIESELMAXY", "KXDIESELMINY"}
UNDERLYING = {}
for _name in ("WTI", "BRENT", "GOLD", "SILVER", "COPPER", "NATGAS", "PLATINUM", "PALLADIUM"):
    for _suf in ("HIGHM", "LOWM"):
        UNDERLYING["KX%s%s" % (_name, _suf)] = _name
UNDERLYING.update({"KXWTIMAX": "WTI", "KXWTIMIN": "WTI", "KXNGASMAX": "NATGAS", "KXNGASMIN": "NATGAS"})
for _s in NO_MODEL:
    UNDERLYING[_s] = "AAAGAS" if "GAS" in _s else "AAADIESEL"
ALL_SERIES = set(FAM) | NO_MODEL


def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------ the model
def norm_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def reflect(S, B, T, vol, kind, shift=0.0):
    """P(path touches B before T): martingale lognormal, continuous monitoring (the strategy's `reflect`).
    `shift` widens the barrier by exp(+-shift) for a discretely observed extreme. S already beyond B -> 1."""
    if S <= 0 or B <= 0 or T <= 0 or vol <= 0:
        return None
    Be = B * math.exp(shift if kind == "hi" else -shift)
    s = vol * math.sqrt(T)
    v2 = 0.5 * s * s
    if kind == "hi":
        if S >= Be:
            return 1.0
        b = math.log(Be / S)
        return min(1.0, norm_cdf((-b - v2) / s) + (S / Be) * norm_cdf((-b + v2) / s))
    if S <= Be:
        return 1.0
    a = math.log(S / Be)
    return min(1.0, norm_cdf((-a + v2) / s) + (S / Be) * norm_cdf((-a - v2) / s))


def fee(p):
    return PROTOCOL["fee_rate"] * p * (1.0 - p)


# ------------------------------------------------------------------ window start from the rule text
_ET = None


def et():
    global _ET
    if _ET is None:
        import zoneinfo
        _ET = zoneinfo.ZoneInfo("America/New_York")
    return _ET


_MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def window_start(rule_text, open_ts):
    """-> (ws unix seconds or None, source). Protocol section 2."""
    t = rule_text or ""
    m = re.search(r"after (\d{1,2}):(\d{2}) (AM|PM) ET on ([A-Za-z]{3})[a-z]* (\d{1,2}), (\d{4})", t)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3) == "PM" else 0)
        d = dt.datetime(int(m.group(6)), _MON[m.group(4).lower()], int(m.group(5)), h, int(m.group(2)), tzinfo=et())
        return d.timestamp(), "rule_after"
    m = re.search(r"from ([A-Za-z]+) (\d{1,2}), (\d{4})", t)
    if m:
        d = dt.datetime(int(m.group(3)), _MON[m.group(1)[:3].lower()], int(m.group(2)), 0, 0, tzinfo=et())
        return d.timestamp(), "rule_from"
    if "Issuance" in t:
        return (float(open_ts), "issuance") if open_ts else (None, "issuance_no_open")
    if open_ts:
        return float(open_ts), "open"
    return None, "none"


# ------------------------------------------------------------------ data access
class Data:
    """Everything read from the repo, once. candles/tape are optional overrides for a frozen copy."""

    def __init__(self, root, asof, candles_path=None):
        from engine import panel
        self.root = Path(root)
        self.panel = panel
        self.asof = asof
        data = self.root / "data"
        self.rules = json.load(open(data / "meta" / "rules.json"))
        cp = Path(candles_path) if candles_path else data / "cache" / "perp_candles.json"
        c = json.load(open(cp))
        self.candles_ts = c.get("ts")
        self.candles_path = str(cp)
        self.raw_candles = c["candles"]
        self.frames = []          # light frames, ts ascending, ok only
        self.cs = {}
        for f in panel.frames(data, start=0, end=int(asof) + 1):
            if not f.get("ok") or f["ts"] > asof:
                continue
            rows = [m for m in f["markets"] if m["series"] in ALL_SERIES]
            perps = {}
            for k, v in f["perps"].items():
                tk = v.get("ticker") or k[2:]
                perps[tk] = {"ref": v.get("ref"), "ref_ts": v.get("ref_ts"), "open": v.get("open"), "cs": v.get("cs")}
                if v.get("cs"):
                    self.cs[tk] = v["cs"]
            self.frames.append({"ts": f["ts"], "rows": rows, "perps": perps})
        self.fts = [f["ts"] for f in self.frames]
        self._series = {}
        self.tape = self._load_tape(data / "meta")
        self._derived_cache = {}
        self.cn = {}              # perp -> scaled candle arrays

    # ---- tape ----
    def _load_tape(self, meta):
        out = {}
        try:
            for tk, rows in json.load(open(meta / "perp_tape.json")).items():
                if tk.startswith("_"):
                    continue
                for r in rows:
                    if r[-1] is not None:
                        out.setdefault(tk, {})[float(r[0])] = r[-1]
        except (OSError, ValueError):
            pass
        for fp in sorted(glob.glob(str(meta / "perp_tape_archive" / "*.jsonl*"))):
            try:
                op = gzip.open if fp.endswith(".gz") else open
                with op(fp, "rt") as fh:
                    for line in fh:
                        try:
                            ts, d = json.loads(line)
                        except ValueError:
                            continue
                        for tk, v in d.items():
                            if v and v[-1] is not None:
                                out.setdefault(tk, {})[float(ts)] = v[-1]
            except OSError:
                continue
        res = {}
        for tk, d in out.items():
            ks = sorted(d)
            res[tk] = (np.array(ks), np.array([d[k] for k in ks]))
        return res

    # ---- candles ----
    def candles(self, tk):
        """-> dict of numpy arrays in underlying units: end, hi, lo, close (all candles), plus usable-point arrays."""
        if tk in self.cn:
            return self.cn[tk]
        cs = self.cs.get(tk)
        raw = self.raw_candles.get(tk)
        if not raw or not cs:
            self.cn[tk] = None
            return None
        a = np.array(raw, dtype=float)
        end, o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4]
        prev = np.concatenate([[np.nan], c[:-1]])
        frozen = (o == h) & (h == l) & (l == c) & (c == prev)
        d = {"end": end, "hi": h / cs, "lo": l / cs, "close": c / cs, "use": ~frozen}
        d["u_end"] = end[~frozen]
        d["u_px"] = (c / cs)[~frozen]
        self.cn[tk] = d
        return d

    def vol(self, tk, t):
        """Protocol section 3 vol. -> (vol or None, n points, age of last used candle in hours)."""
        d = self.candles(tk)
        if d is None:
            return None, 0, None
        e, px = d["u_end"], d["u_px"]
        j = int(np.searchsorted(e, t, side="right"))
        i = int(np.searchsorted(e, t - PROTOCOL["vol_days"] * 86400.0, side="right"))
        n = j - i
        if n < PROTOCOL["vol_min_points"]:
            return None, n, ((t - e[j - 1]) / 3600.0 if j > 0 else None)
        r = np.diff(np.log(px[i:j]))
        dts = np.diff(e[i:j])
        keep = dts > 0
        v = math.sqrt(float((r[keep] ** 2).sum()) / float(dts[keep].sum()) * YEAR_S)
        return v, n, (t - e[j - 1]) / 3600.0

    # ---- frame reference ages ----
    def ref_age(self, tk, fi):
        """(age seconds or None, derived flag, perp open flag, ref) for the perp at frame index fi."""
        p = self.frames[fi]["perps"].get(tk)
        if not p or p.get("ref") is None:
            return None, False, None, None
        t = self.frames[fi]["ts"]
        if p.get("ref_ts"):
            return t - p["ref_ts"], False, p.get("open"), p["ref"]
        key = (tk, fi)
        if key in self._derived_cache:
            return self._derived_cache[key] + (p.get("open"), p["ref"])
        age = None
        for j in range(fi - 1, -1, -1):
            q = self.frames[j]["perps"].get(tk)
            if q and q.get("ref") is not None and q["ref"] != p["ref"]:
                age = t - self.frames[j]["ts"]
                break
        self._derived_cache[key] = (age, True)
        return age, True, p.get("open"), p["ref"]

    # ---- extreme so far ----
    def seed(self, tk, ws, t, fi, kind):
        """Protocol section 2. -> dict(ok, reason, ext, n_candles, last_end, tail_src, tail_n)."""
        d = self.candles(tk)
        cs = self.cs.get(tk)
        if ws is None:
            return {"ok": False, "reason": "no_window_start"}
        if d is None:
            return {"ok": False, "reason": "no_candle"}
        first_start = d["end"][0] - 3600.0
        ws_hour = math.ceil(ws / 3600.0) * 3600.0
        if first_start > ws_hour:
            return {"ok": False, "reason": "candles_start"}
        m = (d["end"] - 3600.0 >= ws) & (d["end"] <= t)
        n = int(m.sum())
        if n == 0:
            return {"ok": False, "reason": "no_candle"}
        arr = d["hi"][m] if kind == "hi" else d["lo"][m]
        ext = float(arr.max() if kind == "hi" else arr.min())
        last_end = float(d["end"][m].max())
        # tail: tape ref ticks and frame refs in (last_end, t]
        pts = []
        src = "none"
        if tk in self.tape:
            tt, vv = self.tape[tk]
            i = int(np.searchsorted(tt, last_end, side="right"))
            j = int(np.searchsorted(tt, t, side="right"))
            if j > i:
                pts += list(zip(tt[i:j].tolist(), (vv[i:j] / cs).tolist()))
                src = "tape"
        fr = []
        for k in range(bisect.bisect_right(self.fts, last_end), fi + 1):
            p = self.frames[k]["perps"].get(tk)
            if p and p.get("ref") is not None:
                fr.append((self.frames[k]["ts"], p["ref"] / cs))
        if fr:
            pts += fr
            src = "tape+frames" if src == "tape" else "frames"
        # coverage of the tail
        times = sorted([last_end] + [x[0] for x in pts] + [t])
        gap = max(b - a for a, b in zip(times, times[1:])) if len(times) > 1 else 0.0
        if gap > PROTOCOL["tail_max_gap_s"]:
            return {"ok": False, "reason": "tail_gap", "n_candles": n, "last_end": last_end}
        if pts:
            vals = [x[1] for x in pts]
            ext = max(ext, max(vals)) if kind == "hi" else min(ext, min(vals))
        return {"ok": True, "reason": "", "ext": ext, "n_candles": n, "last_end": last_end, "tail_src": src, "tail_n": len(pts)}


# ------------------------------------------------------------------ sampling and rows
def pick_frame(D, close, h):
    """-> (status, frame index, target ts). status in ok / future / stale / missing."""
    target = close - h * 3600.0
    if target > D.asof:
        return "future", None, target
    i = bisect.bisect_right(D.fts, target) - 1
    if i < 0:
        return "missing", None, target
    if target - D.fts[i] > PROTOCOL["max_stale_s"]:
        return "stale", i, target
    return "ok", i, target


def build_rows(D, close, h, fi, event, rung_ids=None, close_override=None):
    """All rung rows of `event` present in frame fi at horizon h. close_override moves the close (rehearsal)."""
    f = D.frames[fi]
    t = f["ts"]
    out = []
    for m in f["rows"]:
        if m.get("event") != event:
            continue
        ser = m["series"]
        yb, ya = m.get("yb"), m.get("ya")
        row = {"id": m["id"], "event": event, "series": ser, "und": UNDERLYING.get(ser), "h": h, "t": t,
               "frame_age_min": None, "yb": yb, "ya": ya, "close": close, "flags": []}
        st = m.get("strike") or {}
        if ser in NO_MODEL:
            row["model_ok"] = False
            row["flags"].append("no_model")
        else:
            tk, kind, daily = FAM[ser]
            B = st.get("floor") if kind == "hi" else st.get("cap")
            row.update({"perp": tk, "kind": kind, "B": B})
            if B is None or B <= 0:
                row["model_ok"] = False
                row["flags"].append("no_strike")
            else:
                rule = D.rules.get(m["id"])
                ws, wsrc = window_start(rule, m.get("open"))
                row.update({"ws": ws, "ws_src": wsrc})
                age, derived, op, ref = D.ref_age(tk, fi)
                cs = D.cs.get(tk)
                row.update({"ref_age_s": age, "ref_derived": derived, "perp_open": op})
                vol, npts, vage = D.vol(tk, t)
                row.update({"vol": vol, "vol_pts": npts, "vol_lag_h": vage})
                S = ref / cs if (ref is not None and cs) else None
                row["S"] = S
                seed = D.seed(tk, ws, t, fi, kind) if S is not None else {"ok": False, "reason": "no_ref"}
                row["seed"] = {k: v for k, v in seed.items() if k != "ext"}
                row["unseeded"] = not seed["ok"]
                if seed["ok"]:
                    row["ext"] = seed["ext"]
                    row["touched"] = (seed["ext"] >= B) if kind == "hi" else (seed["ext"] <= B)
                else:
                    row["touched"] = False
                if op == 0:
                    row["flags"].append("closed_perp")
                if op == 1 and (age is None or age > PROTOCOL["stale_ref_s"]):
                    row["flags"].append("stale_ref")
                if S is None:
                    row["flags"].append("no_ref")
                if vol is None:
                    row["flags"].append("no_vol")
                T = (close - t) / YEAR_S
                row["T_days"] = (close - t) / 86400.0
                if S is not None and vol is not None and T > 0:
                    shift = PROTOCOL["bgk"] * vol * math.sqrt(1.0 / 365.0) if daily else 0.0
                    if row["touched"]:
                        row["p"] = row["p_lo"] = row["p_hi"] = 1.0
                    else:
                        row["p"] = reflect(S, B, T, vol, kind, shift)
                        row["p_lo"] = reflect(S, B, T, vol * PROTOCOL["vol_bracket"][0], kind, shift)
                        row["p_hi"] = reflect(S, B, T, vol * PROTOCOL["vol_bracket"][1], kind, shift)
                    row["model_ok"] = row["p"] is not None
                else:
                    row["model_ok"] = False
        # market price
        if yb is not None and ya is not None:
            if yb <= ya:
                row["mid"] = 0.5 * (yb + ya)
                row["sided"] = "two"
            else:
                row["mid"] = None
                row["sided"] = "crossed"
        elif ya is not None:
            row["mid"], row["sided"] = ya, "ask_only"
        elif yb is not None:
            row["mid"], row["sided"] = yb, "bid_only"
        else:
            row["mid"], row["sided"] = None, "none"
        out.append(row)
    return out


def classify(r):
    """One stratum label per row (protocol sections 4-5). The first matching label wins."""
    if "no_model" in r["flags"] or "no_strike" in r["flags"]:
        return "no_model"
    if r["sided"] == "crossed" or r["mid"] is None:
        return "crossed"
    if "no_ref" in r["flags"] or "no_vol" in r["flags"] or not r["model_ok"]:
        return "no_vol"
    if r["unseeded"]:
        return "window_unseeded"
    if "stale_ref" in r["flags"]:
        return "stale_ref"
    if r["touched"]:
        return "touched"
    if r["sided"] != "two":
        return "one_sided"
    return "headline"


def events_in_frames(D):
    """event -> dict(series, close, ids set, first frame index)."""
    ev = {}
    for i, f in enumerate(D.frames):
        for m in f["rows"]:
            e = ev.setdefault(m["event"], {"series": m["series"], "close": m["close"], "ids": set(), "first": i})
            e["ids"].add(m["id"])
            e["close"] = max(e["close"], m["close"])
    return ev


def sample_event(D, event, info, close=None):
    """-> (list of rows, list of horizon statuses)."""
    close = info["close"] if close is None else close
    rows, stat = [], []
    for h in PROTOCOL["horizons_h"]:
        st, fi, target = pick_frame(D, close, h)
        n = 0
        if st == "ok":
            rr = build_rows(D, close, h, fi, event)
            for r in rr:
                r["frame_age_min"] = (target - D.frames[fi]["ts"]) / 60.0
                r["stratum"] = classify(r)
            rows += rr
            n = len(rr)
        stat.append({"h": h, "status": st, "target": target, "frame": D.frames[fi]["ts"] if fi is not None else None,
                     "n_rows": n})
    return rows, stat


# ------------------------------------------------------------------ statistics
def boot_ci(cl_sum, cl_n, B=None, seed=None, ci=None):
    """Cluster bootstrap of sum(cl_sum)/sum(cl_n) over clusters. -> (point, lo, hi)."""
    B = B or PROTOCOL["boot_n"]
    seed = PROTOCOL["boot_seed"] if seed is None else seed
    ci = ci or PROTOCOL["ci"]
    s, n = np.asarray(cl_sum, float), np.asarray(cl_n, float)
    if len(s) == 0 or n.sum() == 0:
        return (float("nan"),) * 3
    pt = s.sum() / n.sum()
    if len(s) == 1:
        return pt, float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(B, len(s)))
    den = n[idx].sum(1)
    est = np.where(den > 0, s[idx].sum(1) / np.where(den > 0, den, 1), np.nan)
    a = (1 - ci) / 2
    return pt, float(np.nanquantile(est, a)), float(np.nanquantile(est, 1 - a))


def by_cluster(rows, f):
    cl = {}
    for r in rows:
        v = f(r)
        if v is None:
            continue
        c = cl.setdefault(r["event"], [0.0, 0])
        c[0] += v
        c[1] += 1
    ks = sorted(cl)
    return [cl[k][0] for k in ks], [cl[k][1] for k in ks]


def pnl_row(r, y):
    """Net P&L of one contract for a clearing row, or None when the row does not clear (point estimate)."""
    d = r["p"] - r["mid"]
    if d > PROTOCOL["hurdle"] and r["ya"] is not None:
        return y - r["ya"] - fee(r["ya"]), "Y", (r["p_lo"] - r["mid"] > PROTOCOL["hurdle"])
    if d < -PROTOCOL["hurdle"] and r["yb"] is not None:
        c = 1.0 - r["yb"]
        return (1.0 - y) - c - fee(c), "N", (r["mid"] - r["p_hi"] > PROTOCOL["hurdle"])
    return None


def summarize(rows, label=""):
    """rows: scored headline-type rows with r['y']. -> dict of metrics."""
    if not rows:
        return {"label": label, "n": 0}
    bm = lambda r: (r["p"] - r["y"]) ** 2
    bk = lambda r: (r["mid"] - r["y"]) ** 2
    out = {"label": label, "n": len(rows), "events": len({r["event"] for r in rows})}
    out["brier_model"] = float(np.mean([bm(r) for r in rows]))
    out["brier_mid"] = float(np.mean([bk(r) for r in rows]))
    out["brier_lo"] = float(np.mean([(r["p_lo"] - r["y"]) ** 2 for r in rows]))
    out["brier_hi"] = float(np.mean([(r["p_hi"] - r["y"]) ** 2 for r in rows]))
    s, n = by_cluster(rows, lambda r: bm(r) - bk(r))
    out["d"], out["d_lo"], out["d_hi"] = boot_ci(s, n)
    out["bias_model"] = float(np.mean([r["p"] - r["y"] for r in rows]))
    out["bias_mid"] = float(np.mean([r["mid"] - r["y"] for r in rows]))
    out["model_minus_mid"] = float(np.mean([r["p"] - r["mid"] for r in rows]))
    ny = nn = nr = 0
    pn = []
    for r in rows:
        x = pnl_row(r, r["y"])
        if x:
            pn.append((r["event"], x[0], x[1], x[2]))
            ny += x[1] == "Y"
            nn += x[1] == "N"
            nr += bool(x[2])
    out["clear_yes_frac"], out["clear_no_frac"] = ny / len(rows), nn / len(rows)
    out["n_clear"], out["n_clear_yes"], out["n_clear_no"], out["n_robust"] = len(pn), ny, nn, nr
    out["pnl_sum"] = float(sum(x[1] for x in pn))
    out["pnl_mean"] = float(out["pnl_sum"] / len(pn)) if pn else None
    if pn:
        cl = {}
        for e, v, _, _ in pn:
            c = cl.setdefault(e, [0.0, 0])
            c[0] += v
            c[1] += 1
        ks = sorted(cl)
        _, lo, hi = boot_ci([cl[k][0] for k in ks], [cl[k][1] for k in ks])
        out["pnl_mean_lo"], out["pnl_mean_hi"] = lo, hi
        rb = [x for x in pn if x[3]]
        out["pnl_robust_sum"] = float(sum(x[1] for x in rb))
    return out


def binom_tail(n, k, p=0.5):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def evaluate(scored_rows, mkt_rows):
    """scored_rows: all rows of scored events with y set. -> results dict."""
    res = {"strata": {}, "per_horizon": [], "per_series": [], "per_und": []}
    for r in scored_rows:
        res["strata"][r["stratum"]] = res["strata"].get(r["stratum"], 0) + 1
    head = [r for r in scored_rows if r["stratum"] == "headline"]
    res["headline_pooled"] = summarize(head, "all horizons")
    for h in PROTOCOL["horizons_h"]:
        res["per_horizon"].append(summarize([r for r in head if r["h"] == h], "T-%dh" % h))
    res["head_open"] = summarize([r for r in head if "closed_perp" not in r["flags"]], "perp open at t")
    res["head_closed"] = summarize([r for r in head if "closed_perp" in r["flags"]], "perp closed at t")
    for s in sorted({r["series"] for r in head}):
        res["per_series"].append(summarize([r for r in head if r["series"] == s], s))
    for u in sorted({r["und"] for r in head}):
        res["per_und"].append(summarize([r for r in head if r["und"] == u], u))
    # secondary strata
    sec = {}
    for name in ("one_sided", "window_unseeded", "touched"):
        sec[name] = [r for r in scored_rows if r["stratum"] == name]
    res["secondary"] = {}
    for name in ("one_sided", "window_unseeded"):
        rr = [r for r in sec[name] if r.get("p") is not None]
        res["secondary"][name] = summarize(rr, name)
    t = sec["touched"]
    res["touched"] = {"n": len(t), "events": len({r["event"] for r in t}),
                      "yes_rate": float(np.mean([r["y"] for r in t])) if t else None,
                      "mean_mid": float(np.mean([r["mid"] for r in t if r["mid"] is not None])) if t else None,
                      "n_no": int(sum(1 for r in t if r["y"] == 0))}
    res["sensitivity"] = {"brier_lo": res["headline_pooled"].get("brier_lo"), "brier_hi": res["headline_pooled"].get("brier_hi")}
    # decision rule
    ev = {}
    for r in head:
        ev.setdefault(r["event"], []).append((r["p"] - r["y"]) ** 2 - (r["mid"] - r["y"]) ** 2)
    wins = sorted(e for e, v in ev.items() if np.mean(v) < 0)
    nE = len(ev)
    hp = res["headline_pooled"]
    res["decision"] = {
        "events_with_headline_rows": nE, "events_model_beats_mid": len(wins), "beating_events": wins,
        "underlyings": len({r["und"] for r in head}),
        "coin_flip_p_wins_ge_min": binom_tail(nE, PROTOCOL["min_events"]) if nE else None,
        "n_clear": hp.get("n_clear", 0), "pnl_sum": hp.get("pnl_sum", 0.0),
    }
    if nE < PROTOCOL["min_events"]:
        v = "NOT SEATED (insufficient events, N=%d < %d)" % (nE, PROTOCOL["min_events"])
    elif len(wins) >= PROTOCOL["min_events"] and hp.get("n_clear", 0) >= 1 and hp.get("pnl_sum", 0.0) > 0:
        v = "SEAT"
    else:
        why = []
        if len(wins) < PROTOCOL["min_events"]:
            why.append("model beats the mid on %d events < %d" % (len(wins), PROTOCOL["min_events"]))
        if hp.get("n_clear", 0) < 1:
            why.append("no clearing rows")
        elif hp.get("pnl_sum", 0.0) <= 0:
            why.append("clearing rows net P&L %.3f <= 0" % hp["pnl_sum"])
        v = "NOT SEATED (%s)" % "; ".join(why)
    res["verdict"] = v
    # market-only Brier for series with no model
    nm = [r for r in scored_rows if r["stratum"] == "no_model" and r["sided"] == "two"]
    res["market_only"] = {"n": len(nm), "brier_mid": float(np.mean([(r["mid"] - r["y"]) ** 2 for r in nm])) if nm else None,
                          "events": len({r["event"] for r in nm}), "by_series": {}}
    for s in sorted({r["series"] for r in nm}):
        x = [r for r in nm if r["series"] == s]
        res["market_only"]["by_series"][s] = {"n": len(x), "brier_mid": float(np.mean([(r["mid"] - r["y"]) ** 2 for r in x]))}
    return res


# ------------------------------------------------------------------ outcomes
def norm_outcome(v):
    """panel.outcomes values are [yes_payout, settle_ts] (history entries may be bare numbers). -> (y, settle ts or None)."""
    if isinstance(v, (list, tuple)):
        return v[0], (v[1] if len(v) > 1 else None)
    if isinstance(v, dict):
        return v.get("res", v.get("y")), v.get("ts")
    return v, None


def settled_events(D, evs, outcomes, asof=None):
    """Events whose every rung id has a binary outcome (settled at or before asof). -> {event: {id: y}}, skipped, non-binary."""
    ok, skipped, nonbin = {}, 0, 0
    for e, info in evs.items():
        ys = {}
        complete = True
        for i in info["ids"]:
            if i not in outcomes:
                complete = False
                break
            y, ts = norm_outcome(outcomes[i])
            if y is None or (asof is not None and ts is not None and ts > asof):
                complete = False
                break
            ys[i] = y
        if not complete:
            skipped += 1
        elif all(v in (0, 1) for v in ys.values()):
            ok[e] = {k: int(v) for k, v in ys.items()}
        else:
            nonbin += 1
    return ok, skipped, nonbin


def pseudo_outcomes(D, evs, pseudo_close):
    """PLUMBING ONLY: YES iff a perp candle inside the window (start >= ws, end <= pseudo_close) crossed the barrier.
    Defined only for seeded model rungs (ids with a perp, candles reaching ws)."""
    out = {}
    skipped = 0
    # one representative market row per id
    meta = {}
    for f in D.frames:
        for m in f["rows"]:
            meta.setdefault(m["id"], m)
    for e, info in evs.items():
        ys = {}
        good = True
        for i in info["ids"]:
            m = meta[i]
            ser = m["series"]
            if ser in NO_MODEL:
                good = False
                break
            tk, kind, daily = FAM[ser]
            st = m.get("strike") or {}
            B = st.get("floor") if kind == "hi" else st.get("cap")
            ws, _ = window_start(D.rules.get(i), m.get("open"))
            d = D.candles(tk)
            if d is None or ws is None or B is None or d["end"][0] - 3600.0 > math.ceil(ws / 3600.0) * 3600.0:
                good = False
                break
            msk = (d["end"] - 3600.0 >= ws) & (d["end"] <= pseudo_close)
            if not msk.any():
                good = False
                break
            ys[i] = int(bool((d["hi"][msk] >= B).any())) if kind == "hi" else int(bool((d["lo"][msk] <= B).any()))
        if good:
            out.update(ys)
        else:
            skipped += 1
    return out, skipped


def run_score(D, evs, outcomes, asof, close_override=None):
    """Sample every event, keep those whose sampled rungs ALL have a binary outcome (settled by asof), evaluate.
    -> (results, scored rows, {event: {id: y}}, number of events skipped)."""
    rows_by_event = {}
    for e, info in evs.items():
        rr, _ = sample_event(D, e, info, close_override)
        if rr:
            rows_by_event[e] = rr
    sampled = {e: {"ids": {r["id"] for r in rr}} for e, rr in rows_by_event.items()}
    settled, skipped, nonbin = settled_events(D, sampled, outcomes, asof)
    skipped += len(evs) - len(sampled)          # events with no sampled row at any horizon
    rows = []
    for e, ys in sorted(settled.items()):
        for r in rows_by_event[e]:
            r["y"] = ys[r["id"]]
            rows.append(r)
    return evaluate(rows, None), rows, settled, skipped


# ------------------------------------------------------------------ printing
def fmt(x, nd=4):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%.*f" % (nd, x))


def md_table(head, rows):
    s = "| " + " | ".join(head) + " |\n|" + "|".join(["---"] * len(head)) + "|\n"
    for r in rows:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def sum_row(m):
    if not m.get("n"):
        return [m["label"], 0, 0] + ["-"] * 10
    return [m["label"], m["n"], m["events"], fmt(m["brier_model"]), fmt(m["brier_mid"]),
            "%s [%s, %s]" % (fmt(m["d"]), fmt(m["d_lo"]), fmt(m["d_hi"])),
            "%s / %s / %s" % (fmt(m["bias_model"], 3), fmt(m["bias_mid"], 3), fmt(m["model_minus_mid"], 3)),
            "%d (%dY/%dN) %.1f%%" % (m["n_clear"], m["n_clear_yes"], m["n_clear_no"], 100 * (m["clear_yes_frac"] + m["clear_no_frac"])),
            m["n_robust"], fmt(m["pnl_sum"], 3), fmt(m["pnl_mean"], 4) if m["pnl_mean"] is not None else "-",
            ("[%s, %s]" % (fmt(m.get("pnl_mean_lo"), 4), fmt(m.get("pnl_mean_hi"), 4))) if m.get("pnl_mean_lo") is not None else "-",
            "%s/%s" % (fmt(m["brier_lo"]), fmt(m["brier_hi"]))]


SUM_HEAD = ["slice", "rows", "events", "Brier model", "Brier mid", "d = model-mid [90% CI]", "bias model/mid/(model-mid)",
            "clearing rows (frac of rows)", "robust", "net P&L sum", "mean/row", "mean 90% CI", "Brier @0.75/1.25 vol"]


def render_results(res, meta, title):
    L = ["# %s" % title, "", "protocol sha256 `%s`; scorer `%s`; asof %s; settled events scored %d, skipped (unsettled) %d%s" % (
        meta["protocol_sha"], meta["scorer_sha"][:12], iso(meta["asof"]), meta["n_scored"], meta["n_skipped"],
        ("; " + meta["note"]) if meta.get("note") else ""), ""]
    if meta.get("note") and "PSEUDO" in meta["note"]:
        L.append("**NO VERDICT: rehearsal on pseudo outcomes (plumbing only). The rule's output below is not a result.**")
    else:
        L.append("**VERDICT: %s**" % res["verdict"])
    d = res["decision"]
    L.append("")
    L.append("Events with headline rows %d (%d underlyings); model beats the mid on %d; clearing rows %d, net P&L sum %s; chance a "
             "coin-flip model gets >= %d wins on this N: %s." % (d["events_with_headline_rows"], d["underlyings"], d["events_model_beats_mid"],
                                                              d["n_clear"], fmt(d["pnl_sum"], 3), PROTOCOL["min_events"], fmt(d["coin_flip_p_wins_ge_min"], 3)))
    L += ["", "## Headline (two-sided, seeded, fresh reference, not yet touched)", ""]
    sums = [res["headline_pooled"]] + res["per_horizon"] + [res["head_open"], res["head_closed"]]
    L.append(md_table(SUM_HEAD, [sum_row(m) for m in sums]))
    L += ["## By series", "", md_table(SUM_HEAD, [sum_row(m) for m in res["per_series"]])]
    L += ["## By underlying", "", md_table(SUM_HEAD, [sum_row(m) for m in res["per_und"]])]
    L += ["## Row strata (all scored events)", "", md_table(["stratum", "rows"], sorted(res["strata"].items()))]
    t = res["touched"]
    L += ["## Touched rows (perp record already crossed the barrier; model = 1)", "",
          "rows %d, events %d, share that resolved YES %s, rows that resolved NO (perp-vs-venue basis events) %d, mean market mid %s" % (
              t["n"], t["events"], fmt(t["yes_rate"], 3), t["n_no"], fmt(t["mean_mid"], 3)), ""]
    L += ["## Secondary strata (never in the decision)", "",
          md_table(SUM_HEAD, [sum_row(res["secondary"]["one_sided"]), sum_row(res["secondary"]["window_unseeded"])]),
          "(one_sided uses the quoted bound as the market price; window_unseeded is a forward-only model value)", ""]
    mo = res["market_only"]
    L += ["## Series with no model (market mid vs outcome only)", "", "rows %d, events %d, Brier of the mid %s; by series %s" % (
        mo["n"], mo["events"], fmt(mo["brier_mid"]), json.dumps(mo["by_series"])), ""]
    return "\n".join(L)


def print_dry(D, evs, pseudo_close=None):
    def block(title, close_of):
        print("\n" + title)
        hdr = "%-14s %-26s %-6s %-17s %-8s %5s %5s %5s %5s %5s %5s %5s %5s %5s" % (
            "series", "event", "T-h", "frame (age min)", "status", "rows", "2sid", "unsd", "stale", "novol", "touch", "closd", "hdln", "1sid")
        print(hdr)
        tot = {}
        for e in sorted(evs, key=lambda k: (evs[k]["series"], k)):
            info = evs[e]
            close = close_of(info)
            rows, stat = sample_event(D, e, info, close)
            for s in stat:
                rr = [r for r in rows if r["h"] == s["h"]]
                two = sum(1 for r in rr if r["sided"] == "two")
                c = lambda lab: sum(1 for r in rr if r["stratum"] == lab)
                closed = sum(1 for r in rr if "closed_perp" in r["flags"])
                fa = ("%s (%d)" % (iso(s["frame"]), round((s["target"] - s["frame"]) / 60))) if s["frame"] else "-"
                print("%-14s %-26s %-6s %-17s %-8s %5d %5d %5d %5d %5d %5d %5d %5d %5d" % (
                    info["series"], e[2:], "T-%d" % s["h"], fa, s["status"], len(rr), two, c("window_unseeded"), c("stale_ref"),
                    c("no_vol"), c("touched"), closed, c("headline"), c("one_sided")))
                for k, v in (("rows", len(rr)), ("two", two), ("unsd", c("window_unseeded")), ("stale", c("stale_ref")),
                             ("novol", c("no_vol")), ("nomodel", c("no_model")), ("touched", c("touched")), ("headline", c("headline")),
                             ("onesided", c("one_sided")), ("closed_perp", closed)):
                    tot[(info["series"], s["h"], k)] = tot.get((info["series"], s["h"], k), 0) + v
                tot[(info["series"], s["h"], "ok_frame")] = tot.get((info["series"], s["h"], "ok_frame"), 0) + (s["status"] == "ok")
                tot[(info["series"], s["h"], "events")] = tot.get((info["series"], s["h"], "events"), 0) + 1
        print("\n  per series x horizon: events with a usable frame / events; rows / two-sided / unseeded / stale_ref / no_vol / no_model / touched / headline")
        for ser in sorted({k[0] for k in tot}):
            line = []
            for h in PROTOCOL["horizons_h"]:
                g = lambda k: tot.get((ser, h, k), 0)
                line.append("T-%d: %d/%d fr, r%d t%d u%d s%d v%d n%d x%d H%d" % (h, g("ok_frame"), g("events"), g("rows"), g("two"), g("unsd"),
                                                                              g("stale"), g("novol"), g("nomodel"), g("touched"), g("headline")))
            print("  %-14s %s" % (ser, " | ".join(line)))

    print("\nA. REAL CLOSES: horizon status per event ('future' = that frame is not recorded yet; rows = rung rows in the sampled frame)")
    print("%-26s %-12s %s" % ("event", "close", "  ".join("T-%-2dh" % h for h in PROTOCOL["horizons_h"])))
    cnt = {}
    for e in sorted(evs, key=lambda k: (evs[k]["series"], k)):
        info = evs[e]
        _, stat = sample_event(D, e, info, info["close"])
        for s_ in stat:
            cnt[s_["status"]] = cnt.get(s_["status"], 0) + 1
        print("%-26s %-12s %s" % (e[2:], iso(info["close"]), "  ".join("%s/%d" % (s_["status"], s_["n_rows"]) for s_ in stat)))
    print("horizon statuses over all events: %s" % json.dumps(cnt, sort_keys=True))
    if pseudo_close:
        block("B. REHEARSAL: every event's close moved to %s (same code, recorded frames; not a score)" % iso(pseudo_close),
              lambda info: pseudo_close)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--score", action="store_true")
    g.add_argument("--rehearsal-score", action="store_true")
    ap.add_argument("--asof", type=float, default=None, help="unix seconds; frames and outcomes after it are ignored (default now)")
    ap.add_argument("--pseudo-close", type=float, default=None, help="unix seconds for the rehearsal close (default: last frame + 1h; "
                    "rehearsal-score default 2026-12-24 12:00Z)")
    ap.add_argument("--candles", default=None, help="path of a frozen copy of perp_candles.json (default data/cache)")
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--json", action="store_true", help="dry-run: also print the raw row dump count")
    a = ap.parse_args()
    t0 = time.time()
    asof = a.asof if a.asof is not None else time.time()
    D = Data(ROOT, asof, a.candles)
    evs = events_in_frames(D)
    print("frames %d (%s .. %s), events %d, candle cache fetched %s, tape perps %d" % (
        len(D.frames), iso(D.fts[0]), iso(D.fts[-1]), len(evs), iso(D.candles_ts) if D.candles_ts else "?", len(D.tape)))
    if a.dry_run:
        pc = a.pseudo_close or (D.fts[-1] + 3600.0)
        print_dry(D, evs, pc)
        print("\nelapsed %.1fs" % (time.time() - t0))
        return 0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    reh = a.rehearsal_score
    pseudo_close = None
    if reh:
        pseudo_close = a.pseudo_close or dt.datetime(2026, 12, 24, 12, 0, tzinfo=dt.timezone.utc).timestamp()
        outcomes, _ = pseudo_outcomes(D, evs, pseudo_close)
        use_asof = None
    else:
        outcomes = D.panel.outcomes(ROOT / "data")
        use_asof = asof
    res, rows, settled, skipped = run_score(D, evs, outcomes, use_asof, pseudo_close)
    meta = {"protocol_sha": hashlib.sha256(open(HERE / "PROTOCOL_extrema.md", "rb").read()).hexdigest(),
            "scorer_sha": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "asof": asof, "n_scored": len(settled),
            "n_skipped": skipped, "note": ("PSEUDO outcomes from perp candles, close moved to %s: PLUMBING ONLY, not venue results" % iso(pseudo_close)) if reh else ""}
    title = "REHEARSAL (pseudo outcomes) - extrema scorer plumbing" if reh else "P5 running-extrema scorer - venue outcomes"
    md = render_results(res, meta, title)
    print(md)
    stem = "results_rehearsal" if reh else "results_extrema"
    slim = [{k: v for k, v in r.items() if k not in ("seed",)} for r in rows]
    json.dump({"meta": meta, "protocol": PROTOCOL, "results": res, "scored_events": sorted(settled), "rows": slim},
              open(out / (stem + ".json"), "w"), indent=1, default=lambda o: None if o != o else str(o))
    open(out / (stem + ".md"), "w").write(md + "\n")
    print("\nwrote %s/%s.json and .md; elapsed %.1fs" % (out, stem, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
