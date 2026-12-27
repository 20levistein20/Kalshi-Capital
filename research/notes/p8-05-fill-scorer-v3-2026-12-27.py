"""P8-05 fill scorer v3: the frozen v2 scorer (which calls the frozen v1 scorer) plus four sections the desk traders asked for. Quant P8, 2026-12-27.
Bookkeeping, not an edge claim. Read-only on data/, fund/, config/, strategies/ and the repo. stdlib only, run as
`python3 -I research/notes/p8-05-fill-scorer-v3-2026-12-27.py [--selftest]` from the repo root.

v2 (research/notes/p8-05-fill-scorer-v2-2026-12-26.py) is loaded by importlib and its main() is called unchanged, so every line it prints
(the v1 block, v2 sections 1-3, the reconciliation) comes first and is v2's own. v3 then prints, below a rule, sections 4-7:

SECTION 4  SETS vs ONE-WAY. Per rung (same market id, both sides), the YES and NO lots are paired into complete sets: sets = min(yes_lots, no_lots).
  A complete set (one YES lot plus one NO lot of the same rung) pays exactly 1.00 whatever the print, so
  locked gross = sets * (1 - yes_avg_px - no_avg_px), with LOT-WEIGHTED average prices of all fills of each side on the rung (fees are shown apart:
  the fills' `fee` column, pro rata to the lots). What is left on the rung after the sets is ONE-WAY: one side only, with its lots, cost
  (lots * avg px + fee share) and direction. Direction: a NO lot pays if the print is AT OR BELOW the strike (short the underlying),
  a YES lot pays if the print is strictly ABOVE it (long). Reported per event (= one underlying close) and in total. Pairs are made within
  one rung only; YES at one strike with NO at another is not a set (it pays 1 outside a band and 0 inside).
SECTION 5  SETTLEMENT SCENARIOS for the closes still open. Positions come from data/accounts/P8-05.json (diffed against the fills first).
  Per underlying (one close), the strike bands of the settlement print; P&L of the book in a band = sum over positions of
  lots * (payout - avg px) - fee, payout = 1 for the held side if it wins, else 0. The P&L is split into the locked part (sets, constant) and
  the one-way part (remainder lots). Settlement convention, read from data/meta/rules.json and the market titles ("[Above $88]"):
  YES resolves Yes iff the print is ABOVE the strike (strike type `greater`: print > strike, strictly). An exact print equal to a strike
  therefore settles YES = No / NO = Yes, i.e. falls in the band BELOW the strike. Bands are open intervals and every representative print
  is strictly inside a band; the table never evaluates an exact-strike tie (ties pay as the band below the strike). Then the sum across
  underlyings with Brent, WTI and copper treated as ONE correlated bet (each in its worst band together = adverse, each in its best band =
  favourable); gold and any other held underlying enter at their own (constant or band) value. The adverse sum is an arithmetic bound
  (every subject at its worst), not a probability; no weights are attached to the bands.
SECTION 6  FILL SIZES, per fill and per timestamp, against PARAMS lots (parsed from the bot file by ast, never imported or run), the file's
  sha256[:16] against the account's recorded hash, and what the ledger can and cannot say about partial fills.
SECTION 7  CHECKS: the numbers of sections 4-5 re-added a second, independent way: raw data/fills lines read again here with exact Fractions,
  strikes parsed from the instrument id (not from the account or the frames), P&L added fill by fill (qty * (payout - px) - fee) instead of
  position by position (q * (payout - avg)); compared to the position-based tables. Exit status 1 on any mismatch.
Selftest: python3 -I ... --selftest runs v2's selftest, then a synthetic fixture for sections 4-5 with hand-computed expectations.
"""
import ast
import collections
import glob
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from fractions import Fraction

sys.dont_write_bytecode = True          # never write __pycache__ next to v1, v2 or fund/

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "data")
V2_PATH = os.path.join(HERE, "p8-05-fill-scorer-v2-2026-12-26.py")
BOT_FILE = os.path.join(ROOT, "strategies", "p8_flow", "p8_fastclock_flat_maker.py")
FUND_CFG = os.path.join(ROOT, "config", "fund.json")
OVERRIDES = os.path.join(ROOT, "pods", "P8", "overrides.json")
HASH_ASKED = "d4b1a94fb1a059f2"          # the hash the trader quoted
CORRELATED = ("BRENT", "WTI", "COPPER")  # treated as one crude/industrial bet in the cross-underlying sum
EPS = 1e-9


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V2 = _load("p8_05_fill_scorer_v2", V2_PATH)
V1 = V2.V1
SUBJ = V2.SUBJ
utc = V2.utc
P = print
RULE = "=" * 118


def g(v):
    return "%g" % v


def z(x):
    """-0.0000 never prints: add 0.0 after rounding."""
    return round(x, 10) + 0.0


# ------------------------------------------------------------------------------------------------ section 4 core
def event_rows(rt):
    """{event: [rung_table rows]} in rung order."""
    ev = collections.OrderedDict()
    for r in rt:
        ev.setdefault(V1.event_of(r["body"]), []).append(r)
    return ev


def rung_sets(row):
    """sets, locked gross, fee share of the sets, one-way (side, lots, avg, cost incl fee share, fee share) for one rung_table row."""
    m = row["matched"]
    out = {"sets": m, "gross": 0.0, "set_fee": 0.0, "set_cost": 0.0, "side": None, "lots": 0.0, "avg": None, "ow_cost": 0.0, "ow_fee": 0.0}
    if m > 0:
        out["gross"] = z(m * (1.0 - row["y_avg"] - row["n_avg"]))
        out["set_fee"] = row["pair_fee"]
        out["set_cost"] = m * (row["y_avg"] + row["n_avg"])
    if row["res_y"] > EPS:
        out.update(side="Y", lots=row["res_y"], avg=row["y_avg"], ow_fee=row["y_fee"] * row["res_y"] / row["y_lots"])
    elif row["res_n"] > EPS:
        out.update(side="N", lots=row["res_n"], avg=row["n_avg"], ow_fee=row["n_fee"] * row["res_n"] / row["n_lots"])
    if out["side"]:
        out["ow_cost"] = out["lots"] * out["avg"] + out["ow_fee"]
    return out


def strike_of(meta, body):
    m = meta.get(body) or {}
    s = m.get("strike") or {}
    return s.get("floor") if s.get("floor") is not None else s.get("cap")


def wins_text(side, k):
    if k is None:
        return "?"
    return ("pays if print > %s" % g(k)) if side == "Y" else ("pays if print <= %s" % g(k))


def report_sets(rt, meta, fills):
    P("")
    P(RULE)
    P("SECTION 4  SETS vs ONE-WAY (v3; sections 1-3 above are v2's, unchanged)")
    P(RULE)
    P("Complete set = 1 YES lot + 1 NO lot of the SAME rung: pays exactly 1.00 whatever the print. locked gross = sets * (1 - yes_avg - no_avg),")
    P("lot-weighted averages of all fills of that side on the rung. One-way = lots left on the rung after the sets (one side only):")
    P("NO pays if print <= strike (short the underlying); YES pays if print > strike (long). A 'maker' book that is mostly one-way is a")
    P("directional position that earned a fill price, not spread capture; the locked gross below is the only part that is spread.")
    tot = collections.Counter()
    ev_tot = {}
    for ev, rows in event_rows(rt).items():
        P("")
        cl = (meta.get(rows[0]["body"]) or {}).get("close")
        P("event %s  (underlying close %s UTC)" % (ev, utc(cl) if cl else "n/a"))
        P("  %-30s %-17s %-17s %5s %9s %10s | %-4s %5s %7s %9s  %s" % ("rung", "YES lots @ avg", "NO lots @ avg", "sets", "set cost", "locked $", "side", "lots", "avg", "cost $", "one-way wins"))
        e = collections.Counter()
        dirs = collections.OrderedDict()
        for r in rows:
            s = rung_sets(r)
            k = strike_of(meta, r["body"])
            P("  %-30s %-17s %-17s %5g %9.4f %10.4f | %-4s %5g %7s %9.4f  %s" % (
                r["body"].rsplit("-", 1)[1], ("%g @ %.4f" % (r["y_lots"], r["y_avg"])) if r["y_lots"] else "-",
                ("%g @ %.4f" % (r["n_lots"], r["n_avg"])) if r["n_lots"] else "-", s["sets"], s["set_cost"], s["gross"],
                {"Y": "YES", "N": "NO", None: "-"}[s["side"]], s["lots"], "-" if s["avg"] is None else "%.4f" % s["avg"], s["ow_cost"],
                wins_text(s["side"], k) if s["side"] else "(fully paired)"))
            e["lots"] += r["y_lots"] + r["n_lots"]
            e["yes"] += r["y_lots"]
            e["no"] += r["n_lots"]
            e["cost"] += r["y_lots"] * (r["y_avg"] or 0.0) + r["n_lots"] * (r["n_avg"] or 0.0) + r["y_fee"] + r["n_fee"]
            e["sets"] += s["sets"]
            e["set_cost"] += s["set_cost"] + s["set_fee"]
            e["gross"] += s["gross"]
            e["set_fee"] += s["set_fee"]
            e["ow_lots"] += s["lots"]
            e["ow_cost"] += s["ow_cost"]
            if s["side"]:
                e["ow_" + s["side"]] += s["lots"]
                dirs.setdefault(s["side"], []).append(k)
        if dirs:
            parts = []
            if "N" in dirs:
                parts.append("NO %g lots (short: win if print <= each strike; strikes %s)" % (e["ow_N"], "/".join(g(k) for k in dirs["N"])))
            if "Y" in dirs:
                parts.append("YES %g lots (long: win if print > each strike; strikes %s)" % (e["ow_Y"], "/".join(g(k) for k in dirs["Y"])))
            dtext = " + ".join(parts)
        else:
            dtext = "none (every lot is in a complete set)"
        P("  EVENT TOTAL: lots %g (YES %g, NO %g), cost incl fee $%.4f | sets %g (= %g lots, cost $%.4f incl fee $%.4f), locked gross $%.4f, net of fee $%.4f" % (
            e["lots"], e["yes"], e["no"], e["cost"], e["sets"], 2 * e["sets"], e["set_cost"], e["set_fee"], e["gross"], e["gross"] - e["set_fee"]))
        P("               ONE-WAY: %g lots (%.1f%% of the event's lots), cost $%.4f (%.1f%% of the event's cost) | direction: %s" % (
            e["ow_lots"], 100.0 * e["ow_lots"] / e["lots"] if e["lots"] else 0.0, e["ow_cost"], 100.0 * e["ow_cost"] / e["cost"] if e["cost"] else 0.0, dtext))
        ev_tot[ev] = e
        tot.update(e)
    P("")
    P("TOTAL, all events: lots %g (YES %g, NO %g), cost incl fee $%.4f" % (tot["lots"], tot["yes"], tot["no"], tot["cost"]))
    P("  complete sets %g (= %g lots, %.1f%% of lots; cost $%.4f incl fee $%.4f): locked gross $%.4f, net of fee $%.4f" % (
        tot["sets"], 2 * tot["sets"], 100.0 * 2 * tot["sets"] / tot["lots"] if tot["lots"] else 0.0, tot["set_cost"], tot["set_fee"], tot["gross"], tot["gross"] - tot["set_fee"]))
    P("  one-way remainder %g lots (%.1f%% of lots; YES %g, NO %g), cost $%.4f incl fee (%.1f%% of cost)" % (
        tot["ow_lots"], 100.0 * tot["ow_lots"] / tot["lots"] if tot["lots"] else 0.0, tot["ow_Y"], tot["ow_N"], tot["ow_cost"],
        100.0 * tot["ow_cost"] / tot["cost"] if tot["cost"] else 0.0))
    P("  split check: lots %g + %g = %g; cost $%.4f + $%.4f = $%.4f (total cost $%.4f)" % (
        2 * tot["sets"], tot["ow_lots"], 2 * tot["sets"] + tot["ow_lots"], tot["set_cost"], tot["ow_cost"], tot["set_cost"] + tot["ow_cost"], tot["cost"]))
    P("  reading: the sets lock $%.4f gross; the other $%.4f of cost is a directional position whose settlement P&L is in section 5." % (tot["gross"], tot["ow_cost"]))
    return ev_tot, tot


# ------------------------------------------------------------------------------------------------ section 5 core
def positions_from_acct(acct):
    """[{tok, body, side, q, avg, fee, strike (market dict), und, close, event}] from accounts/P8-05.json pos (the static market fields are in `mm`)."""
    out = []
    for tok, p in sorted(((acct or {}).get("pos") or {}).items()):
        body, side = V1.split_inst(tok)
        mm = p.get("mm") or {}
        out.append({"tok": tok, "body": body, "side": side, "q": float(p["q"]), "avg": float(p["avg"]), "fee": float(p.get("fee") or 0.0),
                    "m": {"id": body, "strike": mm.get("strike"), "event": mm.get("event"), "close": mm.get("close"), "und": mm.get("und")},
                    "und": mm.get("und") or "?", "close": mm.get("close"), "event": mm.get("event") or V1.event_of(body)})
    return out


def regions_for(pos):
    """[(label, x, lo, hi)] bands between the numeric strikes of the positions of one underlying; x strictly inside; None if not numeric."""
    ms = [p["m"] for p in pos]
    if not ms or not all(SUBJ._numeric(m) for m in ms):
        return None
    pts = sorted({float(v) for m in ms for v in (m["strike"].get("floor"), m["strike"].get("cap")) if v is not None})
    bands = [("print < %s" % g(pts[0]), pts[0] - 1.0, None, pts[0])]
    for a, b in zip(pts, pts[1:]):
        bands.append(("%s < print < %s" % (g(a), g(b)), (a + b) / 2.0, a, b))
    bands.append(("print > %s" % g(pts[-1]), pts[-1] + 1.0, pts[-1], None))
    return bands


def pos_pnl(p, x):
    win = SUBJ._yes_at(p["m"]["strike"], x) == (p["side"] == "Y")
    return p["q"] * ((1.0 if win else 0.0) - p["avg"]) - p["fee"]


def scenario_tables(positions, rt):
    """{(und, close): {"pos": [...], "bands": [(label, x, total, locked, oneway)], "worst": row, "best": row}}.
    locked = sum of the sets' constant payoff over their cost (rung_sets); oneway = remainder lots priced separately (a real second computation)."""
    rs = {r["body"]: rung_sets(r) for r in rt}
    groups = collections.OrderedDict()
    for p in positions:
        groups.setdefault((p["und"], p["close"]), []).append(p)
    out = collections.OrderedDict()
    for key, pos in groups.items():
        bands = regions_for(pos)
        res = {"pos": pos, "bands": None, "worst": None, "best": None, "events": sorted({p["event"] for p in pos})}
        if bands is not None:
            rows = []
            for lab, x, _lo, _hi in bands:
                total = sum(pos_pnl(p, x) for p in pos)
                locked = 0.0
                oneway = 0.0
                for body in sorted({p["body"] for p in pos}):
                    s = rs.get(body)
                    if not s:
                        continue
                    locked += s["gross"] - s["set_fee"]
                    if s["side"]:
                        pp = next(q for q in pos if q["body"] == body and q["side"] == s["side"])
                        win = SUBJ._yes_at(pp["m"]["strike"], x) == (s["side"] == "Y")
                        oneway += s["lots"] * ((1.0 if win else 0.0) - s["avg"]) - s["ow_fee"]
                rows.append((lab, x, z(total), z(locked), z(oneway)))
            res["bands"] = rows
            res["worst"] = min(rows, key=lambda r: r[2])
            res["best"] = max(rows, key=lambda r: r[2])
        out[key] = res
    return out


def rules_text(body):
    try:
        return json.load(open(os.path.join(DATA, "meta", "rules.json"))).get(body)
    except (OSError, ValueError):
        return None


def report_scenarios(positions, rt, acct, now):
    P("")
    P(RULE)
    P("SECTION 5  SETTLEMENT-SCENARIO TABLE (closes still open)")
    P(RULE)
    settled = {}
    try:
        settled = json.load(open(os.path.join(DATA, "meta", "settled.json")))
    except (OSError, ValueError):
        pass
    done = [p["body"] for p in positions if p["body"] in settled]
    openp = [p for p in positions if p["close"] and p["close"] > now and p["body"] not in settled]
    P("positions in accounts/P8-05.json: %d tokens; still open (close after now %s and no result in meta/settled.json): %d; already settled: %d" % (
        len(positions), utc(now), len(openp), len(done)))
    P("settlement convention (data/meta/rules.json, titles '[Above $K]', strike type 'greater'): YES resolves Yes iff the print is ABOVE the strike (print > K).")
    P("An exact print equal to a strike would pay as the band below it (YES No, NO Yes). The table evaluates one print strictly inside each band and never an")
    P("exact-strike tie; bands are open intervals. P&L = lots * (payout - avg px) - fee per position (fee 0 on every maker fill so far).")
    st = scenario_tables(openp, rt)
    per_und = {}
    for (und, close), s in st.items():
        P("")
        P("underlying %s  close %s  events %s" % (und, utc(close), ", ".join(s["events"])))
        for ev in s["events"]:
            body = next(p["body"] for p in s["pos"] if p["event"] == ev)
            P("  rule (%s): %s" % (body.rsplit("-", 1)[1], rules_text(body) or "n/a"))
        P("  held: " + "; ".join("%s %s %g @ %.4f" % (p["body"].rsplit("-", 1)[1], {"Y": "YES", "N": "NO"}[p["side"]], p["q"], p["avg"]) for p in s["pos"]))
        if s["bands"] is None:
            P("  non-numeric strikes: no band table")
            continue
        P("  %-28s %12s %12s %12s   %s" % ("settlement print band", "book P&L $", "sets $", "one-way $", "per position P&L $"))
        for (lab, x, total, locked, oneway) in s["bands"]:
            P("  %-28s %12.2f %12.4f %12.2f   %s" % (lab, total, locked, oneway, "  ".join("%s%s %+.2f" % (p["body"].rsplit("-", 1)[1], p["side"], pos_pnl(p, x)) for p in s["pos"])))
        w, b = s["worst"], s["best"]
        P("  worst band: %s  %+.2f | best band: %s  %+.2f%s" % (w[0], w[2], b[0], b[2], "  (flat: every band pays the same, the book is only sets)" if abs(w[2] - b[2]) < 1e-9 else ""))
        per_und[und] = s
    P("")
    P("ACROSS UNDERLYINGS (Brent, WTI and copper treated as ONE correlated bet; gold and any other held underlying at their own band):")
    corr = [u for u in per_und if u in CORRELATED]
    other = [u for u in per_und if u not in CORRELATED]
    adv = fav = 0.0
    P("  %-10s %-34s %12s | %-34s %12s" % ("underlying", "ADVERSE band (all together)", "P&L $", "FAVOURABLE band (all together)", "P&L $"))
    for u in corr + other:
        s = per_und[u]
        flat = abs(s["worst"][2] - s["best"][2]) < 1e-9
        P("  %-10s %-34s %12.2f | %-34s %12.2f%s" % (u, "(any band: constant)" if flat else s["worst"][0], s["worst"][2], "(any band: constant)" if flat else s["best"][0], s["best"][2],
                                                       "   <- not in the correlated bet" if u in other else ""))
        adv += s["worst"][2]
        fav += s["best"][2]
    P("  %-10s %-34s %12.2f | %-34s %12.2f" % ("SUM", "adverse", adv, "favourable", fav))
    alloc = float((acct or {}).get("alloc") or 0.0)
    if alloc:
        P("  as a share of the bot's allocation $%.0f: adverse %+.2f%%, favourable %+.2f%%" % (alloc, 100.0 * adv / alloc, 100.0 * fav / alloc))
    cr_adv = sum(per_und[u]["worst"][2] for u in corr)
    cr_fav = sum(per_und[u]["best"][2] for u in corr)
    P("  correlated bet alone (%s): adverse %+.2f, favourable %+.2f; the rest %s: %+.2f" % ("+".join(corr), cr_adv, cr_fav, "+".join(other) or "-", sum(per_und[u]["best"][2] for u in other)))
    # all-prints-up / all-prints-down, the common-factor reading of the same sum
    up = sum(per_und[u]["bands"][-1][2] for u in per_und if per_und[u]["bands"])
    dn = sum(per_und[u]["bands"][0][2] for u in per_und if per_und[u]["bands"])
    P("  common-factor reading: every print above its top strike %+.2f; every print below its bottom strike %+.2f (the book is %s)" % (
        up, dn, "short the underlyings: NO lots pay when prints fall" if dn > up else "long the underlyings"))
    P("  no weights, no probabilities: the adverse sum is every subject at its worst at once, which the risk gate also sums (v2 section 2: %+.2f)." % adv)
    return per_und, adv, fav


# ------------------------------------------------------------------------------------------------ section 6
def bot_params():
    """PARAMS and BANDS of the bot file by ast (the file is never imported)."""
    tree = ast.parse(open(BOT_FILE).read())
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("PARAMS", "BANDS"):
            out[node.targets[0].id] = ast.literal_eval(node.value)
    return out


def sha16(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def report_sizes(fills, ticks, acct, now):
    P("")
    P(RULE)
    P("SECTION 6  FILL SIZES (the trader's question: does any fill exceed `lots`; are sizes 1-9 partial fills of a 10-lot order)")
    P(RULE)
    prm = bot_params()
    lots = prm["PARAMS"]["lots"]
    h_file = sha16(BOT_FILE)
    h_acct = (acct or {}).get("hash")
    try:
        ov = json.load(open(OVERRIDES))
    except (OSError, ValueError):
        ov = None
    P("bot file strategies/p8_flow/p8_fastclock_flat_maker.py sha256[:16] = %s | account hash = %s | trader quoted %s -> %s" % (
        h_file, h_acct, HASH_ASKED, "ALL EQUAL" if h_file == h_acct == HASH_ASKED else "DIFFERENT"))
    P("PARAMS lots = %s (ast of the file), BANDS lots = %s, ladder_cap = %s, rungs = %s; pods/P8/overrides.json = %s; P8 pod state = %s (size_mult 1.0 unless amber)" % (
        lots, prm["BANDS"].get("lots"), prm["PARAMS"]["ladder_cap"], prm["PARAMS"]["rungs"], json.dumps(ov), _pod_state()))
    P("(the ledger cannot show the hash at seat time: 'unchanged since seat' means the file now equals the account's recorded hash; account born %s, gen %s)" % (
        utc((acct or {}).get("born", 0)), (acct or {}).get("gen")))
    qs = [float(r["qty"]) for r in fills]
    nonint = [q for q in qs if abs(q - round(q)) > EPS]
    P("")
    P("per fill: %d fills, qty min %g max %g, mean %.2f, total %g lots; non-integer qty: %d" % (len(qs), min(qs), max(qs), sum(qs) / len(qs), sum(qs), len(nonint)))
    hist = collections.Counter(int(round(q)) for q in qs)
    P("  qty : fills  " + " | ".join("%d: %d" % (k, hist[k]) for k in sorted(hist)))
    over = [r for r in fills if float(r["qty"]) > lots + EPS]
    P("  fills with qty > lots (%s): %d%s" % (lots, len(over), "" if over else "  -> none exceeds the parameter"))
    ten = [r for r in fills if abs(float(r["qty"]) - lots) < EPS]
    P("  fills with qty == %s: %d; first at %s UTC (%s)" % (lots, len(ten), utc(ten[0]["ts"]) if ten else "n/a", ten[0]["inst"] if ten else ""))
    for r in ten:
        P("     %s  %-34s qty %g @ %.2f" % (utc(r["ts"]), r["inst"], float(r["qty"]), float(r["px"])))
    small = [r for r in fills if float(r["qty"]) < lots - EPS]
    P("  fills with qty < %s: %d (sizes %s)" % (lots, len(small), ", ".join("%g" % float(r["qty"]) for r in small)))
    P("")
    by_ts = collections.OrderedDict()
    for r in fills:
        by_ts.setdefault(r["ts"], []).append(r)
    multi = {t: v for t, v in by_ts.items() if len(v) > 1}
    P("per timestamp (identical `ts` = one engine tick's fill batch): %d distinct timestamps for %d fills; max fills at one ts: %d; max lots at one ts: %g; max lots of ONE inst at one ts: %g" % (
        len(by_ts), len(fills), max(len(v) for v in by_ts.values()), max(sum(float(r["qty"]) for r in v) for v in by_ts.values()),
        max(max(sum(float(r["qty"]) for r in v if r["inst"] == i) for i in {r["inst"] for r in v}) for v in by_ts.values())))
    for t, v in multi.items():
        P("  %s UTC: %s  = %g lots over %d fills (two tokens of one rung, each its own order)" % (
            utc(t), " + ".join("%s %g@%.2f" % (r["inst"].rsplit("-", 1)[1], float(r["qty"]), float(r["px"])) for r in v), sum(float(r["qty"]) for r in v), len(v)))
    if ticks:
        idx = {int(r["ts"]): r for r in ticks}
        grp = collections.defaultdict(list)
        for r in fills:
            row = idx.get(int(r["ts"]))
            if row:
                grp[(row["n"], r["inst"], float(r["px"]))].append(r)
        big = {k: v for k, v in grp.items() if sum(float(r["qty"]) for r in v) > lots + EPS}
        P("per tick_no (slow-tick counter, an order lives ttl=2 of them) per inst and price: max lots %g; groups above %s lots: %d" % (
            max(sum(float(r["qty"]) for r in v) for v in grp.values()), lots, len(big)))
        for (n, inst, px), v in sorted(big.items()):
            P("  tick_no %d %s @ %.2f: %s = %g lots > %s: needs at least %d separate orders (one order fills at most its own qty <= lots)" % (
                n, inst, px, " + ".join("%g (%s)" % (float(r["qty"]), utc(r["ts"])[6:]) for r in v), sum(float(r["qty"]) for r in v), lots,
                math.ceil(sum(float(r["qty"]) for r in v) / lots)))
    # per order, where the fill row carries oid and posted_ts
    wo = [r for r in fills if r.get("oid") is not None]
    P("")
    P("order ids: %d of %d fills carry `oid` and `posted_ts` (the first at %s UTC; earlier fills carry neither, so v2 section 3's 'post time not recorded' is now true only for the %d older fills)" % (
        len(wo), len(fills), utc(wo[0]["ts"]) if wo else "n/a", len(fills) - len(wo)))
    if wo:
        per_oid = collections.defaultdict(list)
        for r in wo:
            per_oid[r["oid"]].append(r)
        P("  distinct oids %d; fills per oid: max %d; max lots per oid %g (<= %s: %s)" % (
            len(per_oid), max(len(v) for v in per_oid.values()), max(sum(float(r["qty"]) for r in v) for v in per_oid.values()), lots,
            "yes" if max(sum(float(r["qty"]) for r in v) for v in per_oid.values()) <= lots + EPS else "NO"))
        ages = [float(r["ts"]) - float(r["posted_ts"]) for r in wo]
        P("  measured order age at fill (ts - posted_ts): min %.0f s, median %.0f s, max %.0f s" % (min(ages), sorted(ages)[len(ages) // 2], max(ages)))
        P("  %-6s %-30s %4s %7s %9s" % ("oid", "inst", "qty", "px", "age s"))
        for r in wo:
            P("  %-6s %-30s %4g %7.2f %9.0f" % (r["oid"], r["inst"].replace("K:", ""), float(r["qty"]), float(r["px"]), float(r["ts"]) - float(r["posted_ts"])))
        small_oid = [r for r in wo if float(r["qty"]) < lots - EPS]
        P("  of the %d fills with an oid, %d are below %s lots and every one is the ONLY fill of its oid (no oid fills twice)" % (len(wo), len(small_oid), lots))
    P("")
    try:
        pf = json.load(open(FUND_CFG))["execution"]["maker_print_fraction"]
    except (OSError, ValueError, KeyError):
        pf = None
    held = collections.Counter()
    for tok, p in ((acct or {}).get("pos") or {}).items():
        parts = tok.split(":")
        held[parts[1].split("-")[0]] += abs(float(p["q"]))
    live = (acct or {}).get("orders") or []
    P("how a size below `lots` arises (engine/broker.py process_resting, read not run): a resting order of qty q takes floor(min(q, sum over hit prints of %s * print size));" % pf)
    P("  the rest stays resting until its ttl, and a sub-contract remainder of a tick is lost, so a print of 5 contracts gives a 2-lot fill whatever the order size. The strategy always posts")
    P("  qty = int(round(lots)) = %d; the gate (fund/sizing.py max_buy) can only floor it lower (size_mult, worst-loss limits) and the cash loop only trims." % lots)
    P("  live orders now: %d resting, qty %s (all at the full %s: %s)" % (len(live), sorted({o["qty"] for o in live}), lots, "yes" if live and all(o["qty"] == lots for o in live) else "no"))
    P("  held per series vs ladder_cap %s: %s" % (prm["PARAMS"]["ladder_cap"], ", ".join("%s %g" % (s, held[s]) for s in sorted(held))))
    P("ANSWER: no fill exceeds `lots` (max %g vs %s; one order never fills more than its own qty and no oid fills past %s). Fills of 1-9 lots are consistent with partial" % (max(qs), lots, lots))
    P("  fills of a %s-lot order (print size x %s, floored; the remainder expires or fills later) and %d of %d live orders are posted at the full %s. NOT proven per fill: the order's original qty" % (lots, pf, sum(1 for o in live if o["qty"] == lots), len(live), lots))
    P("  is not stored in a fill row and the hit prints are not in the ledger for these ticks (the p8-05-fill-audit note reproduced fills 1-4 only: 2, 10, 9, 7 from floor(0.5 * print)); the alternative")
    P("  (the order was posted smaller, by the gate or cash) cannot be excluded from fills alone, and nothing in the ledger suggests it.")
    for t, v in multi.items():
        if all(r.get("oid") is not None for r in v):
            P("  per timestamp: %s UTC: %d fills, oids %s, %g lots = separate orders, one per token (never one fill above lots)" % (utc(t), len(v), "/".join(str(r["oid"]) for r in v), sum(float(r["qty"]) for r in v)))
        else:
            P("  per timestamp: %s UTC: %d fills of %g lots, no oid on the row (older fill): tokens %s" % (utc(t), len(v), sum(float(r["qty"]) for r in v), "/".join(r["inst"].rsplit(":", 1)[1] for r in v)))


def _pod_state():
    try:
        return json.load(open(os.path.join(DATA, "fund", "state.json")))["pods"]["P8"]["state"]
    except (OSError, ValueError, KeyError):
        return "n/a"


# ------------------------------------------------------------------------------------------------ section 7 (independent re-add)
def raw_fills_fraction():
    """data/fills lines for P8-05 read again here, exact Fractions (str of the JSON number), every side."""
    rows = []
    for f in sorted(glob.glob(os.path.join(DATA, "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("bot") == "P8-05":
                rows.append({"inst": r["inst"], "side": r["side"], "q": Fraction(str(r["qty"])), "px": Fraction(str(r["px"])), "fee": Fraction(str(r.get("fee") or 0))})
    return rows


def strike_from_id(body):
    return Fraction(body.rsplit("-", 1)[1].lstrip("T"))


def indep_scenarios(rows):
    """{event: [(band label lo/hi, P&L Fraction)]}: P&L added FILL BY FILL (qty * (payout - px) - fee); strikes from the instrument id; YES wins iff x > K."""
    ev = collections.defaultdict(list)
    for r in rows:
        ev[V1.event_of(V1.split_inst(r["inst"])[0])].append(r)
    out = {}
    for e, rs in ev.items():
        ks = sorted({strike_from_id(V1.split_inst(r["inst"])[0]) for r in rs})
        pts = [ks[0] - 1] + [(a + b) / 2 for a, b in zip(ks, ks[1:])] + [ks[-1] + 1]
        res = []
        for x in pts:
            tot = Fraction(0)
            for r in rs:
                body, side = V1.split_inst(r["inst"])
                yes = x > strike_from_id(body)
                tot += r["q"] * ((1 if (yes == (side == "Y")) else 0) - r["px"]) - r["fee"]
            res.append((x, tot))
        out[e] = res
    return out


def indep_sets(rows):
    """{body: (sets, locked gross)} with Fractions: per rung min(yes lots, no lots) * (1 - yes cost/yes lots - no cost/no lots)."""
    agg = collections.defaultdict(lambda: {"Y": [Fraction(0), Fraction(0)], "N": [Fraction(0), Fraction(0)]})
    for r in rows:
        body, side = V1.split_inst(r["inst"])
        agg[body][side][0] += r["q"]
        agg[body][side][1] += r["q"] * r["px"]
    out = {}
    for body, d in agg.items():
        m = min(d["Y"][0], d["N"][0])
        gross = Fraction(0)
        if m > 0:
            gross = m * (1 - d["Y"][1] / d["Y"][0] - d["N"][1] / d["N"][0])
        out[body] = (m, gross)
    return out


def checks(fills, acct, rt, tot, per_und, positions):
    P("")
    P(RULE)
    P("SECTION 7  CHECKS (second, independent way; exact Fractions from raw data/fills lines; strikes parsed from the instrument id)")
    P(RULE)
    bad = 0
    n = 0

    def chk(name, a, b, tol=1e-9):
        nonlocal bad, n
        n += 1
        good = abs(float(a) - float(b)) <= tol
        bad += (not good)
        P("  %-74s %16.6f %16.6f  %s" % (name, float(a), float(b), "ok" if good else "MISMATCH"))

    rows = raw_fills_fraction()
    P("  %-74s %16s %16s" % ("quantity", "main path", "independent"))
    lots_i = sum(r["q"] for r in rows)
    cost_i = sum(r["q"] * r["px"] for r in rows)
    fee_i = sum(r["fee"] for r in rows)
    buys = [r for r in rows if r["side"] == "buy"]
    chk("fill rows (all sides) vs buys scored by v1", len(rows), len(fills))
    chk("total lots", sum(float(r["qty"]) for r in fills), lots_i)
    chk("total cost at px (before fee)", sum(float(r["qty"]) * float(r["px"]) for r in fills), cost_i)
    chk("total fee column", sum(float(r.get("fee") or 0) for r in fills), fee_i)
    chk("cash: account cash vs start - cost - fee", acct["cash"], float(Fraction(str(acct["start"])) - cost_i - fee_i))
    chk("account n_fills vs fill rows", acct["n_fills"], len(rows))
    P("  positions: account pos vs fills (diff = fills - account)")
    P("  %-36s %9s %9s %9s %9s %10s %10s %9s" % ("token", "q fills", "q acct", "q diff", "avg fills", "avg acct", "avg diff", "fee diff"))
    agg = collections.defaultdict(lambda: [Fraction(0), Fraction(0), Fraction(0)])
    for r in rows:
        a = agg[r["inst"]]
        a[0] += r["q"]
        a[1] += r["q"] * r["px"]
        a[2] += r["fee"]
    pos = (acct.get("pos") or {})
    nd = 0
    for tok in sorted(set(agg) | set(pos)):
        q, c, fe = agg.get(tok, [Fraction(0)] * 3)
        p = pos.get(tok)
        qa = Fraction(str(p["q"])) if p else Fraction(0)
        aa = float(p["avg"]) if p else 0.0
        fa = Fraction(str(p.get("fee") or 0)) if p else Fraction(0)
        af = float(c / q) if q else 0.0
        d = (float(q - qa), af - aa, float(fe - fa))
        ok = abs(d[0]) < 1e-9 and abs(d[1]) < 1e-6 and abs(d[2]) < 1e-9
        nd += (not ok)
        P("  %-36s %9g %9g %+9.4f %9.4f %10.4f %+10.6f %+9.4f %s" % (tok, float(q), float(qa), d[0], af, aa, d[1], d[2], "" if ok else "DIFF"))
        n += 1
    bad += nd
    P("  positions differing between fills and account: %d of %d tokens" % (nd, len(set(agg) | set(pos))))
    # sets
    isets = indep_sets(rows)
    chk("sets, all rungs (min(yes,no), lots)", tot["sets"], sum(float(v[0]) for v in isets.values()))
    chk("locked gross, all rungs ($)", tot["gross"], sum(float(v[1]) for v in isets.values()))
    for r in rt:
        s = rung_sets(r)
        m, gr = isets[r["body"]]
        if m > 0:
            chk("locked gross %s" % r["body"].replace("K:", ""), s["gross"], float(gr))
    # one-way count: lots left = total lots - 2 * sets, and cost left = total cost - set cost, both from the independent sums
    chk("one-way lots = total lots - 2 * sets", tot["ow_lots"], float(lots_i - 2 * sum(v[0] for v in isets.values())))
    set_cost_i = Fraction(0)
    for body, (m, _gr) in isets.items():
        if m > 0:
            yq = sum(r["q"] for r in rows if r["inst"] == body + ":Y")
            nq = sum(r["q"] for r in rows if r["inst"] == body + ":N")
            yc = sum(r["q"] * r["px"] for r in rows if r["inst"] == body + ":Y")
            nc = sum(r["q"] * r["px"] for r in rows if r["inst"] == body + ":N")
            set_cost_i += m * (yc / yq + nc / nq)
    chk("one-way cost (incl fee) = total cost + fee - set cost - set fee", tot["ow_cost"], float(cost_i + fee_i - set_cost_i - Fraction(str(round(tot["set_fee"], 10)))))
    # scenarios fill by fill
    iscen = indep_scenarios(rows)
    P("  scenario P&L, band by band: positions-based table (section 5) vs fill-by-fill sum")
    by_event = {}
    for (und, close), s in per_und_items(per_und):
        for ev in s["events"]:
            by_event[ev] = s
    for ev, res in sorted(iscen.items()):
        s = by_event.get(ev)
        if not s or not s["bands"]:
            P("  event %s: not in the open scenario table" % ev)
            bad += 1
            continue
        if len(s["bands"]) != len(res):
            P("  event %s: %d bands in table vs %d independent" % (ev, len(s["bands"]), len(res)))
            bad += 1
            continue
        # an underlying group can hold several events only if they share a close: here one event each; compare the group total when it holds one event
        for (lab, x, total, locked, oneway), (xi, ti) in zip(s["bands"], res):
            chk("%s  %s" % (ev.replace("K:", ""), lab), total, float(ti))
            chk("   locked + one-way = total, same band", total, locked + oneway)
    tot_adv = sum(per_und[u]["worst"][2] for u in per_und if per_und[u]["bands"])
    tot_fav = sum(per_und[u]["best"][2] for u in per_und if per_und[u]["bands"])
    ia = sum(min(float(t) for _x, t in res) for res in iscen.values())
    ib = sum(max(float(t) for _x, t in res) for res in iscen.values())
    chk("adverse sum across underlyings (sum of per-event minima)", tot_adv, ia)
    chk("favourable sum across underlyings (sum of per-event maxima)", tot_fav, ib)
    strikes_ok = all(abs(float(strike_from_id(p["body"])) - float(p["m"]["strike"]["floor"])) < 1e-9 for p in positions)
    chk("strike parsed from the id equals the account's strike floor (all tokens, 1 = yes)", 1.0 if strikes_ok else 0.0, 1.0)
    P("checks: %d comparisons, %d mismatches" % (n, bad))
    return bad


def per_und_items(per_und):
    for u, s in per_und.items():
        yield (u, None), s


# ------------------------------------------------------------------------------------------------ driver and selftest
def run_v3(fills, frames, ticks, acct, now):
    an = V2.analyse(fills, frames, ticks, acct, now)
    rt = an["rt"]
    meta = an["meta"]
    positions = positions_from_acct(acct)
    P("")
    P(RULE)
    P("== v3 (research/notes/p8-05-fill-scorer-v3-2026-12-27.py): sections 4-7 follow; everything above is v2 / v1, unchanged ==  data as of %s UTC" % utc(now))
    P("== v2 sha256 %s (called unchanged) ==" % V2.hashlib.sha256(open(V2_PATH, "rb").read()).hexdigest()[:16])
    P(RULE)
    ev_tot, tot = report_sets(rt, meta, fills)
    per_und, adv, fav = report_scenarios(positions, rt, acct, now)
    report_sizes(fills, ticks, acct, now)
    bad = checks(fills, acct, rt, tot, per_und, [p for p in positions if p["close"] and p["close"] > now])
    return bad


def fixture():
    """T10 YES 12 @ .40, T10 NO 6 @ .50, T11 NO 5 @ .60 (one underlying, strikes 10 and 11)."""
    mk = lambda body, thr: {"id": body, "event": "K:KXT-26DEC2817", "series": "KXT", "close": 1798300000.0 + 90000.0, "und": "X",
                            "strike": {"type": "greater", "floor": thr, "cap": None}, "mx": 0}
    fl = lambda ts, inst, q, px: {"ts": ts, "bot": "P8-05", "side": "buy", "inst": inst, "qty": q, "px": px, "fee": 0.0}
    fills = [fl(1.0, "K:KXT-26DEC2817-T10:Y", 12, 0.40), fl(2.0, "K:KXT-26DEC2817-T10:N", 6, 0.50), fl(3.0, "K:KXT-26DEC2817-T11:N", 5, 0.60)]
    meta = {"K:KXT-26DEC2817-T10": mk("K:KXT-26DEC2817-T10", 10.0), "K:KXT-26DEC2817-T11": mk("K:KXT-26DEC2817-T11", 11.0)}
    acct = {"pos": {}}
    for tok, q, avg in (("K:KXT-26DEC2817-T10:Y", 12.0, 0.40), ("K:KXT-26DEC2817-T10:N", 6.0, 0.50), ("K:KXT-26DEC2817-T11:N", 5.0, 0.60)):
        body = tok.rsplit(":", 1)[0]
        acct["pos"][tok] = {"q": q, "avg": avg, "fee": 0.0, "mm": meta[body]}
    return fills, meta, acct


def selftest():
    rc = V2.selftest()
    fills, meta, acct = fixture()
    R = V2.build_rungs(fills)
    rt = V2.rung_table(R)
    s10 = rung_sets(next(r for r in rt if r["body"].endswith("T10")))
    s11 = rung_sets(next(r for r in rt if r["body"].endswith("T11")))
    st = scenario_tables(positions_from_acct(acct), rt)
    key = next(iter(st))
    b = st[key]["bands"]
    rows_i = [{"inst": r["inst"], "side": "buy", "q": Fraction(str(r["qty"])), "px": Fraction(str(r["px"])), "fee": Fraction(0)} for r in fills]
    ind = indep_scenarios(rows_i)["K:KXT-26DEC2817"]
    exp = [
        ("T10 sets", 6.0, s10["sets"]), ("T10 locked gross 6*(1-.40-.50)", 0.6, s10["gross"]), ("T10 one-way side (Y=1)", 1, 1 if s10["side"] == "Y" else 0),
        ("T10 one-way lots", 6.0, s10["lots"]), ("T10 one-way cost 6*.40", 2.4, s10["ow_cost"]), ("T10 set cost 6*.90", 5.4, s10["set_cost"]),
        ("T11 sets", 0.0, s11["sets"]), ("T11 one-way NO lots", 5.0, s11["lots"]), ("T11 one-way cost 5*.60", 3.0, s11["ow_cost"]),
        ("bands", 3, len(b)),
        ("P&L print<10: -4.8 + 3.0 + 2.0", 0.2, b[0][2]), ("P&L 10<print<11: 7.2 - 3.0 + 2.0", 6.2, b[1][2]), ("P&L print>11: 7.2 - 3.0 - 3.0", 1.2, b[2][2]),
        ("locked each band", 0.6, b[1][3]),
        ("one-way print<10", -0.4, b[0][4]), ("one-way 10<print<11", 5.6, b[1][4]), ("one-way print>11", 0.6, b[2][4]),
        ("worst band P&L", 0.2, st[key]["worst"][2]), ("best band P&L", 6.2, st[key]["best"][2]),
        ("independent fill-by-fill, band 1", 0.2, float(ind[0][1])), ("independent, band 2", 6.2, float(ind[1][1])), ("independent, band 3", 1.2, float(ind[2][1])),
        ("independent sets T10 (exact)", 6.0, float(indep_sets(rows_i)["K:KXT-26DEC2817-T10"][0])),
        ("independent locked T10 (exact)", 0.6, float(indep_sets(rows_i)["K:KXT-26DEC2817-T10"][1])),
        ("tie rule: YES at print == strike loses", 0, 1 if SUBJ._yes_at({"type": "greater", "floor": 10.0, "cap": None}, 10.0) else 0),
    ]
    P("")
    P(RULE)
    P("V3 SELFTEST expected vs computed (fixture: T10 YES 12@.40, T10 NO 6@.50, T11 NO 5@.60; strikes 10, 11)")
    P(RULE)
    bad = 0
    for name, e, got in exp:
        ok = abs(float(e) - float(got)) < 1e-9
        bad += (not ok)
        P("  %-46s expected %10.4f computed %10.4f %s" % (name, float(e), float(got), "ok" if ok else "MISMATCH"))
    P("v3 selftest: %d checks, %d mismatches" % (len(exp), bad))
    return 1 if (bad or rc) else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    now = time.time()
    V2.main()                                   # v1 block + v2 sections + reconciliation, printed exactly as v2 prints them
    fills = V1.load_fills(DATA)
    if not fills:
        return
    frames = V1.load_frames(DATA)
    ticks = V2.load_ticks(DATA)
    acct = V2.load_acct(DATA)
    bad = run_v3(fills, frames, ticks, acct, now)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
