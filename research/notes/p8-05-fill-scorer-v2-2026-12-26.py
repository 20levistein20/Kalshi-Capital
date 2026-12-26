"""P8-05 fill scorer v2: the frozen v1 scorer plus three sections the desk traders asked for. Quant P8, 2026-12-26.
Read-only on data/, fund/ and the repo. stdlib only, run as `python3 -I research/notes/p8-05-fill-scorer-v2-2026-12-26.py [--selftest]`
from the repo root (v1 reads the relative path data/).

v1 (research/notes/p8-05-fill-scorer-2026-12-26.py) is loaded by importlib and called unchanged: load_fills, load_frames, score, show.
Its block is printed first and byte for byte as v1 prints it, so every v1 number (fills, lots, events, cell_fills, wide_fills,
narrow_fills, clusters, unmarked, no_book, mid markout and CI, bid markout, bid-marked P&L, rule statuses) is v1's own. No registered
constant or rule of v1 is touched; v2 adds sections and never changes a verdict rule.

SECTION 1  SUBJECTS. Two counts. (a) desk subject = (event, held side), event as v1 defines it. (b) subject group = what the risk gate
  sees: fund/subjects.py subject_key(m), loaded read-only by importlib. For a commodity ladder rung (market with an underlying `und`, a
  numeric strike and a close) the key is U:<und>@<close>, so every rung and both sides of one close are ONE subject (U:WTI@1798500600
  holds the T80.49, T80.99 and T81.49 rungs; U:BRENT@1798495200 holds T88 and T88.50). fund/sizing.py then limits worst_loss() per
  subject-group (1.5% of pod capital, 0.30 of room) and fund-wide (3% of AUM); worst_loss() enumerates the real line at every strike
  breakpoint, so YES at a low strike and NO at a high strike are netted by the gate, not added. The number of independent subjects
  (groups) is the true n of the verdict; fills and v1's (event, frame) clusters are not.
SECTION 2  PAIRS AND NET RESIDUAL. Per rung (market id) holding both YES and NO lots: matched = min(yes_lots, no_lots); locked $ =
  matched * (1 - yes_avg_px - no_avg_px) - the matched lots' share of the fills' `fee` column (the column is used, not assumed 0), with
  lot-weighted average prices of all fills of that side on the rung (the spec's formula). The same pair is also shown with the FIRST
  `matched` lots of each side (FIFO), which is how the desk book counted T80.49; the two differ when a side has several prices. Net
  payoff by subject group: the payoff of every position in each interval between the group's strikes (and at the strikes themselves,
  as the gate does), cost incl. fees subtracted; split into the locked part (every matched pair pays exactly $1 per matched lot) and the
  residual; cross-checked against fund.subjects.worst_loss. Markout stats: v1's own score() re-run on (a) all fills = the v1 block,
  (b) fills with the matched lots removed pro rata per side (consistent with the average-price pair), (c) removed FIFO, (d) the matched
  lots alone. Removal scales each fill's qty (fractional lots are fine for v1.score, which does float(qty)).
SECTION 3  ORDER AGE. What the ledger records: fills (data/fills) carry NO order id and NO post time; data/accounts/P8-05.json 'orders'
  holds only orders still resting (a filled or expired order is deleted; a partial fill overwrites the order's `ts` with the print
  time); `mem` holds only the flat counters. So the post time of the order that filled is NOT recorded. v2 does not guess it; it bounds it
  from the engine rules (read-only: engine/broker.py, engine/runner.py, strategies/p8_flow/p8_fastclock_flat_maker.py) and from
  data/ticks.jsonl (one row per 2-minute tick: ts, n = tick_no, slow flag) and the 30-minute frames (frame ts == slow tick ts):
    * the bot posts with ttl=2 and the order's exp = tick_no + 2, where tick_no increments only on SLOW ticks (runner.py: n + 1 if
      is_slow), so an order posted in slow period p is dropped at the start of slow tick p+2 (broker.process_resting, before fills).
      A fill at tick (n_fill) therefore comes from an order posted in slow period n_fill-1 or n_fill: the post tick is at or after the slow
      tick of n_fill-1 (this is checked against the live resting orders: exp - tick_no(ts) must be 2).
    * process_resting runs before the strategy, so the post is at a tick strictly before the fill tick: age >= one tick (about 2 min).
    * the bot quotes bid + 1 tick (Y: yb, N: nb) on rungs whose YES spread is >= 4 ticks (min_spread_ticks) and cancels any resting
      order whose price is no longer the wanted price. At a slow tick
      the strategy saw the book that is the frame. So a quote that was posted before a slow tick S (and the fill came after S) existed
      at S only if the frame at S shows bid + tick == the fill price; the same equality is required at the post tick when it is a slow
      tick. Those equalities are NECESSARY conditions (not sufficient), so they can only shrink the bound, never invent a post time.
  Output per fill: min age, max age (structural bound, and with the book-consistency conditions), frames spanned (slow ticks after the
  post up to the fill), and a candidate-continuation note (same inst, same price, lots <= the 10-lot order size: may be a second piece of
  one order; candidate only). Every age printed is a bound and is labelled so; no point estimate is printed.
Selftest: python3 -I ... --selftest scores a synthetic fixture (matched pair, two nested rungs of one event, three order-age cases) and
prints expected vs computed for each quantity; exit status 1 on any mismatch.
"""
import bisect
import datetime
import hashlib
import importlib.util
import json
import os
import sys
import time

sys.dont_write_bytecode = True          # never write __pycache__ next to v1 or fund/

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "data")
V1_PATH = os.path.join(HERE, "p8-05-fill-scorer-2026-12-26.py")
SUBJ_PATH = os.path.join(ROOT, "fund", "subjects.py")
ORDER_LOTS = 10          # copy of the bot's PARAMS lots (strategies/p8_flow/p8_fastclock_flat_maker.py): used only for the continuation note
MIN_SPREAD_TICKS = 4     # copy of PARAMS min_spread_ticks (pods/P8/overrides.json has no P8-05 entry): a rung under it is not quoted and its orders are cancelled
TTL_TICKS = 2            # copy of the ttl=2 in the bot's ctx.buy(...); verified against the live orders by check_ttl()
EPS = 1e-6


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V1 = _load("p8_05_fill_scorer_v1", V1_PATH)
SUBJ = _load("kc_fund_subjects_readonly", SUBJ_PATH)


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%M:%S")


def f2(x, nd=2):
    return "n/a" if x is None else ("%+." + str(nd) + "f") % x


# ------------------------------------------------------------------------------------------------ loading
def load_ticks(root=DATA):
    rows = []
    p = os.path.join(root, "ticks.jsonl")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return sorted(rows, key=lambda r: r["ts"])


def load_acct(root=DATA):
    p = os.path.join(root, "accounts", V1.BOT + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def non_buy_rows(root=DATA):
    n = 0
    import glob
    for f in glob.glob(os.path.join(root, "fills", "*.jsonl")):
        for line in open(f):
            line = line.strip()
            if line:
                r = json.loads(line)
                if r.get("bot") == V1.BOT and r.get("side") != "buy":
                    n += 1
    return n


def market_meta(bodies, frames, acct):
    """Static fields of each rung from the latest frame holding it, else from the account position's `mm`."""
    meta = {}
    for _fts, ms in reversed(frames):
        for b in bodies:
            if b not in meta and b in ms:
                meta[b] = ms[b]
        if len(meta) == len(bodies):
            break
    for tok, p in ((acct or {}).get("pos") or {}).items():
        b = tok.rsplit(":", 1)[0]
        if b not in meta and p.get("mm"):
            meta[b] = p["mm"]
    return meta


def classify(fills, frames):
    """Per fill, the same row v1.score builds (book ticks at post, mark frame, markouts) so the scored set can be named per fill."""
    out = []
    for r in fills:
        body, side = V1.split_inst(r["inst"])
        mk = V1.first_after(frames, r["ts"] + V1.MARK_LAG_S)
        bk = V1.last_at_or_before(frames, r["ts"] + V1.BOOK_LAG_S)
        ticks = None
        if bk and body in bk[1]:
            m = bk[1][body]
            ticks = int(round((m["ya"] - m["yb"]) / float(m.get("tick") or 0.01)))
        mid_c = mark_ts = None
        if mk and body in mk[1]:
            mark_ts = mk[0]
            mid_c = 100.0 * (V1.held_mid(mk[1][body], side) - float(r["px"]))
        if ticks is None:
            cls = "no_book"
        elif mid_c is None:
            cls = "unmarked"
        elif V1.CELL[0] <= ticks <= V1.CELL[1]:
            cls = "cell"
        elif ticks > V1.CELL[1]:
            cls = "wide"
        else:
            cls = "narrow"
        out.append({"body": body, "side": side, "event": V1.event_of(body), "ticks": ticks, "mark_ts": mark_ts, "mid_c": mid_c, "cls": cls})
    return out


# ------------------------------------------------------------------------------------------------ section 1 and 2 core
def lots_cost(rows):
    lots = sum(float(r["qty"]) for r in rows)
    cost = sum(float(r["qty"]) * float(r["px"]) for r in rows)
    fee = sum(float(r.get("fee") or 0.0) for r in rows)
    return lots, cost, fee


def take_fifo(rows, m):
    """First m lots of the fills in time order: (lots, cost, fee) with a split fill's fee pro rata."""
    left, lots, cost, fee = m, 0.0, 0.0, 0.0
    for r in sorted(rows, key=lambda x: x["ts"]):
        if left <= 1e-12:
            break
        q = float(r["qty"])
        t = min(q, left)
        lots += t
        cost += t * float(r["px"])
        fee += float(r.get("fee") or 0.0) * t / q
        left -= t
    return lots, cost, fee


def build_rungs(fills):
    R = {}
    for r in fills:
        body, side = V1.split_inst(r["inst"])
        R.setdefault(body, {"Y": [], "N": []})[side].append(r)
    return R


def rung_table(R):
    """One row per rung: lots/avg per side, matched, locked $ (average-price and FIFO), residual."""
    out = []
    for body in sorted(R):
        yl, yc, yf = lots_cost(R[body]["Y"])
        nl, nc, nf = lots_cost(R[body]["N"])
        m = min(yl, nl)
        ya = yc / yl if yl else None
        na = nc / nl if nl else None
        row = {"body": body, "y_lots": yl, "n_lots": nl, "y_avg": ya, "n_avg": na, "y_fee": yf, "n_fee": nf, "matched": m,
               "locked": None, "locked_fifo": None, "pair_cost": 0.0, "pair_fee": 0.0, "res_y": yl - m, "res_n": nl - m,
               "res_cost": (yc + nc) - 0.0, "res_fee": yf + nf}
        if m > 0:
            fee_share = yf * m / yl + nf * m / nl
            row["locked"] = m * (1.0 - ya - na) - fee_share
            row["pair_cost"] = m * (ya + na)
            row["pair_fee"] = fee_share
            _, c1, f1 = take_fifo(R[body]["Y"], m)
            _, c2, f2_ = take_fifo(R[body]["N"], m)
            row["locked_fifo"] = m - c1 - c2 - f1 - f2_
            row["res_cost"] = (yc + nc) - row["pair_cost"]
            row["res_fee"] = (yf + nf) - fee_share
        out.append(row)
    return out


def yes_of(m, x):
    return SUBJ._yes_at(m["strike"], x)


def payoff(legs, x):
    return sum(q for m, side, q, _c in legs if yes_of(m, x) == (side == "Y"))


def regions(legs):
    """[(label, x)] intervals between the strikes of numeric legs, plus [(strike, x)] exact breakpoints; None if a leg is not numeric."""
    ms = [l[0] for l in legs]
    if not ms or not all(SUBJ._numeric(m) for m in ms):
        return None
    pts = sorted({float(v) for m in ms for v in (m["strike"].get("floor"), m["strike"].get("cap")) if v is not None})
    g = lambda v: ("%g" % v)
    iv = [("x < %s" % g(pts[0]), pts[0] - 1.0)]
    for a, b in zip(pts, pts[1:]):
        iv.append(("%s < x < %s" % (g(a), g(b)), (a + b) / 2.0))
    iv.append(("x > %s" % g(pts[-1]), pts[-1] + 1.0))
    return iv, [(g(p), p) for p in pts]


def subject_groups(R, meta):
    """{subject key: {"rungs": [bodies], "legs": [(market, side, lots, cost+fee)], "pairs": matched lots total}}"""
    G = {}
    for body in sorted(R):
        m = meta.get(body)
        key = SUBJ.subject_key(m) if m else "E:" + V1.event_of(body)
        g = G.setdefault(key, {"rungs": [], "legs": [], "matched": 0.0, "pair_cost": 0.0, "pair_fee": 0.0, "event": V1.event_of(body)})
        g["rungs"].append(body)
        for side in ("Y", "N"):
            lots, cost, fee = lots_cost(R[body][side])
            if lots > 0:
                g["legs"].append((m if m else {"id": body, "event": V1.event_of(body)}, side, lots, cost + fee))
    return G


def subject_payoffs(G, rt):
    """Per subject group: region table (net P&L, locked part, residual part), worst/best and the gate's worst_loss as a cross-check."""
    by_body = {r["body"]: r for r in rt}
    out = {}
    for key, g in G.items():
        legs = g["legs"]
        cost = sum(l[3] for l in legs)
        matched = sum(by_body[b]["matched"] for b in g["rungs"])
        pair_cost = sum(by_body[b]["pair_cost"] + by_body[b]["pair_fee"] for b in g["rungs"])
        locked = matched - pair_cost
        rg = regions(legs)
        res = {"cost": cost, "matched": matched, "locked": locked, "rows": None, "worst": None, "best": None,
               "gate_worst_loss": SUBJ.worst_loss(legs), "gate_min_payout": SUBJ.min_payout(legs)}
        if rg is not None:
            iv, bp = rg
            rows = []
            for lab, x in iv:
                pay = payoff(legs, x)
                rows.append((lab, pay, pay - cost, locked, (pay - cost) - locked))
            allp = [payoff(legs, x) for _l, x in iv] + [payoff(legs, x) for _l, x in bp]
            res["rows"] = rows
            res["worst"] = min(allp) - cost
            res["best"] = max(allp) - cost
        out[key] = res
    return out


def remove_matched(fills, rt, method):
    """Copy of the fills with the matched lots of every pair removed. method: 'prorata' or 'fifo'. Returns the list (qty may be fractional)."""
    matched = {r["body"]: r for r in rt}
    out = []
    left = {}
    for r in sorted(fills, key=lambda x: x["ts"]):
        body, side = V1.split_inst(r["inst"])
        t = matched.get(body)
        m = t["matched"] if t else 0.0
        if m <= 0:
            out.append(dict(r))
            continue
        q = float(r["qty"])
        tot = t["y_lots"] if side == "Y" else t["n_lots"]
        if method == "prorata":
            keep = q * (1.0 - m / tot)
        else:
            k = (body, side)
            left.setdefault(k, m)
            take = min(q, left[k])
            left[k] -= take
            keep = q - take
        if keep > 1e-9:
            d = dict(r)
            d["qty"] = keep
            d["fee"] = float(r.get("fee") or 0.0) * keep / q
            out.append(d)
    return out


def keep_matched(fills, rt):
    """The matched lots alone (pro rata): the complement of remove_matched(..., 'prorata')."""
    matched = {r["body"]: r for r in rt}
    out = []
    for r in fills:
        body, side = V1.split_inst(r["inst"])
        t = matched.get(body)
        if not t or t["matched"] <= 0:
            continue
        q = float(r["qty"])
        tot = t["y_lots"] if side == "Y" else t["n_lots"]
        d = dict(r)
        d["qty"] = q * t["matched"] / tot
        d["fee"] = float(r.get("fee") or 0.0) * d["qty"] / q
        out.append(d)
    return out


def stats_line(label, fl, frames, now):
    if not fl:
        return "%-34s no lots" % label
    rep = V1.score(fl, frames, now)
    f = lambda x: "n/a" if x is None else "%+.3f" % x
    return ("%-34s fills %-3d lots %-6.2f cell_fills %-3d clusters %-2d mid %sc CI [%s, %s]  bid %sc  bid-marked P&L $%.2f" % (
        label, rep["fills"], rep["lots"], rep["cell_fills"], rep["clusters"], f(rep["mid_mean"]), f(rep["mid_lo"]), f(rep["mid_hi"]),
        f(rep["bid_mean"]), rep["bid_pnl"]))


# ------------------------------------------------------------------------------------------------ section 3
def wanted_ok(m, side, px):
    """Necessary condition: the rung is quoted only when its YES spread is >= MIN_SPREAD_TICKS and the quote is bid + 1 tick;
    None when the frame does not show the rung or its bid."""
    if m is None:
        return None
    bid = m.get("yb") if side == "Y" else m.get("nb")
    if bid is None or m.get("ya") is None or m.get("yb") is None:
        return None
    tk = float(m.get("tick") or 0.01)
    if round((m["ya"] - m["yb"]) / tk) < MIN_SPREAD_TICKS:
        return False
    return abs(round(bid + float(m.get("tick") or 0.01), 4) - px) < EPS


def check_ttl(acct, ticks):
    """Live resting orders: exp - tick_no(at ts) must equal the ttl the bot passes (2). Returns (n, n_ok, list of lines)."""
    lines, ok = [], 0
    orders = (acct or {}).get("orders") or []
    tss = [r["ts"] for r in ticks]
    for o in orders:
        i = bisect.bisect_right(tss, int(o["ts"])) - 1
        if i < 0:
            lines.append("  order %s: ts before the first tick row" % o.get("id"))
            continue
        row = ticks[i]
        d = o["exp"] - row["n"]
        ok += (d == TTL_TICKS)
        lines.append("  order %-4s %-34s ts %s (tick row %s n=%d%s) exp %d -> exp-n = %d%s" % (
            o.get("id"), o["inst"], utc(o["ts"]), utc(row["ts"]), row["n"], " slow" if row["slow"] else "", o["exp"], d,
            "" if abs(o["ts"] - row["ts"]) < 5 else "  [ts is %.0f s after the tick: a print time, i.e. partly filled]" % (o["ts"] - row["ts"])))
    return len(orders), ok, lines


def order_age(fills, ticks, frames):
    """Bounds on the age of the order that filled each fill. See the module docstring for the rules used."""
    idx = {r["ts"]: i for i, r in enumerate(ticks)}
    fr = {int(ts): ms for ts, ms in frames}
    res = []
    for r in fills:
        body, side = V1.split_inst(r["inst"])
        px = float(r["px"])
        rec = {"ts": r["ts"], "body": body, "side": side, "qty": float(r["qty"]), "px": px, "n": None, "slow": None, "status": "ok",
               "min_age": None, "max_age": None, "max_age_struct": None, "frames": None, "feasible": 0, "cand": 0, "constraints": 0}
        i = idx.get(int(r["ts"]))
        if i is None:
            rec["status"] = "no tick row for this fill"
            res.append(rec)
            continue
        row = ticks[i]
        n = row["n"]
        rec["n"], rec["slow"] = n, bool(row["slow"])
        j0 = None
        for j in range(i - 1, -1, -1):
            if ticks[j]["slow"] and ticks[j]["n"] == n - 1:
                j0 = j
                break
            if ticks[j]["n"] < n - 1:
                break
        if j0 is None or i == 0:
            rec["status"] = "slow tick n-1 (%s) not in ticks.jsonl" % (n - 1)
            res.append(rec)
            continue
        cands = list(range(j0, i))
        rec["cand"] = len(cands)
        rec["max_age_struct"] = r["ts"] - ticks[j0]["ts"]
        feas, used = [], 0
        for j in cands:
            ok = True
            chk = [j] if ticks[j]["slow"] else []
            chk += [k for k in range(j + 1, i) if ticks[k]["slow"]]
            for k in chk:
                ms = fr.get(ticks[k]["ts"])
                w = wanted_ok(ms.get(body) if ms else None, side, px)
                if w is None:
                    continue
                used += 1
                if not w:
                    ok = False
                    break
            if ok:
                feas.append(j)
        rec["constraints"] = used
        rec["feasible"] = len(feas)
        if not feas:
            rec["status"] = "NO FEASIBLE POST TICK: the quote-at-bid+tick model does not reproduce this fill"
            res.append(rec)
            continue
        rec["min_age"] = r["ts"] - ticks[max(feas)]["ts"]
        rec["max_age"] = r["ts"] - ticks[min(feas)]["ts"]
        span = [sum(1 for k in range(j + 1, i + 1) if ticks[k]["slow"]) for j in feas]
        rec["frames"] = (min(span), max(span))
        res.append(rec)
    chain = []
    for rec in res:
        prev = chain[-1] if chain else None
        if (prev and prev[-1]["body"] == rec["body"] and prev[-1]["side"] == rec["side"] and abs(prev[-1]["px"] - rec["px"]) < EPS
                and rec["ts"] - prev[0]["ts"] < 3600 and sum(x["qty"] for x in prev) + rec["qty"] <= ORDER_LOTS + 1e-9):
            prev.append(rec)
            rec["chain_first"] = prev[0]
        else:
            chain.append([rec])
    return res


def age_lines(res, cls):
    lines = ["  # | fill UTC     | inst                              | side qty   px  | tick n | slow | book | min age   | max age (structure) | max age (+book test) | frames spanned | note"]
    for k, a in enumerate(res):
        c = cls[k]
        if a["status"] != "ok":
            lines.append("%3d | %s | %-33s | %s %-4g %.2f | %s | %s | %s" % (k + 1, utc(a["ts"]), a["body"], a["side"], a["qty"], a["px"],
                                                                         a["n"], a["slow"], a["status"]))
            continue
        mn = lambda s: "%5.1f min" % (s / 60.0)
        note = []
        if a.get("chain_first") is not None:
            f0 = a["chain_first"]
            note.append("candidate 2nd piece of the order that filled at %s (same inst, px, lots sum <= %d); if so age >= %.1f min" % (
                utc(f0["ts"]), ORDER_LOTS, ((a["ts"] - f0["ts"]) + (f0["min_age"] or 0.0)) / 60.0))
        if a["frames"][0] == a["frames"][1]:
            note.append("0 frames: filled before any later frame" if a["frames"][1] == 0 else "%d frame crossed" % a["frames"][1])
        else:
            note.append("undetermined: 0 or 1 frame crossed")
        lines.append("%3d | %s | %-33s | %s %-4g %.2f | %6d | %-4s | %-4s | %s | %s | %s | %d..%d | %s" % (
            k + 1, utc(a["ts"]), a["body"], a["side"], a["qty"], a["px"], a["n"], "yes" if a["slow"] else "no", c["cls"],
            mn(a["min_age"]) + " >=", mn(a["max_age_struct"]) + " <=", mn(a["max_age"]) + " <=", a["frames"][0], a["frames"][1], "; ".join(note)))
    return lines


# ------------------------------------------------------------------------------------------------ analysis and report
def analyse(fills, frames, ticks, acct, now):
    cls = classify(fills, frames)
    R = build_rungs(fills)
    meta = market_meta(sorted(R), frames, acct)
    rt = rung_table(R)
    G = subject_groups(R, meta)
    sp = subject_payoffs(G, rt)
    es = {}
    for r, c in zip(fills, cls):
        k = (c["event"], c["side"])
        d = es.setdefault(k, {"fills": 0, "lots": 0.0, "cost": 0.0, "scored": 0})
        d["fills"] += 1
        d["lots"] += float(r["qty"])
        d["cost"] += float(r["qty"]) * float(r["px"]) + float(r.get("fee") or 0.0)
        d["scored"] += (c["cls"] == "cell")
    gs = {}
    for r, c in zip(fills, cls):
        body = c["body"]
        key = next(k for k, g in G.items() if body in g["rungs"])
        d = gs.setdefault(key, {"fills": 0, "lots": 0.0, "cost": 0.0, "scored": 0, "ev_sides": set(), "events": set()})
        d["fills"] += 1
        d["lots"] += float(r["qty"])
        d["cost"] += float(r["qty"]) * float(r["px"]) + float(r.get("fee") or 0.0)
        d["scored"] += (c["cls"] == "cell")
        d["ev_sides"].add((c["event"], c["side"]))
        d["events"].add(c["event"])
    ages = order_age(fills, ticks, frames) if ticks else []
    return {"cls": cls, "R": R, "meta": meta, "rt": rt, "G": G, "sp": sp, "es": es, "gs": gs, "ages": ages}


def report(fills, frames, ticks, acct, now, an, v1_rep=None):
    P = print
    cls, rt, es, gs, sp, G = an["cls"], an["rt"], an["es"], an["gs"], an["sp"], an["G"]
    P("")
    P("=" * 118)
    P("SECTION 1  SUBJECTS (v2; v1 numbers above are untouched)")
    P("=" * 118)
    cell = [c for c in cls if c["cls"] == "cell"]
    P("fills %d  lots %g  cost $%.2f  | scored (cell) fills %d  | v1 clusters (event, mark frame) = %s" % (
        len(fills), sum(float(r["qty"]) for r in fills), sum(float(r["qty"]) * float(r["px"]) + float(r.get("fee") or 0) for r in fills),
        len(cell), len({(c["event"], c["mark_ts"]) for c in cell})))
    if v1_rep is not None:
        P("consistency with v1: classify() cell fills %d vs v1 cell_fills %s; narrow %d vs %s; wide %d vs %s" % (
            len(cell), v1_rep.get("cell_fills"), sum(1 for c in cls if c["cls"] == "narrow"), v1_rep.get("narrow_fills"),
            sum(1 for c in cls if c["cls"] == "wide"), v1_rep.get("wide_fills")))
    P("")
    P("(a) desk subjects = (event, held side): %d" % len(es))
    P("  %-26s %-4s %6s %7s %9s %7s" % ("event", "side", "fills", "lots", "cost $", "scored"))
    for (ev, sd), d in sorted(es.items()):
        P("  %-26s %-4s %6d %7g %9.2f %7d" % (ev, sd, d["fills"], d["lots"], d["cost"], d["scored"]))
    P("(b) subject groups as the risk gate sees them (fund/subjects.py subject_key): %d" % len(gs))
    P("  rule found: a market with an underlying, a numeric strike and a close -> U:<und>@<close>; all rungs of one close and both sides are one")
    P("  subject; fund/sizing.py caps worst_loss() per subject (1.5% of capital, 0.30 of room) and per fund (3% of AUM), with the strikes netted.")
    P("  %-24s %-7s %6s %7s %9s %8s  %s" % ("subject group", "sides", "fills", "lots", "cost $", "scored", "rungs"))
    for key, d in sorted(gs.items()):
        sides = "".join(sorted({s for _e, s in d["ev_sides"]}))
        P("  %-24s %-7s %6d %7g %9.2f %8d  %s" % (key, sides, d["fills"], d["lots"], d["cost"], d["scored"],
                                                  ", ".join(b.rsplit("-", 1)[1] for b in G[key]["rungs"])))
    sc_es = {(c["event"], c["side"]) for c in cell}
    sc_g = {next(k for k, g in G.items() if c["body"] in g["rungs"]) for c in cell}
    P("independent subjects: %d subject groups for all %d fills; among the %d scored fills: %d (event, side) subjects, %d subject groups, %d v1 clusters" % (
        len(gs), len(fills), len(cell), len(sc_es), len(sc_g), len({(c["event"], c["mark_ts"]) for c in cell})))
    P("the n for the verdict is the number of subject groups, not fills (v1's cluster key (event, frame) splits one subject across frames).")

    P("")
    P("=" * 118)
    P("SECTION 2  PAIRS AND NET RESIDUAL")
    P("=" * 118)
    pairs = [r for r in rt if r["matched"] > 0]
    P("pair table: rungs holding both YES and NO lots: %d" % len(pairs))
    P("  %-34s %7s %7s %7s %7s %8s %8s %9s %11s" % ("rung", "yes_lots", "no_lots", "y_avg", "n_avg", "matched", "fee $", "locked $", "locked FIFO"))
    for r in pairs:
        P("  %-34s %7g %7g %7.4f %7.4f %8g %8.4f %9.4f %11.4f" % (r["body"], r["y_lots"], r["n_lots"], r["y_avg"], r["n_avg"], r["matched"],
                                                                r["pair_fee"], r["locked"], r["locked_fifo"]))
    P("  total matched lots %g of %g lots; locked $ (avg-price formula) %.4f; locked $ (FIFO lots) %.4f; fee column on matched lots $%.4f" % (
        sum(r["matched"] for r in pairs), sum(float(f["qty"]) for f in fills), sum(r["locked"] for r in pairs),
        sum(r["locked_fifo"] for r in pairs), sum(r["pair_fee"] for r in pairs)))
    P("  (locked $ = matched * (1 - yes_avg - no_avg) - fee share. Two pair conventions: the avg formula uses the average price of ALL fills of")
    P("   a side; FIFO pairs the earliest lots. The sum locked + residual payoff is the same either way; the split is not.)")
    P("residual table (all rungs, lots left after matching):")
    P("  %-34s %-4s %7s %8s %9s" % ("rung", "side", "lots", "avg px", "cost $"))
    for r in rt:
        for sd, lots, avg in (("YES", r["res_y"], r["y_avg"]), ("NO", r["res_n"], r["n_avg"])):
            if lots > 1e-9:
                fee = r["y_fee"] if sd == "YES" else r["n_fee"]
                tot = r["y_lots"] if sd == "YES" else r["n_lots"]
                P("  %-34s %-4s %7g %8.4f %9.4f" % (r["body"], sd, lots, avg, lots * avg + fee * lots / tot))
    P("")
    P("net payoff by subject group across settlement regions (P&L = payout - cost incl. fee; locked = pairs, constant; residual = rest):")
    tot_w = tot_b = 0.0
    for key in sorted(sp):
        s = sp[key]
        P("  subject %s: cost $%.4f, matched lots %g, locked $%.4f" % (key, s["cost"], s["matched"], s["locked"]))
        if s["rows"] is None:
            P("    non-numeric strikes: no region table; gate worst_loss = %.4f" % s["gate_worst_loss"])
            continue
        P("    %-22s %9s %10s %10s %11s" % ("region", "payout $", "net P&L $", "locked $", "residual $"))
        for lab, pay, net, lk, rs in s["rows"]:
            P("    %-22s %9.2f %10.2f %10.2f %11.2f" % (lab, pay, net, lk, rs))
        P("    worst %+.4f  best %+.4f  | gate: worst_loss %.4f (= -worst %.4f: %s)" % (
            s["worst"], s["best"], s["gate_worst_loss"], -s["worst"], "match" if abs(s["gate_worst_loss"] + s["worst"]) < 1e-6 else "MISMATCH"))
        tot_w += s["worst"]
        tot_b += s["best"]
    P("  sum over subject groups: worst %+.4f, best %+.4f (arithmetic sum: the groups are not netted against each other; WTI and Brent are" % (tot_w, tot_b))
    P("  different gate subjects but both crude, so their worst cases are not independent)")
    P("")
    P("markout stats with and without the matched pair lots (v1.score re-run on adjusted fills; same frames, same rules; rules not re-read):")
    adj_p = remove_matched(fills, rt, "prorata")
    adj_f = remove_matched(fills, rt, "fifo")
    pr = keep_matched(fills, rt)
    P("  " + stats_line("(a) all fills (= v1 block)", fills, frames, now))
    P("  " + stats_line("(b) pairs removed, pro rata", adj_p, frames, now))
    P("  " + stats_line("(c) pairs removed, FIFO", adj_f, frames, now))
    P("  " + stats_line("(d) matched pair lots alone", pr, frames, now))
    P("  (clusters (event, mark frame) of 1-3 are not a CI in any useful sense; lots are fractional where a fill is split pro rata)")

    P("")
    P("=" * 118)
    P("SECTION 3  ORDER AGE")
    P("=" * 118)
    if not ticks:
        P("data/ticks.jsonl not found: no tick clock, no bound can be computed.")
        return
    n, ok, lines = check_ttl(an.get("acct"), ticks) if "acct" in an else (0, 0, [])
    P("RECORDED? The post time of the order that filled is NOT in the ledger: data/fills rows carry no order id; accounts/P8-05.json 'orders'")
    P("holds only orders still resting; 'mem' holds counters. So no age below is a measurement: each is a BOUND derived from the bot's ttl and the")
    P("tick clock (data/ticks.jsonl), and the book-consistency tightening is an inference from the 30-minute frames.")
    P("ttl check on the live resting orders (exp - tick_no at the order's ts must be %d): %d of %d consistent" % (TTL_TICKS, ok, n))
    for ln in lines:
        P(ln)
    P("rules used: ttl=2 slow ticks (tick_no counts slow ticks only) -> a fill at tick_no n comes from an order posted at or after slow tick n-1;")
    P("post is at a fast or slow tick strictly before the fill tick (>= one tick); quote = bid + 1 tick, so a quote posted before slow tick S with")
    P("a fill after S requires frame(S) bid + tick == fill px and a spread of %d or more ticks (necessary, not sufficient); the same at the post tick if it" % MIN_SPREAD_TICKS)
    P("is a slow tick.")
    for ln in age_lines(an["ages"], cls):
        P(ln)
    okr = [a for a in an["ages"] if a["status"] == "ok"]
    bad = [a for a in an["ages"] if a["status"] != "ok"]
    P("summary (bounds, not measurements): %d fills with a bound, %d without (%s)" % (len(okr), len(bad), "; ".join(sorted({a["status"] for a in bad})) or "none"))
    if okr:
        z = sum(1 for a in okr if a["frames"] == (0, 0))
        o = sum(1 for a in okr if a["frames"] == (1, 1))
        u = sum(1 for a in okr if a["frames"][0] != a["frames"][1])
        big = sum(1 for a in okr if a["frames"][1] >= 2)
        P("  frames crossed between post and fill: 0 for %d fills, 1 for %d, undetermined (0 or 1) for %d, 2 or more for %d" % (z, o, u, big))
        P("  largest max-age bound %.1f min; smallest min-age bound %.1f min; fills whose max-age bound is <= 4 min: %d" % (
            max(a["max_age"] for a in okr) / 60.0, min(a["min_age"] for a in okr) / 60.0, sum(1 for a in okr if a["max_age"] <= 240.5)))
        P("  a quote resting 3 or more ledger frames cannot exist under ttl=2 (verified on the live orders above); the question that the data can")
        P("  answer is only 0 versus 1 frame crossed, per the table. Fills are triggered by trade prints at 2-minute ticks (broker._hits), not by")
        P("  a frame's mid step; the frame is where the markout is read, not where the fill happens.")


def reconcile(fills, acct):
    P = print
    P("")
    P("=" * 118)
    P("RECONCILIATION (fills vs accounts/P8-05.json)")
    P("=" * 118)
    if not acct:
        P("no account file")
        return
    pos = acct.get("pos") or {}
    agg = {}
    for r in fills:
        d = agg.setdefault(r["inst"], [0.0, 0.0])
        d[0] += float(r["qty"])
        d[1] += float(r["qty"]) * float(r["px"])
    bad = 0
    for tok in sorted(set(agg) | set(pos)):
        q, c = agg.get(tok, [0.0, 0.0])
        p = pos.get(tok)
        pq, pa = (p["q"], p["avg"]) if p else (None, None)
        good = p is not None and abs(pq - q) < 1e-9 and abs(pa - (c / q if q else 0)) < 1e-6
        bad += (not good)
        P("  %-36s fills q %-5g avg %.4f | account q %s avg %s %s" % (tok, q, (c / q if q else 0), pq, "n/a" if pa is None else "%.4f" % pa, "ok" if good else "DIFF"))
    cost = sum(c for _q, c in agg.values())
    fees = sum(float(r.get("fee") or 0.0) for r in fills)
    P("  account n_fills %s vs fill rows %d; cash %.2f vs start %.2f - cost %.2f - fees %.2f = %.2f (diff %.4f); positions differing: %d" % (
        acct.get("n_fills"), len(fills), acct.get("cash"), acct.get("start"), cost, fees, acct.get("start") - cost - fees,
        acct.get("cash") - (acct.get("start") - cost - fees), bad))
    P("  non-buy rows for %s in data/fills (ignored by v1 and v2): %d" % (V1.BOT, non_buy_rows()))


# ------------------------------------------------------------------------------------------------ selftest
def fixture():
    """Synthetic: slow ticks every 1800 s, fast ticks every 120 s; one event, two nested rungs (T10, T11) of one close, 4 fills."""
    S0 = 1798300000
    rows, frames = [], []
    for k in range(0, 5):
        for j in range(15):
            ts = S0 + 1800 * k + 120 * j
            rows.append({"ts": ts, "n": k, "slow": j == 0, "fills": 0})
    mk = lambda body, thr, yb, ya, nb, na: {"id": body, "event": "K:KXT-26DEC2817", "series": "KXT", "close": S0 + 90000.0, "und": "X",
                                             "strike": {"type": "greater", "floor": thr, "cap": None}, "mx": 0, "yb": yb, "ya": ya, "nb": nb,
                                             "na": na, "tick": 0.01}
    for k in range(0, 5):
        ms = {}
        for body, thr, yb, ya, nb, na in (("K:KXT-26DEC2817-T10", 10.0, 0.39, 0.43, 0.57, 0.61), ("K:KXT-26DEC2817-T11", 11.0, 0.45, 0.49, 0.51, 0.55)):
            ms[body] = mk(body, thr, yb, ya, nb, na)
        frames.append((float(S0 + 1800 * k), ms))
    t = lambda k, j: float(S0 + 1800 * k + 120 * j)
    fl = lambda ts, inst, q, px: {"ts": ts, "bot": V1.BOT, "side": "buy", "inst": inst, "qty": q, "px": px, "fee": 0.0}
    fills = [fl(t(1, 5), "K:KXT-26DEC2817-T10:Y", 12, 0.40),      # f1: wanted Y px .40 at every frame -> feasible from slow tick 0
             fl(t(2, 2), "K:KXT-26DEC2817-T10:N", 6, 0.50),       # f2: wanted N px .58 != .50 at S1 and S2 -> only post tick (2,1)
             fl(t(2, 4), "K:KXT-26DEC2817-T10:N", 4, 0.50),       # f4: second piece candidate (6 + 4 <= 10)
             fl(t(3, 0), "K:KXT-26DEC2817-T11:N", 5, 0.60)]       # f3: fill on a slow tick; wanted N px .52 != .60 at S2
    acct = {"bot": V1.BOT, "orders": [{"id": 1, "inst": "K:KXT-26DEC2817-T10:Y", "side": "buy", "qty": 10, "limit": 0.40, "exp": 5, "ts": float(S0 + 5400)}],
            "pos": {}, "n_fills": 4}
    return fills, frames, rows, acct


def selftest():
    fills, frames, ticks, acct = fixture()
    fills = sorted(fills, key=lambda r: r["ts"])
    now = frames[-1][0]
    print("v1 fixture, v1's own selftest output (unchanged scorer):")
    fl1, fr1 = V1.fixture()
    rep1 = V1.score(fl1, fr1, fr1[-1][0])
    V1.show(rep1)
    print("")
    print("v2 fixture: T10 Y12@.40, T10 N6@.50, T10 N4@.50, T11 N5@.60 (one event, one underlying, one close)")
    an = analyse(fills, frames, ticks, acct, now)
    an["acct"] = acct
    report(fills, frames, ticks, acct, now, an)
    rt = {r["body"]: r for r in an["rt"]}
    t10 = rt["K:KXT-26DEC2817-T10"]
    sp = an["sp"]
    key = list(sp)[0]
    adj = remove_matched(fills, an["rt"], "prorata")
    rep_all = V1.score(fills, frames, now)
    rep_adj = V1.score(adj, frames, now)
    ages = an["ages"]
    n_ttl, ok_ttl, _ = check_ttl(acct, ticks)
    chk = [
        ("matched lots T10", 10.0, t10["matched"]),
        ("locked $ T10 (10*(1-.40-.50))", 1.0, t10["locked"]),
        ("locked $ T10 FIFO", 1.0, t10["locked_fifo"]),
        ("residual YES lots T10", 2.0, t10["res_y"]),
        ("residual NO lots T10", 0.0, t10["res_n"]),
        ("rungs", 2, len(an["rt"])),
        ("desk subjects (event, side)", 2, len(an["es"])),
        ("subject groups (gate)", 1, len(an["gs"])),
        ("subject key", "U:X@%d" % (1798300000 + 90000), key),
        ("cost incl fee", 12.8, sp[key]["cost"]),
        ("P&L x<10", 2.2, sp[key]["rows"][0][2]),
        ("P&L 10<x<11", 4.2, sp[key]["rows"][1][2]),
        ("P&L x>11", -0.8, sp[key]["rows"][2][2]),
        ("worst", -0.8, sp[key]["worst"]),
        ("best", 4.2, sp[key]["best"]),
        ("gate worst_loss", 0.8, sp[key]["gate_worst_loss"]),
        ("residual P&L x<10 (net 2.2 - locked 1.0)", 1.2, sp[key]["rows"][0][4]),
        ("residual P&L x>11", -1.8, sp[key]["rows"][2][4]),
        ("v1 mid markout, all fills (c)", 67.0 / 27.0, rep_all["mid_mean"]),
        ("mid markout, pairs removed (c)", -33.0 / 7.0, rep_adj["mid_mean"]),
        ("lots after pair removal", 7.0, rep_adj["lots"]),
        ("ttl check ok/total", (1, 1), (ok_ttl, n_ttl)),
        ("f1 min age min (post tick one before fill)", 2.0, ages[0]["min_age"] / 60.0),
        ("f1 max age min (post at slow tick 0, 2400 s)", 40.0, ages[0]["max_age"] / 60.0),
        ("f1 frames crossed", (0, 1), ages[0]["frames"]),
        ("f2 min age (only post tick (2,1))", 2.0, ages[1]["min_age"] / 60.0),
        ("f2 max age", 2.0, ages[1]["max_age"] / 60.0),
        ("f2 frames crossed", (0, 0), ages[1]["frames"]),
        ("f4 max age (post (2,1): 360 s)", 6.0, ages[2]["max_age"] / 60.0),
        ("f4 chain candidate of f2", True, ages[2].get("chain_first") is ages[1]),
        ("f3 (fill on slow tick) min age", 2.0, ages[3]["min_age"] / 60.0),
        ("f3 max age (post tick (2,1))", 28.0, ages[3]["max_age"] / 60.0),
        ("f3 frames crossed", (1, 1), ages[3]["frames"]),
        ("f3 structural max age (from slow tick 2)", 30.0, ages[3]["max_age_struct"] / 60.0),
    ]
    print("")
    print("=" * 118)
    print("SELFTEST expected vs computed")
    print("=" * 118)
    bad = 0
    for name, exp, got in chk:
        if isinstance(exp, float) or isinstance(got, float):
            good = abs(float(exp) - float(got)) < 1e-6
        else:
            good = exp == got
        bad += (not good)
        print("  %-48s expected %-14s computed %-14s %s" % (name, (("%.6f" % exp) if isinstance(exp, float) else exp), (("%.6f" % got) if isinstance(got, float) else got),
                                                           "ok" if good else "MISMATCH"))
    print("selftest: %d checks, %d mismatches" % (len(chk), bad))
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    now = time.time()
    fills = V1.load_fills(DATA)
    frames = V1.load_frames(DATA)
    print("== v1 block (research/notes/p8-05-fill-scorer-2026-12-26.py, sha256 %s, called unchanged) ==" % hashlib.sha256(open(V1_PATH, "rb").read()).hexdigest()[:16])
    rep = V1.score(fills, frames, now)
    V1.show(rep)
    if not fills:
        return
    print("== end of v1 block ==")
    ticks = load_ticks(DATA)
    acct = load_acct(DATA)
    an = analyse(fills, frames, ticks, acct, now)
    an["acct"] = acct
    report(fills, frames, ticks, acct, now, an, v1_rep=rep)
    reconcile(fills, acct)


if __name__ == "__main__":
    main()
