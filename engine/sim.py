"""Synthetic Kalshi world in the live snapshot schema. Used ONLY for tests, admission smoke runs, the
simulated fund week and the forced-loss drill. It is not a backtest and its P&L means nothing.

It produces every market shape the pods trade, with live-format tickers so subject keys work:
  generic events (politics/culture), crypto thresholds (KXBTCD) and brackets (KXBTC) on one
  underlying, index thresholds (KXINXU), weather city-day brackets (KXHIGHNY), macro ladders
  (KXCPI), mutually exclusive buckets (mx=1), sports game lines and per-player prop ladders.
Each step: top-3 depth per side, and trade prints (taker side, price, count), some through the book.
Planted, mild inefficiencies: favourite-longshot bias, quote noise, bucket overround.
External feeds mimic the live shapes: coinbase_* tickers, deribit_dvol_*, NWS hourly forecast periods.
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timezone

from .sdk import prob_above
from .util import norm_cdf

YEAR = 365 * 86400.0
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
NAMES = ["Alder", "Birch", "Cedar", "Dune", "Ember", "Fjord", "Gale", "Harbor", "Iris", "Juno", "Kite", "Lumen"]
TEAMS = [("CAR", "TB"), ("KC", "BUF"), ("DAL", "PHI"), ("LAL", "BOS"), ("NYK", "MIA")]
PLAYERS = ["JALLEN17", "PMAHOMES15", "SBARKLEY26", "LJAMES23", "JTATUM0"]


def _code(ts, hour=False):
    d = datetime.fromtimestamp(ts, timezone.utc)
    s = f"{d.year % 100:02d}{MON[d.month - 1]}{d.day:02d}"
    return s + (f"{d.hour:02d}" if hour else "")


class SimWorld:
    def __init__(self, seed=7, start_ts=None, step_s=1800):
        self.r = random.Random(seed)
        self.now = float(start_ts or datetime(2026, 12, 1, 0, 7, tzinfo=timezone.utc).timestamp())
        self.dt = float(step_s)
        self.spot = {"BTC": 95000.0, "ETH": 3400.0, "SPX": 6800.0}
        self.vol = {"BTC": 0.55, "ETH": 0.7, "SPX": 0.16}
        self.temp = {"NY": 41.0}
        self.mk = {}
        self.seq = 0
        self.resolved = {}
        self.pending_trades = {}
        for _ in range(40):
            self._generic()
        self._daily_lists()

    # ------------------------------------------------------------- generation
    def _add(self, mid, **kw):
        kw.setdefault("bias", self.r.gauss(0, 0.012))
        kw.setdefault("sp", self.r.choice([0.01, 0.01, 0.02, 0.03, 0.05]))
        kw.setdefault("v24", self.r.uniform(300, 60000))
        kw.setdefault("vol", 0.0)
        kw.setdefault("last", None)
        kw.setdefault("open", self.now)
        self.mk[mid] = kw

    def _generic(self):
        r = self.r
        self.seq += 1
        life = r.choice([1, 2, 3, 5, 8, 14, 21, 40]) * 86400.0
        p0 = min(0.97, max(0.03, r.betavariate(0.9, 0.9)))
        sig = r.uniform(0.6, 1.6)
        ser = r.choice(["KXSIMPOL", "KXSIMCULT", "KXSIMTECH"])
        ev = f"{ser}-{_code(self.now + life)}{self.seq:03d}"
        self._add(f"K:{ev}", kind="generic", event="K:" + ev, series=ser, close=self.now + life,
                  x=sig * math.sqrt(life / YEAR) * _ppf(p0), sig=sig, cat="politics",
                  title=f"Will {r.choice(NAMES)} pass by {_code(self.now + life)}? #{self.seq}")

    def _ladder(self, und, close, series, typ):
        s = self.spot[und]
        step = {"BTC": 500.0, "ETH": 25.0, "SPX": 25.0}[und]
        base = round(s / step) * step
        ev = f"{series}-{_code(close, hour=True)}"
        if f"K:{ev}" in {m.get("event") for m in self.mk.values()}:
            return
        for i in range(-5, 6):
            k = base + i * step
            if typ == "greater":
                mid = f"K:{ev}-T{k:g}"
                strike = {"type": "greater", "floor": k, "cap": None}
                title = f"{und} above {k:,.0f}?"
            else:
                mid = f"K:{ev}-B{k + step / 2:g}"
                strike = {"type": "between", "floor": k, "cap": k + step - 0.01}
                title = f"{und} between {k:,.0f} and {k + step - 0.01:,.2f}?"
            self._add(mid, kind="strike", und=und, event="K:" + ev, series=series, close=close, strike=strike,
                      title=title, cat="crypto" if und != "SPX" else "finance")

    def _weather(self, close):
        ev = f"KXHIGHNY-{_code(close)}"
        if f"K:{ev}" in {m.get("event") for m in self.mk.values()}:
            return
        mu = self.temp["NY"]
        base = int(mu) - 6
        for i in range(6):
            lo = base + 2 * i
            strike = ({"type": "less", "floor": None, "cap": lo + 1} if i == 0 else
                      {"type": "greater", "floor": lo, "cap": None} if i == 5 else
                      {"type": "between", "floor": lo, "cap": lo + 1})
            self._add(f"K:{ev}-B{lo + 0.5:g}", kind="weather", city="NY", event="K:" + ev, series="KXHIGHNY", close=close,
                      strike=strike, title=f"Highest temperature in NYC on {_code(close)}?", cat="weather", mx=1,
                      truth=None)

    def _macro(self, close):
        ev = f"KXCPI-{_code(close)[:5]}"
        if f"K:{ev}" in {m.get("event") for m in self.mk.values()}:
            return
        for k in (0.0, 0.1, 0.2, 0.3, 0.4):
            self._add(f"K:{ev}-T{k:.1f}", kind="macro", event="K:" + ev, series="KXCPI", close=close,
                      strike={"type": "greater", "floor": k, "cap": None}, title=f"CPI above {k:.1f}%?", cat="economics",
                      mu=self.r.gauss(0.22, 0.05))

    def _buckets(self, close):
        r = self.r
        self.seq += 1
        ev = f"KXSIMAWARD-{_code(close)}{self.seq:03d}"
        n = r.choice([3, 4, 5])
        w = [r.random() + 0.2 for _ in range(n)]
        tot = sum(w)
        win = r.choices(range(n), weights=w)[0]
        for i in range(n):
            self._add(f"K:{ev}-{NAMES[i].upper()[:4]}", kind="bucket", event="K:" + ev, series="KXSIMAWARD", close=close,
                      p=w[i] / tot, win=1.0 if i == win else 0.0, mx=1, life=close - self.now, t0=self.now,
                      title=f"Who wins the {NAMES[self.seq % 12]} award? [{NAMES[i]}]", cat="culture", bias=r.gauss(0.01, 0.01))

    def _game(self, close):
        a, b = self.r.choice(TEAMS)
        code = f"{_code(close)}{a}{b}"
        if any(code in (m.get("event") or "") for m in self.mk.values()):
            return
        strength = self.r.gauss(0, 7)
        g = {"strength": strength}
        self._add(f"K:KXNFLGAME-{code}-{a}", kind="game", g=g, line=0.0, team=1, event=f"K:KXNFLGAME-{code}",
                  series="KXNFLGAME", close=close, title=f"{a} vs {b}: {a} wins?", cat="sports")
        for k in (3.5, 7.5, 10.5):
            self._add(f"K:KXNFLSPREAD-{code}-{a}{int(k)}", kind="game", g=g, line=k, team=1, event=f"K:KXNFLSPREAD-{code}",
                      series="KXNFLSPREAD", close=close, title=f"{a} wins by over {k} points?", cat="sports")
        pl = self.r.choice(PLAYERS)
        mu = self.r.uniform(40, 90)
        for k in (25, 50, 75, 100):
            self._add(f"K:KXNFLRECYDS-{code}-{pl}-{k}", kind="prop", mu=mu, k=k, event=f"K:KXNFLRECYDS-{code}",
                      series="KXNFLRECYDS", close=close, strike={"type": "greater", "floor": k - 0.5, "cap": None},
                      title=f"{pl} {k}+ receiving yards?", cat="sports")

    def _daily_lists(self):
        day0 = math.floor(self.now / 86400) * 86400
        for d in (1, 2):
            c = day0 + d * 86400 + 22 * 3600
            self._ladder("BTC", c, "KXBTCD", "greater")
            self._ladder("BTC", c, "KXBTC", "between")
            self._ladder("ETH", c, "KXETHD", "greater")
            self._ladder("SPX", c, "KXINXU", "greater")
            self._weather(day0 + d * 86400 + 6 * 3600)
            self._game(c + 3600)
        self._macro(day0 + 9 * 86400 + 13.5 * 3600)
        self._buckets(day0 + self.r.choice([3, 5, 9]) * 86400)

    # ------------------------------------------------------------------ truth
    def _true_p(self, m):
        tl = max(m["close"] - self.now, 0.0)
        k = m["kind"]
        if k == "generic":
            return (1.0 if m["x"] > 0 else 0.0) if tl <= 0 else norm_cdf(m["x"] / (m["sig"] * math.sqrt(tl / YEAR)))
        if k == "strike":
            s = m["strike"]
            pa = lambda K: prob_above(self.spot[m["und"]], K, tl / YEAR, self.vol[m["und"]])   # noqa: E731
            if s["type"] == "greater":
                return pa(s["floor"])
            return max(0.0, pa(s["floor"]) - pa(s["cap"]))
        if k == "weather":
            sd = 1.5 + 2.5 * min(1.0, tl / 86400.0)
            s = m["strike"]
            cdf = lambda x: norm_cdf((x - self.temp["NY"]) / sd)      # noqa: E731
            if s["type"] == "less":
                return cdf(s["cap"] - 0.5)
            if s["type"] == "greater":
                return 1 - cdf(s["floor"] - 0.5)
            return cdf(s["cap"] + 0.5) - cdf(s["floor"] - 0.5)
        if k == "macro":
            return 1 - norm_cdf((m["strike"]["floor"] + 0.05 - m["mu"]) / max(0.02, 0.08 * min(1.0, tl / (9 * 86400))))
        if k == "bucket":
            frac = min(1.0, max(0.0, (self.now - m["t0"]) / max(m["life"], 1))) ** 3
            return m["p"] * (1 - frac) + m["win"] * frac
        if k == "game":
            sd = 13.0 * math.sqrt(max(tl, 1) / (3 * 86400))
            return 1 - norm_cdf((m["line"] - m["g"]["strength"]) / max(sd, 0.5))
        if k == "prop":
            return 1 - norm_cdf((m["k"] - 0.5 - m["mu"]) / 25.0)
        return 0.5

    def _settle(self, m):
        k = m["kind"]
        if k == "generic":
            return 1.0 if m["x"] > 0 else 0.0
        if k == "strike":
            s, x = m["strike"], self.spot[m["und"]]
            return 1.0 if (x > s["floor"] if s["type"] == "greater" else s["floor"] <= x <= s["cap"]) else 0.0
        if k == "weather":
            x = round(self.temp["NY"])
            s = m["strike"]
            if s["type"] == "less":
                return 1.0 if x < s["cap"] else 0.0
            if s["type"] == "greater":
                return 1.0 if x > s["floor"] else 0.0
            return 1.0 if s["floor"] <= x <= s["cap"] else 0.0
        if k == "macro":
            if "print" not in m:
                m["print"] = round(self.r.gauss(m["mu"], 0.06), 1)
            return 1.0 if m["print"] > m["strike"]["floor"] else 0.0
        if k == "bucket":
            return m["win"]
        if k == "game":
            if "margin" not in m["g"]:
                m["g"]["margin"] = round(self.r.gauss(m["g"]["strength"], 13.0))
            return 1.0 if m["g"]["margin"] > m["line"] else 0.0
        if k == "prop":
            if "yds" not in m:
                m["yds"] = round(self.r.gauss(m["mu"], 25.0))
            return 1.0 if m["yds"] >= m["k"] else 0.0
        return 0.0

    # ------------------------------------------------------------------ step
    def step(self):
        r = self.r
        prev_day = int(self.now // 86400)
        self.now += self.dt
        dty = self.dt / YEAR
        z = r.gauss(0, 1)
        for u in self.spot:
            self.spot[u] *= math.exp(-0.5 * self.vol[u] ** 2 * dty + self.vol[u] * math.sqrt(dty) * (0.6 * z + 0.8 * r.gauss(0, 1)))
        self.temp["NY"] += r.gauss(0, 0.6 * math.sqrt(self.dt / 3600.0) / 3.0)
        for mid, m in list(self.mk.items()):
            if m["kind"] == "generic":
                m["x"] += m["sig"] * math.sqrt(dty) * r.gauss(0, 1)
            if self.now >= m["close"]:
                self.resolved[mid] = (self._settle(m), self.now)
                del self.mk[mid]
                if m["kind"] == "generic":
                    self._generic()
        if int(self.now // 86400) != prev_day:
            self._daily_lists()
        return self.snapshot()

    def _quote(self, mid, m):
        r = self.r
        p = self._true_p(m)
        q = p + 0.04 * (0.5 - p) * (1 if p < 0.5 else 0.4) + m["bias"] + r.gauss(0, 0.01)   # longshots rich
        q = min(0.985, max(0.015, q))
        half = m["sp"] / 2.0
        yb, ya = round(max(0.01, q - half), 2), round(min(0.99, q + half), 2)
        if ya <= yb:
            ya = round(min(0.99, yb + 0.01), 2)
        szs = [round(r.uniform(30, 1500)) for _ in range(6)]
        yes_lv = [[round(yb - 0.01 * i, 2), szs[i]] for i in range(3) if yb - 0.01 * i > 0.005]
        no_bid = round(1 - ya, 2)
        no_lv = [[round(no_bid - 0.01 * i, 2), szs[3 + i]] for i in range(3) if no_bid - 0.01 * i > 0.005]
        prints = []
        for _ in range(r.choice([0, 0, 1, 2, 3])):
            side = r.choice(["yes", "no"])
            through = r.random() < 0.15
            if side == "yes":                      # taker buys YES at the ask (or beyond)
                yp = min(0.99, ya + (0.01 if through else 0.0))
            else:                                  # taker buys NO: prints at the YES bid (or below)
                yp = max(0.01, yb - (0.01 if through else 0.0))
            n = round(r.uniform(5, 400))
            prints.append({"ts": self.now - r.uniform(1, self.dt - 1), "yp": round(yp, 2), "n": n, "side": side})
            m["vol"] += n
            m["last"] = round(yp, 2)
        out = {"id": mid, "title": m["title"], "event": m["event"], "series": m["series"], "cat": m["cat"],
               "close": m["close"], "open": m.get("open"), "status": "active", "yb": yb, "ya": ya,
               "ybs": yes_lv[0][1] if yes_lv else 0.0, "yas": no_lv[0][1] if no_lv else 0.0,
               "nb": no_bid, "na": round(1 - yb, 2), "nbs": no_lv[0][1] if no_lv else 0.0, "nas": yes_lv[0][1] if yes_lv else 0.0,
               "last": m["last"], "vol": round(m["vol"], 2), "vol24": round(m["v24"], 2), "oi": round(m["v24"] * 2),
               "fee": ["k", 1.0, 1 if m["series"] in ("KXINXU",) else 0], "tick": 0.01, "min": 1,
               "lv": {"yes": yes_lv, "no": no_lv}}
        for k in ("strike", "und", "mx"):
            if m.get(k) is not None:
                out[k] = m[k]
        if self.now - m.get("open", 0) < 86400:
            out["new"] = 1
        return out, prints

    def _ext(self):
        hours = []
        for h in range(48):
            t = self.now + h * 3600
            hours.append({"startTime": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                          "temperature": round(self.temp["NY"] + 6 * math.sin((t / 3600 % 24 - 9) / 24 * 2 * math.pi)),
                          "temperatureUnit": "F"})
        obs = []
        for h in range(0, 36):                         # newest first, like the NWS observations feed
            t = self.now - h * 1800
            f = self.temp["NY"] - 4 + 6 * math.sin((t / 3600 % 24 - 9) / 24 * 2 * math.pi)
            obs.append({"properties": {"timestamp": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                                       "temperature": {"value": round((f - 32) / 1.8, 1)}, "maxTemperatureLast24Hours": None}})
        return {"obs_nyc": {"ts": self.now, "data": {"features": obs}},
                "coinbase_btc": {"ts": self.now, "data": {"price": f"{self.spot['BTC']:.2f}"}},
                "coinbase_eth": {"ts": self.now, "data": {"price": f"{self.spot['ETH']:.2f}"}},
                "deribit_dvol_btc": {"ts": self.now, "data": {"result": {"index_price": self.vol["BTC"] * 100}}},
                "deribit_dvol_eth": {"ts": self.now, "data": {"result": {"index_price": self.vol["ETH"] * 100}}},
                "nws_nyc": {"ts": self.now, "data": {"properties": {"periods": hours}}}}

    def snapshot(self):
        markets, trades = [], {}
        for mid, m in self.mk.items():
            q, prints = self._quote(mid, m)
            markets.append(q)
            if prints:
                trades[mid] = prints
        self.resolved = {k: v for k, v in self.resolved.items() if self.now - v[1] < 2 * 86400}
        return {"ts": self.now, "ok": True, "markets": markets, "trades": trades, "ext": self._ext(),
                "resolved": {k: v[0] for k, v in self.resolved.items()}, "rules": {}}


def _ppf(p):
    from .util import norm_ppf
    return norm_ppf(p)
