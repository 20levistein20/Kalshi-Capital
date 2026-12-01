"""The ladders (§5.1, §5.2). Pure functions over a small state dict; the runner applies the actions.

Loss is measured in dollars from the high-water mark, net of fees, as a fraction of the capital at
the HWM. Capital sent back to the reserve (or to the pod) is not a loss: it is tracked in `wd`
(withdrawn since the HWM), and the ladder looks at adjusted equity = equity + wd. So after a Red cut
the Black line stays at 7.5% of the capital at the ORIGINAL HWM.

State dict fields: hwm, wd, state, reds [ts], probation_until.
"""
from __future__ import annotations

from . import risk as R

DAY = 86400.0


def loss_frac(st, equity):
    adj = equity + st.get("wd", 0.0)
    hwm = max(st.get("hwm", adj), 1e-9)
    return max(0.0, (hwm - adj) / hwm)


def update_hwm(st, equity):
    adj = equity + st.get("wd", 0.0)
    if adj > st.get("hwm", 0.0):
        st["hwm"] = adj


def reset(st, equity, pending_out=0.0):
    """New capital base: after an allocator change, a PM allocation change, or probation ending.
    pending_out = capital still owed out (it will leave equity without being a loss)."""
    st["hwm"] = equity - pending_out
    st["wd"] = -pending_out


def room(st, equity):
    """Dollars left before the next line: Red line while Green/Amber, Black line while Red."""
    line = R.POD_RED if st.get("state", "green") in ("green", "amber") else R.POD_BLACK
    hwm = st.get("hwm", equity)
    lost = hwm - (equity + st.get("wd", 0.0))
    return line * hwm - lost


def pod_step(st, equity, now):
    """Advance one pod's ladder. Returns a list of actions:
    'amber', 'green', 'red', 'black', 'probation_end'. Mutates st (state, reds, probation_until)."""
    acts = []
    update_hwm(st, equity)
    f = loss_frac(st, equity)
    s = st.get("state", "green")
    if s == "dead":
        return acts
    if f >= R.POD_BLACK:
        st["state"] = "dead"
        st["cause"] = f"loss {f:.2%} of HWM capital reached the Black line ({R.POD_BLACK:.1%})"
        return ["black"]
    if s == "red":
        if now >= st.get("probation_until", 0):
            reset(st, equity, st.get("owed", 0.0))
            st["state"] = "green"
            acts.append("probation_end")
        return acts
    if f >= R.POD_RED:
        recent = [t for t in st.get("reds", []) if now - t <= R.SECOND_RED_WINDOW_DAYS * DAY]
        st.setdefault("reds", []).append(now)
        if recent:
            st["state"] = "dead"
            st["cause"] = f"second Red within {R.SECOND_RED_WINDOW_DAYS} days"
            return ["black"]
        st["state"] = "red"
        st["probation_until"] = now + R.PROBATION_DAYS * DAY
        return ["red"]
    if f >= R.POD_AMBER:
        if s != "amber":
            st["state"] = "amber"
            acts.append("amber")
        return acts
    if s == "amber":
        st["state"] = "green"
        acts.append("green")
    return acts


def size_mult(st):
    return R.AMBER_SIZE_MULT if st.get("state") == "amber" else 1.0


def bot_step(acct, equity, now):
    """Advance one bot's ladder. Returns 'halve', 'retire' or None."""
    update_hwm(acct, equity)
    f = loss_frac(acct, equity)
    if f >= R.BOT_RETIRE:
        return "retire"
    if f >= R.BOT_HALVE and acct.get("ladder") != "halved":
        acct["ladder"] = "halved"
        acct["frozen_until"] = now + R.BOT_FREEZE_HOURS * 3600.0
        acct["pm_decide"] = True
        return "halve"
    return None
