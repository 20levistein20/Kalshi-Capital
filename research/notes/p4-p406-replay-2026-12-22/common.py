"""Shared harness for the P4-06 replay questions (read-only on data/ and strategies/).

It drives the REAL P4-06 code (strategies/p4_fuel/p4_gas_ladder_drift.py: `on_tick`, `judge`, `candidates`,
`carry_forward`, `crossing`, `survival`) on the recorded frames in data/snaps, with a small ctx stub instead of the
engine's runner. No look-ahead: a frame sees only its own markets and perps, RBOB candle closes whose hour had ended
by the frame, and RBOB refs of frames at or before it. Writes nothing under data/.
"""
import bisect
import datetime
import glob
import gzip
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.model import Market, Obj           # noqa: E402
from engine.fees import fee as kalshi_fee      # noqa: E402
from fund.subjects import subject_key          # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as G   # noqa: E402

UTC = datetime.timezone.utc
CFG = json.load(open(ROOT / "config" / "fund.json"))
CANDLES = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))["candles"]
FIRST_FILL_TS = 1797897035.0665035            # data/fills/2026-12-21.jsonl: P4-06 buys W28 >3.34 N and >3.36 N
HELD = {"K:KXAAAGASW-26DEC28-3.3400:N": (295.0, 0.20), "K:KXAAAGASW-26DEC28-3.3600:N": (149.0, 0.40)}   # qty, avg (data/accounts/P4-06.json)
OVERRIDE_TS = None                            # the 0.93 override came in with the 11:10Z trader shift; see findings


def T(ts, f="%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime(f)


def load_frames():
    """All ok frames in time order, markets wrapped as engine Market objects (nbs/nas patched as the live adapter does)."""
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        s = json.load(gzip.open(p, "rt"))
        if not s.get("ok"):
            continue
        mk = []
        for m in s["markets"]:
            if m.get("series") not in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM"):
                continue
            if "nas" not in m:
                m["nas"] = m.get("ybs", 0.0) if m.get("na") is not None else 0.0
            if "nbs" not in m:
                m["nbs"] = m.get("yas", 0.0) if m.get("nb") is not None else 0.0
            mk.append(Market(m))
        out.append({"ts": s["ts"], "markets": mk, "rbob": s["perps"].get("P:KXRBOBFUTURE") or {}})
    out.sort(key=lambda f: f["ts"])
    return out


class Ctx:
    """The slice of engine.sdk.Context that P4-06 touches."""

    def __init__(self, frames, i, mem, held=None, equity=1250.0, cash=1250.0):
        f = frames[i]
        self.now = f["ts"]
        self.markets = f["markets"]
        self._by = {m.id: m for m in self.markets}
        self._frames, self._i = frames, i
        self.memory = mem
        self.settled = {}
        self.cfg = CFG
        self.equity, self.cash = equity, cash
        self.limits = Obj(size_mult=1.0, subject_loss=1500.0, market_loss=500.0, blocked=False, room=1e9)
        self.positions = {}
        for tok, (q, avg) in (held or {}).items():
            mid = tok[:-2]
            m = self._by.get(mid)
            self.positions[tok] = Obj(q=q, avg=avg, subj=subject_key(m) if m else None)
        self.orders, self.closes, self.notes, self.watched = [], [], [], []

    # ---- market data
    def get(self, mid):
        return self._by.get(mid[:-2] if mid.endswith((":Y", ":N")) else mid)

    def subject(self, m):
        return subject_key(m if isinstance(m, dict) else self.get(m))

    def fee(self, mid, px, qty, maker=False):
        m = self.get(mid)
        return kalshi_fee(CFG, m, px, qty, maker) if m is not None else 0.0

    def cost_per(self, mid, px, maker=False):
        return px + self.fee(mid, px, 100, maker) / 100.0

    # ---- perp history, point in time
    def _bars(self):
        """30-min bars of the RBOB index built from the frames at or before now (as the engine's bar store does)."""
        d = {}
        for f in self._frames[: self._i + 1]:
            r = f["rbob"]
            if r.get("ref"):
                d[int(f["ts"] // 1800) * 1800] = r["ref"] / (r.get("cs") or 1.0)
        return sorted(d.items())

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False):
        assert ticker == "KXRBOBFUTURE"
        bars = self._bars()
        if res == "bars":
            return bars
        if res == "hourly":                       # candle closes stamped at the END of their hour, known only after it
            out = [(c[0] + 3600.0, c[4]) for c in CANDLES[ticker] if c[4] is not None and c[0] + 3600.0 <= self.now]
            last = out[-1][0] if out else 0
            out += [(t, v) for t, v in bars if t > last + 3500 and int(t) % 3600 == 0]
            return out
        raise NotImplementedError(res)

    def perp(self, ticker):
        r = self._frames[self._i]["rbob"]
        return Obj(ref=r.get("ref"), cs=r.get("cs") or 1.0) if r else None

    # ---- actions are recorded, never sent
    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        self.orders.append((tok, qty, round(fair, 4), limit, tag))

    def close(self, tok, tag="close"):
        self.closes.append((tok, tag))

    def watch(self, *ids):
        self.watched += list(ids)

    def log(self, msg):
        self.notes.append(msg)


def make_bot(params=None):
    return G.GasLadderDrift(params or {})


def run_bot(frames, params, held_from_ts=FIRST_FILL_TS, held_after=True, start=0):
    """Run on_tick of the real bot over every frame, carrying its memory. Positions: none until the fill frame, then
    the two ledger NOs (the bot's real book). `held_after=False` keeps the book empty (pure signal)."""
    bot, mem, rows = make_bot(params), {}, []
    for i in range(start, len(frames)):
        held = HELD if (held_after and frames[i]["ts"] > held_from_ts + 1) else {}
        ctx = Ctx(frames, i, mem, held)
        bot.on_tick(ctx)
        rows.append({"i": i, "ts": ctx.now, "gate": mem["cnt"]["gate"], "anchor": mem["cnt"]["anchor"], "ev": dict(mem["cnt"]["ev"]),
                     "last": {k: list(v) for k, v in mem["last"].items()}, "orders": ctx.orders, "closes": ctx.closes,
                     "margin": mem["cnt"]["margin"]})
    return rows


# ---------------------------------------------------------------- model pieces, reusing the bot's own functions
def events(ctx, bot):
    return bot.open_events(ctx, {})


def daily_anchor(ctx, evs):
    """The bot's own anchor rule: nearest-closing OPEN daily with a crossing."""
    dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > ctx.now)
    if not dly:
        return None, "no_open_daily"
    e = evs[dly[0][1]]
    cx = G.crossing(e["rows"])
    if cx is None:
        return None, "daily_no_crossing"
    return {"x": cx["x"], "day": e["day"], "ev": dly[0][1], "src": "D"}, None


def weekly_anchor(ctx, evs):
    wk = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.WEEKLY and e["close"] > ctx.now)
    if not wk:
        return None, "no_open_weekly"
    e = evs[wk[0][1]]
    cx = G.crossing(e["rows"])
    if cx is None:
        return None, "weekly_no_crossing"
    return {"x": cx["x"], "day": e["day"], "ev": wk[0][1], "src": "W"}, None


def rung_fairs(e, shift, p):
    """fair P(YES) per rung exactly as `candidates` computes it (same expression), for every rung with a mid."""
    f = G.survival(e["rows"])
    out = {}
    for k, v, m in e["rows"]:
        if v is not None:
            out[m.id] = min(v + p.fair_cap, max(v - p.fair_cap, f(k - p.trust * shift)))
    return out


def eval_event(ctx, bot, e, anchor, curve, margin, trust=None):
    """Model view of event e from an anchor: centre mu, ladder crossing, shift, need, per-rung fair (bot's capped fair)."""
    p = bot.p
    cx = G.crossing(e["rows"])
    if cx is None:
        return None
    res = G.carry_forward(anchor["x"], anchor["day"], e["day"], curve, p, margin)
    if res is None:
        return None
    mu, sens = res
    shift = mu - cx["x"]
    fee = ctx.fee(e["rows"][cx["b"]][2].id, 0.5, 100) / 100.0
    need = max(p.min_shift, (fee + cx["hs"]) / cx["dens"] + p.margin_z * p.margin_sd * sens + p.interp)
    return {"mu": mu, "x": cx["x"], "shift": shift, "need": need, "sens": sens, "fairs": rung_fairs(e, shift, p)}


def ceil_cent(x):
    return math.ceil(x * 100.0 - 1e-9) / 100.0


def held_side_row(m, fair_y, qty, side="N"):
    """Numbers for the HELD NO side of rung m: market, model fair, exit fee (ceil to the cent per order, on the bid), half
    spread, edge vs mid and the exit test 'edge < -(fee + half spread)'. Returns None when the NO side is not quoted."""
    nb, na = m.nb, m.na
    if nb is None or na is None:
        return None
    fair_n = 1.0 - fair_y
    mid = 0.5 * (nb + na)
    hs = 0.5 * (na - nb)
    fee_order = ceil_cent(0.07 * nb * (1.0 - nb) * qty)
    fee_pc = fee_order / qty
    edge_mid = fair_n - mid
    ask_cost = na + ceil_cent(0.07 * na * (1.0 - na) * 100.0) / 100.0       # what re-buying one more would cost (fee on a 100-lot)
    return {"ask_cost": ask_cost, "net_entry_edge": fair_n - ask_cost, "nb": nb, "na": na, "mid": mid, "hs": hs, "fair_n": fair_n, "fee_order": fee_order, "fee_pc": fee_pc,
            "edge_mid": edge_mid, "thr": hs + fee_pc, "trig": edge_mid < -(hs + fee_pc), "hold_adv": fair_n - (nb - fee_pc)}


# ---------------------------------------------------------------- D/W/M event grouping (the bot itself ignores M)
import re  # noqa: E402
ID_ALL = re.compile(r"^(?:K:)?(KXAAAGAS[DWM])-(\d{2})([A-Z]{3})(\d{2})\d*-T?(\d+(?:\.\d+)?)$")


def all_events(ctx, series=("KXAAAGASD", "KXAAAGASW", "KXAAAGASM")):
    """Like the bot's open_events but also for the monthly ladder: {event: {ser, day, close, rows, ms}}."""
    evs = {}
    for m in ctx.markets:
        if m.series not in series:
            continue
        mt = ID_ALL.match(m.id or "")
        if mt is None or not m.close:
            continue
        k = G.MONTHS.find(mt.group(3))
        day = datetime.date(2000 + int(mt.group(2)), k // 3 + 1, int(mt.group(4))).toordinal()
        e = evs.setdefault(m.event, {"ser": m.series, "day": day, "close": m.close, "ms": []})
        e["ms"].append(m)
    for e in evs.values():
        e["rows"] = [(k, v, m) for k, v, m in sorted(
            ((float(m.strike["floor"]), G.rung_value(m), m) for m in e["ms"]
             if (m.strike or {}).get("floor") is not None and m.strike.get("type") in ("greater", "greater_or_equal")),
            key=lambda r: r[0])]
    return evs
