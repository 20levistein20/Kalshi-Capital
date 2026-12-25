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
  * A bot needs MIN_SETTLED (5) settled trades before its reward moves its arm's a/b off the prior 1.0.
    `pnl_per_10k` (all P&L, as before) is still stored for information next to `pnl_per_10k_settled`
    (the figure that drives a/b); `excluded` says per bot why it did not count ("unproven").
"""
import argparse
import glob
import json
import pathlib
import random
import time

from _common import DATA, ROOT, account, rj, roster

MIN_SETTLED = 5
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
            if c["q"] <= EPS:
                c["status"] = "settle" if side == "settle" else ("code" if c["code_q"] > 0 else "sell")
                c["q"] = 0.0
                cycles.append(open_.pop(tok))
    cycles.extend(open_.values())
    return cycles, n_perp


def settle_bot(fills, settled):
    """Per-bot settled-trade view. `settled` is data/meta/settled.json: market id -> [payout of YES, ts].

    Counts a cycle when it was held to settlement, or closed early (own exit or code exit) in a market that has
    since settled; code exits are re-marked at the settled side. Open cycles and early closes in unsettled markets
    are not counted. Returns {n_settled, n_remarked, n_unsettled_closed, n_open, n_perp_fills, settled_pnl,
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
            rec.update(counted=True, pnl_settled=round(pnl, 2))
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


def arm_reward(rows, min_settled=MIN_SETTLED):
    """rows: [{id, pnl, cap, settled_pnl, n_settled, ...}] of one family. Returns the arm fields."""
    n_all = len(rows)
    per_all = sum(r["pnl"] / r["cap"] * 10000.0 for r in rows) / n_all if n_all else None
    ok = [r for r in rows if r["n_settled"] >= min_settled]
    excluded, detail = {}, {}
    for r in rows:
        detail[r["id"]] = {"pnl": round(r["pnl"], 2), "pnl_per_10k": round(r["pnl"] / r["cap"] * 10000.0, 2),
                           "n_settled": r["n_settled"], "settled_pnl": round(r["settled_pnl"], 2),
                           "unsettled_pnl": round(r["pnl"] - r["settled_pnl_actual"], 2),
                           "remark_adj": round(r["settled_pnl"] - r["settled_pnl_actual"], 2),
                           "n_remarked": r.get("n_remarked", 0), "n_perp_fills": r.get("n_perp_fills", 0)}
        if r["n_settled"] < min_settled:
            excluded[r["id"]] = (f"unproven: {r['n_settled']} settled trades < {min_settled} "
                                 f"(P&L {r['pnl']:+.2f} is unsettled/perp/open or too few settled to count)")
    out = {"bots": [r["id"] for r in rows], "pnl_per_10k": None if per_all is None else round(per_all, 2),
           "n_eligible": len(ok), "excluded": excluded, "detail": detail, "min_settled": min_settled}
    if ok:
        per = sum(r["settled_pnl"] / r["cap"] * 10000.0 for r in ok) / len(ok)
        r_ = min(1.0, max(0.0, 0.5 + per / 400.0))
        out.update(pnl_per_10k_settled=round(per, 2), a=1.0 + r_ * len(ok), b=1.0 + (1 - r_) * len(ok))
    else:
        out.update(pnl_per_10k_settled=None, a=1.0, b=1.0)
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
    return {fam: arm_reward(rs, min_settled) for fam, rs in rows.items()}


# ------------------------------------------------------------------------------------------ commands
def update(data=None, root=None, bots=None, write=True, min_settled=MIN_SETTLED):
    data = pathlib.Path(data) if data else DATA
    root = pathlib.Path(root) if root else ROOT
    b = rj(root / "research" / "bandit.json")
    arms = b["arms"]
    fresh = compute_arms(roster()["bots"] if bots is None else bots, data, root, min_settled)
    for fam, new in fresh.items():
        arm = arms.setdefault(fam, {"a": 1.0, "b": 1.0, "bots": [], "pnl_per_10k": None, "ideas": 0})
        arm.pop("n_eligible", None)
        arm.update(new)
    for fam, arm in arms.items():
        arm["ideas"] = sum(1 for p in (root / "research" / "ideas").glob("*.md") if (family_of(p.stem, root) or "") == fam)
    b["updated"] = time.time()
    if write:
        (root / "research" / "bandit.json").write_text(json.dumps(b, indent=1) + "\n")
    keys = ("a", "b", "pnl_per_10k", "pnl_per_10k_settled", "ideas")
    print(json.dumps({k: {kk: v.get(kk) for kk in keys} for k, v in arms.items()}, indent=1))
    for fam in sorted(fresh):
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
