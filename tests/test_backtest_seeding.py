"""scripts/backtest.py seeds its sandbox with the history the live engine would hold (ops/requests P2, P3, P5, P6).

Everything here is synthetic and lives in tmp_path: data/ is never read or written. The strategies are tiny modules written
into tmp_path (a module-level list records what the bot saw), plus the real strategies/p2_spreads/p2_brent_wti_ou.py for
the planted-OU test."""
import json
import random
import sys
import textwrap

import pytest

import backtest as BT

from kc_helpers import cfg

H = 3600.0
T0 = 1797552000.0                     # 2026-12-18 00:00 UTC, a Friday; candle steps below stay hour-aligned
WTI, BRENT, GOLD = "KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP"


def candle_rows(ts_list, price_of):
    out = []
    for ts in ts_list:
        p = price_of(ts)
        out.append([ts, p, p, p, p, 100.0])
    return out


def write_data(data, candles=None, bars=None, rules=None, cache_ts=None):
    (data / "cache").mkdir(parents=True, exist_ok=True)
    (data / "meta").mkdir(parents=True, exist_ok=True)
    json.dump({"ts": cache_ts or 0, "candles": candles or {}, "err": {}}, open(data / "cache" / "perp_candles.json", "w"))
    json.dump(bars or {}, open(data / "meta" / "perp_bars.json", "w"))
    if rules is not None:
        json.dump(rules, open(data / "meta" / "rules.json", "w"))


def bar_rows(slots, mid, ref=None, spread=0.0005, open_=1):
    return [[s, mid(s), (ref(s) if callable(ref) else ref), spread, open_] for s in slots]


def write_strategy(tmp_path, monkeypatch, name, body):
    (tmp_path / f"{name}.py").write_text(textwrap.dedent(body))
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop(name, None)
    __import__(name)
    return name


PROBE = """
    from engine.sdk import Strategy
    SEEN = []

    class Probe(Strategy):
        NAME = "probe"
        POD = "P6"
        THESIS = "records what ctx.perp_hist shows. Wrong if the seeded history leaks the future."
        PARAMS = {}
        CADENCE = "slow"
        def on_tick(self, ctx):
            t = "KXGOLDPERP"
            hr = ctx.perp_hist(t, "mid", "hourly")
            br = ctx.perp_hist(t, "mid", "bars")
            SEEN.append({"now": ctx.now, "hourly_n": len(hr), "hourly_last": hr[-1][0] if hr else None,
                         "bars_n": len(br), "bars_last": br[-1][0] if br else None,
                         "rules": ctx.rules("K:KXA-1")})
"""

HOLD = """
    from engine.sdk import Strategy

    class Hold(Strategy):
        NAME = "hold"
        POD = "P6"
        THESIS = "buys gold once and holds it. Wrong if funding is never charged."
        PARAMS = {"q": 100.0}
        CADENCE = "slow"
        def on_tick(self, ctx):
            q = ctx.perp("KXGOLDPERP")
            if q and q.open and not ctx.perp_pos("KXGOLDPERP"):
                ctx.perp_order("KXGOLDPERP", self.p.q, fair=ctx.perp_mid("KXGOLDPERP"), tag="hold")
"""


def gold_world(tmp_path, n=96, premium=None, bars=True):
    """n hourly gold candles at a constant 3.6; ledger bars (30-min slots) with ref = close / (1 + premium) when asked."""
    ts = [T0 + H * (i + 1) for i in range(n)]
    candles = {GOLD: candle_rows(ts, lambda t: 3.6)}
    b = {}
    if bars and premium is not None:
        slots = [T0 + 1800.0 * i for i in range(2 * n + 2)]
        b[GOLD] = bar_rows(slots, lambda s: 3.6, ref=lambda s: 3.6 / (1.0 + premium))
    write_data(tmp_path / "data", candles, b)
    return ts


# ---- the closure counter --------------------------------------------------------------------------------------------

def test_weekend_closure_edges():
    import datetime as dt
    u = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()
    assert not BT.in_weekend_closure(u(2026, 12, 18, 21, 59))        # Friday before 22:00
    assert BT.in_weekend_closure(u(2026, 12, 18, 22, 0))
    assert BT.in_weekend_closure(u(2026, 12, 19, 12, 0))             # Saturday
    assert BT.in_weekend_closure(u(2026, 12, 20, 22, 59))            # Sunday before 23:00
    assert not BT.in_weekend_closure(u(2026, 12, 20, 23, 0))
    assert not BT.in_weekend_closure(u(2026, 12, 21, 3, 0))


# ---- snaps mode: no look-ahead ----------------------------------------------------------------------------------------

def test_snaps_seed_never_holds_a_candle_or_bar_after_the_first_snapshot(tmp_path):
    first = T0 + 48 * H + 600                                      # not on the hour: candle ts <= first is the rule
    ts = [T0 + H * i for i in range(1, 120)]                     # candles run PAST the first snapshot (a refreshed cache)
    slots = [T0 + 1800.0 * i for i in range(1, 240)]
    write_data(tmp_path / "data", {GOLD: candle_rows(ts, lambda t: 3.6)}, {GOLD: bar_rows(slots, lambda s: 3.6, ref=3.6)},
               rules={"K:KXA-1": "rules text"})
    snaps = [{"ts": first + 1800 * i, "perps": {}, "markets": []} for i in range(4)]
    seed, info = BT.snaps_seed(tmp_path / "data", snaps, cfg())
    cts = [r[0] for r in seed["candles"]["candles"][GOLD]]
    assert cts and max(cts) <= first and info["candles_dropped_after_first_step"] == len(ts) - len(cts) > 0
    assert seed["candles"]["seeded_for"] == first
    bts = [r[0] for r in seed["bars"][GOLD]]
    assert bts and max(bts) + 1800 <= first                       # a bar is known at its slot's END, not its start
    assert info["bars_dropped_after_first_step"] == len(slots) - len(bts) > 0
    assert seed["rules"] == {"K:KXA-1": "rules text"} and info["rules_seeded"] == 1


def test_snaps_run_sees_seeded_history_and_rules_but_nothing_after_each_frame(tmp_path, monkeypatch):
    first = T0 + 48 * H + 600
    ts = [T0 + H * i for i in range(1, 120)]
    write_data(tmp_path / "data", {GOLD: candle_rows(ts, lambda t: 3.6)}, {}, rules={"K:KXA-1": "rules text"})
    quote = lambda: {"P:" + GOLD: {"id": "P:" + GOLD, "ticker": GOLD, "kind": "perp", "bid": 3.599, "ask": 3.601, "bs": 50.0, "as": 50.0,
                                   "last": 3.6, "ref": 3.6, "mark": 3.6, "cs": 0.001, "minq": 0.01, "open": 1, "grp": "PRECIOUS", "und": "GOLD"}}
    snaps = [{"ts": first + 1800 * i, "ok": True, "markets": [], "trades": {}, "ext": {}, "resolved": {}, "perps": quote()}
             for i in range(6)]
    mod = write_strategy(tmp_path, monkeypatch, "bt_probe_snaps", PROBE)
    seed, info = BT.snaps_seed(tmp_path / "data", snaps, cfg())
    out = BT._run(mod, "P6", snaps, None, None, seed=seed)
    assert not out["errors"], out["errors"]
    seen = sys.modules[mod].SEEN
    assert len(seen) == len(snaps)
    for r in seen:
        assert r["hourly_n"] >= 40                                # the 30-day-style history exists from the first frame
        assert r["hourly_last"] is not None and r["hourly_last"] <= r["now"]
        assert r["rules"] == "rules text"
    # without the seed the same bot sees no hourly history and no rules (the P5 / P6 symptom)
    sys.modules[mod].SEEN.clear()
    BT._run(mod, "P6", snaps, None, None)
    assert all(r["hourly_n"] <= 6 and r["rules"] == "" for r in sys.modules[mod].SEEN)


def test_snaps_report_counts_snapshots_inside_the_weekend_closure(tmp_path):
    write_data(tmp_path / "data")
    sat = T0 + 24 * H                                              # Saturday 2026-12-19 00:00
    snaps = [{"ts": sat + 1800 * i, "perps": {}, "markets": []} for i in range(4)] + \
            [{"ts": sat + 3 * 86400 + 1800 * i, "perps": {}, "markets": []} for i in range(2)]   # Tuesday: open
    seed, info = BT.snaps_seed(tmp_path / "data", snaps, cfg())
    assert info["weekend_closure_steps"] == [4, 6] and "Fri 22:00" in info["weekend_closure"]
    lines = BT.report_lines("snaps", {"seeding": info, "idle_rule": {"off_in_replay": True, "longest_fill_less_days": 1.0}})
    assert any("weekend closure" in ln and "4 of 6" in ln for ln in lines)


# ---- candles mode: seed, spread, ref ----------------------------------------------------------------------------------

def test_candle_seed_holds_only_history_before_the_first_replayed_step(tmp_path):
    ts = gold_world(tmp_path, n=240)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg(), warmup_days=3.0)
    first = snaps[0]["ts"]
    assert first == ts[0] + 3 * 86400 and info["first_step_ts"] == first and info["steps"] == len(ts) - 72
    assert max(r[0] for r in seed["candles"]["candles"][GOLD]) <= first       # the first step's own candle is visible at its own frame
    assert max(r[0] for r in seed["bars"][GOLD]) < first                      # bars: strictly before the step
    assert info["seeded_bars"][GOLD] == 72 and len(seed["bars"][GOLD]) == 72
    assert all(len(r) == 5 and r[4] == 1 for r in seed["bars"][GOLD])


def test_candle_replay_with_no_warmup_replays_everything_and_seeds_nothing_earlier(tmp_path):
    ts = gold_world(tmp_path, n=48)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg(), warmup_days=0.0)
    assert [s["ts"] for s in snaps] == ts and info["seeded_bars"] == {}
    assert [s["ts"] for s in BT.candle_snaps(tmp_path / "data", 30, cfg())] == ts       # the old entry point still works


def test_spread_assumption_median_of_open_bars_and_closed_bars_are_counted_not_used(tmp_path):
    ts = [T0 + H * (i + 1) for i in range(30)]
    slots = [T0 + 1800.0 * i for i in range(60)]
    rows = bar_rows(slots[:20], lambda s: 2.0, spread=0.004, open_=1)                      # 20 bps of mid, open
    rows[5][4] = 0
    rows += bar_rows(slots[20:40], lambda s: 2.0 + (s - T0) * 1e-6, spread=0.2, open_=0)   # closed, 1000 bps
    write_data(tmp_path / "data", {GOLD: candle_rows(ts, lambda t: 2.0), BRENT: candle_rows(ts, lambda t: 0.9)}, {GOLD: rows})
    snaps, info, _ = BT.candle_replay(tmp_path / "data", 30, cfg())
    g, b = info["spread"][GOLD], info["spread"][BRENT]
    assert g["n_closed_bars_set_aside"] == 21 and g["closed_book_median_bps"] > 900          # reported, never used
    assert g["n_open_bars"] + g["n_stale_open_bars"] == 19                                   # the stale ones are skipped, and counted
    assert abs(g["assumed_full_bps"] - 20.0) < 0.5 and "median open-book" in g["source"]
    assert b["assumed_full_bps"] == 5.0 and "fallback 5 bps" in b["source"] and b["n_open_bars"] == 0
    q = snaps[0]["perps"]["P:" + GOLD]
    assert abs((q["ask"] - q["bid"]) / 2.0 - 0.002) < 1e-4
    text = "\n".join(BT.report_lines("candles", {"seeding": info, "idle_rule": None}))
    assert "fallback 5 bps" in text and "closed-book bars set aside" in text


def test_ref_is_carried_from_the_ledger_as_of_the_step_never_from_the_future(tmp_path):
    ts = [T0 + H * (i + 1) for i in range(24)]
    slots = [T0 + 1800.0 * i for i in range(60)]
    write_data(tmp_path / "data", {GOLD: candle_rows(ts, lambda t: 3.6)},
               {GOLD: bar_rows(slots, lambda s: 3.6, ref=lambda s: 1.0 + s * 1e-9)})        # the ref encodes its own slot
    snaps, info, _ = BT.candle_replay(tmp_path / "data", 30, cfg())
    for s in snaps:
        ref = s["perps"]["P:" + GOLD]["ref"]
        assert ref <= 1.0 + (s["ts"] - 1800.0) * 1e-9 + 1e-12                               # slot + 1800 <= step
        assert ref >= 1.0 + (s["ts"] - 3 * 1800.0) * 1e-9 - 1e-12                            # and recent
    assert info["ref"][GOLD]["real_ref_steps"] == len(ts) and info["ref"][GOLD]["close_ref_steps"] == 0
    assert info["basis_testable"] and "real ledger ref" in info["basis_note"]


def test_no_ledger_ref_falls_back_to_close_and_says_basis_is_not_testable(tmp_path):
    gold_world(tmp_path, n=24, premium=None)
    snaps, info, _ = BT.candle_replay(tmp_path / "data", 30, cfg())
    assert all(s["perps"]["P:" + GOLD]["ref"] == 3.6 for s in snaps)
    assert info["ref"][GOLD]["close_ref_steps"] == 24 and not info["basis_testable"]
    assert "basis not testable in candles mode" in info["basis_note"]
    lines = BT.report_lines("candles", {"seeding": dict(info, strategy_reads_basis_or_ref=True), "idle_rule": None})
    assert any(ln == info["basis_note"] for ln in lines) and any("NOT testable" in ln for ln in lines)


def test_strategy_source_scan_for_basis_readers(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_text("x = ctx.perp_hist('T', field='basis')\n")
    b.write_text("y = ctx.perp_mid('T')\n")
    assert BT._reads_basis(a) and not BT._reads_basis(b)
    assert BT._reads_basis("strategies/p3_natgas/" + "nonexistent.py") is False


# ---- funding from a planted premium -----------------------------------------------------------------------------------

def test_planted_30bp_ref_premium_charges_funding_to_a_held_long(tmp_path, monkeypatch):
    gold_world(tmp_path, n=96, premium=0.003)                       # mid is 30 bp above the index, all along
    mod = write_strategy(tmp_path, monkeypatch, "bt_hold_premium", HOLD)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg())
    assert abs(snaps[10]["perps"]["P:" + GOLD]["ref"] - 3.6 / 1.003) < 1e-9 and info["basis_testable"]
    out = BT._run(mod, "P6", snaps, None, None, seed=seed)
    assert not out["errors"], out["errors"]
    assert out["all"]["perp_fills"] >= 1
    assert out["funding"] > 0.5                                       # a long pays a premium: real dollars (3 intervals x ~$1)
    # the control the P3 request describes: the same run with ref = close charges nothing
    gold_world(tmp_path, n=96, premium=None)
    snaps0, info0, seed0 = BT.candle_replay(tmp_path / "data", 30, cfg())
    out0 = BT._run(mod, "P6", snaps0, None, None, seed=seed0)
    assert out0["all"]["perp_fills"] >= 1 and out0["funding"] == 0 and "basis not testable" in info0["basis_note"]


# ---- the idle rule and the history a spread bot needs -------------------------------------------------------------------

def test_replay_idle_rule_is_off_by_default_and_restored_afterwards(tmp_path, monkeypatch):
    from fund import risk as R
    ts = gold_world(tmp_path, n=24 * 9)                              # nine days of a bot that never trades
    mod = write_strategy(tmp_path, monkeypatch, "bt_probe_idle", PROBE)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg())
    out = BT._run(mod, "P6", snaps, None, None, seed=seed)
    assert out["status"] == "active" and out["idle_rule"] == {"off_in_replay": True, "longest_fill_less_days": pytest.approx(out["idle_rule"]["longest_fill_less_days"])}
    assert out["idle_rule"]["longest_fill_less_days"] > 8             # visible in the report, not hidden
    assert R.QUANT_IDLE_DAYS == 5                                     # fund/risk.py is untouched and the override is undone
    on = BT._run(mod, "P6", snaps, None, None, seed=seed, idle_rule_off=False)
    assert on["status"] == "retired" and on["idle_rule"]["off_in_replay"] is False   # what the live Referee does
    assert R.QUANT_IDLE_DAYS == 5
    lines = BT.report_lines("candles", {"seeding": info, "idle_rule": out["idle_rule"]})
    assert any("idle rule: off in this replay" in ln and "would retire" in ln for ln in lines)


def ou_world(tmp_path, n=24 * 25, seed=3, warm=5):
    """Brent - WTI = 7.5 + OU (half-life 12 bars, sd 0.5 $/bbl) on hourly candles, WTI flat at $80; no ledger bars."""
    rnd = random.Random(seed)
    phi, sd = 0.5 ** (1.0 / 12.0), 0.5
    x, ts, w, b = 0.0, [T0 + H * (i + 1) for i in range(n)], [], []
    for _ in ts:
        x = phi * x + rnd.gauss(0.0, sd * (1 - phi * phi) ** 0.5)
        w.append(80.0 * 0.01)
        b.append((87.5 + x) * 0.01)
    write_data(tmp_path / "data", {WTI: [[t, p, p, p, p, 1.0] for t, p in zip(ts, w)],
                                   BRENT: [[t, p, p, p, p, 1.0] for t, p in zip(ts, b)]})


def test_planted_ou_spread_bot_trades_in_candles_mode(tmp_path):
    ou_world(tmp_path)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg(), warmup_days=5.0)
    assert info["seeded_bars"][BRENT] >= 96 and info["seeded_bars"][WTI] >= 96      # min_bars 96 is met before the first step
    path = BT.ROOT / "strategies" / "p2_spreads" / "p2_brent_wti_ou.py"
    modname, cls = BT._load(path)
    out = BT._run(modname, cls.POD, snaps, None, None, seed=seed)
    assert not out["errors"], out["errors"]
    assert out["all"]["fills"] > 0 and out["all"]["perp_fills"] > 0               # was 0 fills: no history, retired on day 5, no depth
    assert out["status"] == "active"
    # without the warm-up seed and with the idle rule on, the same bot shows nothing (the P2 symptom)
    bare, _, _ = BT.candle_replay(tmp_path / "data", 30, cfg(), warmup_days=0.0)
    old = BT._run(modname, cls.POD, bare, None, None, seed=None, idle_rule_off=False)
    assert old["all"]["fills"] < out["all"]["fills"]


def test_first_step_already_has_min_bars_of_history(tmp_path, monkeypatch):
    gold_world(tmp_path, n=24 * 8)
    mod = write_strategy(tmp_path, monkeypatch, "bt_probe_bars", PROBE)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg(), warmup_days=5.0)
    BT._run(mod, "P6", snaps, None, None, seed=seed)
    seen = sys.modules[mod].SEEN
    assert seen[0]["bars_n"] >= 96 and seen[0]["hourly_n"] >= 96
    assert all(r["bars_last"] <= r["now"] and r["hourly_last"] <= r["now"] for r in seen)


# ---- the report carries the fields --------------------------------------------------------------------------------------

def test_report_fields_exist_in_both_modes(tmp_path):
    gold_world(tmp_path, n=48)
    _, info, _ = BT.candle_replay(tmp_path / "data", 30, cfg())
    for k in ("spread", "ref", "basis_note", "basis_testable", "seeded_bars", "seeded_candles", "weekend_closure_steps", "first_step_ts"):
        assert k in info
    for k in ("assumed_full_bps", "source", "n_open_bars", "n_closed_bars_set_aside", "n_stale_open_bars", "closed_book_median_bps"):
        assert k in info["spread"][GOLD]
    _, sinfo = BT.snaps_seed(tmp_path / "data", [{"ts": T0 + 100 * H, "perps": {}, "markets": []}], cfg())
    for k in ("weekend_closure_steps", "seeded_candles", "seeded_bars", "rules_seeded", "candles_dropped_after_first_step",
              "perp_quotes_with_lv"):
        assert k in sinfo


# ---- the ranking rules: a replay must not end silently at its first losing weeks (Fable run 2026-12-27) ---------------

CHURN = """
    from engine.sdk import Strategy

    class Churn(Strategy):
        NAME = "churn"
        POD = "P6"
        THESIS = "buys and sells gold every hour, so it only pays fees. Wrong if a replay hides that it was stopped."
        PARAMS = {"q": 50.0}
        CADENCE = "slow"
        def on_tick(self, ctx):
            q = ctx.perp("KXGOLDPERP")
            if not (q and q.open):
                return
            if ctx.perp_pos("KXGOLDPERP"):
                ctx.perp_close("KXGOLDPERP")
            else:
                ctx.perp_order("KXGOLDPERP", self.p.q, fair=ctx.perp_mid("KXGOLDPERP"), tag="churn")
"""


def churn_run(tmp_path, monkeypatch, **kw):
    gold_world(tmp_path, n=24 * 30)                                   # thirty days of a bot that loses a little every hour
    mod = write_strategy(tmp_path, monkeypatch, "bt_churn", CHURN)
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg())
    return snaps, info, BT._run(mod, "P6", snaps, None, None, seed=seed, **kw)


def test_ranking_rules_are_off_in_a_replay_and_what_they_would_have_done_is_reported(tmp_path, monkeypatch):
    from fund import allocator as ALLOC
    from fund import referee as REF
    cull, death = REF.weekly_cull, ALLOC.death_by_ranking
    snaps, info, out = churn_run(tmp_path, monkeypatch)
    assert not out["errors"], out["errors"]
    assert out["all"]["pnl"] < 0 and out["all"]["fills"] > 100         # it loses, and it has far more than the cull's 10 fills
    assert out["status"] == "active" and out["retired"] is None        # ... and it was still trading at the last frame
    last_fill_gap = (snaps[-1]["ts"] - max(f["ts"] for f in out_fills(tmp_path, monkeypatch))) / 86400.0
    assert last_fill_gap < 3.0                                          # (a weekend at most)
    cr = out["cull_rule"]
    assert cr["off_in_replay"] is True and cr["would_fire"] >= 1        # the live rule's verdict is recorded, not applied
    assert cr["first"]["cause"] in ("weekly-cull", "pod-black") and snaps[0]["ts"] < cr["first"]["ts"] <= snaps[-1]["ts"]
    assert (REF.weekly_cull, ALLOC.death_by_ranking) == (cull, death)   # both functions restored
    lines = BT.report_lines("candles", {"seeding": info, "idle_rule": out["idle_rule"], "cull_rule": cr, "retired": None})
    assert any("ranking rules off in this replay" in ln and "would have fired first on" in ln for ln in lines)
    assert not any("RETIRED IN THIS REPLAY" in ln for ln in lines)


def out_fills(tmp_path, monkeypatch):
    """The churn bot's fills of a second identical run (keep_fills), to see how late it still traded."""
    snaps, info, seed = BT.candle_replay(tmp_path / "data", 30, cfg())
    return [f for f in BT._run("bt_churn", "P6", snaps, None, None, seed=seed, keep_fills=True)["_fills"] if f.get("side") in ("buy", "sell")]


def test_keep_cull_retires_the_bot_as_live_and_the_report_says_so_in_capitals(tmp_path, monkeypatch):
    from fund import allocator as ALLOC
    from fund import referee as REF
    cull, death = REF.weekly_cull, ALLOC.death_by_ranking
    snaps, info, on = churn_run(tmp_path, monkeypatch, cull_off=False)
    assert on["status"] == "retired" and on["cull_rule"]["off_in_replay"] is False
    rt = on["retired"]
    assert rt["cause"] in ("weekly-cull", "pod-black") and snaps[0]["ts"] < rt["ts"] < snaps[-1]["ts"]
    assert rt["days_after"] > 5 and 0.2 < rt["share_after"] < 1.0       # most of the window was never traded
    assert BT.truncated(on) == rt
    assert (REF.weekly_cull, ALLOC.death_by_ranking) == (cull, death)
    lines = BT.report_lines("candles", {"seeding": info, "idle_rule": on["idle_rule"], "cull_rule": on["cull_rule"], "retired": rt})
    assert any("RETIRED IN THIS REPLAY" in ln and rt["cause"] in ln and "placed no order" in ln for ln in lines)
    assert any("ranking rules ON in this replay" in ln for ln in lines)


def test_history_verdict_is_marked_truncated_when_a_retirement_cut_the_window(tmp_path):
    d = {"n": 3, "won": 1, "lost": 2, "net": -70.94, "mean": -23.65, "worst": -58.59, "best": 14.2, "t": -1.12, "best_share": None}
    ev = {"events": dict(d), "series": {}, "untraded_fills": [0, 3], "open_events": 0, "days": d}
    rr = {"by_event": ev, "retired": {"ts": T0, "cause": "ladder", "detail": "loss of 15%", "days_after": 96.2, "share_after": 0.81},
          "cull_rule": {"off_in_replay": True, "would_fire": 0, "first": None}}
    lines = BT.history_lines(rr)
    v = next(ln for ln in lines if ln.startswith("verdict:"))
    assert "LOSES" in v and "[TRUNCATED: retired by 'ladder'" in v and "81%" in v
    rr["retired"]["share_after"] = 0.01                               # retired at the very end: the verdict stands as it is
    assert "TRUNCATED" not in next(ln for ln in BT.history_lines(rr) if ln.startswith("verdict:"))
    rr["retired"] = None
    assert "TRUNCATED" not in next(ln for ln in BT.history_lines(rr) if ln.startswith("verdict:"))
    assert BT.truncated(rr) is None
