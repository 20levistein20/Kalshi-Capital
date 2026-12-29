"""`stale_ref`: an OPEN perp whose reference (index) price has not been re-stamped for more than 300 s.

Measured on the ledger (2026-12-19..29, 11,963 open rows with a ref_ts): the venue keeps `is_open` true through CME's
22:00-23:00Z break, the Christmas holiday and weekends (silver, aluminum, platinum, palladium) while the index stays
frozen and `halt_sources` is never set; the book keeps moving. ops/requests/P6-ref-ts-after-frame-ts.md.
Adapter: `stale_ref: 1` only when open and stale (the key is absent otherwise, so a healthy record is unchanged).
SDK: `ctx.perp_ref_stale(ticker)`. The stored bars, the tape and every existing output are untouched."""
import json

from engine.adapters import perps as A
from engine.model import Obj
from engine.perptape import PerpHistory, bar_flags
from engine.sdk import Context
from kc_helpers import NOW, cfg

TS = 1798500000.0                                   # the fetch moment in these tests


def _raw(ref_age=2.0, is_open=True, **kw):
    """A raw margin market whose reference price was stamped `ref_age` seconds before TS (None: no stamp)."""
    ref = {"price": "0.8111"}
    if ref_age is not None:
        ref["ts_ms"] = int((TS - ref_age) * 1000)
    m = {"ticker": "KXWTIFUTURE", "title": "WTI", "asset_class": "Energy", "bid": "0.8100", "ask": "0.8110",
         "price": "0.8105", "contract_size": "0.010000", "reference_price": ref, "settlement_mark_price": {"price": "0.8111"},
         "schedule": {"is_open": is_open, "next_open_ts": None, "next_close_ts": None}, "tick_size": "0.0001",
         "minimum_quantity": "0.01", "status": "active"}
    m.update(kw)
    return m


SPEC = {"grp": "CRUDE", "und": "WTI"}


def test_default_threshold_is_300_seconds():
    assert A.STALE_REF_S == 300.0 and A.stale_ref_s(None) == 300.0 and A.stale_ref_s({}) == 300.0
    assert A.stale_ref_s({"perps": {}}) == 300.0 and A.stale_ref_s({"perps": {"stale_ref_s": 90}}) == 90.0
    for bad in (0, -5, "x", None):                                      # unusable override: the default
        assert A.stale_ref_s({"perps": {"stale_ref_s": bad}}) == 300.0
    assert "stale_ref_s" not in cfg().get("perps", {})                  # the default lives in code, not in fund.json


def test_open_perp_with_a_frozen_index_is_flagged():
    n = A.normalise(_raw(ref_age=3483), SPEC, TS)                        # the 12-28 22:00-23:00Z copper / silver case
    assert n["stale_ref"] == 1 and n["open"] == 1
    assert A.normalise(_raw(ref_age=272878), SPEC, TS)["stale_ref"] == 1  # silver frozen from 12-24 18:44Z


def test_threshold_boundary_is_strict():
    assert "stale_ref" not in A.normalise(_raw(ref_age=300.0), SPEC, TS)
    assert A.normalise(_raw(ref_age=300.5), SPEC, TS)["stale_ref"] == 1
    assert A.normalise(_raw(ref_age=100.0), SPEC, TS, 60.0)["stale_ref"] == 1      # a tighter threshold passed in
    assert "stale_ref" not in A.normalise(_raw(ref_age=100.0), SPEC, TS, 600.0)


def test_healthy_closed_unstamped_and_future_records_get_no_flag_and_are_byte_identical():
    base = A.normalise(_raw(ref_age=2.0), SPEC)                           # the old call: no clock at all
    assert "stale_ref" not in base
    for n in (A.normalise(_raw(ref_age=2.0), SPEC, TS),                  # fresh
              A.normalise(_raw(ref_age=-40.0), SPEC, TS),                # ref_ts after the clock: fresh (perps-last era)
              A.normalise(_raw(ref_age=None), SPEC, TS)):                # no ref_ts: cannot tell, not flagged
        assert "stale_ref" not in n
    assert json.dumps(A.normalise(_raw(ref_age=2.0), SPEC, TS), sort_keys=False) == json.dumps(
        A.normalise(_raw(ref_age=2.0), SPEC), sort_keys=False)            # same keys, same order, same bytes
    assert "stale_ref" not in A.normalise(_raw(ref_age=99999.0, is_open=False), SPEC, TS)   # closed: simply closed
    # without a schedule the status decides `open`; a stale ref on an active perp is flagged, an inactive one is not
    nosched = {k: v for k, v in _raw(ref_age=5000).items() if k != "schedule"}
    assert A.normalise(nosched, SPEC, TS)["stale_ref"] == 1
    assert "stale_ref" not in A.normalise(dict(nosched, status="closed"), SPEC, TS)


def test_flag_changes_nothing_else_on_the_record():
    old = A.normalise(_raw(ref_age=3483), SPEC)
    new = A.normalise(_raw(ref_age=3483), SPEC, TS)
    assert {k: v for k, v in new.items() if k != "stale_ref"} == old and list(new)[:-1] == list(old)


def test_fetch_markets_stamps_the_flag_with_the_response_clock_and_the_config_override():
    pages = {"markets": [_raw(ref_age=4000), dict(_raw(ref_age=10), ticker="KXBRENTFUTURE"),
                         dict(_raw(ref_age=200), ticker="KXGOLDPERP")]}
    c = {"perps": {"tickers": {"KXWTIFUTURE": SPEC, "KXBRENTFUTURE": SPEC, "KXGOLDPERP": SPEC}}}
    out, st = A.fetch_markets(c, lambda url: pages, clock=lambda: TS)
    assert out["P:KXWTIFUTURE"]["stale_ref"] == 1
    assert "stale_ref" not in out["P:KXBRENTFUTURE"] and "stale_ref" not in out["P:KXGOLDPERP"]
    c2 = {"perps": dict(c["perps"], stale_ref_s=120)}
    out2, _ = A.fetch_markets(c2, lambda url: pages, clock=lambda: TS)
    assert out2["P:KXGOLDPERP"]["stale_ref"] == 1 and "stale_ref" not in out2["P:KXBRENTFUTURE"]
    # the single-market fallback (the list call did not return the perp) applies the same test
    only = {"markets": []}

    def http(url):
        return _raw(ref_age=4000) if "/margin/markets/KXWTIFUTURE" in url else only
    out3, st3 = A.fetch_markets({"perps": {"tickers": {"KXWTIFUTURE": SPEC}}}, http, clock=lambda: TS)
    assert out3["P:KXWTIFUTURE"]["stale_ref"] == 1


def test_fetch_markets_default_clock_is_the_wall_clock_and_a_fixed_world_is_not_flagged():
    # a sim response stamped far in the past would be "stale" against the wall clock only if it carried a ref_ts:
    # this one carries none, so the default clock cannot flag it
    pages = {"markets": [_raw(ref_age=None)]}
    out, _ = A.fetch_markets({"perps": {"tickers": {"KXWTIFUTURE": SPEC}}}, lambda url: pages)
    assert "stale_ref" not in out["P:KXWTIFUTURE"]


# ---- the SDK helper -------------------------------------------------------------------------------------------------
def _ctx(now=TS, conf=None, **quotes):
    perps = {"P:" + t: Obj(dict(q, ticker=t)) for t, q in quotes.items()}
    view = {"markets": [], "by_id": {}, "perps": perps, "perp_hist": PerpHistory({}, {}, None)}
    return Context(now=now, tick=1, bot="B", pod="P6", cfg=conf or cfg(), acct={"mem": {}}, equity=10000.0, view=view,
                   history=None)


def test_ctx_perp_ref_stale_reads_the_flag_or_the_ref_ts():
    ctx = _ctx(FLAG={"open": 1, "stale_ref": 1, "ref_ts": TS - 5},                 # the flag alone is enough
               OLD={"open": 1, "ref_ts": TS - 3483},                               # a frame without the flag: derived
               FRESH={"open": 1, "ref_ts": TS - 4}, FUT={"open": 1, "ref_ts": TS + 40},
               NOTS={"open": 1}, SHUT={"open": 0, "ref_ts": TS - 99999},
               SHUTFLAG={"open": 0, "stale_ref": 1, "ref_ts": TS - 99999})
    assert ctx.perp_ref_stale("FLAG") is True and ctx.perp_ref_stale("OLD") is True
    assert ctx.perp_ref_stale("FRESH") is False and ctx.perp_ref_stale("FUT") is False
    assert ctx.perp_ref_stale("NOTS") is False and ctx.perp_ref_stale("SHUT") is False
    assert ctx.perp_ref_stale("SHUTFLAG") is False and ctx.perp_ref_stale("NOPE") is False
    assert all(isinstance(ctx.perp_ref_stale(t), bool) for t in ("FLAG", "OLD", "NOTS", "NOPE"))


def test_ctx_perp_ref_stale_follows_the_config_override_and_leaves_perp_ref_age_alone():
    c = cfg()
    q = {"open": 1, "ref_ts": TS - 200}
    assert _ctx(conf=c, T=q).perp_ref_stale("T") is False
    c2 = json.loads(json.dumps(c))
    c2.setdefault("perps", {})["stale_ref_s"] = 120
    assert _ctx(conf=c2, T=q).perp_ref_stale("T") is True
    assert _ctx(conf=c, T=q).perp_ref_age("T") == 200.0 and _ctx(conf=c, T={"open": 1}).perp_ref_age("T") is None


def test_bar_flags_are_unchanged_by_the_new_key():
    rows = [[1000.0, 1.0, 0.99, 0.01, 1], [2800.0, 1.0, 0.99, 0.01, 1], [4600.0, 1.2, 0.99, 0.01, 0]]
    assert bar_flags(rows) == [(1, 0), (1, 1), (0, 0)]
