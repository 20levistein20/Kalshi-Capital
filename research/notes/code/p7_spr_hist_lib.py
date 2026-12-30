"""P7 KXSPRLVL history study: shared data layer (stdlib, deterministic, read-only, no network).
Pre-registration: research/notes/p7-spr-history-2026-12-30.md (block hashed in p7_spr_hist_prereg.sha256).
Reads the ledger only through engine.panel (data/ is never written). Units: million bbl; panel print values > 5000 are
thousand bbl (26NOV18 = 276361.0) and are divided by 1000.
"""
import csv
import datetime as dt
import hashlib
import math
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
NOTE = ROOT / "research" / "notes" / "p7-spr-history-2026-12-30.md"
CSV = ROOT / "research" / "notes" / "storage-314-spr-weekly-2026.csv"
HORIZONS = (168, 72, 24, 6)
RULES = ("R1", "R2", "R3")
SERIES = "KXSPRLVL"
TOL_H = 3.0
S_FLOOR, S_DEFAULT, S_WIN, S_MIN = 0.35, 0.8, 12, 6
EDGE_MIN = 0.02


def prereg_hash():
    t = NOTE.read_text(encoding="utf-8")
    a = t.index("<!-- PREREG START -->")
    b = t.index("<!-- PREREG END -->") + len("<!-- PREREG END -->")
    return hashlib.sha256(t[a:b].encode()).hexdigest()


def check_prereg():
    want = (HERE / "p7_spr_hist_prereg.sha256").read_text().split()[0]
    got = prereg_hash()
    print(f"prereg block sha256 {got} {'MATCHES the frozen hash' if got == want else 'DIFFERS from the frozen hash ' + want}")
    return got == want


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def fee(p):
    return 0.07 * p * (1.0 - p)


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def event_date(ev):
    m = re.match(r"K:KXSPRLVL-(\d\d)([A-Z]{3})(\d\d)$", ev)
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def floor_of(mid):
    m = re.search(r"-T(\d+(?:\.\d+)?)$", mid)
    return float(m.group(1)) if m else None


def norm_print(v):
    if v is None:
        return None
    return v / 1000.0 if v > 5000 else float(v)


class Study:
    def __init__(self, fill="csv", verbose=True):
        self.fill = fill
        D = str(DATA)
        self.prints = panel.prints(D)
        self.hm = panel.history_markets(D)
        outc = panel.outcomes(D)
        # rung results per event
        self.res = defaultdict(dict)   # event -> {floor: 0/1}
        self.close = {}
        for mid, v in outc.items():
            if f"-{SERIES}-" in mid or mid.startswith(f"K:{SERIES}-"):
                ev = "-".join(mid.split("-")[:2])
                fl = floor_of(mid)
                if fl is None or not isinstance(v, (list, tuple)) or v[0] not in (0.0, 1.0):
                    continue
                self.res[ev][fl] = int(v[0])
        for mid, r in self.hm.items():
            m = r["m"]
            if m.get("series") == SERIES and m.get("event"):
                c = m.get("close")
                if c and (m["event"] not in self.close or c < self.close[m["event"]]):
                    self.close[m["event"]] = c
        self.quotes = defaultdict(list)   # event -> [(ts, src, {floor: rec})]
        self._load_frames(D)
        self._build_series(verbose)

    # ------------------------------------------------------------------ frames
    def _load_frames(self, D):
        start = 1783000000.0
        for src, it in (("hist", panel.history_frames(D, start=start)), ("rec", panel.frames(D, start=start))):
            for fr in it:
                if not fr.get("ok", True) or fr.get("ts") is None:
                    continue
                per = defaultdict(dict)
                for m in fr.get("markets") or []:
                    if m.get("series") != SERIES:
                        continue
                    fl = (m.get("strike") or {}).get("floor")
                    if fl is None:
                        continue
                    per[m["event"]][float(fl)] = {k: m.get(k) for k in ("yb", "ya", "ybs", "yas", "last")}
                    if m["event"] not in self.close and m.get("close"):
                        self.close[m["event"]] = m["close"]
                    elif m.get("close") and m["close"] < self.close.get(m["event"], 1e18):
                        self.close[m["event"]] = m["close"]
                for ev, rungs in per.items():
                    self.quotes[ev].append((fr["ts"], src, rungs))
        for ev in self.quotes:
            self.quotes[ev].sort(key=lambda x: x[0])

    # ------------------------------------------------------------------ print series
    def _bracket(self, ev):
        r = self.res.get(ev) or {}
        yes = [k for k, v in r.items() if v == 1]
        no = [k for k, v in r.items() if v == 0]
        lo = max(yes) if yes else None
        hi = min(no) if no else None
        return lo, hi

    def _build_series(self, verbose):
        raw = {}
        for row in csv.DictReader(open(CSV)):
            raw[dt.date.fromisoformat(row["week_ending"])] = float(row["spr_mbbl"])
        events = sorted({e for e in list(self.close) if e.startswith(f"K:{SERIES}-26")}, key=event_date)
        self.we_of = {e: event_date(e) - dt.timedelta(days=5) for e in events}
        ev_of_we = {w: e for e, w in self.we_of.items()}
        panel_p = {}
        for e in events:
            p = norm_print((self.prints.get(e) or {}).get("v"))
            if p is not None and e in ev_of_we.values() and self.we_of[e] >= dt.date(2025, 12, 1):
                panel_p[self.we_of[e]] = p
        self.audit = []
        ok = True
        for w, p in sorted(panel_p.items()):
            c = raw.get(w)
            if c is not None and abs(c - p) > 0.0501:
                ok = False
            self.audit.append((w, p, c))
        self.csv_vs_panel_ok = ok
        weeks = sorted(set(raw) | set(panel_p))
        for a, b in zip(weeks, weeks[1:]):
            assert (b - a).days == 7, ("weekly spacing broken", a, b)
        self.series = []   # [(we, L, src)]
        self.fill_log = []
        for w in weeks:
            ev = ev_of_we.get(w)
            if w in panel_p:
                L, src = panel_p[w], "panel"
            else:
                c = raw.get(w)
                lo, hi = self._bracket(ev) if ev else (None, None)
                inside = None
                if ev and (lo is not None or hi is not None):
                    inside = (lo is None or c > lo) and (hi is None or c <= hi)
                if self.fill == "bracket" and ev and lo is not None and hi is not None:
                    L, src = (lo + hi) / 2.0, "bracket-mid"
                else:
                    L, src = c, "csv"
                if ev:
                    self.fill_log.append((ev, w, c, lo, hi, inside, L, src))
            self.series.append((w, L, src))
        self.idx = {w: i for i, (w, _, _) in enumerate(self.series)}
        self.L = [x[1] for x in self.series]
        self.rel = []
        for w, _, _ in self.series:
            ev = ev_of_we.get(w)
            if ev in self.close:
                c = self.close[ev]
            else:
                wed = dt.datetime.combine(w + dt.timedelta(days=5), dt.time(0), dt.timezone.utc)
                dst = dt.date(2026, 3, 8) <= w + dt.timedelta(days=5) < dt.date(2026, 11, 1)
                c = (wed + dt.timedelta(hours=14 if dst else 15, minutes=29)).timestamp()
            self.rel.append(c + 1800.0)
        self.events_q = [e for e in events if self.quotes.get(e) and self.we_of[e] in self.idx
                         and self.res.get(e)]
        self.events_q.sort(key=event_date)
        if verbose:
            print(f"series: {len(self.series)} weeks {self.series[0][0]}..{self.series[-1][0]}; "
                  f"panel prints {sum(1 for s in self.series if s[2]=='panel')}, csv {sum(1 for s in self.series if s[2]=='csv')}, "
                  f"bracket-mid {sum(1 for s in self.series if s[2]=='bracket-mid')}")

    # ------------------------------------------------------------------ forecast rules
    def draw(self, j):
        return self.L[j - 1] - self.L[j]

    def dhat(self, rule, m):
        n = {"R1": 1, "R2": 2, "R3": 4}[rule]
        if m - n < 0:
            return None
        return sum(self.draw(m - i) for i in range(n)) / n

    def fc(self, rule, m, k):
        d = self.dhat(rule, m)
        return None if d is None else self.L[m] - k * d

    def err(self, rule, j, k):
        m = j - k
        f = self.fc(rule, m, k) if m >= 4 else None
        return None if f is None else self.L[j] - f

    def sd_known(self, rule, m, k):
        es = [self.err(rule, j, k) for j in range(m - S_WIN + 1, m + 1)]
        es = [e for e in es if e is not None]
        if len(es) < S_MIN:
            return S_DEFAULT
        return max(S_FLOOR, st.stdev(es))

    def last_known(self, i, ts):
        """latest index m < i whose print is known at ts."""
        m = i - 1
        while m >= 0 and self.rel[m] > ts:
            m -= 1
        return m

    # ------------------------------------------------------------------ frames at a horizon
    def frame_at(self, ev, h):
        close = self.close[ev]
        target = close - h * 3600.0
        best = None
        for ts, src, rungs in self.quotes[ev]:
            if ts <= target + 1e-6:
                best = (ts, src, rungs)
            else:
                break
        if best is None or best[0] <= target - TOL_H * 3600.0:
            return None
        return best

    def rung_quotes(self, rungs):
        """{floor: dict(yb, ya, kind, q)} usable quotes. Present bid: 0 < yb < 1; present ask: 0 < ya < 1."""
        out = {}
        for fl, r in sorted(rungs.items()):
            yb, ya = r.get("yb"), r.get("ya")
            hb = yb is not None and 0.0 < yb < 1.0
            ha = ya is not None and 0.0 < ya < 1.0
            if hb and ha and ya - yb <= 0.10 + 1e-9:
                kind, q = "two", (yb + ya) / 2.0
            elif ha:
                kind, q = "ask", ya
            elif hb:
                kind, q = "bid", yb
            else:
                continue
            out[fl] = {"yb": yb if hb else None, "ya": ya if ha else None, "kind": kind, "q": q,
                       "ybs": r.get("ybs"), "yas": r.get("yas")}
        return out


def crossing(points, max_gap=2.0):
    """points [(K, q)] sorted by K; first adjacent pair with q_lo >= 0.5 > q_hi and gap <= max_gap: interpolated K at 0.5."""
    for (k0, q0), (k1, q1) in zip(points, points[1:]):
        if q0 >= 0.5 > q1 and (k1 - k0) <= max_gap + 1e-9:
            return k0 + (q0 - 0.5) / (q0 - q1) * (k1 - k0)
    return None


def bound_bracket(rq, max_width=3.0):
    """ADDED AFTER SEEING THE DATA (not in the pre-registration; counted in --tried). P(L > K) >= yb_K and <= ya_K.
    Kb = max K with yb_K >= 0.5 (the median is above Kb); Ka = min K with ya_K < 0.5 (the median is at or below Ka).
    Returns (Kb, Ka, midpoint or None); midpoint only if both exist, Ka > Kb and Ka - Kb <= max_width."""
    kb = [k for k, v in rq.items() if v["yb"] is not None and v["yb"] >= 0.5]
    ka = [k for k, v in rq.items() if v["ya"] is not None and v["ya"] < 0.5]
    Kb = max(kb) if kb else None
    Ka = min(ka) if ka else None
    mid = (Kb + Ka) / 2.0 if (Kb is not None and Ka is not None and Ka > Kb and Ka - Kb <= max_width) else None
    return Kb, Ka, mid


def envelope(points):
    """upper envelope for ask points: P(>K) is non-increasing in K, so U_K = min over K' <= K of ask_K'."""
    out, cur = [], 1.0
    for k, q in points:
        cur = min(cur, q)
        out.append((k, cur))
    return out


def fit_normal(points):
    """grid least squares of q on 1 - Phi((K-mu)/s); returns (mu, s, rmse)."""
    best = None
    ks = [k for k, _ in points]
    lo, hi = min(ks) - 3.0, max(ks) + 3.0
    mu = lo
    while mu <= hi + 1e-9:
        for s10 in range(5, 301, 5):
            s = s10 / 100.0
            sse = sum((q - (1.0 - phi((k - mu) / s))) ** 2 for k, q in points)
            if best is None or sse < best[0] - 1e-12:
                best = (sse, mu, s)
        mu += 0.02
    return best[1], best[2], math.sqrt(best[0] / len(points))


def sstat(xs):
    n = len(xs)
    if n == 0:
        return "n=0"
    mean = sum(xs) / n
    sd = st.stdev(xs) if n > 1 else float("nan")
    rmse = math.sqrt(sum(x * x for x in xs) / n)
    mae = sum(abs(x) for x in xs) / n
    t5 = sum(abs(x) > 0.5 for x in xs) / n
    t1 = sum(abs(x) > 1.0 for x in xs) / n
    return (f"n={n:3d} bias {mean:+.3f} sd {sd:.3f} RMSE {rmse:.3f} MAE {mae:.3f} "
            f"P(|e|>0.5) {t5*100:4.1f}% P(|e|>1.0) {t1*100:4.1f}%")
