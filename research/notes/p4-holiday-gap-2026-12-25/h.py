"""Read-only replay harness for the P4 holiday-gap study of 2026-12-25 (paper; measurement only; nothing is written under data/).

Run every script of this folder as `python3 -I <script>` from any directory: each one adds its own folder and the repo root to sys.path.

Reuses the 12-24 harness (research/notes/p4-holiday-gap-2026-12-24/h.py) with these changes for the engine as of Engineering's 12-25 commit 2042db86:
  * engine.perptape.PerpHistory is built the way engine/runner.py now builds it: PerpHistory(tape, bars, candles, now=ts, bar_s=1800)
    (the engine itself then cuts candles at ts <= now and exposes the bar open/stale flags, open_only, ctx.perp_hist(...)).
  * ctx IS engine.sdk.Context; ctx.perp / ctx.perp_hist / ctx.perp_ref_age / ctx.perp_realized_vol are the engine's own code.
  * the perp quote handed to the bots is the full recorded frame quote; counterfactual overrides/shocks are labelled what-ifs.
Known limits: data/snaps keep only markets with vol24>0 or held/watched (runner.py:_compact + 541) so ctx.markets is a subset of the live one
(live counter ids=[42,0] vs 22-24 here); the ledger quotes carry ref_ts/next_open/next_close = None in every frame up to tick 239.
"""
import copy, datetime, glob, gzip, json, pathlib, sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(HERE), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
from engine import perptape                                   # noqa: E402
from engine.model import Market, Obj                          # noqa: E402
from engine.sdk import Context, History                       # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as G       # noqa: E402
from strategies.p4_fuel import p4_diesel_passthrough_m2 as DM  # noqa: E402
from fund.subjects import subject_key                         # noqa: E402

UTC = datetime.timezone.utc
CFG = json.load(open(ROOT / "config/fund.json"))
BAR_S = float(CFG["perps"].get("bar_minutes", 30)) * 60.0
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXDIESELD", "KXDIESELW")
SETTLED = json.load(open(ROOT / "data/meta/settled.json"))
TAPE_ALL = json.load(open(ROOT / "data/meta/perp_tape.json"))
BARS_ALL = json.load(open(ROOT / "data/meta/perp_bars.json"))
CAND_ALL = json.load(open(ROOT / "data/cache/perp_candles.json"))
ACC6 = json.load(open(ROOT / "data/accounts/P4-06.json"))
ACC5 = json.load(open(ROOT / "data/accounts/P4-05.json"))
POD_CAPITAL = 100000.0
# margin 0.75 -> 0.93 (12-22 11:10Z) -> back to 0.75 (12-23 17:20Z): trader notes, as in the earlier harnesses; the scenario "0.93" below forks at 12-24 00:00Z
OVERRIDE_TS, FLIP_TS = 1797937813.0, 1798046400.0
DAY1224 = 1798070400.0                                        # 2026-12-24 00:00Z
CLOSE_TS = 1798137989                                         # first frozen tape row (both perps), 12-24 18:46:29Z
FIRST_TS = 1798135200.0                                       # 2026-12-24 18:00:00Z: frames from here on
W28, DW28 = "K:KXAAAGASW-26DEC28", "K:KXDIESELW-26DEC28"


def T(ts, f="%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime(f)


def margin_at(ts):
    return 0.93 if OVERRIDE_TS < ts <= FLIP_TS else 0.75


def load_frames():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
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
        out.append({"ts": s["ts"], "markets": mk, "perps": s.get("perps") or {}})
    out.sort(key=lambda f: f["ts"])
    for k, f in enumerate(out):
        f["tick"] = k + 1                      # ok frames are ticks 1..N without gaps (data/health.json tick = N)
    return out


def fills_of(bot):
    out = []
    for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(f):
            if f'"{bot}"' in line:
                r = json.loads(line)
                if r["bot"] == bot:
                    out.append(r)
    out.sort(key=lambda r: r["ts"])
    return out


def book_at(fills, ts, cash0):
    pos, cash = {}, cash0
    for r in fills:
        if r["ts"] >= ts:
            break
        q, a = pos.get(r["inst"], (0.0, 0.0))
        if r["side"] == "buy":
            pos[r["inst"]] = (q + r["qty"], (q * a + r["qty"] * r["px"]) / (q + r["qty"]))
            cash -= r["qty"] * r["px"] + r["fee"]
        elif r["side"] == "sell":
            pos[r["inst"]] = (q - r["qty"], a)
            cash += r["qty"] * r["px"] - r["fee"]
    return {k: v for k, v in pos.items() if v[0] > 1e-9}, cash


def equity_of(pos, cash, by):
    e = cash
    for tok, (q, _a) in pos.items():
        m = by.get(tok[:-2])
        if m is not None:
            e += q * ((m.yb if tok.endswith(":Y") else m.nb) or 0.0)
    return e


def perp_view(ts, perps, override=None, shock=None, bid_drop=None):
    """(perps dict of Obj, PerpHistory) as the engine would hold them at tick time ts (no look-ahead).
    override: {pid: {field: value}} for counterfactual quote fields.
    shock: {ticker: (t_from, factor)}: what-if 'the wholesale really moved by factor at t_from and stayed' (bars mid/ref, tape, quote).
    bid_drop: {ticker: (t_from, dollars)}: what-if 'the closed book's BID is `dollars` lower from t_from' (ref and ask untouched), the way RBOB's
              closed book moved at 12-25 00:00Z: bars mid -= dollars/2, tape bid -= dollars, quote bid -= dollars."""
    perps = {pid: Obj(dict(q, **((override or {}).get(pid) or {}))) for pid, q in perps.items()}
    tape = {k: [r for r in v if r[0] < ts] if k != "_spread" else dict(v) for k, v in TAPE_ALL.items()}
    bars = {k: [list(r) for r in v if r[0] < int(ts // BAR_S) * BAR_S] for k, v in BARS_ALL.items()}
    for tk, (t_from, fac) in (shock or {}).items():
        sc = lambda x: None if x is None else x * fac
        bars[tk] = [[r[0], sc(r[1]), sc(r[2])] + list(r[3:]) if r[0] >= t_from else r for r in bars[tk]]
        tape[tk] = [[r[0]] + [sc(x) for x in r[1:]] if r[0] >= t_from else r for r in tape[tk]]
        q = perps.get("P:" + tk)
        if q is not None and ts >= t_from:
            for fld in ("bid", "ask", "last", "ref", "mark"):
                if q.get(fld) is not None:
                    q[fld] = q[fld] * fac
    for tk, (t_from, d) in (bid_drop or {}).items():
        bars[tk] = [[r[0], r[1] - d / 2.0] + list(r[2:]) if r[0] >= t_from else r for r in bars[tk]]
        tape[tk] = [[r[0], r[1] - d] + list(r[2:]) if r[0] >= t_from else r for r in tape[tk]]
        q = perps.get("P:" + tk)
        if q is not None and ts >= t_from and q.get("bid") is not None:
            q["bid"] = q["bid"] - d
    store = {"tape": tape, "bars": bars}
    orig = (perptape.read_json, perptape.write_json)
    perptape.read_json = lambda p, d=None: store["tape"] if str(p).endswith("perp_tape.json") else store["bars"]
    perptape.write_json = lambda p, o: None
    try:
        t2, b2 = perptape.update(pathlib.Path("/nonexistent"), perps, ts, CFG)
    finally:
        perptape.read_json, perptape.write_json = orig
    return perps, perptape.PerpHistory(t2, b2, CAND_ALL, now=ts, bar_s=BAR_S)


class Rep:
    """Replays one bot over frames with persistent memory, building the engine's Context each tick."""

    def __init__(self, cls, bot_id, fills, cash0, params=None):
        self.cls, self.bot_id, self.fills, self.cash0, self.params = cls, bot_id, fills, cash0, params or {}
        self.mem = {}

    def ctx_at(self, frames, i, mem=None, positions=None, cash=None, override=None, now=None, markets=None, shock=None, bid_drop=None):
        fr = frames[i]
        ts = fr["ts"] if now is None else now
        mem = self.mem if mem is None else mem
        mk = fr["markets"] if markets is None else markets
        by = {m.id: m for m in mk}
        if positions is None:
            positions, cash = book_at(self.fills, ts, self.cash0)
        perps, ph = perp_view(ts, fr["perps"], override, shock, bid_drop)
        pos = {}
        for tok, (q, avg) in positions.items():
            m = by.get(tok[:-2])
            pos[tok] = {"q": q, "avg": avg, "subj": subject_key(m) if m else None}
        eq = equity_of(positions, cash, by)
        view = {"markets": mk, "by_id": by, "trades": {}, "ext": {}, "settled": {k: v[0] for k, v in SETTLED.items() if v[1] <= ts},
                "ok": True, "perps": perps, "perp_hist": ph, "rules": {}}
        acct = {"mem": mem, "cash": cash, "pos": pos, "orders": [], "watch": [], "perp": {}}
        lim = {"size_mult": 1.0, "subject_loss": min(0.015 * POD_CAPITAL, 0.30 * 4975.8), "market_loss": 0.005 * POD_CAPITAL,
               "blocked": None, "room": 4975.8}
        return Context(now=ts, tick=fr["tick"], bot=self.bot_id, pod="P4", cfg=CFG, acct=acct, equity=eq, view=view,
                       history=History([]), limits=lim)

    def step(self, frames, i, params=None, **kw):
        bot = self.cls(dict(self.params, **(params or {})))
        ctx = self.ctx_at(frames, i, **kw)
        bot.on_tick(ctx)
        return bot, ctx


def last_open_bar_ts(ctx, ticker):
    """ts of the newest bar that is open and not stale (the engine's own filter), or None."""
    s = ctx.perp_hist(ticker, res="bars", open_only=True)
    return s[-1][0] if s else None
