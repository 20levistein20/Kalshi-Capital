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
unless the file declares the King's published template it forks (`--parent` at seating).
"""
from __future__ import annotations

import ast
import difflib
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
