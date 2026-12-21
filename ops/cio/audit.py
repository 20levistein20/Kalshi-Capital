#!/usr/bin/env python3
"""CIO audit: where does each pod's P&L and worst case sit? Read-only, from the synced ledger (data/accounts).

    bash scripts/sync_data.sh && python3 ops/cio/audit.py [--json]

Per pod it prints net P&L (realised after fees + mark-to-bid of open lots), how much of the absolute P&L one
subject carries (the "one rung ranks the desk" test the W51 review used on P8 gold and P6 gold), the worst-case
cost by series, and the time to the next settlement. Fund-wide it prints the subjects held by more than one desk.
The CIO reads it, then writes ops/cio/<week>.json. Its P&L is a read of the open marks, not the ledger's equity: it
differs from scripts/status.py by a few dollars where lots are marked differently, and status.py is the truth.
Nothing here touches data/, the engine or the locked risk numbers.
"""
import glob
import json
import os
import sys
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUM_FALLBACK = 1_000_000.0


def load():
    accts = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "accounts", "*.json"))):
        try:
            accts.append(json.load(open(f)))
        except (OSError, ValueError):
            continue
    return accts


def audit(accts, now=None):
    now = now or time.time()
    pods = defaultdict(lambda: {"real": 0.0, "fees": 0.0, "unreal": 0.0, "fills": 0, "subj_pnl": defaultdict(float),
                                "wc_series": defaultdict(float), "wc_subj": defaultdict(float), "lots": 0.0,
                                "next_close": None, "bots": []})
    held = defaultdict(lambda: defaultdict(float))                 # subject -> pod -> worst case
    for a in accts:
        p = pods[a.get("pod", "?")]
        p["real"] += a.get("real", 0.0)
        p["fees"] += a.get("fees", 0.0)
        p["fills"] += a.get("n_fills", 0)
        p["bots"].append((a.get("bot"), a.get("status")))
        for key, pos in (a.get("pos") or {}).items():
            q = pos.get("q", 0.0)
            subj = pos.get("subj") or key
            mm = pos.get("mm") or {}
            ser = mm.get("series") or key.split(":")[1].split("-")[0] if ":" in key else key
            mk = pos.get("mk", pos.get("avg", 0.0))
            un = q * (mk - pos.get("avg", 0.0)) if q > 0 else 0.0
            p["unreal"] += un
            p["subj_pnl"][subj] += un + pos.get("real", 0.0)
            if q > 0:
                wc = q * pos.get("avg", 0.0)                      # cash-collateralised longs: cost is the worst case
                p["wc_series"][ser] += wc
                p["wc_subj"][subj] += wc
                p["lots"] += q
                held[subj][a.get("pod", "?")] += wc
                c = pos.get("close") or mm.get("close")
                if c and c > now and (p["next_close"] is None or c < p["next_close"]):
                    p["next_close"] = c
    return pods, held


def render(pods, held, now=None):
    now = now or time.time()
    out = []
    for pid in sorted(pods):
        p = pods[pid]
        net = p["real"] + p["unreal"]
        gross = sum(abs(v) for v in p["subj_pnl"].values()) or 1.0
        top = max(p["subj_pnl"].items(), key=lambda kv: abs(kv[1]), default=("-", 0.0))
        out.append(f"{pid}: net {net:+.2f} (realised {p['real']:+.2f} after {p['fees']:.2f} fees, open mark "
                   f"{p['unreal']:+.2f}), {p['fills']} fills, {p['lots']:.0f} open lots")
        if p["subj_pnl"]:
            out.append(f"    top subject {top[0]} carries {abs(top[1]) / gross:.0%} of gross P&L ({top[1]:+.2f})")
        if p["wc_series"]:
            out.append("    worst case by series: " + ", ".join(f"{k} ${v:.0f}" for k, v in sorted(p["wc_series"].items())))
        if p["next_close"]:
            out.append(f"    next settlement in {(p['next_close'] - now) / 3600:.1f} h")
    multi = {s: d for s, d in held.items() if len(d) > 1}
    out.append("subjects on more than one desk: " + (", ".join(
        f"{s} " + "+".join(f"{k} ${v:.0f}" for k, v in sorted(d.items())) for s, d in sorted(multi.items())) or "none"))
    return "\n".join(out)


if __name__ == "__main__":
    P, H = audit(load())
    if "--json" in sys.argv:
        print(json.dumps({k: {kk: (dict(vv) if isinstance(vv, defaultdict) else vv) for kk, vv in v.items()} for k, v in P.items()},
                         indent=1, default=str))
    else:
        print(render(P, H))
