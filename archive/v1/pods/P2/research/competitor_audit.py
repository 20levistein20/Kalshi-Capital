#!/usr/bin/env python3
"""P2 competitor audit (LESSONS ## P6-08): is each live P2 maker a "quote only books nobody else is making" maker?

Read-only, stdlib only. Usage (from the repo root; DH = a bare clone of the data branch, e.g. `git clone --bare
--single-branch -b data <repo> DH`, or any repo that has a `data` ref):

    python3 pods/P2/research/competitor_audit.py DH            # summary tables (what competitor_audit.md quotes)
    python3 pods/P2/research/competitor_audit.py DH -v         # + one line per ended episode

Inputs, all read from the `data` ref of DH (never written):
  every commit:  health.json (ts, tick), accounts/P2-0{3,4,5,6}.json (resting `orders`, `mem` holds, positions)
  tip:           fills/*.jsonl (the bots' own fills), snaps/*/*.json.gz (engine book snapshots, ~30 min, top of book,
                 vol, vol24; markets with vol24 == 0 are dropped by the recorder), episodes/*/steps.jsonl.gz (the
                 recorder's public trade tape for <= 150 markets per 30-min step; may be incomplete)
  repo:          strategies/p2_maker/*.py (PARAMS + helper functions, imported, so the gates are the shipped ones),
                 fund/roster.json (per-bot param overrides: P2-03 max_settle_days 20, P2-05 AUS/DEN/LAX only)

Method
  Episode   per bot and market: a maximal run of consecutive ledger commits (one per fast tick, ~6 min) at which the bot
            has >= 1 resting order on that market. Orders that lived < 1 commit are invisible. Duration = ts(first commit
            without an order) - ts(first commit with one), i.e. on the commit grid (+- one step at each end).
  End       classified at the first commit without an order (c_e), gates in this order:
              hold     the bot's own tick-counted hold in mem at c_e covers the market/event (P2-03 pulled; P2-04 hold
                       E|event; P2-05 pull[event]; P2-06 hold[event] or hold[market])
              window   the strategy's own time gate at c_e (call-day cutoff / TSA release window + stop_h/lead_h / KXHIGH
                       observation-day cutoff / close - 25 h)
              filled   a fill of this bot on the market between the last quoted commit and c_e
              band     mid/fair left the band, from the bot's own mem at c_e (P2-04 emean, P2-05 mids normalised, P2-06
                       mids normalised: exact at commit resolution); else from the snap below
              snap     first engine snap after the last quoted commit (lag to c_e printed): spread < min_spread
                       ("narrowed"), one-sided, band (P2-03 mid; P2-06 YES ask outside 13-18c), or still eligible
                       ("unknown: eligible at snap"); no snap within 35 min of c_e or market absent -> "unknown: no snap"
  Narrowed  the bot's last quotes (YES bid / YES ask, from its orders at the last quoted commit, fair = the order's
            YES fair) vs the narrowed snap book: is the new touch strictly inside the bot's bid, ask, both? New spread vs
            the bot's own edge (fair - bid, ask - fair). Then the recorder tape (a SAMPLE: it keeps a variable slice
            of each 30-min step) for that market in the first 60 min after the last quoted commit (or until
            re-quoted): contracts printed strictly inside the bot's last quotes (at a competitor's price) vs
            at/through the bot's last level, and prints reaching the bot's OWN price rule applied to the narrowed book
            with min_spread removed (counterfactual "quote at the touch"; prints, not fills: no queue, no 0.5 print
            fraction), with their markout vs the YES mid of the first snap >= 30 min after the print.
  Volume    consecutive snaps <= 45 min apart, universe market at the first: dv = vol(t1) - vol(t0), split by whether
            the book was eligible at t0 (where the takers trade: gapped books vs competed books).
  Eligible  (a) snap replay of the stateless gates (scope, window, two-sided, band, P2-04 vol24/monotone) = universe;
            + spread >= min_spread = eligible (P2-06: YES ask in 13-18c). NWS gates, caps and rank cut-offs are not
            replayed. (b) commit level, from mem (P2-04 emean, P2-05 mids): market-commits in band, in window, not held
            = universe; with a resting order = quoted.
  Fills     each maker fill is placed in the episode whose commit span contains it: minutes since episode start and
            whether it came before the episode's 2nd commit ("first step"); own-fill markout vs the YES mid of the first
            snap >= 30 min after the fill (same horizon as the counterfactual).
"""
import collections
import gzip
import json
import math
import os
import statistics as st
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
from engine.model import Market  # noqa: E402
from strategies.p2_maker import p2_mention_noskew as S3  # noqa: E402
from strategies.p2_maker import p2_tsa_ladder as S4  # noqa: E402
from strategies.p2_maker import p2_wx_ladder as S5  # noqa: E402
from strategies.p2_maker import p2_wx_shoulder_no as S6  # noqa: E402

BOTS = ["P2-03", "P2-04", "P2-05", "P2-06"]
CLS = {"P2-03": S3.MentionNoSkewMaker, "P2-04": S4.TsaLadderMaker, "P2-05": S5.WeatherLadderMaker,
       "P2-06": S6.WeatherShoulderNoMaker}
EPS = 1e-9
MAXLAG = 35 * 60


class Git:
    def __init__(self, repo):
        self.repo = repo
        self.p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE)

    def get(self, spec):
        self.p.stdin.write((spec + "\n").encode())
        self.p.stdin.flush()
        hdr = self.p.stdout.readline().decode()
        if hdr.strip().endswith("missing"):
            return None
        n = int(hdr.split()[2])
        data = self.p.stdout.read(n)
        self.p.stdout.read(1)
        return data

    def run(self, *a):
        return subprocess.run(["git", "-C", self.repo, *a], capture_output=True, text=True, check=True).stdout


def q(xs, f):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * f
    lo = math.floor(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def params():
    ro = json.load(open(os.path.join(ROOT, "fund", "roster.json")))
    items = ro if isinstance(ro, list) else (ro.get("bots") or list(ro.values()))
    over = {b.get("id"): (b.get("params") or {}) for b in items if isinstance(b, dict)}
    return {b: CLS[b](over.get(b)) for b in BOTS}


def in_scope(b, P, series):
    s = series or ""
    if b == "P2-03":
        return s.startswith(tuple(P.series))
    return s in set(P.series)


def mkt_of(inst):
    return inst[:-2] if inst.endswith((":Y", ":N")) else inst


def ev_of(mk):
    return mk.rsplit("-", 1)[0]


# ---------------------------------------------------------------- strategy time gates (copied from each on_tick)
def window_out(b, P, meta, now):
    close = meta.get("close")
    end = meta.get("exp") or close
    ev = meta.get("event") or ""
    if b == "P2-03":
        d = S3.call_day(ev)
        if d is None or d - now > P.lead_days * 86400.0 or now >= d + P.cutoff_utc_h * 3600.0:
            return "call-day window"
        if end is None or end - now > P.max_settle_days * 86400.0:
            return "settle horizon"
        return None
    if b == "P2-04":
        hr = (now % 86400.0) / 3600.0
        if P.rel_utc[0] <= hr < P.rel_utc[1]:
            return "release window"
        left = close - now
        if left < P.stop_h.get(meta.get("series"), 1e9) * 3600.0 or left > P.lead_h.get(meta.get("series"), 0.0) * 3600.0:
            return "stop_h/lead_h"
        if end - now > P.max_settle_days * 86400.0:
            return "settle horizon"
        return None
    if b == "P2-05":
        date = S5.obs_date(ev)
        if date is None or not close:
            return "no date"
        off = ((int(close // 3600) % 24) - 1) % 24
        cutoff = min(S5.day_ts(date) + (P.obs_start_local_h + off) * 3600.0, close - 3600.0)
        if now >= cutoff:
            return "obs-day cutoff"
        if end - now > P.max_days * 86400.0:
            return "max_days"
        return None
    if now >= close - P.cutoff_h * 3600.0:
        return "close-25h cutoff"
    if close - now > P.max_days * 86400.0:
        return "max_days"
    return None


# ---------------------------------------------------------------- loading
def load(dh):
    g = Git(dh)
    lines = g.run("log", "--reverse", "--format=%H %ct", "data").split("\n")
    commits = []
    for ln in lines:
        if not ln.strip():
            continue
        h, ct = ln.split()
        hl = g.get(f"{h}:health.json")
        if not hl:
            continue
        hj = json.loads(hl)
        c = {"h": h, "ts": float(hj.get("ts") or ct), "tick": hj.get("tick"), "acct": {}}
        for b in BOTS:
            raw = g.get(f"{h}:accounts/{b}.json")
            if not raw:
                continue
            a = json.loads(raw)
            if a.get("status") != "active":
                continue
            mem = a.get("mem") or {}
            mem.pop("tape", None)
            c["acct"][b] = {"orders": a.get("orders") or [], "mem": mem,
                            "pos": {k: (v or {}).get("q", 0.0) for k, v in (a.get("pos") or {}).items()}}
        commits.append(c)
    files = g.run("ls-tree", "-r", "--name-only", "data").split("\n")
    fills = []
    for f in sorted(x for x in files if x.startswith("fills/") and x.endswith(".jsonl")):
        for ln in g.get(f"data:{f}").decode().split("\n"):
            if ln.strip():
                r = json.loads(ln)
                if r.get("bot") in BOTS and r.get("side") != "settle":
                    fills.append(r)
    snaps = []
    for f in sorted(x for x in files if x.startswith("snaps/") and x.endswith(".json.gz")):
        s = json.loads(gzip.decompress(g.get(f"data:{f}")))
        keep = {}
        for m in s.get("markets") or []:
            ser = m.get("series") or ""
            if ser.startswith(("KXEARNINGSMENTION", "KXSIM", "KXTSAD", "KXTSAW", "KXHIGH")):
                keep[m["id"]] = m
        snaps.append((float(s["ts"]), keep))
    snaps.sort(key=lambda x: x[0])
    tape = collections.defaultdict(set)
    cov = collections.defaultdict(list)
    for f in sorted(x for x in files if x.startswith("episodes/") and x.endswith("steps.jsonl.gz")):
        for ln in gzip.decompress(g.get(f"data:{f}")).decode().split("\n"):
            if not ln.strip():
                continue
            s = json.loads(ln)
            for k in s.get("books") or {}:
                cov["K:" + k].append(float(s["ts"]))
            for t in s.get("trades") or []:
                tk = t.get("t") or ""
                if tk.startswith(("KXEARNINGSMENTION", "KXTSAD", "KXTSAW", "KXHIGH")):
                    tape["K:" + tk].add((float(t["ts"]), float(t["yp"]), float(t.get("n") or 0), t.get("side")))
    tape = {k: sorted(v) for k, v in tape.items()}
    return commits, fills, snaps, tape, cov


# ---------------------------------------------------------------- helpers on books
def quotes(orders, mk):
    """(bid, ask, fair) in YES terms from the bot's resting orders on mk."""
    bid = ask = fair = None
    for o in orders:
        if mkt_of(o["inst"]) != mk:
            continue
        side, L = o["inst"][-1], o["limit"]
        if o["side"] == "buy":
            if side == "Y":
                bid = L if bid is None else max(bid, L)
            else:
                ask = round(1 - L, 4) if ask is None else min(ask, round(1 - L, 4))
        else:
            if side == "Y":
                ask = L if ask is None else min(ask, L)
            else:
                bid = round(1 - L, 4) if bid is None else max(bid, round(1 - L, 4))
        if o.get("fair") is not None:
            fair = o["fair"]
    return bid, ask, fair


def snap_after(snaps, t):
    for s in snaps:
        if s[0] > t:
            return s
    return None


def snap_before(snaps, t):
    out = None
    for s in snaps:
        if s[0] <= t:
            out = s
    return out


def ladders_from_snaps(snaps):
    """event -> market ids sorted as P2-05/P2-06 sort them (bucket lower edge), union over all snaps."""
    lad = collections.defaultdict(dict)
    for _, ms in snaps:
        for mid, m in ms.items():
            if (m.get("series") or "").startswith("KXHIGH") and m.get("strike"):
                r = S5.bucket_range(m["strike"])
                if r is not None:
                    lad[m["event"]][mid] = r[0] if r[0] is not None else -1e9
    return {ev: [k for k, _ in sorted(d.items(), key=lambda x: (x[1], x[0]))] for ev, d in lad.items()}


def mem_band(b, P, mem, mk, ladders):
    """(in_band, value) from the bot's own mem at a commit; None when mem cannot tell."""
    ev = "K:" + ev_of(mk[2:])
    if b == "P2-04":
        row = (mem.get("emean") or {}).get(ev)
        if not isinstance(row, dict):
            return None
        if mk not in row:
            return (False, "not two-sided")
        v = row[mk]
        return (P.band[0] <= v <= P.band[1], v)
    if b == "P2-05":
        row = (mem.get("mids") or {}).get(ev)
        ids = ladders.get(ev)
        if not row or not ids or len(ids) != len(row) or mk not in ids:
            return None
        s = sum(row)
        if not (P.sum_ok[0] <= s <= P.sum_ok[1]):
            return (False, "ladder sum")
        v = row[ids.index(mk)] / s
        return (P.band[0] <= v <= P.band[1], round(v, 4))
    if b == "P2-06":
        mids = mem.get("mids") or {}
        if mk not in mids:
            return None
        tot = sum(v for k, v in mids.items() if ev_of(k[2:]) == ev[2:])
        if tot <= 0:
            return None
        v = mids[mk] / tot
        return (v < P.band_cap, round(v, 4))
    return None


def mem_hold(b, mem, tick, mk):
    ev = "K:" + ev_of(mk[2:])
    if b == "P2-03":
        return (mem.get("pulled") or {}).get(mk, -1) > tick
    if b == "P2-04":
        return (mem.get("hold") or {}).get("E|" + ev, -1) > tick
    if b == "P2-05":
        return (mem.get("pull") or {}).get(ev, -1) > tick
    h = mem.get("hold") or {}
    return h.get(ev, -1) > tick or h.get(mk, -1) > tick


def snap_state(b, P, m):
    """('one-sided'|'narrowed'|'band'|'eligible', spread) for one snap market under the bot's book gates."""
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return "one-sided", None
    sp = round(ya - yb, 4)
    if b == "P2-06":
        return ("eligible" if P.y_lo - EPS <= ya <= P.y_hi + EPS else "band"), sp
    if sp < P.min_spread - EPS:
        return "narrowed", sp
    if b in ("P2-03", "P2-04"):
        lo, hi = (P.mid_band if b == "P2-03" else P.band)
        if not (lo <= (yb + ya) / 2 <= hi):
            return "band", sp
    return "eligible", sp


# ---------------------------------------------------------------- snap-level universe replay
def snap_universe(b, P, ms, now, bot):
    """market id -> eligible bool for markets that pass every replayed gate except the spread (P2-06: except YES ask)."""
    out = {}
    if b == "P2-03":
        for m in ms.values():
            if not in_scope(b, P, m.get("series")) or m.get("yb") is None or m.get("ya") is None:
                continue
            if (m.get("fee") or [0, 0, 0])[2] or window_out(b, P, m, now):
                continue
            if not (P.mid_band[0] <= (m["yb"] + m["ya"]) / 2 <= P.mid_band[1]) or P.vol_share * (m.get("vol24") or 0) < 1:
                continue
            out[m["id"]] = m["ya"] - m["yb"] >= P.min_spread - EPS
        return out
    evs = collections.defaultdict(list)
    for m in ms.values():
        if in_scope(b, P, m.get("series")) and m.get("event"):
            evs[m["event"]].append(m)
    for ev, rows in evs.items():
        if b == "P2-04":
            if window_out(b, P, rows[0], now):
                continue
            rows = sorted([m for m in rows if S4.strike_k(Market(m)) is not None], key=lambda m: S4.strike_k(Market(m)))
            for i, m in enumerate(rows):
                if (m.get("fee") or [0, 0, 0])[2] or m.get("status") not in (None, "active"):
                    continue
                if m.get("yb") is None or m.get("ya") is None:
                    continue
                mid = (m["yb"] + m["ya"]) / 2
                if not (P.band[0] <= mid <= P.band[1]) or (m.get("vol24") or 0) < P.min_vol24:
                    continue
                if any(h.get("yb") is not None and h.get("ya") is not None and (h["yb"] + h["ya"]) / 2 > mid + 0.02
                       for h in rows[i + 1:]):
                    continue
                out[m["id"]] = m["ya"] - m["yb"] >= P.min_spread - EPS
            continue
        rows = [m for m in rows if m.get("cat") == "weather"]
        if len(rows) < P.min_legs or any(not m.get("strike") or (m.get("fee") or [0, 0, 0])[2] for m in rows):
            continue
        meta = dict(rows[0])
        meta["close"] = min(m.get("close") or 0 for m in rows)
        if b == "P2-05":
            meta["exp"] = max((m.get("exp") or m.get("close") or 0) for m in rows)
            if any((m.get("yb") is None and m.get("ya") is None) or S5.bucket_range(m["strike"]) is None for m in rows):
                continue
            if window_out(b, P, meta, now):
                continue
            rows = sorted(rows, key=lambda m: S5.bucket_range(m["strike"])[0] if S5.bucket_range(m["strike"])[0] is not None else -1e9)
            fair, _ = bot.ladder_fair([Market(m) for m in rows])
            if fair is None:
                continue
            for m, f in zip(rows, fair):
                if m.get("yb") is None or m.get("ya") is None or not (P.band[0] <= f <= P.band[1]):
                    continue
                out[m["id"]] = m["ya"] - m["yb"] >= P.min_spread - EPS
            continue
        if any(S6.edges(m["strike"]) is None for m in rows) or window_out(b, P, meta, now):
            continue
        raw = [((m.get("yb") or 0.0) + (m["ya"] if m.get("ya") is not None else 1.0)) / 2 for m in rows]
        tot = sum(raw)
        for m, r in zip(rows, raw):
            if tot <= 0 or m.get("yb") is None or m.get("ya") is None or r / tot >= P.band_cap:
                continue
            out[m["id"]] = P.y_lo - EPS <= m["ya"] <= P.y_hi + EPS
    return out


def mid_later(snaps, mk, t, h=1800.0):
    """YES mid of the first snap >= t + h where the market is two-sided (None if none within h + 45 min)."""
    for ts, ms in snaps:
        if ts >= t + h:
            if ts > t + h + 2700:
                return None
            m = ms.get(mk)
            if m and m.get("yb") is not None and m.get("ya") is not None:
                return (m["yb"] + m["ya"]) / 2
    return None


def cf_quotes(b, P, yb, ya, fair, tk=0.01):
    """The bot's own price rule on a given book, ignoring min_spread and inventory (YES bid, YES ask)."""
    sp = ya - yb
    imp = tk if sp >= 3 * tk - EPS else 0.0
    if b == "P2-03":
        f = (yb + ya) / 2 - P.lean
        bid = math.floor((f - P.bid_off) / tk + EPS) * tk
        ask = math.ceil((f + P.ask_off) / tk - EPS) * tk
    elif b == "P2-04":
        f = (yb + ya) / 2
        bid = math.floor(min(yb + imp, f - P.half_edge) / tk + EPS) * tk
        ask = math.ceil(max(ya - imp, f + P.half_edge) / tk - EPS) * tk
    elif b == "P2-05" and fair is not None:
        bid = math.floor(min(yb + imp, fair - P.offset) / tk + EPS) * tk
        ask = math.ceil(max(ya - imp, fair + P.offset) / tk - EPS) * tk
    else:
        return None, None
    bid, ask = round(min(bid, ya - tk), 4), round(max(ask, yb + tk), 4)
    return (bid if bid > 0 else None), (ask if ask < 1 else None)


# ---------------------------------------------------------------- main analysis
def main(dh, verbose):
    PP = params()
    commits, fills, snaps, tape, cov = load(dh)
    ladders = ladders_from_snaps(snaps)
    meta_exp = {}
    for _, ms in snaps:
        for mid, m in ms.items():
            meta_exp[mid] = m.get("exp")
    gaps = [b["ts"] - a["ts"] for a, b in zip(commits, commits[1:])]
    print(f"DATA  commits {len(commits)}  {commits[0]['ts']:.0f}..{commits[-1]['ts']:.0f} "
          f"({(commits[-1]['ts'] - commits[0]['ts']) / 3600:.1f} h)  commit gap median {st.median(gaps) / 60:.1f} min, "
          f"max {max(gaps) / 60:.1f} min  snaps {len(snaps)} (median gap "
          f"{st.median([b[0] - a[0] for a, b in zip(snaps, snaps[1:])]) / 60:.1f} min)  bot fills {len(fills)}  "
          f"taped markets {len(tape)}")
    summary = {}
    for b in BOTS:
        P = PP[b].p
        bot = PP[b]
        seq = [c for c in commits if b in c["acct"]]
        if not seq:
            continue
        markets = sorted({mkt_of(o["inst"]) for c in seq for o in c["acct"][b]["orders"]})
        meta = {}
        for c in seq:
            for o in c["acct"][b]["orders"]:
                mk = mkt_of(o["inst"])
                if mk not in meta:
                    mm = dict(o.get("mm") or {})
                    mm["exp"] = meta_exp.get(mk)
                    mm["series"] = mm.get("series") or ev_of(mk[2:]).split("-")[0]
                    meta[mk] = mm
        bf = [f for f in fills if f["bot"] == b]
        eps_ = []
        for mk in markets:
            on = [any(mkt_of(o["inst"]) == mk for o in c["acct"][b]["orders"]) for c in seq]
            i = 0
            while i < len(on):
                if not on[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(on) and on[j + 1]:
                    j += 1
                eps_.append({"mk": mk, "i0": i, "i1": j, "ie": j + 1 if j + 1 < len(on) else None,
                             "t0": seq[i]["ts"], "t1": seq[j]["ts"],
                             "te": seq[j + 1]["ts"] if j + 1 < len(on) else None,
                             "t2": seq[i + 1]["ts"] if i + 1 < len(on) else None,
                             "cens0": i == 0})
                i = j + 1
        # next episode start per market (for out-intervals)
        by_mk = collections.defaultdict(list)
        for e in eps_:
            by_mk[e["mk"]].append(e)
        for mk, L in by_mk.items():
            L.sort(key=lambda e: e["t0"])
            for a, c in zip(L, L[1:]):
                a["next"] = c["t0"]
        # classify ends
        reasons = collections.Counter()
        narrowed = []
        for e in eps_:
            mk, m0 = e["mk"], meta[e["mk"]]
            if e["ie"] is None:
                e["why"] = "censored (data end)"
                reasons[e["why"]] += 1
                continue
            ce, cl = seq[e["ie"]], seq[e["i1"]]
            mem, tick, now = ce["acct"][b]["mem"], ce["tick"], ce["ts"]
            bid, ask, fair = quotes(cl["acct"][b]["orders"], mk)
            e.update(bid=bid, ask=ask, fair=fair)
            why = None
            if mem_hold(b, mem, tick, mk):
                why = "hold/pull (bot mem)"
            if why is None:
                w = window_out(b, P, m0, now)
                if w:
                    why = "window: " + w
            if why is None and any(mkt_of(f["inst"]) == mk and e["t1"] < f["ts"] <= e["te"] + 1 for f in bf):
                why = "filled"
            if why is None:
                mb = mem_band(b, P, mem, mk, ladders)
                if mb is not None and not mb[0]:
                    why = "band (mem)" if mb[1] not in ("not two-sided", "ladder sum") else (
                        "one-sided (mem)" if mb[1] == "not two-sided" else "ladder sum gate (mem)")
                e["mb"] = mb
            if why is None and b != "P2-06" and mk in (mem.get("quoted" if b == "P2-03" else "posted") or {}):
                why = "picked, no order (caps/size/min_net)"
            if why is None:
                s = snap_after(snaps, e["t1"])
                m = s[1].get(mk) if s else None
                if s is None or m is None or s[0] - e["te"] > MAXLAG:
                    why = "unknown: no snap"
                else:
                    stt, sp = snap_state(b, P, m)
                    e["lag"] = (s[0] - e["te"]) / 60.0
                    e["exact"] = s[0] <= e["te"]
                    if stt == "narrowed":
                        why = "narrowed: spread < min (snap)"
                        sb = snap_before(snaps, e["t1"])
                        mbf = sb[1].get(mk) if sb else None
                        e.update(yb=m["yb"], ya=m["ya"], sp=sp,
                                 yb0=(mbf or {}).get("yb"), ya0=(mbf or {}).get("ya"), snap_t=s[0],
                                 vol1=m.get("vol"), vol0=(mbf or {}).get("vol"))
                        narrowed.append(e)
                    elif stt == "band":
                        why = "band (snap)"
                        if b == "P2-06":
                            why = "band (snap): YES ask " + ("< 13c" if m["ya"] < P.y_lo else "> 18c")
                    elif stt == "one-sided":
                        why = "one-sided (snap)"
                    else:
                        why = "unknown: eligible at snap"
                        if b == "P2-03":
                            u = snap_universe(b, P, s[1], s[0], bot)
                            rk = sorted((k for k, v in u.items() if v), key=lambda k: (-(s[1][k].get("vol24") or 0), k))
                            if mk in rk and rk.index(mk) >= P.max_strikes:
                                why = "rank cut: > max_strikes (snap)"
            e["why"] = why
            reasons[why] += 1
        ended = [e for e in eps_ if e["ie"] is not None]
        dur = [(e["te"] - e["t0"]) / 60.0 for e in ended]
        single = sum(1 for e in ended if e["i1"] == e["i0"])
        print(f"\n=== {b} {CLS[b].NAME}  min_spread {P.get('min_spread', 'none')}  active commits {len(seq)}  "
              f"markets quoted {len(markets)}")
        print(f"episodes {len(eps_)} (ended {len(ended)}, censored at data end {len(eps_) - len(ended)}, "
              f"open at data start {sum(e['cens0'] for e in eps_)})")
        if ended:
            print(f"duration of ended episodes (min, commit grid): p25 {q(dur, .25):.0f}  median {q(dur, .5):.0f}  "
                  f"p75 {q(dur, .75):.0f}  max {max(dur):.0f}; single-commit episodes {single} ({single / len(ended):.0%})")
        print("end reasons:")
        for k, v in sorted(reasons.items(), key=lambda x: -x[1]):
            print(f"   {v:4d}  {k}")
        lagd = [e["lag"] for e in narrowed]
        if b == "P2-04":
            par = [e for e in ended if isinstance((e.get("mb") or [None, None])[1], float)]
            whole = sum(1 for e in par if abs(round(e["mb"][1] * 200) % 2) < 1e-9)
            print(f"P2-04 parity check at c_e (in-band, not held, in window, mem mid known): {len(par)} ends; "
                  f"mid on a whole cent (spread even, >= 2c, so NOT the spread gate) {whole}; half-cent (odd spread) "
                  f"{len(par) - whole}")
        # narrowed analysis
        if narrowed:
            ex = sum(1 for e in narrowed if e["exact"])
            ins = collections.Counter()
            newsp, eb, ea, cb, ca, side = [], [], [], [], [], collections.Counter()
            for e in narrowed:
                ib = e["bid"] is not None and e["yb"] > e["bid"] + EPS
                ia = e["ask"] is not None and e["ya"] < e["ask"] - EPS
                ins["both" if ib and ia else "bid only" if ib else "ask only" if ia else "neither"] += 1
                newsp.append(e["sp"] * 100)
                if e["fair"] is not None:
                    if e["bid"] is not None:
                        eb.append((e["fair"] - e["bid"]) * 100)
                        cb.append((e["fair"] - e["yb"]) * 100)
                    if e["ask"] is not None:
                        ea.append((e["ask"] - e["fair"]) * 100)
                        ca.append((e["ya"] - e["fair"]) * 100)
                if e["yb0"] is not None and e["ya0"] is not None:
                    up, dn = e["yb"] > e["yb0"] + EPS, e["ya"] < e["ya0"] - EPS
                    side["new bid" if up and not dn else "new ask" if dn and not up else "both" if up and dn else
                         "neither (book moved)"] += 1
                else:
                    side["no prior snap"] += 1
            print(f"NARROWED ends {len(narrowed)}: snap inside (t_last, t_end] {ex}, lagged {len(narrowed) - ex} "
                  f"(lag after t_end median {q(lagd, .5):.0f} min, max {max(lagd):.0f})")
            print(f"   new spread (c): median {q(newsp, .5):.1f}  dist {dict(sorted(collections.Counter(round(x) for x in newsp).items()))}")
            print(f"   new touch strictly inside the bot's last quote: {dict(ins)}")
            print(f"   which side moved vs the snap before (eligible book): {dict(side)}")
            if eb or ea:
                print(f"   bot edge (fair - bid / ask - fair, c): median {q(eb, .5):.2f} / {q(ea, .5):.2f};  "
                      f"new touch vs bot fair (fair - yb / ya - fair): median {q(cb, .5):.2f} / {q(ca, .5):.2f}")
            # tape while out: first 60 min after the last quoted commit (or until re-quoted)
            tin = tthr = tall = tcf = 0.0
            nmk = ncov = 0
            cf_mo, cf_ed, cf_ep = [], [], set()
            cf_by_ep, cf_side = collections.Counter(), collections.Counter()
            hrs = 0.0
            for e in narrowed:
                t_from = e["t1"]
                t_to = min(t_from + 3600.0, e.get("next") or 1e18, seq[-1]["ts"])
                hrs += max(0.0, t_to - t_from) / 3600
                ncov += any(t_from < x <= t_to + 1800 for x in cov.get(e["mk"], []))
                pr = [p for p in tape.get(e["mk"], []) if t_from < p[0] <= t_to]
                nmk += bool(pr)
                cb_, ca_ = cf_quotes(b, P, e["yb"], e["ya"], e["fair"])
                for ts, yp, n, sd in pr:
                    tall += n
                    hit_b = sd == "no" and e["bid"] is not None and yp <= e["bid"] + EPS
                    hit_a = sd == "yes" and e["ask"] is not None and yp >= e["ask"] - EPS
                    if hit_b or hit_a:
                        tthr += n
                    elif (e["bid"] is None or yp > e["bid"] + EPS) and (e["ask"] is None or yp < e["ask"] - EPS):
                        tin += n
                    if (sd == "no" and cb_ is not None and yp <= cb_ + EPS) or (sd == "yes" and ca_ is not None and yp >= ca_ - EPS):
                        tcf += n
                        cf_by_ep[id(e)] += n
                        cf_side["bid (bot buys YES)" if sd == "no" else "ask (bot sells YES)"] += n
                        ml = mid_later(snaps, e["mk"], ts)
                        px = cb_ if sd == "no" else ca_
                        sg = 1 if sd == "no" else -1
                        if ml is not None:
                            cf_mo.append((sg * (ml - px) * 100, n))
                            cf_ep.add(id(e))
                        if e["fair"] is not None:
                            cf_ed.append((sg * (e["fair"] - px) * 100, n))
                e["out_n"] = sum(p[2] for p in pr)
            print(f"   tape sample, first 60 min out ({hrs:.1f} market-hours; recorder booked the market in {ncov}/{len(narrowed)}, "
                  f"prints recorded in {nmk}/{len(narrowed)}): {tall:.0f} contracts; strictly inside the bot's last quotes "
                  f"{tin:.0f}; at/through the bot's last level {tthr:.0f}; reaching the bot's own price rule applied to the "
                  f"narrowed book with no min_spread {tcf:.0f}")
            if cf_mo:
                w = sum(n for _, n in cf_mo)
                print(f"   those counterfactual prints: edge vs the bot's last fair {sum(x * n for x, n in cf_ed) / max(sum(n for _, n in cf_ed), 1):+.2f}c; "
                      f"markout vs YES mid of the first snap >= 30 min later {sum(x * n for x, n in cf_mo) / w:+.2f}c/contract "
                      f"({w:.0f} contracts, {len(cf_mo)} prints, {len(cf_ep)} episodes)")
                print(f"   counterfactual contracts by side { {k: round(v) for k, v in cf_side.items()} }; largest single episode "
                      f"{max(cf_by_ep.values()) / max(sum(cf_by_ep.values()), 1):.0%} of them")
        # tape during episodes, and fills
        ein = ehrs = 0.0
        for e in eps_:
            t_to = e["te"] or seq[-1]["ts"]
            ehrs += (t_to - e["t0"]) / 3600
            ein += sum(p[2] for p in tape.get(e["mk"], []) if e["t0"] < p[0] <= t_to)
        mf = [f for f in bf if f.get("maker")]
        pos = []
        first = sub = 0
        for f in mf:
            mk = mkt_of(f["inst"])
            hit = [e for e in by_mk.get(mk, []) if e["t0"] <= f["ts"] <= (e["te"] or seq[-1]["ts"]) + 1]
            if not hit:
                sub += 1
                continue
            e = hit[0]
            pos.append((f["ts"] - e["t0"]) / 60.0)
            if e["t2"] is None or f["ts"] <= e["t2"]:
                first += 1
        print(f"tape during episodes: {ein:.0f} contracts over {ehrs:.1f} market-hours quoted")
        mo = []
        for f in bf:
            if not f.get("maker"):
                continue
            mk, tok = mkt_of(f["inst"]), f["inst"][-1]
            ylong = (f["side"] == "buy") == (tok == "Y")
            ypx = f["px"] if tok == "Y" else 1 - f["px"]
            ml = mid_later(snaps, mk, f["ts"])
            if ml is not None:
                mo.append(((ml - ypx) * 100 if ylong else (ypx - ml) * 100, f["qty"]))
        if mo:
            w = sum(n for _, n in mo)
            print(f"own maker fills: markout vs YES mid of the first snap >= 30 min later {sum(x * n for x, n in mo) / w:+.2f}c/contract "
                  f"({w:.0f} contracts, {len(mo)} fills)")
        span_d = (seq[-1]["ts"] - seq[0]["ts"]) / 86400.0
        print(f"maker fills {len(mf)} ({sum(f['qty'] for f in mf):.0f} contracts, {sum(f['qty'] for f in mf) / span_d:.0f}/day over "
              f"{span_d * 24:.1f} h active) on {len({mkt_of(f['inst']) for f in mf})} "
              f"markets; not inside a seen episode {sub}; in an episode's first step {first} of {len(pos)}; "
              f"minutes since episode start p25 {q(pos, .25):.0f} median {q(pos, .5):.0f} p75 {q(pos, .75):.0f}")
        qa = []
        seen = set()
        for c in seq:
            for o in c["acct"][b]["orders"]:
                if (o["id"]) not in seen:
                    seen.add(o["id"])
                    if o["side"] == "buy":
                        qa.append(o.get("q_ahead") or 0.0)
        if qa:
            print(f"buy orders seen {len(qa)}: q_ahead when first seen 0 (own new price level) {sum(1 for x in qa if x < 1e-9) / len(qa):.0%}, "
                  f"median {q(qa, .5):.0f}")
        # where the volume goes: consecutive snaps <= 45 min apart, market in the replayed universe at the first one
        vol_st = collections.Counter()
        n_st = collections.Counter()
        for (t0, m0s), (t1, m1s) in zip(snaps, snaps[1:]):
            if t1 - t0 > 2700:
                continue
            u0 = snap_universe(b, P, m0s, t0, bot)
            for k, v in u0.items():
                if k in m1s and m1s[k].get("vol") is not None and m0s[k].get("vol") is not None:
                    dv = max(0.0, m1s[k]["vol"] - m0s[k]["vol"])
                    lab = "eligible" if v else ("YES ask outside 13-18c" if b == "P2-06" else "spread < min")
                    vol_st[lab] += dv
                    n_st[lab] += 1
        tv = sum(vol_st.values())
        print("snap-interval volume by book state at the interval start (universe markets): " + "; ".join(
            f"{k} {n_st[k]} intervals, {vol_st[k]:.0f} contracts ({vol_st[k] / max(tv, 1):.0%}), "
            f"{vol_st[k] / max(n_st[k], 1):.0f}/interval" for k in sorted(n_st)))
        gaps_ = [(c["t0"] - a["t1"]) / 60.0 for L in by_mk.values() for a, c in zip(L, L[1:])]
        if gaps_:
            print(f"re-quoted later on the same market: {len(gaps_)} of {len(ended)} ended episodes; out-gap (min) "
                  f"p25 {q(gaps_, .25):.0f} median {q(gaps_, .5):.0f} p75 {q(gaps_, .75):.0f}")
        # eligible share (a) snaps
        uni = el = 0
        trans = stay = 0
        prev = {}
        spreads = []
        for ts, ms in snaps:
            cur = snap_universe(b, P, ms, ts, bot)
            uni += len(cur)
            el += sum(cur.values())
            for k, v in cur.items():
                if b == "P2-06" and v:
                    spreads.append(round((ms[k]["ya"] - ms[k]["yb"]) * 100))
                if k in prev and prev[k]:
                    trans += 1
                    stay += bool(v)
            prev = cur
        print(f"snap replay: universe market-snaps {uni}, eligible {el} ({el / max(uni, 1):.0%}); of eligible market-snaps "
              f"still in universe at the next snap, still eligible {stay}/{trans} ({stay / max(trans, 1):.0%})")
        if spreads:
            print(f"   P2-06 eligible market-snaps by spread (c): {dict(sorted(collections.Counter(spreads).items()))}")
        # (b) commit level
        if b in ("P2-04", "P2-05"):
            u = qd = 0
            for c in seq:
                mem, tick, now = c["acct"][b]["mem"], c["tick"], c["ts"]
                rows = mem.get("emean" if b == "P2-04" else "mids") or {}
                qm = {mkt_of(o["inst"]) for o in c["acct"][b]["orders"]}
                for ev, row in rows.items():
                    if b == "P2-04":
                        items = list(row.items()) if isinstance(row, dict) else []
                    else:
                        ids = ladders.get(ev)
                        s = sum(row) if row else 0
                        if not ids or len(ids) != len(row) or not (P.sum_ok[0] <= s <= P.sum_ok[1]):
                            continue
                        items = [(k, v / s) for k, v in zip(ids, row)]
                    for mk, v in items:
                        mm = meta.get(mk) or {"event": ev, "series": ev[2:].split("-")[0],
                                              "close": (snap_before(snaps, now) or snaps[0])[1].get(mk, {}).get("close")}
                        if not mm.get("close") or not (P.band[0] <= v <= P.band[1]) or mem_hold(b, mem, tick, mk):
                            continue
                        if window_out(b, P, mm, now):
                            continue
                        u += 1
                        qd += mk in qm
            print(f"commit level (mem): in-band, in-window, unheld market-commits {u}; quoted {qd} ({qd / max(u, 1):.0%})")
        summary[b] = dict(eps=len(eps_), ended=len(ended), narrowed=len(narrowed), reasons=dict(reasons))
        if verbose:
            for e in sorted(ended, key=lambda e: e["t0"]):
                print(f"   {e['mk'][2:]:42s} {e['t0']:.0f} {(e['te'] - e['t0']) / 60:5.0f}m  {e['why']:32s} "
                      f"q {e.get('bid')}/{e.get('ask')} f {e.get('fair')} new {e.get('yb')}/{e.get('ya')} "
                      f"lag {e.get('lag', float('nan')):.0f}m out_n {e.get('out_n', '-')}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        sys.exit(__doc__)
    main(args[0], "-v" in sys.argv)
