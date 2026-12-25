#!/usr/bin/env python3
"""P4 weekly-ladder 'crossing move' study, quant P4, 2026-12-25.  READ-ONLY on data/ (engine.panel only), stdlib only, no network.
Run (repo root or anywhere):  python3 -I research/notes/p4-crossing-move-2026-12-25.py > research/notes/p4-crossing-move-2026-12-25.out.txt
SELF-UPDATING: it re-reads every frame from 12-19 00:00Z to the newest synced one (`bash scripts/sync_data.sh` first), recomputes every
window, episode, outcome and the frozen-rule scorecard.  Outcomes whose horizon has not yet happened are 'pending' and are not scored.

DEFINITIONS (all frozen, see FROZEN RULE at the bottom of the output)
* crossing x(t) of a KXAAAGASW-<date> event at frame t: EXACTLY research/notes/p4-daily-anchor-dod-2026-12-25.py cross_lin: linear in the YES
  MID between the first adjacent rung pair (sorted full strike list) with mid >= 0.5 then mid < 0.5; BOTH rungs need yb AND ya, else the
  frame does not qualify (None).  Reproduced first (section 0).
* perps class of a frame (frame['perps'][...]['open'], written by the engine from the exchange quote):
    CLOSED = KXRBOBFUTURE and KXDIESELFUTURE both open == 0.
    LIVE   = both open == 1 AND neither is 'unusable' (engine/perptape.py bar_flags rules mirrored at FRAME level, no look-ahead: a quote whose
             (bid, ask, ref) is identical to the previous frame's, or whose spread > 8 x the median of the previous <=96 usable open frame spreads
             with >= 8 of them: the 12-24 08:00-09:30Z Thursday freeze books carry open = 1 but are frozen wide templates).
    AMBIG  = anything else (one open and one closed, or open-but-unusable).  A window is CLOSED / OPEN(placebo) only if EVERY frame from t0 to t1
             has that class; AMBIG or mixed windows are dropped (counted).
* window (t0, t1): t0 < t1, t1 - t0 <= 3h + 6 min (frame jitter: 6 steps = 3.05h), both ends qualify, t0 >= first frame of the event + 6 h (the
  listing frame is a sparse 3-5 rung ladder).  PRIMARY (mode A, 'any lag'): m(t1) = x(t1) - x(t0*), t0* = the window start with the largest |move|;
  trigger when |m| >= 0.50c ($0.005).  A window with any AAA print's ledger ts (settle_values, daily or weekly) inside (t0, t1] is dropped: the premise is 'no print'.  Mode B ('net 3h'): t0 = the start whose lookback is closest to 3h within 2.5-3.1h.  Same for both classes.
* EPISODE: triggers of one event, one class, same sign, each within 3h of the previous trigger frame, are ONE episode; the decision frame is the
  FIRST trigger frame t1 (known at t1, no look-ahead).  INDEPENDENT unit = (class, UTC date of the decision frame): one bet per day, first
  episode of that day (weekly events overlap in time; in this ledger only one W event is ever listed at a time, so no cross-event overlap yet).
* outcomes from t1: f3 = x(t1+3h) - x(t1) (qualifying frame of the same event nearest t1+3h, +-20 min; else pending).  fP = x(last qualifying frame
  with ts <= P_next ts) - x(t1).  P_next = the first KXAAAGASD print in data/meta/settle_values.json whose settle ts > t1 (the ts is when the
  ledger recorded it = when it was knowable); P_prev = the last print with ts <= t1.  'print confirms' = sign(P_next - P_prev) == sign(m).
  Final-print column: the W event's own settle_values value when it exists (W-21: yes; W-28 pending until the 12-28 print).
* signed forward move s3 = sign(m) * f3: > 0 continued, < 0 reverted.  Statistics: exact two-sided sign test (zeros dropped) on the first episode
  of each independent day, plus an exact sign-flip permutation test on mean s3 (Monte Carlo 100k if n > 18).
"""
import sys, re, time, json, math, random, collections, statistics as st
from math import ceil
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
DATA = "/home/claude/kalshi-capital/data"
T0 = 1797638400.0                       # 2026-12-19 00:00Z
ID_W = re.compile(r"^K:KXAAAGASW-(\w+)-([\d.]+)$")
ID_D = re.compile(r"^K:KXAAAGASD-(\w+)$")
Z = lambda t: time.strftime("%m-%d %H:%MZ", time.gmtime(t))
DAY = lambda t: time.strftime("%m-%d", time.gmtime(t))
C = lambda x: "  --  " if x is None else f"{x*100:+.2f}c"
F4 = lambda x: "  --  " if x is None else f"{x:.4f}"

# ---------------------------------------------------------------- FROZEN PARAMETERS
THR = 0.005            # 0.50c crossing move
WIN = 3 * 3600 + 360   # 3h + 6 min jitter
WARM = 6 * 3600        # skip the first 6h after an event's first frame
H3 = 3 * 3600          # forward horizon
TOL3 = 1200            # +-20 min to find the frame nearest t1+3h
GAP_EP = 3 * 3600      # triggers closer than this (same sign, same class, same event) are one episode
MIN_N_DAYS = 15        # independent closed days needed before the verdict can leave UNDERPOWERED (see FROZEN RULE)
WIDE_K, WIDE_MIN_HIST, WIDE_LOOKBACK = 8.0, 8, 96     # engine/perptape.py constants, mirrored
PERPS = ("P:KXRBOBFUTURE", "P:KXDIESELFUTURE")


def cross_lin(rs):                      # as p4-daily-anchor-dod-2026-12-25.py cross_lin, also returns the straddle rungs
    rs = sorted(rs); mid = [((b + a) / 2 if b is not None and a is not None else None) for _, b, a in rs]
    for i in range(1, len(rs)):
        if mid[i] is not None and mid[i] < 0.5:
            if mid[i-1] is None or mid[i-1] < 0.5: return None
            k0, k1, v0, v1 = rs[i-1][0], rs[i][0], mid[i-1], mid[i]
            return k0 + (k1 - k0) * (v0 - 0.5) / (v0 - v1), (rs[i-1], rs[i])
    return None


def binom_two_sided(k, n):
    if n == 0: return None
    pm = [math.comb(n, i) / 2 ** n for i in range(n + 1)]
    return min(1.0, sum(p for p in pm if p <= pm[k] + 1e-15))


def binom_one_sided_ge(k, n):
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else None


def signflip_p(vals, seed=0):
    """two-sided sign-flip permutation p on the mean of vals (exact when n<=18, else 100k Monte Carlo)."""
    n = len(vals)
    if n == 0: return None
    obs = abs(sum(vals))
    if n <= 18:
        cnt = 0
        for mask in range(2 ** n):
            s = sum(v if (mask >> i) & 1 else -v for i, v in enumerate(vals))
            cnt += abs(s) >= obs - 1e-12
        return cnt / 2 ** n
    rng = random.Random(seed); cnt = 0
    for _ in range(100000):
        s = sum(v if rng.random() < 0.5 else -v for v in vals); cnt += abs(s) >= obs - 1e-12
    return cnt / 100000


def fee_pc(p, q, maker=False):
    """engine/fees.py: ceil(0.07*q*p*(1-p) to the cent) / q, dollars per contract (series fee = ['k',1.0,0]: maker pays 0)."""
    if maker: return 0.0
    raw = 0.07 * q * p * (1 - p)
    return (ceil(raw * 100 - 1e-9) / 100.0 if raw > 0 else 0.0) / q


# ---------------------------------------------------------------- load
frames = list(panel.frames(DATA, start=T0))
FT = [f["ts"] for f in frames]
sv = json.load(open(DATA + "/meta/settle_values.json"))
dprints = sorted((v["ts"], v["v"], k) for k, v in sv.items() if ID_D.match(k))           # (ledger ts, AAA print, event) daily prints
PTS = sorted([p[0] for p in dprints] + [v["ts"] for k, v in sv.items() if k.startswith("K:KXAAAGASW-")])   # every AAA print, ledger ts
wprint = {k[len("K:KXAAAGASW-"):]: v for k, v in sv.items() if k.startswith("K:KXAAAGASW-")}  # event suffix -> {'v','ts',..}

# perps class per frame (frame-level mirror of engine bar_flags)
hist = {t: [] for t in PERPS}; prevq = {t: None for t in PERPS}; CLS = []
for fr in frames:
    ops, usable = [], []
    for t in PERPS:
        q = (fr.get("perps") or {}).get(t)
        if not q: ops.append(None); usable.append(False); continue
        op = bool(q.get("open")); ops.append(op)
        bid, ask, ref = q.get("bid"), q.get("ask"), q.get("ref")
        key = (bid, ask, ref); mid = (bid + ask) / 2 if bid and ask else None
        sp = (ask - bid) / mid * 1e4 if mid else None
        ok = True
        if op:
            if prevq[t] is not None and key == prevq[t]: ok = False                      # frozen quote
            if sp is not None:
                rec = hist[t][-WIDE_LOOKBACK:]
                if len(rec) >= WIDE_MIN_HIST and sp > WIDE_K * sorted(rec)[len(rec) // 2]: ok = False   # wide template
                elif ok: hist[t].append(sp)
        prevq[t] = key; usable.append(ok)
    if all(o is False for o in ops): c = "CLOSED"
    elif all(o is True for o in ops) and all(usable): c = "LIVE"
    else: c = "AMBIG"
    CLS.append(c)

# W ladders
SER = collections.defaultdict(list)   # event -> [(frame idx, ts, x, (rung0, rung1), nrungs)]
FIRST = {}; NLIST = collections.Counter()
for i, fr in enumerate(frames):
    ev = collections.defaultdict(list)
    for m in fr.get("markets") or []:
        mt = ID_W.match(m.get("id", ""))
        if mt and (m.get("strike") or {}).get("floor") is not None:
            ev[mt.group(1)].append((float(m["strike"]["floor"]), m.get("yb"), m.get("ya")))
    for e, r in ev.items():
        FIRST.setdefault(e, fr["ts"]); NLIST[e] += 1
        cr = cross_lin(r)
        if cr: SER[e].append((i, fr["ts"], cr[0], cr[1], len(r)))
EVENTS = sorted(FIRST)

print(f"P4 crossing-move study.  frames {len(frames)}  {Z(FT[0])} -> {Z(FT[-1])}")
for e in EVENTS:
    print(f"  W event {e}: first frame {Z(FIRST[e])}, listed in {NLIST[e]} frames, {len(SER[e])} qualifying (two-sided straddle) frames, "
          f"settle print {wprint[e]['v'] if e in wprint else 'pending'}")
print("perps class of frames:", dict(collections.Counter(CLS)))
print("class transitions:", [(Z(FT[i]), CLS[i]) for i in range(len(CLS)) if i == 0 or CLS[i] != CLS[i-1]])
amb = [Z(FT[i]) for i in range(len(CLS)) if CLS[i] == "AMBIG"]
print(f"AMBIG frames ({len(amb)}): {amb[:12]}{' ...' if len(amb) > 12 else ''}")
try:        # cross-check against the engine's own bar flags (read-only)
    from engine import perptape
    bars = json.load(open(DATA + "/meta/perp_bars.json"))
    fl = {t[2:]: dict(zip([r[0] for r in bars[t[2:]]], perptape.bar_flags(bars[t[2:]]))) for t in PERPS}
    agree = dis = 0; ex = []
    for i, ts in enumerate(FT):
        slot = ts - ts % 1800
        if any(slot not in fl[t[2:]] for t in PERPS): continue
        fs = [fl[t[2:]][slot] for t in PERPS]
        eng = "CLOSED" if all(f_[0] == 0 for f_ in fs) else ("LIVE" if all(f_[0] == 1 and f_[1] == 0 for f_ in fs) else "AMBIG")
        if eng == CLS[i]: agree += 1
        else: dis += 1; ex.append((Z(ts), CLS[i], eng))
    print(f"cross-check vs engine bar_flags (30-min slot of each frame): agree {agree}, disagree {dis} {ex[:8]}")
except Exception as e:                                       # pragma: no cover
    print("engine bar_flags cross-check unavailable:", repr(e))

# ---------------------------------------------------------------- 0. reproduction
print("\n== 0. REPRODUCTION of the published crossings (W-28, 12-25) ==")
def near_ts(ev, ts, tol=900):
    r = min(SER[ev], key=lambda r: abs(r[1] - ts), default=None)
    return r if r and abs(r[1] - ts) <= tol else None
D25 = 1798156800.0           # 2026-12-25 00:00Z
for lab, hh, pub in (("13:08Z", 13 + 8 / 60, 3.3399), ("14:09Z", 14 + 9 / 60, 3.3422)):
    r = near_ts("26DEC28", D25 + hh * 3600)
    print(f"  W-28 {lab}: ledger {F4(r[2]) if r else None} (frame {Z(r[1]) if r else '--'})  published {pub:.4f}  {'MATCH' if r and abs(r[2]-pub) < 5e-5 else 'NO MATCH'}")
x1 = [r for r in SER["26DEC28"] if D25 <= r[1] < D25 + 86400]
print(f"  desk claim 'W-28 3.3373 -> 3.3444 in 2-3 h' on 12-25: frames at 3.3373 (+-0.5e-4): {[Z(r[1]) for r in x1 if abs(r[2]-3.3373) < 5e-5]}; "
      f"frames at 3.3444 (+-0.5e-4): {[Z(r[1]) for r in x1 if abs(r[2]-3.3444) < 5e-5]}  (empty list = value not in the synced frames)")
print("  12-25 W-28 crossing path (every 2nd qualifying frame):", " ".join(f"{Z(r[1])[6:]}={r[2]:.4f}" for r in x1[::2]))


# ---------------------------------------------------------------- 1. windows, triggers
def windows(ev, mode, thr=THR, noprint=True):
    """[(class, t1 row, t0 row, m)] one per trigger frame."""
    rows = SER[ev]; out = []; w0 = FIRST[ev] + WARM
    for j, r1 in enumerate(rows):
        cand = []
        for r0 in rows[:j]:
            lag = r1[1] - r0[1]
            if lag > WIN or r0[1] < w0: continue
            if noprint and any(r0[1] < pt <= r1[1] for pt in PTS): continue      # a print (ledger ts) inside the window is news
            cls = set(CLS[r0[0]:r1[0] + 1])
            if len(cls) != 1: continue
            c = next(iter(cls))
            if c == "AMBIG": continue
            cand.append((c, r0, lag))
        if not cand: continue
        if mode == "A":
            c, r0, lag = max(cand, key=lambda z: (abs(r1[2] - z[1][2]), -z[2]))
        else:
            cand = [z for z in cand if 9000 <= z[2] <= WIN]
            if not cand: continue
            c, r0, lag = min(cand, key=lambda z: abs(z[2] - 10800))
        m = r1[2] - r0[2]
        if abs(m) >= thr - 1e-12: out.append((c, r1, r0, m))
    return out


def episodes(trs):
    eps = []
    for c, r1, r0, m in sorted(trs, key=lambda z: z[1][1]):
        if eps and eps[-1]["c"] == c and (m > 0) == (eps[-1]["m"] > 0) and r1[1] - eps[-1]["last"] <= GAP_EP:
            eps[-1]["last"] = r1[1]; eps[-1]["n"] += 1; eps[-1]["pk"] = max(eps[-1]["pk"], abs(m)); continue
        eps.append(dict(c=c, r1=r1, r0=r0, m=m, last=r1[1], n=1, pk=abs(m)))
    return eps


def outcome(ev, ep):
    r1 = ep["r1"]; t1 = r1[1]; rows = SER[ev]; o = {}
    tg = t1 + H3; cand = [r for r in rows if r[1] > t1 and abs(r[1] - tg) <= TOL3]
    o["r3"] = min(cand, key=lambda r: abs(r[1] - tg)) if cand else None
    o["f3"] = o["r3"][2] - r1[2] if o["r3"] else None
    prev = [p for p in dprints if p[0] <= t1]; nxt = [p for p in dprints if p[0] > t1]
    o["Pp"] = prev[-1] if prev else None; o["Pn"] = nxt[0] if nxt else None
    o["rP"] = o["fP"] = o["dP"] = None
    if o["Pn"]:
        rr = [r for r in rows if t1 < r[1] <= o["Pn"][0]]
        o["rP"] = rr[-1] if rr else None
        o["fP"] = o["rP"][2] - r1[2] if o["rP"] else None
        o["dP"] = o["Pn"][1] - o["Pp"][1] if o["Pp"] else None
    w = wprint.get(ev)
    o["W"] = w["v"] if w else None
    return o


sgn = lambda v: (v > 0) - (v < 0)
ALL = {}     # (mode, class) -> list of (ev, ep, outcome)
for mode in ("A", "B"):
    for ev in EVENTS:
        for ep in episodes(windows(ev, mode)):
            ALL.setdefault((mode, ep["c"]), []).append((ev, ep, outcome(ev, ep)))
for ev in EVENTS:                       # variant: print exclusion OFF (NOT the frozen rule; shows what the exclusion removes)
    for ep in episodes(windows(ev, "A", THR, False)):
        ALL.setdefault(("Anp", ep["c"]), []).append((ev, ep, outcome(ev, ep)))

print("\n== 1. WINDOW ACCOUNTING (mode A: every ordered pair of qualifying frames <= 3h06m apart, t0 after the 6h warm-up, no AAA print's ledger ts inside the window) ==")
for ev in EVENTS:
    rows = SER[ev]; w0 = FIRST[ev] + WARM; tot = cl = lv = mx = npr = 0
    for j, r1 in enumerate(rows):
        for r0 in rows[:j]:
            if r1[1] - r0[1] > WIN or r0[1] < w0: continue
            if any(r0[1] < pt <= r1[1] for pt in PTS): npr += 1; continue
            tot += 1; cs = set(CLS[r0[0]:r1[0] + 1])
            if cs == {"CLOSED"}: cl += 1
            elif cs == {"LIVE"}: lv += 1
            else: mx += 1
    print(f"  {ev}: {len(rows)} qualifying frames; windows kept {tot} = CLOSED {cl} + LIVE-open {lv} + mixed/ambiguous dropped {mx}; windows dropped because an AAA print (ledger ts) fell inside: {npr}")

for cls in ("CLOSED", "LIVE"):
    mv = [(abs(m), Z(r1[1]), ev) for ev in EVENTS for c, r1, r0, m in windows(ev, "A", 0.0) if c == cls]
    mp = [(abs(m), Z(r1[1]), ev) for ev in EVENTS for c, r1, r0, m in windows(ev, "A", 0.0, False) if c == cls]
    print(f"  largest |move| in any {cls} window: frozen rule (no print inside) {C(max(mv)[0]) if mv else '--'} at {max(mv)[1] if mv else '--'}; print exclusion off {C(max(mp)[0]) if mp else '--'} at {max(mp)[1] if mp else '--'}")


def show(mode, cls):
    L = ALL.get((mode, cls), [])
    print(f"\n-- mode {mode}, perps {cls}: {len(L)} episodes (decision frame = first trigger frame)")
    for ev, ep, o in L:
        r1, r0, m = ep["r1"], ep["r0"], ep["m"]
        s3 = None if o["f3"] is None else sgn(m) * o["f3"]
        conf = "n/a" if o["dP"] is None or o["dP"] == 0 else ("yes" if sgn(o["dP"]) == sgn(m) else "NO")
        pn = f"{o['Pn'][1]:.4f} (ledger {Z(o['Pn'][0])}, {o['Pn'][2][len('K:KXAAAGASD-'):]})" if o["Pn"] else "pending"
        pp = f"{o['Pp'][1]:.4f} (ledger {Z(o['Pp'][0])})" if o["Pp"] else "--"
        wf = f"W print {o['W']:.4f}: |err| {C(abs(r1[2]-o['W']))} now vs {C(abs(r0[2]-o['W']))} before" if o["W"] else "W print pending"
        print(f"   {Z(r1[1])} W-{ev[-2:]}: x(t0) {F4(r0[2])} @{Z(r0[1])[6:]} -> x(t1) {F4(r1[2])}  move {C(m)} (triggers {ep['n']}, peak {C(ep['pk'])}, rungs {r1[3][0][0]:.2f}/{r1[3][1][0]:.2f})")
        print(f"        f3 (t1+3h {Z(o['r3'][1])[6:] if o['r3'] else 'pending'}): {C(o['f3'])}  signed {C(s3)} -> {'CONTINUED' if s3 and s3 > 0 else ('REVERTED' if s3 and s3 < 0 else 'n/a')}")
        print(f"        to next daily print: x at {Z(o['rP'][1])[6:] if o['rP'] else '--'} moved {C(o['fP'])}; next print {pn}; previous print {pp}; print change {C(o['dP'])} -> confirms move: {conf}")
        print(f"        final W print: {wf}")


for cls in ("CLOSED", "LIVE"):
    show("A", cls)
print("\n-- VARIANT, print exclusion OFF (not the frozen rule): episodes that exist only because a window straddles a print")
_k = lambda L: {(ev, ep["r1"][1]) for ev, ep, o in L}
for cls in ("CLOSED", "LIVE"):
    ex = [z for z in ALL.get(("Anp", cls), []) if (z[0], z[1]["r1"][1]) not in _k(ALL.get(("A", cls), []))]
    print(f"  {cls}: {len(ex)} extra episodes: " + "; ".join(f"{Z(ep['r1'][1])} W-{ev[-2:]} {F4(ep['r0'][2])}->{F4(ep['r1'][2])} {C(ep['m'])}" for ev, ep, o in ex))


# ---------------------------------------------------------------- 2. independent days and statistics
def indep(L):
    seen = {}
    for ev, ep, o in sorted(L, key=lambda z: z[1]["r1"][1]):
        seen.setdefault(DAY(ep["r1"][1]), (ev, ep, o))
    return list(seen.values())


def stats(L, label):
    I = indep(L); sc = [(ev, ep, o) for ev, ep, o in I if o["f3"] is not None]
    s3 = [sgn(ep["m"]) * o["f3"] for ev, ep, o in sc]
    nz = [v for v in s3 if abs(v) > 1e-12]; k = sum(v > 0 for v in nz)
    pv = [(ev, ep, o) for ev, ep, o in I if o["dP"] not in (None, 0)]
    kc = sum(sgn(o["dP"]) == sgn(ep["m"]) for ev, ep, o in pv)
    pf = [(ev, ep, o) for ev, ep, o in I if o["W"] is not None]
    kw = sum(abs(ep["r1"][2] - o["W"]) < abs(ep["r0"][2] - o["W"]) for ev, ep, o in pf)
    ec = [sgn(ep["m"]) * o["f3"] for ev, ep, o in L if o["f3"] is not None and abs(o["f3"]) > 1e-12]
    print(f"  {label}: all episodes (NOT independent) with a scored f3: {len(ec)}, continued {sum(v > 0 for v in ec)}, reverted {sum(v < 0 for v in ec)}")
    print(f"  {label}: episodes {len(L)}, independent days {len(I)} {sorted(DAY(ep['r1'][1]) for _, ep, _ in I)}, scored on f3 {len(sc)}")
    if sc:
        print("    signed f3 (>0 continued): " + " ".join(C(v) for v in s3) + f" | continued {k} of {len(nz)} nonzero, reverted {len(nz)-k}; mean {C(st.mean(s3))}")
        print(f"    exact two-sided sign test p = {binom_two_sided(k, len(nz)) if nz else None}; one-sided 'fade' (reverted >= {len(nz)-k} of {len(nz)}) p = {binom_one_sided_ge(len(nz)-k, len(nz)) if nz else None}; sign-flip permutation p (two-sided, mean) = {signflip_p(s3)}")
    print(f"    next-daily-print check: print moved the same way as the crossing in {kc} of {len(pv)} days with a scored print change; "
          f"final W print: crossing was closer to it after the move in {kw} of {len(pf)} days with a W print")
    return I, sc, s3, k, len(nz)


print("\n== 2. STATISTICS (first episode of each UTC day = the independent unit) ==")
R = {}
for mode in ("A", "B"):
    for cls in ("CLOSED", "LIVE"):
        print(f"[mode {mode} / {cls}{' = placebo' if cls == 'LIVE' else ''}]")
        R[(mode, cls)] = stats(ALL.get((mode, cls), []), cls)
print("\n  descriptive, OVERLAPPING trigger frames (mode A, every trigger frame with a scored +3h read; NOT independent, no p-value):")
for cls in ("CLOSED", "LIVE"):
    k = n = 0
    for ev in EVENTS:
        rows = SER[ev]
        for c, r1, r0, m in windows(ev, "A"):
            if c != cls: continue
            tg = r1[1] + H3; cand = [r for r in rows if r[1] > r1[1] and abs(r[1] - tg) <= TOL3]
            if not cand: continue
            f3 = min(cand, key=lambda r: abs(r[1] - tg))[2] - r1[2]
            if abs(f3) < 1e-12: continue
            n += 1; k += sgn(f3) == sgn(m)
    print(f"    {cls}: trigger frames {n}, +3h move continued {k}, reverted {n-k}")
a = R[("A", "CLOSED")]; b = R[("A", "LIVE")]
print(f"\n  CLOSED vs placebo (mode A, independent days): continued {a[3]}/{a[4]} vs {b[3]}/{b[4]}; mean signed f3 {C(st.mean(a[2])) if a[2] else '--'} vs {C(st.mean(b[2])) if b[2] else '--'}")
if a[2] and b[2]:
    pool = a[2] + b[2]; na = len(a[2]); obs = st.mean(a[2]) - st.mean(b[2]); rng = random.Random(1); cnt = 0; N = 20000
    for _ in range(N):
        rng.shuffle(pool); cnt += abs(st.mean(pool[:na]) - st.mean(pool[na:])) >= abs(obs) - 1e-12
    print(f"  label-permutation test of mean signed f3, closed minus open = {C(obs)}: p = {cnt/N:.3f} (20000 shuffles; n_closed {na}, n_open {len(b[2])})")


# ---------------------------------------------------------------- 3. fee wall
def rung_quote(ev, ts, k):
    i = min(range(len(FT)), key=lambda i: abs(FT[i] - ts))
    for m_ in frames[i]["markets"]:
        mt = ID_W.match(m_.get("id", ""))
        if mt and mt.group(1) == ev and abs(float(m_["strike"]["floor"]) - k) < 1e-9 and m_.get("yb") is not None and m_.get("ya") is not None:
            return m_["yb"], m_["ya"]
    return None


print("\n== 3. FEE WALL ==")
print("  taker fee per contract = ceil(0.07*q*p*(1-p) to the cent)/q (engine/fees.py); these ladders carry fee ['k',1.0,0] so the MAKER fee is 0:")
print("    p     q=1     q=10    q=100   q=1000")
for p in (0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9):
    print(f"    {p:.1f}  " + "  ".join(f"{fee_pc(p, q)*100:5.2f}c" for q in (1, 10, 100, 1000)))


def sinfo(row):
    (k0, b0, a0), (k1, b1, a1) = row[3]
    return dict(sp0=a0 - b0, sp1=a1 - b1, slope=((a0 + b0) / 2 - (a1 + b1) / 2) / (k1 - k0))     # price per $ of strike


print("  straddle-rung spread (ya-yb) and ladder slope at every qualifying frame after warm-up, by class:")
for cls in ("CLOSED", "LIVE"):
    sp = []; sl = []
    for ev in EVENTS:
        for r in SER[ev]:
            if CLS[r[0]] == cls and r[1] >= FIRST[ev] + WARM:
                s = sinfo(r); sp += [s["sp0"], s["sp1"]]; sl.append(s["slope"])
    if sp:
        sp.sort()
        print(f"    {cls}: frames {len(sl)}; spread median {st.median(sp)*100:.1f}c, p25 {sp[len(sp)//4]*100:.1f}c, p75 {sp[3*len(sp)//4]*100:.1f}c, max {sp[-1]*100:.1f}c; "
              f"slope median {st.median(sl)/100:.2f} of price per 1c of crossing (1c strike spacing)")
print("  per CLOSED decision frame (print-exclusion-OFF variant, a superset of the frozen rule's episodes): the continuation side bought at the straddle rung whose mid is nearest 0.5")
for ev, ep, o in ALL.get(("Anp", "CLOSED"), []):
    r1 = ep["r1"]; s = sinfo(r1); (k0, b0, a0), (k1, b1, a1) = r1[3]
    k, b, a = (k0, b0, a0) if abs((a0 + b0) / 2 - 0.5) <= abs((a1 + b1) / 2 - 0.5) else (k1, b1, a1)
    up = ep["m"] > 0
    px = a if up else 1 - b                                    # buy YES at ask (crossing rose) or NO at 1-yb (crossing fell)
    half = (a - b) / 2; f1, f100 = fee_pc(px, 1), fee_pc(px, 100); sl_c = s["slope"] / 100
    mark = None
    if o["r3"]:
        q0, q3 = rung_quote(ev, r1[1], k), rung_quote(ev, o["r3"][1], k)
        if q0 and q3: mark = sgn(ep["m"]) * (sum(q3) / 2 - sum(q0) / 2)
    print(f"    {Z(r1[1])} W-{ev[-2:]}: rung {k:.2f} bid/ask {b:.2f}/{a:.2f} (spread {(a-b)*100:.0f}c) buy {'YES' if up else 'NO'} @ {px:.2f}; taker fee {f1*100:.2f}c (q=1) / {f100*100:.2f}c (q=100); "
          f"half spread {half*100:.1f}c; entry cost {(half+f100)*100:.1f}c = {(half+f100)/sl_c*100/100 if sl_c else float('nan'):.2f}c of crossing move at slope {sl_c:.2f}/c; "
          f"observed 3h mid move of this rung in the continuation direction {C(mark)}")
print("  READ: a taker buying the continuation side pays half spread + fee at entry (hold to the print: no exit fee) and must see the rung mid move that much in his")
print("  favour; a round trip pays the whole spread + 2 fees.  A maker (fee 0 here) earns the half spread only on fills and loses it to adverse selection when the book is")
print("  running through his quote, which is exactly the situation a trigger describes.  Take the rung-mid cost above against the observed 3h mid move above.")

print("\n  threshold sensitivity (mode A; EXPLORATORY, only 0.50c is the frozen rule): episodes / independent days / independent days scored / continued of non-zero")
for thr, npr_ in ((0.002, True), (0.003, True), (0.004, True), (0.005, True), (0.005, False)):
    row = []
    for cls in ("CLOSED", "LIVE"):
        L = []
        for ev in EVENTS:
            for ep in episodes([w for w in windows(ev, "A", thr, npr_) if w[0] == cls]): L.append((ev, ep, outcome(ev, ep)))
        I = indep(L); sc = [(ev, ep, o) for ev, ep, o in I if o["f3"] is not None]
        nz = [sgn(ep["m"]) * o["f3"] for ev, ep, o in sc if abs(o["f3"]) > 1e-12]
        row.append(f"{cls}: {len(L)} ep / {len(I)} d / {len(sc)} scored / cont {sum(v > 0 for v in nz)} of {len(nz)}")
    print(f"    thr {thr*100:.1f}c{'' if npr_ else ' PRINT EXCLUSION OFF'}  " + " | ".join(row))

print("\n  BREAK-EVEN directional accuracy (descriptive, from all overlapping qualifying frame pairs 3h apart, per class; slope = price per 1c of crossing):")
for cls in ("CLOSED", "LIVE"):
    d3 = []; sl = []; sp = []
    for ev in EVENTS:
        rows = SER[ev]
        for r in rows:
            if CLS[r[0]] != cls or r[1] < FIRST[ev] + WARM: continue
            cand = [q for q in rows if q[1] > r[1] and abs(q[1] - (r[1] + H3)) <= TOL3 and set(CLS[r[0]:q[0] + 1]) == {cls}]
            if not cand: continue
            q = min(cand, key=lambda q: abs(q[1] - (r[1] + H3))); d3.append(abs(q[2] - r[2])); s_ = sinfo(r); sl.append(s_["slope"] / 100); sp += [s_["sp0"], s_["sp1"]]
    if not d3: print(f"    {cls}: no 3h pairs"); continue
    mv = st.mean(d3) * 100 * st.median(sl) * 100      # |crossing move| in cents x price per cent x 100 = expected |rung price move| in price-cents over 3h
    half = st.median(sp) / 2 * 100; fee = fee_pc(0.5, 100) * 100
    print(f"    {cls}: {len(d3)} pairs; mean |3h crossing move| {st.mean(d3)*100:.2f}c x slope {st.median(sl):.2f}/c = expected |rung price move| {mv:.1f}c; median half spread {half:.1f}c, fee (p=.5, q=100) {fee:.2f}c")
    for lab, cost in (("taker, entry only (hold to mark/print)", half + fee), ("taker round trip (exit at the bid, 2 fees)", 2 * half + 2 * fee)):
        print(f"       {lab}: cost {cost:.2f}c -> break-even hit rate {0.5 + cost / (2 * mv):.2f}" + ("  (>1: cannot be beaten at this move size)" if 0.5 + cost / (2 * mv) > 1 else ""))
    print(f"       maker (fee 0, buys at the bid): earns the half spread {half:.1f}c per fill, so it breaks even down to a hit rate of {0.5 - half / (2 * mv):.2f} conditional on a fill; adverse selection pushes the conditional rate below 0.5 on exactly the trigger days")

# ---------------------------------------------------------------- 4. verdict + frozen rule
nCd = len(R[("A", "CLOSED")][0]); nC = len(R[("A", "CLOSED")][1]); kC, nzC = R[("A", "CLOSED")][3], R[("A", "CLOSED")][4]
fade_hits = nzC - kC
p1 = binom_one_sided_ge(fade_hits, nzC) if nzC else None
mean_fade = -st.mean(R[("A", "CLOSED")][2]) if R[("A", "CLOSED")][2] else None
if nC < MIN_N_DAYS: verdict = "UNDERPOWERED"
elif p1 is not None and p1 <= 0.05 and mean_fade is not None and mean_fade > 0: verdict = "SUPPORTED (fade; fee-wall check in section 3 still applies)"
elif p1 is not None and p1 > 0.20: verdict = "NOT SUPPORTED"
else: verdict = "UNDERPOWERED"
print("\n== 4. VERDICT (computed by the frozen decision rule below) ==")
print(f"  independent CLOSED days: {nCd}, of which scored on f3: {nC} (need {MIN_N_DAYS}); fade hits {fade_hits} of {nzC}; one-sided p = {p1}")
print(f"  VERDICT: {verdict}")
print("""
== FROZEN FORWARD RULE (frozen 2026-12-25; a future run of this unchanged script scores it on whatever frames exist) ==
  Universe   KXAAAGASW-* weekly events, crossing = cross_lin (two-sided straddle).  One bet per UTC day (the first episode of the day; weekly events overlap in
             time, so if two are listed the earliest-closing one is used).
  Trigger    at frame t1: BOTH KXRBOBFUTURE and KXDIESELFUTURE have open == 0 in EVERY frame from t0 to t1 (class CLOSED), t1 - t0 <= 3h06m, both ends qualify,
             t0 >= event first frame + 6h, NO AAA print (daily or weekly, settle_values ledger ts) with t0 < ts <= t1 (the premise is 'no print'), |x(t1) - x(t0)| >= 0.50c
             for some such t0 (the largest is recorded).  Windows touching a frame where either perp is open,
             or open-but-frozen/wide, are not triggers.  Triggers of one event with the same sign within 3h of each other are one episode; decide at the first t1.
  Direction  FADE: expect x to move back toward x(t0) over the next 3h.  Pre-declared from the request framing ('no print, no release, perps closed' = no
             information); it was NOT fitted to the 12-25 data.  hit = sign(m) * (x(t1+3h) - x(t1)) < 0, nearest qualifying frame to t1+3h within +-20 min.
  Score      per independent day: hit/miss; secondary: does the next daily print (ledger ts > t1) move the same way as the crossing; tertiary: is the crossing closer to
             the event's own W print after the move than before.  Placebo: the identical trigger with class LIVE (perps open and usable).
  Decision   UNDERPOWERED until >= 15 independent CLOSED days have a scored f3 (a sign test cannot reach p < 0.05 below 5 days, and at a true hit rate of 0.8 only
             about 15 days give ~80% power).  Then SUPPORTED iff one-sided exact binomial p (hits / non-zero days) <= 0.05 AND mean fade move x slope exceeds
             half spread + taker fee of section 3; NOT SUPPORTED iff p > 0.20; else UNDERPOWERED.  If the placebo shows the same direction at p <= 0.05 it is a
             property of the ladder, not of closure, and the closed-perp claim fails.
  Pace       perps are closed on weekends (Fri ~22Z -> Sun ~23Z) and exchange holidays: about 2 independent closed days a weekend, so 15 days is 7-8 weekends unless
             holidays add some, and weekend ladders can be pinned (the W-21 Saturday had a qualifying crossing in only a handful of frames), which slows it further.""")
