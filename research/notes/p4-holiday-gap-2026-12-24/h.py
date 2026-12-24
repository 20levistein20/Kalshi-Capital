"""Read-only replay harness for the P4 holiday-gap study. Nothing is written under data/.

Differences from the earlier harnesses (research/notes/p4-p406-d25-2026-12-24/common.py etc.):
  * the ctx IS engine.sdk.Context (the engine's own class), built from a view like engine.runner builds it;
  * ctx.perp / ctx.perp_hist come from the engine's own code: engine.perptape.update() (patched to work on in-memory
    copies of data/meta/perp_tape.json and perp_bars.json truncated to what existed BEFORE the frame, then this tick's
    quote appended exactly as the live engine does) feeding engine.perptape.PerpHistory;
  * the perp quote handed to the bots is the full recorded frame quote (open flag, bid, ask, last, ref, mark, cs ...).
Known limit: data/snaps frames keep only markets with vol24>0 or held/watched (engine/runner.py:538), so a bot's
live ctx.markets is a superset of the replayed one (live counter ids=[42,0] vs 22-24 here).
"""
import copy, datetime, glob, gzip, json, pathlib, sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from engine import perptape                                   # noqa: E402
from engine.model import Market, Obj                          # noqa: E402
from engine.sdk import Context, History                       # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as G       # noqa: E402
from strategies.p4_fuel import p4_diesel_passthrough_m2 as DM  # noqa: E402
from fund.subjects import subject_key                         # noqa: E402

UTC = datetime.timezone.utc
CFG = json.load(open(ROOT / "config/fund.json"))
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXDIESELD", "KXDIESELW")
SETTLED = json.load(open(ROOT / "data/meta/settled.json"))
TAPE_ALL = json.load(open(ROOT / "data/meta/perp_tape.json"))
BARS_ALL = json.load(open(ROOT / "data/meta/perp_bars.json"))
CAND_ALL = json.load(open(ROOT / "data/cache/perp_candles.json"))
ACC6 = json.load(open(ROOT / "data/accounts/P4-06.json"))
ACC5 = json.load(open(ROOT / "data/accounts/P4-05.json"))
POD_CAPITAL = 100000.0
OVERRIDE_TS, FLIP_TS = 1797937813.0, 1798046400.0     # margin 0.75 -> 0.93 (12-22 11:10Z), back to 0.75 (12-23 17:20Z): trader notes, as in earlier harness
W28 = "K:KXAAAGASW-26DEC28"
DW28 = "K:KXDIESELW-26DEC28"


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
        f["tick"] = k + 1                      # 233 ok frames, no gaps: last frame = tick 233 (data/health.json)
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
        else:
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


def perp_view(ts, perps, override=None, shock=None):
    """(perps dict of Obj, PerpHistory) as the engine would hold them at tick time ts (no look-ahead).
    override: {pid: {field: value}} for counterfactuals.
    shock: {ticker: (t_from, factor)} counterfactual 'the wholesale really moved by factor at t_from and stayed': multiplies bar
    mid/ref, tape bid/ask/last/ref and the quote's bid/ask/last/ref/mark for everything at or after t_from (a what-if, never data)."""
    perps = {pid: Obj(dict(q, **((override or {}).get(pid) or {}))) for pid, q in perps.items()}
    tape = {k: [r for r in v if r[0] < ts] if k != "_spread" else dict(v) for k, v in TAPE_ALL.items()}
    bars = {k: [r for r in v if r[0] < int(ts // 1800) * 1800] for k, v in BARS_ALL.items()}
    for tk, (t_from, fac) in (shock or {}).items():
        sc = lambda x: None if x is None else x * fac
        bars[tk] = [[r[0], sc(r[1]), sc(r[2])] + list(r[3:]) if r[0] >= t_from else r for r in bars[tk]]
        tape[tk] = [[r[0]] + [sc(x) for x in r[1:]] if r[0] >= t_from else r for r in tape[tk]]
        q = perps.get("P:" + tk)
        if q is not None and ts >= t_from:
            for fld in ("bid", "ask", "last", "ref", "mark"):
                if q.get(fld) is not None:
                    q[fld] = q[fld] * fac
    store = {"tape": tape, "bars": bars}
    orig = (perptape.read_json, perptape.write_json)
    perptape.read_json = lambda p, d=None: store["tape"] if str(p).endswith("perp_tape.json") else store["bars"]
    perptape.write_json = lambda p, o: None
    try:
        t2, b2 = perptape.update(pathlib.Path("/nonexistent"), perps, ts, CFG)
    finally:
        perptape.read_json, perptape.write_json = orig
    cand = {"ts": CAND_ALL["ts"], "candles": {t: [r for r in rows if r[0] + 3600 <= ts] for t, rows in CAND_ALL["candles"].items()}}
    return perps, perptape.PerpHistory(t2, b2, cand)


class Rep:
    """Replays one bot over frames with persistent memory, building the engine's Context each tick."""

    def __init__(self, cls, bot_id, fills, cash0, params=None):
        self.cls, self.bot_id, self.fills, self.cash0, self.params = cls, bot_id, fills, cash0, params or {}
        self.mem = {}

    def ctx_at(self, frames, i, mem=None, positions=None, cash=None, override=None, now=None, markets=None, shock=None):
        fr = frames[i]
        ts = fr["ts"] if now is None else now
        mem = self.mem if mem is None else mem
        mk = fr["markets"] if markets is None else markets
        by = {m.id: m for m in mk}
        if positions is None:
            positions, cash = book_at(self.fills, ts, self.cash0)
        perps, ph = perp_view(ts, fr["perps"], override, shock)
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


def bar_info(ctx, ticker):
    """(last bar ts, age minutes, n bars) of ctx.perp_hist(res='bars')."""
    b = ctx.perp_hist(ticker, res="bars")
    return (b[-1][0], (ctx.now - b[-1][0]) / 60.0, len(b)) if b else (None, None, 0)


def frozen_since(ctx, ticker):
    """ts of the first tape row of the trailing run in which mid, ref and last are all unchanged (what a bot could compute from ctx.perp_hist)."""
    ser = {f: ctx.perp_hist(ticker, field=f, res="tape") for f in ("mid", "ref", "last")}
    n = min(len(v) for v in ser.values())
    k = n - 1
    while k > 0 and all(ser[f][k - 1][1] == ser[f][n - 1][1] for f in ser):
        k -= 1
    return ser["mid"][k][0]
