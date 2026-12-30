#!/usr/bin/env python3
"""P8 (Flow and market making): is the maker's adverse move into the print the PERP having moved first?
A measurement on the recorded ledger. No bot, no edge claim. Paper only, read-only on data/, no network.

Hypothesis H (from the desk's print-markout notes): a resting post-only quote on the liquid commodity ladders loses
because it is STALE against the perp: the perp moved against it over the tick before it was hit. If so, a maker that
pulls or skips a quote when the matching perp has just moved against that quote avoids the adverse fills, and the
perp-quiet fills have a markout that is not negative. Test: bucket every volume step by the signed perp move of the
tick before it, score each bucket with scripts/markout.py's own books and verdict logic.

Pre-registered in research/notes/p8-perp-gated-maker-2026-12-30.prereg.txt (written and hashed BEFORE this analysis
ran; its sha256 is printed below and the plan is quoted there). Run from the repo root:

    python3 -I research/notes/p8-perp-gated-maker-2026-12-30.py > research/notes/p8-perp-gated-maker-2026-12-30.out.txt
    python3 -I research/notes/p8-perp-gated-maker-2026-12-30.py --print-x       # only the perp tick-move medians and X

What is taken from scripts/markout.py (imported, not edited): `collect` (the volume steps, their side, the book
before, the +300 s mark), `pnl` (cents a contract net of each book's fee), `weight`, `cells` (day means, t, positive
days), `tstat`, `bar`, `split_of`, `MAX_GAP_S`, `CAP`, `MIN_DAYS`, `POS_SHARE`, `MIN_SETTLE_DAYS`. Copied, with a
comment where it happens: the rule that names the instant of the book before a step (markout does not keep it), and
the verdict function (markout's `verdict` judges join/mk+1/follow/fade; here it judges mk@touch/join/mk+1, the three
books of the question, with the same bar, day rule and held-to-the-result rule).
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import markout  # noqa: E402  (scripts/markout.py, read-only import)
from engine import panel  # noqa: E402

DATA = ROOT / "data"
PREREG = ROOT / "research" / "notes" / "p8-perp-gated-maker-2026-12-30.prereg.txt"

# ------------------------------------------------------------------------------------------------ the plan (prereg)
START = float(calendar.timegm((2026, 12, 27, 0, 0, 0)))      # first near-close day on the ledger
END = float(calendar.timegm((2026, 12, 30, 21, 46, 0)))      # pinned: the last frame on the ledger when this was written is 21:45:31Z
LADDERS = ("KXGOLDD", "KXSILVERD", "KXWTI", "KXBRENTD", "KXNATGASD", "KXAAAGASD", "KXDIESELD")
EXTRA = "KXCOPPERD"                                          # P7's; a labelled extra, never in the pool
PERP_OF = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
           "KXNATGASD": "KXHHGASFUTURE", "KXAAAGASD": "KXRBOBFUTURE", "KXDIESELD": "KXDIESELFUTURE",
           "KXCOPPERD": "KXCOPPERPERP"}                      # AAA gas / diesel have no perp of their own: wholesale proxies (P4's pairing)
PROXY = {"KXAAAGASD", "KXDIESELD"}
BOOKS = ("mk@touch", "join", "mk+1")
BUCKETS = ("AGAINST", "QUIET", "WITH", "ALL")
MARK_S = 300
HORIZONS = (MARK_S,)
MARK = f"+{MARK_S}"
X_DIV = 3.0                                                  # X = median |perp tick move| / 3, per series, in bp of the perp's ref
LIVE_NEWER_S = 5.0                                           # a perp row whose ref_ts is more than this after the frame's ts: index newer than the quote
# X per series in bp, computed from the perps alone (no markout seen) and written to the prereg before the analysis:
X_BP = {"KXGOLDD": 0.7400, "KXSILVERD": 1.5449, "KXWTI": 1.2597, "KXBRENTD": 1.1728, "KXNATGASD": 1.2373,
        "KXAAAGASD": 1.2374, "KXDIESELD": 1.5123, "KXCOPPERD": 0.9125}
# looks printed: rows (7 series + POOL7 + KXCOPPERD) + 2 secondary pooled rows, x 4 buckets x 3 books
N_ROWS = len(LADDERS) + 1 + 1 + 2
LOOKS = N_ROWS * len(BUCKETS) * len(BOOKS)


def f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def iso(t):
    return "-" if t is None else time.strftime("%m-%d %H:%MZ", time.gmtime(t))


# --------------------------------------------------------------------------------------------------------- loading
def load():
    """Frames of the 8 series' rows (time order, `panel.frames(data, fine=True, steps=True)`), and the perps of each
    distinct frame time: PR[ts][ticker] = (ref, ref_ts, open, stale_ref). A full frame and a near-close frame of one tick share
    their `ts` and their perps (checked on this ledger); the first one read is kept."""
    keep = set(LADDERS) | {EXTRA}
    frames, T, PR, meta = [], [], {}, {}
    for fr in panel.frames(str(DATA), start=START, end=END, fine=True, steps=True):
        ts = f(fr.get("ts"))
        if ts is None:
            continue
        if ts not in PR:
            T.append(ts)
            PR[ts] = {k.split(":", 1)[-1]: (f(p.get("ref")), f(p.get("ref_ts")), p.get("open"), p.get("stale_ref"))
                      for k, p in (fr.get("perps") or {}).items() if isinstance(p, dict)}
        ms = [m for m in (fr.get("markets") or []) if isinstance(m, dict) and m.get("id") is not None and m.get("series") in keep]
        for m in ms:
            d = meta.setdefault(m["id"], {})
            if m.get("strike") and "strike" not in d:
                d["strike"] = m["strike"]
            if m.get("st") is not None and "st" not in d:
                d["st"] = f(m["st"])
        frames.append({"ts": ts, "markets": ms})
    return frames, T, PR, meta


def old_book_ts(frames):
    """{(market id, row ts): instant of the book before the step}. COPY of the rule in markout.collect that picks the
    book before a step (the row's `pv` when it carries one, else the market's previous row), kept only to learn that
    book's instant, which collect does not return."""
    prev, out = {}, {}
    for fr in frames:
        ts = fr["ts"]
        for m in fr["markets"]:
            vol = f(m.get("vol"))
            pv, old = m.get("pv"), None
            if isinstance(pv, (list, tuple)) and len(pv) >= 4 and f(pv[0]) is not None and f(pv[1]) is not None:
                old = (f(pv[0]), f(pv[1]))
            elif m["id"] in prev:
                old = prev[m["id"]]
            if old is not None and vol is not None and old[1] is not None and vol - old[1] > markout.EPS:
                out.setdefault((m["id"], ts), old[0])
            if vol is not None:
                prev[m["id"]] = (ts, vol)
    return out


# ------------------------------------------------------------------------------------------------------ perp moves
def live(row):
    """(ok, reason) of one perp row at one frame."""
    if row is None:
        return False, "no perp row"
    ref, ref_ts, op, stale = row
    if ref is None or ref <= 0 or ref_ts is None:
        return False, "no ref"
    if op != 1:
        return False, "perp closed"
    if stale:
        return False, "ref stale"
    return True, ""


def move_bp(T, PR, k, ticker, lag=1):
    """(signed move of the perp's ref in bp over the tick before frame k, reason). lag 1: the PREVIOUS frame's ref
    against the one before it (frames k-1 and k-2); lag 2: frames k-2 and k-3. Never the step row's own frame k."""
    a, b = k - lag, k - lag - 1
    if b < 0:
        return None, "no earlier frame"
    ra, rb = PR[T[a]].get(ticker), PR[T[b]].get(ticker)
    for r in (ra, rb):
        ok, why = live(r)
        if not ok:
            return None, why
    if T[a] - T[b] > markout.MAX_GAP_S:
        return None, "gap over 200 s"
    if ra[1] <= rb[1] + markout.EPS:
        return None, "ref not advancing"
    return 1e4 * (ra[0] - rb[0]) / rb[0], ""


def perp_x(T, PR):
    """{series: (median |tick move| bp, X, number of perp ticks)} from the perps alone, every consecutive live pair of
    distinct frame times in the window."""
    out = {}
    for s, tk in PERP_OF.items():
        mv = []
        for k in range(1, len(T)):
            m, _ = move_bp(T, PR, k + 1, tk, 1)      # frames k and k-1: one tick
            if m is not None:
                mv.append(abs(m))
        med = statistics.median(mv) if mv else None
        out[s] = (med, None if med is None else med / X_DIV, len(mv))
    return out


# --------------------------------------------------------------------------------------------------------- verdict
def verdict3(cell, looks, mark=MARK_S, min_days=markout.MIN_DAYS):
    """COPY of markout.verdict with `JUDGED` replaced by this question's three books (mk@touch, join, mk+1): nothing counts
    under min_days days; |t| must pass markout.bar(looks); 80% of days positive; a LEAD must also be positive held to the
    result on 3+ close days. A CLOSED book is t at or under -bar. mk@touch is the first-in-line incumbent: an upper bound."""
    mk = f"+{int(mark)}"
    row = (cell.get("marks") or {}).get(mk) or {}
    days = max([row[b]["days"] for b in BOOKS if b in row] or [0])
    if days < min_days:
        return f"TOO FEW DAYS ({days} of {min_days}): count nothing"
    need, parts = markout.bar(looks), []
    for b in BOOKS:
        r = row.get(b)
        if not r or r["t"] is None or r["days"] < min_days:
            continue
        if r["t"] <= -need:
            parts.append(f"CLOSED {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}, {r['days']} days)")
            continue
        if r["t"] < need or r["mean"] <= 0 or r["pos"] < markout.POS_SHARE * r["days"]:
            continue
        x = ((cell.get("marks") or {}).get("settle") or {}).get(b)
        ok = bool(x and x["days"] >= markout.MIN_SETTLE_DAYS and x["mean"] is not None and x["mean"] > 0)
        if ok:
            parts.append(f"LEAD {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}, positive on {r['pos']} of {r['days']} days), "
                         f"{x['mean']:+.2f}c held to the result ({x['days']} close days)")
        else:
            parts.append(f"not a lead, {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}) but held to the result it is not "
                         f"positive on {markout.MIN_SETTLE_DAYS}+ close days")
    return ("; ".join(parts) if parts else "not told apart from zero") + f" [{looks} looks, bar |t| {need:.2f}]"


# ----------------------------------------------------------------------------------------------------------- cells
def score(steps, outcomes, cfg):
    """One cell for a list of steps: markout.cells on one group, plus the per-book step counts and the mark lags."""
    if not steps:
        return None
    c = markout.cells(steps, outcomes, cfg, by="all", cap=markout.CAP, horizons=HORIZONS)[("all", None)]
    nb = {b: 0 for b in BOOKS}
    marked, lags = 0, []
    for st in steps:
        r = markout.pnl(st, outcomes, cfg, HORIZONS)
        row = r.get(MARK)
        if row is None:
            continue
        marked += 1
        lags.append(r["lag"][MARK])
        for b in BOOKS:
            if b in row and markout.weight(st, b, markout.CAP) > 0:
                nb[b] += 1
    c["nb"], c["marked"] = nb, marked
    c["medlag"] = statistics.median(lags) if lags else None
    return c


def cellfmt(r, nb):
    if not r or r["mean"] is None:
        return f"n={nb:<5d} ."
    t = "" if r["t"] is None else (f" t{r['t']:+.1f}" if r["days"] >= markout.MIN_DAYS else f" t[{r['t']:+.1f}]")
    return f"n={nb:<5d} {r['mean']:+6.2f} ({r['pos']}/{r['days']}d{t}) pool{r['pooled']:+6.2f}"


def setfmt(r):
    if not r or r["mean"] is None:
        return "."
    return f"{r['mean']:+.2f} ({r['pos']}/{r['days']} close days)"


def block(title, buckets, outcomes, cfg, out, verdicts=False):
    """buckets: {bucket: [steps]}; prints one line a bucket."""
    out.append(f"== {title}")
    cs = {}
    for bk in BUCKETS:
        c = score(buckets.get(bk, []), outcomes, cfg)
        cs[bk] = c
        if c is None:
            out.append(f"   {bk:8s} steps 0")
            continue
        dd = c["days"]
        ln = f"   {bk:8s} steps {c['steps']:5d} marked {c['marked']:5d} contracts {c['contracts']:9,.0f} days {dd} lag {c['medlag'] if c['medlag'] is None else round(c['medlag'])}s"
        out.append(ln)
        row = c["marks"].get(MARK) or {}
        for b in BOOKS:
            out.append(f"      {b:9s} {cellfmt(row.get(b), c['nb'][b])}   | held to the result: "
                       f"{setfmt((c['marks'].get('settle') or {}).get(b))}")
        if verdicts:
            out.append(f"      verdict {bk}: {verdict3(c, LOOKS)}")
    return cs


# ------------------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--print-x", action="store_true")
    a = ap.parse_args(argv)
    frames, T, PR, meta = load()
    idx = {t: i for i, t in enumerate(T)}
    out = []
    P = out.append
    xs = perp_x(T, PR)
    if a.print_x:
        for s, (med, x, n) in xs.items():
            print(f"{s:10s} perp {PERP_OF[s]:15s} ticks {n:5d} median|move| {med:.6f} bp  X {x:.6f} bp  X(4dp) {x:.4f}")
        return 0
    for s, (med, x, n) in xs.items():
        if X_BP[s] is None or abs(round(x, 4) - X_BP[s]) > 1e-12:
            raise SystemExit(f"X for {s} is {x:.6f} but the prereg value is {X_BP[s]}: stop")
    pre = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    cfg = None
    try:
        cfg = json.loads((ROOT / "config" / "fund.json").read_text())
    except (OSError, ValueError):
        pass
    outcomes = panel.outcomes(str(DATA))
    ts0 = old_book_ts(frames)
    P("P8 perp-gated maker: is the adverse move into the print the perp having moved first?  (measurement; paper; no bot, no edge claim)")
    P(f"prereg file research/notes/p8-perp-gated-maker-2026-12-30.prereg.txt sha256 {pre}")
    P(f"ledger window {iso(START)} .. {iso(END)} pinned; {len(frames)} frames at {len(T)} distinct times, first {iso(T[0])}, last {iso(T[-1])}; "
      f"{len(outcomes)} outcomes known; mark = {MARK_S} s; unit = UTC day; step weight min(contracts, {markout.CAP:g})")
    P(f"looks = {N_ROWS} rows x {len(BUCKETS)} buckets x {len(BOOKS)} books = {LOOKS}; Bonferroni bar |t| {markout.bar(LOOKS):.2f} "
      f"(markout.bar, never under {markout.T_FLOOR}); nothing counts under {markout.MIN_DAYS} UTC days")
    P("")
    P("=== 0. X: one third of the median absolute perp tick move of each series' perp (bp of ref), from the perps alone, fixed in the prereg")
    for s in LADDERS + (EXTRA,):
        med, x, n = xs[s]
        P(f"   {s:10s} perp {PERP_OF[s]:15s}{' (wholesale PROXY: no perp of the AAA series)' if s in PROXY else ''}"
          f"{' (EXTRA, P7)' if s == EXTRA else ''}: {n} live ticks, median |move| {med:.4f} bp, X = {x:.4f} bp")
    P("")

    # ---- steps per series, annotated
    allsteps, census, allcollected = {}, {}, {}
    for s in LADDERS + (EXTRA,):
        steps, drops = markout.collect(frames, series=[s], horizons=HORIZONS)
        seen, uniq, dup = set(), [], 0
        for st in steps:
            key = (st["id"], st["ts"])
            if key in seen:
                dup += 1
                continue
            seen.add(key)
            uniq.append(st)
        allcollected[s] = uniq
        c = {"collect": len(steps), "drops": drops, "dup": dup, "decided": 0, "nostrike": 0, "noperp": {}, "scored": 0,
             "newer": 0, "oldbook_not_prev": 0, "far": 0, "scored_l2": 0, "noperp_l2": 0}
        kept = []
        for st in uniq:
            m = meta.get(st["id"], {})
            k = idx[st["ts"]]
            if st.get("far"):
                c["far"] += 1
            if m.get("st") is not None and st["ts"] >= m["st"]:
                c["decided"] += 1                        # the instant the outcome is fixed has passed (KXWTI: the ICE print)
                continue
            typ = (m.get("strike") or {}).get("type")
            g = 1 if typ in ("greater", "greater_or_equal") else -1 if typ in ("less", "less_or_equal") else 0
            if not g:
                c["nostrike"] += 1
                continue
            tk = PERP_OF[s]
            mv, why = move_bp(T, PR, k, tk, 1)
            mv2, why2 = move_bp(T, PR, k, tk, 2)
            if mv2 is None:
                c["noperp_l2"] += 1
            if mv is None:
                c["noperp"][why] = c["noperp"].get(why, 0) + 1
                continue
            # the move that hurts a resting bid on the token that was hit: the maker holds -s of YES (+1 long YES),
            # a 'greater' rung gains YES when the perp rises (g=+1), a 'less' rung loses it (g=-1): adverse = s*g*move
            st["adv"] = st["s"] * g * mv
            st["adv2"] = None if mv2 is None else st["s"] * g * mv2
            r = PR[T[k - 1]].get(tk)
            if r[1] - T[k - 1] > LIVE_NEWER_S:
                c["newer"] += 1                          # the paired ref is later than the frame's own ts: the old perp clock
            if ts0.get((st["id"], st["ts"])) is not None and abs(ts0[(st["id"], st["ts"])] - T[k - 1]) > 1.0:
                c["oldbook_not_prev"] += 1
            c["scored"] += 1
            kept.append(st)
        allsteps[s], census[s] = kept, c

    P("=== 1. step census (steps are markout.collect's, one series at a time, marks at 300 s)")
    P("   series       collect steps | dropped by collect: inside(ambiguous side) one-sided no-last old-book | duplicates | decided(st) | strike dir unknown | perp not live | scored (far from a close) | paired ref newer than its quote | old book not the previous frame")
    for s in LADDERS + (EXTRA,):
        c = census[s]
        d = c["drops"]
        nop = sum(c["noperp"].values())
        P(f"   {s:10s} {c['collect']:6d} | {d['inside']:6d} {d['one_sided']:6d} {d['no_last']:6d} {d['old_book']:6d} | {c['dup']:3d} | {c['decided']:5d} | {c['nostrike']:3d} | {nop:5d} | {c['scored']:6d} ({c['far']}) | {c['newer']:6d} | {c['oldbook_not_prev']:3d}")
        if c["noperp"]:
            P("              perp not live: " + ", ".join(f"{k} {v}" for k, v in sorted(c["noperp"].items())))
    tot = lambda key: sum(census[s][key] for s in LADDERS)  # noqa: E731
    P(f"   seven ladders: collect {tot('collect')}, ambiguous side dropped (inside the old spread) {sum(census[s]['drops']['inside'] for s in LADDERS)}, "
      f"one-sided {sum(census[s]['drops']['one_sided'] for s in LADDERS)}, no last {sum(census[s]['drops']['no_last'] for s in LADDERS)}, "
      f"old book over 200 s {sum(census[s]['drops']['old_book'] for s in LADDERS)}, duplicates {tot('dup')}, decided {tot('decided')}, "
      f"perp not live {sum(sum(census[s]['noperp'].values()) for s in LADDERS)}, scored {tot('scored')}")
    # tie-out with the tool itself
    cs_m, info = markout.run(str(DATA), list(LADDERS) + [EXTRA], "series", None, HORIZONS, markout.CAP, START, END, cfg)
    tie = {k[0]: c["steps"] for k, c in cs_m.items()}
    P("   tie-out with markout.run (same window, by series): " + ", ".join(f"{s} {tie.get(s, 0)} vs {census[s]['collect']}" for s in LADDERS + (EXTRA,))
      + ("  [identical]" if all(tie.get(s, 0) == census[s]["collect"] for s in LADDERS + (EXTRA,)) else "  [DIFFERENT: read before using anything below]"))
    P("")
    days_all = {}
    for s in LADDERS:
        for st in allsteps[s]:
            days_all.setdefault(markout._day(st["ts"]), 0)
            days_all[markout._day(st["ts"])] += 1
    P("   scored steps per UTC day (seven ladders): " + ", ".join(f"{d} {n}" for d, n in sorted(days_all.items()))
      + f";  far-from-close steps exist from {iso(info.get('first_far'))}")
    coll_days = {}
    for s in LADDERS:
        for st in allcollected[s]:
            coll_days[markout._day(st["ts"])] = coll_days.get(markout._day(st["ts"]), 0) + 1
    P("   steps per UTC day that collect found (seven ladders, duplicates removed): " + ", ".join(f"{d} {n}" for d, n in sorted(coll_days.items()))
      + "  (the difference to the scored count is the steps of days with the perp closed, decided steps and unusable perp ticks)")
    P("")

    def bucketize(steps, key="adv", s_of=None):
        bk = {b: [] for b in BUCKETS}
        for st in steps:
            v = st.get(key)
            if v is None:
                continue
            X = X_BP[st["series"]]
            b = "AGAINST" if v > X else "WITH" if v < -X else "QUIET"
            bk[b].append(st)
            bk["ALL"].append(st)
        return bk

    P("=== 2. the tables: cents a contract net of fee at +300 s; n = steps in the book (join: only steps that cleared the displayed queue; mk+1: only old spread 2+ ticks);")
    P("       mean of the UTC-day means (positive days/days; t of the daily mean, in [brackets] when under 6 days = information, NOT counted); pool = the weight-pooled mean over all steps")
    P("       AGAINST = the perp moved against the quote that was hit by more than X over the previous tick; WITH = the same size in its favour; QUIET = within X; ALL = the three together")
    P("")
    pooled7 = {b: [] for b in BUCKETS}
    rows = {}
    for s in LADDERS:
        bk = bucketize(allsteps[s])
        for b in BUCKETS:
            pooled7[b].extend(bk[b])
        rows[s] = block(f"{s}  (perp {PERP_OF[s]}, X {X_BP[s]:.4f} bp)" + ("  [wholesale proxy]" if s in PROXY else ""), bk, outcomes, cfg, out)
    P("")
    rows["POOL7"] = block("POOL7: the seven ladders pooled (units: UTC days of the pooled steps)", pooled7, outcomes, cfg, out, verdicts=True)
    P("")
    bkc = bucketize(allsteps[EXTRA])
    rows[EXTRA] = block(f"{EXTRA}  EXTRA (P7's; not in the pool; perp {PERP_OF[EXTRA]}, X {X_BP[EXTRA]:.4f} bp)", bkc, outcomes, cfg, out)
    P("")
    P("=== 3. secondary views, pooled seven, pre-registered and counted in the looks")
    mid = {b: [st for st in pooled7[b] if markout.split_of(st, "band") == "15-85c"] for b in BUCKETS}
    rows["MID"] = block("POOL7, rungs traded between 15c and 85c only (the deep rungs have almost no perp delta)", mid, outcomes, cfg, out, verdicts=True)
    P("")
    lag2 = {b: [] for b in BUCKETS}
    for s in LADDERS:
        for st in allsteps[s]:
            v = st.get("adv2")
            if v is None:
                continue
            Xs = X_BP[s]
            b = "AGAINST" if v > Xs else "WITH" if v < -Xs else "QUIET"
            lag2[b].append(st)
            lag2["ALL"].append(st)
    rows["LAG2"] = block("POOL7, perp move taken one tick EARLIER still (frames k-2 and k-3: the lower bound of the perp clock, the index can never be newer than the quote)",
                         lag2, outcomes, cfg, out, verdicts=True)
    P("")

    # ---- reading aid: the counts that say how much flow a pull rule would skip
    P("=== 4. how much of the flow each bucket is (POOL7, steps / contracts)")
    ta = sum(rows["POOL7"][b]["steps"] for b in ("AGAINST", "QUIET", "WITH") if rows["POOL7"][b])
    for b in ("AGAINST", "QUIET", "WITH"):
        c = rows["POOL7"][b]
        if c:
            P(f"   {b:8s} {c['steps']:5d} steps ({100.0 * c['steps'] / ta:4.1f}%), {c['contracts']:10,.0f} contracts")
    P("   descriptive differences of the pooled day-means at +300 s (cents; not looks, no t):")
    for key, name in (("POOL7", "seven ladders"), ("MID", "seven ladders, 15-85c")):
        for b in BOOKS:
            m = {}
            for bk in ("AGAINST", "QUIET", "WITH"):
                c = rows[key][bk]
                r = ((c or {}).get("marks") or {}).get(MARK, {}).get(b)
                m[bk] = None if not r else r["mean"]
            fm = lambda v: "   n/a" if v is None else f"{v:+6.2f}"  # noqa: E731
            dq = None if m["AGAINST"] is None or m["QUIET"] is None else m["AGAINST"] - m["QUIET"]
            dw = None if m["WITH"] is None or m["QUIET"] is None else m["WITH"] - m["QUIET"]
            P(f"   {name:24s} {b:9s} AGAINST {fm(m['AGAINST'])}  QUIET {fm(m['QUIET'])}  WITH {fm(m['WITH'])}   AGAINST-QUIET {fm(dq)}  WITH-QUIET {fm(dw)}")
    P("")

    # ---- verdict lines
    P("=== 5. verdict lines (markout's logic, three books; the bar covers every cell printed above)")
    for key, name in (("POOL7", "seven ladders"), ("MID", "seven ladders, 15-85c"), ("LAG2", "seven ladders, lag-2 perp")):
        for b in BUCKETS:
            c = rows[key][b]
            P(f"   {name:26s} {b:8s}: {'no steps' if c is None else verdict3(c, LOOKS)}")
    # per-series flags
    P("   per series (same rule): " + "; ".join(f"{s} " + "/".join((verdict3(rows[s][b], LOOKS).split(' (')[0].split(':')[0] if rows[s][b] else "none")
                                                                for b in ("AGAINST", "QUIET", "WITH")) for s in LADDERS + (EXTRA,)))
    P("")
    P("=== 6. caveats")
    nd = len(days_all)
    P(f"   - DAYS: the near-close frames exist from 2026-12-27, the `pv` rows (far from a close) from 2026-12-29 19Z; this window has {nd} UTC days with scored steps "
      f"({', '.join(sorted(days_all))}; 2026-12-30 is partial, to 21:45Z; 2026-12-27 is a Sunday: its steps are almost all AAA gas and diesel with the energy perps closed, none scored). "
      f"Nothing counts under {markout.MIN_DAYS} days: every t above is information only, and a t of two or three day-means says nothing. Steps of one tick and nested rungs of one event share one perp move: "
      "the effective sample is the number of perp moves and days, far below the step counts.")
    P("   - PERP CLOCK: each step row (frame k) is paired with the PREVIOUS frame's ref (frame k-1) against the one before it (k-2): the quote read at k-1, the tick before the step; never the "
      "row's own frame. Frames recorded before 2026-12-29 07:26Z carry a ref 18 to 68 s NEWER than their own quotes, so a step in the first half of its interval can be paired with an index that already "
      f"contains it; 'paired ref newer than its quote' above counts those steps. Section 3 'LAG2' reruns the pooled cells with the perp one tick older (the bound that cannot flatter).")
    P("   - mk@touch is first in line: an UPPER bound on a resting order's markout (the incumbent). join is behind the displayed queue; mk+1 exists only where the old spread was 2+ ticks. "
      "The fill of a resting order is not modelled beyond that.")
    P("   - AMBIGUOUS side: a step whose last price lies inside the old spread is dropped by markout.collect (counted above as `inside`), as are one-sided old books, steps without a last price, and old books over 200 s; "
      "decided KXWTI steps (after the ICE print) and steps with no live perp are dropped here and counted.")
    P("   - KXAAAGASD and KXDIESELD have no perp of their own (retail prints, one a day): their perp is the wholesale RBOB / diesel perp, P4's pairing, a proxy with a lag of days; KXCOPPERD is P7's and printed apart.")
    P("   - A far-from-close mark is the market's next recorded row at or after +300 s (a volume-step row, or the next 30-minute frame, at most 1,900 s later): the real lag is printed per cell.")
    P("   - Deep rungs (under 15c, over 85c) have almost no delta to the perp; section 3 'MID' restricts the pool to rungs traded at 15-85c.")
    P(f"   - LOOKS: {LOOKS} cells (the {N_ROWS} rows listed, 4 buckets, 3 books); bar |t| {markout.bar(LOOKS):.2f}.")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
