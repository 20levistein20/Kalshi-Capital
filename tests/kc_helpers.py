"""Builders shared by the tests."""
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOW = 1796126820.0   # 2026-12-01T12:07:00Z


def cfg():
    return json.load(open(ROOT / "config" / "fund.json"))


def make_root(tmp, bots, forecasts=None, halt=False):
    root = pathlib.Path(tmp) / "root"
    (root / "config").mkdir(parents=True)
    (root / "fund").mkdir(parents=True)
    (root / "forecasts").mkdir(parents=True)
    (root / "ops").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", root / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", root / "fund" / "pods.json")
    json.dump({"bots": bots}, open(root / "fund" / "roster.json", "w"))
    for bid, fc in (forecasts or {}).items():
        json.dump(fc, open(root / "forecasts" / f"{bid}.json", "w"))
    if halt:
        (root / "ops" / "HALT").write_text("halt\n")
    return root


def mkt(t, yb=0.40, ya=0.42, ybs=500, yas=500, event=None, close=NOW + 5 * 86400, series=None, strike=None, mx=None,
        fee=None, und=None, last=None, lv=None):
    nb, na = round(1 - ya, 6), round(1 - yb, 6)
    m = {"id": "K:" + t, "title": t, "event": "K:" + (event or t.rsplit("-", 1)[0]), "series": series or t.split("-")[0],
         "close": close, "status": "active", "yb": yb, "ya": ya, "ybs": ybs, "yas": yas, "nb": nb, "na": na,
         "nbs": yas, "nas": ybs, "last": last, "vol": 1000.0, "vol24": 500.0, "oi": 100.0, "fee": fee or ["k", 1.0, 0],
         "tick": 0.01, "min": 1}
    if strike:
        m["strike"] = strike
    if mx is not None:
        m["mx"] = mx
    if und:
        m["und"] = und
    if lv:
        m["lv"] = lv
    return m


def snap(ts, markets, trades=None, resolved=None, ext=None):
    return {"ts": ts, "ok": True, "markets": markets, "trades": trades or {}, "resolved": resolved or {}, "ext": ext or {}}


def write_strategy(root, name, body, pod="P1", cadence="slow"):
    """Write a strategy module into a temporary package under the repo's strategies/_test."""
    d = ROOT / "strategies" / "_test"
    p = d / f"{name}.py"
    p.write_text(body)
    return f"strategies._test.{name}"
