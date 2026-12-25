"""P4 straddle-depth study for the P4-06 thesis-flip exit (desk trader request 2, 2026-12-25). PAPER, read-only, measurement only.

Run (full, ~30-60 s):  python3 -I research/notes/p4-straddle-depth-2026-12-25.py > research/notes/p4-straddle-depth-2026-12-25.out.txt
Run (one line only):   python3 -I research/notes/p4-straddle-depth-2026-12-25.py --line      # the desk-book line for the newest frame, no replay

Self-updating: every frame from 2026-12-19 00:00Z to the newest one on file (engine.panel.frames reads data/snaps while it exists and the
permanent panel after), the D event = nearest-closing open KXAAAGASD event in the frame, the W event = nearest-closing open KXAAAGASW
event in the frame (W-28 now; the bot's book is checked to sit in it). Nothing about a date is hard-coded except the reproduction checks
of 12-25, which print 'n/a' if their frame is not there.

Definitions (all from the frame's own quotes, no later data):
  crossing   = strike where the YES mid crosses 0.5, linear between the FIRST adjacent pair (full sorted strike list) with mid>=0.5 then mid<0.5,
               both rungs need yb AND ya (research/notes/p4-daily-anchor-dod-2026-12-25.py, cross_lin copied, it also returns the pair).
  straddle   = that adjacent pair (lo = the >=0.5 rung, hi = the <0.5 rung) plus the next rung on each side (list neighbours lo-1 and hi+1).
  size       = ybs (YES best-bid size) and yas (YES best-ask size) of the rung, lots; a missing side counts as 0.
  thick rung = both a bid and an ask present and ybs >= 100 and yas >= 100.   thk = thick rungs among the (up to) 4 straddle rungs.
  pair_min   = min(ybs, yas) over the two rungs of the pair; spr = the wider spread (ya-yb) of the two rungs, in cents.
  THIN       = pair_min < 100 lots on the D event or on the W event.   THIN_D / THIN_W = the same for one event. NOX = no two-sided straddle exists.
  bot pair   = the pair the bot itself uses: strategies/p4_fuel/p4_gas_ladder_drift.crossing (probit-linear, a one-sided bid >= 0.5 can be the lower
               rung). Shown as THIN_b where it is asked for (daily events and roll frames).
Section 3 replays the bot as research/notes/p4-p406-harness-nogap-2026-12-25.py does (h.py imported unchanged, venue-stamped results
revealed from tick 246, judge() copied verbatim, variant A only, live margin schedule, engine Broker) and reads shift/need from the replay's trace.
Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ is written."""
import sys, re, time, copy, json, pathlib, collections, statistics as st, types
sys.dont_write_bytecode = True
HERE_ = pathlib.Path(__file__).resolve().parent
ROOT_ = HERE_.parents[1]
for _p in (str(HERE_ / "p4-holiday-gap-2026-12-25"), str(ROOT_)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from engine import panel                                    # noqa: E402

DATA = str(ROOT_ / "data")
T0 = 1797638400.0            # 2026-12-19 00:00Z
MIN_LOTS = 100.0
ID = re.compile(r"^K:KXAAAGAS([DW])-(\d{2})([A-Z]{3})(\d{2})-([\d.]+)$")
Z = lambda t, f="%m-%d %H:%MZ": time.strftime(f, time.gmtime(t))
f4 = lambda x: "  --  " if x is None else f"{x:.4f}"
YN = {True: "Y", False: "N", None: "NOX"}


# ---------------------------------------------------------------------------------------------- crossing and straddle
def cross_lin(rs):
    """From p4-daily-anchor-dod-2026-12-25.py (same logic; also returns the pair's list indices). rs = [(strike, yb, ya)] -> (x, i-1, i) or None."""
    rs = sorted(rs); mid = [((b + a) / 2 if b is not None and a is not None else None) for _, b, a in rs]
    for i in range(1, len(rs)):
        if mid[i] is not None and mid[i] < 0.5:
            if mid[i-1] is None or mid[i-1] < 0.5: return None
            k0, k1, v0, v1 = rs[i-1][0], rs[i][0], mid[i-1], mid[i]
            return k0 + (k1 - k0) * (v0 - 0.5) / (v0 - v1), i - 1, i
    return None


def ladders(fr):
    """{event: sorted [(strike, yb, ya, ybs, yas, id)]} of the D/W (series KXAAAGASD / KXAAAGASW) rungs of one frame, and {event: (series, close, open, yy, mon, dd)}."""
    ev, meta = collections.defaultdict(list), {}
    for m in fr.get("markets") or []:
        mt = ID.match(m.get("id", ""))
        if mt and (m.get("strike") or {}).get("floor") is not None:
            e = m["event"]
            ev[e].append((float(m["strike"]["floor"]), m.get("yb"), m.get("ya"), float(m.get("ybs") or 0.0), float(m.get("yas") or 0.0), m["id"]))
            meta[e] = (mt.group(1), m["close"], m.get("open"), int(mt.group(2)), mt.group(3), int(mt.group(4)))
    return {e: sorted(v) for e, v in ev.items()}, meta


def depth(rows, i_lo, i_hi):
    """Straddle numbers for the pair (i_lo, i_hi) of one event's rows. A missing side has size 0."""
    def rung(j):
        k, b, a, bs, as_, _i = rows[j]
        two = b is not None and a is not None
        return dict(k=k, two=two, bs=bs if b is not None else 0.0, as_=as_ if a is not None else 0.0,
                    spr=round((a - b) * 100, 2) if two else None, thick=two and bs >= MIN_LOTS and as_ >= MIN_LOTS)
    pair = [rung(i_lo), rung(i_hi)]
    four = [rung(j) for j in (i_lo - 1, i_lo, i_hi, i_hi + 1) if 0 <= j < len(rows)]
    sprs = [r["spr"] for r in pair if r["spr"] is not None]
    mb, ma = min(r["bs"] for r in pair), min(r["as_"] for r in pair)
    return dict(lo=pair[0], hi=pair[1], n_thick=sum(r["thick"] for r in four), n4=len(four), min_bid=mb, min_ask=ma, pair_min=min(mb, ma),
                spr=max(sprs) if sprs else None, thin=min(mb, ma) < MIN_LOTS)


def read_event(rows):
    c = cross_lin([(k, b, a) for k, b, a, _bs, _as, _i in rows])
    if c is None:
        return dict(x=None, d=None, nr=len(rows))
    return dict(x=c[0], d=depth(rows, c[1], c[2]), nr=len(rows), pair=(c[1], c[2]))


def frame_read(fr):
    """One frame -> D (nearest-closing open daily) and W (nearest-closing open weekly) reads and the THIN flags."""
    ev, meta = ladders(fr)
    out = {"ts": fr["ts"]}
    for tag in ("D", "W"):
        cand = sorted((meta[e][1], e) for e in ev if meta[e][0] == tag and meta[e][1] > fr["ts"])
        if not cand:
            out[tag] = None
            continue
        e = cand[0][1]
        r = read_event(ev[e]); r.update(event=e, lab=f"{tag}-{meta[e][5]:02d}", close=meta[e][1])
        out[tag] = r
    td = None if out["D"] is None or out["D"]["d"] is None else out["D"]["d"]["thin"]
    tw = None if out["W"] is None or out["W"]["d"] is None else out["W"]["d"]["thin"]
    out["thin_d"], out["thin_w"] = td, tw
    out["thin"] = None if (td is None and tw is None) else bool(td or tw)      # an event with no straddle is NOX and does not count as thin
    out["nox"] = [n for n, v in (("D", td), ("W", tw)) if v is None and out[n] is not None]   # NOX only where the event is open but has no two-sided straddle
    return out


def desc(r):
    if r is None:
        return "none"
    d = r["d"]
    if d is None:
        return f"{r['lab']} r{r['nr']} NOX"
    return (f"{r['lab']} r{r['nr']} x{r['x']:.4f} str {d['lo']['k']:.3f}/{d['hi']['k']:.3f} thick {d['n_thick']}/{d['n4']} min bid {d['min_bid']:.0f}/ask {d['min_ask']:.0f} "
            f"spr {d['spr']:.0f}c{' THIN' if d['thin'] else ''}")


def summary_line(frame=None):
    """THE DESK-BOOK LINE (one line, paste as is). frame=None -> newest frame on file.
    THIN=Y: the straddle pair of the D anchor ladder and/or of the W ladder holds < 100 lots on a bid or ask side, so the crossing the exit compares is built from thin quotes.
    NOX: no two-sided straddle on that event. thick n/m: straddle rungs (pair + one each side) with bid AND ask >= 100 lots."""
    if frame is None:
        for frame in panel.frames(DATA, start=T0):
            pass
    r = frame_read(frame)
    return f"{Z(r['ts'])} THIN={YN[r['thin']] if r['thin'] is not None else 'n/a'} (D {YN[r['thin_d']]}, W {YN[r['thin_w']]}) | {desc(r['D'])} | {desc(r['W'])}"


if "--line" in sys.argv:
    print(summary_line())
    sys.exit(0)

# ---------------------------------------------------------------------------------------------- 0. frames
FR = [fr for fr in panel.frames(DATA, start=T0) if fr.get("ok")]
RD = [frame_read(fr) for fr in FR]
HEALTH = json.load(open(ROOT_ / "data/health.json"))
print(f"frames {len(FR)} (ok only) {Z(FR[0]['ts'])} -> {Z(FR[-1]['ts'], '%m-%d %H:%M:%SZ')}; data/health.json tick {HEALTH['tick']} ({HEALTH['iso']}); threshold {MIN_LOTS:.0f} lots")
print("NOTE: frames hold only the markets the engine kept (snaps _compact: vol24>0 or held/watched), so 'rungs listed' = rungs present in the frame, not necessarily every rung Kalshi lists.")

# ---------------------------------------------------------------------------------------------- 1a. reproduction of the dod numbers
print("\n== 1a. REPRODUCTION of research/notes/p4-daily-anchor-dod-2026-12-25.md (same crossing function)")


def near_frame(day_prefix, hh, mm, tol_min=20):
    best = min((r for r in RD if Z(r["ts"])[:5] == day_prefix), key=lambda r: abs(r["ts"] % 86400 - (hh * 3600 + mm * 60)), default=None)
    return best if best and abs(best["ts"] % 86400 - (hh * 3600 + mm * 60)) <= tol_min * 60 else None


for lab, pre, hh, mm, ev, pub in (("D-26 at 13:08Z", "12-25", 13, 8, "D", 3.3479), ("D-26 at 14:09Z", "12-25", 14, 9, "D", 3.3486), ("W-28 at 13:08Z", "12-25", 13, 8, "W", 3.3399)):
    r = near_frame(pre, hh, mm)
    x = None if r is None or r[ev] is None else r[ev]["x"]
    ok = x is not None and abs(round(x, 4) - pub) < 5e-5
    print(f"  {lab}: published {pub:.4f}; here frame {Z(r['ts'], '%m-%d %H:%M:%SZ') if r else 'n/a'} {r[ev]['lab'] if r and r[ev] else ''} x = {f4(x)}  -> {'MATCH' if ok else 'NO MATCH' if x is not None else 'n/a'}")
print(f"  D frames with a two-sided straddle: {sum(1 for r in RD if r['D'] and r['D']['x'] is not None)} of {sum(1 for r in RD if r['D'])} frames with an open daily")

print("\n== 1b. RUNG DUMP of the reproduction frames (every D/W rung of the straddle neighbourhood in the frame: strike, yb/ya, bid size / ask size in lots)")
for pre, hh, mm in (("12-25", 13, 8), ("12-25", 14, 9)):
    r = near_frame(pre, hh, mm)
    if not r:
        continue
    fr_ = FR[RD.index(r)]
    ev_, meta_ = ladders(fr_)
    for tag in ("D", "W"):
        rr = r[tag]
        if rr is None or rr["d"] is None:
            continue
        rows_ = ev_[rr["event"]]
        a_, b_ = rr["pair"]
        print(f"  {Z(r['ts'], '%m-%d %H:%M:%SZ')} {rr['lab']} x {rr['x']:.4f}, rungs {len(rows_)}, pair = rows {a_},{b_}; rungs shown = pair +-2:")
        for j in range(max(0, a_ - 2), min(len(rows_), b_ + 3)):
            k_, yb_, ya_, bs_, as_, _id = rows_[j]
            print(f"     {'>>' if j in (a_, b_) else '  '} {k_:.3f}  yb {yb_ if yb_ is not None else '--'}  ya {ya_ if ya_ is not None else '--'}   bid size {bs_ if yb_ is not None else 0:8.2f}  ask size {as_ if ya_ is not None else 0:8.2f}")

# ---------------------------------------------------------------------------------------------- 1. per-frame table
print("\n== 1. EVERY FRAME: D = nearest-closing open daily, W = nearest-closing open weekly. x = linear 0.5 crossing; str = straddle pair strikes;")
print("   thk = straddle rungs (pair + next rung each side) with bid AND ask >= 100 lots; minB/minA = smallest bid / ask size over the pair (lots); spr = wider rung of the pair (c); r = rungs in frame.")
print("   THIN = pair min size < 100 on D or W; NOX = no two-sided straddle on that event.")
print(f"{'time(Z)':11s} {'D':5s} {'r':>2s} {'x':>6s} {'str':>11s} {'thk':>3s} {'minB':>6s} {'minA':>6s} {'spr':>4s} | {'W':5s} {'r':>2s} {'x':>6s} {'str':>11s} {'thk':>3s} {'minB':>6s} {'minA':>6s} {'spr':>4s} | THIN")


def cells(r):
    if r is None:
        return f"{'-':5s} {'':>2s} {'':>6s} {'':>11s} {'':>3s} {'':>6s} {'':>6s} {'':>4s}"
    d = r["d"]
    if d is None:
        return f"{r['lab']:5s} {r['nr']:2d} {'NOX':>6s} {'':>11s} {'':>3s} {'':>6s} {'':>6s} {'':>4s}"
    return (f"{r['lab']:5s} {r['nr']:2d} {r['x']:.4f} {d['lo']['k']:.3f}/{d['hi']['k']:.3f} {d['n_thick']}/{d['n4']} {d['min_bid']:6.0f} {d['min_ask']:6.0f} {d['spr']:4.0f}")


for r in RD:
    th = {True: "THIN", False: "ok", None: "n/a"}[r["thin"]]
    if r["thin"] is not None and r["nox"]:
        th += "(" + "".join(r["nox"]) + " NOX)"
    print(f"{Z(r['ts']):11s} {cells(r['D'])} | {cells(r['W'])} | {th}")

# ---------------------------------------------------------------------------------------------- 2. THIN per D event
print("\n== 2. THIN PER DAILY EVENT. first = the first frame the event appears in (D-20 was listed 12-19 13:00Z, BEFORE the ledger's first frame, so its 'first' is the 23:36Z frame, not the listing frame).")
print("   Counts are 'frames THIN / frames where the pair exists'. THIN_b = the pair the bot's own crossing() picks on that daily ladder (probit-linear, one-sided bids allowed).")
import strategies.p4_fuel.p4_gas_ladder_drift as G           # noqa: E402  (the bot module, read only)
from engine.model import Market                              # noqa: E402
probe = G.GasLadderDrift({})


def mk(m):
    m = dict(m)
    if "nas" not in m:
        m["nas"] = m.get("ybs", 0.0) if m.get("na") is not None else 0.0
    if "nbs" not in m:
        m["nbs"] = m.get("yas", 0.0) if m.get("nb") is not None else 0.0
    return Market(m)


def bot_pair_thin(fr, event):
    """THIN of the pair the bot's own crossing() picks on `event` in this frame: (thin|None, pair_min, (strike_lo, strike_hi))."""
    shim = types.SimpleNamespace(markets=[mk(m) for m in fr["markets"] if m.get("event") == event])
    e = probe.open_events(shim, {}).get(event)
    cx = G.crossing(e["rows"]) if e else None
    if cx is None:
        return None, None, None
    lo, hi = e["rows"][cx["a"]], e["rows"][cx["b"]]
    mn = min(min((m.ybs or 0.0) if m.yb is not None else 0.0, (m.yas or 0.0) if m.ya is not None else 0.0) for m in (lo[2], hi[2]))
    return mn < MIN_LOTS, mn, (lo[0], hi[0])


byD = collections.OrderedDict()
for i, r in enumerate(RD):
    if r["D"]:
        byD.setdefault(r["D"]["event"], []).append(i)
print(f"{'event':5s} {'first frame':11s} {'frames':>6s} {'rungs':>6s} | FIRST frame: {'pairmin':>7s} THIN_D THIN | FIRST HOUR: THIN_D     THIN      | WHOLE DAY: THIN_D     THIN      NOX_D  | THIN_b     | pair-min median [min..max]")
for e, idx in byD.items():
    rs = [RD[i] for i in idx]
    first = rs[0]
    fh = [r for r in rs if r["ts"] < first["ts"] + 3600]
    c2 = lambda sel, key: f"{sum(1 for r in sel if r[key] is True):2d}/{sum(1 for r in sel if r[key] is not None):2d}"
    tb = [bot_pair_thin(FR[i], e) for i in idx]
    pm = [r["D"]["d"]["pair_min"] for r in rs if r["D"]["d"]]
    print(f"{first['D']['lab']:5s} {Z(first['ts']):11s} {len(rs):6d} {min(r['D']['nr'] for r in rs):2d}-{max(r['D']['nr'] for r in rs):<3d} | "
          f"{('%7.0f' % first['D']['d']['pair_min']) if first['D']['d'] else '    NOX'} {YN[first['thin_d']]:>6s} {YN[first['thin']]:>4s} | "
          f"n={len(fh):2d} {c2(fh,'thin_d')}   {c2(fh,'thin')}  | n={len(rs):2d} {c2(rs,'thin_d')}  {c2(rs,'thin')}   {sum(1 for r in rs if r['thin_d'] is None):2d}   | "
          f"{sum(1 for t in tb if t[0] is True):2d}/{sum(1 for t in tb if t[0] is not None):2d} (none {sum(1 for t in tb if t[0] is None)}) | "
          f"{(st.median(pm) if pm else float('nan')):.0f} [{(min(pm) if pm else float('nan')):.0f}..{(max(pm) if pm else float('nan')):.0f}]")
print(f"  all frames: pair exists on D or W {sum(1 for r in RD if r['thin'] is not None)} of {len(RD)}; THIN {sum(1 for r in RD if r['thin'] is True)}; THIN_D {sum(1 for r in RD if r['thin_d'] is True)}/{sum(1 for r in RD if r['thin_d'] is not None)}; THIN_W {sum(1 for r in RD if r['thin_w'] is True)}/{sum(1 for r in RD if r['thin_w'] is not None)}")
print(f"  frames with no open daily (the ~05Z-13Z gap): {sum(1 for r in RD if r['D'] is None)}; with no open weekly: {sum(1 for r in RD if r['W'] is None)}")
print(f"  n = {len(byD)} daily events (D-20 only partly in the ledger); each is ~31 consecutive 30-min frames of one day, so frames within an event are serially dependent. These are counts, not frequencies.")

# ---------------------------------------------------------------------------------------------- 3. replay of the exit trigger (the nogap harness's machinery)
print("\n== 3. EXIT TRIGGER ON EVERY ROLL: variant A as coded, replayed as p4-p406-harness-nogap-2026-12-25.py does it (h.py unchanged; live margin schedule; engine Broker)")
import h as _h                                                # noqa: E402
from h import T, Rep, CFG, ACC6, margin_at, fills_of          # noqa: E402
from engine.broker import Broker                              # noqa: E402


def frames_from_panel():
    """Same transformation as h.load_frames, but from engine.panel so it keeps working after data/snaps prunes a day. tick = 1..N over ok frames."""
    out = []
    for s in FR:
        out.append({"ts": s["ts"], "markets": [mk(m) for m in s["markets"] if m.get("series") in _h.SERIES], "perps": s.get("perps") or {}})
    out.sort(key=lambda f: f["ts"])
    for k, f in enumerate(out):
        f["tick"] = k + 1
    return out


frames = frames_from_panel()
N = len(frames)
try:
    ref = _h.load_frames()
    same = len(ref) == N and all(abs(a["ts"] - b["ts"]) < 1e-6 and len(a["markets"]) == len(b["markets"]) for a, b in zip(ref, frames))
    print(f"  replay frames {N} from engine.panel; h.load_frames() (data/snaps) gives {len(ref)}; identical ts and market counts: {same}")
except Exception as e_:
    print(f"  replay frames {N} from engine.panel (h.load_frames not comparable: {type(e_).__name__})")
f6 = fills_of("P4-06")
I0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
LEARN_TICK = 246                                              # as in the nogap harness (venue-stamped results become visible from tick 246)
SV = json.load(open(ROOT_ / "data/meta/settle_values.json"))
SETTLED_FILE = {k: list(v) for k, v in _h.SETTLED.items()}


def venue_stamped(mid, ts):
    sv = SV.get(mid.rsplit("-", 1)[0])
    return bool(sv) and abs(float(sv["ts"]) - ts) < 1e-6


def set_settled(learn_ts):
    _h.SETTLED.clear()
    for mid, (p, ts) in SETTLED_FILE.items():
        _h.SETTLED[mid] = [p, ts if not venue_stamped(mid, ts) else max(ts, learn_ts)]


set_settled(next((f["ts"] for f in frames if f["tick"] >= LEARN_TICK), float("inf")))


class Var(G.GasLadderDrift):
    """judge() copied verbatim from p4-p406-harness-nogap-2026-12-25.py (itself the bot's judge), VARIANT A only (exit as coded); harness bookkeeping kept."""

    def judge(self, ctx, mem, evs, anchor, curve, margin):
        p, out = self.p, {}
        anc = mem.setdefault("_anc", {"cur": None, "prev": None})
        if anc["cur"] is None or anc["cur"][1] != anchor["day"]:
            anc["prev"] = anc["cur"]
        anc["cur"] = [anchor["x"], anchor["day"]]
        mem["_tr"] = {}
        held = {}
        for tok, q in ctx.positions.items():
            if q.q > 0:
                held.setdefault(q.subj, []).append(tok)
        for ev, e in sorted(evs.items(), key=lambda kv: kv[1]["close"]):
            if e["day"] <= anchor["day"] or e["day"] - anchor["day"] > p.max_days:
                continue
            cx = G.crossing(e["rows"])
            if cx is None:
                out[ev] = "no_cross"
                continue
            res = G.carry_forward(anchor["x"], anchor["day"], e["day"], curve, p, margin)
            if res is None:
                out[ev] = "no_bars"
                continue
            mu, sens = res
            shift = mu - cx["x"]
            fee = ctx.fee(e["rows"][cx["b"]][2].id, 0.5, 100) / 100.0
            base = (fee + cx["hs"]) / cx["dens"] + p.interp
            need = max(p.min_shift, base + p.margin_z * p.margin_sd * sens)
            cand = self.candidates(ctx, e, shift)
            mem["last"][ev[-10:]] = [round(mu, 4), round(cx["x"], 4), round(shift, 4), round(need, 4), len(cand),
                                     e["day"] - anchor["day"]]
            xs, xn = shift, need
            mem["_tr"][ev[-10:]] = dict(mu=mu, cx=cx["x"], shift=shift, need=need, anchor=anchor["x"], aday=anchor["day"], eday=e["day"], ev=ev)
            mine = held.get(ctx.subject(e["rows"][0][2]), [])
            if mine and (xs <= -xn) == any(t.endswith(":Y") for t in mine) and abs(xs) >= xn:
                for t in mine:
                    ctx.close(t, tag="thesis flipped")
            if e["close"] - ctx.now < p.min_close_h * 3600.0:
                out[ev] = "close_soon"
            elif abs(shift) < need:
                out[ev] = "shift_small"
            elif abs(shift) > p.max_gap:
                out[ev] = "gap_too_big"
            elif mine:
                out[ev] = "held"
            elif ctx.limits.blocked:
                out[ev] = "blocked"
            else:
                out[ev] = self.place(ctx, cand, shift > 0)
        return out


def fresh_acct():
    return {"bot": "P4-06", "pod": "P4", "cash": 1250.0, "pos": {}, "orders": [], "n_fills": 0, "n_closed": 0, "n_wins": 0,
            "real": 0.0, "fees": 0.0, "rej": 0, "perp": {}}


def simulate(cls, margin_of, start=None):
    acct, rp = fresh_acct(), Rep(cls, "P4-06", [], 1250.0)
    fills, trace = [], []
    for i in range(I0 if start is None else start, N):
        fr = frames[i]
        positions = {t: (p["q"], p["avg"]) for t, p in acct["pos"].items()}
        rp.mem.pop("_tr", None)
        _b, ctx = rp.step(frames, i, params={"margin": margin_of(fr["ts"])}, positions=positions, cash=acct["cash"])
        br = Broker(CFG, fr["ts"], fr["tick"], {m.id: m for m in fr["markets"]}, {}, None, perps={})
        for o in ctx.orders:
            br.execute(acct, o)
        fills.extend(br.fills)
        trace.append(dict(i=i, tick=fr["tick"], ts=fr["ts"], gate=rp.mem["cnt"]["gate"], anchor=rp.mem["cnt"]["anchor"],
                          tr=copy.deepcopy(rp.mem.get("_tr") or {}), orders=[(o["side"], o["inst"], o["qty"], o.get("tag")) for o in ctx.orders],
                          held=sorted(positions)))
    return dict(acct=acct, fills=fills, trace=trace)


sA = simulate(Var, margin_at)
lv = [(f["inst"], f["side"], f["qty"], f["px"], f["fee"], T(f["ts"])) for f in f6]
sm = [(f["inst"], f["side"], f["qty"], f["px"], f["fee"], T(f["ts"])) for f in sA["fills"]]
print(f"  replay check vs the live ledger: live fills {len(lv)}, simulated fills {len(sm)}: " + ("EXACT (inst, side, qty, px, fee, minute)" if lv == sm else "MISMATCH") + f"; simulated cash {sA['acct']['cash']:.2f} vs live {ACC6['cash']:.2f}")
if lv != sm:
    for a, b in zip(lv, sm):
        print("     live", a, "| sim", b, "match" if a == b else "DIFF")
for f in f6:
    print(f"   live fill {T(f['ts'])}Z {f['side']:4s} {f['inst'][-18:]} x{f['qty']:.0f} @{f['px']}")
TR = {t["i"]: t for t in sA["trace"]}
sW = simulate(Var, margin_at, start=0)              # WHAT-IF ONLY: the same bot born at the first frame, used solely to read shift/need on the rolls that precede its real birth
TRW = {t["i"]: t for t in sW["trace"]}

# anchor catalogue as in harness section 2 (nearest open daily with a crossing, by the BOT's crossing function; no bot memory involved)
rolls, last, anch = [], None, {}
for i, fr in enumerate(frames):
    evs = probe.open_events(types.SimpleNamespace(markets=fr["markets"]), {})
    dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > fr["ts"])
    cx = G.crossing(evs[dly[0][1]]["rows"]) if dly else None
    a = None if cx is None else (evs[dly[0][1]]["day"], cx["x"], dly[0][1])
    anch[i] = a
    if a is not None and (last is None or a[0] != last[0]):
        rolls.append(dict(i=i, tick=fr["tick"], ts=fr["ts"], ev=dly[0][1], x=a[1], day=a[0], prev=last))
    if a is not None:
        last = a
mism = [i for i in range(I0, N) if TR[i]["anchor"] is not None and (anch[i] is None or abs(round(anch[i][1], 4) - TR[i]["anchor"]) > 1e-9)]
noanch_bot = sum(1 for i in range(I0, N) if anch[i] is not None and TR[i]["anchor"] is None)
unrolled = [r for r in rolls if r["i"] >= I0 and r["prev"] is not None]
print(f"  anchor check: frames where the replay's anchor differs from this script's (bot crossing on the nearest open daily): {len(mism)}; frames with an anchor here but none in the replay (no fresh RBOB bar): {noanch_bot}")
print(f"  {len(rolls)} first-sight anchors in {N} frames; rolls with a previous anchor and inside the bot's life (born tick {frames[I0]['tick']} {T(frames[I0]['ts'])}Z; roll = first anchored frame of a daily event that differs from the previous anchor's): n = {len(unrolled)}")


def held_summary(held):
    return ",".join(sorted(f"{'Y' if t.endswith(':Y') else 'N'}{t.split('-')[-1][:-2]}@{t.split('-')[-2][-5:]}" for t in held)) or "flat"


wk_held, d_held = set(), set()
for t in sA["trace"]:
    for tok in t["held"]:
        mt = ID.match(tok[:-2])
        if mt:
            (wk_held if mt.group(1) == "W" else d_held).add(tok[:-2].rsplit("-", 1)[0])
print(f"  events held by the bot's book over its life: weekly {sorted(wk_held) or 'none'}, daily {sorted(d_held) or 'none'}; the exit test below is read on the nearest-closing open weekly of each frame")
print("  exit test per anchored frame: shift = centre - W crossing (bot's G.crossing), need as coded; a YES leg exits when shift <= -need, a NO leg when shift >= need. dist = shift + need in c (YES leg fires at <= 0); distN = need - shift (NO leg fires at <= 0).")


def exit_row(i, TRx=None):
    t, w = (TRx or TR)[i], RD[i]["W"]
    x = t["tr"].get(w["event"][-10:]) if (w and t["tr"]) else None
    if x is None:
        return None
    return dict(i=i, ts=t["ts"], shift=x["shift"], need=x["need"], dist=x["shift"] + x["need"], distN=x["need"] - x["shift"], fireY=x["shift"] <= -x["need"], fireN=x["shift"] >= x["need"],
                held=t["held"], sold=[o for o in t["orders"] if o[0] == "sell"], thin=RD[i]["thin"], thin_d=RD[i]["thin_d"], thin_w=RD[i]["thin_w"])


ER = {i: exit_row(i) for i in range(I0, N)}
ERW = {i: exit_row(i, TRW) for i in range(0, I0)}
print(f"\n  ROLL FRAMES (n = {len(unrolled)}). jump = new anchor - last anchor of the previous daily ladder. 'sold' = sell orders the bot sent on that frame.")
print(f"{'#':>2s} {'roll frame (Z)':12s} {'D':5s} {'anchor':>7s} {'prev anchor':>15s} {'jump':>7s} | {'shift':>7s} {'need':>6s} {'distY':>7s} {'distN':>7s} {'YESfire':>7s} {'NOfire':>6s} {'book':>12s} {'sold':>4s} | THIN_D THIN_W THIN THIN_b | D pair: linear / bot's")
for k, r in enumerate(unrolled):
    i, e, pv = r["i"], ER.get(r["i"]), r["prev"]
    d = RD[i]["D"]["d"] if RD[i]["D"] else None
    tb = bot_pair_thin(FR[i], r["ev"])
    pl = f"{d['lo']['k']:.3f}/{d['hi']['k']:.3f} min {d['pair_min']:.0f}" if d else "NOX"
    pb = f"{tb[2][0]:.3f}/{tb[2][1]:.3f} min {tb[1]:.0f}" if tb[2] else "none"
    head = f"{k+1:2d} {Z(r['ts']):12s} D-{int(r['ev'][-2:]):02d} {r['x']:7.4f} {('D-%02d %.4f' % (int(pv[2][-2:]), pv[1])):>15s} {100*(r['x']-pv[1]):+6.2f}c |"
    if e is None:
        print(f"{head} no exit test on the roll frame (no W crossing, or no fresh bar) | THIN_D {YN[RD[i]['thin_d']]} THIN_b {YN[tb[0]]} | {pl} / {pb}")
        continue
    print(f"{head} {100*e['shift']:+7.2f} {100*e['need']:6.2f} {100*e['dist']:+7.2f} {100*e['distN']:+7.2f} {str(e['fireY']):>7s} {str(e['fireN']):>6s} {held_summary(e['held']):>12s} {len(e['sold']):4d} | "
          f"{YN[e['thin_d']]:>6s} {YN[e['thin_w']]:>6s} {YN[e['thin']]:>4s} {YN[tb[0]]:>6s} | {pl} / {pb}")

pre = [r for r in rolls if r["i"] < I0 and r["prev"] is not None]
print(f"\n  ROLLS BEFORE THE BOT WAS BORN (n = {len(pre)}): the bot held nothing and did not exist; shift/need below are a WHAT-IF (the same bot code started at the first frame, flat), shown only so the trigger can be read on these days. A real exit is impossible on them.")
for r in pre:
    i, e, pv = r["i"], ERW.get(r["i"]), r["prev"]
    tb = bot_pair_thin(FR[i], r["ev"])
    d = RD[i]["D"]["d"] if RD[i]["D"] else None
    pl = f"{d['lo']['k']:.3f}/{d['hi']['k']:.3f} min {d['pair_min']:.0f}" if d else "NOX"
    head = f"   {Z(r['ts']):12s} D-{int(r['ev'][-2:]):02d} {r['x']:7.4f} prev D-{int(pv[2][-2:]):02d} {pv[1]:.4f} jump {100*(r['x']-pv[1]):+6.2f}c |"
    print(head + (f" what-if shift {100*e['shift']:+.2f}c need {100*e['need']:.2f}c dist {100*e['dist']:+.2f}c YESfire {e['fireY']} NOfire {e['fireN']}" if e else " what-if: no exit test on this frame (no fresh bar / no W crossing)") + f" | THIN_D {YN[RD[i]['thin_d']]} THIN_W {YN[RD[i]['thin_w']]} THIN_b {YN[tb[0]]} | D pair {pl}")

print("\n  WHOLE ANCHOR LIFE of each roll (roll frame .. next roll; anchored frames with an exit test). 'YES-leg true' = frames where a held YES leg would be sold; (THIN = of those, frames flagged THIN / THIN_D).")
print(f"{'#':>2s} {'D':5s} {'frames':>6s} | YES-leg true (THIN/THIN_D)  first at  first THIN? | NO-leg true (THIN) | smallest distY (c) @ frame | smallest distN (c) @ frame | sells the replayed bot sent in the life")
for k, r in enumerate(unrolled):
    end = unrolled[k + 1]["i"] if k + 1 < len(unrolled) else N
    rows = [ER[i] for i in range(r["i"], end) if ER.get(i)]
    fy = [x for x in rows if x["fireY"]]; fnn = [x for x in rows if x["fireN"]]
    md = min(rows, key=lambda x: x["dist"], default=None)
    mn = min(rows, key=lambda x: x["distN"], default=None)
    sells = [(x["ts"], x["sold"]) for x in rows if x["sold"]]
    print(f"{k+1:2d} D-{int(r['ev'][-2:]):02d} {len(rows):6d} | {len(fy):2d} ({sum(1 for x in fy if x['thin'])}/{sum(1 for x in fy if x['thin_d'])})"
          f"{'':14s} {Z(fy[0]['ts'])[6:] if fy else '--':>6s} {('THIN' if fy[0]['thin'] else 'ok') if fy else '--':>8s} | {len(fnn):2d} ({sum(1 for x in fnn if x['thin'])})"
          f"           | {(100*md['dist']) if md else float('nan'):+7.2f} @{Z(md['ts'])[6:] if md else '--'}       | {(100*mn['distN']) if mn else float('nan'):+7.2f} @{Z(mn['ts'])[6:] if mn else '--'}       | " + ("; ".join(f"{Z(t)[6:]} {len(s)} sell" for t, s in sells) or "none"))

print("\n  The bot's actual exits ('thesis flipped' sells in the replay = the live sells above): frame and THIN state of the frame")
for t in sA["trace"]:
    sells = [o for o in t["orders"] if o[0] == "sell"]
    if sells:
        e = ER.get(t["i"])
        lf = [k for k, r in enumerate(unrolled) if r["i"] <= t["i"] and (k + 1 == len(unrolled) or unrolled[k + 1]["i"] > t["i"])]
        print(f"   {Z(t['ts'], '%m-%d %H:%M:%SZ')} tick {t['tick']} {[(o[1][-12:], o[2], o[3]) for o in sells]} anchor {t['anchor']} "
              + (f"shift {100*e['shift']:+.2f}c need {100*e['need']:.2f}c THIN_D={YN[e['thin_d']]} THIN_W={YN[e['thin_w']]} THIN={YN[e['thin']]}" if e else "no exit-test row")
              + f" | in the anchor life of roll #{lf[0] + 1 if lf else 'none (before the first roll that has a previous anchor)'}"
              + (", on the roll frame" if lf and unrolled[lf[0]]["i"] == t["i"] else ", not on a roll frame"))

# ---------------------------------------------------------------------------------------------- 4. desk-book line
print("\n== 4. DESK-BOOK LINE: summary_line() -- `python3 -I research/notes/p4-straddle-depth-2026-12-25.py --line` prints only the newest one")
print(summary_line(FR[-1]))
for pre, hh, mm in (("12-25", 13, 8), ("12-25", 14, 9)):
    r = near_frame(pre, hh, mm)
    if r:
        print(summary_line(FR[RD.index(r)]))
