"""Gate duplicate check: the declared --parent lineage (P4/P6/P8 engineering requests).

Every fixture is built in a tmp repo from synthetic strategy sources; no real strategy is touched. A "strategy" is
a function body with 90 numeric constants (kind 'a', 'b' or 'c' = three unrelated statement shapes); mutating k
constants moves the normalised-AST similarity by 0.1-0.15% each, so the generations below sit above or below the 0.9
line by construction (test_fixture_geometry pins the numbers the other tests rely on)."""
import json
import subprocess
import sys

import pytest

from fund import compliance as C
from kc_helpers import ROOT

THR = 0.9
CONSTS = 90


def render(kind, consts):
    lines = ["from engine.sdk import Strategy", "", "", f"class S{kind.upper()}(Strategy):", "    def on_tick(self, ctx):"]
    for i in range(0, CONSTS, 3):
        a, b, c = consts[i:i + 3]
        if kind == "a":
            lines.append(f"        v{i} = ctx.mid * {a} + ctx.fee({b}) - ({c} if ctx.now else {a})")
        elif kind == "b":
            lines.append(f"        for w{i} in ctx.markets:\n            if w{i}.ya > {a}:\n                self.hold({b}, [q * {c} for q in w{i}.bids])")
        else:
            lines.append(f"        while ctx.k < {a}:\n            ctx.k += {b}\n            ctx.z[{c}] = {a} - {b}")
    return "\n".join(lines) + "\n"


def base(seed=0):
    return [(seed * 7 + i * 3) % 97 + 1 for i in range(CONSTS)]


def mutate(consts, idx):
    out = list(consts)
    for i in idx:
        out[i] += 500
    return out


def bot(bid, module, parent=None, species="quant"):
    b = {"id": bid, "pod": bid.split("-")[0], "name": bid, "species": species, "module": module, "alloc": 10000.0}
    if parent:
        b["parent"] = parent
    return b


def repo(tmp_path, files, bots):
    root = tmp_path / "repo"
    (root / "fund").mkdir(parents=True)
    json.dump({"bots": bots}, open(root / "fund" / "roster.json", "w"))
    dirs = {root / "strategies"}
    for rel, src in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src)
        dirs.add(p.parent)
    for d in dirs:
        (d / "__init__.py").write_text("")
    return root


def add_roster(root, *bots):
    r = json.load(open(root / "fund" / "roster.json"))
    r["bots"] += list(bots)
    json.dump(r, open(root / "fund" / "roster.json", "w"))


def write(root, rel, src):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if not (p.parent / "__init__.py").exists():
        (p.parent / "__init__.py").write_text("")
    p.write_text(src)


def check(root, cand, parent=None, templates=()):
    return C.check_duplicates(root / cand, root, THR, parent, templates)


def hits(info):
    return [h[0] for h in info["hits"]]


def sim(root, a, b):
    return C.similarity((root / a).read_text(), (root / b).read_text())


P4 = "strategies/p4_fuel/"
P6 = "strategies/p6_metals/"
P8 = "strategies/p8_flow/"


def p4_repo(tmp_path):
    """P4: gas family g0 (P4-01) -> m1 (P4-03); candidate m2 of m1 is 1 change from m1 and 4 from its grandparent g0
    (every step above 0.9). The diesel family d0 (P4-02) -> m1 (P4-04) is a different strategy on the same desk."""
    g0 = base()
    g1 = mutate(g0, [3, 9, 30])
    d0 = base(5)
    files = {P4 + "p4_gas.py": render("a", g0), P4 + "p4_gas_m1.py": render("a", g1),
             P4 + "p4_gas_m2.py": render("a", mutate(g1, [50])),
             P4 + "p4_diesel.py": render("b", d0), P4 + "p4_diesel_m1.py": render("b", mutate(d0, [1]))}
    bots = [bot("P4-01", "strategies.p4_fuel.p4_gas"), bot("P4-02", "strategies.p4_fuel.p4_diesel"),
            bot("P4-03", "strategies.p4_fuel.p4_gas_m1", "P4-01"), bot("P4-04", "strategies.p4_fuel.p4_diesel_m1", "P4-02")]
    return repo(tmp_path, files, bots)


def p8_repo(tmp_path, extra=None):
    """P8 maker family: gen-1 (P8-01) -> m1 (P8-04); drafts m2, m3 beside them (never seated); candidate m4 of m1.
    p8_fade (P8-02) is an unrelated strategy of the same desk."""
    k0 = base(4)
    k1 = mutate(k0, [2, 14, 28])
    files = {P8 + "p8_maker.py": render("a", k0), P8 + "p8_maker_m1.py": render("a", k1),
             P8 + "p8_maker_m2.py": render("a", mutate(k1, [60])), P8 + "p8_maker_m3.py": render("a", mutate(k0, [70, 71])),
             P8 + "p8_maker_m4.py": render("a", mutate(k1, [80])), P8 + "p8_fade.py": render("c", base(9))}
    files.update(extra or {})
    bots = [bot("P8-01", "strategies.p8_flow.p8_maker"), bot("P8-02", "strategies.p8_flow.p8_fade"),
            bot("P8-04", "strategies.p8_flow.p8_maker_m1", "P8-01")]
    return repo(tmp_path, files, bots)


def test_fixture_geometry(tmp_path):
    r = p4_repo(tmp_path)
    assert min(sim(r, P4 + "p4_gas_m2.py", P4 + n) for n in ("p4_gas_m1.py", "p4_gas.py")) > THR
    assert sim(r, P4 + "p4_gas_m2.py", P4 + "p4_diesel_m1.py") < 0.5
    r8 = p8_repo(tmp_path / "p8")
    assert sim(r8, P8 + "p8_maker_m4.py", P8 + "p8_fade.py") < 0.5
    assert min(sim(r8, P8 + "p8_maker_m4.py", P8 + n) for n in ("p8_maker.py", "p8_maker_m1.py", "p8_maker_m2.py", "p8_maker_m3.py")) > THR


# ---- the three real cases -------------------------------------------------------------------------------------------

def test_p4_second_generation_mutant_passes_with_parent_file_and_with_bot_id(tmp_path):
    r = p4_repo(tmp_path)
    cand = P4 + "p4_gas_m2.py"
    assert hits(check(r, cand)) == [P4 + "p4_gas.py", P4 + "p4_gas_m1.py"]
    # the old behaviour (one exempt file): the grandparent still matched
    assert C.duplicates(r / cand, r, THR, {P4 + "p4_gas_m1.py"})[0][0] == P4 + "p4_gas.py"
    for parent in (P4 + "p4_gas_m1.py", str(r / P4 / "p4_gas_m1.py"), "strategies.p4_fuel.p4_gas_m1", "P4-03", "p4-03"):
        info = check(r, cand, parent)
        assert info["hits"] == [] and info["message"] is None, parent
        assert {e[0] for e in info["exempted"]} == {P4 + "p4_gas.py", P4 + "p4_gas_m1.py"}
        assert info["parent"]["bot"] == "P4-03" and info["parent"]["pod"] == "P4"
    why = {e[0]: e[2] for e in check(r, cand, "P4-03")["exempted"]}
    assert why[P4 + "p4_gas.py"] == "ancestor of P4-03, 1 generation(s) up (P4-01)"
    assert check(r, cand, "P4-01")["hits"] == []          # naming the root declares the same family


def test_p6_gold_m1_passes_with_bot_id(tmp_path):
    g0 = base(2)
    files = {P6 + "p6_gold.py": render("a", g0), P6 + "p6_gold_m1.py": render("a", mutate(g0, [4, 40])),
             P6 + "p6_ratio.py": render("b", base(3))}
    r = repo(tmp_path, files, [bot("P6-01", "strategies.p6_metals.p6_gold"), bot("P6-02", "strategies.p6_metals.p6_ratio")])
    cand = P6 + "p6_gold_m1.py"
    no_parent = check(r, cand)
    assert hits(no_parent) == [P6 + "p6_gold.py"]
    assert "(similarity" in no_parent["message"] and "No --parent was given" in no_parent["message"]
    assert "--parent P6-01" in no_parent["message"]
    info = check(r, cand, "P6-01")
    assert info["hits"] == [] and info["parent"]["module"] == "strategies.p6_metals.p6_gold"
    assert check(r, cand, P6 + "p6_gold.py")["hits"] == []


def test_p8_mutant_of_a_mutant_passes_against_parent_grandparent_and_sibling_drafts(tmp_path):
    r = p8_repo(tmp_path)
    cand = P8 + "p8_maker_m4.py"
    assert set(hits(check(r, cand))) == {P8 + "p8_maker.py", P8 + "p8_maker_m1.py", P8 + "p8_maker_m2.py", P8 + "p8_maker_m3.py"}
    for parent in (P8 + "p8_maker_m1.py", "P8-04", "P8-01"):
        info = check(r, cand, parent)
        assert info["hits"] == [], parent
        assert "named like it" in {e[0]: e[2] for e in info["exempted"]}[P8 + "p8_maker_m2.py"]


# ---- the abuse cases: all must stay blocked -------------------------------------------------------------------------

def test_no_parent_is_rework_and_a_lineage_declared_inside_the_candidate_is_ignored(tmp_path):
    r = p4_repo(tmp_path)
    cand = r / P4 / "p4_gas_m2.py"
    cand.write_text(cand.read_text() + "\nPARENT = 'P4-03'\nLINEAGE = ['strategies/p4_fuel/p4_gas.py']\n")
    info = check(r, P4 + "p4_gas_m2.py")
    assert hits(info) and "No --parent was given" in info["message"]


def test_cross_desk_near_duplicate_is_rework_even_with_a_same_desk_parent(tmp_path):
    r = p4_repo(tmp_path)
    rival = render("c", base(6))
    write(r, P6 + "p6_rival.py", rival)
    write(r, P4 + "p4_copy.py", rival)
    assert sim(r, P4 + "p4_copy.py", P6 + "p6_rival.py") > THR
    for parent in (None, "P4-03", P4 + "p4_gas_m1.py"):
        assert hits(check(r, P4 + "p4_copy.py", parent)) == [P6 + "p6_rival.py"]
    # a roster link from a P4 bot to the P6 file (a declared cross-desk fork) is not followed: still flagged
    add_roster(r, bot("P6-01", "strategies.p6_metals.p6_rival"), bot("P4-07", "strategies.p4_fuel.p4_gas_m2", "P6-01"))
    info = check(r, P4 + "p4_copy.py", "P4-07")
    assert hits(info) == [P6 + "p6_rival.py"]
    assert P6 + "p6_rival.py" not in {e[0] for e in info["exempted"]}
    # and the P6 bot itself, named as parent, is not exempt either (not the King's template)
    info = check(r, P4 + "p4_copy.py", "P6-01")
    assert hits(info) == [P6 + "p6_rival.py"] and "not a published King's template" in info["message"]


def test_cross_desk_parent_exempts_only_a_published_kings_template_and_only_that_file(tmp_path):
    r = p4_repo(tmp_path)
    t0 = base(6)
    write(r, P6 + "p6_king.py", render("c", t0))
    write(r, P6 + "p6_king_m1.py", render("c", mutate(t0, [5])))
    add_roster(r, bot("P6-01", "strategies.p6_metals.p6_king"), bot("P6-03", "strategies.p6_metals.p6_king_m1", "P6-01"))
    write(r, P4 + "p4_fork.py", render("c", mutate(t0, [7])))
    cand = P4 + "p4_fork.py"
    info = check(r, cand, "P6-01")
    assert hits(info) == [P6 + "p6_king.py", P6 + "p6_king_m1.py"]
    assert "desk P6" in info["message"] and "not a published King's template" in info["message"]
    templ = {"strategies.p6_metals.p6_king"}
    for parent in ("P6-01", P6 + "p6_king.py"):
        assert hits(check(r, cand, parent, templ)) == [P6 + "p6_king_m1.py"]       # the template file, not its mutants
    assert hits(check(r, cand, "P6-03", templ)) == [P6 + "p6_king.py", P6 + "p6_king_m1.py"]   # a non-template mutant


def test_same_desk_near_duplicate_of_a_file_outside_the_declared_lineage_is_rework(tmp_path):
    """The laundering attempt: copy desk-mate B's strategy and name an unrelated same-desk lineage A as --parent."""
    r = p4_repo(tmp_path)
    write(r, P4 + "p4_launder.py", render("b", mutate(base(5), [20])))          # a near-copy of the diesel strategy
    cand = P4 + "p4_launder.py"
    assert set(hits(check(r, cand))) == {P4 + "p4_diesel.py", P4 + "p4_diesel_m1.py"}
    for parent in ("P4-03", "P4-01", P4 + "p4_gas_m1.py", P4 + "p4_gas.py", "strategies.p4_fuel.p4_gas_m2"):
        info = check(r, cand, parent)
        assert set(hits(info)) == {P4 + "p4_diesel.py", P4 + "p4_diesel_m1.py"}, parent
        assert "Lineage exemption considered" in info["message"] and "not among them" in info["message"]
        assert f"--parent {parent} resolved to" in info["message"]
    # declaring the diesel lineage it really copies is an honest fork and passes
    assert check(r, cand, "P4-04")["hits"] == [] and check(r, cand, "P4-02")["hits"] == []


def test_the_declared_lineage_is_the_only_one_exempted(tmp_path):
    """Symmetric to the laundering test: a gas mutant declared with the diesel lineage as parent is still blocked."""
    r = p4_repo(tmp_path)
    write(r, P4 + "p4_blend.py", render("a", mutate(base(), [3, 9, 30, 50])))
    assert set(hits(check(r, P4 + "p4_blend.py", "P4-02"))) == {P4 + "p4_gas.py", P4 + "p4_gas_m1.py", P4 + "p4_gas_m2.py"}
    assert hits(check(r, P4 + "p4_blend.py", "P4-03")) == []


def test_a_draft_that_is_itself_a_copy_of_an_outside_file_is_not_a_stepping_stone(tmp_path):
    """A file named like the lineage (`p8_maker_m9`) that is really a near-copy of the fade strategy cannot launder:
    the candidate (a drift of that file, below 0.9 to the fade itself) must not pass through it."""
    r = p8_repo(tmp_path)
    x = base(9)                                                               # the fade strategy (P8-02), kind 'c'
    draft = mutate(x, range(0, 45))                                           # 0.93 to the fade
    write(r, P8 + "p8_maker_m9.py", render("c", draft))
    write(r, P8 + "p8_stepping.py", render("c", mutate(draft, range(45, 90))))  # 0.93 to the draft, 0.86 to the fade
    assert sim(r, P8 + "p8_maker_m9.py", P8 + "p8_fade.py") > THR and sim(r, P8 + "p8_stepping.py", P8 + "p8_maker_m9.py") > THR
    assert sim(r, P8 + "p8_stepping.py", P8 + "p8_fade.py") < THR
    info = check(r, P8 + "p8_stepping.py", "P8-04")
    assert hits(info) == [P8 + "p8_maker_m9.py"]
    assert "itself" in info["message"] and "p8_fade.py" in info["message"] and "not exempt" in info["message"]
    # control: the genuine lineage mutant still passes with the extra file sitting in the folder
    assert check(r, P8 + "p8_maker_m4.py", "P8-04")["hits"] == []


def test_a_file_near_the_family_that_is_not_named_like_it_is_never_exempt(tmp_path):
    r = p8_repo(tmp_path, {P8 + "p8_notes.py": render("a", mutate(base(4), [2, 14, 28, 61]))})
    info = check(r, P8 + "p8_maker_m4.py", "P8-04")
    assert P8 + "p8_notes.py" in hits(info)
    assert P8 + "p8_maker.py" not in hits(info) and P8 + "p8_maker_m1.py" not in hits(info)


def test_unseated_parent_file_exempts_only_itself(tmp_path):
    r = p8_repo(tmp_path)
    info = check(r, P8 + "p8_maker_m4.py", P8 + "p8_maker_m2.py")
    assert info["parent"]["bot"] is None
    assert P8 + "p8_maker_m2.py" not in hits(info) and P8 + "p8_maker.py" in hits(info)
    assert "not seated" in info["message"] and "only that file is exempt" in info["message"]


def test_cyclic_or_dangling_parent_links_neither_hang_nor_widen_the_exemption(tmp_path):
    r = p4_repo(tmp_path)
    roster = json.load(open(r / "fund" / "roster.json"))
    for b in roster["bots"]:
        if b["id"] == "P4-01":
            b["parent"] = "P4-03"            # cycle P4-01 -> P4-03 -> P4-01
        if b["id"] == "P4-04":
            b["parent"] = "P4-99"            # dangling
    json.dump(roster, open(r / "fund" / "roster.json", "w"))
    assert check(r, P4 + "p4_gas_m2.py", "P4-03")["hits"] == []
    assert P4 + "p4_gas.py" in hits(check(r, P4 + "p4_gas_m2.py", "P4-04"))           # diesel parent: gas is not its lineage


# ---- --parent resolution --------------------------------------------------------------------------------------------

def test_resolve_parent_forms_and_errors(tmp_path):
    r = p4_repo(tmp_path)
    add_roster(r, {"id": "P4-09", "pod": "P4", "species": "forecaster", "module": "engine.forecast_trader"})
    a = C.resolve_parent("P4-03", r)
    assert (a["kind"], a["bot"], a["module"], a["rel"], a["pod"]) == ("bot", "P4-03", "strategies.p4_fuel.p4_gas_m1",
                                                                      P4 + "p4_gas_m1.py", "P4")
    for form in ("strategies.p4_fuel.p4_gas_m1", P4 + "p4_gas_m1.py", str(r / P4 / "p4_gas_m1.py")):
        b = C.resolve_parent(form, r)
        assert (b["kind"], b["bot"], b["module"], b["rel"], b["pod"]) == ("file", "P4-03", a["module"], a["rel"], "P4")
    with pytest.raises(ValueError) as e:
        C.resolve_parent("P4-99", r)
    assert str(e.value) == "--parent P4-99: no such bot in fund/roster.json (bots on P4: P4-01, P4-02, P4-03, P4-04, P4-09)"
    for bad, msg in (("P9-01", "no such bot"), ("P4-09", "runs no strategy file"), (P4 + "nope.py", "not a bot id"),
                     ("fund/roster.json", "not a strategy file"), (P4 + "__init__.py", "not a strategy file"),
                     ("/etc/passwd", "outside the repository")):
        with pytest.raises(ValueError, match=msg):
            C.resolve_parent(bad, r)


def test_admit_reports_an_unknown_parent_id_before_doing_any_work():
    sys.path.insert(0, str(ROOT / "scripts"))
    import admit
    cand = ROOT / "strategies" / "p6_metals" / "p6_gold_ladder_fair_m1.py"
    res = admit.admit(cand, parent="P6-99", quick=True)
    assert res["verdict"] == "REWORK" and len(res["problems"]) == 1 and "smoke" not in res
    assert res["problems"][0].startswith("--parent P6-99: no such bot in fund/roster.json (bots on P6: P6-01")
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "admit.py"), str(cand), "--parent", "P6-99"],
                         capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 1 and "no such bot" in out.stdout


def test_live_roster_parent_links_resolve_on_the_same_desk_and_never_cycle():
    """Read-only look at the real roster: the lineage walk works on what new_bot.py actually writes."""
    roster = C.load_roster(ROOT)
    by_id = {b["id"]: b for b in roster}
    by_module = {b.get("module"): b for b in roster if b.get("module")}
    for b in roster:
        chain = C._chain(b, by_id, by_module)
        assert len({c["id"] for c in chain}) == len(chain)
        assert all(C._bot_desk(c) == C._bot_desk(b) for c in chain)
        if b.get("parent"):
            assert b["parent"] in by_id, f"{b['id']} declares parent {b['parent']!r}, which is not a roster bot id"
