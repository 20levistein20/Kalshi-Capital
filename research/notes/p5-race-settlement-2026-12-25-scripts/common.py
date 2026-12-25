"""Shared loaders for the P5 race settlement note (read-only on data/, imports the live bot and the real engine pieces)."""
import datetime as dt
import glob
import gzip
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from engine import perptape                      # noqa: E402
from engine.model import Obj                     # noqa: E402
from engine.runner import build_view             # noqa: E402
from engine.sdk import Context, History, realized_vol, YEAR_S   # noqa: E402
from strategies.p5_path.p5_touch_race import TouchRace          # noqa: E402

DATA = ROOT / "data"
RACE = "K:KXWTIHIT-30DEC272359-73V81-YES"
GOLD = "K:KXGOLDHIT-30DEC272359-3500V3850-YES"
SILV = "K:KXSILVERHIT-30DEC272359-40V45-YES"


def utc(t, fmt="%m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


def jl(p, default=None):
    try:
        return json.load(open(p))
    except Exception:
        return default


def frames():
    out = []
    for fn in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        d = json.load(gzip.open(fn))
        out.append(d)
    return out


def load_hist():
    tape = jl(DATA / "meta" / "perp_tape.json", {})
    bars = jl(DATA / "meta" / "perp_bars.json", {})
    candles = jl(DATA / "cache" / "perp_candles.json", {})
    return tape, bars, candles


def cfg():
    return jl(ROOT / "config" / "fund.json", {})


def make_ctx(snap, only_ids=None, hist=None, positions=None, cash=5000.0, size_mult=None):
    """A REAL engine.sdk.Context for one recorded frame, history cut at the frame time by PerpHistory(now=ts)."""
    c = cfg()
    tape, bars, candles = hist or load_hist()
    now = snap["ts"]
    s2 = dict(snap)
    if only_ids is not None:
        s2["markets"] = [m for m in snap["markets"] if m["id"] in only_ids]
    view = build_view(s2, {})
    view["perps"] = {pid: Obj(q) for pid, q in (snap.get("perps") or {}).items()}
    view["perp_hist"] = perptape.PerpHistory(tape, bars, candles, now=now,
                                             bar_s=float((c.get("perps") or {}).get("bar_minutes", 30)) * 60.0)
    acct = {"cash": cash, "pos": positions or {}, "orders": [], "mem": {}, "watch": []}
    ctx = Context(now=now, tick=0, bot="P5-02", pod="P5", cfg=c, acct=acct, equity=cash, view=view,
                  history=History([(now, {m["id"]: m for m in view["markets"]})]),
                  limits={"blocked": False, "state": "active", "size_mult": size_mult})
    return ctx
