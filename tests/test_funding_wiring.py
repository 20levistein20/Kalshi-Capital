"""apply_funding's opt-in commodity rule (engine/perps.py funding_rule_for / commodity_charge / premium_samples).

The switch is perps.funding_rule + perps.funding_effective_from; the default must charge exactly what the old code did
(`_old_apply_funding` below is a verbatim copy of apply_funding before the wiring). ops/requests/ENG-perp-funding-rule.md."""
import copy
import json
import logging
import pathlib
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from engine import perps as P    # noqa: E402
from engine.model import new_account    # noqa: E402
from kc_helpers import NOW, cfg    # noqa: E402


def utc(y, mo, d, h=0, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc).timestamp()


def _old_apply_funding(acct, quotes, cfg, prev_ts, now):          # verbatim: engine/perps.py before the wiring
    pc = cfg.get("perps") or {}
    if prev_ts is None or now <= prev_ts:
        return []
    instants = P.funding_instants(prev_ts, now, pc)
    if not instants:
        return []
    paid = []
    for t, p in list(P.book_of(acct).items()):
        qt = quotes.get("P:" + t)
        if qt is None:
            continue
        rate = P.funding_rate(qt, pc)
        px = qt.get("mark") or qt.get("ref") or qt.get("last") or p["avg"]
        amt = 0.0
        for _ in instants:
            amt += p["q"] * px * rate                            # > 0: the position pays
        if abs(amt) > 0:
            acct["cash"] -= amt
            acct["real"] = acct.get("real", 0.0) - amt
            p["fund"] = p.get("fund", 0.0) + amt
            p["real"] -= amt
            acct["funding"] = acct.get("funding", 0.0) + amt
            paid.append((t, amt))
    return paid


GOLD, WTI = "KXGOLDPERP", "KXWTIFUTURE"


def _acct(q_gold=100.0, q_wti=1000.0):
    a = new_account("B1", "P2", 100000.0, NOW)
    a["perp"] = {}
    if q_gold:
        a["perp"][GOLD] = {"q": q_gold, "avg": 100.0, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "PRECIOUS"}
    if q_wti:
        a["perp"][WTI] = {"q": q_wti, "avg": 0.81, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE"}
    return a


def _quotes(prem=0.003):
    """Rich books (premium 30 bp, open): the legacy rule charges plenty at every 0/8/16 ET instant."""
    return {"P:" + GOLD: {"bid": 100.0 * (1 + prem) - 0.01, "ask": 100.0 * (1 + prem) + 0.01, "ref": 100.0, "mark": 100.0, "open": 1},
            "P:" + WTI: {"bid": 0.8150, "ask": 0.8152, "ref": 0.81, "mark": 0.81, "open": 1}}


def _replay(fn, c, t0, t1, step=3600.0, quotes=None, acct=None, **kw):
    a = acct or _acct()
    q = quotes or _quotes()
    out, t = [], t0
    while t < t1:
        out.append(fn(a, q, c, t, min(t + step, t1), **kw))
        t += step
    return a, out


def _with(c, rule, eff=None, **extra):
    c = copy.deepcopy(c)
    c["perps"]["funding_rule"] = rule
    c["perps"]["funding_effective_from"] = eff
    c["perps"].update(extra)
    return c


# Fri 2026-12-18 14:00Z (just before Fri's 15:00Z = 10:00 ET instant) to Thu 12-24 16:00Z; EST so 10:00 ET = 15:00Z
T0, T1 = utc(2026, 12, 18, 14), utc(2026, 12, 24, 16)
SAMPLES = {GOLD: [
    (utc(2026, 12, 18, 14), 0.5),                                # before Friday's instant: belongs to Friday's window, but...
    (utc(2026, 12, 18, 16), 0.0010), (utc(2026, 12, 18, 20), 0.0020),      # Fri 12-18 window (Fri 15:00, Mon 15:00] = 72 h
    (utc(2026, 12, 20, 23, 30), 0.0030), (utc(2026, 12, 21, 14), 0.0040),  # Sun evening reopen, Monday morning
    (utc(2026, 12, 21, 15, 30), 0.05), (utc(2026, 12, 22, 10), 0.05), (utc(2026, 12, 22, 12), 0.05),   # Tue window: clamp
    (utc(2026, 12, 22, 16), 0.00001), (utc(2026, 12, 23, 10), 0.00002), (utc(2026, 12, 23, 12), 0.00003),   # Wed: on the deadband
    (utc(2026, 12, 23, 16), 0.01), (utc(2026, 12, 24, 12), 0.01),                                        # Thu: two observations
]}
MON, TUE, WED, THU = [utc(2026, 12, d, 15) for d in (21, 22, 23, 24)]


def test_default_config_charges_exactly_what_the_old_code_did():
    c = cfg()
    assert "legacy" == c["perps"]["funding_rule"]["default"] == c["perps"]["funding_rule"]["METALS"]
    assert c["perps"]["funding_effective_from"] is None
    P.check_funding_rule(c["perps"])
    for t in c["perps"]["tickers"]:
        assert P.funding_rule_for(t, c["perps"]) == "legacy"
    old_a, old_paid = _replay(_old_apply_funding, c, T0, T1)
    new_a, new_paid = _replay(P.apply_funding, c, T0, T1)
    assert new_paid == old_paid and any(old_paid)                       # exact float equality, tick by tick
    assert new_a == old_a                                               # cash, real, funding, per-position fund
    # the config key absent altogether, and samples handed in, change nothing either
    bare = copy.deepcopy(c)
    for k in ("funding_rule", "funding_effective_from", "funding_commodity"):
        bare["perps"].pop(k)
    assert _replay(P.apply_funding, bare, T0, T1)[1] == old_paid
    assert _replay(P.apply_funding, c, T0, T1, premiums=SAMPLES)[1] == old_paid
    # one call over the whole span, and a coarse step, agree with the old code too
    assert P.apply_funding(_acct(), _quotes(), c, T0, T1) == _old_apply_funding(_acct(), _quotes(), c, T0, T1)
    assert _replay(P.apply_funding, c, T0, T1, step=86400.0)[1] == _replay(_old_apply_funding, c, T0, T1, step=86400.0)[1]


def test_explicit_legacy_and_effective_from_past_is_still_legacy():
    c = _with(cfg(), {"default": "legacy", "METALS": "legacy"}, "2026-12-01T00:00:00Z")
    assert _replay(P.apply_funding, c, T0, T1, premiums=SAMPLES)[1] == _replay(_old_apply_funding, c, T0, T1)[1]


def test_metals_commodity_window_by_window():
    c = _with(cfg(), {"default": "legacy", "METALS": "commodity"}, "2026-12-01T00:00:00Z")
    got = {}
    a = _acct(q_wti=0)
    q = _quotes()
    for inst in (utc(2026, 12, 18, 15), MON, TUE, WED, THU):            # one funding instant per call, so each is isolated
        got[inst] = sum(x for _, x in P.apply_funding(a, q, c, inst - 60, inst + 60, premiums=SAMPLES))
    assert got[utc(2026, 12, 18, 15)] == pytest.approx(100 * 100 * 0.02)   # window holds the 0.5 premium: clamp, +2%
    assert got[MON] == pytest.approx(100 * 100 * 0.0025)                   # 72 h window, equal-weight mean of four samples
    assert got[TUE] == pytest.approx(100 * 100 * 0.02)                     # mean 5% clamped to the 2% cap
    assert WED not in got or got[WED] == 0.0                               # mean 0.002% sits ON the deadband: zero, nothing paid
    assert got[THU] == pytest.approx(100 * 100 * 0.01)                     # two observations, default floor 1: mean 1%
    # observation floor: with min_obs 3, Thursday's two observations -> rate zero; Monday (4) and Tuesday (3) still charge
    c3 = _with(cfg(), {"METALS": "commodity"}, "2026-12-01T00:00:00Z",
               funding_commodity={"METALS": {"hour_et": 10, "minute_et": 0, "deadband": 0.00002, "cap": 0.02, "min_obs": 3}})
    a3, got3 = _acct(q_wti=0), {}
    for inst in (MON, TUE, WED, THU):
        got3[inst] = sum(x for _, x in P.apply_funding(a3, q, c3, inst - 60, inst + 60, premiums=SAMPLES))
    assert got3[MON] == pytest.approx(25.0) and got3[TUE] == pytest.approx(200.0) and got3[WED] == 0.0 and got3[THU] == 0.0
    # a short earns the same amount a long pays
    s = _acct(q_gold=-100.0, q_wti=0)
    assert sum(x for _, x in P.apply_funding(s, q, c, MON - 60, MON + 60, premiums=SAMPLES)) == pytest.approx(-25.0)


def test_commodity_replay_is_once_a_day_independent_of_tick_size_and_ignores_legacy_instants():
    c = _with(cfg(), {"METALS": "commodity"}, "2026-12-01T00:00:00Z")
    rates = [0.02, 0.0025, 0.02, 0.0, 0.01]                                # Fri, Mon, Tue, Wed (deadband), Thu
    want = sum(100 * 100 * r for r in rates)
    for step in (900.0, 3600.0, 86400.0, T1 - T0):
        a = _acct(q_wti=0)
        _replay(P.apply_funding, c, T0, T1, step=step, acct=a, premiums=SAMPLES)
        assert a["funding"] == pytest.approx(want)
        assert a["perp"][GOLD]["fund"] == pytest.approx(want)
    # WTI alongside stays on the legacy rule exactly: its charge equals the old code's for the same ticks
    a, _ = _replay(P.apply_funding, c, T0, T1, premiums=SAMPLES)
    o, _ = _replay(_old_apply_funding, c, T0, T1)
    assert a["perp"][WTI]["fund"] == o["perp"][WTI]["fund"]
    assert a["perp"][GOLD]["fund"] == pytest.approx(want) and o["perp"][GOLD]["fund"] != pytest.approx(want)   # a different rule


def test_weekend_gap_closed_book_charges_nothing_and_callable_samples_work():
    c = _with(cfg(), {"METALS": "commodity"}, "2026-12-01T00:00:00Z")
    a = _acct(q_wti=0)
    assert P.apply_funding(a, _quotes(), c, MON - 60, MON + 60, premiums={GOLD: []}) == []        # no open observations: zero
    seen = []

    def fn(tk, t0, t1):
        seen.append((tk, t0, t1))
        return [0.001, 0.003]
    paid = P.apply_funding(a, _quotes(), c, MON - 60, MON + 60, premiums=fn)
    assert paid == [(GOLD, pytest.approx(100 * 100 * 0.002))]
    assert seen == [(GOLD, utc(2026, 12, 18, 15), MON)]                   # the window handed over is Fri 10:00 ET -> Mon 10:00 ET


def test_effective_from_in_the_future_keeps_legacy():
    for eff in ("2026-12-30T23:59:00Z", utc(2026, 12, 30, 23, 59), None):
        c = _with(cfg(), {"default": "legacy", "METALS": "commodity"}, eff)
        a, paid = _replay(P.apply_funding, c, T0, T1, premiums=SAMPLES)
        o, old = _replay(_old_apply_funding, c, T0, T1)
        assert paid == old and a == o


def test_switch_at_the_week_boundary_splits_legacy_then_commodity():
    eff = utc(2026, 12, 20, 23, 59)                                       # Sunday 23:59 UTC
    c = _with(cfg(), {"METALS": "commodity"}, "2026-12-20T23:59:00Z")
    assert P._effective_from(c["perps"]) == eff
    a = _acct(q_wti=0)
    _replay(P.apply_funding, c, T0, T1, acct=a, premiums=SAMPLES)
    legacy_n = len(P.funding_instants(T0, eff - 1e-6, c["perps"]))
    px, q = 100.0, 100.0
    legacy = legacy_n * q * px * P.funding_rate(_quotes()["P:" + GOLD], c["perps"])
    # commodity from Monday: the Monday window starts at the switch (Sun 23:30 sample is before it, so only 0.004 counts)
    com = q * px * sum([0.004, 0.02, 0.0, 0.01])
    assert legacy > 0 and a["funding"] == pytest.approx(legacy + com)
    # ... and one call straddling the boundary gives the same total
    b = _acct(q_wti=0)
    P.apply_funding(b, _quotes(), c, T0, T1, premiums=SAMPLES)
    assert b["funding"] == pytest.approx(a["funding"])


def test_energy_cannot_be_switched():
    pc = cfg()["perps"]
    for rule in ({"default": "commodity"}, {"ENERGY": "commodity"}, {"METALS": "commodity", "ENERGY": "commodity"},
                 {"tickers": {"KXWTIFUTURE": "commodity"}}, {"KXBRENTFUTURE": "commodity"}, {"KXHHGASFUTURE": "commodity"},
                 {"tickers": {"KXRBOBFUTURE": "commodity"}}, {"KXDIESELFUTURE": "commodity"}):
        with pytest.raises(ValueError, match="energy|METALS|not"):
            P.check_funding_rule(dict(pc, funding_rule=rule))
    with pytest.raises(ValueError):
        P.check_funding_rule(dict(pc, funding_rule={"METALS": "weekly"}))
    P.check_funding_rule(dict(pc, funding_rule={"default": "legacy", "METALS": "commodity", "tickers": {GOLD: "commodity"}}))
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXHHGASFUTURE"):
        assert P.funding_class(tk, pc) == "ENERGY"
    for tk in ("KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXCOPPERPERP", "KXALUMINUMPERP"):
        assert P.funding_class(tk, pc) == "METALS"


def test_energy_is_ignored_with_a_note_at_run_time_even_if_config_slips_through(caplog):
    P._NOTED.clear()
    # check_funding_rule was bypassed: every route asks for commodity, energy must still be charged the legacy way
    c = _with(cfg(), {"default": "commodity", "ENERGY": "commodity", "METALS": "commodity", "tickers": {WTI: "commodity"}},
              "2026-12-01T00:00:00Z")
    pc = c["perps"]
    assert P.funding_rule_for(WTI, pc) == "legacy" and P.funding_rule_for("KXHHGASFUTURE", pc) == "legacy"
    assert P.funding_rule_for(GOLD, pc) == "commodity"
    with caplog.at_level(logging.WARNING, logger="engine.perps"):
        a, _ = _replay(P.apply_funding, c, T0, T1, premiums={WTI: [(T0 + 3600, 0.5)], **SAMPLES})
    o, _ = _replay(_old_apply_funding, c, T0, T1)
    assert a["perp"][WTI]["fund"] == o["perp"][WTI]["fund"] and a["perp"][WTI]["fund"] > 0
    assert any("energy stays on the legacy rule" in r.message for r in caplog.records)


def test_commodity_without_samples_stays_legacy_and_says_so(caplog):
    P._NOTED.clear()
    c = _with(cfg(), {"METALS": "commodity"}, "2026-12-01T00:00:00Z")
    with caplog.at_level(logging.WARNING, logger="engine.perps"):
        a, paid = _replay(P.apply_funding, c, T0, T1)
    o, old = _replay(_old_apply_funding, c, T0, T1)
    assert paid == old and a == o
    assert any("no premium samples" in r.message for r in caplog.records)


def test_premium_samples_come_from_open_non_stale_bars_stamped_at_their_end(tmp_path):
    (tmp_path / "meta").mkdir()
    s = utc(2026, 12, 21, 14)
    rows = [[s, 100.10, 100.0, 0.05, 1],                 # open, fresh: premium 0.10%, known at slot end (s + 1800)
            [s + 1800, 100.10, 100.0, 0.05, 1],          # identical to the previous bar: stale
            [s + 3600, 100.30, 100.0, 0.05, 0],          # closed
            [s + 5400, 100.20, 100.0, 0.05, 1],          # open, fresh again
            [s + 7200, None, 100.0, None, 1]]            # no mid: unusable
    (tmp_path / "meta" / "perp_bars.json").write_text(json.dumps({GOLD: rows}))
    got = P.premium_samples(tmp_path, [GOLD, "NOPE"])
    assert got["NOPE"] == []
    assert [t for t, _ in got[GOLD]] == [s + 1800, s + 5400 + 1800]
    assert [round(p, 6) for _, p in got[GOLD]] == [0.001, 0.002]
    assert P.premium_samples(tmp_path / "missing", [GOLD]) == {}
