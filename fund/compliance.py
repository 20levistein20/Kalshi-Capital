"""Compliance (§6.4): the strategy sandbox policy, duplicate detection and protected paths.

Sandbox (AST policy, enforced at the gate and again by validate.py on every commit):
  * imports only from math, statistics, collections, itertools, functools, bisect, heapq, re,
    datetime, typing, dataclasses and the SDK (engine.sdk)
  * no file, network, OS or subprocess access; no eval/exec/compile/__import__/getattr...; no dunder
    or private attribute access (so no reaching into the engine through ctx._anything)
  * no clock other than ctx.now (datetime.now/utcnow/today are rejected)
  * no hard-coded outcomes: string literals that name a dated Kalshi market or event are rejected
  * CPU time per call is limited by the runner
Duplicates: normalised-AST similarity above 0.9 against any live or graveyard strategy is rejected,
unless the file declares what it forks with `--parent` (a bot id, a strategy file or a module):
  * a parent on the SAME desk exempts itself and the parent's whole roster lineage on that desk
    (fund/roster.json `parent` links: ancestors, siblings, descendants; read from the roster, never from the
    candidate), plus drafts named `<lineage stem>[_m<N>].py` that are not themselves near-copies of a file
    outside the lineage;
  * a parent on ANOTHER desk exempts only itself, and only if it is a published King's template;
  * nothing else is exempt, so a near-copy of any other file is still rejected whatever --parent says.
"""
from __future__ import annotations

import ast
import difflib
import json
import re
from pathlib import Path

ALLOWED_IMPORTS = {"math", "statistics", "re", "collections", "itertools", "functools", "bisect", "heapq",
                   "datetime", "typing", "dataclasses", "engine.sdk"}
FORBIDDEN_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "input",
                   "breakpoint", "getattr", "setattr", "delattr", "exit", "quit", "print", "memoryview",
                   "__builtins__", "type"}
CLOCK_ATTRS = {"now", "utcnow", "today"}
DATED_TICKER = re.compile(r"KX[A-Z0-9]+-\d{2}[A-Z]{3}\d{2}")
POD_DIRS = {"P1": "p1_crude", "P2": "p2_spreads", "P3": "p3_natgas", "P4": "p4_fuel", "P5": "p5_path",
            "P6": "p6_metals", "P7": "p7_industrial", "P8": "p8_flow"}
PROTECTED = ("engine/", "fund/", "scripts/admit.py", "scripts/validate.py", "ops/dispatch.py", ".github/")


def _base_name(node):
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def policy(src, max_lines=500):
    errs = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    if len(src.splitlines()) > max_lines:
        errs.append(f"file longer than {max_lines} lines")
    for node in tree.body:
        ok = isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.FunctionDef, ast.Assign, ast.AnnAssign))
        ok = ok or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
        if not ok:
            errs.append(f"line {node.lineno}: only imports, constants, functions and classes at module level")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in ALLOWED_IMPORTS:
                    errs.append(f"line {node.lineno}: import {a.name} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "") not in ALLOWED_IMPORTS:
                errs.append(f"line {node.lineno}: from {node.module} import ... is not allowed")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            errs.append(f"line {node.lineno}: use of {node.id} is not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_") and node.attr != "__init__":
                errs.append(f"line {node.lineno}: private or dunder attribute .{node.attr} is not allowed")
            elif node.attr in CLOCK_ATTRS and _base_name(node) in ("datetime", "date", "time"):
                errs.append(f"line {node.lineno}: no clock other than ctx.now ({_base_name(node)}.{node.attr})")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            errs.append(f"line {node.lineno}: global/nonlocal state is not allowed (use ctx.memory)")
        elif isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
            errs.append(f"line {node.lineno}: while True is not allowed")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and DATED_TICKER.search(node.value):
            errs.append(f"line {node.lineno}: hard-coded dated market or event ticker ({DATED_TICKER.search(node.value).group(0)}): "
                        "select markets from ctx, never by name")
    return errs


def evolve_blocks(src):
    s, e = src.count("# EVOLVE-BLOCK-START"), src.count("# EVOLVE-BLOCK-END")
    if s < 1 or s != e:
        return ["mark the mutable logic and parameters with # EVOLVE-BLOCK-START / # EVOLVE-BLOCK-END (balanced)"]
    if src.index("# EVOLVE-BLOCK-START") > src.index("# EVOLVE-BLOCK-END"):
        return ["EVOLVE-BLOCK-END comes before EVOLVE-BLOCK-START"]
    return []


def phantom_scan(src):
    """Source-level Phantom-Edge checks. Returns (problems, warnings)."""
    probs, warns = [], []
    uses_title_numbers = bool(re.search(r"\.title\b", src)) and bool(re.search(r"re\.(findall|search|match)\(", src))
    if uses_title_numbers and "strike" not in src:
        probs.append("phantom-edge: parses numbers from titles without reading m.strike (strike_type must be read, not inferred)")
    if not re.search(r"(ctx\.fee|cost_per|fee\(|perp_fee|perp_cost_bps)", src):
        warns.append("phantom-edge: edge is never computed net of fees (use ctx.cost_per / ctx.fee / ctx.perp_cost_bps)")
    if re.search(r"settled", src) and re.search(r"ctx\.settled\[[^\]]*\]\s*(==|!=)", src):
        warns.append("ctx.settled holds only markets that have already settled; never use it to pick open trades")
    return probs, warns


def _norm(src):
    """Structure tokens: node types plus attribute names and constants (identifiers dropped), so a
    renamed copy still matches."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []
    for n in ast.walk(tree):
        out.append(type(n).__name__)
        if isinstance(n, ast.Attribute):
            out.append("." + n.attr)
        elif isinstance(n, ast.Constant) and not isinstance(n.value, str):
            out.append(repr(n.value))
    return out


def similarity(a_src, b_src):
    a, b = _norm(a_src), _norm(b_src)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def duplicates(path, root, threshold=0.9, allow=()):
    """[(other file, ratio)] above threshold among every other strategy file in the repo."""
    path = Path(path).resolve()
    src = path.read_text(encoding="utf-8")
    out = []
    for p in sorted((Path(root) / "strategies").rglob("*.py")):
        if p.resolve() == path or p.name == "__init__.py" or "_test" in p.parts:
            continue
        rel = str(p.relative_to(root))
        if rel in allow or rel.replace("/", ".")[:-3] in allow:
            continue
        r = similarity(src, p.read_text(encoding="utf-8"))
        if r > threshold:
            out.append((rel, round(r, 3)))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Declared lineage (--parent): which near-duplicates a declared mutant may sit next to.
#
# The exemption is read from fund/roster.json (`parent` links written when each bot was seated and gated), never
# from the candidate file. A candidate can only name where it starts; it cannot add a file to the exempt set:
#   same desk   the parent itself + every roster bot on that desk in the parent's family (ancestors, siblings,
#               descendants: all bots whose `parent` chain ends at the same root, a chain stops at a cross-desk
#               link) + drafts of that family found by name (`<stem>[_m<N>].py`) that are not themselves
#               near-copies of a file outside the family (a draft is only trusted if it is no laundering step)
#   other desk  only the parent itself, and only when it is a published King's template
# Everything else stays subject to the 0.9 rule, so naming an unrelated parent launders nothing.
# ---------------------------------------------------------------------------------------------------------------
POD_OF_DIR = {v: k for k, v in POD_DIRS.items()}
_BOT_ID = re.compile(r"^[Pp]\d+-\d+$")
_MUTANT_SUFFIX = re.compile(r"_m\d+$")


def load_roster(root):
    try:
        return list(json.loads((Path(root) / "fund" / "roster.json").read_text(encoding="utf-8")).get("bots", []))
    except (OSError, ValueError, AttributeError):
        return []


def _module_rel(module):
    return module.replace(".", "/") + ".py" if isinstance(module, str) and module.startswith("strategies.") else None


def _rel_desk(rel):
    parts = (rel or "").split("/")
    return POD_OF_DIR.get(parts[1]) if len(parts) >= 3 and parts[0] == "strategies" else None


def _bot_desk(bot):
    return _rel_desk(_module_rel(bot.get("module"))) or bot.get("pod")


def king_templates(data_dir):
    """Module names of the King's published templates (data/fund/kings.json); empty if unreadable."""
    if not data_dir:
        return set()
    try:
        k = json.loads((Path(data_dir) / "fund" / "kings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {t.get("module") for t in (k.get("templates") or []) if isinstance(t, dict) and t.get("module")}


def resolve_parent(parent, root, roster=None):
    """--parent -> {given, kind: bot|file, bot, module, rel, pod}. Accepts a bot id (P6-01), a strategy file path
    (cwd- or repo-relative) or a dotted module. Raises ValueError with a message for the user if it is none of them."""
    root = Path(root).resolve()
    roster = load_roster(root) if roster is None else roster
    by_id = {b.get("id"): b for b in roster}
    s = str(parent).strip()
    bot = by_id.get(s) or by_id.get(s.upper())
    if bot is None and _BOT_ID.match(s):
        pod = s.upper().split("-")[0]
        known = ", ".join(sorted(i for i in by_id if str(i).startswith(pod + "-"))) or "none"
        raise ValueError(f"--parent {s}: no such bot in fund/roster.json (bots on {pod}: {known})")
    if bot is not None:
        rel = _module_rel(bot.get("module"))
        if not rel or not (root / rel).is_file():
            raise ValueError(f"--parent {bot['id']} runs no strategy file (species {bot.get('species')}, module "
                             f"{bot.get('module')}); name a bot that does, or the strategy file itself")
        return {"given": s, "kind": "bot", "bot": bot["id"], "module": bot["module"], "rel": rel,
                "pod": _rel_desk(rel) or bot.get("pod")}
    found = None
    for c in (root / s, Path(s)):          # repo-relative first, then as typed (absolute, or relative to cwd)
        try:
            if c.is_file():
                found = c.resolve()
                break
        except OSError:
            pass
    if found is None and re.fullmatch(r"[A-Za-z_][\w.]*", s) and not s.endswith(".py"):
        c = root / (s.replace(".", "/") + ".py")
        if c.is_file():
            found = c.resolve()
    if found is None:
        raise ValueError(f"--parent {s!r} is not a bot id in fund/roster.json, a strategy file or a strategy module")
    try:
        rel = found.relative_to(root).as_posix()
    except ValueError:
        raise ValueError(f"--parent {s!r} is outside the repository") from None
    if not rel.startswith("strategies/") or found.name == "__init__.py":
        raise ValueError(f"--parent {s!r} is not a strategy file (strategies/<desk>/<name>.py)")
    module = rel[:-3].replace("/", ".")
    owner = next((b for b in roster if b.get("module") == module), None)
    return {"given": s, "kind": "file", "bot": owner["id"] if owner else None, "module": module, "rel": rel,
            "pod": _rel_desk(rel)}


def _chain(bot, by_id, by_module):
    """[bot, its parent, grandparent, ...] following roster `parent` links on the same desk; stops at a missing
    link, a cross-desk link or a cycle."""
    out, seen = [bot], {bot.get("id")}
    while True:
        link = bot.get("parent")
        up = None
        if link:
            link = str(link)
            up = by_id.get(link) or by_module.get(link) or by_module.get(link[:-3].replace("/", ".") if link.endswith(".py") else link)
        if up is None or up.get("id") in seen or _bot_desk(up) != _bot_desk(bot):
            return out
        out.append(up)
        seen.add(up.get("id"))
        bot = up


def declared_lineage(root, parent, desk, roster=None, templates=()):
    """The files a candidate on `desk` may resemble because it declares `parent` (a resolve_parent dict).
    -> {"allow": {rel: why}, "drafts": {rel: why}, "notes": [str], "root_bot": id|None}"""
    root = Path(root)
    roster = load_roster(root) if roster is None else roster
    out = {"allow": {}, "drafts": {}, "notes": [], "root_bot": None}
    if desk is None:
        out["notes"].append("the candidate is not in a desk folder (strategies/<desk>/), so no lineage exemption applies")
        return out
    if parent["pod"] != desk:
        if parent["module"] in set(templates):
            out["allow"][parent["rel"]] = "the King's published template (only that file, not its lineage)"
        else:
            out["notes"].append(f"the parent is on desk {parent['pod']}, the candidate on {desk}, and it is not a published "
                                f"King's template: cross-desk code is never exempt, so no exemption applies")
        return out
    out["allow"][parent["rel"]] = "the declared --parent"
    by_id = {b.get("id"): b for b in roster}
    by_module = {b.get("module"): b for b in roster if b.get("module")}
    bot = by_id.get(parent["bot"]) if parent.get("bot") else None
    if bot is None:
        out["notes"].append("the parent file is not seated in fund/roster.json, so there is no lineage to read: only that "
                            "file is exempt (seat bots with new_bot.py --parent so their lineage is on record)")
        return out
    chain = _chain(bot, by_id, by_module)
    root_bot = chain[-1]
    out["root_bot"] = root_bot["id"]
    up = {b["id"]: i for i, b in enumerate(chain)}
    for b in roster:
        rel = _module_rel(b.get("module"))
        if not rel or _bot_desk(b) != desk or rel in out["allow"]:
            continue
        ch = _chain(b, by_id, by_module)
        if b["id"] not in up and ch[-1]["id"] != root_bot["id"]:
            continue
        if b["id"] in up:
            why = f"ancestor of {bot['id']}, {up[b['id']]} generation(s) up ({b['id']})"
        elif any(c["id"] == bot["id"] for c in ch):
            why = f"descendant of {bot['id']} ({b['id']})"
        elif (b.get("parent") and b.get("parent") == bot.get("parent")):
            why = f"sibling of {bot['id']} ({b['id']})"
        else:
            why = f"same lineage as {bot['id']}, root {root_bot['id']} ({b['id']})"
        out["allow"][rel] = why
    stems = {_MUTANT_SUFFIX.sub("", Path(r).stem) for r in out["allow"]}
    for p in sorted((root / "strategies" / POD_DIRS[desk]).glob("*.py")):
        rel = p.relative_to(root).as_posix()
        if p.name == "__init__.py" or rel in out["allow"]:
            continue
        if p.stem in stems or _MUTANT_SUFFIX.sub("", p.stem) in stems:
            out["drafts"][rel] = f"not in the roster lineage of {bot['id']} but named like it (a draft?)"
    return out


def check_duplicates(path, root, threshold=0.9, parent=None, templates=(), roster=None):
    """Duplicate check with the declared-lineage exemption.
    `parent` is the --parent string or an already resolved dict (resolve_parent; ValueError if unresolvable).
    -> {"hits": [(rel, ratio)], "exempted": [(rel, ratio, why)], "notes": [str], "parent": dict|None,
        "message": str|None}  where message is the REWORK text when hits is not empty."""
    root = Path(root).resolve()
    path = Path(path).resolve()
    roster = load_roster(root) if roster is None else roster
    resolved = None
    if parent:
        resolved = parent if isinstance(parent, dict) else resolve_parent(parent, root, roster)
    desk = POD_OF_DIR.get(path.parent.name)
    lin = declared_lineage(root, resolved, desk, roster, templates) if resolved else \
        {"allow": {}, "drafts": {}, "notes": [], "root_bot": None}
    info = {"hits": [], "exempted": [], "notes": list(lin["notes"]), "parent": resolved, "message": None}
    raw = duplicates(path, root, threshold, set(lin["allow"]))
    src = path.read_text(encoding="utf-8")
    outside = None
    for rel, ratio in raw:
        if rel not in lin["drafts"]:
            info["hits"].append((rel, ratio))
            continue
        if outside is None:
            skip = {path} | {(root / r).resolve() for r in list(lin["allow"]) + list(lin["drafts"])}
            outside = [(p.relative_to(root).as_posix(), p) for p in sorted((root / "strategies").rglob("*.py"))
                       if p.name != "__init__.py" and "_test" not in p.parts and p.resolve() not in skip]
        dsrc = (root / rel).read_text(encoding="utf-8")
        tainted = None
        for o, op in outside:
            s = similarity(dsrc, op.read_text(encoding="utf-8"))
            if s > threshold:
                tainted = (o, round(s, 3))
                break
        if tainted:
            info["hits"].append((rel, ratio))
            info["notes"].append(f"{rel} looks like a draft of the lineage by name but is itself {tainted[1]} similar to "
                                 f"{tainted[0]}, outside the lineage, so it is not exempt")
        else:
            info["exempted"].append((rel, ratio, lin["drafts"][rel]))
    for rel, why in lin["allow"].items():
        if (root / rel).resolve() == path:
            continue
        r = similarity(src, (root / rel).read_text(encoding="utf-8")) if (root / rel).is_file() else 0.0
        if r > threshold:
            info["exempted"].append((rel, round(r, 3), why))
    if info["hits"]:
        info["message"] = _duplicate_message(info, lin, parent)
    return info


def _duplicate_message(info, lin, parent):
    hits = info["hits"]
    head = "near-duplicate of " + "; ".join(f"{r} (similarity {s})" for r, s in hits[:3])
    if len(hits) > 3:
        head += f"; and {len(hits) - 3} more"
    res = info["parent"]
    if not res:
        return (head + ". No --parent was given, so no lineage exemption was considered. A declared mutant of a seated bot "
                "on your own desk passes with --parent <bot id or strategy file> (e.g. --parent P6-01: that bot's whole "
                "roster lineage on the desk is then exempt); another desk's code can only be forked from the King's "
                "published template.")
    who = f"bot {res['bot']}" if res["kind"] == "bot" else (f"file of bot {res['bot']}" if res["bot"] else "unseated file")
    msg = f"{head}. --parent {res['given']} resolved to {res['module']} ({who}, desk {res['pod']})."
    exempt = list(lin["allow"]) + [r for r, _, _ in info["exempted"] if r not in lin["allow"]]
    if exempt:
        shown = ", ".join(Path(r).name for r in exempt[:8]) + (f" and {len(exempt) - 8} more" if len(exempt) > 8 else "")
        msg += (f" Lineage exemption considered for {len(exempt)} file(s) ({shown}); "
                f"{'the matched file is' if len(hits) == 1 else 'the matched files are'} not among them, "
                "so it is not a declared fork of that lineage.")
    for n in info["notes"]:
        msg += f" Note: {n}."
    return msg
