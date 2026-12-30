"""P8 fill scorer v4: the frozen v3 scorer (which calls frozen v2, which calls frozen v1) with the BOT ID as an argument, plus SECTION 8.
Quant P8, 2026-12-30. Bookkeeping, not an edge claim. Read-only on data/, config/, fund/, strategies/ and the repo. stdlib only, run as
`python3 -I research/notes/p8-07-fill-scorer-v4-2026-12-30.py [--bot P8-07] [--selftest]` from anywhere (paths are taken from this file's place).

Why: the PM retired P8-05 and P8-06 on 2026-12-30 01:56Z and seated P8-07 (strategies/p8_flow/p8_fastclock_flat_maker_m4.py, parent P8-05 minus KXCOPPERD).
The frozen scorers name P8-05 in code and are NOT edited. This file loads v3 by importlib (v3 loads v2, v2 loads v1) and changes, from outside,
only these things, all listed again in the banner it prints:
  1. v1.BOT = the --bot id.  v1.load_fills and v2.load_acct / v2.non_buy_rows read that module global, so every v1 and v2 number and
     the account path data/accounts/<bot>.json follow the argument with no copy of their code.
  2. v3.BOT_FILE = the bot's file, taken from the account's `module` field (strategies/p8_flow/p8_fastclock_flat_maker_m4.py for P8-07), and
     v3.HASH_ASKED = None for any bot but P8-05 (the 12-27 hash the trader quoted belongs to P8-05 only).
  3. v3.raw_fills_fraction is REPLACED by a labelled COPY (raw_fills_fraction_bot below): v3 hard-codes `r.get("bot") == "P8-05"` inside that
     function (v3 line 458) and it cannot be parameterised from outside. The copy is the same code with the bot id as a variable, with ONE
     deliberate difference: it keeps only side == "buy" rows. v3 read every side and compared the result with the v1 buys, which held on
     12-27 because P8-05 had only buy rows; since then data/fills also holds `settle` rows (the engine's settlement of a held token) and
     `sell` rows (the 12-30 retire liquidation), and those would be counted as extra lots in v3's independent re-add. Non-buy rows are
     counted and listed in SECTION 8. Consequence, stated in the output too: v3's checks that compare the fills with the ACCOUNT's present
     state (cash, positions, the open-scenario table) can only hold while every fill of the bot is still an open position, so for a bot
     with settled or liquidated fills (P8-05 now) they print MISMATCH by construction; they are not a data fault.
  4. Output text that the frozen code prints with the literal "P8-05" in a path it uses (accounts/P8-05.json, the bot file path, and the
     'trader quoted <hash>' clause of the section-6 hash line) is rewritten line by line to the real path/hash when --bot is not P8-05. For
     --bot P8-05 nothing is rewritten, so the output is v3's own text. Remaining "P8-05" words in frozen prose (history notes, the v3
     banner naming the frozen file) are left as the frozen code prints them.
Constants that v2 keeps as copies of the bot's PARAMS (ORDER_LOTS 10, MIN_SPREAD_TICKS 4, ttl 2) are re-checked here against the bot file by
ast / text and printed (CHECK 0); a mismatch is printed and makes the exit status 1.

Then, below v3's sections 4-7, SECTION 8 prints the per-fill list of the bot (EVERY row of data/fills for the bot, all sides: buys, retire
liquidation sells, settlement rows) with instrument, side, qty, px, maker flag, fair, edge, and the SERIES mandate check against
config/fund.json universe.series_by_pod["P8"]: which series the bot's rows are in, whether any is KXCOPPERD, whether any is not in P8's list,
and for each series which other pods also list it (a shared series such as KXBRENTD, listed by P1, P2 and P8, is in P8's list and is not flagged).

Usage and exit status: 0 clean, 1 if any v3 check, selftest or constant check mismatches, 2 on a bad argument or missing account.
"""
import argparse
import ast
import collections
import glob
import importlib.util
import json
import os
import re
import sys
import time
from fractions import Fraction

sys.dont_write_bytecode = True          # never write __pycache__ next to v1, v2, v3 or fund/

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "data")
V3_PATH = os.path.join(HERE, "p8-05-fill-scorer-v3-2026-12-27.py")
FUND_CFG = os.path.join(ROOT, "config", "fund.json")
DEFAULT_BOT = "P8-07"
POD = "P8"
RULE = "=" * 118


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V3 = _load("p8_05_fill_scorer_v3", V3_PATH)
V2 = V3.V2
V1 = V2.V1
utc = V2.utc


# ------------------------------------------------------------------------------------------------ the one COPY (see docstring item 3)
def make_raw_fills_fraction(bot):
    """COPY of v3.raw_fills_fraction (research/notes/p8-05-fill-scorer-v3-2026-12-27.py line ~449) with `bot` in place of the literal "P8-05"."""
    def raw_fills_fraction_bot():
        rows = []
        for f in sorted(glob.glob(os.path.join(V3.DATA, "fills", "*.jsonl"))):
            for line in open(f):
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                if r.get("bot") == bot and r.get("side") == "buy":     # v4 CHANGE vs v3: BUY rows only (see docstring item 3)
                    rows.append({"inst": r["inst"], "side": r["side"], "q": Fraction(str(r["qty"])), "px": Fraction(str(r["px"])), "fee": Fraction(str(r.get("fee") or 0))})
        return rows
    return raw_fills_fraction_bot


# ------------------------------------------------------------------------------------------------ output rewriting
class Rewriter:
    """Line-buffered stdout wrapper: applies exact, listed substitutions to what the frozen code prints (docstring item 4)."""
    def __init__(self, out, subs, regex_subs):
        self.out = out
        self.subs = subs
        self.regex_subs = regex_subs
        self.buf = ""
        self.hits = collections.Counter()

    def _fix(self, line):
        for a, b in self.subs:
            if a in line:
                self.hits[a] += line.count(a)
                line = line.replace(a, b)
        for rx, fn in self.regex_subs:
            m = rx.search(line)
            if m:
                self.hits['account-hash clause'] += 1
                line = rx.sub(fn, line)
        return line

    def write(self, s):
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            self.out.write(self._fix(line) + "\n")
        return len(s)

    def flush(self):
        if self.buf:
            self.out.write(self._fix(self.buf))
            self.buf = ""
        self.out.flush()


HASH_RX = re.compile(r"sha256\[:16\] = (\w+) \| account hash = (\w+) \| trader quoted None -> DIFFERENT")


def hash_line_fix(m):
    h_file, h_acct = m.group(1), m.group(2)
    return "sha256[:16] = %s | account hash = %s | no trader-quoted hash for this bot -> file %s account hash" % (
        h_file, h_acct, "EQUALS" if h_file == h_acct else "DIFFERS FROM")


def rewriter_for(bot, bot_rel):
    if bot == "P8-05":
        return None
    subs = [("accounts/P8-05.json", "accounts/%s.json" % bot),
            ("strategies/p8_flow/p8_fastclock_flat_maker.py", bot_rel)]
    return Rewriter(sys.stdout, subs, [(HASH_RX, hash_line_fix)])


# ------------------------------------------------------------------------------------------------ bot file and constants
def bot_file_from_acct(acct):
    mod = (acct or {}).get("module")
    if not mod:
        return None
    return os.path.join(ROOT, *mod.split(".")) + ".py"


def check_constants(bot_file):
    """CHECK 0: v2's copies of the bot's PARAMS/ttl against the bot file (ast and text; the file is never imported). Returns (bad, lines)."""
    lines = []
    bad = 0
    tree = ast.parse(open(bot_file).read())
    prm = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "PARAMS":
            prm = ast.literal_eval(node.value)
    txt = open(bot_file).read()
    ttl = [int(x) for x in re.findall(r"ttl=(\d+)", txt)]
    for name, v2v, got in (("lots (v2 ORDER_LOTS)", V2.ORDER_LOTS, prm.get("lots")), ("min_spread_ticks (v2 MIN_SPREAD_TICKS)", V2.MIN_SPREAD_TICKS, prm.get("min_spread_ticks")),
                           ("ttl in ctx.buy (v2 TTL_TICKS)", V2.TTL_TICKS, ttl[0] if len(ttl) == 1 else None)):
        ok = got is not None and abs(float(got) - float(v2v)) < 1e-9
        bad += (not ok)
        lines.append("  %-42s v2 copy %-4s bot file %-6s %s" % (name, v2v, got, "ok" if ok else "MISMATCH"))
    return bad, lines


# ------------------------------------------------------------------------------------------------ section 8
def split_inst(inst):
    """'K:KXBRENTD-26DEC3017-T86:N' -> (series 'KXBRENTD', token 'T86', side letter 'N'); anything else -> (prefix word, '', '')."""
    parts = inst.split(":")
    body = parts[1] if len(parts) > 1 else parts[0]
    fields = body.split("-")
    series = fields[0]
    strike = fields[-1] if len(fields) > 2 else ""
    return series, strike, (parts[2] if len(parts) > 2 else "")


def load_series_by_pod(cfg_path=FUND_CFG):
    return json.load(open(cfg_path))["universe"]["series_by_pod"]


def raw_rows(bot, root=DATA):
    rows = []
    for f in sorted(glob.glob(os.path.join(root, "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if line:
                r = json.loads(line)
                if r.get("bot") == bot:
                    rows.append(r)
    return rows


def mandate_summary(rows, sbp, pod=POD):
    """{series: {rows, lots, in_pod, others}} over the given fill rows, plus the explicit flags. Pure function (used by the selftest)."""
    out = collections.OrderedDict()
    mine = set(sbp.get(pod, []))
    for r in rows:
        s = split_inst(r["inst"])[0]
        d = out.setdefault(s, {"rows": 0, "lots": 0.0, "buy_rows": 0, "buy_lots": 0.0, "in_pod": s in mine, "others": sorted(p for p, v in sbp.items() if p != pod and s in v)})
        d["rows"] += 1
        d["lots"] += float(r["qty"])
        if r["side"] == "buy":
            d["buy_rows"] += 1
            d["buy_lots"] += float(r["qty"])
    return out


def fmt(v, nd=2):
    return "n/a" if v is None else ("%." + str(nd) + "f") % v


def report_perfill(bot, rows, sbp, now):
    P = print
    P("")
    P(RULE)
    P("SECTION 8  PER-FILL LIST for %s: EVERY data/fills row of the bot, all sides (the v1/v2 numbers above count BUY rows only)" % bot)
    P(RULE)
    P("%3s  %-11s %-34s %-6s %6s %6s %6s %-6s %6s %6s %-14s %s" % ("#", "ts UTC", "instrument", "side", "qty", "px", "fee", "maker", "fair", "edge", "tag", "oid/posted->age s"))
    for i, r in enumerate(rows, 1):
        oid = r.get("oid")
        age = ""
        if oid is not None and r.get("posted_ts") is not None:
            age = "%s / %.0f" % (oid, float(r["ts"]) - float(r["posted_ts"]))
        P("%3d  %-11s %-34s %-6s %6g %6.2f %6.2f %-6s %6s %6s %-14s %s" % (
            i, utc(r["ts"])[0:11], r["inst"], r["side"], float(r["qty"]), float(r["px"]), float(r.get("fee") or 0.0), str(r.get("maker")),
            fmt(r.get("fair")), fmt(r.get("edge")), str(r.get("tag"))[:14], age))
    kinds = collections.Counter(r["side"] for r in rows)
    buys = [r for r in rows if r["side"] == "buy"]
    P("rows %d: %s; buy rows %d (%g lots), maker=True on %d of them; rows with fair %d, with edge %d" % (
        len(rows), ", ".join("%s %d" % (k, kinds[k]) for k in sorted(kinds)) or "none", len(buys), sum(float(r["qty"]) for r in buys),
        sum(1 for r in buys if r.get("maker") is True), sum(1 for r in rows if r.get("fair") is not None), sum(1 for r in rows if r.get("edge") is not None)))
    be = [float(r["edge"]) for r in buys if r.get("edge") is not None]
    if be:
        P("buy rows: `edge` field as recorded in the row: min %.2f max %.2f, lot-weighted mean %.4f (a recorded field; its definition and the scale of `fair` (YES or held side) are not re-derived here; not a measured markout)" % (
            min(be), max(be), sum(float(r["edge"]) * float(r["qty"]) for r in buys if r.get("edge") is not None) / sum(float(r["qty"]) for r in buys if r.get("edge") is not None)))
    P("")
    P("SERIES MANDATE CHECK against config/fund.json universe.series_by_pod[%s] = %s" % (POD, ", ".join(sbp.get(POD, []))))
    ms = mandate_summary(rows, sbp)
    P("  %-12s %9s %9s | %8s %8s  %-14s %s" % ("series", "all rows", "all qty", "buy rows", "buy lots", "in P8 list", "also listed by other pods"))
    for s, d in ms.items():
        P("  %-12s %9d %9g | %8d %8g  %-14s %s" % (s, d["rows"], d["lots"], d["buy_rows"], d["buy_lots"], "yes" if d["in_pod"] else "NO <- flag", ",".join(d["others"]) or "-"))
    P("%s fills are in these series: %s" % (bot, ", ".join(ms) or "none"))
    cu = [r for r in rows if split_inst(r["inst"])[0] == "KXCOPPERD"]
    P("KXCOPPERD: %s" % ("NONE of %s's %d rows is on KXCOPPERD." % (bot, len(rows)) if not cu else
                         "%d of %d rows ARE ON KXCOPPERD (%d buy rows = %g buy lots; %s): %s" % (len(cu), len(rows), sum(1 for r in cu if r["side"] == "buy"), sum(float(r["qty"]) for r in cu if r["side"] == "buy"),
                                                                            "series_by_pod puts KXCOPPERD in " + ",".join(p for p, v in sbp.items() if "KXCOPPERD" in v), "; ".join("%s %s %g@%.2f at %s" % (r["inst"], r["side"], float(r["qty"]), float(r["px"]), utc(r["ts"])) for r in cu))))
    off = [s for s, d in ms.items() if not d["in_pod"]]
    other = [s for s in ms if any(s in v for p, v in sbp.items() if p != POD) and s in ms and ms[s]["in_pod"]]
    P("series NOT in P8's list: %s" % (", ".join(off) if off else "none -> every row is in a series P8's mandate lists."))
    P("series in P8's list that other pods ALSO list (shared, not flagged): %s" % (", ".join("%s (%s)" % (s, ",".join(ms[s]["others"])) for s in ms if ms[s]["in_pod"] and ms[s]["others"]) or "none"))
    return off, cu


# ------------------------------------------------------------------------------------------------ driver
def run(bot, now):
    acct = V2.load_acct(DATA)
    if acct is None:
        print("no data/accounts/%s.json" % bot)
        return 2
    bot_file = bot_file_from_acct(acct)
    if not bot_file or not os.path.exists(bot_file):
        print("account %s has no usable `module` (%r)" % (bot, acct.get("module")))
        return 2
    bot_rel = os.path.relpath(bot_file, ROOT)
    V3.BOT_FILE = bot_file
    if bot != "P8-05":
        V3.HASH_ASKED = None
    V3.raw_fills_fraction = make_raw_fills_fraction(bot)
    print(RULE)
    print("== v4 (research/notes/p8-07-fill-scorer-v4-2026-12-30.py): bot %s, account data/accounts/%s.json (status %s, module %s, parent %s), data as of %s UTC ==" % (
        bot, bot, acct.get("status"), acct.get("module"), acct.get("parent"), utc(now)))
    print("== frozen scorers called unchanged: v1 sha256 %s, v2 %s, v3 %s; v1.BOT set to %s; v3.BOT_FILE = %s; v3.raw_fills_fraction replaced by a bot-id COPY ==" % (
        V1_sha(), V2_sha(), V3_sha(), bot, bot_rel))
    bad0, lines = check_constants(bot_file)
    print("CHECK 0  v2's copies of the bot's PARAMS against %s:" % bot_rel)
    for ln in lines:
        print(ln)
    print(RULE)
    rw = rewriter_for(bot, bot_rel)
    old = sys.stdout
    bad = 0
    try:
        if rw:
            sys.stdout = rw
        V2.main()                                   # v1 block + v2 sections + reconciliation (frozen text)
        fills = V1.load_fills(DATA)
        if fills:
            frames = V1.load_frames(DATA)
            ticks = V2.load_ticks(DATA)
            bad = V3.run_v3(fills, frames, ticks, acct, now)
        else:
            print("no BUY fills for %s: v1-v3 sections have nothing to score" % bot)
    finally:
        if rw:
            rw.flush()
        sys.stdout = old
    if rw:
        print("(output rewrite hits, frozen text -> this bot: %s)" % (", ".join("%s x%d" % (k, v) for k, v in rw.hits.items()) or "none"))
    rows = raw_rows(bot)
    nb = [r for r in rows if r["side"] != "buy"]
    if nb:
        print("")
        print("NOTE (v4): %s has %d non-buy rows in data/fills (%s). v3 section 7 re-adds BUY rows only (v4 copy); its account-state comparisons (cash, n_fills, positions, open-scenario table, adverse/favourable sums)" % (
            bot, len(nb), ", ".join("%s %d" % (k, v) for k, v in sorted(collections.Counter(r["side"] for r in nb).items()))))
        print("      assume every fill is still an open position, so MISMATCH / DIFF / 'not in the open scenario table' lines there are EXPECTED for this bot and are not a data fault.")
    sbp = load_series_by_pod()
    report_perfill(bot, rows, sbp, now)
    print("")
    print("exit: v3 checks %s, constant checks %s" % ("clean" if not bad else "%s mismatches" % bad, "clean" if not bad0 else "%d mismatches" % bad0))
    return 1 if (bad or bad0) else 0


def V1_sha():
    return V2.hashlib.sha256(open(V2.V1_PATH, "rb").read()).hexdigest()[:16]


def V2_sha():
    return V2.hashlib.sha256(open(V3.V2_PATH, "rb").read()).hexdigest()[:16]


def V3_sha():
    return V2.hashlib.sha256(open(V3_PATH, "rb").read()).hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ selftest
def selftest(bot):
    V1.BOT = bot
    rc = V3.selftest()                       # v3 -> v2 -> v1 selftests, unchanged, run under the chosen bot id
    P = print
    sbp = {"P7": ["KXCOPPERD", "KXOTHER"], "P8": ["KXBRENTD", "KXWTI"], "P1": ["KXBRENTD", "KXWTI"], "P2": ["KXWTI"]}
    mk = lambda inst, side="buy", q=1, px=0.5: {"ts": 1.0, "bot": bot, "side": side, "inst": inst, "qty": q, "px": px, "fee": 0.0}
    rows = [mk("K:KXBRENTD-26DEC3017-T86:N", q=3), mk("K:KXCOPPERD-26DEC3017-T5.40:Y", q=6), mk("K:KXZZZ-26DEC3017-T1:Y", q=2), mk("K:KXBRENTD-26DEC3017-T87.50:Y", "sell", q=1)]
    ms = mandate_summary(rows, sbp)
    # rewriter and hash-line fix on a fixture line
    class Sink:
        def __init__(self): self.s = ""
        def write(self, x): self.s += x
        def flush(self): pass
    sink = Sink()
    rw = Rewriter(sink, [("accounts/P8-05.json", "accounts/XX.json")], [(HASH_RX, hash_line_fix)])
    rw.write("positions in accounts/P8-05.json: 3\nbot file x sha256[:16] = aa | account hash = aa | trader quoted None -> DIFFERENT\n")
    rw.flush()
    # constants of the real m4 file (only when the file exists)
    m4 = os.path.join(ROOT, "strategies", "p8_flow", "p8_fastclock_flat_maker_m4.py")
    cbad = check_constants(m4)[0] if os.path.exists(m4) else 0
    # the copy of raw_fills_fraction reads the id it is given (synthetic ids that cannot exist in the ledger -> no rows; real id -> rows)
    exp = [
        ("split_inst series of a ladder token", "KXBRENTD", split_inst("K:KXBRENTD-26DEC3017-T86:N")[0]),
        ("split_inst strike token", "T87.50", split_inst("K:KXBRENTD-26DEC3017-T87.50:Y")[0:2][1]),
        ("split_inst side letter", "Y", split_inst("K:KXCOPPERD-26DEC3017-T5.40:Y")[2]),
        ("mandate: series seen (3)", 3, len(ms)),
        ("mandate: KXBRENTD rows (buy + sell)", 2, ms["KXBRENTD"]["rows"]),
        ("mandate: KXBRENTD lots", 4.0, ms["KXBRENTD"]["lots"]),
        ("mandate: KXBRENTD buy rows / buy lots (sell excluded)", (1, 3.0), (ms["KXBRENTD"]["buy_rows"], ms["KXBRENTD"]["buy_lots"])),
        ("mandate: KXBRENTD in P8 list", True, ms["KXBRENTD"]["in_pod"]),
        ("mandate: KXBRENTD also listed by P1 only (not P7/P2)", ["P1"], ms["KXBRENTD"]["others"]),
        ("mandate: KXCOPPERD NOT in P8 list", False, ms["KXCOPPERD"]["in_pod"]),
        ("mandate: KXCOPPERD listed by P7", ["P7"], ms["KXCOPPERD"]["others"]),
        ("mandate: unknown series flagged, no other pod", (False, []), (ms["KXZZZ"]["in_pod"], ms["KXZZZ"]["others"])),
        ("rewriter: path substituted", True, "accounts/XX.json: 3" in sink.s),
        ("rewriter: hash clause rewritten (EQUALS)", True, "no trader-quoted hash for this bot -> file EQUALS account hash" in sink.s and "DIFFERENT" not in sink.s),
        ("raw_fills_fraction copy: unknown bot id -> 0 rows", 0, len(make_raw_fills_fraction("P8-NOPE")())),
        ("v2 constants equal m4's PARAMS/ttl (0 mismatches)", 0, cbad),
    ]
    P("")
    P(RULE)
    P("V4 SELFTEST expected vs computed (bot id for this run: %s; v1/v2/v3 selftests above ran under it)" % bot)
    P(RULE)
    bad = 0
    for name, e, got in exp:
        ok = (e == got) if not isinstance(e, float) else abs(e - got) < 1e-9
        bad += (not ok)
        P("  %-58s expected %-22s computed %-22s %s" % (name, e, got, "ok" if ok else "MISMATCH"))
    P("v4 selftest: %d checks, %d mismatches (v3 selftest status %s)" % (len(exp), bad, "ok" if not rc else "FAILED"))
    return 1 if (bad or rc) else 0


def main():
    ap = argparse.ArgumentParser(description="P8 fill scorer v4: frozen v3 with the bot id as an argument, plus a per-fill section")
    ap.add_argument("--bot", default=DEFAULT_BOT, help="bot id, default %s (P8-05 reproduces the frozen v3 on the data now in the ledger)" % DEFAULT_BOT)
    ap.add_argument("--first-fills", type=int, default=None, metavar="N",
                    help="REPLAY CHECK ONLY: score only the first N buy fills of the bot (by ts), to compare with a frozen output made when the bot had N fills. "
                         "Frames, ticks and the account are the ones in the ledger NOW, so time-dependent lines (bid-marked P&L, kill_b, reconciliation, open scenarios) differ by construction.")
    ap.add_argument("--selftest", action="store_true", help="run the v1/v2/v3 selftests and the v4 fixture, then exit")
    a = ap.parse_args()
    V1.BOT = a.bot                                  # every v1 and v2 reader looks this module global up at call time
    if a.first_fills is not None:
        orig = V1.load_fills
        V1.load_fills = lambda root, _o=orig, _n=a.first_fills: _o(root)[:_n]
        print("== REPLAY CHECK: --first-fills %d: only the first %d buy fills of %s are scored; account/frames/ticks are as of now ==" % (a.first_fills, a.first_fills, a.bot))
    if a.selftest:
        sys.exit(selftest(a.bot))
    sys.exit(run(a.bot, time.time()))


if __name__ == "__main__":
    main()
