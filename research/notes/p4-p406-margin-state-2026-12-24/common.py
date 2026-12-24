"""Shared harness for the 2026-12-23 P4 live-bot audit (read-only on data/, strategies/, engine/, fund/).

Drives the REAL bot code (strategies/p4_fuel/p4_gas_ladder_drift.py and p4_diesel_passthrough_m2.py) on every
recorded slow-tick frame in data/snaps with a ctx stub. Derived from research/notes/p4-p406-replay-2026-12-22/common.py,
extended with: positions that follow the real fill timeline, ctx.settled taken from data/meta/settled.json by the
tick time it was first seen, perp bars rebuilt from the frames (no look-ahead) for RBOB AND diesel, diesel markets,
and a margin schedule that matches the live override (0.75 until 12-22 11:10Z, 0.93 until 12-23 17:2xZ, 0.75 after).
Nothing is written under data/.
"""
import datetime
import glob
import gzip
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.model import Market, Obj                       # noqa: E402
from engine.fees import fee as kalshi_fee                  # noqa: E402
from fund.subjects import subject_key                      # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as G    # noqa: E402
from strategies.p4_fuel import p4_diesel_passthrough_m2 as DM   # noqa: E402

UTC = datetime.timezone.utc
CFG = json.load(open(ROOT / "config" / "fund.json"))
CANDLES = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))["candles"]
SETTLED = json.load(open(ROOT / "data" / "meta" / "settled.json"))     # id -> [payout, ts first seen]
OVERRIDE_TS = 1797937813.0     # 2026-12-22 11:10:13Z, the trader's margin 0.75 -> 0.93 commit (desk/2026-12-22.md, replay findings)
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXDIESELD", "KXDIESELW")
POD_CAPITAL = 100000.0


def T(ts, f="%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime(f)


def p4_06_fills():
    out = []
    for f in sorted(glob.glob(str(ROOT / "data" / "fills" / "*.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            if r["bot"] == "P4-06":
                out.append(r)
    out.sort(key=lambda r: r["ts"])
    return out


def load_frames():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        s = json.load(gzip.open(p, "rt"))
        if not s.get("ok"):
            continue
        mk = []
        for m in s["markets"]:
            if m.get("series") not in SERIES:
                continue
            if "nas" not in m:
                m["nas"] = m.get("ybs", 0.0) if m.get("na") is not None else 0.0
            if "nbs" not in m:
                m["nbs"] = m.get("yas", 0.0) if m.get("nb") is not None else 0.0
            mk.append(Market(m))
        pf = s["perps"]
        out.append({"ts": s["ts"], "markets": mk, "rbob": pf.get("P:KXRBOBFUTURE") or {}, "diesel": pf.get("P:KXDIESELFUTURE") or {}})
    out.sort(key=lambda f: f["ts"])
    return out


FLIP_TS = 1798046400.0         # 2026-12-23 17:20Z: the trader's 0.93 -> 0.75 commit (desk/2026-12-23.md, shift 17:27Z, read the 17:16Z frame)


def margin_at(ts, live=True, fixed=None):
    """Hand-set margin in force: 0.75 until 12-22 11:10:13Z, 0.93 until 12-23 ~17:27Z, 0.75 after (trader's desk notes;
    pods/P4/decisions.jsonl holds only seat decisions, and git commit times of overrides.json are sweep times)."""
    if fixed is not None:
        return fixed
    if not live:
        return 0.75
    return 0.93 if OVERRIDE_TS < ts <= FLIP_TS else 0.75


class Ctx:
    """The slice of engine.sdk.Context that the two P4 bots touch."""

    def __init__(self, frames, i, mem, positions=None, equity=1250.0, cash=1250.0, settled=None, capital=POD_CAPITAL):
        f = frames[i]
        self.now = f["ts"]
        self.markets = f["markets"]
        self._by = {m.id: m for m in self.markets}
        self._frames, self._i = frames, i
        self.memory = mem
        self.settled = settled if settled is not None else {}
        self.cfg = CFG
        self.equity, self.cash = equity, cash
        # locked sizing (fund/sizing.py limits_for): market 0.5% of pod capital, subject min(1.5% cap, 0.30 x room), room ~4,976
        self.limits = Obj(size_mult=1.0, subject_loss=min(0.015 * capital, 0.30 * 4975.8), market_loss=0.005 * capital,
                          blocked=None, room=4975.8)
        self.positions = {}
        for tok, (q, avg) in (positions or {}).items():
            m = self._by.get(tok[:-2])
            self.positions[tok] = Obj(q=q, avg=avg, subj=subject_key(m) if m else None)
        self.orders, self.closes, self.notes, self.watched = [], [], [], []

    def get(self, mid):
        return self._by.get(mid[:-2] if mid.endswith((":Y", ":N")) else mid)

    def pos(self, tok):
        p = self.positions.get(tok)
        return p.q if p else 0.0

    def subject(self, m):
        return subject_key(m if isinstance(m, dict) else self.get(m))

    def fee(self, mid, px, qty, maker=False):
        m = self.get(mid)
        return kalshi_fee(CFG, m, px, qty, maker) if m is not None else 0.0

    def cost_per(self, mid, px, maker=False):
        return px + self.fee(mid, px, 100, maker) / 100.0

    # perp history rebuilt from the frames at or before now (30-min slots, last value in the slot)
    def _bars(self, ticker, field):
        key = "rbob" if ticker == "KXRBOBFUTURE" else "diesel"
        d = {}
        for f in self._frames[: self._i + 1]:
            r = f[key]
            if not r:
                continue
            if field == "ref":
                v = r.get("ref")
            else:
                b, a = r.get("bid"), r.get("ask")
                v = (b + a) / 2.0 if (b and a) else r.get("last")
            if v:
                d[int(f["ts"] // 1800) * 1800] = v / (r.get("cs") or 1.0)
        return sorted(d.items())

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False):
        bars = self._bars(ticker, field)
        if res == "bars":
            return bars[-n:] if n else bars
        if res == "hourly":
            out = [(c[0] + 3600.0, c[4]) for c in CANDLES.get(ticker, []) if c[4] is not None and c[0] + 3600.0 <= self.now]
            last = out[-1][0] if out else 0
            out += [(t, v) for t, v in bars if t > last + 3500 and int(t) % 3600 == 0]
            return out
        raise NotImplementedError(res)

    def perp(self, ticker):
        r = self._frames[self._i]["rbob" if ticker == "KXRBOBFUTURE" else "diesel"]
        return Obj(ref=r.get("ref"), cs=r.get("cs") or 1.0) if r else None

    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        self.orders.append((tok, qty, round(fair, 4), limit, tag))

    def sell(self, tok, qty, limit=None, tag=""):
        self.orders.append((tok, -qty, None, limit, tag))

    def close(self, tok, tag="close"):
        self.closes.append((tok, tag))

    def watch(self, *ids):
        self.watched += list(ids)

    def log(self, msg):
        self.notes.append(msg)


def settled_at(ts):
    return {k: v[0] for k, v in SETTLED.items() if v[1] <= ts}


def book_at(fills, ts):
    """(positions {tok: (qty, avg)}, cash) of P4-06 just before a tick at ts (fills strictly earlier)."""
    pos, cash = {}, 1250.0
    for r in fills:
        if r["ts"] >= ts:
            break
        q, a = pos.get(r["inst"], (0.0, 0.0))
        if r["side"] == "buy":
            pos[r["inst"]] = (q + r["qty"], (q * a + r["qty"] * r["px"]) / (q + r["qty"]))
            cash -= r["qty"] * r["px"] + r["fee"]
        else:
            pos[r["inst"]] = (q - r["qty"], a)
            cash += r["qty"] * r["px"] - r["fee"]
    return {k: v for k, v in pos.items() if v[0] > 1e-9}, cash


def equity_of(pos, cash, markets_by_id):
    e = cash
    for tok, (q, _a) in pos.items():
        m = markets_by_id.get(tok[:-2])
        if m is None:
            continue
        bid = m.yb if tok.endswith(":Y") else m.nb
        e += q * (bid or 0.0)
    return e


def run_gas(frames, fills, margin_fn, start=0, follow_fills=True, params=None, free_book=False, record_p=False):
    """Run on_tick of the real P4-06 on every frame from `start`. follow_fills: the book is the real fill timeline;
    free_book: the bot's own orders/closes are applied to a simulated book (taker at the displayed ask/bid), which is
    what a different margin would have produced. Returns per-tick rows."""
    mem, rows = {}, []
    sim_pos, sim_cash = {}, 1250.0
    for i in range(start, len(frames)):
        fr = frames[i]
        by = {m.id: m for m in fr["markets"]}
        if follow_fills:
            pos, cash = book_at(fills, fr["ts"])
        else:
            pos, cash = dict(sim_pos), sim_cash
        eq = equity_of(pos, cash, by)
        bot = G.GasLadderDrift(dict(params or {}, margin=margin_fn(fr["ts"])))
        ctx = Ctx(frames, i, mem, pos, equity=eq, cash=cash, settled=settled_at(fr["ts"]))
        bot.on_tick(ctx)
        rows.append({"i": i, "ts": ctx.now, "t": T(ctx.now), "gate": mem["cnt"]["gate"], "anchor": mem["cnt"]["anchor"],
                     "margin_used": mem["cnt"]["margin"], "ev": dict(mem["cnt"]["ev"]),
                     "last": {k: list(v) for k, v in mem["last"].items()}, "orders": list(ctx.orders),
                     "closes": list(ctx.closes), "n_prints": mem["cnt"]["prints"], "bars": mem["cnt"]["bars"], "why": dict(mem.get("why", {})),
                     "held": sorted(pos), "equity": round(eq, 2)})
        if not follow_fills:                       # apply this tick's actions to the simulated book at the displayed prices
            for tok, tag in ctx.closes:
                if tok in sim_pos:
                    q, a = sim_pos.pop(tok)
                    m = by.get(tok[:-2])
                    bid = (m.yb if tok.endswith(":Y") else m.nb) or 0.0
                    sim_cash += q * bid - ctx.fee(tok[:-2], bid, q)
            for tok, qty, fair, limit, tag in ctx.orders:
                m = by.get(tok[:-2])
                ask = limit if limit is not None else ((m.ya if tok.endswith(":Y") else m.na) or 0.0)
                if tok in sim_pos:
                    continue
                sim_pos[tok] = (qty, ask)
                sim_cash -= qty * ask + ctx.fee(tok[:-2], ask, qty)
    return rows


def gas_events(ctx, bot):
    return bot.open_events(ctx, {})
