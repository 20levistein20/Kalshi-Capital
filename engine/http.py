"""Paced public HTTP for market data. Read-only GETs; no keys, no signing, no order endpoints.

A process-wide token bucket keeps requests at or below `rate` per second (Kalshi public limit is
higher; we stay well under). 429 and 5xx are retried with exponential backoff plus jitter, honouring
Retry-After.
"""
from __future__ import annotations

import gzip
import json
import random
import threading
import time
import urllib.error
import urllib.request

UA = "kalshi-capital/1.0 (paper trading research; public market data only; github.com/20levistein20/Kalshi-Capital)"
FORBIDDEN = ("/portfolio", "/orders", "/login", "/api_keys", "/communications")


class HttpError(Exception):
    def __init__(self, url, status, detail=""):
        super().__init__(f"{status} {url} {detail}"[:300])
        self.status = status


class Bucket:
    def __init__(self, rate=8.0, burst=8.0):
        self.rate, self.cap = float(rate), float(burst)
        self.tokens, self.t = float(burst), time.monotonic()
        self.lock = threading.Lock()
        self.n = 0
        self.n429 = 0      # attempts answered 429 (diagnostic only: phase_429 in the slow-tick row)

    def take(self):
        while True:
            with self.lock:
                now = time.monotonic()
                self.tokens = min(self.cap, self.tokens + (now - self.t) * self.rate)
                self.t = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    self.n += 1
                    return
                wait = (1.0 - self.tokens) / self.rate
            time.sleep(wait)


BUCKET = Bucket()


def http_json(url, headers=None, timeout=12, retries=3, backoff=0.7, bucket=None):
    """GET JSON. Raises HttpError. Never used for anything but public reads."""
    low = url.lower()
    if any(p in low for p in FORBIDDEN):
        raise HttpError(url, -2, "forbidden path: the engine never touches account or order endpoints")
    hdrs = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    b = bucket or BUCKET
    last = None
    for attempt in range(retries + 1):
        b.take()
        wait = None
        try:
            req = urllib.request.Request(url, headers=hdrs, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = HttpError(url, e.code, e.reason or "")
            if e.code == 429:
                b.n429 += 1       # plain int bump from worker threads: a diagnostic, an off-by-one under a race is fine
            if e.code not in (429, 500, 502, 503, 504):
                raise last
            ra = e.headers.get("Retry-After") if e.headers else None
            try:
                wait = float(ra) if ra else None
            except ValueError:
                wait = None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = HttpError(url, 0, repr(e))
        except json.JSONDecodeError as e:
            raise HttpError(url, -1, "bad json " + str(e))
        if attempt < retries:
            time.sleep(min(30.0, wait if wait is not None else backoff * (2 ** attempt)) + random.uniform(0, 0.4))
    raise last
