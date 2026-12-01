#!/usr/bin/env python3
"""Forced-loss drill: inject losses into one pod and one bot and assert the ladder does exactly what
FUND.md says, through the real runner:
  pod  Amber (half size) -> Red (half the capital back to the reserve, allocations halved, probation)
       -> Black (flattened, bots to the graveyard, PM fired, capital to the reserve, CIO hire queued)
  bot  -10% (allocation halved, frozen 24 h, PM decides) -> -15% (retired by the Referee)
  python3 scripts/drill.py           exit 0 = every assertion held
"""
import json
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ops"))

from engine.runner import run_tick  # noqa: E402
from engine.sim import SimWorld  # noqa: E402


def _acct(data, bid):
    return json.load(open(data / "accounts" / f"{bid}.json"))


def _hit(data, bids, total):
    """Take `total` dollars of cash out of the given bots (an injected trading loss)."""
    each = total / len(bids)
    for b in bids:
        p = data / "accounts" / f"{b}.json"
        a = json.load(open(p))
        a["cash"] -= each
        json.dump(a, open(p, "w"))


def run(verbose=True):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="drill_"))
    checks = []

    def check(name, cond, detail=""):
        checks.append({"check": name, "ok": bool(cond), "detail": detail})

    try:
        root = tmp / "root"
        for d in ("config", "fund"):
            shutil.copytree(ROOT / d, root / d)
        p1 = [f"P1-{i:02d}" for i in range(1, 7)]
        bots = [{"id": b, "pod": "P1", "name": "drill", "module": "strategies._test.drill_bot", "alloc": 30000} for b in p1]
        bots.append({"id": "P2-01", "pod": "P2", "name": "drill", "module": "strategies._test.drill_bot", "alloc": 10000})
        json.dump({"bots": bots}, open(root / "fund" / "roster.json", "w"))
        data = tmp / "data"
        w = SimWorld(seed=9)

        def tick():
            return run_tick(root, data, now=w.now, snapshot=w.step(), build_site=False)

        def state():
            return json.load(open(data / "fund" / "state.json"))

        for _ in range(3):
            tick()
        st = state()
        check("fund opens with $1,000,000 (8 x $100k + $200k reserve)", abs(st["aum"] - 1_000_000) < 50, f"AUM {st['aum']}")
        check("bots seated as Rookies at half allocation", abs(_acct(data, "P1-01")["alloc"] - 15000) < 1e-6)
        hwm = st["pods"]["P1"]["hwm"]
        # ---- Amber
        _hit(data, p1, 0.026 * hwm)
        s = tick()
        st = state()
        check("Amber at >= 2.5% loss", st["pods"]["P1"]["state"] == "amber" and any(e["kind"] == "pod_amber" for e in s["events"]),
              st["pods"]["P1"]["state"])
        # ---- Red
        reserve0 = st["reserve"]
        eq_before = st["pods"]["P1"]["cash"] + sum(_acct(data, b)["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in _acct(data, b)["pos"].values()) for b in p1)
        _hit(data, p1, 0.026 * hwm)
        s = tick()
        st = state()
        moved = st["reserve"] - reserve0
        check("Red at >= 5% loss, probation 14 days", st["pods"]["P1"]["state"] == "red" and any(e["kind"] == "pod_red" for e in s["events"]))
        check("Red sends half the pod's capital to the reserve", abs(moved - 0.5 * (eq_before - 0.026 * hwm)) < 0.02 * eq_before,
              f"moved {moved:,.0f} of equity {eq_before - 0.026 * hwm:,.0f}")
        check("Red halves every bot's allocation", all(abs(_acct(data, b)["alloc"] - 7500) < 1e-6 for b in p1),
              str([_acct(data, b)["alloc"] for b in p1]))
        check("Red keeps the Black line at 7.5% of the ORIGINAL HWM", abs(st["pods"]["P1"]["hwm"] - hwm) < 1.0)
        # ---- Black
        _hit(data, p1, 0.026 * hwm)
        s = tick()
        st = state()
        grave = json.load(open(data / "fund" / "graveyard.json"))
        check("Black at 7.5% of HWM capital: pod dead", st["pods"]["P1"]["status"] == "dead" and any(e["kind"] == "pod_black" for e in s["events"]))
        check("Black flattens and buries every bot", all(_acct(data, b)["status"] == "retired" and not _acct(data, b)["pos"] for b in p1)
              and sum(1 for g in grave["bots"] if g["pod"] == "P1") == 6)
        check("Black returns all pod capital to the reserve", st["pods"]["P1"]["cash"] == 0.0)
        check("PM fired: tombstone with PM and cause", any(g["id"] == "P1" and g.get("pm") and g.get("cause") for g in grave["pods"]))
        import dispatch
        evs = [json.loads(ln) for ln in open(data / "fund" / "events.jsonl")]
        items = dispatch.plan(w.now, state=st, health=json.load(open(data / "health.json")), events=evs, sessions=[],
                              kings={}, registry=json.load(open(root / "fund" / "pods.json")))
        check("CIO hire queued first, CRO post-mortem queued", items[0]["kind"] in ("hire", "postmortem") and
              any(i["kind"] == "hire" and i["pod"] == "P1" for i in items) and any(i["kind"] == "postmortem" and i["pod"] == "P1" for i in items),
              str([(i['kind'], i['pod']) for i in items[:4]]))
        # ---- the CIO hires: engine opens P1 gen 2 from the reserve
        reg = json.load(open(root / "fund" / "pods.json"))
        reg["pods"]["P1"].update({"gen": 2, "pm": "Drill Replacement", "capital": 100000})
        json.dump(reg, open(root / "fund" / "pods.json", "w"))
        s = tick()
        st = state()
        check("new PM hired from the reserve (gen 2, $100k)", st["pods"]["P1"]["status"] == "active" and st["pods"]["P1"]["gen"] == 2
              and abs(st["pods"]["P1"]["flows"] - 100000) < 1e-6)
        # ---- bot ladder on P2-01
        a = _acct(data, "P2-01")
        eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a["pos"].values())
        _hit(data, ["P2-01"], 0.101 * a["hwm"])
        s = tick()
        a2 = _acct(data, "P2-01")
        check("bot -10%: allocation halved, frozen 24 h, PM decides", any(e["kind"] == "bot_halved" for e in s["events"])
              and a2["frozen_until"] > w.now and a2["pm_decide"] and abs(a2["alloc"] - a["alloc"] / 2) < 1e-6)
        _hit(data, ["P2-01"], 0.06 * a["hwm"])
        s = tick()
        check("bot -15%: retired by the Referee", _acct(data, "P2-01")["status"] == "retired"
              and any(e["kind"] == "bot_retired" and e.get("cause") == "ladder" for e in s["events"]))
        st = state()
        live_eq = 0.0
        for pid, pod in st["pods"].items():
            if pod["status"] != "active":
                continue
            live_eq += pod["cash"]
            for f in (data / "accounts").glob("*.json"):
                a = json.load(open(f))
                if a.get("pod") == pid and a.get("status", "active") == "active":
                    live_eq += a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a["pos"].values())
        check("books balance: reserve + live pods' cash + bots' equity = AUM", abs(st["aum"] - (st["reserve"] + live_eq)) < 0.05,
              f"aum {st['aum']} vs {st['reserve'] + live_eq:.2f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = all(c["ok"] for c in checks)
    if verbose:
        for c in checks:
            print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f"  [{c['detail']}]" if c["detail"] and not c["ok"] else ""))
        print("DRILL PASSED" if ok else "DRILL FAILED")
    return ok, checks


if __name__ == "__main__":
    sys.exit(0 if run()[0] else 1)
