"""The commodity funding rule for ENERGY perps (engine/perps.py): contract-dollar terms, once a day at 14:30 ET on weekdays
that are not holidays, equal-weight mean of the dollar premiums, deadband and cap in dollars, charge = q x rate.

Built OFF: perps.funding_commodity.ENERGY.enabled is false in the shipped config, so check_funding_rule refuses it and
apply_funding ignores it. Diesel (no filing found) stays legacy even when enabled. ops/requests/ENG-perp-funding-rule.md."""
import copy
import json
import pathlib
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from engine import perps as P    # noqa: E402
from engine.model import new_account    # noqa: E402
from kc_helpers import NOW, cfg    # noqa: E402

WTI, RBOB, DIESEL, HH, GOLD = "KXWTIFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXHHGASFUTURE", "KXGOLDPERP"


def utc(y, mo, d, h=0, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc).timestamp()


def _on(extra=None, rule=None, eff="2026-12-01T00:00:00Z"):
    c = copy.deepcopy(cfg())
    pc = c["perps"]
    pc["funding_rule"] = rule or {"default": "legacy", "METALS": "legacy", "ENERGY": "commodity"}
    pc["funding_effective_from"] = eff
    pc["funding_commodity"]["ENERGY"]["enabled"] = True
    for k, v in (extra or {}).items():
        pc["funding_commodity"]["ENERGY"][k] = v
    return c


def _acct(**qs):
    a = new_account("B1", "P1", 100000.0, NOW)
    a["perp"] = {tk: {"q": q, "avg": 1.0, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE"} for tk, q in qs.items()}
    return a


def _quotes(*tks):
    return {"P:" + t: {"bid": 0.8, "ask": 0.81, "ref": 0.8, "mark": 0.8, "open": 1} for t in tks}


# 14:30 ET is 19:30Z in winter. Mon 2026-12-21 .. Thu 12-24 are ordinary days; Fri 12-25 is a holiday; Mon 12-28.
def inst(d):
    return utc(2026, 12, d, 19, 30)


def test_shipped_config_has_energy_terms_and_is_off():
    c = cfg()
    pc = c["perps"]
    prm = P.commodity_params(WTI, pc)
    assert (prm["hour_et"], prm["minute_et"], prm["unit"], prm["enabled"]) == (14, 30, "usd", False)
    assert (prm["deadband"], prm["cap"]) == (0.0001, 0.01)
    assert P.commodity_params(HH, pc)["cap"] == 0.01 and P.commodity_params("KXBRENTFUTURE", pc)["deadband"] == 0.0001
    assert P.commodity_params(RBOB, pc)["cap"] == 0.05 and P.commodity_params(RBOB, pc)["deadband"] == 0.0001
    assert P.commodity_params(DIESEL, pc)["unread"] is True
    assert P.commodity_params(GOLD, pc)["unit"] == "frac" and P.commodity_params(GOLD, pc)["hour_et"] == 10
    assert "2026-12-25" in P.commodity_params(WTI, pc)["holidays_et"] and "2026-12-25" in P.commodity_params(GOLD, pc)["holidays_et"]
    P.check_funding_rule(pc)
    assert pc["funding_rule"] == {"default": "legacy", "METALS": "legacy"} and pc["funding_effective_from"] is None


def test_energy_is_refused_until_enabled_and_diesel_never():
    c = cfg()
    pc = c["perps"]
    for rule in ({"ENERGY": "commodity"}, {"tickers": {WTI: "commodity"}}, {HH: "commodity"}, {"tickers": {RBOB: "commodity"}}):
        with pytest.raises(ValueError, match="enabled"):
            P.check_funding_rule(dict(pc, funding_rule=rule))
    with pytest.raises(ValueError, match="default"):
        P.check_funding_rule(dict(pc, funding_rule={"default": "commodity"}))
    on = _on()["perps"]
    P.check_funding_rule(on)                                                       # the ENERGY class would include diesel...
    assert P.funding_rule_for(WTI, on) == P.funding_rule_for(HH, on) == P.funding_rule_for(RBOB, on) == "commodity"
    assert P.funding_rule_for(DIESEL, on) == "legacy"                              # ...but diesel is "unread": legacy always
    with pytest.raises(ValueError, match="diesel|unread"):
        P.check_funding_rule(dict(on, funding_rule={"tickers": {DIESEL: "commodity"}}))
    with pytest.raises(ValueError):
        P.check_funding_rule(dict(on, funding_rule={"NOPE": "commodity"}))


def test_weekday_instants_skip_holidays_and_keep_the_old_behaviour():
    t0, t1 = utc(2026, 12, 21), utc(2026, 12, 30)
    assert P.weekday_instants(t0, t1, 14, 30) == [inst(d) for d in (21, 22, 23, 24, 25, 28, 29)]      # no skip: Christmas counts
    got = P.weekday_instants(t0, t1, 14, 30, ["2026-12-25"])
    assert got == [inst(d) for d in (21, 22, 23, 24, 28, 29)]
    assert P.weekday_instants(t0, t1, 14, 30, ()) == P.weekday_instants(t0, t1, 14, 30)
    # the skip is by ET date: a 10:00 ET metals instant on the holiday is skipped, the day before and after are not
    assert utc(2026, 12, 25, 15) not in P.weekday_instants(t0, t1, 10, 0, {"2026-12-25"})
    assert utc(2026, 12, 24, 15) in P.weekday_instants(t0, t1, 10, 0, {"2026-12-25"})
    # summer time: 14:30 EDT = 18:30Z
    assert P.weekday_instants(utc(2027, 7, 6), utc(2027, 7, 7), 14, 30) == [utc(2027, 7, 6, 18, 30)]


def test_energy_charge_is_dollars_per_contract_with_deadband_cap_and_window():
    c = _on()
    q = _quotes(WTI, RBOB)
    S = {WTI: [(inst(21) - 7200, 0.004), (inst(21) - 3600, 0.002),          # Mon 12-21 window starts after Fri's (Fri is 18th)
               (inst(22) - 7200, 0.00005), (inst(22) - 3600, 0.00015),      # Tue: mean 0.0001 sits ON the deadband -> 0
               (inst(23) - 7200, 0.50), (inst(23) - 3600, 0.50),            # Wed: clamp to the $0.01 cap
               (inst(24) - 3600, -0.003)],                                  # Thu: the shorts get paid by the longs
         RBOB: [(inst(23) - 3600, 0.50)]}                                   # RBOB's cap is $0.05
    got = {}
    for d in (22, 23, 24):
        a = _acct(**{WTI: 1000.0, RBOB: 200.0})
        paid = dict(P.apply_funding(a, q, c, inst(d) - 60, inst(d) + 60, premiums=S))
        got[d] = paid
    assert WTI not in got[22]                                               # exactly on the deadband: nothing paid
    assert got[23][WTI] == pytest.approx(1000 * 0.01)                       # q x capped $0.01, NOT q x px x rate
    assert got[23][RBOB] == pytest.approx(200 * 0.05)
    assert got[24][WTI] == pytest.approx(1000 * -0.003)
    # a short is paid what a long pays
    s = _acct(**{WTI: -1000.0})
    assert sum(x for _, x in P.apply_funding(s, q, c, inst(23) - 60, inst(23) + 60, premiums=S)) == pytest.approx(-10.0)
    # the price does not matter for the dollar rule
    q2 = {"P:" + WTI: dict(q["P:" + WTI], mark=80.0)}
    a = _acct(**{WTI: 1000.0})
    assert sum(x for _, x in P.apply_funding(a, q2, c, inst(23) - 60, inst(23) + 60, premiums=S)) == pytest.approx(10.0)


def test_christmas_has_no_transfer_and_the_next_window_runs_back_to_thursday():
    c = _on()
    q = _quotes(WTI)
    S = {WTI: [(inst(24) + 3600, 0.002), (inst(25) - 3600, 0.004), (utc(2026, 12, 26, 12), 0.006), (inst(28) - 3600, 0.008)]}
    a = _acct(**{WTI: 100.0})
    assert P.apply_funding(a, q, c, inst(24) + 60, inst(25) + 3600, premiums=S) == []          # Fri 12-25: shut, no charge
    paid = P.apply_funding(a, q, c, inst(25) + 3600, inst(28) + 60, premiums=S)
    assert paid == [(WTI, pytest.approx(100 * (0.002 + 0.004 + 0.006 + 0.008) / 4))]            # (Thu 14:30, Mon 14:30]
    # with no holiday list the Christmas instant would have charged on its own and Monday's window would start on Friday
    b = _acct(**{WTI: 100.0})
    n = _on({"holidays_et": []})
    first = P.apply_funding(b, q, n, inst(24) + 60, inst(25) + 60, premiums=S)
    assert first == [(WTI, pytest.approx(100 * (0.002 + 0.004) / 2))]


def test_diesel_and_energy_without_enabled_stay_legacy_and_unchanged():
    c = _on()
    q = _quotes(WTI, DIESEL)
    S = {WTI: [(inst(23) - 3600, 0.5)], DIESEL: [(inst(23) - 3600, 0.5)]}
    a = _acct(**{DIESEL: 100.0})
    o = _acct(**{DIESEL: 100.0})
    legacy_cfg = copy.deepcopy(cfg())
    got = P.apply_funding(a, q, c, inst(22), inst(24), premiums=S)
    want = P.apply_funding(o, q, legacy_cfg, inst(22), inst(24))
    assert got == want                                                              # diesel: byte-identical legacy charge
    off = _on()
    off["perps"]["funding_commodity"]["ENERGY"]["enabled"] = False                  # config slipped past the check
    a1, a2 = _acct(**{WTI: 100.0}), _acct(**{WTI: 100.0})
    assert P.apply_funding(a1, q, off, inst(22), inst(24), premiums=S) == P.apply_funding(a2, q, legacy_cfg, inst(22), inst(24))


def test_energy_and_metals_mix_in_one_account_each_on_its_own_unit():
    c = _on(rule={"METALS": "commodity", "ENERGY": "commodity"})
    q = dict(_quotes(WTI), **{"P:" + GOLD: {"bid": 100.0, "ask": 100.1, "ref": 100.0, "mark": 100.0, "open": 1}})
    a = _acct(**{WTI: 500.0, GOLD: 10.0})
    a["perp"][GOLD]["grp"] = "PRECIOUS"
    S = {WTI: [(utc(2026, 12, 22, 20), 0.004)], GOLD: [(utc(2026, 12, 22, 12), 0.01)]}      # gold: a 1% FRACTION, WTI: $0.004
    paid = dict(P.apply_funding(a, q, c, utc(2026, 12, 22, 14), utc(2026, 12, 23, 20), premiums=S))
    assert paid[WTI] == pytest.approx(500 * 0.004)
    assert paid[GOLD] == pytest.approx(10 * 100.0 * 0.01)


def test_premium_samples_are_contract_dollars_for_usd_tickers_only(tmp_path):
    (tmp_path / "meta").mkdir()
    s = utc(2026, 12, 21, 14)
    rows = [[s, 0.8123, 0.8100, 0.05, 1], [s + 3600, 0.8140, 0.8100, 0.05, 1]]
    gold = [[s, 100.10, 100.0, 0.05, 1]]
    (tmp_path / "meta" / "perp_bars.json").write_text(json.dumps({WTI: rows, GOLD: gold}))
    pc = cfg()["perps"]
    got = P.premium_samples(tmp_path, [WTI, GOLD], pc=pc)
    assert [round(p, 6) for _, p in got[WTI]] == [0.0023, 0.004]                    # mid - ref, dollars
    assert [round(p, 6) for _, p in got[GOLD]] == [0.001]                            # (mid - ref) / ref, a fraction
    assert [round(p, 6) for _, p in P.premium_samples(tmp_path, [WTI])[WTI]] == [round(0.0023 / 0.81, 6), round(0.004 / 0.81, 6)]   # no pc: as before
