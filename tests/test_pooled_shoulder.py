"""strategies/p8_flow/p8_daily_shoulder_pool.py: the pooled daily last-hour shoulder (Fable run 2027-01-01 12:45Z).

The file is one cell on six ladders. These tests pin what makes it that cell and not a neighbour: the six series,
the hour counted to the SETTLE instant (its WTI lag must equal the config's, which the bot cannot read), the band,
and the three caps that make six ladders at most three bets."""
import json
import pathlib

from engine.model import Market, Obj
from engine.sdk import split_token
from strategies.p8_flow.p8_daily_shoulder_pool import DailyShoulderPool

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOW = 1_800_000_000.0
SIX = {"KXAAAGASD", "KXBRENTD", "KXDIESELD", "KXGOLDD", "KXSILVERD", "KXWTI"}


def rung(series, day="27JAN05", k="T1", yb=0.14, ya=0.17, h=1.0, size=400.0, kind="greater", **kw):
    ev = f"K:{series}-{day}"
    return Market({"id": f"{ev}-{k}", "event": ev, "series": series, "close": NOW + h * 3600.0, "yb": yb, "ya": ya,
                   "ybs": size, "yas": size, "strike": {"type": kind, "floor": 1.0, "cap": None}, **kw})


class Ctx:
    def __init__(self, markets, positions=None, limits=None, cash=10_000.0):
        self.now, self.markets, self.cash = NOW, markets, cash
        self.limits = Obj(limits or {})
        self._pos = positions or {}
        self.orders, self.logs, self.watched = [], [], []

    @property
    def positions(self):
        return {k: Obj(v) for k, v in self._pos.items()}

    def get(self, tok):
        mid = split_token(tok)[0]
        return next((m for m in self.markets if m.id == mid), None)

    def pos(self, tok):
        return (self._pos.get(tok) or {}).get("q", 0.0)

    def cost_per(self, mid, px, maker=False):
        return px + 0.07 * px * (1.0 - px)

    def buy(self, tok, qty, fair, limit=None, **kw):
        self.orders.append({"tok": tok, "qty": qty, "fair": fair, "limit": limit})

    def watch(self, *mids):
        self.watched.extend(mids)

    def log(self, msg):
        self.logs.append(msg)


def run(markets, **kw):
    ctx = Ctx(markets, **kw)
    DailyShoulderPool().on_tick(ctx)
    return ctx


def spent(ctx):
    return sum(o["qty"] * ctx.cost_per(None, o["limit"]) for o in ctx.orders)


def test_the_settle_lag_is_the_configs():
    fine = json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8"))["fine"]
    want_lag = {k: float(v) for k, v in fine["settle_offset_s"].items() if k in SIX}
    want_since = {k: float(v) for k, v in fine["settle_offset_since"].items() if k in SIX}
    assert DailyShoulderPool.PARAMS["settle_lag_s"] == want_lag
    assert DailyShoulderPool.PARAMS["settle_lag_since"] == want_since


def test_only_the_six_ladders_trade_and_natgas_copper_ttf_do_not():
    ms = [rung(s) for s in sorted(SIX)] + [rung("KXNATGASD"), rung("KXCOPPERD"), rung("KXTTFD"), rung("KXGOLDW")]
    ctx = run(ms)
    assert set(DailyShoulderPool.GROUPS) == SIX
    bought = {o["tok"].split(":")[1].split("-")[0] for o in ctx.orders}
    assert bought and bought <= SIX
    assert all(o["tok"].endswith(":N") and o["limit"] == round(1.0 - 0.14, 4) for o in ctx.orders)
    assert all(0.0 < o["fair"] < 0.14 for o in ctx.orders)        # the fair is a shrink of the mid, below the bid


def test_the_hour_is_counted_to_the_settle_instant_for_wti():
    since = DailyShoulderPool.PARAMS["settle_lag_since"]["KXWTI"]
    assert NOW > since
    # stated close 5 h away, settle 1 h away: inside the window
    assert len(run([rung("KXWTI", h=5.0)]).orders) == 1
    # stated close 1 h away: the print was three hours ago, the ladder is decided, nothing is sold
    assert run([rung("KXWTI", h=1.0)]).orders == []
    # the engine's own stamp wins over the params
    assert len(run([rung("KXWTI", h=9.0, st=NOW + 3600.0)]).orders) == 1
    # a close from before the venue moved the close has no lag (the history replay's clock)
    old = rung("KXWTI", h=1.0)
    s = DailyShoulderPool({"settle_lag_since": {"KXWTI": NOW + 10 * 3600.0}})
    assert s.settle_at(old) == old.close


def test_the_window_and_the_band():
    assert run([rung("KXGOLDD", h=0.4)]).orders == []              # too late
    late = run([rung("KXGOLDD", h=1.6)])                           # not yet: watched so depth arrives, not bought
    assert late.orders == [] and late.watched
    assert run([rung("KXGOLDD", h=2.0)]).watched == []
    assert run([rung("KXGOLDD", yb=0.26, ya=0.28)]).orders == []   # mid 27c: above the band
    assert run([rung("KXGOLDD", yb=0.07, ya=0.09)]).orders == []   # mid 8c: below it
    assert run([rung("KXGOLDD", yb=0.10, ya=0.17)]).orders == []   # 7c wide
    assert run([rung("KXGOLDD", kind="less")]).orders == []        # not an 'above' rung
    assert run([rung("KXGOLDD", yb=None)]).orders == []            # one-sided


def test_event_group_and_open_caps_hold():
    p = DailyShoulderPool.PARAMS
    # one event, three rungs in the cell: two are bought, the event cap is split and never passed
    one = run([rung("KXBRENTD", k=f"T{i}", yb=0.12 + 0.02 * i, ya=0.15 + 0.02 * i, size=5000.0) for i in range(3)])
    assert len(one.orders) == 2 and spent(one) <= p["event_cap_usd"] + 1e-6
    # Brent and WTI are one group
    crude = run([rung("KXBRENTD", size=5000.0), rung("KXWTI", h=5.0, size=5000.0)])
    assert len(crude.orders) == 2 and spent(crude) <= p["group_cap_usd"] + 1e-6
    # all six ladders on one afternoon: three groups, the open cap on top
    allsix = run([rung(s, h=5.0 if s == "KXWTI" else 1.0, size=5000.0) for s in sorted(SIX)])
    assert spent(allsix) <= min(p["open_cap_usd"], 3 * p["group_cap_usd"]) + 1e-6
    # a King's bonus does not lift a cap; a halved desk halves it
    assert spent(run([rung("KXGOLDD", size=5000.0)], limits={"size_mult": 4.0})) <= p["event_cap_usd"] + 1e-6
    assert spent(run([rung("KXGOLDD", size=5000.0)], limits={"size_mult": 0.5})) <= 0.5 * p["event_cap_usd"] + 1e-6
    # the engine's own limits and the displayed size bind too
    assert spent(run([rung("KXGOLDD", size=5000.0)], limits={"market_loss": 20.0})) <= 20.0 + 1e-6
    thin = run([rung("KXGOLDD", size=9.0)])
    assert [o["qty"] for o in thin.orders] == [4]                  # half of what is displayed
    assert run([rung("KXGOLDD")], limits={"blocked": "halt"}).orders == []


def test_a_held_rung_is_not_bought_twice_and_counts_against_the_caps():
    m = rung("KXSILVERD", size=5000.0)
    held = {m.token("N"): {"q": 100.0, "avg": 0.86, "mm": {"event": m.event}}}
    assert run([m], positions=held).orders == []
    # a second rung of the same event only gets what the event cap has left
    other = rung("KXSILVERD", k="T2", size=5000.0)
    ctx = run([m, other], positions=held)
    assert [o["tok"] for o in ctx.orders] == [other.token("N")]
    assert spent(ctx) <= DailyShoulderPool.PARAMS["event_cap_usd"] - 86.0 + 1e-6
    # gold held to the group cap blocks silver; a position whose market left the universe is read from its token
    gone = {"K:KXGOLDD-27JAN05-T9:N": {"q": 250.0, "avg": 0.85}}
    assert run([m], positions=gone).orders == []
