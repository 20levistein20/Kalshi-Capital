"""Bucket.n429 counts attempts answered 429 (diagnostic for stats.phase_429); it never changes retry behaviour."""
import io
import urllib.error

from engine import http as H


class _Resp:
    headers = {}

    def __init__(self, body=b'{"ok": 1}'):
        self._b = body

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_429_attempts_are_counted_and_retried(monkeypatch):
    calls = {"n": 0}

    def fake_open(req, timeout=0):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, io.BytesIO(b""))
        return _Resp()

    monkeypatch.setattr(H.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    b = H.Bucket(rate=1000, burst=1000)
    assert H.http_json("https://x.test/markets", bucket=b) == {"ok": 1}
    assert (b.n, b.n429) == (3, 2)


def test_other_errors_are_not_counted_as_429(monkeypatch):
    def fake_open(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b""))

    monkeypatch.setattr(H.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    b = H.Bucket(rate=1000, burst=1000)
    try:
        H.http_json("https://x.test/markets", bucket=b, retries=1)
        assert False
    except H.HttpError:
        pass
    assert (b.n, b.n429) == (2, 0)
