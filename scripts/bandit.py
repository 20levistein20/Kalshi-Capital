#!/usr/bin/env python3
"""Research direction bandit (RD-Agent style). Run daily by the Head of Research.

  python3 scripts/bandit.py update        recompute arm rewards from the ledger
  python3 scripts/bandit.py pick [--n 3]  Thompson-sample the next directions (20% exploration floor)

Reward of an arm = realised net P&L per $10,000 of bots born from ideas in that family, mapped to
[0, 1] with 0.5 = break-even (+-2% per $10k saturates). Beta(a, b) is refit from (bots, reward).

What counts (fix of ops/requests/HoR-bandit-unsettled-reward.md): only SETTLED event-contract trades.
  * A position counts when its market has a settlement result: it was held to settlement, or it was
    closed earlier and the market has since settled (data/meta/settled.json).
  * A position the CODE closed early (Risk Engine ladder retire, PM retirement, pod black, desk-trader
    flatten, ...: CODE_CLOSE_TAGS) is re-marked at the settled side, i.e. valued as if held to settlement
    (buys at their fills, no exit price), because a forced exit price is not the bot's edge. A bot's own
    early exits keep their realised P&L once the market has settled.
  * Positions whose market has not settled (still open, or closed early and unresolved) and every perp
    trade (perps never settle) are NOT in the reward; their P&L is listed as information (unsettled_pnl).

The unit of evidence is the independent CLOSE DAY, not the bot and not the rung (2026-12-27, ops/IMPROVE):
  * Until then every bot with 5 settled trades was one observation, and nested rungs of one close are 5 trades, so
    `ladderfair` stood at Beta(6, 1) on "five winning bots" whose whole record is 4 close days (three of them one
    directional week), while the family was -$32 per $10k booked and loses or is flat on 17 to 69 close days of
    Kalshi's own history.
  * Now: every counted position is filed under the UTC day its market settled; all the family's bots are pooled per
    day (P&L of the day / the allocation of the bots that had a position settle that day, per $10,000, mapped to
    [0, 1] as before); a day is ONE observation however many rungs, events or bots traded it. An arm moves only once
    its family has MIN_DAYS (3) such days, and the live ledger adds at most LIVE_W_MAX (12) observations to an arm.
  * History verdicts count too: `research/backtests/<stem>.json` holds each file's `backtest.py --mode history` result
    (P&L per close day on Kalshi's candles). Per family and per base file (mutants `_mN` of one file trade the same
    days: the member with the most close days stands for the group) a replay made after the replay fix (it records
    `cull_rule.off_in_replay`) with HIST_MIN_DAYS (20) close days adds HIST_W (2) observations at reward
    0.5 + t / 8 (t of the daily mean; +4 saturates), at most HIST_W_MAX (6) per arm. It is quotes-only evidence at
    an assumed depth, which is why 69 close days weigh 2 and not 69.
  * a = 1 + live + history. `days`, `live` and `history` in research/bandit.json show every term; `booked` next to
    each day is the P&L the ledger really booked (the re-mark is a counterfactual: read both). `pnl_per_10k` (all
    P&L) is information; `excluded` says per bot why it moved nothing ("unproven").
"""
import argparse
import glob
import json
import pathlib
import random
import re
import time

from _common import DATA, ROOT, account, rj, roster

MIN_SETTLED = 5              # kept for callers; no longer what moves an arm (MIN_DAYS does)
MIN_DAYS = 3                 # independent close days a family needs before the live ledger moves its arm
LIVE_W_MAX = 12.0            # the most observations the live ledger adds to one arm
HIST_MIN_DAYS = 20           # close days a history replay needs to count (backtest.py's own bar for evidence)
HIST_W = 2.0                 # observations per independent history replay (quotes-only evidence)
HIST_W_MAX = 6.0             # the most observations history adds to one arm
HIST_T_SCALE = 8.0           # history reward = 0.5 + t / 8, clipped to [0, 1]
EPS = 1e-6
# Fill tags written when code (not the bot's strategy) closes a position: runner.retire(cause) uses the
# referee causes ("ladder", "faulted", "idle", "outforecast", "weekly-cull", "pod-black"), the PM's
# "retired-by-pm", the desk trader's "flattened by desk trader", broker.liquidate's default
# "liquidation" and close_worst_first's "red: excess closed".
CODE_CLOSE_TAGS = frozenset({"ladder", "faulted", "idle", "outforecast", "weekly-cull", "pod-black",
                             "retired-by-pm", "flattened by desk trader", "liquidation", "red: excess closed"})


def family_of(idea, root=None):
    if not idea:
        return None
    root = pathlib.Path(root) if root else ROOT
    p = root / "research" / "ideas" / f"{idea}.md"
    if p.exists():
        for ln in p.read_text().split("---")[1].splitlines():
            if ln.startswith("family:"):
                return ln.split(":", 1)[1].split("#")[0].strip().lower()
    return idea.split("-")[0].lower()


# ---------------------------------------------------------------------------------- pure functions
def split_token(tok):
    """'K:ABC:Y' -> ('K:ABC', 'Y'); anything else -> (tok, None)."""
    if isinstance(tok, str) and (tok.endswith(":Y") or tok.endswith(":N")):
        return tok[:-2], tok[-1]
    return tok, None


def replay_positions(fills):
    """Rebuild event-contract position lifecycles for ONE bot from its fills (ledger order).

    Returns (cycles, n_perp_fills). A cycle runs from the first buy of a token to the fill that takes the
    quantity back to zero. Each cycle: {tok, mid, side, status ('open'|'settle'|'sell'|'code'), q, real
    (actual booked P&L incl. fees), real_vol (P&L if every code-closed lot had been left open: i.e. without
    the code exit's proceeds and fee), code_q, code_basis}. Accounting mirrors engine/broker.py: average
    cost, fees reduce P&L on buys and sells, settlement pays `px` per contract."""
    open_, cycles, n_perp = {}, [], 0
    for f in fills:
        tok = f.get("inst") or ""
        if f.get("perp") or not tok.startswith("K:"):
            n_perp += 1
            continue
        qty, px, fee, side = float(f.get("qty") or 0.0), float(f.get("px") or 0.0), float(f.get("fee") or 0.0), f.get("side")
        c = open_.get(tok)
        if c is None:
            if side != "buy":
                continue                                    # a sell/settle without a buy in this ledger: ignore
            mid, s = split_token(tok)
            c = open_[tok] = {"tok": tok, "mid": mid, "side": s, "q": 0.0, "avg": 0.0, "real": 0.0, "real_vol": 0.0,
                              "code_q": 0.0, "code_basis": 0.0, "status": "open", "ts": f.get("ts")}
        if side == "buy":
            c["avg"] = (c["q"] * c["avg"] + qty * px) / (c["q"] + qty) if c["q"] + qty > 0 else px
            c["q"] += qty
            c["real"] -= fee
            c["real_vol"] -= fee
        elif side in ("sell", "settle"):
            qty = min(qty, c["q"]) if side == "sell" else c["q"]
            realised = (px - c["avg"]) * qty
            c["real"] += realised - fee
            if side == "sell" and f.get("tag") in CODE_CLOSE_TAGS:
                c["code_q"] += qty
                c["code_basis"] += qty * c["avg"]
            else:
                c["real_vol"] += realised - fee
            c["q"] -= qty
            c["end_ts"] = f.get("ts")
            if c["q"] <= EPS:
                c["status"] = "settle" if side == "settle" else ("code" if c["code_q"] > 0 else "sell")
                c["q"] = 0.0
                cycles.append(open_.pop(tok))
    cycles.extend(open_.values())
    return cycles, n_perp


def utc_day(ts):
    """'YYYY-MM-DD' (UTC) of a timestamp; '?' when there is none (all such positions share one day)."""
    try:
        return time.strftime("%Y-%m-%d", time.gmtime(float(ts)))
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def settle_bot(fills, settled):
    """Per-bot settled-trade view. `settled` is data/meta/settled.json: market id -> [payout of YES, ts].

    Counts a cycle when it was held to settlement, or closed early (own exit or code exit) in a market that has
    since settled; code exits are re-marked at the settled side. Open cycles and early closes in unsettled markets
    are not counted. Every counted position carries `day`, the UTC day its market settled (the unit of
    evidence in arm_reward). Returns {n_settled, n_remarked, n_unsettled_closed, n_open, n_perp_fills, settled_pnl,
    settled_pnl_actual, positions}."""
    cycles, n_perp = replay_positions(fills)
    out = {"n_settled": 0, "n_remarked": 0, "n_unsettled_closed": 0, "n_open": 0, "n_perp_fills": n_perp,
           "settled_pnl": 0.0, "settled_pnl_actual": 0.0, "positions": []}
    for c in cycles:
        res = settled.get(c["mid"])
        rec = {"tok": c["tok"], "status": c["status"], "pnl_booked": round(c["real"], 2), "counted": False}
        if c["status"] == "open":
            out["n_open"] += 1
        elif c["status"] == "settle" or res is not None:
            pay_yes = float(res[0] if isinstance(res, (list, tuple)) else res) if res is not None else None
            pnl = c["real"]
            if c["status"] == "code":
                pay = pay_yes if c["side"] == "Y" else 1.0 - pay_yes
                pnl = c["real_vol"] + c["code_q"] * pay - c["code_basis"]
                out["n_remarked"] += 1
                rec["remarked_at"] = round(pay, 4)
            out["n_settled"] += 1
            out["settled_pnl"] += pnl
            out["settled_pnl_actual"] += c["real"]
            ts = res[1] if isinstance(res, (list, tuple)) and len(res) > 1 and res[1] else c.get("end_ts")
            rec.update(counted=True, pnl_settled=round(pnl, 2), day=utc_day(ts))
        else:
            out["n_unsettled_closed"] += 1
        out["positions"].append(rec)
    for k in ("settled_pnl", "settled_pnl_actual"):
        out[k] = round(out[k], 4)
    return out


def bot_pnl(acct, grave=None):
    """Net P&L as before: equity minus flows from the account; the graveyard's pnl for a retired bot."""
    eq = acct["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in acct["pos"].values())
    pnl = eq - acct.get("flows", acct["start"])
    if grave:
        pnl = grave.get("pnl", pnl)
    return pnl


def _clip01(x):
    return min(1.0, max(0.0, x))


def family_days(rows):
    """{day: {pnl, booked, n, bots: {id: cap}}}: every counted position of a family's bots, pooled by the UTC day
    its market settled. `pnl` is the settled view (code exits re-marked), `booked` what the ledger booked."""
    days = {}
    for r in rows:
        for p in r.get("positions") or []:
            if not p.get("counted"):
                continue
            d = days.setdefault(p.get("day") or "?", {"pnl": 0.0, "booked": 0.0, "n": 0, "bots": {}})
            d["pnl"] += p.get("pnl_settled", 0.0)
            d["booked"] += p.get("pnl_booked", 0.0)
            d["n"] += 1
            d["bots"][r["id"]] = r["cap"]
    return days


def history_terms(history):
    """(a_add, b_add, table) from a family's history replays: [{file, group, days, t, net, fresh}]. One member per
    group (the most close days, then the newest run) counts when it is fresh and has HIST_MIN_DAYS close days."""
    best, table = {}, []
    for h in history or []:
        ok = bool(h.get("fresh")) and (h.get("days") or 0) >= HIST_MIN_DAYS and h.get("t") is not None
        row = dict(h, counted=False,
                   why=None if ok else ("run before the replay fix: re-run it" if not h.get("fresh") else
                                        f"under {HIST_MIN_DAYS} close days" if (h.get("days") or 0) < HIST_MIN_DAYS else "no t"))
        table.append(row)
        if ok:
            cur = best.get(h["group"])
            if cur is None or (row["days"], row.get("ran") or 0) > (cur["days"], cur.get("ran") or 0):
                best[h["group"]] = row
    for row in table:
        if row["why"] is None and best.get(row["group"]) is not row:
            row["why"] = "a sibling of the same file with more close days stands for the group"
    scale = min(1.0, HIST_W_MAX / (HIST_W * len(best))) if best else 0.0
    a_add = b_add = 0.0
    for row in best.values():
        r_ = _clip01(0.5 + row["t"] / HIST_T_SCALE)
        row.update(counted=True, r=round(r_, 4), weight=round(HIST_W * scale, 4))
        a_add += HIST_W * scale * r_
        b_add += HIST_W * scale * (1.0 - r_)
    return a_add, b_add, table


def arm_reward(rows, min_settled=MIN_SETTLED, history=None, min_days=MIN_DAYS):
    """rows: [{id, pnl, cap, settled_pnl, n_settled, positions, ...}] of one family (settle_bot's fields);
    history: the family's history replays (history_terms). Returns the arm fields. The unit is the close day."""
    n_all = len(rows)
    per_all = sum(r["pnl"] / r["cap"] * 10000.0 for r in rows) / n_all if n_all else None
    days = family_days(rows)
    table, rs = {}, []
    for d in sorted(days):
        x = days[d]
        cap = sum(x["bots"].values()) or 1.0
        per = x["pnl"] / cap * 10000.0
        r_ = _clip01(0.5 + per / 400.0)
        rs.append(r_)
        table[d] = {"pnl": round(x["pnl"], 2), "booked": round(x["booked"], 2), "per_10k": round(per, 2),
                    "r": round(r_, 4), "positions": x["n"], "bots": sorted(x["bots"])}
    n_days = len(rs)
    moved = n_days >= min_days
    scale = min(1.0, LIVE_W_MAX / n_days) if moved else 0.0
    live_a, live_b = scale * sum(rs), scale * sum(1.0 - r for r in rs)
    hist_a, hist_b, hist = history_terms(history)
    excluded, detail = {}, {}
    for r in rows:
        bot_days = sorted({p.get("day") or "?" for p in r.get("positions") or [] if p.get("counted")})
        detail[r["id"]] = {"pnl": round(r["pnl"], 2), "pnl_per_10k": round(r["pnl"] / r["cap"] * 10000.0, 2),
                           "n_settled": r["n_settled"], "close_days": len(bot_days),
                           "settled_pnl": round(r["settled_pnl"], 2),
                           "unsettled_pnl": round(r["pnl"] - r["settled_pnl_actual"], 2),
                           "remark_adj": round(r["settled_pnl"] - r["settled_pnl_actual"], 2),
                           "n_remarked": r.get("n_remarked", 0), "n_perp_fills": r.get("n_perp_fills", 0)}
        if not bot_days:
            excluded[r["id"]] = (f"unproven: no settled trade (P&L {r['pnl']:+.2f} is unsettled, perp or open)")
        elif not moved:
            excluded[r["id"]] = (f"unproven: the family has {n_days} close day(s) < {min_days} (this bot: "
                                 f"{r['n_settled']} settled trades on {len(bot_days)}; P&L {r['pnl']:+.2f})")
    booked = sum(x["booked"] for x in days.values())
    settled = sum(x["pnl"] for x in days.values())
    out = {"bots": [r["id"] for r in rows], "pnl_per_10k": None if per_all is None else round(per_all, 2),
           "n_eligible": n_days if moved else 0, "excluded": excluded, "detail": detail, "min_days": min_days,
           "days": table,
           "live": {"close_days": n_days, "moved": moved, "weight": round(scale * n_days, 4),
                    "a_add": round(live_a, 4), "b_add": round(live_b, 4),
                    "settled_pnl": round(settled, 2), "booked_pnl": round(booked, 2),
                    "note": (None if moved else f"unproven: {n_days} close day(s) < {min_days}")},
           "history": {"a_add": round(hist_a, 4), "b_add": round(hist_b, 4), "replays": hist},
           "pnl_per_10k_settled": round(sum(t["per_10k"] for t in table.values()) / n_days, 2) if moved else None,
           "a": round(1.0 + live_a + hist_a, 4), "b": round(1.0 + live_b + hist_b, 4)}
    out.pop("min_settled", None)
    return out


def history_evidence(root, bots):
    """{family: [{file, group, days, t, net, ran, fresh}]} from research/backtests/*.json (backtest.py --mode history).
    A file's family: the idea of the bot seated on it, else of the bot seated on its parent (`_mN` stripped), else
    the first idea id named in its source. `fresh`: made after the replay fix (it records cull_rule.off_in_replay)."""
    root = pathlib.Path(root)
    by_stem = {}
    for b in bots:
        stem = str(b.get("module") or "").rsplit(".", 1)[-1]
        if stem and b.get("idea"):
            by_stem.setdefault(stem, b["idea"])
    out = {}
    for fp in sorted((root / "research" / "backtests").glob("*.json")):
        d = rj(fp, {}) or {}
        modes = d.get("modes")
        h = modes.get("history") if isinstance(modes, dict) else None
        dd = ((h or {}).get("by_event") or {}).get("days") if isinstance(h, dict) else None
        if not isinstance(dd, dict) or not dd.get("n"):
            continue
        stem = fp.stem
        group = re.sub(r"_m\d+$", "", stem)
        idea = by_stem.get(stem) or by_stem.get(group)
        if not idea:
            try:
                m = re.search(r"\b([A-Z]{4,12}-\d{3})\b", (root / str(d.get("file") or "")).read_text())
                idea = m.group(1) if m else None
            except OSError:
                idea = None
        fam = family_of(idea, root)
        if not fam:
            continue
        out.setdefault(fam, []).append({
            "file": stem, "group": group, "days": dd.get("n"), "t": dd.get("t"), "net": dd.get("net"),
            "ran": d.get("ran"), "fresh": bool(((h.get("cull_rule") or {}).get("off_in_replay")))})
    return out


def load_fills(data):
    """{bot: [fill, ...]} in ledger order from data/fills/*.jsonl."""
    out = {}
    for fp in sorted(glob.glob(str(pathlib.Path(data) / "fills" / "*.jsonl"))):
        for ln in open(fp, encoding="utf-8"):
            ln = ln.strip()
            if not ln:
                continue
            try:
                f = json.loads(ln)
            except json.JSONDecodeError:
                continue
            out.setdefault(f.get("bot"), []).append(f)
    return out


def compute_arms(bots, data, root, min_settled=MIN_SETTLED):
    """{family: arm fields} for every family with at least one born bot (reads only; writes nothing)."""
    data = pathlib.Path(data)
    fills = load_fills(data)
    settled = rj(data / "meta" / "settled.json", {}) or {}
    graves = {x["id"]: x for x in (rj(data / "fund" / "graveyard.json", {}) or {}).get("bots", [])}
    rows = {}
    for bot in bots:
        fam = family_of(bot.get("idea"), root)
        a = account(bot["id"], data)
        if not fam or not a:
            continue
        sb = settle_bot(fills.get(bot["id"], []), settled)
        rows.setdefault(fam, []).append({
            "id": bot["id"], "pnl": bot_pnl(a, graves.get(bot["id"])),
            "cap": max(1.0, a.get("alloc_req") or a.get("alloc") or 10000.0), **sb})
    hist = history_evidence(root, bots)
    arms = {fam: arm_reward(rs, min_settled, hist.get(fam)) for fam, rs in rows.items()}
    for fam, hs in hist.items():                      # a family with replays and no seated bot yet
        if fam not in arms:
            arms[fam] = arm_reward([], min_settled, hs)
    return arms


# ------------------------------------------------------------------------------------------ commands
def update(data=None, root=None, bots=None, write=True, min_settled=MIN_SETTLED):
    data = pathlib.Path(data) if data else DATA
    root = pathlib.Path(root) if root else ROOT
    b = rj(root / "research" / "bandit.json")
    arms = b["arms"]
    fresh = compute_arms(roster()["bots"] if bots is None else bots, data, root, min_settled)
    for fam, new in fresh.items():
        arm = arms.setdefault(fam, {"a": 1.0, "b": 1.0, "bots": [], "pnl_per_10k": None, "ideas": 0})
        for k in ("n_eligible", "min_settled"):
            arm.pop(k, None)
        arm.update(new)
    for fam, arm in arms.items():
        arm["ideas"] = sum(1 for p in (root / "research" / "ideas").glob("*.md") if (family_of(p.stem, root) or "") == fam)
    b["updated"] = time.time()
    if write:
        (root / "research" / "bandit.json").write_text(json.dumps(b, indent=1) + "\n")
    keys = ("a", "b", "pnl_per_10k", "pnl_per_10k_settled", "ideas")
    print(json.dumps({k: {kk: v.get(kk) for kk in keys} for k, v in arms.items()}, indent=1))
    for fam in sorted(fresh):
        lv, hs = fresh[fam]["live"], fresh[fam]["history"]
        n_h = sum(1 for h in hs["replays"] if h["counted"])
        print(f"{fam}: Beta({fresh[fam]['a']:.2f}, {fresh[fam]['b']:.2f}) = 1 + live {lv['a_add']:.2f}/{lv['b_add']:.2f} "
              f"({lv['close_days']} close days, settled {lv['settled_pnl']:+.2f}, booked {lv['booked_pnl']:+.2f}) "
              f"+ history {hs['a_add']:.2f}/{hs['b_add']:.2f} ({n_h} of {len(hs['replays'])} replays count)")
        for h in hs["replays"]:
            if not h["counted"]:
                print(f"  history not counted {h['file']}: {h['why']} ({h['days']} close days, t {h['t']})")
        for bid, why in fresh[fam]["excluded"].items():
            print(f"EXCLUDED {fam}/{bid}: {why}")
    return arms


def pick(n):
    b = rj(ROOT / "research" / "bandit.json")
    rng = random.Random(int(time.time() // 3600))
    out = []
    for _ in range(n):
        if rng.random() < b.get("explore_floor", 0.2):
            arm = rng.choice(sorted(b["arms"]))
            why = "exploration (20% floor)"
        else:
            arm = max(sorted(b["arms"]), key=lambda k: rng.betavariate(b["arms"][k]["a"], b["arms"][k]["b"]))
            why = "Thompson sample"
        out.append((arm, why))
    for arm, why in out:
        print(f"{arm}: {why}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["update", "pick"])
    ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args()
    update() if a.cmd == "update" else pick(a.n)
