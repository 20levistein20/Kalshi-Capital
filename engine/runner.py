"""One tick of the fund:

  data -> settle -> hires/seats/retirements/allocations -> ladders (bots, pods) -> collect capital
  -> resting maker orders (prints) -> strategies through the risk gate -> marks -> comp -> ledger
  -> daily referee -> weekly allocator -> recorder -> tracker -> health

The runner is stateless between ticks: everything is on disk (main = requests, data = ledger), so a
tick runs the same on GitHub Actions, in a replay, in a simulated week or in a test.
Two clocks: slow (30 min) for strategy state and full scans; fast (120 s) for marks, ladders,
settlement and maker fills for everyone, and strategy calls for bots cleared to run fast.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import signal
import sys
import threading
import time

from fund import allocator as alloc
from fund import ladder as LAD
from fund import pods as PODS
from fund import referee as REF
from fund import risk as R
from fund.perf import deflated, lifetime, pnl_series
from fund.sizing import Gate

from . import fine
from . import history as venue_history      # not `history`: run_tick has a local of that name
from . import outcomes
from . import panel
from . import perpprints
from . import perps as PERP
from . import powerspp
from . import perptape
from .broker import Broker
from .forecast_trader import ForecastTrader
from .model import Market, Obj, split_token
from .sdk import Context, History, Strategy
from .store import Store, append_lines, read_json, write_json
from .util import day, iso

DAY = 86400.0
_CLS_CACHE = {}
_FRAME_CACHE = {}


class StrategyTimeout(Exception):
    pass


def _alarm(signum, frame):
    raise StrategyTimeout("strategy exceeded its CPU budget")


def call_with_timeout(fn, seconds):
    """CPU-time budget, not wall clock, so a busy runner cannot time out a healthy strategy."""
    if threading.current_thread() is threading.main_thread() and hasattr(signal, "setitimer"):
        old = signal.signal(signal.SIGVTALRM, _alarm)
        signal.setitimer(signal.ITIMER_VIRTUAL, seconds)
        try:
            return fn()
        finally:
            signal.setitimer(signal.ITIMER_VIRTUAL, 0)
            signal.signal(signal.SIGVTALRM, old)
    return fn()


def apply_overrides(cls, params, ov):
    """Roster params + the desk trader's overrides, each override clamped to the strategy's BANDS.
    Keys a strategy does not declare in BANDS cannot be changed by a trader."""
    out = dict(params or {})
    bands = getattr(cls, "BANDS", None) or {}
    for k, v in ((ov or {}).get("params") or {}).items():
        if k not in bands:
            continue
        lo, hi = bands[k][0], bands[k][1]
        try:
            out[k] = min(hi, max(lo, type(lo)(v))) if isinstance(lo, (int, float)) and not isinstance(lo, bool) else v
        except (TypeError, ValueError):
            continue
    return out


def load_strategy(bot, ov=None):
    if bot.get("species") == "forecaster":
        return ForecastTrader(bot.get("params"))
    key = (bot["module"], bot.get("cls"))
    cls = _CLS_CACHE.get(key)
    if cls is None:
        mod = importlib.import_module(bot["module"])
        found = [v for v in vars(mod).values()
                 if isinstance(v, type) and issubclass(v, Strategy) and v is not Strategy and v.__module__ == mod.__name__]
        if bot.get("cls"):
            found = [getattr(mod, bot["cls"])]
        if len(found) != 1:
            raise ImportError(f"{bot['module']} must define exactly one Strategy subclass (found {len(found)})")
        cls = found[0]
        _CLS_CACHE[key] = cls
    return cls(apply_overrides(cls, bot.get("params"), ov) if ov else bot.get("params"))


def cadence_of(bot):
    if bot.get("cadence") in ("fast", "slow"):
        return bot["cadence"]
    if bot.get("species") == "forecaster":
        return "fast"
    return "slow"


def file_hash(root, module):
    try:
        p = root / (module.replace(".", "/") + ".py")
        return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    except (OSError, AttributeError):
        return None


def build_view(snap, settled):
    by_id, markets = {}, []
    for d in snap.get("markets") or []:
        m = Market(d)
        by_id[m["id"]] = m
        if not m.get("stale"):
            markets.append(m)
    return {"markets": markets, "by_id": by_id, "trades": snap.get("trades") or {}, "ext": snap.get("ext") or {},
            "settled": settled, "ok": bool(snap.get("ok")), "perp_trades": snap.get("perp_trades") or {}}


def _compact(snap):
    keep = ("id", "title", "event", "series", "cat", "close", "open", "yb", "ya", "ybs", "yas", "nb", "na", "last",
            "vol", "vol24", "oi", "strike", "und", "mx", "fee", "tick", "status", "exp", "new", "cce", "st")
    pkeep = ("id", "ticker", "kind", "title", "cls", "bid", "ask", "bs", "as", "last", "ref", "mark", "cs", "tick",
             "minq", "open", "oi", "vol24n", "fr", "und", "grp",
             "ref_ts", "next_open", "next_close", "halt_sources", "stale_ref")     # schedule + last real index time (None in older snaps)
    out = {"ts": snap["ts"], "ok": snap.get("ok"),
           "markets": [{k: m[k] for k in keep if m.get(k) is not None} for m in snap.get("markets") or [] if not m.get("stale")]}
    if snap.get("perps"):
        out["perps"] = {pid: {k: q[k] for k in pkeep if q.get(k) is not None} for pid, q in snap["perps"].items()}
    return out


def run_tick(root, data, now=None, snapshot=None, http=None, build_site=True, record=True, fast=None, carry=None,
             verbose=False):
    """Run one tick. Pass snapshot=... to replay or simulate (no network). fast='auto' (the loop) runs
    fast ticks between slow ones; fast=None makes every call a slow tick (replays, sims, tests)."""
    t_start = time.time()
    st = Store(root, data)
    relaunched = st.relaunch()            # owner-requested relaunch: archive the old ledger once, start fresh
    if relaunched:
        _FRAME_CACHE.clear()
        if carry is not None:
            carry.clear()
    cfg = st.config()
    now = float(now if now is not None else time.time())
    carry = carry if carry is not None else {}
    registry = st.registry()
    roster = st.roster()
    ts_path = st.data / "tick_state.json"
    ts = read_json(ts_path, {"n": 0})
    slow_s = cfg["tick"]["slow_minutes"] * 60
    is_slow = fast is None or ts.get("slow_ts") is None or now - ts["slow_ts"] >= slow_s - 20
    tick_no = ts.get("n", 0) + (1 if is_slow else 0)
    events = []

    def ev(kind, **kw):
        st.event(now, kind, **kw)
        events.append(dict(kind=kind, **kw))

    # ---- fund state ------------------------------------------------------------------------
    fs = st.state()
    if fs is None:
        fs = PODS.init_state(registry, now)
        ev("fund_open", aum=R.FUND_AUM, pods=len(fs["pods"]), reserve=fs["reserve"],
           relaunch=(read_json(st.data / "meta" / "relaunch.json", {}) or {}).get("id"))
    grave = st.graveyard()
    for pid, reg in sorted((registry.get("pods") or {}).items()):         # CIO hires for dead pods
        cur = fs["pods"].get(pid)
        if cur is not None and (cur.get("status") == "active" or reg.get("gen", 1) <= cur.get("gen", 1)):
            continue
        cap = min(float(reg.get("capital", R.NEW_PM_MAX_CAPITAL)), R.NEW_PM_MAX_CAPITAL, max(0.0, fs["reserve"] - R.RESERVE_FLOOR))
        if cap < R.POD_CAPITAL_MIN:
            continue
        fs["reserve"] -= cap
        fs["pods"][pid] = PODS.new_pod(pid, reg, cap, now, gen=reg.get("gen", 1))
        ev("hire", pod=pid, gen=reg.get("gen", 1), pm=reg.get("pm"), capital=cap)
    live = PODS.live_pods(fs)
    # ---- accounts: load, seat new bots atomically from pod cash -----------------------------
    accounts, bots = {}, {}
    blacklist = {b.get("hash") for b in grave.get("bots", []) if b.get("hash")}
    for b in roster.get("bots", []):
        pid = b.get("pod")
        a = st.account(b["id"])
        if a is not None:
            if a.get("status", "active") == "active" and pid in live and a.get("gen", 1) == live[pid]["gen"]:
                accounts[b["id"]], bots[b["id"]] = a, b
            continue
        if pid not in live or b.get("retired"):
            continue
        h = b.get("hash") or file_hash(st.root, b.get("module", "")) if b.get("species") != "forecaster" else None
        if h and h in blacklist and not b.get("parent"):
            continue
        if sum(1 for x in accounts.values() if x["pod"] == pid) >= R.MAX_BOTS_PER_POD:
            continue
        want = min(R.BOT_ALLOC_MAX, max(R.BOT_ALLOC_MIN, float(b.get("alloc", R.BOT_START_ALLOC))))
        a = PODS.seat(live[pid], b["id"], want * R.ROOKIE_ALLOC_MULT, now, b.get("species", "quant"))
        a.update({"alloc_req": want, "rookie_until": now + R.ROOKIE_DAYS * DAY, "gen": live[pid]["gen"], "status": "active",
                  "name": b.get("name"), "module": b.get("module"), "hash": h, "parent": b.get("parent")})
        accounts[b["id"]], bots[b["id"]] = a, b
        ev("seat", bot=b["id"], pod=pid, alloc=a["alloc"], rookie=True)
    # ---- market data ---------------------------------------------------------------------------
    settled = read_json(st.data / "meta" / "settled.json", {}) or {}
    live_data = snapshot is None
    if live_data:
        from .fetch import live_snapshot
        from .http import http_json
        held, resting, watch, perp_rest = set(), set(), set(), set()
        for a in accounts.values():
            held |= {split_token(t)[0] for t in a["pos"]}
            held |= {"P:" + t for t in (a.get("perp") or {})}
            resting |= {split_token(o["inst"])[0] for o in a["orders"]}
            perp_rest |= {o["inst"][2:] for o in a.get("perp_orders") or []}
            watch |= set(a.get("watch") or [])
            if a.get("species") == "forecaster":              # the markets a forecaster wrote about are fetched too
                fc0 = st.forecast(a["bot"]) or {}
                watch |= {it.get("id") for it in (fc0.get("forecasts") or [])[:20] if isinstance(it.get("id"), str)}
        snapshot = live_snapshot(cfg, now, st.data, carry, held, watch, resting, is_slow, http or http_json,
                                 perp_rest=perp_rest)
    snap = snapshot
    snap["ts"] = now
    try:        # the instant the outcome is fixed, for the series that settle before their stated close (engine/fine.py)
        fine.stamp(fine.offsets(cfg), snap.get("markets"))
    except Exception:
        pass
    for mid, pay in (snap.get("resolved") or {}).items():
        settled.setdefault(mid, [pay, now])
    if live_data and snap.get("ok"):
        # results of every market the engine has seen, not only the held ones (engine/outcomes.py); bookkeeping
        # only: the held-market entries above always win, and a failure here never costs the tick
        try:
            o_stats = outcomes.step(cfg, st.data, snap, settled, now, http or http_json)
        except Exception as e:
            o_stats = {"err": f"{type(e).__name__}: {e}"[:160]}
        if isinstance(snap.get("stats"), dict):
            snap["stats"]["outcomes"] = o_stats
        if is_slow and http is None:
            # ERCOT real-time prices, filed for good (engine/powerspp.py): a public page, at most every 30 min, and a
            # failure here never costs the tick (tests and drills that pass their own `http` never reach it)
            try:
                from .http import http_json as _hj
                pw_stats = powerspp.step(cfg, st.data, now, _hj, is_slow)
            except Exception as e:
                pw_stats = {"err": f"{type(e).__name__}: {e}"[:160]}
            if isinstance(snap.get("stats"), dict):
                snap["stats"]["powerspp"] = pw_stats
        if not is_slow:
            # settled ladders, prints and hourly candles from before the engine existed (engine/history.py):
            # a few public calls on fast ticks only, and a failure here never costs the tick either
            try:
                h_stats = venue_history.step(cfg, st.data, snap, now, http or http_json, is_slow)
            except Exception as e:
                h_stats = {"err": f"{type(e).__name__}: {e}"[:160]}
            if isinstance(snap.get("stats"), dict):
                snap["stats"]["history"] = h_stats
    view = build_view(snap, {k: v[0] for k, v in settled.items()})
    # ---- perps: quotes, the engine's own history, daily candle backfill --------------------------
    view["perps"] = {pid: Obj(q) for pid, q in (snap.get("perps") or {}).items()}
    if live_data or snap.get("perps"):
        p_tape, p_bars = perptape.update(st.data, view["perps"], now, cfg)
        if live_data:
            perptape.archive_tick(st.data, p_tape, now, cfg)      # the tape kept past 24 h (live ledger only)
    else:
        p_tape, p_bars = read_json(st.data / "meta" / "perp_tape.json", {}) or {}, read_json(st.data / "meta" / "perp_bars.json", {}) or {}
    p_candles = read_json(st.data / "cache" / "perp_candles.json", {}) or {}
    if live_data and ((cfg.get("perps") or {}).get("tickers") or (cfg.get("perps") or {}).get("candles_only")) and is_slow:
        try:
            from .http import http_json as _hj
            p_candles = perptape.backfill(st.data, cfg, now, http or _hj)
        except Exception:
            pass
    view["perp_hist"] = perptape.PerpHistory(p_tape, p_bars, p_candles, now=now,
                                             bar_s=float((cfg.get("perps") or {}).get("bar_minutes", 30)) * 60.0,
                                             cs={k: v["cs"] for k, v in ((cfg.get("perps") or {}).get("candles_only") or {}).items()
                                                 if isinstance(v, dict) and v.get("cs")})
    rp = st.data / "meta" / "rules.json"                  # rules text for ctx.rules(), cached by mtime
    try:
        mt = rp.stat().st_mtime
    except OSError:
        mt = None
    if _FRAME_CACHE.get("_rules_mt") != mt:
        _FRAME_CACHE["_rules"] = read_json(rp, {}) or {}
        _FRAME_CACHE["_rules_mt"] = mt
    view["rules"] = dict(_FRAME_CACHE.get("_rules") or {}, **(snap.get("rules") or {}))
    frames = []
    for p in st.snapshot_paths()[-cfg["tick"]["history_ticks"]:]:
        fr = _FRAME_CACHE.get(str(p))
        if fr is None:
            s = st.read_snapshot(p)
            if not s:
                continue
            fr = (s.get("ts", 0), {m["id"]: m for m in s.get("markets") or []})
            _FRAME_CACHE[str(p)] = fr
            while len(_FRAME_CACHE) > 98:
                k0 = next(k for k in _FRAME_CACHE if not k.startswith("_rules"))
                _FRAME_CACHE.pop(k0)
        if fr[0] < now:
            frames.append(fr)
    frames.append((now, {m["id"]: m for m in view["markets"]}))
    history = History(frames)
    halt = st.halt()
    broker = Broker(cfg, now, tick_no, view["by_id"], view["trades"], None, perps=view["perps"],
                    perp_trades=view["perp_trades"])
    resolved = {k: v[0] for k, v in settled.items()}
    # premium samples (read-only, from data/meta/perp_bars.json) only when a commodity funding rule can apply at all;
    # with the shipped config (funding_effective_from null, every rule legacy) nothing is read and nothing changes
    fcfg = cfg.get("perps") or {}
    fprem = None
    if fcfg.get("funding_effective_from") is not None and "commodity" in json.dumps(fcfg.get("funding_rule") or {}):
        fprem = PERP.premium_samples(data, list((fcfg.get("tickers") or {}).keys()), pc=fcfg)
    for a in accounts.values():
        broker.settle(a, resolved)
        if a.get("perp") and view["perps"]:
            for t, amt in PERP.apply_funding(a, view["perps"], cfg, ts.get("fund_ts"), now, premiums=fprem):
                ev("funding", bot=a["bot"], pod=a["pod"], perp=t, paid=round(amt, 4)) if abs(amt) >= 1.0 else None
        a["_eq"] = broker.equity(a)
    if view["perps"]:
        ts["fund_ts"] = now

    def graveyard_bot(a, cause, detail):
        b = bots.get(a["bot"], {})
        grave.setdefault("bots", []).append({
            "id": a["bot"], "pod": a["pod"], "gen": a.get("gen", 1), "name": a.get("name") or b.get("name"),
            "module": a.get("module") or b.get("module"), "species": a.get("species"), "hash": a.get("hash"),
            "born": a["born"], "died": now, "cause": cause, "detail": detail,
            "pnl": round(a["_eq"] - a.get("flows", a["start"]), 2), "fills": a.get("n_fills", 0),
            "pm": live.get(a["pod"], {}).get("pm")})

    def retire(a, cause, detail):
        broker.liquidate(a, tag=cause)
        a["_eq"] = broker.equity(a)
        graveyard_bot(a, cause, detail)
        PODS.retire_bot(fs["pods"][a["pod"]], a)
        a["_eq"] = 0.0
        a["status"] = "retired"
        a["died"] = now
        st.save_account(a)
        accounts.pop(a["bot"], None)
        ev("bot_retired", bot=a["bot"], pod=a["pod"], cause=cause, detail=detail)

    # ---- PM requests: voluntary retirements (any tick), allocations and rookie top-ups (slow) --
    for bid, req in st.retire_requests().items():
        a = accounts.get(bid)
        if a is not None:
            retire(a, "retired-by-pm", (req or {}).get("reason", "PM retired the bot")[:160])
    if is_slow:
        for pid, pod in live.items():
            req = st.allocations(pid) or {}
            for bid, a in list(accounts.items()):
                if a["pod"] != pid:
                    continue
                target = None
                if a.get("rookie_until") and now >= a["rookie_until"]:
                    target = a.get("alloc_req", a["alloc"] * 2)
                    a["rookie_until"] = None
                elif bid in req and now - a.get("alloc_ts", 0) >= DAY and not a.get("rookie_until"):
                    try:
                        target = min(R.BOT_ALLOC_MAX, max(R.BOT_ALLOC_MIN, float(req[bid])))
                    except (TypeError, ValueError):
                        target = None
                    a["alloc_ts"] = now
                if target is None or abs(target - a["alloc"]) < 1.0:
                    continue
                d = target - a["alloc"]
                if d > 0 and (pod["state"] == "red" or a.get("ladder") == "halved"):
                    continue
                PODS.move_bot_capital(pod, a, d, a["_eq"])
                a["_eq"] = broker.equity(a)
                ev("allocation", bot=bid, pod=pid, alloc=round(a["alloc"], 2), delta=round(d, 2))
    # ---- ladders -----------------------------------------------------------------------------
    for bid, a in list(accounts.items()):
        act = LAD.bot_step(a, a["_eq"], now)
        if act == "halve":
            share = R.RED_CAPITAL_CUT * a["_eq"]
            a["alloc"] *= R.RED_CAPITAL_CUT
            a["owed"] = a.get("owed", 0.0) + share
            ev("bot_halved", bot=bid, pod=a["pod"], equity=round(a["_eq"], 2))
        why = REF.tick_exits(a, act)
        if why:
            retire(a, *why)
    for case in sorted((st.root / "ops" / "compliance").glob("*.json")) if (st.root / "ops" / "compliance").exists() else []:
        c = read_json(case, {}) or {}                     # a CONFIRMED violation sets the pod to Black (code executes)
        pid = c.get("pod")
        if c.get("confirmed") is True and pid in live and c.get("gen", live[pid]["gen"]) == live[pid]["gen"] and live[pid]["state"] != "dead":
            live[pid]["state"] = "dead"
            live[pid]["cause"] = f"compliance: {str(c.get('finding') or case.stem)[:150]}"
            live[pid]["_force_black"] = True
    for pid, pod in list(live.items()):
        eq = PODS.pod_equity(pod, accounts)
        acts = ["black"] if pod.pop("_force_black", False) else LAD.pod_step(pod, eq, now)
        for act in acts:
            if act == "red":
                cut = PODS.red_cut(pod, accounts, eq)
                pod["recovery_due"] = True
                PODS.log(pod, now, "red", f"loss {LAD.loss_frac(pod, eq):.2%}: ${cut:,.0f} back to the reserve, probation {R.PROBATION_DAYS} days")
                ev("pod_red", pod=pid, equity=round(eq, 2), cut=round(cut, 2))
            elif act == "black":
                for a in [x for x in accounts.values() if x["pod"] == pid]:
                    retire(a, "pod-black", pod.get("cause", "pod reached Black"))
                life = PODS.pod_equity(pod, accounts) - pod["flows"]
                grave.setdefault("pods", []).append({
                    "id": pid, "gen": pod["gen"], "pm": pod.get("pm"), "label": pod.get("label"), "mandate": pod.get("mandate"),
                    "born": pod["born"], "died": now, "cause": pod.get("cause"), "life_pnl": round(life, 2),
                    "postmortem": f"LESSONS.md#{pid.lower()}-gen{pod['gen']}"})
                PODS.kill_pod(fs, pod, now, pod.get("cause"))
                live.pop(pid, None)
                ev("pod_black", pod=pid, gen=pod["gen"], pm=pod.get("pm"), cause=pod.get("cause"), life_pnl=round(life, 2))
            else:
                if act == "amber":
                    pod["recovery_due"] = True
                PODS.log(pod, now, act, f"loss {LAD.loss_frac(pod, eq):.2%} of HWM capital")
                ev("pod_" + act, pod=pid, equity=round(eq, 2))
    # ---- collect capital owed (bots -> pod -> reserve); Red closes the excess worst-first --------
    for a in list(accounts.values()):
        if a.get("owed", 0) > 1e-6:
            pod = live.get(a["pod"])
            if pod is None:
                continue
            if broker.free_cash(a) < a["owed"]:
                broker.close_worst_first(a, a["owed"])
            moved = PODS.collect_bot(pod, a, max(0.0, broker.free_cash(a)))
            a["_eq"] = broker.equity(a)
            if moved:
                ev("capital_back", bot=a["bot"], pod=a["pod"], amount=round(moved, 2))
    for pod in live.values():
        if pod.get("owed", 0) > 1e-6:
            PODS.collect_pod(fs, pod)
    # ---- the gate ----------------------------------------------------------------------------
    fund_aum = PODS.aum(fs, accounts)
    pinfo = {}
    for pid, pod in live.items():
        eq = PODS.pod_equity(pod, accounts)
        pinfo[pid] = {"capital": eq, "room": LAD.room(pod, eq), "size_mult": LAD.size_mult(pod), "state": pod["state"],
                      "owed": pod.get("owed", 0.0), "open": True}
    gate = Gate(cfg, now, accounts, pinfo, fund_aum, halt)
    broker.gate = gate
    # adverse-move flags for the no-averaging-down rule
    for a in accounts.values():
        adverse = set()
        for tok, p in a["pos"].items():
            if p.get("mk") is not None and p["mk"] <= p["avg"] - R.NO_AVERAGE_DOWN_MOVE + 1e-9:
                adverse.add(p.get("subj"))
        for subj, s in (a.get("subj") or {}).items():
            if subj in adverse:
                s.setdefault("adv_ts", now)
            else:
                s.pop("adv_ts", None)
        for subj in adverse:
            a.setdefault("subj", {}).setdefault(subj, {}).setdefault("adv_ts", now)
        if gate.blocked(a):
            broker.cancel_buys(a)
    # ---- maker fills, then strategies ----------------------------------------------------------
    errors = []
    if view["ok"]:                                       # maker fills first, oldest resting order first, fund-wide
        for a in sorted(accounts.values(), key=lambda x: min([o["ts"] for o in x["orders"] + (x.get("perp_orders") or [])] or [now])):
            broker.process_resting(a)
            a["_eq"] = broker.equity(a)
    desk_ov = {pid: st.overrides(pid) for pid in live}
    for bid, a in list(accounts.items()):
        b = bots[bid]
        ov = (desk_ov.get(a["pod"]) or {}).get(bid) or {}
        if ov.get("flatten") and ov.get("flatten") != a.get("flat_done"):       # trader's kill switch, once per stamp
            broker.liquidate(a, tag="flattened by desk trader")
            a["flat_done"] = ov.get("flatten")
            a["_eq"] = broker.equity(a)
            ev("trader_flatten", bot=bid, pod=a["pod"], stamp=str(ov.get("flatten"))[:40])
        a["paused"] = bool(ov.get("pause"))
        if a["paused"]:
            broker.cancel_buys(a)
            continue
        if not view["ok"] or not (is_slow or cadence_of(b) == "fast"):
            continue
        try:
            strat = load_strategy(b, ov)
            fc = None
            if a.get("species") == "forecaster":
                fc = st.forecast(bid)
                if fc and fc.get("asof") and fc.get("asof") != a.get("fc_asof"):
                    a["fc_asof"] = fc["asof"]
                    a["fc_n"] = a.get("fc_n", 0) + 1
                    pend = a.setdefault("fc_pending", [])
                    for it in (fc.get("forecasts") or [])[:20]:
                        m = view["by_id"].get(it.get("id"))
                        try:
                            pend.append([it["id"], round(float(it["p"]), 4), round(m.mid, 4) if m is not None and m.mid else None, fc["asof"]])
                        except (KeyError, TypeError, ValueError):
                            continue
                    del pend[:-300]
            n0 = a["n_fills"]
            ctx = Context(now=now, tick=tick_no, bot=bid, pod=a["pod"], cfg=cfg, acct=a, equity=a["_eq"], view=view,
                          history=history, limits=gate.limits_for(a), forecast=fc)
            t_s = time.perf_counter()
            ret = call_with_timeout(lambda: strat.on_tick(ctx), cfg["tick"]["strategy_cpu_s"])
            a["ms"] = round(0.8 * a.get("ms", 0.0) + 0.2 * (time.perf_counter() - t_s) * 1000.0, 2)
            orders = list(ctx.orders) + ([o for o in ret if isinstance(o, dict)] if isinstance(ret, list) else [])
            for o in orders[: cfg["tick"]["max_orders_per_tick"]]:
                broker.execute(a, o)
            a["errs"] = 0
            a["notes"] = ctx._logs
            a["watch"] = ctx._watch
            if a["n_fills"] > n0:
                a["fc_at_fill"] = a.get("fc_n", 0)
        except Exception as e:      # a broken strategy never stops the fund
            a["errs"] = a.get("errs", 0) + 1
            a["last_error"] = f"{type(e).__name__}: {e}"[:200]
            errors.append({"bot": bid, "err": a["last_error"]})
        a["_eq"] = broker.equity(a)
        why = REF.tick_exits(a, None)
        if why:
            retire(a, *why)
    # ---- marks, comp, ledger -------------------------------------------------------------------
    rows = []
    for a in accounts.values():
        a["_eq"] = broker.equity(a)
        LAD.update_hwm(a, a["_eq"])
        rows.append((a["bot"], a["_eq"], a.get("flows", a["start"]), len(a["pos"])))
    for pid, pod in live.items():
        eq = PODS.pod_equity(pod, accounts)
        LAD.update_hwm(pod, eq)
        life = eq - pod["flows"]
        if life > pod.get("comp_hwm", 0.0):
            pod["bonus"] = pod.get("bonus", 0.0) + R.PAPER_BONUS_RATE * (life - pod.get("comp_hwm", 0.0))
            pod["comp_hwm"] = life
        pod["_eq"] = eq
        rows.append(("POD:" + pid, eq, pod["flows"], sum(1 for a in accounts.values() if a["pod"] == pid)))
    fund_aum = PODS.aum(fs, accounts)
    rows.append(("FUND", fund_aum, R.FUND_AUM, len(accounts)))
    if is_slow or now - ts.get("eq_ts", 0) >= cfg["loop"].get("equity_every_s", 600) or events:
        st.append_equity(now, rows)
        ts["eq_ts"] = now
    st.append_fills(now, broker.fills)
    # ---- daily referee -------------------------------------------------------------------------
    today = day(now)
    if ts.get("day") != today:
        if ts.get("day") is not None:
            for a in accounts.values():                        # resolve forecasts for the Brier rule
                keep = []
                for it in a.get("fc_pending") or []:
                    if it[0] in settled and settled[it[0]][1] >= it[3]:
                        if it[2] is not None:
                            a.setdefault("fc_res", []).append([it[1], it[2], settled[it[0]][0]])
                    else:
                        keep.append(it)
                a["fc_pending"] = keep
                if a.get("fc_res"):
                    del a["fc_res"][:-400]
            for bid, why, detail in REF.daily_exits(dict(accounts), now):
                if bid in accounts:
                    retire(accounts[bid], why, detail)
            settled = {k: v for k, v in settled.items() if now - v[1] < 30 * DAY}
        ts["day"] = today
    # ---- weekly close (Sunday 23:59 UTC) -------------------------------------------------------
    wk = alloc.week_id(now)
    if ts.get("week") is None:
        ts["week"] = wk
    elif ts["week"] != wk:
        weekly_close(st, cfg, fs, accounts, bots, live, grave, now, ts["week"], ev, retire)
        ts["week"] = wk
    for w in (alloc.week_id(now - 7 * DAY), ts["week"]):      # CIO +-10% adjustments, applied once per week file
        cio = st.cio_file(w) if w not in fs.get("cio_done", []) else None
        if not cio or not str(cio.get("reason") or "").strip():
            continue
        eqs = {pid: PODS.pod_equity(p, accounts) for pid, p in PODS.live_pods(fs).items()}
        for pid, d in alloc.cio_adjust(fs, cio.get("adjust"), eqs).items():
            PODS.capital_change(fs, fs["pods"][pid], d, eqs[pid], "cio")
            PODS.collect_pod(fs, fs["pods"][pid])
            ev("cio_adjust", pod=pid, delta=round(d, 2), reason=str(cio["reason"])[:200], week=w)
        fs.setdefault("cio_done", []).append(w)
    # ---- persist -------------------------------------------------------------------------------
    for a in list(accounts.values()):
        st.save_account(a)
    for pod in fs["pods"].values():
        pod.pop("_eq", None)
    fs["aum"] = round(PODS.aum(fs, accounts), 2)
    fs["updated"] = now
    st.save_state(fs)
    st.save_graveyard(grave)
    write_json(st.data / "meta" / "settled.json", settled)
    if record and is_slow:
        keep_ids = {split_token(t)[0] for a in accounts.values() for t in list(a["pos"]) + [o["inst"] for o in a["orders"]]}
        keep_ids |= {w for a in accounts.values() for w in (a.get("watch") or [])}
        comp = _compact(snap)
        from .recorder import frame_keeps
        comp["markets"] = [m for m in comp["markets"] if (m.get("vol24") or 0) > 0 or m["id"] in keep_ids
                           or frame_keeps(cfg, m, now)]   # history: traded, ours, or a quoted thin path rung near its close
        sp = st.write_snapshot(comp)
        _FRAME_CACHE[str(sp)] = (now, {m["id"]: m for m in comp["markets"]})
        # the permanent panel (engine/panel.py): finished days of frames and new outcomes are filed for good
        # before the retention rule may delete a raw day; a fault there keeps the raw frames, never loses them
        keep_days, can_prune = cfg["tick"]["snapshot_retention_days"], True
        if live_data:
            try:
                pn_stats = panel.step(cfg, st.data, settled, now)
                if not pn_stats.get("off"):
                    can_prune = panel.safe_to_prune(st.data, now, keep_days)
            except Exception as e:
                pn_stats, can_prune = {"err": f"{type(e).__name__}: {e}"[:160]}, False
            if not can_prune:
                pn_stats["prune_held"] = 1
            if isinstance(snap.get("stats"), dict):
                snap["stats"]["panel"] = pn_stats
        if can_prune:
            st.prune_snapshots(now, keep_days)
        rules = read_json(st.data / "meta" / "rules.json", {}) or {}
        new = dict(rules)
        new.update(snap.get("rules") or {})
        if len(new) > 3000:
            new = {k: v for k, v in new.items() if k in view["by_id"]}
        if new != rules:
            write_json(st.data / "meta" / "rules.json", new)
    if record:
        from .recorder import record_step
        try:
            record_step(st, cfg, snap, accounts, carry, now, is_slow)
        except Exception as e:          # the recorder must never cost a tick
            errors.append({"bot": "recorder", "err": f"{type(e).__name__}: {e}"[:200]})
    if record and live_data:
        # near-close frames (engine/fine.py): the two-minute quotes of every market in its last hours, on any live
        # tick; no venue call, and a failure here never costs the tick
        try:
            f_stats = fine.step(cfg, st.data, snap, now, is_slow, carry)
        except Exception as e:
            f_stats = {"err": f"{type(e).__name__}: {e}"[:160]}
        if isinstance(snap.get("stats"), dict):
            snap["stats"]["fine"] = f_stats
        # the perp trade tape (engine/perpprints.py): every public print of every traded perp, filed for good; its own
        # GETs, never read by a bot or the broker, and a failure here never costs the tick
        try:
            from .http import http_json as _hj
            pp_stats = perpprints.step(cfg, st.data, snap.get("perps") or {}, carry, now, http or _hj)
        except Exception as e:
            pp_stats = {"err": f"{type(e).__name__}: {e}"[:160]}
        if isinstance(snap.get("stats"), dict):
            snap["stats"]["perp_prints"] = pp_stats
        try:                                  # venue candle glitches the readers now clean (health.json, stats.perp_candle_glitches)
            if isinstance(snap.get("stats"), dict) and is_slow:
                snap["stats"]["perp_candle_glitches"] = perptape.candle_glitches(p_candles)
        except Exception:
            pass
    ts.update({"n": tick_no, "last_ts": now, "first_ts": ts.get("first_ts") or now})
    if is_slow:
        ts["slow_ts"] = now
    else:
        ts["fast_n"] = ts.get("fast_n", 0) + 1
    health = {"ts": now, "iso": iso(now), "tick": tick_no, "slow": bool(is_slow), "ok": view["ok"], "err": snap.get("err"),
              "markets": len(view["markets"]), "stats": snap.get("stats"), "ext": snap.get("ext_health"),
              "bots": len(accounts), "pods": len(live), "aum": round(fund_aum, 2), "reserve": round(fs["reserve"], 2),
              "halt": halt, "fills": len([f for f in broker.fills if f["side"] != "settle"]),
              "settles": len([f for f in broker.fills if f["side"] == "settle"]),
              "errors": errors[:20], "events": events[:30], "fetch_ms": snap.get("ms")}
    do_site = build_site and (is_slow or fast is None or now - ts.get("site_ts", 0) >= cfg["loop"].get("site_every_s", 300))
    if do_site:
        ts["site_ts"] = now
    write_json(ts_path, ts)
    health["elapsed_ms"] = int((time.time() - t_start) * 1000)
    write_json(st.data / "health.json", health, indent=1)
    row = {"ts": int(now), "n": tick_no, "ok": view["ok"], "slow": bool(is_slow), "fills": health["fills"],
           "bots": len(accounts), "errs": len(errors), "ms": health["elapsed_ms"], "aum": round(fund_aum, 2)}
    if (snap.get("stats") or {}).get("at"):        # every live tick: when each fetch stage ended, s after the fetch began
        row["at"] = snap["stats"]["at"]            # (perps first: engine/fetch.py). Additive; no decision reads it
    rs = ((snap.get("stats") or {}).get("recorder_slots") or {}) if is_slow else {}
    if rs:          # the recorder-slot raise gate (config recorder._raise_doc) reads these: scripts/recorder_gate.py
        row["rs"] = [rs.get("targets"), rs.get("fetched"), rs.get("deadline_skipped"), rs.get("errors"), snap.get("ms")]
        if (snap.get("stats") or {}).get("phase_ms"):      # additive diagnostics (the gate ignores them): where the seconds went
            row["ph"] = snap["stats"]["phase_ms"]
        if (snap.get("stats") or {}).get("phase_req"):     # HTTP attempts per phase, same order as ph (requests/s = pr / ph)
            row["pr"] = snap["stats"]["phase_req"]
        if (snap.get("stats") or {}).get("phase_429"):     # attempts answered 429 per phase (same order as pr)
            row["p429"] = snap["stats"]["phase_429"]
        if (snap.get("stats") or {}).get("bucket_rate") is not None:    # pacing the scan ended at (adaptive_rate)
            row["br"] = snap["stats"]["bucket_rate"]
        if (snap.get("stats") or {}).get("series_errors"):    # mandate series whose first page failed all attempts
            row["se"] = sorted(set(snap["stats"]["series_errors"]))[:20]
        if rs.get("err_kinds"):
            row["ek"] = rs["err_kinds"]
        if rs.get("get_s"):
            row["gs"] = rs["get_s"]
    append_lines(st.data / "ticks.jsonl", [json.dumps(row, separators=(",", ":"))])
    site_error = None
    if do_site:
        from . import sitegen
        try:
            sitegen.build(st, cfg, now)
        except Exception as e:      # the screen is drawn from the books; it never costs a tick
            site_error = f"{type(e).__name__}: {e}"[:300]
            print(f"sitegen failed, tick kept: {site_error}", file=sys.stderr)
    summary = {"tick": tick_no, "slow": bool(is_slow), "ts": now, "ok": view["ok"], "bots": len(accounts), "pods": len(live),
               "aum": round(fund_aum, 2), "fills": health["fills"], "settles": health["settles"], "errors": errors,
               "events": events, "elapsed_ms": health["elapsed_ms"]}
    if site_error:
        summary["site_error"] = site_error
    if verbose:
        print(json.dumps(summary, indent=1, default=str))
    return summary


def all_stats(st, cfg, accounts, now):
    """Lifetime stats for every live bot (DSR with N = every bot ever seated) and per-id rows."""
    rows = st.equity_rows()
    stats = {}
    for bid, a in accounts.items():
        s = lifetime(rows.get(bid, []), a["start"], cfg)
        s.update({"pnl": a["_eq"] - a.get("flows", a["start"]), "fills": a.get("n_fills", 0),
                  "age_days": (now - a["born"]) / DAY})
        stats[bid] = s
    n_trials = len(list((st.data / "accounts").glob("*.json"))) if (st.data / "accounts").exists() else len(accounts)
    deflated(stats, max(n_trials, len(accounts)))
    return stats, rows


def weekly_close(st, cfg, fs, accounts, bots, live, grave, now, week, ev, retire):
    """Rank, allocate, crown, cull and kill by ranking for the week that just closed."""
    t0, t1 = alloc.week_bounds(now - 3600)
    stats, rows = all_stats(st, cfg, accounts, now)
    eqs = {pid: PODS.pod_equity(p, accounts) for pid, p in live.items()}
    rows_by_pod = {pid: rows.get("POD:" + pid, []) for pid in live}
    ranking = alloc.rank_pods(fs, rows_by_pod, eqs, t0, t1, now)
    bot_rank = []
    from fund.perf import period_stats, score
    for bid, a in accounts.items():
        ps = period_stats(rows.get(bid, []), t0, t1, max(1.0, a.get("alloc", a["start"])))
        s = stats.get(bid, {})
        bot_rank.append({"bot": bid, "pod": a["pod"], "module": a.get("module"), "fills": a.get("n_fills", 0),
                         "pnl": round(ps["pnl"], 2), "score": round(score(ps["ret"], ps["dd"], s.get("age_days", 0)), 4),
                         "sharpe": s.get("sharpe"), "dsr": s.get("dsr")})
    bot_rank = [b for b in bot_rank if b["fills"] >= R.BOT_MIN_FILLS_TO_RANK]
    bot_rank.sort(key=lambda b: (-b["score"], -b["pnl"]))
    for i, (pid, info) in enumerate(ranking, start=1):
        fs["pods"][pid].setdefault("ranks", []).append([week, i])
        del fs["pods"][pid]["ranks"][:-26]
    dead = alloc.death_by_ranking(fs, ranking)
    moves = alloc.plan_moves(fs, [r for r in ranking if r[0] not in {d[0] for d in dead}])
    for pid, delta in sorted(moves.items(), key=lambda kv: kv[1]):      # decreases first: they refill the reserve
        PODS.capital_change(fs, fs["pods"][pid], delta, eqs[pid], "allocator")
        PODS.collect_pod(fs, fs["pods"][pid])
        ev("capital_move", pod=pid, delta=round(delta, 2), week=week)
    king, traders = alloc.crown(ranking, bot_rank, week)
    k = st.kings()
    if king:
        k["history"].append(king)
        k["hall"].append({"week": week, "pod": king["pod"], "pm": fs["pods"][king["pod"]].get("pm"), "pnl": king["pnl"]})
        if king.get("champion"):
            k["templates"].append({"week": week, "bot": king["champion"], "module": king.get("template"), "pod": king["pod"]})
        ev("king", **king)
    k["current"] = king
    k["traders"] = traders
    k["ranking"] = [[pid, {kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in info.items()}] for pid, info in ranking]
    st.save_kings(k)
    for pid, cause in dead:
        pod = fs["pods"][pid]
        pod["state"] = "dead"
        pod["cause"] = cause
        for a in [x for x in accounts.values() if x["pod"] == pid]:
            retire(a, "pod-black", cause)
        life = eqs[pid] - pod["flows"]
        grave.setdefault("pods", []).append({"id": pid, "gen": pod["gen"], "pm": pod.get("pm"), "label": pod.get("label"),
                                             "mandate": pod.get("mandate"), "born": pod["born"], "died": now, "cause": cause,
                                             "life_pnl": round(life, 2), "postmortem": f"LESSONS.md#{pid.lower()}-gen{pod['gen']}"})
        PODS.kill_pod(fs, pod, now, cause)
        live.pop(pid, None)
        ev("pod_black", pod=pid, gen=pod["gen"], pm=pod.get("pm"), cause=cause, life_pnl=round(life, 2))
    for bid, why, detail in REF.weekly_cull({b: a for b, a in accounts.items()}, {b: dict(stats.get(b, {}), pnl=accounts[b]["_eq"] - accounts[b].get("flows", accounts[b]["start"])) for b in accounts}, now):
        if bid in accounts:
            retire(accounts[bid], why, detail)
    for bid, a in accounts.items():
        ok, fails = REF.graduation(stats.get(bid, {}), a, now)
        if ok and not a.get("graduated"):
            a["graduated"] = now
            ev("graduated", bot=bid, pod=a["pod"])
        a["grad_fails"] = fails
    for pid, p in fs["pods"].items():
        if p.get("status") == "active":
            p["week_capital"] = PODS.pod_equity(p, accounts)
    write_json(st.data / "fund" / "weekly" / f"{week}.json", {
        "week": week, "closed": now, "ranking": [[pid, info] for pid, info in ranking], "moves": moves,
        "dead": dead, "king": king, "traders": traders, "bots": bot_rank[:48]}, indent=1)
    ev("weekly_close", week=week, ranking=[pid for pid, _ in ranking], moves={k2: round(v, 2) for k2, v in moves.items()})
