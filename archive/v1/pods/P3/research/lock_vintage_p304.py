"""P3-04 lock vintage audit: is the 3-leg lock P&L real, or a mixed-vintage paper artifact?

Read-only on data/. Run from the repo root after scripts/sync_data.sh:
    python3 pods/P3/research/lock_vintage_p304.py

For every P3-04 lock event (fills tagged `lock`, grouped by tick timestamp and subject = underlying + close code)
it splits the rows into 3-leg sets (bracket, YES threshold, NO threshold, in the order lock() emits them), and per leg
reports qty, VWAP, fee, whether it filled to the set's largest leg, and which book vintage the broker filled it from.

Vintage evidence, strongest first (primary classification uses only same-tick facts, no later data):
  1. same-tick recorded book (data/episodes/<day>/steps.jsonl.gz, slow ticks only, |dt| <= 5 s): a multi-level book,
     or a single level that differs from the same-tick summary in data/snaps, means depth `lv` was attached
     ('depth'); a single level equal to the summary is 'summary' (CRO convention; a 1-level depth book equal to
     the summary cannot be told apart); a market absent from the step is 'unknown'.
  2. the fills themselves: a leg that filled at two or more prices walked a depth ladder ('depth'); a threshold leg
     that filled at or below its own summary mid (the `fair` lock() logs is the summary mid, and the summary ask is
     strictly above the mid) filled below its summary-ask limit, which only a depth level allows ('depth').
     Nothing in a fill can prove a summary fill, so without a recorded book a leg is 'unknown'.
Context only (not used to classify): whether any bot held the market before the tick (held markets get depth requested,
engine/fetch.py tier 1), and the book status in the nearest slow step before and after the tick.

Booked edge per set = q * (payout - sum of leg VWAPs) - fees pro rata to q. Settlement P&L = legs held to settlement
(qty * (token payout - VWAP) - fee), from data/meta/settled.json; matched-set part and naked remainder are split.
P8 overlap: every P8 fill on the same tick (|dt| < 1 s) in any of the event's markets.
"""
import collections
import datetime
import glob
import gzip
import json
import os
import re

LOCK_PAYOUT = {"Y": 1.0, "N": 2.0}      # bracket side -> set payout (YES set pays 1, mirror pays 2)


def T(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime("%m-%d %H:%M:%S")


def tick_of(inst):
    return inst[2:-2]


def tok_side(inst):
    return inst[-1]


# ------------------------------------------------------------------ load
A = [json.loads(ln) for f in sorted(glob.glob("data/fills/*.jsonl")) for ln in open(f) if ln.strip()]
META, STEPS, SETTLE_EP = {}, [], {}
for d in sorted(glob.glob("data/episodes/*/")):
    try:
        META.update(json.load(open(d + "metadata.json")).get("markets", {}))
    except (OSError, ValueError):
        pass
    try:
        STEPS += [json.loads(ln) for ln in gzip.open(d + "steps.jsonl.gz", "rt") if ln.strip()]
    except (OSError, EOFError):
        pass
    if os.path.exists(d + "settlement.json"):
        SETTLE_EP.update(json.load(open(d + "settlement.json")))
STEPS.sort(key=lambda s: s["ts"])
SNAPS = {}
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f, "rt"))
    SNAPS[s["ts"]] = {m["id"][2:]: m for m in s.get("markets", [])}
SETTLED = {k[2:]: v[0] for k, v in json.load(open("data/meta/settled.json")).items()}
for k, v in SETTLE_EP.items():
    SETTLED.setdefault(k, v)


INFERRED = set()


def bracket_result_from_thresholds(t):
    """A bracket [lo, hi] settles 1{S > lo-} - 1{S > hi}: infer it from its two sibling thresholds when the
    bracket itself is not in the settlement files (nobody held it at close). Marked as inferred in the output."""
    st = (META.get(t) or {}).get("strike") or {}
    if st.get("type") != "between":
        return None
    und, code = subject(t)
    res = {}
    for tt, m in META.items():
        k = (m.get("strike") or {})
        if re.match(r"^KX%sD-%s-T" % (und, code), tt) and tt in SETTLED and k.get("floor") is not None:
            for name, ref in (("lo", st["floor"]), ("hi", st["cap"])):
                if abs(k["floor"] - ref) <= 0.011:
                    res[name] = float(SETTLED[tt])
    if "lo" in res and "hi" in res:
        return res["lo"] - res["hi"]
    return None


def payout(inst):
    t = tick_of(inst)
    r = SETTLED.get(t)
    if r is None:
        r = bracket_result_from_thresholds(t)
        if r is None:
            return None
        INFERRED.add(t)
    return float(r) if tok_side(inst) == "Y" else 1.0 - float(r)


def strike(t):
    m = META.get(t)
    if m and m.get("strike"):
        return m["strike"]
    mm = re.search(r"-([BT])([\d.]+)$", t)
    if mm and mm.group(1) == "T":
        return {"type": "greater", "floor": float(mm.group(2)), "cap": None}
    return None


def is_bracket(t):
    return re.match(r"^KX(BTC|ETH)-", t) is not None


def subject(t):
    mm = re.match(r"^KX(BTC|ETH)D?-(\w+?)-", t)
    return (mm.group(1), mm.group(2))


# ------------------------------------------------------------------ positions of every bot (held-before hint)
def held_before(ticker, ts):
    q = collections.Counter()
    for e in A:
        if e["ts"] >= ts - 1e-6 or tick_of(e["inst"]) != ticker:
            continue
        if e["side"] == "buy":
            q[(e["bot"], e["inst"])] += e["qty"]
        elif e["side"] in ("sell", "settle"):
            q[(e["bot"], e["inst"])] -= e["qty"]
    return sorted({b for (b, _), v in q.items() if v > 1e-9})


# ------------------------------------------------------------------ book vintage
def book_status(step, ticker):
    """'depth' / 'summary' / None (market not recorded in that step)."""
    b = step["books"].get(ticker)
    if b is None:
        return None
    if len(b.get("yes") or []) > 1 or len(b.get("no") or []) > 1:
        return "depth"
    snap = None
    for ts, mk in SNAPS.items():
        if abs(ts - step["ts"]) < 5:
            snap = mk.get(ticker)
            break
    if snap is not None:
        y, n = b.get("yes") or [], b.get("no") or []
        if (y and snap.get("yb") is not None and abs(y[0][0] - snap["yb"]) > 1e-9) or \
                (n and snap.get("nb") is not None and abs(n[0][0] - snap["nb"]) > 1e-9):
            return "depth"
    return "summary"


def same_step(ts):
    return next((s for s in STEPS if abs(s["ts"] - ts) <= 5), None)


def neighbours(ts):
    prev = [s for s in STEPS if s["ts"] < ts - 5]
    nxt = [s for s in STEPS if s["ts"] > ts + 5]
    return (prev[-1] if prev else None), (nxt[0] if nxt else None)


def leg_vintage(leg, ts):
    """Primary (same-tick) evidence for a filled leg."""
    st = same_step(ts)
    if st is not None:
        s = book_status(st, leg["t"])
        if s is not None:
            return s, "recorded book"
    if len(leg["prices"]) > 1:
        return "depth", "walked %d prices" % len(leg["prices"])
    if leg["role"] != "b" and leg["fair_side"] is not None and leg["vwap"] <= leg["fair_side"] + 1e-9:
        return "depth", "px <= summary mid"
    return "unknown", "no book at tick"


# ------------------------------------------------------------------ build sets
lock_rows = [e for e in A if e["bot"] == "P3-04" and e["tag"] == "lock" and e["side"] == "buy"]
by_tick = collections.defaultdict(list)
for e in lock_rows:
    by_tick[(e["ts"], subject(tick_of(e["inst"])))].append(e)

ROLE_IDX = {"b": 0, "y": 1, "n": 2}


def role(inst):
    t = tick_of(inst)
    if is_bracket(t):
        return "b"
    return "y" if tok_side(inst) == "Y" else "n"


def geometry_ok(cur, r, inst):
    """Would a threshold row fit the set's bracket? YES set: Y-thr = cap, N-thr = floor; NO set: Y-thr = floor, N-thr = cap."""
    if not cur["b"]:
        return True
    bt = tick_of(cur["b"][0]["inst"])
    bs, ts_ = strike(bt), strike(tick_of(inst))
    if not bs or not ts_ or bs.get("floor") is None or bs.get("cap") is None:
        return True
    w = bs["cap"] - bs["floor"]
    tol = 0.05 * w + 0.011
    want = bs["cap"] if (tok_side(cur["b"][0]["inst"]) == "Y") == (r == "y") else bs["floor"]
    return abs(ts_["floor"] - want) <= tol


def split_sets(rows):
    sets, cur, last = [], None, -1
    for e in rows:
        r = role(e["inst"])
        i = ROLE_IDX[r]
        same_tok = cur is not None and cur[r] and cur[r][0]["inst"] == e["inst"]
        if cur is None or i < last or (i == last and not same_tok) or (i > last and not geometry_ok(cur, r, e["inst"])):
            cur = {"b": [], "y": [], "n": []}
            sets.append(cur)
        cur[r].append(e)
        last = i
    return sets


def infer_set(s, und, code):
    """Fill in the bracket side / missing tickers from the legs present."""
    btok = s["b"][0]["inst"] if s["b"] else None
    ytok = s["y"][0]["inst"] if s["y"] else None
    ntok = s["n"][0]["inst"] if s["n"] else None
    bside = tok_side(btok) if btok else None
    yk = strike(tick_of(ytok))["floor"] if ytok else None
    nk = strike(tick_of(ntok))["floor"] if ntok else None
    if bside is None and yk is not None and nk is not None:
        bside = "Y" if yk > nk else "N"
    cands = []
    if btok is None:
        for t, m in META.items():
            st = m.get("strike") or {}
            if not is_bracket(t) or subject(t) != (und, code) or st.get("type") != "between":
                continue
            tol = 0.05 * (st["cap"] - st["floor"]) + 0.011
            lo_k, hi_k = (nk, yk) if bside == "Y" else (yk, nk)
            ok = all(k is None or abs(k - ref) <= tol for k, ref in ((lo_k, st["floor"]), (hi_k, st["cap"])))
            if bside is None:   # lone threshold leg: bracket must touch its strike
                k = yk if yk is not None else nk
                ok = abs(k - st["floor"]) <= tol or abs(k - st["cap"]) <= tol
            if ok:
                cands.append(t)
    return bside, sorted(cands)


def leg_summary(rows, r):
    q = sum(e["qty"] for e in rows)
    vw = sum(e["qty"] * e["px"] for e in rows) / q
    fee = sum(e["fee"] for e in rows)
    fair = rows[0].get("fair")
    fs = None if fair is None else (fair if tok_side(rows[0]["inst"]) == "Y" else 1.0 - fair)
    return {"t": tick_of(rows[0]["inst"]), "inst": rows[0]["inst"], "role": r, "qty": q, "vwap": vw, "fee": fee,
            "prices": sorted({e["px"] for e in rows}), "fair_side": fs}


events = []
for (ts, (und, code)), rows in sorted(by_tick.items()):
    for s in split_sets(rows):
        bside, cands = infer_set(s, und, code)
        legs = [leg_summary(s[r], r) for r in ("b", "y", "n") if s[r]]
        missing = [r for r in ("b", "y", "n") if not s[r]]
        qmax = max(l["qty"] for l in legs)
        qset = min(l["qty"] for l in legs) if not missing else 0
        full = not missing and all(abs(l["qty"] - qmax) < 1e-9 for l in legs)
        for l in legs:
            l["full"] = abs(l["qty"] - qmax) < 1e-9
            l["vint"], l["why"] = leg_vintage(l, ts)
            l["held"] = [b for b in held_before(l["t"], ts)]
            p, n = neighbours(ts)
            l["prev"] = (book_status(p, l["t"]) or "-", round((ts - p["ts"]) / 60)) if p else None
            l["next"] = (book_status(n, l["t"]) or "-", round((n["ts"] - ts) / 60)) if n else None
            l["pay"] = payout(l["inst"])
        vs = {l["vint"] for l in legs}
        if vs == {"depth"}:
            vint = "all-depth"
        elif "depth" in vs and "summary" in vs:
            vint = "mixed"
        elif vs == {"summary"}:
            vint = "all-summary"
        else:
            vint = "unknown"
        pay = LOCK_PAYOUT.get(bside) if bside else None
        booked = None
        if qset > 0 and pay is not None:
            booked = qset * (pay - sum(l["vwap"] for l in legs)) - sum(l["fee"] * qset / l["qty"] for l in legs)
        settle = None
        if all(l["pay"] is not None for l in legs):
            settle = sum(l["qty"] * (l["pay"] - l["vwap"]) - l["fee"] for l in legs)
            m_settle = sum(qset * (l["pay"] - l["vwap"]) - l["fee"] * qset / l["qty"] for l in legs) if qset else 0.0
        else:
            m_settle = None
        later = [e for e in A if e["bot"] == "P3-04" and e["side"] == "sell" and e["ts"] > ts
                 and e["inst"] in {l["inst"] for l in legs}]
        mkts = {l["t"] for l in legs} | set(cands)
        p8 = [e for e in A if e["bot"].startswith("P8-") and abs(e["ts"] - ts) < 1 and tick_of(e["inst"]) in mkts]
        p8_subj = [e for e in A if e["bot"].startswith("P8-") and abs(e["ts"] - ts) < 1
                   and subject(tick_of(e["inst"])) == (und, code) if re.match(r"^KX(BTC|ETH)D?-", tick_of(e["inst"]))]
        close = None
        for l in legs:
            c = (META.get(l["t"]) or {}).get("close")
            if c:
                close = c
        events.append({"ts": ts, "und": und, "code": code, "bside": bside, "pay": pay, "legs": legs, "missing": missing,
                       "cands": cands, "qset": qset, "full": full, "vint": vint, "booked": booked, "settle": settle,
                       "m_settle": m_settle, "later": later, "p8": p8, "p8_subj": p8_subj, "close": close})

# ------------------------------------------------------------------ report
print("P3-04 lock vintage audit. Lock fill rows: %d. Sets: %d. Slow steps on record: %d (%s .. %s)." % (
    len(lock_rows), len(events), len(STEPS), T(STEPS[0]["ts"]), T(STEPS[-1]["ts"])))
print("Lock ticks with a recorded book within 5 s: %d of %d." % (
    sum(1 for t in sorted({e["ts"] for e in events}) if same_step(t)), len({e["ts"] for e in events})))
print()
for i, ev in enumerate(events, 1):
    ttc = "" if ev["close"] is None else " (%.0f min to close)" % ((ev["close"] - ev["ts"]) / 60)
    kind = {"Y": "YES-bracket set, pays 1", "N": "NO-bracket set, pays 2"}.get(ev["bside"], "set type unknown")
    print("#%d %sZ  %s %s%s  %s" % (i, T(ev["ts"]), ev["und"], ev["code"], ttc, kind))
    for l in ev["legs"]:
        pr = "/".join("%.2f" % p for p in l["prices"])
        mid = "" if l["role"] == "b" or l["fair_side"] is None else " smid %.4f (px-smid %+.4f)" % (
            l["fair_side"], l["vwap"] - l["fair_side"])
        nb = " ".join("%s:%s(%dm)" % (k, v[0], v[1]) for k, v in (("prev", l["prev"]), ("next", l["next"])) if v)
        print("   %-5s %-30s qty %3.0f px %s fee %.2f%s %-7s vintage=%s [%s] held-before=%s book %s settles %s%s" % (
            {"b": "brkt", "y": "thrY", "n": "thrN"}[l["role"]], l["inst"][2:], l["qty"], pr, l["fee"], mid,
            "full" if l["full"] else "PARTIAL", l["vint"], l["why"], ",".join(l["held"]) or "none", nb,
            "open" if l["pay"] is None else "%.0f" % l["pay"], " (inferred from thresholds)" if l["t"] in INFERRED else ""))
    for r in ev["missing"]:
        extra = (" candidates: " + ", ".join(ev["cands"])) if r == "b" and ev["cands"] else ""
        print("   %-5s (no fill)%s" % ({"b": "brkt", "y": "thrY", "n": "thrN"}[r], extra))
    sb = "n/a" if ev["booked"] is None else "%+.2f" % ev["booked"]
    ss = "open" if ev["settle"] is None else "%+.2f" % ev["settle"]
    ms = "" if ev["m_settle"] is None else " (matched %+.2f, naked %+.2f)" % (ev["m_settle"], ev["settle"] - ev["m_settle"])
    print("   => %s, %s; matched sets %.0f; booked edge %s; held-to-settlement %s%s" % (
        "FULL" if ev["full"] else "PARTIAL", ev["vint"], ev["qset"], sb, ss, ms))
    if ev["later"]:
        print("   later P3-04 sells of these tokens (position may also hold quote fills): " + "; ".join(
            "%s %s x%.0f @%.2f" % (T(e["ts"]), e["inst"][2:], e["qty"], e["px"]) for e in ev["later"]))
    if ev["p8"]:
        print("   P8 same tick, same markets: " + "; ".join("%s %s x%.0f @%.2f [%s]%s" % (
            e["bot"], e["inst"][2:], e["qty"], e["px"], e["tag"],
            " SAME TOKEN" if e["inst"] in {l["inst"] for l in ev["legs"]} else "") for e in ev["p8"]))
    else:
        others = len(ev["p8_subj"])
        print("   P8 same tick, same markets: none%s" % (" (%d P8 fills elsewhere in this subject)" % others if others else ""))
    print()

# totals
def cls(ev):
    if not ev["full"]:
        return "partial (any vintage)"
    return {"all-depth": "all-depth full sets", "mixed": "mixed full sets", "all-summary": "all-summary full sets"}.get(
        ev["vint"], "unknown full sets")


ORDER = ["all-depth full sets", "mixed full sets", "all-summary full sets", "partial (any vintage)", "unknown full sets"]
tot = {k: collections.Counter() for k in ORDER}
for ev in events:
    c = tot[cls(ev)]
    c["n"] += 1
    c["sets"] += ev["qset"]
    c["legs"] += sum(l["qty"] for l in ev["legs"])
    c["booked"] += ev["booked"] or 0.0
    c["settle"] += ev["settle"] or 0.0
    c["m_settle"] += ev["m_settle"] or 0.0
    c["open"] += ev["settle"] is None
print("Totals by class (partial overrides vintage). booked = matched sets only; settlement = all filled legs held to settlement.")
print("%-24s %6s %9s %13s %11s %12s %14s %5s" % ("class", "events", "set qty", "leg contracts", "booked $", "settlement $",
                                                   "of it matched $", "open"))
for k in ORDER:
    c = tot[k]
    print("%-24s %6d %9.0f %13.0f %+11.2f %+12.2f %+14.2f %5d" % (k, c["n"], c["sets"], c["legs"], c["booked"], c["settle"],
                                                                 c["m_settle"], c["open"]))
a = sum(tot.values(), collections.Counter())
print("%-24s %6d %9.0f %13.0f %+11.2f %+12.2f %+14.2f %5d" % ("ALL", a["n"], a["sets"], a["legs"], a["booked"], a["settle"],
                                                             a["m_settle"], a["open"]))
print()
vt = collections.Counter((l["role"], l["vint"], l["why"]) for ev in events for l in ev["legs"])
print("Leg evidence counts (role, vintage, why):")
for k, v in sorted(vt.items()):
    print("  ", k, v)
print("Events overlapping a P8 fill on the same tick and market: %d of %d." % (sum(1 for ev in events if ev["p8"]), len(events)))
