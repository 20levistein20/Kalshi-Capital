#!/usr/bin/env python3
"""Validate the main tree: roster, cards, allocations, gate reports, forecasts, pods, ideas, roles.

  python3 scripts/validate.py [--strict] [--quiet]

--strict turns warnings into errors (CI and new_bot.py use it). Exit 0 = valid.
"""
import argparse
import hashlib
import json
import re
import sys

from _common import ROOT, rj

from fund import compliance as C
from fund import risk as R

ROLE_FILES = ["PM.md", "QUANT.md", "TRADER.md", "CIO.md", "CRO.md", "RESEARCH.md", "ENGINEERING.md"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    errs, warns = [], []
    cfg = rj(ROOT / "config" / "fund.json")
    if not cfg:
        errs.append("config/fund.json missing or invalid")
    reg = (rj(ROOT / "fund" / "pods.json") or {}).get("pods", {})
    if len(reg) != R.N_PODS:
        errs.append(f"fund/pods.json must list {R.N_PODS} pods (has {len(reg)})")
    for pid, p in reg.items():
        for k in ("gen", "label", "pm", "mandate"):
            if not p.get(k):
                errs.append(f"pod {pid}: missing {k}")
        if not (ROOT / "pods" / pid / "CHARTER.md").exists():
            warns.append(f"pod {pid}: pods/{pid}/CHARTER.md missing")
    ros = rj(ROOT / "fund" / "roster.json")
    if ros is None:
        errs.append("fund/roster.json missing or invalid")
        ros = {"bots": []}
    ros = dict(ros, bots=[b for b in ros.get("bots", []) if not b.get("v1")])     # archived v1 entries
    ids = [b.get("id") for b in ros["bots"]]
    if len(ids) != len(set(ids)):
        errs.append("duplicate bot ids in the roster")
    for pid in reg:                                      # desk traders' controls (engine/runner.apply_overrides)
        ovp = ROOT / "pods" / str(pid) / "overrides.json"
        if ovp.exists():
            ov = rj(ovp)
            if not isinstance(ov, dict):
                errs.append(f"pods/{pid}/overrides.json is not a JSON object")
                continue
            for bid, o in ov.items():
                if not str(bid).startswith(pid + "-") or bid not in ids:
                    errs.append(f"pods/{pid}/overrides.json: {bid} is not a {pid} bot in the roster")
                elif not isinstance(o, dict) or not set(o) <= {"params", "pause", "flatten", "why"}:
                    errs.append(f"pods/{pid}/overrides.json: {bid} may only set params, pause, flatten, why")
                elif "params" in o and not isinstance(o["params"], dict):
                    errs.append(f"pods/{pid}/overrides.json: {bid}.params must be an object")
    per_pod = {}
    for b in ros["bots"]:
        bid, pid = b.get("id"), b.get("pod")
        if not bid or not re.fullmatch(r"P[1-8]-\d{2,3}", bid):
            errs.append(f"bad bot id {bid}")
            continue
        if pid not in reg or not bid.startswith(pid + "-"):
            errs.append(f"{bid}: pod {pid} unknown or does not match the id")
        if b.get("retired"):
            continue
        per_pod[pid] = per_pod.get(pid, 0) + 1
        card = ROOT / "pods" / str(pid) / "bots" / f"{bid}.md"
        if not card.exists():
            errs.append(f"{bid}: worker card {card.relative_to(ROOT)} missing")
        al = rj(ROOT / "pods" / str(pid) / "allocations.json", {}) or {}
        if bid not in al:
            errs.append(f"{bid}: no allocation in pods/{pid}/allocations.json")
        elif not (R.BOT_ALLOC_MIN <= float(al[bid]) <= R.BOT_ALLOC_MAX):
            errs.append(f"{bid}: allocation {al[bid]} outside ${R.BOT_ALLOC_MIN:,.0f}-${R.BOT_ALLOC_MAX:,.0f}")
        if not b.get("decision"):
            errs.append(f"{bid}: no committee decision recorded")
        if b.get("species") == "forecaster":
            if b.get("module") != "engine.forecast_trader":
                errs.append(f"{bid}: forecasters run engine.forecast_trader")
            if rj(ROOT / "forecasts" / f"{bid}.json") is None:
                errs.append(f"{bid}: forecasts/{bid}.json missing")
            if not b.get("beat"):
                errs.append(f"{bid}: forecaster without a beat")
            continue
        mod = b.get("module") or ""
        path = ROOT / (mod.replace(".", "/") + ".py")
        if not path.exists():
            errs.append(f"{bid}: module {mod} not found")
            continue
        src = path.read_text(encoding="utf-8")
        pol = C.policy(src, (cfg or {}).get("admission", {}).get("max_file_lines", 500))
        if pol:
            errs.append(f"{bid}: sandbox policy: {pol[0]}")
        h = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        gate = rj(ROOT / "research" / "gate" / f"{path.stem}.json")
        if not gate or gate.get("verdict") != "SHIP":
            errs.append(f"{bid}: no SHIP gate report for {path.relative_to(ROOT)}")
        elif gate.get("hash") != h or b.get("hash") not in (None, h):
            warns.append(f"{bid}: {path.relative_to(ROOT)} changed since its SHIP verdict (re-run admit.py; the engine keeps running the seated version's logic only if unchanged)")
    for pid, n in per_pod.items():
        if n > R.MAX_BOTS_PER_POD:
            errs.append(f"{pid}: {n} active bots (cap {R.MAX_BOTS_PER_POD})")
    for f in ROLE_FILES:
        if not (ROOT / "roles" / f).exists():
            warns.append(f"roles/{f} missing")
    for p in sorted((ROOT / "research" / "ideas").glob("*.md")):
        head = p.read_text(encoding="utf-8").split("---")
        if len(head) < 3:
            warns.append(f"{p.name}: no front matter")
            continue
        fm = head[1]
        for k in ("id:", "family:", "mandate:", "status:"):
            if k not in fm:
                warns.append(f"{p.name}: front matter lacks {k[:-1]}")
        txt = p.read_text(encoding="utf-8")
        if "http" not in txt and not any(k in txt for k in ("research/notes/", "research/backtests/", "data/")):
            warns.append(f"{p.name}: no source (a URL, or the repo evidence it rests on: research/notes/, research/backtests/, data/)")
    for p in sorted((ROOT / "forecasts").glob("*.json")):
        fc = rj(p)
        if fc is None or not isinstance(fc.get("forecasts", []), list):
            errs.append(f"forecasts/{p.name}: invalid")
    import holdout as _holdout                            # the hold-out vault: looks, registrations, bypasses
    he, hw = _holdout.repo_checks(ROOT, cfg)
    errs += he
    warns += hw
    import forward as _forward                            # the forward board: registrations against the register
    fe, fw = _forward.repo_checks(ROOT, cfg)
    errs += fe
    warns += fw
    bad = [e for e in errs]
    if a.strict:
        bad += warns
    if not a.quiet or bad:
        for e in errs:
            print("ERROR:", e)
        for w in warns:
            print(("ERROR: " if a.strict else "warning: ") + w)
        if not bad:
            print(f"valid: {len(ros['bots'])} roster entries, {sum(per_pod.values())} active bots, {len(reg)} pods")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
