"""Pods, the reserve and every capital movement between them and their bots.

Money only ever moves through these functions, so the books always balance:
    fund AUM = reserve + sum over live pods of (pod cash + sum of its bots' equity)
Each pod and bot keeps `flows` (net capital received), so P&L since inception = equity - flows.
"""
from __future__ import annotations

from engine.model import new_account

from . import ladder as L
from . import risk as R


def new_pod(pid, reg, capital, now, gen=1):
    return {"id": pid, "gen": gen, "pm": reg.get("pm"), "label": reg.get("label", pid), "mandate": reg.get("mandate", ""),
            "born": now, "status": "active", "cash": float(capital), "flows": float(capital),
            "hwm": float(capital), "wd": 0.0, "owed": 0.0, "state": "green", "reds": [], "probation_until": 0.0,
            "comp_hwm": 0.0, "bonus": 0.0, "bottom_streak": 0, "ranks": [], "events": []}


def init_state(registry, now):
    st = {"reserve": R.RESERVE_START, "born": now, "pods": {}, "week": None, "weeks_done": []}
    for pid, reg in sorted(registry.get("pods", {}).items()):
        st["pods"][pid] = new_pod(pid, reg, R.POD_START_CAPITAL, now)
    return st


def live_pods(st):
    return {pid: p for pid, p in st["pods"].items() if p.get("status") == "active"}


def pod_equity(pod, accounts):
    return pod["cash"] + sum(a["_eq"] for a in accounts.values() if a.get("pod") == pod["id"])


def aum(st, accounts):
    return st["reserve"] + sum(pod_equity(p, accounts) for p in live_pods(st).values())


def log(pod, now, kind, detail):
    pod.setdefault("events", []).append({"ts": now, "kind": kind, "detail": detail[:200]})
    del pod["events"][:-60]


# ------------------------------------------------------------------------- bots
def seat(pod, acct_id, alloc, now, species="quant"):
    """Fund a new bot from pod cash (as much as there is, up to alloc). Returns the account."""
    amt = max(0.0, min(float(alloc), pod["cash"]))
    pod["cash"] -= amt
    a = new_account(acct_id, pod["id"], amt, now)
    a["species"] = species
    return a


def move_bot_capital(pod, acct, delta, equity):
    """Change a bot's allocation by delta dollars (pod cash <-> bot cash). Decreases that the bot
    cannot pay from free cash become `owed` and are collected as cash frees up.
    Resets the bot's HWM to its equity after the change (same rule as pods)."""
    if delta > 0:
        delta = min(delta, pod["cash"])
        pod["cash"] -= delta
        acct["cash"] += delta
        acct["flows"] = acct.get("flows", 0.0) + delta
        acct["alloc"] = acct.get("alloc", 0.0) + delta
        L.reset(acct, equity + delta)
        acct["ladder"] = "green"
        return delta
    want = -delta
    acct["alloc"] = max(0.0, acct.get("alloc", 0.0) - want)
    acct["owed"] = acct.get("owed", 0.0) + want
    L.reset(acct, equity, acct["owed"])
    acct["ladder"] = "green"
    return delta


def collect_bot(pod, acct, free_cash):
    """Move what a bot owes its pod, as far as its free cash allows. Returns dollars moved."""
    x = max(0.0, min(acct.get("owed", 0.0), free_cash))
    if x <= 0:
        return 0.0
    acct["cash"] -= x
    acct["owed"] -= x
    acct["wd"] = acct.get("wd", 0.0) + x
    acct["flows"] = acct.get("flows", 0.0) - x
    pod["cash"] += x
    if acct["owed"] < 1e-6:
        acct["owed"] = 0.0
    return x


def collect_pod(st, pod):
    """Move what a pod owes the reserve, as far as its cash allows."""
    x = max(0.0, min(pod.get("owed", 0.0), pod["cash"]))
    if x <= 0:
        return 0.0
    pod["cash"] -= x
    pod["owed"] -= x
    pod["wd"] = pod.get("wd", 0.0) + x
    pod["flows"] -= x
    st["reserve"] += x
    if pod["owed"] < 1e-6:
        pod["owed"] = 0.0
    return x


def retire_bot(pod, acct):
    """After liquidation: all bot cash back to the pod."""
    x = acct["cash"]
    acct["cash"] = 0.0
    acct["flows"] = acct.get("flows", 0.0) - x
    acct["owed"] = 0.0
    pod["cash"] += x
    return x


# ------------------------------------------------------------------------- pods
def red_cut(pod, accounts, equity):
    """Half of the pod's remaining capital goes back to the reserve: pod cash halves and every bot's
    allocation halves (the bot owes half its equity to the pod, the pod owes the total to the reserve)."""
    cut = R.RED_CAPITAL_CUT * equity
    pod["owed"] = pod.get("owed", 0.0) + cut
    for a in accounts.values():
        if a.get("pod") != pod["id"]:
            continue
        share = R.RED_CAPITAL_CUT * a["_eq"]
        a["alloc"] = a.get("alloc", 0.0) * R.RED_CAPITAL_CUT
        a["owed"] = a.get("owed", 0.0) + share     # collect_bot books it in wd as it moves: not a loss
    return cut


def capital_change(st, pod, delta, equity, why):
    """Allocator / CIO / hire: move capital between reserve and pod, then reset the pod's HWM and
    capital base to its equity after the change."""
    if delta > 0:
        delta = min(delta, max(0.0, st["reserve"] - R.RESERVE_FLOOR))
        st["reserve"] -= delta
        pod["cash"] += delta
        pod["flows"] += delta
        L.reset(pod, equity + delta, pod.get("owed", 0.0))
    elif delta < 0:
        pod["owed"] = pod.get("owed", 0.0) + (-delta)
        L.reset(pod, equity, pod["owed"])
    pod["state"] = "green" if pod.get("state") in ("green", "amber") else pod["state"]
    return delta


def kill_pod(st, pod, now, cause):
    """Black: everything already liquidated by the runner; return all pod cash to the reserve."""
    st["reserve"] += pod["cash"]
    pod["flows"] -= pod["cash"]
    pod["cash"] = 0.0
    pod["owed"] = 0.0
    pod["status"] = "dead"
    pod["state"] = "dead"
    pod["died"] = now
    pod["cause"] = cause
