"""P8 skeptic audit of the ladder-flow markout (research/notes/p8-ladder-flow-markout-2026-12-22.*).

Run from the repo root:  python3 -I research/notes/p8-markout-audit-2026-12-22.py
Deterministic (fixed seeds, sorted inputs). Reads only data/ (plus engine/ and config/ source, read-only, to run the
real paper broker; the original markout note/script are read as TEXT only, to check byte-identity). Writes nothing.
"""
import contextlib
import glob
import gzip
import io
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.dont_write_bytecode = True          # never write __pycache__ when importing engine/ (read-only audit)
ROOT = os.getcwd()
SERIES = ["KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
MAX_GAP = 2700.0
QTY = 10
PF = 0.5                                # config/fund.json execution.maker_print_fraction (re-read below and asserted)
EPS = 1e-9
DRAWS = 20000
FAST_S = 120.0                          # config/fund.json tick.fast_seconds (re-read below and asserted)
ORIG_PY = "research/notes/p8-ladder-flow-markout-2026-12-22.py"
ORIG_OUT = "research/notes/p8-ladder-flow-markout-2026-12-22.out.txt"


def hr(t):
    print("\n" + "=" * 140)
    print(t)
    print("=" * 140)


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


# =============================================================================================== 5. reproduce
hr("CHECK 5  REPRODUCE: exec the original script's text, compare its stdout to its .out.txt")
src = open(ORIG_PY).read()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(compile(src, ORIG_PY, "exec"), {"__name__": "orig_run"})
ref = open(ORIG_OUT).read()
same = buf.getvalue() == ref
print(f"original script stdout: {len(buf.getvalue())} bytes; its .out.txt: {len(ref)} bytes; byte-identical: {same}")
assert same, "original output not reproduced"

# =============================================================================================== load
cfg = json.load(open("config/fund.json"))
assert cfg["execution"]["maker_print_fraction"] == PF and cfg["tick"]["fast_seconds"] == FAST_S
snap_files = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = [json.load(gzip.open(p, "rt")) for p in snap_files]
frames.sort(key=lambda d: d["ts"])
TS = [d["ts"] for d in frames]
fmk = [{m["id"]: m for m in d["markets"] if m.get("series") in SERIES} for d in frames]
steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
assert [float(s["ts"]) for s in steps] == TS
pall = {}
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        pall.setdefault(key, (p["t"], p["ts"], p["yp"], p["n"], p["side"], set()))[5].add(k)
prints = defaultdict(list)
for v in pall.values():
    prints["K:" + v[0]].append((v[1], v[2], v[3], v[4], v[5]))
for v in prints.values():
    v.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
settled = {k: float(v[0]) for k, v in json.load(open("data/meta/settled.json")).items()}
intervals = [k for k in range(len(frames) - 1) if TS[k + 1] - TS[k] <= MAX_GAP]
print(f"\nframes {len(frames)} ({utc(TS[0]):%m-%d %H:%MZ} .. {utc(TS[-1]):%m-%d %H:%MZ}); intervals used {len(intervals)}; "
      f"engine maker_print_fraction {cfg['execution']['maker_print_fraction']}, fast tick {cfg['tick']['fast_seconds']}s, "
      f"slow tick {cfg['tick']['slow_minutes']} min, max_resting_orders {cfg['execution']['max_resting_orders']}, "
      f"max_order_ttl_ticks {cfg['execution']['max_order_ttl_ticks']}")


# =============================================================================================== simulation
def bucket(h):
    return ">12h" if h > 12 else ("3-12h" if h >= 3 else "<3h")


def elig(plist, t0, t1, sq, L, only_step=None):
    """eligible prints (ts, yp, n) for a quote: at-or-through, in (t0, t1], optionally only those listed in step only_step."""
    out = []
    for ts, yp, n, side, listed in plist:
        if ts <= t0 or ts > t1:
            continue
        if only_step is not None and only_step not in listed:
            continue
        if sq == "bid":
            ok = side == "no" and yp <= L + EPS
        else:
            ok = side == "yes" and yp >= L - EPS
        if ok:
            out.append((ts, yp, n))
    return out


def fill_qty_sum(el):
    return math.floor(min(QTY, PF * sum(n for _, _, n in el)) + 1e-9)


def fill_qty_ticks(el, t0, t1):
    """paper broker with fast ticks every FAST_S: each tick floors what it got (fractions are discarded, prints used once)."""
    rem, got_total = QTY, 0
    nwin = int(math.ceil((t1 - t0) / FAST_S))
    for j in range(nwin):
        a, b = t0 + j * FAST_S, min(t1, t0 + (j + 1) * FAST_S)
        tot = PF * sum(n for ts, _, n in el if a < ts <= b)
        take = math.floor(min(rem, tot) + 1e-9)
        got_total += take
        rem -= take
        if rem < 1:
            break
    return got_total


def first_fill_print(el):
    """(ts, price) of the print on which cumulative 0.5*n first reaches one whole contract."""
    c = 0.0
    for ts, yp, n in el:
        c += PF * n
        if c >= 1 - 1e-9:
            return ts, yp
    return None, None


def mid_of(m):
    if m is None or m.get("yb") is None or m.get("ya") is None:
        return None
    return 0.5 * (m["yb"] + m["ya"])


def mark_mid_j(mid_id, k, j, sq, L):
    """mid at frame k+j minus fill price (sign-flipped for ask); rung gone -> settlement if known; else None."""
    if k + j >= len(frames):
        return None
    nm = fmk[k + j].get(mid_id)
    if nm is None:
        pay = settled.get(mid_id)
        return None if pay is None else ((pay - L) if sq == "bid" else (L - pay))
    mm = mid_of(nm)
    if mm is None:
        return None
    return (mm - L) if sq == "bid" else (L - mm)


def build(offset=1):
    """All quote-sides (spread >= offset+1 ticks, mid 0.05-0.95) with every quantity/mark this audit needs."""
    Q = []
    for k in intervals:
        t0, t1 = TS[k], TS[k + 1]
        for mid_id, m in sorted(fmk[k].items()):
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                continue
            tick = m.get("tick") or 0.01
            spt = (ya - yb) / tick
            if spt < (offset + 1) - 1e-6:
                continue
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            nm = fmk[k + 1].get(mid_id)
            nyb = nm.get("yb") if nm else None
            nya = nm.get("ya") if nm else None
            two = nyb is not None and nya is not None
            wid1 = (nya - nyb) / ((nm.get("tick") or 0.01)) if two else None
            for sq in ("bid", "ask"):
                L = round(yb + offset * tick, 6) if sq == "bid" else round(ya - offset * tick, 6)
                pl = prints.get(mid_id, [])
                el = elig(pl, t0, t1, sq, L)
                el_v = elig(pl, t0, t1, sq, L, only_step=k + 1)
                r = dict(k=k, t0=t0, t1=t1, mid=mid_id, event=m["event"], series=m["series"], sq=sq, L=L,
                         sgn=1 if sq == "bid" else -1, spt=spt, mid0=mid0, yb=yb, ya=ya,
                         bucket=bucket((m["close"] - t0) / 3600.0), date=utc(t0).date().isoformat(),
                         static=((mid0 - L) if sq == "bid" else (L - mid0)),
                         q=fill_qty_sum(el), q_vis=fill_qty_sum(el_v),
                         q_tick=fill_qty_ticks(el, t0, t1), q_tick_vis=fill_qty_ticks(el_v, t0, t1),
                         nm=nm, two=two, wid1=wid1, gone=nm is None,
                         d1=((0.5 * (nyb + nya) - mid0) if two else None))
                if r["q"] >= 1:
                    fts, fp = first_fill_print(el)
                    r["fill_ts"], r["fill_px"] = fts, fp
                    r["n_el"] = len(el)
                    r["el"] = el
                    r["m_mid"], r["m_bid"], r["m_set"] = orig_marks(nm, mid_id, sq, L)
                    r["m_bid_broker"] = broker_bid_mark(nm, sq, L)
                    r["m_j"] = {j: mark_mid_j(mid_id, k, j, sq, L) for j in (1, 2, 4, 8)}
                    r["m_last1"] = None
                    if nm is not None and nm.get("last") is not None:
                        lp = nm["last"] if sq == "bid" else (1.0 - nm["last"])
                        r["m_last1"] = (lp - L) if sq == "bid" else (lp - (1.0 - L))
                    post = [(ts, yp, n) for ts, yp, n, side, _ in pl if fts < ts <= t1]
                    r["n_post"] = len(post)
                    if post:                                       # last print after the fill print, any side
                        lp = post[-1][1]
                        r["m_lastprint"] = (lp - L) if sq == "bid" else (L - lp)
                    else:
                        r["m_lastprint"] = None
                Q.append(r)
    return Q


def orig_marks(nm, mid_id, sq, L):
    """verbatim logic of the original marks() (so numbers reproduce): (M_mid, M_bid, M_settle), dollars."""
    pay = settled.get(mid_id)
    m_settle = None if pay is None else ((pay - L) if sq == "bid" else (L - pay))
    if nm is None:
        if pay is None:
            return None, None, m_settle
        return m_settle, m_settle, m_settle
    yb, ya, nb, last = nm.get("yb"), nm.get("ya"), nm.get("nb"), nm.get("last")
    m_mid = None
    if yb is not None and ya is not None:
        mid1 = 0.5 * (yb + ya)
        m_mid = (mid1 - L) if sq == "bid" else (L - mid1)
    if sq == "bid":
        b = yb if (yb is not None and yb > 0) else (0.9 * last if last is not None else None)
        m_bid = None if b is None else b - L
    else:
        nbb = nb if (nb is not None and nb > 0) else (1.0 - ya if (ya is not None and ya < 1) else None)
        if nbb is None and last is not None:
            nbb = 0.9 * (1.0 - last)
        m_bid = None if nbb is None else nbb - (1.0 - L)
    return m_mid, m_bid, m_settle


def broker_bid_mark(nm, sq, L):
    """Broker.mark(): best bid of the token held, else 0.9 x last of the token (no 1-ya fallback). Rung gone -> None."""
    if nm is None:
        return None
    if sq == "bid":
        b = nm.get("yb")
        v = b if (b is not None and b > 0) else (0.9 * nm["last"] if nm.get("last") is not None else None)
        return None if v is None else v - L
    b = nm.get("nb")
    v = b if (b is not None and b > 0) else (0.9 * (1.0 - nm["last"]) if nm.get("last") is not None else None)
    return None if v is None else v - (1.0 - L)


# =============================================================================================== statistics
def pooled(recs, vkey, qkey="q", seed=1, draws=DRAWS, group=("event", "k"), weights=None, vfun=None):
    """contract-weighted mean (cents) with cluster-bootstrap raw 95% percentile CI; clusters = (event, frame) by default."""
    cl = {}
    nf = 0
    for r in recs:
        v = vfun(r) if vfun else r.get(vkey)
        q = r[qkey] if weights is None else weights(r)
        if v is None or q <= 0:
            continue
        nf += 1
        c = cl.setdefault(tuple(r[g] for g in group), [0.0, 0.0])
        c[0] += q * v
        c[1] += q
    if not cl:
        return None
    keys = sorted(cl, key=str)
    num = np.array([cl[x][0] for x in keys])
    den = np.array([cl[x][1] for x in keys])
    mean = num.sum() / den.sum()
    rng = np.random.default_rng(seed)
    C = len(num)
    ests = []
    left = draws
    while left > 0:
        b = min(2000, left)
        idx = rng.integers(0, C, size=(b, C))
        ests.append(num[idx].sum(1) / den[idx].sum(1))
        left -= b
    e = np.concatenate(ests)
    return dict(mean=100 * mean, lo=100 * float(np.percentile(e, 2.5)), hi=100 * float(np.percentile(e, 97.5)),
                fills=nf, ctr=float(den.sum()), clusters=C)


def fmt(s):
    if s is None:
        return "n/a"
    return (f"{s['mean']:+7.2f}c [{s['lo']:+7.2f},{s['hi']:+7.2f}] fills {s['fills']:>3} ctr {s['ctr']:>6.0f} clusters {s['clusters']:>3}")


Q = build(1)
F = [r for r in Q if r["q"] >= 1]
hr("BASELINE (my re-implementation of variant A; must equal the original)")
base = pooled(F, "m_mid", seed=11)
base_bid = pooled(F, "m_bid", seed=12)
print(f"quote-sides {len(Q)}; fills {len(F)}; contracts {sum(r['q'] for r in F)}")
print("M_mid :", fmt(base))
print("M_bid :", fmt(base_bid))
assert len(Q) == 9180 and len(F) == 208 and sum(r["q"] for r in F) == 1474
assert abs(base["mean"] - (-2.88)) < 0.006 and abs(base_bid["mean"] - (-4.05)) < 0.006, (base["mean"], base_bid["mean"])
print("matches original (9180 quote-sides, 208 fills, 1474 contracts, -2.88c mid, -4.05c bid): True")
print("note: my bootstrap seeds differ from the original's, so CI endpoints differ by simulation noise only.")

# =============================================================================================== CHECK 1
hr("CHECK 1  FILL MODEL FIDELITY: paper broker (engine/broker.py) vs the markout script")
print("""Broker rules read from engine/broker.py (_rest, _queue_ahead, _hits, process_resting) and config/fund.json:
  same:  post-only; bid fills on a taker print on the other side at or through the limit (_hits); 50% of every print
         (maker_print_fraction); an improving quote has q_ahead 0 (_queue_ahead: px > best bid); fill price = our limit;
         maker fee 0 on the six series (data/cache/kalshi_series.json; engine/fees.py charges maker only if fee[2]=1).
  differs, in the script's favour or against it (each quantified below where the data allow):
   D1 prints used: the script uses every unique print with ts in (t0, t1]. engine/replay.py (and a live tick that
      already consumed the print) uses only prints in the step's own trade list with ts <= step ts.
   D2 flooring: the broker floors the contracts it takes on EVERY tick (take = floor(min(qty, got))) and then discards
      the fractional remainder (o['ts'] advances; prints are used once). The script floors once per 30-min frame.
      Live ticks are 120 s apart, so 0.5-contract fractions of small prints are lost.
   D3 rung gone at next frame: Broker.process_resting does nothing when the market is absent from the tick's book
      (m is None). The script fills such quotes anyway (marks them at settlement).
   D4 quantity cap: max_resting_orders = 30 per bot; the script posts ~93 quote-sides per frame on average.
   D5 persistence: a broker order rests at its fixed limit up to 96 ticks; the script cancels and re-quotes one tick
      inside the NEW touch every frame (a cancel/repost rule the engine would let a bot run on slow ticks).
   D6 same-price pair: at spread = 2 ticks the bid and the NO-bid ask are the same YES price; the broker lets a bot rest
      both (they are different tokens). The original note says a real maker could not; the engine does not forbid it.
   D7 other bots: print_left shares each print fund-wide in time priority; the script has the quote alone. Not modelled.
   D8 mark: Broker.mark falls back to 0.9 x last of the token; the script's ask-side fallback uses 1 - ya first.""")

# --- D1/D2/D3 quantified with the real Broker
print("\n-- engine-in-the-loop: the real engine.broker.Broker places each quote and processes prints --")
sys.path.insert(0, ROOT)
engine_ok = True
try:
    from engine.broker import Broker
    from engine.model import Market
except Exception as e:                                           # pragma: no cover
    engine_ok = False
    print("engine import failed:", repr(e))


def engine_fill(r, mode):
    """mode: 'step30_vis' (one process_resting at t1 with prints listed in step k+1, as engine/replay.py feeds),
             'tick120_vis' (a process_resting every 120 s with the same visible prints) or
             'tick120_all' (every 120 s with every unique print: what a live feed that sees all prints would give)."""
    k, t0, t1, mid_id = r["k"], r["t0"], r["t1"], r["mid"]
    m0 = fmk[k][mid_id]
    acct = dict(cash=1e9, orders=[], pos={}, bot="audit", pod="P8", n_fills=0, n_closed=0, n_wins=0, real=0.0, fees=0.0, oid=0)
    bk = Broker(cfg, t0, 0, {mid_id: Market(m0)}, {}, None)
    if r["sq"] == "bid":
        order = dict(inst=mid_id + ":Y", side="buy", qty=QTY, limit=r["L"], post_only=True, fair=0.5)
    else:
        order = dict(inst=mid_id + ":N", side="buy", qty=QTY, limit=round(1.0 - r["L"], 6), post_only=True, fair=0.5)
    bk.execute(acct, order)
    if not acct["orders"]:
        return None
    pl = prints.get(mid_id, [])
    nm = fmk[k + 1].get(mid_id)
    book1 = Market(nm if nm is not None else m0)
    only = None if mode == "tick120_all" else k + 1
    if mode == "step30_vis":
        if nm is None:                                           # D3: the market is off the board at the replay step
            return 0
        tr = [dict(ts=ts, yp=yp, n=n, side=side) for ts, yp, n, side, listed in pl if ts <= t1 and (only in listed)]
        b2 = Broker(cfg, t1, 1, {mid_id: book1}, {mid_id: tr}, None)
        b2.process_resting(acct)
    else:
        nwin = int(math.ceil((t1 - t0) / FAST_S))
        for j in range(nwin):
            a, b = t0 + j * FAST_S, min(t1, t0 + (j + 1) * FAST_S)
            tr = [dict(ts=ts, yp=yp, n=n, side=side) for ts, yp, n, side, listed in pl
                  if a < ts <= b and (only is None or only in listed)]
            if not tr:
                continue
            b2 = Broker(cfg, b, j + 1, {mid_id: book1}, {mid_id: tr}, None)
            b2.process_resting(acct)
    tokq = (acct["pos"].get(order["inst"]) or {}).get("q", 0.0)
    return int(round(tokq))


modes = ["step30_vis", "tick120_vis", "tick120_all"]
eng = {mm: {} for mm in modes}
if engine_ok:
    cand = [r for r in Q if r["q"] >= 1 or r["q_vis"] >= 1 or r["q_tick"] >= 1 or any(
        p[0] > r["t0"] and p[0] <= r["t1"] for p in prints.get(r["mid"], []))]
    cand = [r for r in cand if elig(prints.get(r["mid"], []), r["t0"], r["t1"], r["sq"], r["L"])]
    for mm in modes:
        for r in cand:
            g = engine_fill(r, mm)
            eng[mm][(r["k"], r["mid"], r["sq"])] = g
    # validate the script's own D1/D2/D3 formulas against the real broker
    def mine(r, mm):
        if mm == "step30_vis":
            return 0 if r["gone"] else r["q_vis"]
        return r["q_tick_vis"] if mm == "tick120_vis" else r["q_tick"]
    for mm in modes:
        bad = [(r["k"], r["mid"], r["sq"], mine(r, mm), eng[mm][(r["k"], r["mid"], r["sq"])]) for r in cand
               if (eng[mm][(r["k"], r["mid"], r["sq"])] or 0) != mine(r, mm)]
        print(f"  {mm:<12}: {len(cand)} candidate quote-sides run through Broker; script formula disagrees with the Broker on "
              f"{len(bad)}; first few {bad[:3]}")

    def variant_recs(mm):
        out = []
        for r in cand:
            g = eng[mm][(r["k"], r["mid"], r["sq"])]
            if g and g >= 1:
                rr = dict(r)
                rr["qe"] = g
                out.append(rr)
        return out

    print("\n  pooled markout, same marks as the original, quantity = what the real Broker fills:")
    V = {}
    seed = 100
    for mm, lab in [("step30_vis", "engine replay: one 30-min step, replay-visible prints, rung must be on the next board"),
                    ("tick120_vis", "engine, 120 s ticks, replay-visible prints"),
                    ("tick120_all", "engine, 120 s ticks, every unique print (live-feed upper case)")]:
        rs = variant_recs(mm)
        V[mm] = rs
        seed += 1
        a, b = pooled(rs, "m_mid", "qe", seed), pooled(rs, "m_bid", "qe", seed + 50)
        print(f"  {lab}\n      M_mid {fmt(a)}\n      M_bid {fmt(b)}")
    print("\n  script (orig rule: one floor per frame, all prints):")
    print(f"      M_mid {fmt(base)}\n      M_bid {fmt(base_bid)}")

# --- each deviation isolated with the (engine-validated) formulas
print("\n-- each deviation isolated (script formulas, validated against the Broker above): pooled M_mid / M_bid, original marks --")
print(f"   {'fill rule':<52}{'M_mid [cluster 95%]':<36}{'M_bid':<10}")


def qrule(name, qf, drop_gone=False):
    rs = []
    for r in Q:
        q = qf(r)
        if q >= 1 and not (drop_gone and r["gone"]):
            rr = dict(r)
            rr["qx"] = q
            if "m_mid" not in rr:
                rr["m_mid"], rr["m_bid"], rr["m_set"] = orig_marks(r["nm"], r["mid"], r["sq"], r["L"])
            rs.append(rr)
    a = pooled(rs, "m_mid", "qx", 120 + len(name))
    b = pooled(rs, "m_bid", "qx", 150 + len(name))
    print(f"   {name:<52}{a['mean']:+6.2f} [{a['lo']:+6.2f},{a['hi']:+6.2f}] f{a['fills']:>4} c{a['clusters']:>4}  {b['mean']:+6.2f}")
    return rs


qrule("original (one floor per frame, all prints)", lambda r: r["q"])
qrule("D1 only: replay-visible prints", lambda r: r["q_vis"])
qrule("D2 only: floor every 120 s tick", lambda r: r["q_tick"])
qrule("D3 only: rung must still be on the next board", lambda r: r["q"], drop_gone=True)
qrule("D1 + D2", lambda r: r["q_tick_vis"])
qrule("D1 + D3  (= engine replay, 30-min step)", lambda r: r["q_vis"], drop_gone=True)
qrule("D1 + D2 + D3", lambda r: r["q_tick_vis"], drop_gone=True)
qrule("D2 + D3 (live feed sees every print, 120 s ticks)", lambda r: r["q_tick"], drop_gone=True)

# --- D3 count, D6, D8, D4
gone_f = [r for r in F if r["gone"]]
print(f"\n-- D3  fills on a rung that is gone from the next frame: {len(gone_f)} of {len(F)} fills, {sum(r['q'] for r in gone_f)} contracts "
      f"(marked at settlement when known: {sum(1 for r in gone_f if r['m_mid'] is not None)})")
ng = [r for r in F if not r["gone"]]
print("   pooled M_mid without them:", fmt(pooled(ng, "m_mid", seed=31)))
print("   pooled M_mid ONLY them   :", fmt(pooled(gone_f, "m_mid", seed=32)))

pair = defaultdict(list)
for r in F:
    if abs(r["spt"] - 2) < 1e-6:
        pair[(r["k"], r["mid"])].append(r)
both = [v for v in pair.values() if len(v) == 2]
print(f"\n-- D6  fills at spread exactly 2 ticks (bid and ask quote the same YES price): {sum(len(v) for v in pair.values())} of {len(F)}; "
      f"rung-frames where BOTH sides filled: {len(both)} (each pair nets to exactly 0c of M_mid by construction)")
Fnp = [r for r in F if not ((r["k"], r["mid"]) in {(v[0]['k'], v[0]['mid']) for v in both})]
print("   pooled M_mid with those both-side pairs removed:", fmt(pooled(Fnp, "m_mid", seed=33)))
F3 = [r for r in F if r["spt"] >= 3 - 1e-6]
print("   pooled M_mid on fills with spread >= 3 ticks only (no same-price pairs, static edge > 0):", fmt(pooled(F3, "m_mid", seed=34)))
F2 = [r for r in F if abs(r["spt"] - 2) < 1e-6]
print("   pooled M_mid on fills with spread == 2 ticks only (static edge 0 vs mid):", fmt(pooled(F2, "m_mid", seed=35)))

print("\n-- D8  M_bid with Broker.mark's own fallback (0.9 x last of the token; no 1 - ya step):")
print("   on fills whose rung is still on the next board (so both marks are defined):")
print("   original M_bid:", fmt(pooled(ng, "m_bid", seed=36)))
print("   broker M_bid  :", fmt(pooled(ng, "m_bid_broker", seed=36)))
print("   (the full-sample difference, -4.05c vs -3.60c, is the D3 fill marked at settlement, not the fallback)")

per_frame = defaultdict(int)
for r in Q:
    per_frame[r["k"]] += 1
cnt = sorted(per_frame.values())
print(f"\n-- D4  quote-sides per frame: mean {np.mean(cnt):.1f}, median {np.median(cnt):.0f}, max {max(cnt)}; "
      f"frames with more than the 30-order cap: {sum(1 for c in cnt if c > 30)} of {len(cnt)}")
rng = np.random.default_rng(404)
byk = defaultdict(list)
for r in Q:
    byk[r["k"]].append(r)
pm = []
for d in range(300):
    num = den = 0.0
    for k, rs in sorted(byk.items()):
        pick = rs if len(rs) <= 30 else [rs[i] for i in rng.choice(len(rs), 30, replace=False)]
        for r in pick:
            if r["q"] >= 1 and r["m_mid"] is not None:
                num += r["q"] * r["m_mid"]
                den += r["q"]
    pm.append(100 * num / den if den else float("nan"))
pm = np.array(pm)
print(f"   random 30-quote subsets per frame, 300 draws: pooled M_mid mean {np.nanmean(pm):+.2f}c, 2.5-97.5% of draws "
      f"[{np.nanpercentile(pm, 2.5):+.2f}, {np.nanpercentile(pm, 97.5):+.2f}], draws with no fill {int(np.isnan(pm).sum())}  "
      "(uniform thinning leaves the mean unchanged; WHICH 30 a bot would pick is not knowable here)")

late = [r for r in F if r["q_vis"] < 1]
print(f"\n-- D1 detail: fills that exist only because of prints listed in an earlier step than their own timestamp: "
      f"{len(late)} fills, {sum(r['q'] for r in late)} contracts; M_mid of just those {fmt(pooled(late, 'm_mid', seed=37))}")

print("\n-- fill timing and tape coverage")
ft = np.array([(r["fill_ts"] - r["t0"]) / 60.0 for r in F])
tt = np.array([(r["t1"] - r["fill_ts"]) / 60.0 for r in F])
print(f"   fill time after posting: median {np.median(ft):.1f} min, mean {np.mean(ft):.1f}; time from fill to the t1 mark: median {np.median(tt):.1f} min, mean {np.mean(tt):.1f}, "
      f"fills marked within 5 min of the fill: {int((tt <= 5).sum())} of {len(F)}")
fr_all = []
for mid_id, pl in prints.items():
    if mid_id[2:].split('-')[0] not in SERIES:
        continue
    for ts, yp, n, side, listed in pl:
        i = int(np.searchsorted(TS, ts, side="left"))
        if 0 < i < len(TS):
            fr_all.append((ts - TS[i - 1]) / (TS[i] - TS[i - 1]))
h = np.histogram(fr_all, bins=10, range=(0, 1))[0]
print(f"   recorded six-series prints by decile of the 30-min window (first .. last): {h.tolist()}  <- recency skew in the recorder tape")
print("   => the sim's fills sit late in the window, so the t1 mark is a SHORT-horizon markout (minutes, not 30 min) for most fills.")

print("\n-- fill-level distribution of M_mid (cents) and influence of single clusters")
vals = np.array([100 * r["m_mid"] for r in F if r["m_mid"] is not None])
wts = np.array([r["q"] for r in F if r["m_mid"] is not None], float)
print(f"   fills {len(vals)}: share <0 {np.mean(vals < -1e-9):.2f}, =0 {np.mean(np.abs(vals) < 1e-9):.2f}, >0 {np.mean(vals > 1e-9):.2f}; "
      f"quantiles 5/25/50/75/95: {np.percentile(vals, [5, 25, 50, 75, 95]).round(2).tolist()}; unweighted mean {vals.mean():+.2f}c; contract-weighted {np.sum(vals * wts) / wts.sum():+.2f}c")
cl_sum = defaultdict(lambda: [0.0, 0.0])
for r in F:
    if r["m_mid"] is None:
        continue
    cl_sum[(r["evshort"] if "evshort" in r else r["event"], r["k"])][0] += r["q"] * r["m_mid"]
    cl_sum[(r["evshort"] if "evshort" in r else r["event"], r["k"])][1] += r["q"]
tot_n = sum(v[0] for v in cl_sum.values())
tot_d = sum(v[1] for v in cl_sum.values())
worst = sorted(cl_sum.items(), key=lambda kv: kv[1][0])[:8]
print(f"   pooled sum {100 * tot_n / tot_d:+.2f}c; the 8 most negative clusters (event, frame -> time UTC, contracts, cents-contribution to the pooled mean):")
rest_n, rest_d = tot_n, tot_d
for (ev_, k_), (nn, dd) in worst:
    print(f"      {str(ev_)[2:] if str(ev_).startswith('K:') else ev_:<22}{utc(TS[k_]):%m-%d %H:%M}Z  {dd:>4.0f} ctr  mean {100 * nn / dd:+7.2f}c  contribution {100 * nn / tot_d:+6.2f}c")
for n_drop in (1, 3, 8):
    rn = tot_n - sum(v[0] for _, v in worst[:n_drop])
    rd = tot_d - sum(v[1] for _, v in worst[:n_drop])
    print(f"   pooled mean after dropping the {n_drop} most negative cluster(s): {100 * rn / rd:+.2f}c")

# =============================================================================================== CHECK 2
hr("CHECK 2  MARK DEFINITION: the next-frame mid when the book is one-sided or wide")
cat = defaultdict(list)
for r in F:
    nm = r["nm"]
    if nm is None:
        cat["gone (settlement mark or unmarked)"].append(r)
    elif not r["two"]:
        cat["one-sided next book (mid undefined)"].append(r)
    elif r["wid1"] <= 2 + 1e-6:
        cat["two-sided, <= 2 ticks"].append(r)
    elif r["wid1"] < 4 - 1e-6:
        cat["two-sided, 3 ticks"].append(r)
    else:
        cat["two-sided, >= 4 ticks"].append(r)
order_c = ["two-sided, <= 2 ticks", "two-sided, 3 ticks", "two-sided, >= 4 ticks", "one-sided next book (mid undefined)",
           "gone (settlement mark or unmarked)"]
print(f"{'next-frame book of the filled rung':<40}{'fills':>6}{'ctrcts':>7}{'clust':>6} | M_mid")
for c in order_c:
    rs = cat.get(c, [])
    ncl = len({(r['event'], r['k']) for r in rs})
    print(f"{c:<40}{len(rs):>6}{sum(r['q'] for r in rs):>7}{ncl:>6} | {fmt(pooled(rs, 'm_mid', seed=41 + order_c.index(c)))}")
wide_or_one = len(cat["two-sided, >= 4 ticks"]) + len(cat["one-sided next book (mid undefined)"])
print(f"\nfills whose next-frame mid used a one-sided or >= 4-tick-wide book: {wide_or_one} of {len(F)} "
      f"(one-sided {len(cat['one-sided next book (mid undefined)'])}, >=4 ticks {len(cat['two-sided, >= 4 ticks'])}); plus 'gone' {len(cat['gone (settlement mark or unmarked)'])}")
Fg = [r for r in F if r["two"] and r["wid1"] <= 2 + 1e-6]
print("\nRESTRICTED to next frame two-sided and <= 2 ticks wide:")
print("   M_mid :", fmt(pooled(Fg, "m_mid", seed=51)))
print("   M_bid :", fmt(pooled(Fg, "m_bid", seed=52)))
Fg3 = [r for r in F if r["two"] and r["wid1"] <= 3 + 1e-6]
print("   (<= 3 ticks) M_mid:", fmt(pooled(Fg3, "m_mid", seed=53)))
print("   wide/one-sided/gone fills only, M_mid:", fmt(pooled([r for r in F if r not in Fg], "m_mid", seed=54)))

print("\nLast-trade marks (the market field 'last' is the last trade price; prints are in data/episodes trades):")
lr = [r for r in F if r["m_last1"] is not None]
print(f"   fills with next-frame 'last' available {len(lr)} of {len(F)}")
print("   M_last1  (market 'last' at frame k+1 vs fill price)             :", fmt(pooled(lr, "m_last1", seed=55)))
common = [r for r in lr if r["m_mid"] is not None]
print("   same fills, M_mid                                               :", fmt(pooled(common, "m_mid", seed=56)))
stale = 0
for r in lr:
    pl = [p for p in prints.get(r["mid"], []) if p[0] <= r["t1"]]
    if not pl or abs(pl[-1][1] - r["nm"]["last"]) > 1e-9:
        stale += 1
print(f"   'last' at k+1 differs from (or has no) latest recorded print <= t1: {stale} of {len(lr)} fills (recorder prints are a sample)")
lp = [r for r in F if r["m_lastprint"] is not None]
print(f"   fills with at least one later print on the rung before t1: {len(lp)} of {len(F)} (median later prints {np.median([r['n_post'] for r in lp]) if lp else 0:.0f})")
print("   M_lastprint (last print after the fill print, any side, vs fill)  :", fmt(pooled(lp, "m_lastprint", seed=57)))
print("   same fills, M_mid                                               :", fmt(pooled([r for r in lp if r['m_mid'] is not None], "m_mid", seed=58)))
print("   caveat: a trade price carries the bid-ask bounce (+-half-spread); it is a cross-check, not a better mark.")

# =============================================================================================== CHECK 3
hr("CHECK 3  SELECTION: how much of the loss is mechanical (a fill needs the market to trade through us)")
print("3a. Unconditional benchmark: the same quote geometry on ALL 9180 quote-sides, no fill condition")
allq = [r for r in Q if r["d1"] is not None]
num = sum(r["sgn"] * r["d1"] + r["static"] for r in allq)
print(f"   mean of (static + sign x next-frame mid change) over {len(allq)} quote-sides with a two-sided next book: {100 * num / len(allq):+.3f}c  "
      f"(= mean static {100 * np.mean([r['static'] for r in allq]):+.3f}c; the signed move cancels exactly because both sides are quoted on every rung)")
print("   => every cent below that in the pooled markout is created by conditioning on a fill.")

print("\n3b. Placebo: replace the filled rung's next-frame mid change by that of another eligible rung of the SAME (event, frame) cluster")
print("    (analytic expectation over the random draw; sign = the filled quote's side; pool = same cluster, optionally |mid0 gap| <= 0.15)")
pool = defaultdict(list)
for r in Q:
    if r["sq"] == "bid" and r["d1"] is not None:
        pool[(r["event"], r["k"])].append((r["mid0"], r["d1"], r["mid"]))
Fb = [r for r in F if r["two"]]
for r in Fb:
    ps = pool[(r["event"], r["k"])]
    r["pl_all"] = r["static"] + r["sgn"] * float(np.mean([d for _, d, _ in ps]))
    ps2 = [d for m0, d, _ in ps if abs(m0 - r["mid0"]) <= 0.15 + 1e-9]
    r["pl_near"] = r["static"] + r["sgn"] * float(np.mean(ps2))
    r["act_book"] = r["m_mid"]
    r["pool_n"] = len(ps)
print(f"   sample: filled quotes with a two-sided next book {len(Fb)} of {len(F)} fills")
a = pooled(Fb, "act_book", seed=61)
print("   actual    M_mid :", fmt(a))
p1 = pooled(Fb, "pl_all", seed=62)
p2 = pooled(Fb, "pl_near", seed=63)
print("   placebo (any rung of the cluster)      :", fmt(p1))
print("   placebo (rungs within 0.15 of the mid0):", fmt(p2))
d1_ = pooled(Fb, None, seed=64, vfun=lambda r: r["act_book"] - r["pl_all"])
d2_ = pooled(Fb, None, seed=65, vfun=lambda r: r["act_book"] - r["pl_near"])
print("   actual - placebo(any)  [rung-specific selection]:", fmt(d1_))
print("   actual - placebo(near) [rung-specific selection]:", fmt(d2_))
print("   static (mid0 - L) of these fills:", fmt(pooled(Fb, "static", seed=66)))

print("\n3c. Decomposition M_mid = static + (mid_fill - mid0) + (mid1 - mid_fill). mid_fill is a PROXY (no intra-frame books exist):")
print("    at-level print -> (L + opposite touch)/2 [our quote became the touch]; through print p -> p + spread0/2 for a bid (mirror for an ask)")
for r in Fb:
    p = r["fill_px"]
    if r["sq"] == "bid":
        mf = 0.5 * (r["L"] + r["ya"]) if p >= r["L"] - EPS else p + 0.5 * (r["ya"] - r["yb"])
        r["mech"] = mf - r["L"]
    else:
        mf = 0.5 * (r["L"] + r["yb"]) if p <= r["L"] + EPS else p - 0.5 * (r["ya"] - r["yb"])
        r["mech"] = r["L"] - mf
    mid1 = r["m_mid"]                                        # = (mid1 - L) or (L - mid1)
    r["post"] = mid1 - r["mech"]
    r["through"] = (p < r["L"] - EPS) if r["sq"] == "bid" else (p > r["L"] + EPS)
    r["frac_t"] = (r["fill_ts"] - r["t0"]) / (r["t1"] - r["t0"])
print(f"   fills where the triggering print is strictly THROUGH our price: {sum(r['through'] for r in Fb)} of {len(Fb)}; "
      f"median fill time {np.median([r['frac_t'] for r in Fb]):.2f} of the interval")
print("   at fill (mid_fill - L, 'mechanical')       :", fmt(pooled(Fb, "mech", seed=67)))
print("   after fill (mid1 - mid_fill, 'information'):", fmt(pooled(Fb, "post", seed=68)))
print("   total M_mid                                :", fmt(a))
for lab, sel in [("at-level triggers", [r for r in Fb if not r["through"]]), ("through triggers", [r for r in Fb if r["through"]])]:
    print(f"   {lab:<18}: M_mid {fmt(pooled(sel, 'act_book', seed=69))}\n   {'':<18}  at fill {fmt(pooled(sel, 'mech', seed=70))}\n   {'':<18}  after   {fmt(pooled(sel, 'post', seed=71))}")

print("\n3d. Markout horizon profile (mid at frame k+j vs fill price; rung gone -> settlement if known). Common sample = fills with all of j=1,2,4,8:")
cs = [r for r in F if all(r["m_j"][j] is not None for j in (1, 2, 4, 8))]
print(f"   common sample: {len(cs)} fills, {sum(r['q'] for r in cs)} contracts, {len({(r['event'], r['k']) for r in cs})} clusters")
for j in (1, 2, 4, 8):
    print(f"   j={j} (+{j * 30} min): {fmt(pooled(cs, None, seed=72 + j, vfun=lambda r, j=j: r['m_j'][j]))}")
print("   drift AFTER the fill window (increments, same common sample; martingale -> 0, information/momentum -> negative, reversal -> positive):")
for j in (2, 4, 8):
    print(f"      mid(k+{j}) - mid(k+1), signed for the side: {fmt(pooled(cs, None, seed=90 + j, vfun=lambda r, j=j: r['m_j'][j] - r['m_j'][1]))}")
print("   settlement (rungs in settled.json) :", fmt(pooled([r for r in F if r['m_set'] is not None], 'm_set', seed=80)))
print("   same fills at j=1 mid              :", fmt(pooled([r for r in F if r['m_set'] is not None], 'm_mid', seed=81)))

# =============================================================================================== CHECK 4
hr("CHECK 4  TIME STRUCTURE: by calendar day, by event, by weekend / reopen / weekday; leave-one-out")
REOPEN0 = datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc).timestamp()
REOPEN1 = datetime(2026, 12, 21, 2, 0, tzinfo=timezone.utc).timestamp()
for r in F:
    r["period"] = ("A weekend frames (12-19 23:36Z .. 12-20 22:00Z)" if r["t0"] < REOPEN0 else
                   ("B reopen window (12-20 22:00Z .. 12-21 02:00Z)" if r["t0"] < REOPEN1 else
                    ("C Mon 12-21 02:00Z onward" if r["date"] == "2026-12-21" else "D Tue 12-22")))
    r["evshort"] = r["event"][2:]


def table(label, groups, keyfn, minseed):
    print(f"\n{label}")
    print(f"{'group':<48}{'fills':>6}{'ctrcts':>7}{'clust':>6} | M_mid                                   | M_bid")
    for gi, g in enumerate(groups):
        rs = [r for r in F if keyfn(r) == g]
        if not rs:
            print(f"{g:<48}{0:>6}")
            continue
        a, b = pooled(rs, "m_mid", seed=minseed + gi), pooled(rs, "m_bid", seed=minseed + 50 + gi)
        print(f"{g:<48}{a['fills']:>6}{int(a['ctr']):>7}{a['clusters']:>6} | {a['mean']:+7.2f} [{a['lo']:+7.2f},{a['hi']:+7.2f}]       | {b['mean']:+7.2f} [{b['lo']:+7.2f},{b['hi']:+7.2f}]")


dates = sorted({r["date"] for r in F})
table("by UTC date of the quote frame", dates, lambda r: r["date"], 200)
periods = sorted({r["period"] for r in F})
table("by period (weekend frames / reopen / Monday / Tuesday)", periods, lambda r: r["period"], 300)
events = sorted({r["evshort"] for r in F})
table("by event (ladder-event = series x settlement date; quotes in 12-19..12-20 frames are on the 12-21 events)", events, lambda r: r["evshort"], 400)

print("\ncontribution of each period / bucket to the pooled mean (sum q*M over marked fills / all marked contracts):")
Fm = [r for r in F if r["m_mid"] is not None]
D = sum(r["q"] for r in Fm)
for lab, keyfn in (("period", lambda r: r["period"]), ("bucket", lambda r: r["bucket"])):
    for g in sorted({keyfn(r) for r in Fm}):
        rs = [r for r in Fm if keyfn(r) == g]
        print(f"   {lab:<7}{g:<50}{sum(r['q'] for r in rs):>6.0f} ctr ({100 * sum(r['q'] for r in rs) / D:4.1f}% of contracts)  contribution {100 * sum(r['q'] * r['m_mid'] for r in rs) / D:+6.2f}c")

print("\nperiod x hours-to-close bucket (weekend = frames before 12-20 22:00Z; from-reopen = everything after):")
print(f"   {'period':<14}{'bucket':<8}{'fills':>6}{'ctrcts':>7}{'clust':>6} | M_mid c [cluster 95%]               | M_bid")
for pl_, pf_ in (("weekend", lambda r: r["t0"] < REOPEN0), ("from reopen", lambda r: r["t0"] >= REOPEN0)):
    for bk in (">12h", "3-12h", "<3h"):
        rs = [r for r in F if pf_(r) and r["bucket"] == bk]
        if not rs:
            print(f"   {pl_:<14}{bk:<8}{0:>6}")
            continue
        a, b = pooled(rs, "m_mid", seed=600 + len(bk) + len(pl_)), pooled(rs, "m_bid", seed=650 + len(bk) + len(pl_))
        print(f"   {pl_:<14}{bk:<8}{a['fills']:>6}{int(a['ctr']):>7}{a['clusters']:>6} | {a['mean']:+7.2f} [{a['lo']:+7.2f},{a['hi']:+7.2f}]  | {b['mean']:+7.2f}")
    rs = [r for r in F if pf_(r)]
    a, b = pooled(rs, "m_mid", seed=690 + len(pl_)), pooled(rs, "m_bid", seed=691 + len(pl_))
    print(f"   {pl_:<14}{'ALL':<8}{a['fills']:>6}{int(a['ctr']):>7}{a['clusters']:>6} | {a['mean']:+7.2f} [{a['lo']:+7.2f},{a['hi']:+7.2f}]  | {b['mean']:+7.2f}")
    rs = [r for r in F if pf_(r) and r["bucket"] != "<3h"]
    a, b = pooled(rs, "m_mid", seed=692 + len(pl_)), pooled(rs, "m_bid", seed=693 + len(pl_))
    print(f"   {pl_:<14}{'>=3h':<8}{a['fills']:>6}{int(a['ctr']):>7}{a['clusters']:>6} | {a['mean']:+7.2f} [{a['lo']:+7.2f},{a['hi']:+7.2f}]  | {b['mean']:+7.2f}")
print("\nseries x (weekend | from reopen), M_mid:")
for sname in SERIES:
    out = []
    for pl_, pf_ in (("weekend", lambda r: r["t0"] < REOPEN0), ("from reopen", lambda r: r["t0"] >= REOPEN0)):
        rs = [r for r in F if r["series"] == sname and pf_(r)]
        a = pooled(rs, "m_mid", seed=700 + len(sname)) if rs else None
        out.append(f"{pl_} " + ("none" if a is None else f"{a['mean']:+6.2f}c (fills {a['fills']}, clusters {a['clusters']})"))
    print(f"   {sname:<10}" + " | ".join(out))

print("\nleave-one-out of the pooled M_mid (fills / clusters left):")
for e in events:
    rs = [r for r in F if r["evshort"] != e]
    print(f"   drop event {e:<24}: {fmt(pooled(rs, 'm_mid', seed=500))}")
for d in dates:
    rs = [r for r in F if r["date"] != d]
    print(f"   drop date  {d:<24}: {fmt(pooled(rs, 'm_mid', seed=501))}")
for p in periods:
    rs = [r for r in F if r["period"] != p]
    print(f"   drop period {p[:40]:<23}: {fmt(pooled(rs, 'm_mid', seed=502))}")
rs = [r for r in F if r["bucket"] != "<3h"]
print(f"   drop the <3h-to-close bucket          : {fmt(pooled(rs, 'm_mid', seed=503))}")
rs = [r for r in F if r["bucket"] == ">12h"]
print(f"   keep only the >12h bucket              : {fmt(pooled(rs, 'm_mid', seed=504))}")
# event-level view
em = []
for e in events:
    rs = [r for r in F if r["evshort"] == e]
    q = sum(r["q"] for r in rs)
    mm = sum(r["q"] * r["m_mid"] for r in rs if r["m_mid"] is not None) / sum(r["q"] for r in rs if r["m_mid"] is not None)
    em.append((e, 100 * mm, q))
print("\nevent-level means (equal weight over the 9 events): "
      f"{np.mean([x[1] for x in em]):+.2f}c ; contract-weighted pooled {base['mean']:+.2f}c; events with a negative mean {sum(1 for x in em if x[1] < 0)} of {len(em)}")
rng = np.random.default_rng(777)
bs = np.array([np.mean([em[i][1] for i in rng.integers(0, len(em), len(em))]) for _ in range(20000)])
print(f"   bootstrap over the 9 events (equal weight): 95% [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}]")
dm = []
for d in dates:
    rs = [r for r in F if r["date"] == d and r["m_mid"] is not None]
    dm.append((d, 100 * sum(r["q"] * r["m_mid"] for r in rs) / sum(r["q"] for r in rs)))
print("date-level means:", ", ".join(f"{d} {m:+.2f}c" for d, m in dm), f"; equal weight {np.mean([m for _, m in dm]):+.2f}c")
print("events pooled by the date of the frame are NOT independent (all six series share the macro day); 4 dates, 3 of them partial.")

# =============================================================================================== CORRECTED
hr("CORRECTED NUMBER: broker-faithful fills x restricted marks, with cluster and event/day-level intervals")


def rec_from(mm):
    return V[mm] if engine_ok else []


def with_q(rs, key="qe"):
    out = []
    for r in rs:
        rr = dict(r)
        rr["q"] = r[key]
        out.append(rr)
    return out


rows = []
if engine_ok:
    for mm, lab in [("step30_vis", "replay broker, 30-min step (D1+D3)"),
                    ("tick120_vis", "broker 120 s ticks, visible prints (D1+D2)"),
                    ("tick120_all", "broker 120 s ticks, all prints (D2)")]:
        rs = with_q(V[mm])
        g = [r for r in rs if r["two"] and r["wid1"] <= 2 + 1e-6]
        rows.append((lab, rs, g))
rows.insert(0, ("original script rule", [dict(r) for r in F], Fg))
print(f"{'fill rule':<44}{'marks':<22}{'M_mid  [cluster95]':<28}{'fills':>6}{'ctr':>6}{'clus':>5}{'events':>7}{'dates':>6}")
for lab, rs, g in rows:
    for ml, sel in (("all next-frame mids", rs), ("two-sided <=2 ticks", g)):
        s = pooled(sel, "m_mid", seed=900 + len(lab))
        if s is None:
            continue
        ne = len({r["event"] for r in sel if r["m_mid"] is not None})
        nd = len({r["date"] for r in sel if r["m_mid"] is not None})
        print(f"{lab:<44}{ml:<22}{s['mean']:+7.2f} [{s['lo']:+6.2f},{s['hi']:+6.2f}]   {s['fills']:>6}{int(s['ctr']):>6}{s['clusters']:>5}{ne:>7}{nd:>6}")
for lab, rs, g in rows[:1] + rows[2:3]:
    for ml, sel in (("all next-frame mids", rs), ("two-sided <=2 ticks", g)):
        s = pooled(sel, "m_bid", seed=950 + len(lab))
        print(f"   M_bid  {lab:<36}{ml:<22}{s['mean']:+7.2f} [{s['lo']:+6.2f},{s['hi']:+6.2f}]  clusters {s['clusters']}")

EF = with_q(V["step30_vis"]) if engine_ok else []
EFg = [r for r in EF if r["two"] and r["wid1"] <= 2 + 1e-6]
for r in EF:
    r["period"] = "weekend" if r["t0"] < REOPEN0 else "from reopen"
print("\nIntervals that respect the dependence structure. Rows: original rule; original rule + restricted marks;")
print("engine-faithful (replay broker: visible prints, rung must be on the next board); engine-faithful + restricted marks.")
print(f"   {'sample':<44}{'unit':<24}{'M_mid':>8}{'  95% interval':<20}{'units':>6}")
for lab, sel in (("original rule, all marks", F), ("original rule, two-sided <=2 tick marks", Fg),
                 ("ENGINE-FAITHFUL, all marks", EF), ("ENGINE-FAITHFUL, two-sided <=2 tick marks", EFg)):
    for gname, grp in (("cluster (event, frame)", ("event", "k")), ("event", ("event",)), ("UTC date", ("date",)), ("series x date", ("series", "date"))):
        s_ = pooled(sel, "m_mid", seed=990, group=grp)
        print(f"   {lab:<44}{gname:<24}{s_['mean']:+7.2f}c [{s_['lo']:+7.2f},{s_['hi']:+7.2f}]{s_['clusters']:>6}")
    nb = pooled(sel, "m_bid", seed=991)
    print(f"   {lab:<44}{'M_bid, cluster':<24}{nb['mean']:+7.2f}c [{nb['lo']:+7.2f},{nb['hi']:+7.2f}]{nb['clusters']:>6}")

print("\nENGINE-FAITHFUL sample split by regime (the number a reader should carry):")
for pl_ in ("weekend", "from reopen"):
    for ml, sel in (("all marks", [r for r in EF if r["period"] == pl_]), ("two-sided <=2 tick marks", [r for r in EFg if r["period"] == pl_ or ("period" in r and r["period"] == pl_)])):
        if not sel:
            continue
        a = pooled(sel, "m_mid", seed=1010 + len(pl_) + len(ml))
        b = pooled(sel, "m_bid", seed=1060 + len(pl_) + len(ml))
        ne = len({r["event"] for r in sel if r["m_mid"] is not None})
        nd = len({r["date"] for r in sel if r["m_mid"] is not None})
        print(f"   {pl_:<12}{ml:<26} M_mid {fmt(a)} events {ne} dates {nd} | M_bid {b['mean']:+.2f} [{b['lo']:+.2f},{b['hi']:+.2f}]")
rs = [r for r in EF if r["period"] == "from reopen" and r["bucket"] != "<3h"]
print("   from reopen, >= 3h to close, M_mid:", fmt(pooled(rs, "m_mid", seed=1100)))
rs = [r for r in EF if r["period"] == "from reopen" and r["bucket"] == "<3h"]
print("   from reopen, < 3h to close,  M_mid:", fmt(pooled(rs, "m_mid", seed=1101)))
print("\nDone.")
