"""Adaptive (AIMD) pacing of the shared token bucket: engine/http.py Bucket.configure / on_ok / on_429.

Kalshi accepted a flat ~4 GETs/s on 2026-12-25 while the engine offered 6-8/s, so half the attempts were 429s.
Without `adaptive_rate` the bucket must be exactly the old fixed one."""
import io
import json
import urllib.error
from pathlib import Path

from engine import http as H


class _Resp:
    headers = {}

    def read(self):
        return b'{"ok": 1}'

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


AD = {"floor": 3.0, "decrease": 0.8, "increase": 0.05, "cooldown_s": 1.0, "burst": 2}


def _clock(monkeypatch, start=1000.0):
    t = {"now": start}
    monkeypatch.setattr(H.time, "monotonic", lambda: t["now"])
    return t


def test_fixed_bucket_is_unchanged_without_adaptive(monkeypatch):
    b = H.Bucket()
    b.configure(12, None)
    assert (b.rate, b.cap, b.adapt) == (12.0, 12.0, None)
    for _ in range(50):
        b.on_429()
        b.on_ok()
    assert b.rate == 12.0 and b.n429 == 50          # still counted, never paced


def test_429_cuts_the_rate_once_per_cooldown_and_never_below_the_floor(monkeypatch):
    t = _clock(monkeypatch)
    b = H.Bucket()
    b.configure(12, AD)
    assert (b.rate, b.cap) == (12.0, 2.0)
    for _ in range(5):                               # a burst of in-flight 429s is one signal
        b.on_429()
    assert b.rate == 12.0 * 0.8 and b.n429 == 5
    for _ in range(40):
        t["now"] += 1.1
        b.on_429()
    assert b.rate == 3.0                              # the floor


def test_accepted_gets_creep_back_up_to_the_ceiling(monkeypatch):
    t = _clock(monkeypatch)
    b = H.Bucket()
    b.configure(12, AD)
    b.on_429()
    low = b.rate
    for _ in range(10):
        b.on_ok()
    assert abs(b.rate - (low + 0.5)) < 1e-9
    for _ in range(1000):
        b.on_ok()
    assert b.rate == 12.0                             # never above rate_per_s


def test_learned_rate_survives_the_next_configure_and_is_clamped(monkeypatch):
    t = _clock(monkeypatch)
    b = H.Bucket()
    b.configure(12, AD)
    for _ in range(6):
        t["now"] += 1.1
        b.on_429()
    learned = b.rate
    assert 3.0 < learned < 12.0
    b.configure(12, AD)                               # the next live_snapshot
    assert b.rate == learned
    b.configure(3.5, AD)                              # a ceiling above the learned rate keeps the learned rate
    assert b.rate == learned and b.ceil == 3.5
    b.configure(3.1, AD)                              # a ceiling under it clamps it
    assert b.rate == 3.1 and b.ceil == 3.1
    b.configure(12, None)                             # switched off: fixed again
    assert (b.rate, b.cap, b.adapt) == (12.0, 12.0, None)


def test_http_json_feeds_the_bucket(monkeypatch):
    t = _clock(monkeypatch)
    calls = {"n": 0}

    def fake_open(req, timeout=0):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, io.BytesIO(b""))
        return _Resp()

    monkeypatch.setattr(H.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(H.time, "sleep", lambda s: t.__setitem__("now", t["now"] + s))
    b = H.Bucket()
    b.configure(12, AD)
    assert H.http_json("https://x.test/markets", bucket=b) == {"ok": 1}
    assert b.n429 == 1
    assert abs(b.rate - (12 * 0.8 + 0.05)) < 1e-9     # one cut, then one accepted GET


def test_a_503_is_not_a_rate_signal(monkeypatch):
    t = _clock(monkeypatch)

    def fake_open(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b""))

    monkeypatch.setattr(H.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(H.time, "sleep", lambda s: t.__setitem__("now", t["now"] + s))
    b = H.Bucket()
    b.configure(12, AD)
    try:
        H.http_json("https://x.test/markets", bucket=b, retries=1)
        assert False
    except H.HttpError:
        pass
    assert b.rate == 12.0 and b.n429 == 0


def test_the_live_config_enables_it_with_sane_bounds():
    u = json.loads((Path(__file__).resolve().parent.parent / "config" / "fund.json").read_text())["universe"]
    a = u["adaptive_rate"]
    assert 2.0 <= a["floor"] <= 4.0                   # near Kalshi's observed ~4/s accepted, never a crawl
    assert 0.5 <= a["decrease"] < 1.0 and 0 < a["increase"] <= 0.2 and a["burst"] >= 1
    assert a["floor"] < u["rate_per_s"]
