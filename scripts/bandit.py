#!/usr/bin/env python3
"""Research direction bandit (RD-Agent style). Run daily by the Head of Research.

  python3 scripts/bandit.py update        recompute arm rewards from the ledger
  python3 scripts/bandit.py pick [--n 3]  Thompson-sample the next directions (20% exploration floor)

Reward of an arm = realised net P&L per $10,000 of bots born from ideas in that family, mapped to
[0, 1] with 0.5 = break-even (+-2% per $10k saturates). Beta(a, b) is refit from (bots, reward).
"""
import argparse
import json
import random
import time

from _common import DATA, ROOT, account, rj, roster


def family_of(idea):
    if not idea:
        return None
    p = ROOT / "research" / "ideas" / f"{idea}.md"
    if p.exists():
        for ln in p.read_text().split("---")[1].splitlines():
            if ln.startswith("family:"):
                return ln.split(":", 1)[1].split("#")[0].strip().lower()
    return idea.split("-")[0].lower()


def update():
    b = rj(ROOT / "research" / "bandit.json")
    arms = b["arms"]
    agg = {}
    for bot in roster()["bots"]:
        fam = family_of(bot.get("idea"))
        a = account(bot["id"])
        if not fam or not a:
            continue
        eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a["pos"].values())
        pnl = eq - a.get("flows", a["start"])
        g = next((x for x in (rj(DATA / "fund" / "graveyard.json", {}) or {}).get("bots", []) if x["id"] == bot["id"]), None)
        if g:
            pnl = g.get("pnl", pnl)
        cap = max(1.0, a.get("alloc_req") or a.get("alloc") or 10000.0)
        agg.setdefault(fam, []).append((bot["id"], pnl / cap * 10000.0))
    for fam, xs in agg.items():
        arm = arms.setdefault(fam, {"a": 1.0, "b": 1.0, "bots": [], "pnl_per_10k": None, "ideas": 0})
        per = sum(v for _, v in xs) / len(xs)
        r = min(1.0, max(0.0, 0.5 + per / 400.0))
        n = len(xs)
        arm.update({"bots": [i for i, _ in xs], "pnl_per_10k": round(per, 2), "a": 1.0 + r * n, "b": 1.0 + (1 - r) * n})
    for fam, arm in arms.items():
        arm["ideas"] = sum(1 for p in (ROOT / "research" / "ideas").glob("*.md") if (family_of(p.stem) or "") == fam)
    b["updated"] = time.time()
    (ROOT / "research" / "bandit.json").write_text(json.dumps(b, indent=1) + "\n")
    print(json.dumps({k: {kk: v[kk] for kk in ("a", "b", "pnl_per_10k", "ideas")} for k, v in arms.items()}, indent=1))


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
