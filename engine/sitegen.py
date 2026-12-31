"""The tracker: data/site/index.html (+ data.json), drawn only from the ledger and the research tree.

GitHub Pages serves it live (the page re-fetches data.json every 2 minutes); the same file with the
data inlined is published as a claude.ai artifact snapshot. Paper results only.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from fund import ladder as LAD
from fund import risk as R
from fund.perf import lifetime, period_stats

from .scoring import downsample
from .store import read_json, write_json
from .util import day

TEMPLATE = Path(__file__).resolve().parent.parent / "site" / "template.html"



def _acct_eq(a):
    """Bot equity as the engine marks it: cash + event contracts at their marks + perps' unrealised P&L."""
    eq = a["cash"] + sum(x["q"] * x.get("mk", x["avg"]) for x in a["pos"].values())
    return eq + sum(x["q"] * ((x.get("mk") or x["avg"]) - x["avg"]) for x in (a.get("perp") or {}).values())

def _front(path):
    try:
        txt = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    parts = txt.split("---")
    out = {}
    if len(parts) >= 3:
        for ln in parts[1].splitlines():
            if ":" in ln and not ln.startswith(" "):
                k, v = ln.split(":", 1)
                out[k.strip()] = v.split("#")[0].strip()
    m = re.search(r"verdict:\s*(VERIFIED WITH CORRECTIONS|VERIFIED|REJECTED)", txt)
    out["verdict"] = m.group(1) if m else None
    return out


def _rank_line():
    """Weekly capital moves, read from fund/risk.py so the site cannot drift from the code."""
    ups = ", ".join(f"rank {r} +{v:.0%}" for r, v in sorted(R.RANK_CHANGES.items()))
    return (f"winner takes most: {ups} (positive week required; reserve first, then from the bottom pods; probation pods get "
            f"no increase), rank {max(R.RANK_CHANGES) + 1} and below nothing; the bottom pod {R.BOTTOM_CHANGE:.0%} "
            f"if its week and its life P&L are both negative")


def _compute_line():
    w = R.SHIFT_WEIGHTS
    f = lambda k: f"{w[k][0]:g}x shifts and {w[k][1]} subagent{'s' if w[k][1] != 1 else ''}"
    return f"{f('king')}; ranks 2-3: {f('top3')}; others: {f('other')}; probation: {f('probation')}"


def _rules():
    return {"ladder": [["Green", f"below {R.POD_AMBER:.1%}", "normal limits"],
                       ["Amber", f">= {R.POD_AMBER:.1%}", "new orders at half size; PM files a recovery note"],
                       ["Red", f">= {R.POD_RED:.0%}", f"half the capital back to the reserve; {R.PROBATION_DAYS}-day probation"],
                       ["Black", f">= {R.POD_BLACK:.1%} of HWM capital, or a 2nd Red in {R.SECOND_RED_WINDOW_DAYS} days",
                        "flattened, bots to the graveyard, PM fired"]],
            "bot": [f"-{R.BOT_HALVE:.0%} from HWM: allocation halved, frozen {R.BOT_FREEZE_HOURS} h, PM decides",
                    f"-{R.BOT_RETIRE:.0%}: retired by the Referee", f"idle: no fills in {R.QUANT_IDLE_DAYS} days with no open position and no resting orders "
                    f"(forecasters: {R.FORECASTER_IDLE_BRIEFS} briefs with no fill and no open position)",
                    f"{R.MAX_CONSECUTIVE_ERRORS} consecutive errors: retired", "weekly: worst bot per pod (7+ days, 10+ fills, P&L and Sharpe < 0)",
                    f"forecasters: Brier worse than the market's after {R.BRIER_MIN_RESOLVED} resolved"],
            "sizing": [f"per market: worst-case loss <= {R.MAX_MARKET_LOSS_FRAC:.1%} of pod capital",
                       f"per subject: <= min({R.MAX_SUBJECT_LOSS_FRAC:.1%} x capital, {R.SUBJECT_ROOM_FRAC:.0%} x room to the next line)",
                       f"fund-wide per subject: <= {R.FUND_SUBJECT_LOSS_FRAC:.0%} of AUM", "no leverage; maker orders post-only",
                       f"no averaging down {R.NO_AVERAGE_DOWN_MOVE * 100:.0f}c against you without a fresh fair",
                       f"forecasts expire after {R.FORECAST_TTL_HOURS} h", "ops/HALT stops all new orders"],
            "rewards": [f"score = return / max(max drawdown, {R.MIN_DD_FLOOR:.0%}) x min(1, age/{R.MATURITY_DAYS} d)",
                        _rank_line(),
                        f"pod capital ${R.POD_CAPITAL_MIN:,.0f}-${R.POD_CAPITAL_MAX:,.0f}; reserve floor ${R.RESERVE_FLOOR:,.0f}",
                        "King: crown, Hall of Fame, the weekly PM letter, a forkable template, " + _compute_line(),
                        f"paper bonus: {R.PAPER_BONUS_RATE:.0%} of P&L above the pod's high-water mark",
                        f"death by ranking: bottom {R.BOTTOM_WEEKS_TO_DIE} weeks running, negative life P&L, {R.MIN_AGE_DAYS_TO_DIE}+ days old"],
            "graduation": [f"{R.GRAD_MIN_DAYS} days live, {R.GRAD_MIN_SETTLED}+ settled trades, Sharpe >= {R.GRAD_MIN_SHARPE}, "
                           f"Deflated Sharpe prob >= {R.GRAD_MIN_DSR:.0%}, max DD <= {R.GRAD_MAX_DD:.0%}; forecasters beat the market's Brier",
                           "eligible for real money only by the owner's decision, in chat"]}


def collect(st, cfg, now):
    fs = st.state() or {"pods": {}, "reserve": 0.0}
    health = read_json(st.data / "health.json", {}) or {}
    roster = {b["id"]: b for b in st.roster().get("bots", [])}
    kings = st.kings()
    grave = st.graveyard()
    rows = st.equity_rows(since_day=day(now - 60 * 86400))
    accts = {}
    for p in sorted((st.data / "accounts").glob("*.json")) if (st.data / "accounts").exists() else []:
        a = read_json(p)
        if a:
            accts[a["bot"]] = a
    standing = {}
    cur = (kings.get("current") or {}).get("pod")
    rank = {pid: i + 1 for i, (pid, _) in enumerate(kings.get("ranking") or [])}
    w0 = now - ((now - 4 * 86400) % (7 * 86400))          # Monday 00:00 UTC of this week
    pods = []
    for pid, p in sorted(fs.get("pods", {}).items()):
        live_b = [a for a in accts.values() if a.get("pod") == pid and a.get("status", "active") == "active" and a.get("gen", 1) == p.get("gen", 1)]
        eq = p["cash"] + sum(_acct_eq(a) for a in live_b) if p.get("status") == "active" else 0.0
        st_name = "probation" if p.get("state") == "red" else ("king" if pid == cur else ("top3" if rank.get(pid, 99) <= 3 else "other"))
        standing[pid] = st_name
        r = rows.get("POD:" + pid, [])
        wk = period_stats(r, w0, now, max(1.0, eq)) if r else {"pnl": 0.0, "dd": 0.0}
        curve = [[t, round(e - fl + R.POD_START_CAPITAL, 2)] for t, e, fl in downsample(r, 120)]
        pods.append({"id": pid, "gen": p.get("gen", 1), "label": p.get("label"), "pm": p.get("pm"), "mandate": p.get("mandate"),
                     "status": p.get("status"), "state": p.get("state"), "equity": round(eq, 2), "flows": round(p.get("flows", 0.0), 2),
                     "pnl": round(eq - p.get("flows", 0.0), 2) if p.get("status") == "active" else None,
                     "loss": round(LAD.loss_frac(p, eq), 5) if p.get("status") == "active" else None,
                     "room": round(LAD.room(p, eq), 2) if p.get("status") == "active" else None,
                     "week_pnl": round(wk["pnl"], 2), "rank": rank.get(pid), "standing": st_name,
                     "probation_until": p.get("probation_until") or None, "bonus": round(p.get("bonus", 0.0), 2),
                     "bots": len(live_b), "events": (p.get("events") or [])[-6:], "curve": curve, "cause": p.get("cause")})
    bots = []
    for bid, a in sorted(accts.items()):
        b = roster.get(bid, {})
        eq = _acct_eq(a)
        s = lifetime(rows.get(bid, []), a["start"], cfg) if rows.get(bid) else {}
        n = a.get("edge_n", 0)
        bots.append({"id": bid, "pod": a.get("pod"), "name": a.get("name") or b.get("name"), "species": a.get("species", "quant"),
                     "status": a.get("status", "active"), "equity": round(eq, 2), "alloc": round(a.get("alloc", 0.0), 2),
                     "pnl": round(eq - a.get("flows", a["start"]), 2) if a.get("status", "active") == "active" else None,
                     "pnl_pct": round((eq - a.get("flows", a["start"])) / max(1.0, a.get("alloc") or a["start"]), 5),
                     "fills": a.get("n_fills", 0), "settled": a.get("n_settled", 0), "npos": len(a.get("pos", {})) + len(a.get("perp") or {}),
                     "perps": {t: [round(x["q"], 2), round(x["avg"], 5), round(x.get("mk") or x["avg"], 5)] for t, x in (a.get("perp") or {}).items()},
                     "funding": round(a.get("funding", 0.0), 2), "paused": bool(a.get("paused")),
                     "nrest": len(a.get("orders", [])) + len(a.get("perp_orders", [])), "fees": round(a.get("fees", 0.0), 2),
                     "edge_fill": round(a.get("edge_sum", 0.0) / n, 4) if n else None,
                     "edge_real": round(a.get("real_edge_sum", 0.0) / n, 4) if n else None,
                     # the sample behind those two: independent settled positions and distinct events (nested rungs of one
                     # close are one bet); edge_cover = share of edge_n (lots) these counts cover, < 1 for older accounts
                     "edge_pos": a.get("edge_pos") if n else None,
                     "edge_ev": len(set(a.get("edge_evs") or [])) if n and a.get("edge_evs") is not None else None,
                     "edge_cover": round(min(1.0, a.get("edge_pos_lots", 0) / n), 3) if n else None,
                     "sharpe": None if s.get("sharpe") is None else round(s["sharpe"], 2),
                     "maxdd": round(s.get("maxdd", 0.0), 4) if s else 0.0, "ladder": a.get("ladder"),
                     "frozen": (a.get("frozen_until") or 0) > now, "rookie": bool(a.get("rookie_until")), "graduated": bool(a.get("graduated")),
                     "last_fill": a.get("last_fill"), "born": a.get("born"), "notes": a.get("notes") or [], "last_reject": a.get("last_reject"),
                     "miss": a.get("miss", 0), "last_miss": a.get("last_miss"),
                     "errs": a.get("errs", 0), "module": a.get("module") or b.get("module"), "idea": b.get("idea"), "clock": b.get("cadence"),
                     "beat": b.get("beat"), "parent": b.get("parent")})
    ideas = []
    base = st.root / "research" / "ideas"
    for p in sorted(base.glob("*.md")) if base.exists() else []:
        f = _front(p)
        ideas.append({"id": f.get("id") or p.stem, "title": f.get("title"), "family": f.get("family"), "mandate": f.get("mandate"),
                      "status": f.get("status", "open"), "verdict": f.get("verdict")})
    bandit = read_json(st.root / "research" / "bandit.json", {}) or {}
    letter = None
    for lp in sorted((st.root / "research" / "letters").glob("*.md"))[-1:] if (st.root / "research" / "letters").exists() else []:
        letter = {"week": lp.stem, "text": lp.read_text(encoding="utf-8")[:4000]}
    events = []
    try:
        lines = (st.data / "fund" / "events.jsonl").read_text(encoding="utf-8").splitlines()[-60:]
        events = [json.loads(x) for x in lines][::-1]
    except (OSError, json.JSONDecodeError):
        pass
    fund_rows = rows.get("FUND", [])
    aum = fs.get("aum") or (fs.get("reserve", 0.0) + sum(p["equity"] for p in pods))
    return {
        "generated": now, "fund": {"name": cfg.get("fund_name", "Kalshi Capital"), "aum": round(aum, 2), "reserve": round(fs.get("reserve", 0.0), 2),
                                   "start": R.FUND_AUM, "pnl": round(aum - R.FUND_AUM, 2), "halt": bool(health.get("halt")),
                                   "tick": health.get("tick"), "last_tick": health.get("ts"), "ok": health.get("ok"), "markets": health.get("markets"),
                                   "fast_seconds": cfg["tick"]["fast_seconds"], "born": fs.get("born"), "week": kings.get("ranking") and (kings.get("history") or [{}])[-1].get("week"),
                                   "curve": [[t, round(e, 2)] for t, e, _ in downsample(fund_rows, 160)]},
        "pods": pods, "bots": bots,
        "research": {"ideas": ideas, "bandit": bandit.get("arms", {}),
                     "pipeline": {k: sum(1 for i in ideas if i["status"] == k) for k in ("open", "claimed", "gated", "seated", "killed", "rejected")}},
        "kings": {"current": kings.get("current"), "history": (kings.get("history") or [])[-20:], "traders": kings.get("traders") or [],
                  "hall": (kings.get("hall") or [])[-30:], "templates": (kings.get("templates") or [])[-10:], "letter": letter},
        "graveyard": {"pods": grave.get("pods", [])[-40:][::-1], "bots": grave.get("bots", [])[-120:][::-1]},
        "events": events, "rules": _rules(),
    }


def build(st, cfg, now=None):
    now = now or time.time()
    data = collect(st, cfg, now)
    out = st.data / "site"
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "data.json", data)
    tpl = TEMPLATE.read_text(encoding="utf-8") if TEMPLATE.exists() else "<!doctype html><title>Kalshi Capital</title><pre id=d></pre>"
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    (out / "index.html").write_text(tpl.replace("/*__DATA__*/null", blob), encoding="utf-8")
    return out / "index.html"
