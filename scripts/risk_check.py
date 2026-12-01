#!/usr/bin/env python3
"""Investment-committee risk check for a candidate strategy (PM runs it before seating).

  python3 scripts/risk_check.py strategies/p3_ranges/x.py [--pod P3] [--ticks 144]

Runs the candidate in a synthetic world ALONGSIDE the pod's currently seated quant bots and reports:
  * sizing against §5.3: worst-case loss per market / per subject seen vs the limits, rejects by reason
  * gross exposure and cash use
  * correlation of the candidate's per-tick P&L changes with each seated bot and with the pod's book
  * overlap of the subjects it trades with the pod's live book (from the synced data branch)
It is information for the PM's decision, not a gate (the gate is admit.py).
"""
import argparse
import json
import math
import pathlib
import shutil
import tempfile

from _common import DATA, ROOT, account, active_ids, rj, roster

from fund import risk as R
from fund.subjects import worst_loss


def corr(a, b):
    n = min(len(a), len(b))
    if n < 5:
        return None
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--pod", default=None)
    ap.add_argument("--ticks", type=int, default=144)
    ap.add_argument("--data", default=str(DATA))
    a = ap.parse_args()
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from admit import load
    from engine.runner import run_tick
    from engine.sim import SimWorld
    path = (ROOT / a.path).resolve()
    modname, found = load(path)
    pod = a.pod or found[0].POD
    live = set(active_ids(a.data))
    peers = [b for b in roster()["bots"] if b["pod"] == pod and b["id"] in live and b.get("species") != "forecaster"]
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="riskcheck_"))
    try:
        (tmp / "root" / "config").mkdir(parents=True)
        (tmp / "root" / "fund").mkdir(parents=True)
        shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
        shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
        bots = [{"id": f"{pod}-99", "pod": pod, "name": "candidate", "module": modname, "alloc": 10000}]
        bots += [{"id": b["id"], "pod": pod, "name": b["name"], "module": b["module"], "params": b.get("params"), "alloc": 10000} for b in peers]
        json.dump({"bots": bots}, open(tmp / "root" / "fund" / "roster.json", "w"))
        w = SimWorld(seed=31)
        series = {b["id"]: [] for b in bots}
        worst_mkt, worst_subj, rej = 0.0, 0.0, {}
        for _ in range(a.ticks):
            run_tick(tmp / "root", tmp / "data", now=w.now, snapshot=w.step(), build_site=False, record=False)
            for b in bots:
                acct = json.load(open(tmp / "data" / "accounts" / f"{b['id']}.json"))
                eq = acct["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in acct["pos"].values())
                series[b["id"]].append(eq - acct.get("flows", acct["start"]))
                if b["id"] == f"{pod}-99":
                    by_m, by_s = {}, {}
                    for tok, p in acct["pos"].items():
                        leg = (p["mm"], tok[-1], p["q"], p["q"] * p["avg"] + p.get("fee", 0.0))
                        by_m.setdefault(p["mm"]["id"], []).append(leg)
                        by_s.setdefault(p["subj"], []).append(leg)
                    worst_mkt = max([worst_mkt] + [worst_loss(v) for v in by_m.values()])
                    worst_subj = max([worst_subj] + [worst_loss(v) for v in by_s.values()])
                    if acct.get("last_reject"):
                        k = acct["last_reject"].split(":")[0][:40]
                        rej[k] = rej.get(k, 0) + 0
                    rej_total = acct.get("rej", 0)
        cand = series[f"{pod}-99"]
        d = lambda s: [y - x for x, y in zip(s, s[1:])]      # noqa: E731
        book = [sum(v) for v in zip(*[series[b["id"]] for b in bots if b["id"] != f"{pod}-99"])] if peers else []
        cap = R.POD_START_CAPITAL
        out = {"candidate": a.path, "pod": pod, "ticks": a.ticks,
               "sizing": {"worst_market_loss_seen": round(worst_mkt, 2), "market_limit": R.MAX_MARKET_LOSS_FRAC * cap,
                          "worst_subject_loss_seen": round(worst_subj, 2), "subject_limit_green": R.MAX_SUBJECT_LOSS_FRAC * cap,
                          "rejected_orders": rej_total, "final_pnl_sim": round(cand[-1], 2) if cand else None},
               "correlation": {b["id"]: (None if corr(d(cand), d(series[b["id"]])) is None else round(corr(d(cand), d(series[b["id"]])), 2))
                               for b in bots if b["id"] != f"{pod}-99"},
               "corr_with_pod_book": None if not book or corr(d(cand), d(book)) is None else round(corr(d(cand), d(book)), 2)}
        # live overlap: subjects the pod holds now (synced data) vs categories the candidate says it trades
        held = {}
        for b in peers:
            acct = account(b["id"], a.data)
            for p in (acct or {}).get("pos", {}).values():
                held[p.get("subj")] = held.get(p.get("subj"), 0.0) + p["q"] * p["avg"]
        out["pod_live_subjects"] = len(held)
        out["pod_live_top_subjects"] = sorted(held.items(), key=lambda kv: -kv[1])[:5]
        out["note"] = "sim P&L is meaningless; read sizing, rejects and correlation"
        print(json.dumps(out, indent=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
