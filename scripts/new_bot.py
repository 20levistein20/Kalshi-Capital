#!/usr/bin/env python3
"""Seat a bot ATOMICALLY: roster entry + worker card + allocation + committee decision, validated in
one step. If any part fails validation, every file is restored and nothing is seated.

  quant:      python3 scripts/new_bot.py strategies/p3_ranges/x.py --pod P3 --name "..." --idea CRYPTOVOL-002 \
                  --decision "seat: <why, in one line>" [--alloc 10000] [--parent P3-04]
  forecaster: python3 scripts/new_bot.py --forecaster --pod P7 --name "..." --beat "US federal policy deadlines" \
                  --method "base rates + official calendars" --idea EVENTS-002 --decision "seat: ..."

Quant bots need a SHIP report from scripts/admit.py for the file's current hash (research/gate/).
Refuses: pods at 10 bots, dead pods, blacklisted (graveyard) strategy hashes without --parent,
allocations outside $2,500-$30,000.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time

from _common import DATA, ROOT, account, active_ids, registry, rj, roster

from fund import risk as R


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--pod", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--alloc", type=float, default=R.BOT_START_ALLOC)
    ap.add_argument("--idea", default=None)
    ap.add_argument("--decision", required=True, help="the PM's committee decision, one line")
    ap.add_argument("--parent", default=None, help="bot id of the King's template this forks, or the bot it mutates")
    ap.add_argument("--forecaster", action="store_true")
    ap.add_argument("--beat", default=None)
    ap.add_argument("--method", default=None)
    ap.add_argument("--params", default=None, help="JSON object of PARAMS overrides kept in the roster (the file's hash is unchanged)")
    ap.add_argument("--data", default=str(DATA))
    a = ap.parse_args()
    reg = registry()["pods"]
    if a.pod not in reg:
        sys.exit(f"unknown pod {a.pod}")
    state = rj(f"{a.data}/fund/state.json")
    if state and state["pods"].get(a.pod, {}).get("status") == "dead" and reg[a.pod].get("gen", 1) <= state["pods"][a.pod]["gen"]:
        sys.exit(f"{a.pod} is dead; the CIO must hire a new PM first")
    if not (R.BOT_ALLOC_MIN <= a.alloc <= R.BOT_ALLOC_MAX):
        sys.exit(f"allocation must be within ${R.BOT_ALLOC_MIN:,.0f}-${R.BOT_ALLOC_MAX:,.0f}")
    ros = roster()
    live = [b for b in ros["bots"] if b["pod"] == a.pod and b["id"] in set(active_ids(a.data))]
    if len(live) >= R.MAX_BOTS_PER_POD:
        sys.exit(f"{a.pod} already has {len(live)} bots (cap {R.MAX_BOTS_PER_POD}); retire one first")
    n = max([int(b["id"].split("-")[1]) for b in ros["bots"] if b["pod"] == a.pod and not b.get("v1")] + [0]) + 1
    bid = f"{a.pod}-{n:02d}"
    entry = {"id": bid, "pod": a.pod, "name": a.name[:40], "alloc": a.alloc, "seated": int(time.time()),
             "idea": a.idea, "decision": a.decision[:300]}
    gate = None
    if a.forecaster:
        if not a.beat:
            sys.exit("a forecaster needs --beat")
        entry.update({"species": "forecaster", "module": "engine.forecast_trader", "beat": a.beat, "method": a.method,
                      "cadence": "fast"})
    else:
        if not a.path:
            sys.exit("give the strategy file")
        p = (ROOT / a.path).resolve()
        h = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
        gate = rj(ROOT / "research" / "gate" / f"{p.stem}.json")
        if not gate or gate.get("verdict") != "SHIP" or gate.get("hash") != h:
            sys.exit("no SHIP report for this exact file: run python3 scripts/admit.py " + a.path)
        if gate.get("pod") != a.pod:
            sys.exit(f"the file declares POD {gate.get('pod')}, not {a.pod}")
        grave = rj(f"{a.data}/fund/graveyard.json", {"bots": []})
        if h in {g.get("hash") for g in grave.get("bots", [])} and not a.parent:
            sys.exit("this exact strategy is in the graveyard; change it (and declare --parent) before reseating")
        entry.update({"species": "quant", "module": gate["module"], "hash": h, "cadence": gate.get("clock", "slow")})
    if a.parent:
        if a.parent not in {b["id"] for b in ros["bots"]}:      # lineage walks bot ids (tests/test_admit_lineage.py)
            sys.exit(f"--parent must be a roster bot id (e.g. P3-01), not {a.parent!r}: a strategy file that was never seated "
                     "has no bot id, so name it in --decision instead")
        entry["parent"] = a.parent
    if a.params:
        try:
            entry["params"] = json.loads(a.params)
            assert isinstance(entry["params"], dict)
        except (ValueError, AssertionError):
            sys.exit("--params must be a JSON object")
    # ---- write everything, then validate; restore on failure
    paths = {"roster": ROOT / "fund" / "roster.json", "card": ROOT / "pods" / a.pod / "bots" / f"{bid}.md",
             "alloc": ROOT / "pods" / a.pod / "allocations.json", "dec": ROOT / "pods" / a.pod / "decisions.jsonl",
             "fc": ROOT / "forecasts" / f"{bid}.json"}
    backup = {k: (p.read_bytes() if p.exists() else None) for k, p in paths.items()}
    try:
        ros["bots"].append(entry)
        paths["roster"].write_text(json.dumps(ros, indent=1) + "\n")
        paths["card"].parent.mkdir(parents=True, exist_ok=True)
        lines = [f"# {bid} — {a.name}", "", f"- Pod: {a.pod} ({reg[a.pod].get('label')}), PM {reg[a.pod].get('pm')}",
                 f"- Species: {entry['species']}", f"- Seated: {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} as a Rookie "
                 f"(7 days at half allocation, then ${a.alloc:,.0f})", f"- Idea: {a.idea or '-'}", f"- Parent: {a.parent or '-'}",
                 f"- Committee decision: {a.decision}"]
        if a.forecaster:
            lines += [f"- Beat: {a.beat}", f"- Method: {a.method or '-'}", "- Forecast file: forecasts/" + bid + ".json",
                      "- Persona: an Opus forecaster. Every forecast expires within 6 h; cite sources; skip near-resolution and consensus markets."]
        else:
            lines += [f"- Module: `{entry['module']}` (hash {entry['hash']})", f"- Clock: {entry['cadence']} (churn test)",
                      f"- Gate: SHIP {time.strftime('%Y-%m-%d', time.gmtime(gate['checked']))}"]
        paths["card"].write_text("\n".join(lines) + "\n")
        alloc = rj(paths["alloc"], {}) or {}
        alloc[bid] = a.alloc
        paths["alloc"].write_text(json.dumps(alloc, indent=1, sort_keys=True) + "\n")
        with open(paths["dec"], "a") as f:
            f.write(json.dumps({"ts": int(time.time()), "bot": bid, "idea": a.idea, "decision": a.decision,
                                "file": a.path, "parent": a.parent}) + "\n")
        if a.forecaster and not paths["fc"].exists():
            paths["fc"].parent.mkdir(parents=True, exist_ok=True)
            paths["fc"].write_text(json.dumps({"asof": 0, "forecasts": []}) + "\n")
        v = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate.py"), "--strict", "--quiet"],
                           capture_output=True, text=True, cwd=ROOT)
        if v.returncode != 0:
            raise RuntimeError("validation failed:\n" + (v.stdout + v.stderr)[-2000:])
    except Exception as e:
        for k, p in paths.items():
            if backup[k] is None:
                if p.exists():
                    p.unlink()
            else:
                p.write_bytes(backup[k])
        sys.exit(f"NOT seated, nothing changed: {e}")
    if a.idea:
        ip = ROOT / "research" / "ideas" / f"{a.idea}.md"
        if ip.exists():
            s = ip.read_text()
            s = s.replace("\nstatus: open", "\nstatus: seated").replace("\nstatus: claimed", "\nstatus: seated").replace("\nstatus: gated", "\nstatus: seated")
            ip.write_text(s)
    print(f"seated {bid} ({entry['species']}) in {a.pod}: commit and push now; the engine funds it on its next tick")


if __name__ == "__main__":
    main()
