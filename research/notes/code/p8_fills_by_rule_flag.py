"""P8 ledger side: every buy fill of P8-05 and P8-07 flagged by four PRE-DECLARED rules (Quant P8, 2026-12-31). Descriptive; no model, no edge claim.

Run: python3 -I research/notes/code/p8_fills_by_rule_flag.py > research/notes/p8-fills-by-rule-flag-2026-12-31.out.txt
Reads only data/fills, data/accounts (through the v5 reconciler), config/fund.json and engine.panel.frames(DATA, end=..., fine=True) (recorded frames;
never holdout=, never data/meta/panel/history/). Writes nothing. Thresholds below are FIXED IN ADVANCE and were not changed after looking.

Reuse: the fill reader (`load`), `event_of`, `close_day`, `utc` and the account check are IMPORTED from
research/notes/p8-fill-ledger-reconcile-v5-2026-12-30.py. The per-token average-cost realised P&L below is a LABELLED COPY of its formula
(reconcile(), section 1: realised = exit proceeds - closed lots * average buy cost - token fees) and is cross-checked against that file's own printed
section 1 to the cent for every token.

Book at the posting instant: for each fill, the latest recorded frame (full 30-minute frames and two-minute near-close frames merged, `fine=True`) with
ts <= posted_ts that contains the rung; its sibling rungs are read from the SAME frame. A frame's `ts` is the instant its tick STARTED and its quotes were
fetched over the next 30 to 70 s, so a frame 0 to 70 s older than the posting can hold quotes a few seconds later than it. Rows with no `posted_ts`
(the first 10 P8-05 fills) use the fill `ts` instead (later than the posting, labelled `ts*`).

Pre-declared rules (price units; c = cent = 0.01):
  R1  YES spread (ya - yb) > 10c
  R2  |rung YES mid - LOO ladder fair| > spread / 4
  R3  market first seen (first frame whose market list holds the id) less than 60 min before the posting instant
  R4  booked `fair` (YES terms) differs from the LOO fair by > 5c in the direction that flatters the fill: for a YES buy fair - loo > 0.05, for a NO buy
      loo - fair > 0.05 (i.e. the booked token fair exceeds the ladder's token fair by more than 5c)
LOO ladder fair: YES mid of the nearest rung below and the nearest above (same event, same 'greater' type, strike parsed from the ticker) whose book is two-sided
with spread <= 6 ticks, linearly interpolated in strike. A missing neighbour => not computable. A rule that needs a figure that is not computable or a book
side that is missing is reported as `n/c` (not flagged, counted apart).
"""
import collections
import importlib.util
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "data")
REC_PATH = os.path.join(ROOT, "research", "notes", "p8-fill-ledger-reconcile-v5-2026-12-30.py")
spec = importlib.util.spec_from_file_location("p8rec", REC_PATH)
rec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rec)
from engine import panel  # noqa: E402

BOTS = ["P8-05", "P8-07"]
R1_SPREAD_C = 10
R3_MIN = 60.0
R4_C = 0.05
NB_MAX_TICKS = 6
EPS = 1e-9
MAX_LAG_S = 2700   # a frame older than 45 min at the posting is treated as 'not recorded' (data-quality limit, not a rule)
STRIKE_RE = re.compile(r"-T([0-9.]+)$")


def strike_of(mid):
    m = STRIKE_RE.search(mid)
    return float(m.group(1)) if m else None


def token_pnl(rows):
    """LABELLED COPY of reconcile() section 1: {inst: dict(buy_q, buy_c, closed_q, real, fees, set_q, sell_q)}. realised = exits - closed*avg - fees."""
    tok = collections.OrderedDict()
    for r in rows:
        t = tok.setdefault(r["inst"], dict(buy_q=0.0, buy_c=0.0, set_q=0.0, set_v=0.0, sell_q=0.0, sell_v=0.0, fees=0.0))
        q, px, fee = float(r["qty"]), float(r["px"]), float(r.get("fee") or 0.0)
        t["fees"] += fee
        if r["side"] == "buy":
            t["buy_q"] += q
            t["buy_c"] += q * px
        elif r["side"] == "settle":
            t["set_q"] += q
            t["set_v"] += q * px
        elif r["side"] == "sell":
            t["sell_q"] += q
            t["sell_v"] += q * px
    for t in tok.values():
        avg = t["buy_c"] / t["buy_q"] if t["buy_q"] else 0.0
        t["closed_q"] = t["set_q"] + t["sell_q"]
        t["real"] = (t["set_v"] + t["sell_v"]) - t["closed_q"] * avg - t["fees"] if t["closed_q"] else 0.0
    return tok


def reconciler_tokens(bot, rows):
    """Run the imported reconciler's reconcile() with its output captured and read section 1's realised column (printed to the cent)."""
    acct = json.load(open(os.path.join(DATA, "accounts", bot + ".json")))
    sink = []
    rec.reconcile(bot, rows, acct, out=sink.append)
    res, on = {}, False
    for ln in sink:
        if ln.startswith("1. PER TOKEN"):
            on = True
            continue
        if on and ln.startswith("   token") or (on and ln.startswith("   ") and ln.split()[0] == "token"):
            continue
        if on and not ln.strip():
            break
        if on:
            f = ln.split()
            res[f[0]] = float(f[6])
    return res, sink[-1]


def two_sided(row):
    yb, ya = row.get("yb"), row.get("ya")
    return yb is not None and ya is not None and ya > yb


def ticks(row):
    return int(round((row["ya"] - row["yb"]) / (row.get("tick") or 0.01)))


def loo_fair(rung_id, rows):
    """(loo or None, lo_id, hi_id)."""
    s = strike_of(rung_id)
    typ = (rows[rung_id].get("strike") or {}).get("type")
    lo = hi = None
    for mid, r in rows.items():
        k = strike_of(mid)
        if mid == rung_id or k is None or (r.get("strike") or {}).get("type") != typ or not two_sided(r) or ticks(r) > NB_MAX_TICKS:
            continue
        if k < s and (lo is None or k > lo[0]):
            lo = (k, mid, r)
        if k > s and (hi is None or k < hi[0]):
            hi = (k, mid, r)
    if lo is None or hi is None:
        return None, lo and lo[1], hi and hi[1]
    mlo, mhi = (lo[2]["yb"] + lo[2]["ya"]) / 2, (hi[2]["yb"] + hi[2]["ya"]) / 2
    return mlo + (mhi - mlo) * (s - lo[0]) / (hi[0] - lo[0]), lo[1], hi[1]


def main():
    out = print
    fills = []
    allrows = {}
    for bot in BOTS:
        rows = rec.load(bot)
        allrows[bot] = rows
        for r in rows:
            if r["side"] == "buy":
                fills.append(dict(r, tref=r.get("posted_ts") if r.get("posted_ts") is not None else r["ts"], tsrc="posted_ts" if r.get("posted_ts") is not None else "ts*"))
    fills.sort(key=lambda f: (f["tref"], f["bot"], f["inst"]))
    out("P8 fills by pre-declared rule flag, 2026-12-31. Descriptive, no edge claim. Buy fills found: %s" % ", ".join(
        "%s %d (%d lots)" % (b, sum(1 for f in fills if f["bot"] == b), sum(f["qty"] for f in fills if f["bot"] == b)) for b in BOTS))
    out("fills with a posted_ts: %d; without (fill ts used, marked ts*): %d" % (sum(1 for f in fills if f["tsrc"] == "posted_ts"), sum(1 for f in fills if f["tsrc"] != "posted_ts")))

    # ---- one pass over recorded frames
    need_rung = {f["inst"].rsplit(":", 1)[0]: None for f in fills}
    need_ev = {}
    first_seen, state = {}, {}
    pending = {}    # fill index -> event, for fills whose LOO is not computable at the posting (labelled post-hoc diagnostic below)
    later = {}      # fill index -> (frame ts, loo) first later frame within 2 h where the LOO IS computable
    ts0 = None
    nfr = 0
    p = 0
    res = [None] * len(fills)

    def resolve(i):
        f = fills[i]
        rung = f["inst"].rsplit(":", 1)[0]
        d = dict(rung=rung)
        if rung not in state:
            d["why"] = "rung in no frame at or before the posting"
            res[i] = d
            return
        fts, rows = state[rung]
        ev = rows[rung].get("event")
        row = rows[rung]
        if f["tref"] - fts > MAX_LAG_S:
            d["why"] = "nearest frame holding the rung is %d s older than the posting (> %d s data-quality limit, set before the rules were evaluated: full frames are 30 min apart); the scan omitted it from later frames" % (round(f["tref"] - fts), MAX_LAG_S)
            res[i] = d
            return
        d.update(frame_ts=fts, lag=f["tref"] - fts, yb=row.get("yb"), ya=row.get("ya"), close=row.get("close"), new=row.get("new"), opn=row.get("open"))
        d["hrs"] = (row["close"] - f["tref"]) / 3600.0 if row.get("close") else None
        d["fs"] = first_seen.get(rung)
        d["fs_cens"] = d["fs"] == ts0
        if two_sided(row):
            d["spr"] = row["ya"] - row["yb"]
            d["mid"] = (row["yb"] + row["ya"]) / 2
        else:
            d["spr"] = d["mid"] = None
        d["loo"], d["lo"], d["hi"] = loo_fair(rung, rows)
        if d["loo"] is None:
            pending[i] = ev
        res[i] = d

    for fr in panel.frames(DATA, fine=True):
        ts = fr.get("ts")
        if ts is None:
            continue
        nfr += 1
        if ts0 is None:
            ts0 = ts
        while p < len(fills) and fills[p]["tref"] < ts:
            resolve(p)
            p += 1
        for i in [i for i in pending if ts > fills[i]["tref"]]:
            if ts > fills[i]["tref"] + 7200:
                del pending[i]
                continue
            rows = {m["id"]: m for m in fr.get("markets") or [] if m.get("event") == pending[i]}
            rung = res[i]["rung"]
            if rung in rows:
                v = loo_fair(rung, rows)[0]
                if v is not None:
                    later[i] = (ts, v)
                    del pending[i]
        if p >= len(fills) and not pending:
            break
        byev = {}
        for m in fr.get("markets") or []:
            mid = m.get("id")
            if mid in need_rung and mid not in first_seen:
                first_seen[mid] = ts
            if m.get("event") in need_ev or mid in need_rung:
                need_ev[m.get("event")] = 1
            byev.setdefault(m.get("event"), {})[mid] = m
        for e, rows in byev.items():
            if e in need_ev:
                for mid in rows:
                    if mid in need_rung:
                        state[mid] = (ts, rows)
    while p < len(fills):
        resolve(p)
        p += 1
    for i, d in enumerate(res):
        if "why" in d and first_seen.get(d["rung"]) is not None:
            d["why"] += "; first recorded %s" % (rec.utc(first_seen[d["rung"]]))
    out("frames read from %s (first frame of the window) to the last fill; %d frames (full + near-close merged)" % (rec.utc(ts0), nfr))

    # ---- per-token P&L, cross-checked against the reconciler's own section 1
    pnl = {}
    chk_ok = True
    out("")
    out("P&L cross-check against the imported reconciler (every token, to the cent; its section 1 prints 2 decimals):")
    for bot in BOTS:
        tok = token_pnl(allrows[bot])
        theirs, last = reconciler_tokens(bot, allrows[bot])
        worst = max(abs(round(t["real"], 2) - theirs[k]) if t["closed_q"] else abs(theirs[k]) for k, t in tok.items())
        chk_ok &= worst <= 0.0051 and set(tok) == set(theirs)
        out("   %s: %d tokens, max |mine - reconciler| %.4f, sum realised mine %.2f, reconciler's last line: %s" % (bot, len(tok), worst, sum(t["real"] for t in tok.values()), last))
        for k, t in tok.items():
            pnl[(bot, k)] = t
    out("   cross-check %s" % ("PASS" if chk_ok else "FAIL"))

    # ---- per-fill record
    recs = []
    for f, d in zip(fills, res):
        t = pnl[(f["bot"], f["inst"])]
        side = f["inst"].rsplit(":", 1)[1]
        ev = rec.event_of(f["inst"])
        r = dict(f=f, d=d, side=side, ev=ev, day=rec.close_day(ev), series=f["inst"].split("-")[0][2:])
        share = f["qty"] / t["buy_q"]
        if t["closed_q"] and abs(t["closed_q"] - t["buy_q"]) < 1e-9:
            r["state"], r["pnl"] = "settled" if t["set_q"] else "sold", t["real"] * share
        elif t["closed_q"]:
            r["state"], r["pnl"] = "part", t["real"] * share
        else:
            r["state"], r["pnl"] = "open", None
        r["cost"] = f["qty"] * f["px"]
        # flags: True / False / None (n/c)
        spr, mid, loo = d.get("spr"), d.get("mid"), d.get("loo")
        r["R1"] = None if spr is None else round(spr * 100) > R1_SPREAD_C
        r["R2"] = None if (spr is None or loo is None) else abs(mid - loo) > spr / 4 + EPS
        if d.get("fs") is None:
            r["R3"] = None
        else:
            age = (f["tref"] - d["fs"]) / 60.0
            r["age"] = age
            r["R3"] = False if (d["fs_cens"] and age >= R3_MIN) else (None if d["fs_cens"] else age < R3_MIN)
        r["open_age"] = None if not d.get("opn") else (f["tref"] - d["opn"]) / 60.0
        if loo is None:
            r["R4"] = None
            r["tfair"] = None
        else:
            fy = float(f["fair"])
            r["R4"] = ((fy - loo) if side == "Y" else (loo - fy)) > R4_C + EPS
            r["tfair"] = loo if side == "Y" else 1.0 - loo
        r["impl"] = None if r["tfair"] is None else r["tfair"] - f["px"]
        recs.append(r)

    def fmt(v, nd=0, mult=100.0, none="n/c"):
        return none if v is None else ("%.*f" % (nd, v * mult))

    def fl(v):
        return "n/c" if v is None else ("1" if v else "0")

    # ---- per-fill table
    out("")
    out("PER-FILL TABLE (%d buy fills; book = recorded frame at or before the posting; c = cents; spr/mid/loo in YES terms; 'age' = minutes the market had been in the frames at the posting, >= means first-seen censored by the window start)" % len(recs))
    out("%3s %-5s %-16s %-26s %3s %5s %5s %4s %5s %4s %5s %5s %5s %6s %7s %5s %-2s %-2s %-2s %-2s %5s %5s %5s %8s" % (
        "#", "bot", "posted(UTC)", "token", "qty", "px", "bk-f", "lag", "yb/ya", "spr", "hrs", "mid", "loo", "mid-lo", "age", "opH", "R1", "R2", "R3", "R4", "bkEdg", "impEd", "new", "pnl$"))
    notes = []
    for i, r in enumerate(recs, 1):
        f, d = r["f"], r["d"]
        if d.get("loo") is None and "why" not in d:
            lt = later.get(i - 1)
            notes.append("   #%d %s: LOO not computable at the frame (lo=%s hi=%s: neighbours need a two-sided book, spread <= 6 ticks); %s" % (
                i, f["inst"][2:], d["lo"] and d["lo"][2:], d["hi"] and d["hi"][2:],
                ("POST-HOC, not a rule input: the first later frame with a computable LOO is %+d s after the posting, LOO %.1fc YES, so booked fair %.0fc is %+.1fc from it in the bought token's terms (a diagnostic of what the book became, not what the bot could see)" % (
                    lt[0] - f["tref"], 100 * lt[1], 100 * float(f["fair"]), 100 * ((float(f["fair"]) - lt[1]) if r["side"] == "Y" else (lt[1] - float(f["fair"]))))) if lt else "no later frame within 2 h with a computable LOO"))
        tl = rec.utc(f["tref"])[5:16] + ("*" if f["tsrc"] != "posted_ts" else " ")
        if "why" in d:
            out("%3d %-5s %-16s %-26s %3d %5.2f  NO FRAME: %s" % (i, f["bot"], tl, f["inst"][2:], f["qty"], f["px"], d["why"]))
            continue
        ybya = "%s/%s" % (fmt(d["yb"]), fmt(d["ya"])) if d["yb"] is not None and d["ya"] is not None else "%s/%s" % (fmt(d["yb"], none="-"), fmt(d["ya"], none="-"))
        age = "n/c" if "age" not in r else ("%s%.0f" % (">=" if d["fs_cens"] else "", r["age"]))
        out("%3d %-5s %-16s %-26s %3d %5.2f %5.2f %4d %5s %4s %5.1f %5s %5s %6s %7s %5s %-2s %-2s %-2s %-2s %5.1f %5s %5s %8s" % (
            i, f["bot"], tl, f["inst"][2:], f["qty"], f["px"], float(f["fair"]), d["lag"], ybya, fmt(d["spr"]), d["hrs"] if d["hrs"] is not None else -1,
            fmt(d["mid"], 1), fmt(d["loo"], 1), fmt(None if d["mid"] is None or d["loo"] is None else d["mid"] - d["loo"], 1), age,
            "n/a" if r["open_age"] is None else "%.1f" % (r["open_age"] / 60.0),
            fl(r["R1"]), fl(r["R2"]), fl(r["R3"]), fl(r["R4"]), 100 * float(f["edge"]), fmt(r["impl"], 1), "%s" % d.get("new"),
            ("%.2f" % r["pnl"]) if r["pnl"] is not None else "open"))
    for n in notes:
        out(n)
    out("   bk-f = booked fair in YES terms (cents / 100); bkEdg = ledger `edge` in cents; impEd = LOO fair in the bought token's terms minus px, in cents; lag = seconds from frame ts to the posting; new = the frame's `new` flag; * = fill ts used (no posted_ts)")

    # ---- headline table, per rule
    def grp(sub):
        n = len(sub)
        lots = sum(r["f"]["qty"] for r in sub)
        evs = {r["ev"] for r in sub}
        days = {r["day"] for r in sub}
        cl = [r for r in sub if r["pnl"] is not None]
        pn = sum(r["pnl"] for r in cl)
        op = [r for r in sub if r["pnl"] is None]
        bk = [r for r in sub]
        bke = sum(r["f"]["qty"] * float(r["f"]["edge"]) for r in bk)
        co = [r for r in sub if r["impl"] is not None]
        coq = sum(r["f"]["qty"] for r in co)
        ime = sum(r["f"]["qty"] * r["impl"] for r in co)
        bk_co = sum(r["f"]["qty"] * float(r["f"]["edge"]) for r in co)
        return dict(n=n, lots=lots, ev=len(evs), days=len(days), pnl=pn, ncl=len(cl), nop=len(op), oplots=sum(r["f"]["qty"] for r in op),
                    bke_c=100 * bke / lots if lots else None, nco=len(co), coq=coq, bk_co_c=100 * bk_co / coq if coq else None, impl_c=100 * ime / coq if coq else None)

    def table(title, sel):
        recs_s = [r for r in recs if sel(r)]
        out("")
        out(title)
        out("%-26s %5s %5s %6s %5s %9s %6s %9s %7s %8s %8s %8s" % ("flag", "fills", "lots", "events", "days", "realis$", "closed", "open(lots)", "n/c", "bkEdg c", "bkEdg c", "impEd c"))
        out("%-26s %5s %5s %6s %5s %9s %6s %9s %7s %8s %8s %8s" % ("", "", "", "(gate)", "", "(settled)", "fills", "", "fills", "all", "on comp.", "on comp."))
        rules = [("R1 spread > 10c", "R1"), ("R2 |mid-LOO| > spr/4", "R2"), ("R3 first seen < 60 min", "R3"), ("R4 booked fair flatters >5c", "R4")]
        for name, k in rules:
            g = grp([r for r in recs_s if r[k]])
            nc = sum(1 for r in recs_s if r[k] is None)
            line(name, g, nc)
        anyf = [r for r in recs_s if any(r[k] for k in ("R1", "R2", "R3", "R4"))]
        none_ = [r for r in recs_s if r not in anyf]
        ncany = sum(1 for r in recs_s if any(r[k] is None for k in ("R1", "R2", "R3", "R4")))
        line("ANY of R1-R4 true", grp(anyf), sum(1 for r in anyf if any(r[k] is None for k in ("R1", "R2", "R3", "R4"))))
        line("no rule true (n/c kept)", grp(none_), sum(1 for r in none_ if any(r[k] is None for k in ("R1", "R2", "R3", "R4"))))
        line("ALL fills", grp(recs_s), ncany)

    def line(name, g, nc):
        out("%-26s %5d %5d %6d %5d %9.2f %6d %9s %7d %8s %8s %8s" % (
            name, g["n"], g["lots"], g["ev"], g["days"], g["pnl"], g["ncl"], "%d(%d)" % (g["nop"], g["oplots"]), nc,
            "%.2f" % g["bke_c"] if g["bke_c"] is not None else "-", "%.2f" % g["bk_co_c"] if g["bk_co_c"] is not None else "-", "%.2f" % g["impl_c"] if g["impl_c"] is not None else "-"))

    out("")
    out("HEADLINE: per rule, fills flagged / lots / gate groups (event) / close days / realised P&L after fees (settled or sold fills only; token P&L at average cost, allocated by lots) / booked edge vs ladder-implied edge")
    out("(n/c = fills for which the rule could not be evaluated, not flagged; on the ANY / no-rule / ALL lines n/c = fills with at least one n/c rule; edges are lot-weighted means in cents per contract; 'on comp.' = the same fills restricted to those with a computable LOO fair)")
    table("== BOTH BOTS (P8-05 + P8-07)", lambda r: True)
    table("== P8-05 (retired)", lambda r: r["f"]["bot"] == "P8-05")
    table("== P8-07 (seated, paused)", lambda r: r["f"]["bot"] == "P8-07")

    # ---- how often each rule was evaluable
    out("")
    out("RULE COVERAGE (fills where the rule was evaluable / n/c): " + "; ".join(
        "%s %d/%d" % (k, sum(1 for r in recs if r[k] is not None), sum(1 for r in recs if r[k] is None)) for k in ("R1", "R2", "R3", "R4")))
    out("why n/c: %s" % "; ".join("%s" % w for w in sorted({("%s: one-sided rung book" % r["f"]["inst"][2:]) if (r["d"].get("spr") is None and "why" not in r["d"]) else ("%s: LOO neighbour missing" % r["f"]["inst"][2:]) if (r["d"].get("loo") is None and "why" not in r["d"]) else ("%s: no frame" % r["f"]["inst"][2:]) for r in recs if any(r[k] is None for k in ("R1", "R2", "R4"))})) or "none")
    out("fills whose frame row has new = 1: %d of %d (context, not a rule); fills posted < 1 h after the venue's own `open`: %d; first-seen age (min) of the youngest fills: %s" % (
        sum(1 for r in recs if r["d"].get("new") == 1), len(recs), sum(1 for r in recs if r["open_age"] is not None and r["open_age"] < 60),
        ", ".join("#%d %.0f" % (i, r["age"]) for i, r in sorted(enumerate(recs, 1), key=lambda x: x[1].get("age", 1e9))[:3] if "age" in r)))
    cens = sum(1 for r in recs if r["d"].get("fs_cens"))
    out("first-seen censored by the window start (market already in the first frame, %s): %d fills; for those R3 is 0 when the posting is >= 60 min after that frame (it was seen earlier than that)" % (rec.utc(ts0), cens))

    r2 = [r for r in recs if r["R2"]]
    out("R2 flagged fills: spread %s c, threshold spread/4 = %s c, |mid - LOO| = %s c (a tick is 1c: the threshold is under one tick for any spread below 4c)" % (
        "%d-%d" % (min(round(100 * r["d"]["spr"]) for r in r2), max(round(100 * r["d"]["spr"]) for r in r2)),
        "%.2f-%.2f" % (min(25 * r["d"]["spr"] for r in r2), max(25 * r["d"]["spr"] for r in r2)),
        "%.1f-%.1f" % (min(100 * abs(r["d"]["mid"] - r["d"]["loo"]) for r in r2), max(100 * abs(r["d"]["mid"] - r["d"]["loo"]) for r in r2))))
    out("fills with a frame lag (frame ts to posting) over 300 s: %d of %d; median lag %d s, max %d s" % (
        sum(1 for r in recs if r["d"].get("lag", 0) > 300), len(recs), sorted(r["d"]["lag"] for r in recs if "lag" in r["d"])[len([1 for r in recs if "lag" in r["d"]]) // 2],
        max(r["d"]["lag"] for r in recs if "lag" in r["d"])))

    # ---- gate groups
    out("")
    out("GATE GROUPS (event = series x close day; nested rungs one bet): fills, lots, flags present, realised P&L after fees")
    g = collections.OrderedDict()
    for r in recs:
        g.setdefault((r["f"]["bot"], r["ev"]), []).append(r)
    out("%-5s %-22s %-11s %5s %5s %-15s %9s %s" % ("bot", "event", "close day", "fills", "lots", "rules flagged", "realis$", "state"))
    for (bot, ev), sub in g.items():
        flags = sorted({k for r in sub for k in ("R1", "R2", "R3", "R4") if r[k]})
        pn = sum(r["pnl"] for r in sub if r["pnl"] is not None)
        st = ",".join(sorted({r["state"] for r in sub}))
        out("%-5s %-22s %-11s %5d %5d %-15s %9.2f %s" % (bot, ev, rec.close_day(ev), len(sub), sum(r["f"]["qty"] for r in sub), "+".join(flags) or "-", pn, st))
    out("   gate groups: P8-05 %d, P8-07 %d; distinct close days: P8-05 %d, P8-07 %d, both %d" % (
        len({ev for (b, ev) in g if b == "P8-05"}), len({ev for (b, ev) in g if b == "P8-07"}),
        len({rec.close_day(ev) for (b, ev) in g if b == "P8-05"}), len({rec.close_day(ev) for (b, ev) in g if b == "P8-07"}), len({rec.close_day(ev) for (b, ev) in g})))

    # ---- check (a): charter
    out("")
    cfg = json.load(open(os.path.join(ROOT, "config", "fund.json")))
    allowed = set(cfg["universe"]["series_by_pod"]["P8"])
    out("CHECK (a) series vs config/fund.json universe.series_by_pod['P8'] = %s" % sorted(allowed))
    bys = collections.OrderedDict()
    for r in recs:
        bys.setdefault((r["f"]["bot"], r["series"]), [0, 0.0, 0.0])
        x = bys[(r["f"]["bot"], r["series"])]
        x[0] += 1
        x[1] += r["f"]["qty"]
        x[2] += r["pnl"] if r["pnl"] is not None else 0.0
    for (b, s), x in sorted(bys.items()):
        out("   %s %-10s fills %2d lots %3d realised %7.2f  %s" % (b, s, x[0], x[1], x[2], "in universe" if s in allowed else "OUTSIDE the P8 universe"))
    outside = [r for r in recs if r["series"] not in allowed]
    out("   fills outside the universe: %d (%d lots), all P8-05: %s" % (len(outside), sum(r["f"]["qty"] for r in outside), all(r["f"]["bot"] == "P8-05" for r in outside)))

    # ---- check (b): reconciler as a program
    out("")
    out("CHECK (b) the reconciler run as a program (last line):")
    for bot in ("P8-07", "P8-05"):
        pr = subprocess.run([sys.executable, "-I", REC_PATH, "--bot", bot], capture_output=True, text=True, cwd=ROOT)
        lines = [ln for ln in pr.stdout.splitlines() if ln.strip()]
        out("   python3 research/notes/p8-fill-ledger-reconcile-v5-2026-12-30.py --bot %s -> exit %d, last line: %s" % (bot, pr.returncode, lines[-1] if lines else pr.stderr[-200:]))
    out("")
    out("NOT CHECKED: P8-07's 12-31 22:00Z T86 NO is still open in the ledger (no settle row), so its P&L is open, not realised; queue position/size at the posting; the engine's order log (none exists); frames older than 30 min for rungs more than 3 h from close (full frames only there); anything on the hold-out. 33 fills are not evidence.")


if __name__ == "__main__":
    main()
