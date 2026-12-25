#!/usr/bin/env python3
"""Admission gate. Nothing is seated without a SHIP verdict from this script (exit 0 = SHIP).

  python3 scripts/admit.py strategies/p3_ranges/my_bot.py [--data data] [--parent BOT] [--json] [--quick]

Checks
  1 policy     AST sandbox (fund/compliance.py): imports, no I/O, no clock but ctx.now, no dunders,
               no hard-coded dated tickers
  2 shape      exactly one Strategy subclass; NAME, POD (matches its folder), THESIS with who is on the
               other side and a 'Wrong if ...' sentence, JSON PARAMS, CADENCE, EVOLVE-BLOCK markers
  3 smoke      three synthetic worlds (seeds 11/12/13): zero exceptions, deterministic, <= 400 ms/tick
  4 replay     the fund's own recorded Kalshi episodes (data/episodes) + the 4 PredictionMarketBench
               episodes (episodes/pmb), through the real broker and maker queue: zero exceptions
  5 churn      fast-vs-slow test: a CADENCE='fast' bot must not just churn (more fees per hour without
               better P&L than the same bot on the slow clock); the verdict sets its clock
  6 duplicates normalised-AST similarity > 0.9 against any other strategy, unless declared with --parent:
               a bot id (P6-01, resolved through fund/roster.json), a strategy file or a module. A parent on
               the candidate's desk exempts itself and its roster lineage (ancestors, siblings, descendants);
               another desk's file only if it is a published King's template. See fund/compliance.py
  7 phantom    Phantom-Edge checks: settlement on Kalshi's result, strike_type read not inferred, fees on
               every fill, no data stamped after the decision, maker fills only on printed trades,
               no 'edge' that exists only in sub-2c levels
The report is written to research/gate/<file stem>.json with the file's hash; new_bot.py requires it.
"""
import argparse
import hashlib
import importlib
import json
import pathlib
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fund import compliance as C  # noqa: E402

PODS = tuple(C.POD_DIRS)


def file_hash(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()[:16]


def load(path):
    rel = path.resolve().relative_to(ROOT)
    modname = ".".join(rel.with_suffix("").parts)
    if modname in sys.modules:
        del sys.modules[modname]
    mod = importlib.import_module(modname)
    from engine.sdk import Strategy
    found = [v for v in vars(mod).values()
             if isinstance(v, type) and issubclass(v, Strategy) and v is not Strategy and v.__module__ == mod.__name__]
    return modname, found


def shape(path, found, src):
    errs = []
    if len(found) != 1:
        return [f"must define exactly one Strategy subclass (found {len(found)})"]
    c = found[0]
    if not c.NAME or len(c.NAME) > 40:
        errs.append("NAME must be 1-40 characters")
    if c.POD not in PODS:
        errs.append(f"POD must be one of {PODS}")
    elif path.resolve().parent.name != C.POD_DIRS[c.POD]:
        errs.append(f"a {c.POD} strategy lives in strategies/{C.POD_DIRS[c.POD]}/")
    th = c.THESIS or ""
    if len(th) < 80:
        errs.append("THESIS must be at least 80 characters: the mechanism and who is on the other side")
    if "wrong if" not in th.lower():
        errs.append("THESIS must contain a 'Wrong if ...' sentence (the pre-declared kill condition)")
    if c.CADENCE not in ("slow", "fast"):
        errs.append("CADENCE must be 'slow' or 'fast'")
    if not isinstance(c.PARAMS, dict):
        errs.append("PARAMS must be a dict")
    else:
        try:
            json.dumps(c.PARAMS)
        except (TypeError, ValueError):
            errs.append("PARAMS must be JSON-serialisable")
    bands = getattr(c, "BANDS", None)
    if bands is not None:
        if not isinstance(bands, dict) or any(k not in (c.PARAMS or {}) for k in bands):
            errs.append("BANDS must be a dict whose keys are PARAMS keys")
        else:
            for k, v in bands.items():
                if not (isinstance(v, (list, tuple)) and len(v) == 2 and v[0] <= c.PARAMS[k] <= v[1]):
                    errs.append(f"BANDS[{k!r}] must be [lo, hi] containing the default {c.PARAMS[k]!r}")
    errs += C.evolve_blocks(src)
    return errs


def _sandbox(modname, pod, cadence="slow"):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="admit_"))
    (tmp / "root" / "config").mkdir(parents=True)
    (tmp / "root" / "fund").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
    json.dump({"bots": [{"id": "TEST-1", "pod": pod, "name": "candidate", "module": modname, "cadence": cadence,
                         "alloc": 10000}]}, open(tmp / "root" / "fund" / "roster.json", "w"))
    return tmp


def _result(tmp):
    from engine.store import read_json, read_lines
    acct = read_json(tmp / "data" / "accounts" / "TEST-1.json", {}) or {}
    fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
    fills = [f for f in fills if f.get("bot") == "TEST-1"]
    trades = [f for f in fills if f["side"] in ("buy", "sell")]
    sub2 = sum(1 for f in trades if not f.get("perp") and (f["px"] < 0.02 or f["px"] > 0.98))
    eq = None
    if acct:
        eq = acct.get("cash", 0.0) + sum(p["q"] * p.get("mk", p["avg"]) for p in acct.get("pos", {}).values())
        eq += sum(p["q"] * ((p.get("mk") or p["avg"]) - p["avg"]) for p in (acct.get("perp") or {}).values())
    return {"fills": len(trades), "maker_fills": sum(1 for f in trades if f.get("maker")), "settles": sum(1 for f in fills if f["side"] == "settle"),
            "fees": round(sum(f.get("fee", 0.0) for f in trades), 2), "final_equity": None if eq is None else round(eq, 2),
            "pnl": None if eq is None else round(eq - acct.get("flows", acct.get("start", 0.0)), 2),
            "rejects": acct.get("rej", 0), "last_reject": acct.get("last_reject"), "ms_per_tick": acct.get("ms"),
            "status": acct.get("status"), "sub2c_share": round(sub2 / len(trades), 3) if trades else 0.0,
            "edge_at_fill": round(sum(f.get("edge", 0.0) * f["qty"] for f in trades if f["side"] == "buy") /
                                  max(1.0, sum(f["qty"] for f in trades if f["side"] == "buy")), 4)}


def smoke(modname, pod, ticks, seed, step_s=1800, cadence="slow"):
    from engine.runner import run_tick
    from engine.sim import SimWorld
    tmp = _sandbox(modname, pod, cadence)
    try:
        w = SimWorld(seed=seed, step_s=step_s)
        errors = []
        t0 = time.time()
        for _ in range(ticks):
            snap = w.step()
            s = run_tick(tmp / "root", tmp / "data", now=w.now, snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"])
            if len(errors) > 5:
                break
        out = _result(tmp)
        out.update({"errors": errors[:5], "seconds": round(time.time() - t0, 1), "ticks": ticks})
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def episode_dirs(data):
    dirs = sorted(p.parent for p in (ROOT / "episodes" / "pmb").glob("*/steps.jsonl.gz"))
    if data:
        dirs += sorted(p.parent for p in (pathlib.Path(data) / "episodes").glob("*/steps.jsonl.gz"))[-3:]
    return dirs


def replay(modname, pod, ep_dir, every=10):
    from engine.replay import episode_snapshots
    from engine.runner import run_tick
    meta, snaps = episode_snapshots(ep_dir, every=every)
    if not snaps:
        return None
    tmp = _sandbox(modname, pod)
    try:
        errors = []
        for snap in snaps:
            s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"])
        out = _result(tmp)
        out.update({"episode": meta.get("name") or ep_dir.name, "steps": len(snaps), "errors": errors[:5]})
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def churn(modname, pod, hours=48):
    """Same bot, same world, fast (120 s) vs slow (1800 s) clock. Fast is cleared only if it does
    not merely pay more fees per hour without more P&L."""
    fast = smoke(modname, pod, int(hours * 3600 / 120), 21, step_s=120, cadence="fast")
    slow = smoke(modname, pod, int(hours * 3600 / 1800), 21, step_s=1800, cadence="slow")
    fp, sp = fast.get("pnl") or 0.0, slow.get("pnl") or 0.0
    churny = fast["fees"] > 1.5 * slow["fees"] + 5.0 and fp <= sp
    return {"fast": {k: fast[k] for k in ("pnl", "fees", "fills", "errors")},
            "slow": {k: slow[k] for k in ("pnl", "fees", "fills", "errors")},
            "clock": "slow" if churny or fast["errors"] else "fast", "churn": churny}


def admit(path, data=None, parent=None, quick=False):
    path = pathlib.Path(path)
    out = {"file": str(path), "verdict": "REWORK", "problems": [], "warnings": [], "notes": [], "checked": time.time()}
    if not path.exists():
        out["problems"].append("file not found")
        return out
    resolved = None
    if parent:
        try:
            resolved = C.resolve_parent(parent, ROOT)
        except ValueError as e:
            out["problems"].append(str(e))
            return out
        out["parent"] = resolved
        out["notes"].append(f"--parent {resolved['given']} resolved to {resolved['module']} "
                            f"({'bot ' + resolved['bot'] if resolved['bot'] else 'file, not seated'}, desk {resolved['pod']})")
    src = path.read_text(encoding="utf-8")
    out["hash"] = file_hash(path)
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    out["problems"] += C.policy(src, cfg["admission"]["max_file_lines"])
    if out["problems"]:
        return out
    try:
        modname, found = load(path)
    except Exception as e:
        out["problems"].append(f"import failed: {type(e).__name__}: {e}")
        return out
    out["problems"] += shape(path, found, src)
    if out["problems"]:
        return out
    cls = found[0]
    out.update({"module": modname, "name": cls.NAME, "pod": cls.POD, "cadence_declared": cls.CADENCE})
    dups = C.check_duplicates(path, ROOT, cfg["admission"]["similarity_reject"], resolved,
                              C.king_templates(data or ROOT / "data"))
    out["notes"] += [f"lineage exemption: {r} is {s} similar but exempt ({why})" for r, s, why in dups["exempted"]]
    if dups["message"]:
        out["problems"].append(dups["message"])
    probs, warns = C.phantom_scan(src)
    out["problems"] += probs
    out["warnings"] += warns
    ticks = 60 if quick else cfg["admission"]["smoke_ticks"]
    runs = [smoke(modname, cls.POD, ticks, s) for s in (11, 12, 13)]
    out["smoke"] = runs
    for r in runs:
        if r["errors"]:
            out["problems"].append("exceptions in the synthetic world: " + " | ".join(r["errors"][:3]))
            break
    again = smoke(modname, cls.POD, 40, 13)
    first = smoke(modname, cls.POD, 40, 13)
    if again["final_equity"] != first["final_equity"]:
        out["problems"].append("not deterministic: two identical runs ended with different equity")
    ms = max((r["ms_per_tick"] or 0) for r in runs)
    if ms > cfg["admission"]["max_ms_per_tick"]:
        out["problems"].append(f"too slow: {ms} ms per tick (limit {cfg['admission']['max_ms_per_tick']})")
    if all(r["fills"] == 0 for r in runs):
        out["warnings"].append("never traded in three synthetic worlds; confirm the entry conditions occur live")
    if any(r["rejects"] > max(30, 3 * r["fills"]) for r in runs):
        out["warnings"].append(f"many rejected orders (last: {runs[0]['last_reject']}); size inside ctx.limits")
    trades = sum(r["fills"] for r in runs)
    sub2 = sum(r["sub2c_share"] * r["fills"] for r in runs)
    if trades >= 10 and sub2 / trades > 0.5:
        out["problems"].append("phantom-edge: more than half its fills are in sub-2c / supra-98c levels that do not persist")
    reps = []
    for d in episode_dirs(data):
        r = replay(modname, cls.POD, d, every=30 if quick else 10)
        if r is None:
            continue
        reps.append(r)
        if r["errors"]:
            out["problems"].append(f"exceptions replaying {r['episode']}: " + " | ".join(r["errors"][:2]))
    out["replay"] = reps
    if not reps:
        out["warnings"].append("no recorded episodes found to replay (episodes/pmb missing?)")
    out["clock"] = "slow"
    if cls.CADENCE == "fast":
        ch = churn(modname, cls.POD, hours=12 if quick else 48)
        out["churn"] = ch
        out["clock"] = ch["clock"]
        if ch["churn"]:
            out["warnings"].append("churn test: the fast clock only adds fees; the bot will run on the slow clock")
    out["phantom"] = {"settlement_on_result": "engine (broker.settle uses Kalshi result)",
                      "strike_type_read": "checked (source scan)", "fees_every_fill": "engine (broker charges per fill)",
                      "no_future_data": "engine (snapshots and replay reveal nothing after the decision time)",
                      "maker_fill_on_print": "engine (maker queue fills only on printed trades)",
                      "sub2c_edge": "checked (fill-price share)"}
    if not out["problems"]:
        out["verdict"] = "SHIP"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--data", default=None)
    ap.add_argument("--parent", default=None, help="what this forks or mutates: a bot id (P6-01), a strategy file or a "
                    "module. Same desk: its roster lineage may be near-identical; another desk: King's template only")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quick", action="store_true", help="shorter runs (development only; seating needs a full run)")
    a = ap.parse_args()
    data = a.data or (str(ROOT / "data") if (ROOT / "data" / "episodes").exists() else None)
    res = admit(a.path, data, a.parent, a.quick)
    if not a.quick and "hash" in res:
        gate = ROOT / "research" / "gate"
        gate.mkdir(parents=True, exist_ok=True)
        (gate / f"{pathlib.Path(a.path).stem}.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    if a.json:
        print(json.dumps(res, indent=1, default=str))
    else:
        print(f"{res['verdict']}: {res['file']}  (clock: {res.get('clock', '-')})")
        for p in res["problems"]:
            print("  problem:", p)
        for n in res.get("notes", []):
            print("  note:", n)
        for w in res["warnings"]:
            print("  warning:", w)
        for r in res.get("smoke", []):
            print(f"  smoke: fills {r['fills']} (maker {r['maker_fills']}), settles {r['settles']}, pnl {r['pnl']}, "
                  f"fees {r['fees']}, edge@fill {r['edge_at_fill']}, {r['ms_per_tick']} ms/tick")
        for r in res.get("replay", []):
            print(f"  replay {r['episode']}: {r['steps']} steps, fills {r['fills']} (maker {r['maker_fills']}), pnl {r['pnl']}")
    sys.exit(0 if res["verdict"] == "SHIP" else 1)


if __name__ == "__main__":
    main()
