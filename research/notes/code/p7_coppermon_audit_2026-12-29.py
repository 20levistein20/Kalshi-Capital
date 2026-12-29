#!/usr/bin/env python3 -I
"""Independent audit of KXCOPPERMON-26DEC3117 (read-only). Run: python3 -I audit_coppermon.py
Reads: engine.panel.frames / panel.perp_candles over data/, and data/meta/perp_bars.json (the engine's 30-min bars).
Writes nothing but stdout (tee'd to the scratchpad by the caller). No network, no account tools."""
import datetime
import json
import math
import sys
from fractions import Fraction
from decimal import Decimal

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine import panel                       # noqa: E402
from engine.perptape import bar_flags          # noqa: E402  (the engine's own open/stale rule for a bar)

DATA = ROOT + "/data"
EV = "K:KXCOPPERMON-26DEC3117"
TICK = "KXCOPPERPERP"
PID = "P:" + TICK
CLOSE = 1798754400.0                           # 2026-12-31 22:00:00Z
T0 = datetime.datetime(2026, 12, 27, 23, 0, tzinfo=datetime.timezone.utc).timestamp()
MULTS = (0.75, 1.0, 1.25)
NB, NH = 192, 96                               # usable 30-min bars ; hourly closes
ANN_BAR, ANN_H = 48 * 365, 24 * 365


def U(t, s=True):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S" if s else "%m-%d %H:%M")


# ------------------------------------------------------------------ volatility
BARS = json.load(open(DATA + "/meta/perp_bars.json"))[TICK]          # [slot_start, mid, ref, spread, open]
BAR_FL = bar_flags(BARS)
CANDLES = panel.perp_candles(DATA)[TICK]                              # [ts_end, o, h, l, c, vol]


def _sd(xs, ddof):
    n = len(xs)
    if n - ddof <= 0:
        return None
    if ddof:
        m = sum(xs) / n
        return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - ddof))
    return math.sqrt(sum(x * x for x in xs) / n)


def bar_vol(cut, nb=NB, ddof=1):
    """Annualised vol of ref from the last `nb` usable bars COMPLETE at `cut` (slot_start + 1800 <= cut).
    usable = open flag 1, not stale (engine.perptape.bar_flags), ref present. A return is taken only between two
    consecutive usable bars exactly one slot apart, so any closure / stale / maintenance gap (incl. the reopen gap) is excluded."""
    idx = [i for i, r in enumerate(BARS) if r[0] + 1800 <= cut]
    use = [i for i in idx if BAR_FL[i][0] and not BAR_FL[i][1] and BARS[i][2]]
    win = use[-nb:]
    rets, skipped = [], []
    for a, b in zip(win, win[1:]):
        if BARS[b][0] - BARS[a][0] == 1800:
            rets.append(math.log(BARS[b][2] / BARS[a][2]))
        else:
            skipped.append((BARS[a][0], BARS[b][0]))
    sd = _sd(rets, ddof)
    return dict(sigma=None if sd is None else sd * math.sqrt(ANN_BAR), n_bars=len(win), n_ret=len(rets), skipped=skipped,
                first=BARS[win[0]][0] if win else None, last=BARS[win[-1]][0] if win else None,
                zero=sum(1 for x in rets if x == 0.0))


def hour_vol(cut, nh=NH, ddof=1):
    """Annualised vol of the last `nh` hourly closes of candles whose period END <= cut; returns only between consecutive hours."""
    cs = [r for r in CANDLES if r[0] <= cut][-nh:]
    rets, skipped = [], []
    for a, b in zip(cs, cs[1:]):
        if b[0] - a[0] == 3600 and a[4] and b[4]:
            rets.append(math.log(b[4] / a[4]))
        else:
            skipped.append((a[0], b[0]))
    sd = _sd(rets, ddof)
    return dict(sigma=None if sd is None else sd * math.sqrt(ANN_H), n_closes=len(cs), n_ret=len(rets), skipped=skipped,
                first=cs[0][0] if cs else None, last=cs[-1][0] if cs else None)


# ------------------------------------------------------------------ pricing
def p_ge(thr, ref, s, centre="median"):
    """P(S >= thr), ln S ~ N(mu, s^2). centre='median': mu = ln ref (driftless in log, median at ref);
    centre='mean': mu = ln ref - s^2/2 (E[S] = ref)."""
    mu = math.log(ref) - (s * s / 2 if centre == "mean" else 0.0)
    z = (math.log(thr) - mu) / s
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def fee_pc(price, size):
    """(fee per contract in dollars, q): q = min(100, displayed size); fee = ceil(0.07*q*p*(1-p) to the cent)/q, exact arithmetic."""
    q = Fraction(Decimal(str(min(100.0, size))))
    p = Fraction(Decimal(str(price)))
    raw_cents = Fraction(7, 100) * q * p * (1 - p) * 100
    cents = math.ceil(raw_cents)
    return float(Fraction(cents, 100) / q), float(q)


def strike(m):
    return float(m["id"].rsplit("-T", 1)[1])


def rung_rows(markets, ref, ts, sigma, centre="median"):
    """One row per quoted rung of the event: quotes, model fairs for 3 sd cases, and both sides' edges (cents)."""
    T_h = (CLOSE - ts) / 3600.0
    T_y = T_h / ANN_H
    s0 = sigma * math.sqrt(T_y)
    out = []
    for m in sorted((m for m in markets if m["id"].startswith(EV + "-")), key=strike):
        if m.get("status") not in (None, "active"):
            continue
        K = strike(m)
        yb, ya, ybs, yas = m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas")
        if yb is None or ya is None:
            out.append(dict(K=K, skip="one-sided/no quote"))
            continue
        thr = K + 0.005
        P = [p_ge(thr, ref, s0 * k, centre) for k in MULTS]
        hs = (ya - yb) / 2.0
        mid = (ya + yb) / 2.0
        r = dict(K=K, yb=yb, ya=ya, ybs=ybs, yas=yas, mid=mid, hs=hs, P=P, s0=s0, T_h=T_h, pbase=P[1], thr=thr)
        for side, price, size, fair in (("YES", ya, yas, min(P)), ("NO", 1.0 - yb, ybs, 1.0 - max(P))):
            if not size or size <= 0:
                r[side] = None
                continue
            f, q = fee_pc(round(price, 4), size)
            r[side] = dict(price=price, size=size, q=q, fee=f, fair=fair,
                           edgeA=(fair - price - f - hs) * 100, edgeB=(fair - price - f) * 100)
        out.append(r)
    return out


# ------------------------------------------------------------------ part 1-3: last frame
frames_ev = []        # (frame, prev_perp_record) for frames containing the event
prev_p = None
for fr in panel.frames(DATA, start=T0 - 8 * 3600):
    p = (fr.get("perps") or {}).get(PID)
    if any(m["id"].startswith(EV + "-") for m in fr["markets"]):
        frames_ev.append((fr, prev_p))
    prev_p = p if p is not None else prev_p

# also confirm no fine frame contains the event (fine frames are only within 3 h of close)
n_fine_ev = sum(1 for fr, src in panel.frames(DATA, start=T0, fine=True, with_source=True)
                if src == "fine" and any(m["id"].startswith(EV + "-") for m in fr["markets"]))

LAST, LAST_PREV = frames_ev[-1]
ts = LAST["ts"]
P_ = LAST["perps"][PID]
ref, ref_ts = P_["ref"], P_["ref_ts"]
print("=" * 100)
print("1. LAST RECORDED FRAME CONTAINING", EV)
print(f"frame ts {U(ts)}Z ({ts})   ok={LAST['ok']}   perp open={P_['open']}  ref={ref}  ref_ts={U(ref_ts)}Z ({ref_ts})  "
      f"ref_ts-ts={ref_ts - ts:+.1f}s  bid/ask={P_['bid']}/{P_['ask']} mark={P_['mark']} last={P_['last']}  next_close={U(P_['next_close'])}Z")
print(f"fine frames containing the event (should be 0 until 3 h before close): {n_fine_ev}")
print("rung  best_bid best_ask  bid_sz   ask_sz    mid   spread")
mk = sorted((m for m in LAST["markets"] if m["id"].startswith(EV + "-")), key=strike)
for m in mk:
    print(f"{strike(m):4.2f}  {m['yb']:7.2f} {m['ya']:8.2f}  {m['ybs']:7.1f} {m['yas']:8.1f}  {(m['yb'] + m['ya']) / 2:6.3f}  {m['ya'] - m['yb']:.2f}")
print(f"({len(mk)} rungs listed; strikes {[strike(m) for m in mk]}; 5.57 is not listed)")

print("=" * 100)
print("2. REALISED VOL OF THE PERP REF")
vb = bar_vol(ts)                         # complete before the frame
vb_all = bar_vol(1e12)                   # every bar in the file (includes slot 10:30, whose value is a tick AFTER the frame)
vb_rms = bar_vol(ts, ddof=0)
vh = hour_vol(ts)
vh_rms = hour_vol(ts, ddof=0)
print(f"30-min bars complete at the frame (slot_end <= {U(ts, False)}): bars {vb['n_bars']} ({U(vb['first'], False)} .. {U(vb['last'], False)} slot starts), "
      f"returns {vb['n_ret']}, zero-returns {vb['zero']}, excluded gaps {[(U(a, False), U(b, False)) for a, b in vb['skipped']]}")
print(f"   sigma_ann (sample sd, ddof=1) = {vb['sigma']:.5f}  ({vb['sigma'] * 100:.2f}%)    zero-mean RMS = {vb_rms['sigma']:.5f}")
print(f"30-min bars incl. the file's last slot (10:30, a later tick, NOT known at the frame): sigma_ann = {vb_all['sigma']:.5f} (n_ret {vb_all['n_ret']})")
print(f"hourly candles (last {NH} closes with period end <= frame): closes {vh['n_closes']} ({U(vh['first'], False)} .. {U(vh['last'], False)} period ends), returns {vh['n_ret']}, "
      f"excluded gaps {[(U(a, False), U(b, False)) for a, b in vh['skipped']]}")
print(f"   sigma_ann (ddof=1) = {vh['sigma']:.5f}  ({vh['sigma'] * 100:.2f}%)    zero-mean RMS = {vh_rms['sigma']:.5f}")

print("=" * 100)
print("3. LOGNORMAL FAIR VS LADDER (last frame). ln S ~ N(ln ref, s^2), P(S >= K+0.005); s = sigma*sqrt(T_h/(24*365))")
T_h = (CLOSE - ts) / 3600.0
print(f"T_open = ({U(CLOSE)}Z - {U(ts)}Z) = {CLOSE - ts:.1f} s = {T_h:.4f} h = {T_h / ANN_H:.7f} y ; sqrt(T_y) = {math.sqrt(T_h / ANN_H):.6f}")


def show(rows, label):
    print(f"-- {label}: sigma_ann={rows[0]['s0'] / math.sqrt(T_h / ANN_H):.5f}  s(base)={rows[0]['s0']:.6f}")
    print(" K     thr    mid   P(x.75) P(x1.0) P(x1.25) | fair-mid(c) | YES: ask size q fee(c) fairWorst edgeA edgeB | NO: price size q fee(c) fairWorst edgeA edgeB")
    for r in rows:
        if "skip" in r:
            print(r)
            continue
        y, n = r["YES"], r["NO"]
        print(f"{r['K']:4.2f} {r['thr']:.3f} {r['mid']:.3f}  {r['P'][0]:.4f}  {r['P'][1]:.4f}  {r['P'][2]:.4f} | {(r['pbase'] - r['mid']) * 100:+7.2f} | "
              f"{y['price']:.2f} {y['size']:7.1f} {y['q']:5.1f} {y['fee'] * 100:5.3f} {y['fair']:.4f} {y['edgeA']:+7.2f} {y['edgeB']:+7.2f} | "
              f"{n['price']:.2f} {n['size']:7.1f} {n['q']:5.1f} {n['fee'] * 100:5.3f} {n['fair']:.4f} {n['edgeA']:+7.2f} {n['edgeB']:+7.2f}")
    sides = [(r["K"], sd, r[sd]) for r in rows if "skip" not in r for sd in ("YES", "NO") if r.get(sd)]
    for key in ("edgeA", "edgeB"):
        pos = [x for x in sides if x[2][key] > 0]
        mx = max(sides, key=lambda x: x[2][key])
        print(f"   {key}: rung-sides {len(sides)}, edge>0: {len(pos)}, max {mx[2][key]:+.3f}c at K={mx[0]} {mx[1]}")


rows_main = rung_rows(LAST["markets"], ref, ts, vb["sigma"])
show(rows_main, "PRIMARY: bar vol (ddof=1, bars complete at frame)")
rows_h = rung_rows(LAST["markets"], ref, ts, vh["sigma"])
show(rows_h, "hourly-candle vol (ddof=1)")
show(rung_rows(LAST["markets"], ref, ts, vb_all["sigma"]), "bar vol incl. the later 10:30 slot")
show(rung_rows(LAST["markets"], ref, ts, vb_rms["sigma"]), "bar vol, zero-mean RMS")
show(rung_rows(LAST["markets"], ref, ts, vb["sigma"], centre="mean"), "bar vol, E[S]=ref centre (mu = ln ref - s^2/2)")
if LAST_PREV is not None:
    show(rung_rows(LAST["markets"], LAST_PREV["ref"], ts, vb["sigma"]), f"bar vol, PREVIOUS frame's ref {LAST_PREV['ref']} (ref_ts {U(LAST_PREV['ref_ts'])})")

# ---- hand arithmetic for one rung
K = 5.51
r = next(x for x in rows_main if x["K"] == K)
s = r["s0"]
thr = K + 0.005
print("-" * 100)
print(f"HAND ARITHMETIC, rung K={K}")
print(f" sigma_ann={vb['sigma']:.6f}; T={T_h:.4f} h; T_y={T_h / ANN_H:.8f}; sqrt(T_y)={math.sqrt(T_h / ANN_H):.8f}; s={s:.8f}")
for k, P in zip(MULTS, r["P"]):
    sk = s * k
    z = math.log(thr / ref) / sk
    print(f" x{k}: sd={sk:.8f}; ln({thr:.3f}/{ref}) = {math.log(thr / ref):.8f}; z = {z:.5f}; P = 1-Phi(z) = {P:.6f}")
y, n = r["YES"], r["NO"]
print(f" quote: bid {r['yb']} (size {r['ybs']}) ask {r['ya']} (size {r['yas']}); mid {r['mid']:.3f}; half spread {r['hs'] * 100:.1f}c")
print(f" YES: fairWorst=min(P)={min(r['P']):.6f}; q=min(100,{r['yas']})={y['q']}; raw fee = 0.07*{y['q']:.0f}*{y['price']}*{1 - y['price']:.2f} = ${0.07 * y['q'] * y['price'] * (1 - y['price']):.4f} -> ceil to cent ${math.ceil(0.07 * y['q'] * y['price'] * (1 - y['price']) * 100 - 1e-9) / 100:.2f} -> /{y['q']:.0f} = {y['fee'] * 100:.4f}c")
print(f"      edgeA = {min(r['P']) * 100:.3f} - {y['price'] * 100:.1f} - {y['fee'] * 100:.3f} - {r['hs'] * 100:.1f} = {y['edgeA']:+.3f}c ; edgeB (no second half-spread) = {y['edgeB']:+.3f}c")
print(f" NO : price 1-bid = {n['price']:.2f}; fairWorst = 1-max(P) = {1 - max(r['P']):.6f}; q=min(100,{r['ybs']})={n['q']}; fee = {n['fee'] * 100:.4f}c")
print(f"      edgeA = {(1 - max(r['P'])) * 100:.3f} - {n['price'] * 100:.1f} - {n['fee'] * 100:.3f} - {r['hs'] * 100:.1f} = {n['edgeA']:+.3f}c ; edgeB = {n['edgeB']:+.3f}c")

# ------------------------------------------------------------------ part 4: all frames since the reopen
print("=" * 100)
print("4. ALL EVENT FRAMES SINCE 2026-12-27 23:00Z (perp reopen)")


def run_all(label, ref_mode="same", vol="bar", centre="median", ddof=1, verbose=False):
    obs = []                 # (frame ts, K, side, edgeA, edgeB)
    fairmid = []             # (fair_base - mid) in cents
    nfr = 0
    skipped = {"no_ref": 0, "no_vol": 0, "side_no_size": 0}
    for fr, prev in frames_ev:
        t = fr["ts"]
        if t < T0:
            continue
        p = (fr.get("perps") or {}).get(PID)
        if ref_mode == "lag":
            p = prev
        if p is None or not p.get("ref") or not p.get("open"):
            skipped["no_ref"] += 1
            continue
        sg = (bar_vol(t, ddof=ddof) if vol == "bar" else hour_vol(t, ddof=ddof))["sigma"]
        if not sg:
            skipped["no_vol"] += 1
            continue
        rows = rung_rows(fr["markets"], p["ref"], t, sg, centre)
        nfr += 1
        for r in rows:
            if "skip" in r:
                continue
            fairmid.append((r["pbase"] - r["mid"]) * 100)
            for sd in ("YES", "NO"):
                if r.get(sd):
                    obs.append((t, r["K"], sd, r[sd]["edgeA"], r[sd]["edgeB"]))
                else:
                    skipped["side_no_size"] += 1
    return nfr, obs, fairmid, skipped


def pct(xs, q):
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summ(label, **kw):
    nfr, obs, fm, sk = run_all(label, **kw)
    line = f"{label:58s} frames {nfr:3d} rung-frames {len(fm):4d} sides {len(obs):4d} | "
    for j, nm in ((3, "A"), (4, "B")):
        v = [o[j] for o in obs]
        line += f"{nm}: >0 {sum(1 for x in v if x > 0):3d} >3c {sum(1 for x in v if x > 3):3d} max {max(v):+6.2f} | "
    line += f"fair-mid c: med {pct(fm, .5):+.2f} p10 {pct(fm, .1):+.2f} p90 {pct(fm, .9):+.2f}  skipped {sk}"
    print(line)
    return nfr, obs, fm


nfr, obs, fm = summ("PRIMARY (same-frame ref, bar vol ddof1, median centre)")
for j, nm in ((3, "A literal (price + fee + half spread)"), (4, "B (price at ask/1-bid + fee only)")):
    v = [(o[j], o) for o in obs]
    mx = max(v, key=lambda x: x[0])
    print(f"  {nm}: >0 {sum(1 for x, _ in v if x > 0)}  >3c {sum(1 for x, _ in v if x > 3)}  max {mx[0]:+.3f}c at {U(mx[1][0])}Z K={mx[1][1]} {mx[1][2]}")
    top = sorted(v, key=lambda x: -x[0])[:8]
    print("   top 8:", [(U(o[0], False), o[1], o[2], round(x, 2)) for x, o in top])
print(f"  distinct frames with any A>0: {len({o[0] for o in obs if o[3] > 0})}; any B>0: {len({o[0] for o in obs if o[4] > 0})}; "
      f"distinct (rung,side) with A>0: {len({(o[1], o[2]) for o in obs if o[3] > 0})}; B>0: {len({(o[1], o[2]) for o in obs if o[4] > 0})}")
n_look = sum(1 for fr, _ in frames_ev if fr["ts"] >= T0 and fr["perps"][PID]["ref_ts"] > fr["ts"])
print(f"  frames with perp ref_ts LATER than the frame ts (pre-2026-12-29 perps-last order, look-ahead vs the quotes): {n_look} of {nfr}")
print("  sensitivities (same columns):")
summ("  ref = PREVIOUS frame's ref (honest pairing)", ref_mode="lag")
summ("  hourly-candle vol", vol="hour")
summ("  zero-mean RMS bar vol", ddof=0)
summ("  E[S]=ref centre", centre="mean")
summ("  previous-frame ref + hourly vol", ref_mode="lag", vol="hour")
# per-frame detail of the reference frames
print("  per-frame: ts, #rungs, ref, sigma_bar")
for fr, _ in frames_ev:
    if fr["ts"] >= T0:
        v = bar_vol(fr["ts"])
        print(f"   {U(fr['ts'], False)} n={sum(1 for m in fr['markets'] if m['id'].startswith(EV + '-'))} ref={fr['perps'][PID]['ref']} ref_ts-ts={fr['perps'][PID]['ref_ts'] - fr['ts']:+5.1f}s sigma={v['sigma']:.4f} bars {v['n_bars']} last bar {U(v['last'], False)}")

# ------------------------------------------------------------------ extra diagnostics for the report
print("=" * 100)
print("EXTRA: subsets and diagnostics")
stale_ref = [(U(fr["ts"], False), round(fr["perps"][PID]["ref_ts"] - fr["ts"], 1)) for fr, _ in frames_ev
             if fr["ts"] >= T0 and fr["perps"][PID]["ref_ts"] - fr["ts"] < -120]
print(f"frames whose ref is >120 s OLDER than the frame ts (stale index): {stale_ref}")
honest = [fr["ts"] for fr, _ in frames_ev if fr["ts"] >= T0 and -120 <= fr["perps"][PID]["ref_ts"] - fr["ts"] <= 0]
print(f"frames with ref_ts within [-120 s, 0] of ts (honest order, post perps-first fix): {len(honest)} ({[U(t, False) for t in honest]})")


def subset(label, tsset, **kw):
    nfr_, obs_, fm_, sk_ = run_all(label, **kw)
    o2 = [o for o in obs_ if o[0] in tsset]
    for j, nm in ((3, "A"), (4, "B")):
        v = [o[j] for o in o2]
        print(f"  {label}: frames {len(tsset)} sides {len(o2)} {nm}: >0 {sum(1 for x in v if x > 0)} >3c {sum(1 for x in v if x > 3)} max {max(v):+.2f}")


subset("honest-order frames only, same-frame ref", set(honest))
nfr_, obs_lag, fm_lag, _ = run_all("lag", ref_mode="lag")
top = sorted(obs_lag, key=lambda o: -o[4])[:10]
print("  lagged-ref top 10 by edgeB (ts, K, side, A, B):", [(U(o[0], False), o[1], o[2], round(o[3], 2), round(o[4], 2)) for o in top])
# size of the ref move between consecutive frames (explains why a 30-min-old ref manufactures 'edges')
mv = []
prev = None
for fr, _ in frames_ev:
    if fr["ts"] < T0:
        continue
    r_ = fr["perps"][PID]["ref"]
    if prev:
        mv.append(abs(math.log(r_ / prev)))
    prev = r_
print(f"  |30-min frame-to-frame ref log move|: median {pct(mv, .5) * 100:.3f}%  p90 {pct(mv, .9) * 100:.3f}%  max {max(mv) * 100:.3f}%  (a 0.1% move = {0.001 * 5.49:.4f} USD/lb)")
# density: d P / d ref for a mid-ladder rung at the last frame
s_ = rows_main[0]["s0"]
print(f"  P-sensitivity at the money: dP/dlnref = pdf(0)/s = {0.3989423 / s_:.2f} per unit of ln ref -> a 0.1% ref move shifts P by about {0.3989423 / s_ * 0.001 * 100:.2f}c")
