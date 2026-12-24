"""Shared helper (read-only). Reuses the audit harness; perp bars = the engine's own data/meta/perp_bars.json for
finished 30-min slots, plus the frame's own quote for the slot that was open at the tick (engine/perptape.update)."""
import sys, json, math, pathlib, hashlib, gzip
sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research/notes/p4-live-bot-audit-2026-12-23"))
from common import *
from engine.sdk import mean, stdev, prob_above_normal, strike_prob
OUT = pathlib.Path(__file__).resolve().parent
PB = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXDIESELFUTURE"]
ACC = json.load(open(ROOT / "data/accounts/P4-05.json"))
FILLS = [json.loads(l) for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))) for l in open(f) if '"P4-05"' in l]
TOK = "K:KXDIESELW-26DEC28-T4.92:Y"

class ECtx(Ctx):
    def _bars(self, ticker, field):
        assert ticker == "KXDIESELFUTURE"
        slot = int(self.now // 1800) * 1800
        cs = self._frames[self._i]["diesel"].get("cs") or 1.0
        d = {r[0]: r[1] / cs for r in PB if r[0] < slot}
        q = self._frames[self._i]["diesel"]
        b, a = q.get("bid"), q.get("ask")
        v = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last") or q.get("ref"))
        d[slot] = v / cs
        return sorted(d.items())
    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False):
        assert res == "bars" and und
        bars = self._bars(ticker, field)
        return bars[-n:] if n else bars

def held(ts):
    pos, cash = {}, 5000.0
    for r in FILLS:
        if r["ts"] < ts and r["side"] == "buy":
            pos[r["inst"]] = (r["qty"], r["px"]); cash -= r["qty"] * r["px"] + r["fee"]
    return pos, cash

def equity(pos, cash, f):
    by = {m.id: m for m in f["markets"]}
    return equity_of(pos, cash, by)

frames = load_frames()
START = next(i for i, f in enumerate(frames) if f["ts"] >= ACC["born"] - 1)

def make_ctx(cls, i, mem):
    f = frames[i]
    pos, cash = held(f["ts"])
    return cls(frames, i, mem, pos, equity=equity(pos, cash, f), cash=cash, settled=settled_at(f["ts"]))

def weekly(ctx):
    ws = {}
    for m in ctx.markets:
        if m.series == "KXDIESELW" and m.event.endswith("26DEC28") and m.close and m.strike and m.strike.get("floor") is not None:
            ws.setdefault(m.event, []).append(m)
    return next(iter(ws.values()), None)

def parts(bot, ctx, book, bars, settle, lvl=None, t0=None, tg=None, mg=None):
    """Decomposition of bot.centre (asserted equal by the caller)."""
    p = bot.p
    key = max(book, key=float)
    l, width, _ = book[key]
    s = float(key) + ctx.memory.get("off", 18000.0)
    src = "last_print"
    anc = bot.ladder_anchor(ctx)
    if anc is not None and anc[1] > s and anc[1] <= settle:
        l, s, src = anc[0], anc[1], "D_ladder"
    lvl = l if lvl is None else lvl
    t0 = s if t0 is None else t0
    mgl, msd = bot.retail_margin(book)
    mg = mgl if mg is None else mg
    tg = bot.target(bars, ctx.now, settle) if tg is None else tg
    days = (settle - t0) / 86400.0
    base = bot.reach(lvl, tg + mg, days)
    errs = bot.model_errors(ctx, book, bars, mg)
    corr = 0.5 * mean([e / g for e, g in errs]) * min(days, 3.0) if errs else 0.0
    return dict(src=src, lvl=lvl, t0=t0, tg=tg, mg=mg, days=days, base=base, corr=corr, mu=base + corr, n_errs=len(errs))
