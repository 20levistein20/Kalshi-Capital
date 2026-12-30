#!/usr/bin/env python3
"""P7 KXEIACRUDEW history study: shared READ-ONLY loader (quant P7, 2026-12-30). Pre-registration: research/notes/p7-eia-history-2026-12-30.md.

Reads data/ only through engine.panel (frames, history_frames, outcomes, prints, history_markets) and the desk's EIA series file.
No network, no clock, no random numbers: the same ledger prints the same text.

SOURCES (stated wherever a number is shown):
  'hist' = Kalshi's hourly candle frames (panel.history_frames): yb/ya are the CLOSING best bid and ask of that hour, sizes are 0.
  'rec'  = the engine's recorded frames (panel.frames(fine=True)): 30-minute frames, near-close frames every ~2 min, DISPLAYED sizes.
PRINT RULE: panel.prints()['v'] > 5000 is thousand barrels -> /1000 (asserted: fires for exactly the events closing before 2026-09-16).
"""
import collections
import datetime
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import panel  # noqa: E402
from p7_scorekit_eia1230 import fit as ladder_fit  # noqa: E402  (the 12-26 freeze script's own grid fit)

DATA = ROOT / "data"
SERIES = "KXEIACRUDEW"
FILE = ROOT / "research/notes/inventory-eia-wcestus1-weekly-2016-2026.txt"
HORIZONS = (168, 72, 24, 6, 2)
MAX_SPREAD_FIT = 0.12
MIN_RUNGS = 4
UNIT_CUTOFF = datetime.datetime(2026, 9, 16, tzinfo=datetime.timezone.utc).timestamp()


def utc(ts, fmt="%m-%d %H:%MZ"):
    return "n/a" if ts is None else datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(fmt)


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def strike_of(mid):
    tail = mid.rsplit("-", 1)[1]
    return float(tail[1:] if tail.startswith("T") else tail)


def read_series_file():
    """{week-ending date: value in thousand barrels} from the desk's EIA series file (current series, NOT first prints)."""
    out = {}
    for ln in FILE.read_text(encoding="utf-8").splitlines():
        if ln.startswith("#") or not ln.strip():
            continue
        m = re.match(r"(\d{4})-(\w{3}): (.*)", ln.strip())
        y = int(m.group(1))
        for d, v in re.findall(r"(\d\d/\d\d) (\d+)", m.group(3)):
            mo, dd = map(int, d.split("/"))
            out[datetime.date(y, mo, dd)] = int(v)
    return out


def norm_print(v):
    """Thousand barrels -> million barrels. RULE: v > 5000 is thousand barrels."""
    return v / 1000.0 if v > 5000 else v


class Week:
    """One event. frames: {ts: {strike: row dict}} per source; sorted ts lists in .ts[src]."""

    def __init__(self, ev):
        self.ev = ev
        self.label = ev.split("-")[1]
        self.frames = {"hist": {}, "rec": {}}
        self.close = self.exp = None
        self.print_ledger = None
        self.print_raw = None
        self.print_file = None
        self.print_M = None            # the print used in the MAIN set (ledger only)
        self.print_all = None          # the print used in the SENSITIVITY set (ledger, else file when inside the bracket)
        self.print_src = None
        self.res = {}                  # strike -> yes payout
        self.settle_ts = None
        self.week_end = None
        self.bracket = (None, None)
        self.notes = []
        self.delayed = False           # settle_ts - close > 12 h: the release came a day after the ladder's close field

    @property
    def sources(self):
        return [s for s in ("hist", "rec") if self.frames[s]]

    def ttc(self, ts):
        return (self.close - ts) / 3600.0


def load(want_rec=True):
    prints = panel.prints(DATA)
    outcomes = panel.outcomes(DATA)
    hm = panel.history_markets(DATA)
    weeks = {}

    def get(ev):
        if ev not in weeks:
            weeks[ev] = Week(ev)
        return weeks[ev]

    # static fields from the history markets
    for mid, r in hm.items():
        m = r["m"]
        if m.get("series") == SERIES:
            w = get(m["event"])
            w.close = w.close or m.get("close")
            w.exp = w.exp or m.get("exp")
    for mid, v in outcomes.items():
        if mid.startswith("K:" + SERIES + "-"):
            w = get(mid.rsplit("-", 1)[0])
            w.res[strike_of(mid)] = int(round(v[0]))
            w.settle_ts = max(w.settle_ts or 0.0, v[1])

    def take(fr, src):
        ts = fr["ts"]
        for m in fr["markets"]:
            if m.get("series") != SERIES:
                continue
            w = get(m["event"])
            if m.get("close"):
                w.close = w.close or m["close"]
            if m.get("exp"):
                w.exp = w.exp or m["exp"]
            if (m.get("strike") or {}).get("type", "greater") != "greater":
                continue
            k = strike_of(m["id"])
            w.frames[src].setdefault(ts, {})[k] = dict(
                yb=m.get("yb"), ya=m.get("ya"), ybs=m.get("ybs") or 0.0, yas=m.get("yas") or 0.0,
                vol=m.get("vol"), volh=m.get("volh"), last=m.get("last"))

    for fr in panel.history_frames(DATA):
        take(fr, "hist")
    if want_rec:
        for fr in panel.frames(DATA, fine=True):
            if fr.get("ts") is not None and fr.get("ok", True):
                take(fr, "rec")
    series_file = read_series_file()
    ordered = sorted(weeks.values(), key=lambda w: w.close)
    for w in ordered:
        w.delayed = bool(w.settle_ts and w.close and w.settle_ts - w.close > 12 * 3600)
        d = datetime.datetime.strptime(w.label, "%y%b%d").date()
        w.week_end = d - datetime.timedelta(days=5)
        hi = [k for k, r in w.res.items() if r == 1]
        lo = [k for k, r in w.res.items() if r == 0]
        w.bracket = (max(hi) if hi else None, min(lo) if lo else None)
        p = prints.get(w.ev)
        if p and p.get("v") is not None:
            w.print_raw = p["v"]
            w.print_ledger = norm_print(p["v"])
            before = w.close < UNIT_CUTOFF
            if (p["v"] > 5000) != before:
                w.notes.append("!!! unit rule disagrees with the date rule")
        fv = series_file.get(w.week_end)
        w.print_file = None if fv is None else round(fv / 1000.0, 1)

        def inside(x):
            return x is not None and (w.bracket[0] is None or x > w.bracket[0]) and (w.bracket[1] is None or x <= w.bracket[1])

        if w.print_ledger is not None:
            if inside(w.print_ledger):
                w.print_M = w.print_all = w.print_ledger
                w.print_src = "ledger"
            else:
                w.notes.append(f"ledger print {w.print_ledger} outside rung bracket {w.bracket}: week dropped")
        elif inside(w.print_file):
            w.print_all = w.print_file
            w.print_src = "file"
        elif w.print_file is not None:
            w.notes.append(f"file value {w.print_file} outside rung bracket {w.bracket}: week dropped")
    return ordered, series_file, prints


def usable(rows, max_spread=None):
    """[(strike, mid, spread)] of rungs with both sides quoted and spread <= max_spread (default MAX_SPREAD_FIT, 0.12 pre-registered)."""
    max_spread = MAX_SPREAD_FIT if max_spread is None else max_spread
    out = []
    for k, r in sorted(rows.items()):
        if r["yb"] is None or r["ya"] is None or not 0.0 < r["yb"] <= r["ya"] < 1.0 + 1e-9:
            continue
        sp = r["ya"] - r["yb"]
        if sp <= max_spread + 1e-9:
            out.append((k, (r["yb"] + r["ya"]) / 2.0, sp))
    return out


def pick(w, src, h):
    """Newest frame of `src` with ts <= close - h*3600 and time to close < h+1 (the pre-registered rule; h=0 gives the last frame at or
    before the close, within 1 h). Returns (ts, rows) or None."""
    fr = w.frames[src]
    if not fr:
        return None
    cand = [t for t in fr if t <= w.close - h * 3600 + 1e-6]
    if not cand:
        return None
    t = max(cand)
    if w.ttc(t) >= h + 1.0:
        return None
    return t, fr[t]


def fit_at(w, src, h):
    """dict(ts, ttc, n, mu, sd, rss, med_spread) or None (no frame, or fewer than 4 usable rungs)."""
    p = pick(w, src, h)
    if p is None:
        return None
    t, rows = p
    u = usable(rows)
    if len(u) < MIN_RUNGS:
        return None
    e, mu, sd = ladder_fit([(k, m) for k, m, _ in u])
    sps = sorted(s for _, _, s in u)
    return dict(ts=t, ttc=w.ttc(t), n=len(u), mu=mu, sd=sd, rss=e, med_spread=sps[len(sps) // 2], src=src)


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def sdev(xs):
    n = len(xs)
    if n < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def tstat(xs):
    n = len(xs)
    s = sdev(xs)
    if n < 3 or not s:
        return None
    return mean(xs) / (s / math.sqrt(n))


def fmt(x, f="{:+.2f}"):
    return "n/a" if x is None else f.format(x)
