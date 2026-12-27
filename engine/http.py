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
        self.n429 = 0      # attempts answered 429 (diagnostic: phase_429 in the slow-tick row)
        self.adapt = None  # None = fixed rate (the old behaviour); else the AIMD settings, see configure()
        self.ceil = self.rate
        self.last_dec = 0.0

    def configure(self, rate, adaptive=None):
        """Set the pacing for the next scan. `adaptive` None/falsy: fixed `rate` with burst = rate (exactly the old
        code). Else a dict {floor, decrease, increase, cooldown_s, burst}: `rate` becomes the ceiling and the LEARNED rate
        survives from one tick to the next (clamped into [floor, ceiling]); a 429 multiplies it by `decrease` (at most once
        per `cooldown_s`, so one burst of in-flight 429s is one signal), each accepted GET adds `increase`.
        Kalshi accepted only ~4 GETs/s on 2026-12-25 while we offered 6-8/s, so about half the attempts were 429s and
        3-7 reads a tick failed all four attempts (ops/requests/P8-recorder-ladder-slots.md)."""
        with self.lock:
            rate = float(rate)
            if not adaptive:
                self.adapt, self.rate, self.cap, self.ceil = None, rate, rate, rate
                return
            prev = self.adapt is not None
            a = dict(adaptive)
            fl = min(float(a.get("floor", 3.0)), rate)
            self.adapt = {"floor": max(0.5, fl), "dec": min(0.99, max(0.1, float(a.get("decrease", 0.8)))),
                          "inc": max(0.0, float(a.get("increase", 0.05))), "cool": max(0.0, float(a.get("cooldown_s", 1.0)))}
            self.ceil = rate
            self.cap = max(1.0, float(a.get("burst", 2)))
            self.tokens = min(self.tokens, self.cap)
            self.rate = min(rate, max(self.adapt["floor"], self.rate)) if prev else rate

    def on_ok(self):
        """One accepted GET: creep the adaptive rate back up toward the ceiling (no-op for a fixed bucket)."""
        a = self.adapt
        if a is not None and self.rate < self.ceil:
            with self.lock:
                self.rate = min(self.ceil, self.rate + a["inc"])

    def on_429(self):
        """One attempt answered 429: count it and, if adaptive, cut the rate (once per cooldown)."""
        self.n429 += 1       # plain int bump from worker threads: a diagnostic, an off-by-one under a race is fine
        a = self.adapt
        if a is not None:
            with self.lock:
                now = time.monotonic()
                if now - self.last_dec >= a["cool"]:
                    self.last_dec = now
                    self.rate = max(a["floor"], self.rate * a["dec"])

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


def http_json(url, headers=None, timeout=12, retries=3, backoff=0.7, bucket=None, text=False):
    """GET JSON (or, with text=True, the decoded body as a str: public HTML pages such as ERCOT's price display).
    Raises HttpError. Never used for anything but public reads."""
    low = url.lower()
    if any(p in low for p in FORBIDDEN):
        raise HttpError(url, -2, "forbidden path: the engine never touches account or order endpoints")
    hdrs = {"User-Agent": UA, "Accept": "text/html,*/*" if text else "application/json", "Accept-Encoding": "gzip"}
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
                out = raw.decode("utf-8", "replace") if text else json.loads(raw.decode("utf-8"))
            b.on_ok()
            return out
        except urllib.error.HTTPError as e:
            last = HttpError(url, e.code, e.reason or "")
            if e.code == 429:
                b.on_429()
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
