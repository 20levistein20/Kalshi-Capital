"""The full scan's per-series GETs run on a pool (universe.series_workers) and must equal the sequential scan.

Before 2026-12-25 bell F, engine/adapters/kalshi.py fetch() walked ~150 series one GET at a time (~40 s of a slow
tick), which pushed the recorder trade fetch past trade_deadline_s. The pool hides the round-trip latency only:
raw, priority, stats and the series_errors order must be exactly what the old sequential loop produced."""
import sys
import threading
import time
import pathlib
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import NOW, cfg as load_cfg    # noqa: E402

from engine.adapters import kalshi as K    # noqa: E402
from engine.http import HttpError          # noqa: E402

SERIES = [f"KXS{i:02d}" for i in range(12)]


def conf(workers=None, series=SERIES):
    c = load_cfg()
    u = c["universe"]
    u["series_by_pod"] = {"P1": list(series)}
    u["pod_priority"] = ["P1"]
    u["prefix_series"] = []
    u["series_prefixes_by_pod"] = {}
    u["series_only"] = True
    u["base"], u["base_alt"] = "https://x.test/v2", None
    u.pop("series_workers", None)
    if workers is not None:
        u["series_workers"] = workers
    return c


class FakeKalshi:
    """GET /markets?series_ticker=S[&cursor=c]: 2 markets per series; series KXS03 has 3 pages; KXS05 and the
    second page of KXS07 fail. Thread-safe call log; optional latency per call."""
    def __init__(self, delay=0.0):
        self.delay, self.calls, self.lock, self.live, self.peak = delay, [], threading.Lock(), 0, 0

    def __call__(self, url):
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        with self.lock:
            self.calls.append((q["series_ticker"], q.get("cursor", "")))
            self.live += 1
            self.peak = max(self.peak, self.live)
        try:
            if self.delay:
                time.sleep(self.delay)
            s, cur = q["series_ticker"], q.get("cursor", "")
            if s == "KXS05" or (s == "KXS07" and cur):
                raise HttpError(url, 500, "boom")
            page = int(cur or 0)
            nxt = str(page + 1) if (s == "KXS03" and page < 2) or (s == "KXS07" and page < 1) else ""
            return {"markets": [{"ticker": f"{s}-A{page}"}, {"ticker": f"{s}-B{page}"}], "cursor": nxt}
        finally:
            with self.lock:
                self.live -= 1


def scan(c, http):
    got = {}

    def finish(raw, need, priority, series_meta, now, u, stats, mx, t0, rules_out=True):
        got.update(raw=dict(raw), priority=set(priority), stats=dict(stats), keys=list(raw))
        return {"ok": True, "markets": [], "resolved": {}}

    real = K._finish
    K._finish = finish
    try:
        K.fetch(c, NOW, (), {}, http, (), {})
    finally:
        K._finish = real
    return got


def test_pool_equals_sequential_scan():
    seq = scan(conf(workers=1), FakeKalshi())
    par = scan(conf(workers=6), FakeKalshi(delay=0.01))
    assert par["keys"] == seq["keys"]                       # same markets, same insertion order
    assert par["raw"] == seq["raw"] and par["priority"] == seq["priority"]
    assert par["stats"] == seq["stats"]
    assert par["stats"]["series_errors"] == ["KXS05", "KXS07"]    # in series order, whatever thread finished first
    assert "KXS03-A2" in par["raw"] and "KXS05-A0" not in par["raw"] and "KXS07-A0" in par["raw"]
    assert "KXS07-A1" not in par["raw"]                      # the failing second page costs only that page


def test_pagination_stays_capped_at_four_pages():
    calls = []

    def http(url):
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        calls.append(q.get("cursor", ""))
        return {"markets": [{"ticker": f"KXS00-{len(calls)}"}], "cursor": "more"}      # a cursor that never ends

    got = scan(conf(workers=4, series=["KXS00"]), http)
    assert len(calls) == 4 and got["stats"]["pages"] == 4 and len(got["raw"]) == 4


def test_pool_really_overlaps_requests_and_is_bounded():
    f = FakeKalshi(delay=0.05)
    t0 = time.time()
    scan(conf(workers=4), f)
    wall = time.time() - t0
    assert 2 <= f.peak <= 4                                  # concurrent, never more than series_workers
    assert wall < 0.05 * len(f.calls) * 0.7                  # clearly faster than one at a time
    f1 = FakeKalshi(delay=0.01)
    scan(conf(workers=1), f1)
    assert f1.peak == 1                                      # workers 1 = the old sequential behaviour


def test_series_workers_default_and_config():
    assert K.series_workers({"http_workers": 2}) == 2
    assert K.series_workers({"series_workers": 4, "http_workers": 2}) == 4
    assert K.series_workers({"series_workers": 0}) == 1 and K.series_workers({"series_workers": "x"}) == 1
    assert K.series_workers({}) == 6
    assert 2 <= load_cfg()["universe"]["series_workers"] <= 6      # the live setting stays under rate_per_s 12
