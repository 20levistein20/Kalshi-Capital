"""P3: HH basis z-trade, centre x exit replay (trader requests 1 and 2 of pods/P3/desk/2026-12-23.md). Paper research, read-only.

PRE-REGISTERED (written before any result was looked at). Exactly these five rules, all reported:
  V0    centre = mean of the last 96 OPEN bars (current quote included), exit: z back inside z_out 0.4
  C1-Z  centre = same 96-bar mean, but bars within 3 h after a scheduled EIA gas storage release are left out
        (inside the data: 2026-12-23 17:00Z only); exit z_out 0.4
  C2-Z  centre = EWMA of open-bar basis, half-life 12 bars (6 h); exit z_out 0.4
  C1-E1 / C2-E1  as above with exit E1: exit when |b - centre| (bps) < exit taker fee 12 + half spread + the engine
        funding charge (paying side only) if the next funding instant falls within the next 30 min; else hold.
        z_stop 4, 36 h time stop, Friday flat are kept for every rule.
  Entry, all rules: |z| >= 2.2 and the m1 gate: |b - c| >= 24 bps fees + spread + (funding instants in 36 h x the current
        engine rate in the paying direction, never credited) + margin 20 bps.
  Sensitivity, labelled, not a rule choice: the same five at z_in 1.5.
Choices fixed beforehand where the request did not say: only the CENTRE changes between V0/C1/C2 (sd is the V0 96-bar sd
for all); |b - c| in E1 is taken literally (unsigned; the count of holds caused by an overshoot past the centre is printed);
a position open at the end of the data is closed at the last valid quote and marked 'end'; halves are split at the middle
valid decision tick, a trade belongs to the half of its entry; fewer than 10 independent episodes = UNREADABLE.
Decision clock: the ledger's own slow ticks (data/ticks.jsonl), quote = the tape row of that tick. History at a tick = the
last valid tape row of each EARLIER 30-min slot plus the current quote (what perp_bars holds live). Nothing after t is used
(data cleaning: the spread cap uses the whole-sample median spread; the open flag is that of the row's own 30-min slot).

Usage (repo root): python3 -I research/notes/p3-basismr-centre-exit-replay-2026-12-24.py > research/notes/p3-basismr-centre-exit-replay-2026-12-24.out.txt
Inputs are frozen on first run into <this name>.input.json.gz so a re-run is byte-identical after data/ moves on.
"""
import sys, os, json, gzip, io, math, datetime as dt
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(ROOT)
from engine.perps import funding_rate, funding_instants                  # the engine's own funding, unchanged
from engine.perptape import PerpHistory
from engine.sdk import mean, stdev
from engine.model import Obj
from strategies.p3_natgas.p3_hh_basis_mr import HHBasisMR

K = "KXHHGASFUTURE"
HERE = os.path.join(ROOT, "research", "notes")
SNAP = os.path.join(HERE, "p3-basismr-centre-exit-replay-2026-12-24.input.json.gz")
CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
PC = CFG["perps"]
FEE = PC["fees"]["taker_bps"] / 1e4
NOTIONAL, MARGIN, Z_OUT, Z_STOP, MAX_HOLD_H, N, MIN_BARS = 2500.0, 20.0, 0.4, 4.0, 36.0, 96, 24
RELEASES = [dt.datetime(2026, 12, 23, 17, 0, tzinfo=dt.timezone.utc).timestamp()]
UTC = dt.timezone.utc


def iso(t):
    return dt.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M")


def build_snapshot():
    t305 = json.load(gzip.open(os.path.join(HERE, "basismr_305_tape_merged.json.gz"), "rt"))[K]
    live = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))[K]
    rows = {r[0]: r for r in t305}
    rows.update({r[0]: r for r in live})
    ticks = [json.loads(x) for x in open(os.path.join(ROOT, "data/ticks.jsonl")) if x.strip()]
    fills = []
    d = os.path.join(ROOT, "data/fills")
    for f in sorted(os.listdir(d)):
        fills += [j for j in map(json.loads, open(os.path.join(d, f))) if j.get("bot") == "P3-02"]
    acct = json.load(open(os.path.join(ROOT, "data/accounts/P3-02.json")))
    tape = [rows[t] for t in sorted(rows)]
    end = tape[-1][0]
    snap = {"tape": tape, "bars": [b for b in json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))[K] if b[0] <= end],
            "slow": [x["ts"] for x in ticks if x.get("slow") and x["ts"] <= end], "fills": fills,
            "acct": {k: acct.get(k) for k in ("funding", "fees", "real", "perp_closed", "n_fills")}}
    with open(SNAP, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as g:
        g.write(json.dumps(snap).encode())


if not os.path.exists(SNAP):
    build_snapshot()
S = json.load(gzip.open(SNAP, "rt"))
TAPE, BARS, SLOW = S["tape"], S["bars"], S["slow"]

# ------------------------------------------------------------------ cleaning
openflag = {int(b[0]): b[4] for b in BARS}
slot_of = lambda t: int(t // 1800) * 1800
spread_bps = lambda r: (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4
base = [r for r in TAPE if openflag.get(slot_of(r[0])) == 1 and r[1] and r[2] and r[4]]
sps = sorted(spread_bps(r) for r in base)
MED = sps[len(sps) // 2]
CAP = max(4 * MED, 15.0)
valid, drop = [], {"closed_flag_or_no_quote": 0, "cme_break_22Z": 0, "weekend": 0, "spread": 0, "frozen_identical": 0}
prev = None
for r in TAPE:
    t = r[0]
    d = dt.datetime.fromtimestamp(t, UTC)
    wd, h = d.weekday(), d.hour
    why = None
    if openflag.get(slot_of(t)) != 1 or not (r[1] and r[2] and r[4]):
        why = "closed_flag_or_no_quote"
    elif wd == 5 or (wd == 4 and h >= 22) or (wd == 6 and h < 23):
        why = "weekend"
    elif h == 22:
        why = "cme_break_22Z"
    elif spread_bps(r) > CAP:
        why = "spread"
    elif prev is not None and r[1:] == prev[1:]:
        why = "frozen_identical"
    prev = r
    if why:
        drop[why] += 1
    else:
        valid.append(r)
VALID_TS = {r[0] for r in valid}
slotlast = {}
for r in valid:
    slotlast[slot_of(r[0])] = r
basis = lambda r: ((r[1] + r[2]) / 2 - r[4]) / r[4]


def tick_row(t):
    """The tape row of the slow tick stamped t (tick log int(now), tape round(now)): last row <= t+1, at most 5 min old."""
    lo, hi = 0, len(TAPE)
    while lo < hi:
        m = (lo + hi) // 2
        if TAPE[m][0] <= t + 1:
            lo = m + 1
        else:
            hi = m
    if not lo or t - TAPE[lo - 1][0] > 300:
        return None
    return TAPE[lo - 1]


DEC = []                                            # valid decision ticks
for t in SLOW:
    r = tick_row(t)
    if r is not None and r[0] in VALID_TS:
        DEC.append(r)
HALF_T = DEC[len(DEC) // 2][0]
SLOTS = sorted(slotlast)


def history(r):
    s = slot_of(r[0])
    return [slotlast[k] for k in SLOTS if k < s] + [r]


def centre_sd(r, kind):
    h = history(r)
    w = h[-N:]
    if len(w) < MIN_BARS:
        return None
    v = [basis(x) for x in w]
    sd = stdev(v)
    if kind == "V0":
        c = mean(v)
    elif kind == "C1":
        keep = [basis(x) for x in h if not any(R <= x[0] <= R + 3 * 3600 for R in RELEASES)][-N:]
        c = mean(keep)
    else:                                                    # C2: EWMA, half-life 12 open bars
        a = 0.5 ** (1 / 12.0)
        num = den = 0.0
        for x in h:
            num = num * a + basis(x)
            den = den * a + 1.0
        c = num / den
    return (c, sd) if sd > 0 else None


def quote(r):
    return {"bid": r[1], "ask": r[2], "ref": r[4], "fr": None, "fdead": None}


def late_fri(t):
    d = dt.datetime.fromtimestamp(t, UTC)
    wd, hr = d.weekday(), d.hour + d.minute / 60
    return (wd == 4 and hr >= 19.5) or wd >= 5, (wd == 4 and hr >= 16.0)


# ------------------------------------------------------------------ funding
def first_row_at(t):
    return next((r for r in TAPE if r[0] >= t), None)


def engine_funding(q, t0, t1):
    """Dollars paid (>0) by signed position q held over (t0, t1], engine instants and engine rate."""
    tot = 0.0
    for i in funding_instants(t0, t1, PC):
        r = first_row_at(i)
        if r is not None:
            tot += q * r[4] * funding_rate(quote(r), PC)          # tape has no settlement mark: ref used
    return tot


def real_funding(q, t0, t1):
    """BASISMR-303 rule: one payment a day at 19:30Z, equal-weighted touch premium over open rows since the previous one,
    hard deadband $0.0001 and cap $0.01 per contract. Dollars paid (>0)."""
    tot = 0.0
    d = math.floor(t0 / 86400) * 86400
    while d <= t1:
        ev = d + 19.5 * 3600
        if t0 < ev <= t1:
            w = [r for r in valid if ev - 86400 < r[0] <= ev]
            if w:
                prem = mean([(max(0.0, r[1] - r[4]) - max(0.0, r[4] - r[2])) / r[4] for r in w])
                px = w[-1][4]
                amt = prem * px
                amt = 0.0 if abs(amt) < 0.0001 else max(-0.01, min(0.01, amt))
                tot += q * amt
        d += 86400
    return tot


# ------------------------------------------------------------------ the five rules
def run(centre, exit_kind, z_in):
    trades, pos, overshoot_holds, gate = [], None, 0, {"z_signals": 0, "blocked_by_cost_gate": 0}

    def close(r, why):
        side, q = pos["side"], pos["q"]
        px = r[1] if side > 0 else r[2]
        mid = (r[1] + r[2]) / 2
        gross = side * (mid - pos["mid"]) * q
        price = side * (px - pos["px"]) * q
        fees = FEE * q * (pos["px"] + px)
        fe = engine_funding(side * q, pos["t"], r[0])
        fr = real_funding(side * q, pos["t"], r[0])
        trades.append(dict(t_in=pos["t"], t_out=r[0], side=side, why=why, z=pos["z"], dev=pos["dev"], gross=gross,
                           spread=gross - price, fees=fees, fund=fe, rfund=fr, net=price - fees - fe, rnet=price - fees - fr))

    for r in DEC:
        t = r[0]
        cs = centre_sd(r, centre)
        lf, cut = late_fri(t)
        if cs is None:
            continue
        c, sd = cs
        b = basis(r)
        z = (b - c) / sd
        half = spread_bps(r) / 2
        if pos:
            side = pos["side"]
            zs = z * side
            why = None
            if lf:
                why = "weekend"
            elif zs <= -Z_STOP:
                why = "stop"
            elif (t - pos["t"]) / 3600 > MAX_HOLD_H:
                why = "time"
            elif exit_kind == "Z":
                if zs >= -Z_OUT:
                    why = "converged"
            else:
                need = FEE * 1e4 + half
                if funding_instants(t, t + 1800, PC):
                    need += max(0.0, side * funding_rate(quote(r), PC)) * 1e4
                if abs(b - c) * 1e4 < need:
                    why = "edge<cost"
                elif zs > 0:
                    overshoot_holds += 1
            if why:
                close(r, why)
                pos = None
            continue
        if lf or cut or abs(z) < z_in:
            continue
        gate["z_signals"] += 1
        side = -1 if z > 0 else 1
        dev = abs(b - c) * 1e4
        fund = len(funding_instants(t, t + MAX_HOLD_H * 3600, PC)) * max(0.0, side * funding_rate(quote(r), PC)) * 1e4
        if dev < 2 * FEE * 1e4 + spread_bps(r) + fund + MARGIN:
            gate["blocked_by_cost_gate"] += 1
            continue
        px = r[2] if side > 0 else r[1]
        pos = dict(t=t, side=side, px=px, mid=(r[1] + r[2]) / 2, q=NOTIONAL / px, z=z, dev=dev)
    if pos:
        close(valid[-1], "end")
    return trades, overshoot_holds, gate


def clusters(tr):
    n, last = 0, None
    for x in tr:
        if last is None or x["t_in"] - last >= 6 * 3600:
            n += 1
        last = x["t_out"]
    return n


def line(name, tr):
    n = len(tr)
    if not n:
        return f"{name:14s} {0:3d} {0:3d} {0:3d}      -      -      -       -       -       -       -        -        -"
    s = lambda k: sum(x[k] for x in tr)
    bp = lambda v: v / n / NOTIONAL * 1e4
    return (f"{name:14s} {n:3d} {n:3d} {clusters(tr):3d} {bp(s('gross')):+7.1f} {bp(s('fees')):6.1f} {bp(s('spread')):6.1f} "
            f"{bp(s('fund')):+7.1f} {bp(s('rfund')):+7.1f} {bp(s('net')):+7.1f} {s('net'):+8.2f} {bp(s('rnet')):+8.1f} {s('rnet'):+8.2f}")


HDR = ("rule           trd eps cl6  gross   fees spread  fundE   fundR  net_E  net_E$   net_R   net_R$\n"
       "               (bps per trade of $2,500; funding >0 = paid; E engine, R real rule; eps = non-overlapping trades; cl6 = after merging trades < 6 h apart)")

# ------------------------------------------------------------------ report
print("== DATA")
print(f"tape rows {len(TAPE)}  {iso(TAPE[0][0])} -> {iso(TAPE[-1][0])} UTC (basismr_305 merge + data/meta/perp_tape.json)")
print(f"median spread on flagged-open rows {MED:.1f} bps, spread cap {CAP:.1f} bps")
print("rows dropped:", drop)
gaps = [b[0] - a[0] for a, b in zip(valid, valid[1:])]
open_h = sum(g for g in gaps if g <= 600) / 3600
print(f"valid rows {len(valid)}; open hours covered (gaps <= 10 min) {open_h:.1f} h; 30-min open bars {len(SLOTS)}")
print(f"slow ticks in ledger {len(SLOW)}, valid decision ticks {len(DEC)} ({iso(DEC[0][0])} -> {iso(DEC[-1][0])}); first tick with {MIN_BARS} open bars: "
      f"{iso(next(r[0] for r in DEC if centre_sd(r, 'V0')))}; half split at {iso(HALF_T)}")
days = {}
for r in valid:
    days.setdefault(iso(r[0])[:5], []).append(basis(r) * 1e4)
print("valid rows / mean basis bps by UTC day:", {d: (len(v), round(mean(v), 1)) for d, v in days.items()})

RULES = [("V0", "V0", "Z"), ("C1-zout", "C1", "Z"), ("C2-zout", "C2", "Z"), ("C1-E1", "C1", "E1"), ("C2-E1", "C2", "E1")]
for z_in, label in ((2.2, "PRE-REGISTERED, z_in 2.2"), (1.5, "SENSITIVITY ONLY, z_in 1.5")):
    res = {nm: run(c, e, z_in) for nm, c, e in RULES}
    print(f"\n== RESULTS ({label}): whole sample\n{HDR}")
    for nm, _, _ in RULES:
        print(line(nm, res[nm][0]))
    for hn, f in (("first half", lambda x: x["t_in"] < HALF_T), ("second half", lambda x: x["t_in"] >= HALF_T)):
        print(f"-- {hn}")
        for nm, _, _ in RULES:
            print(line(nm, [x for x in res[nm][0] if f(x)]))
    print("-- gate counts (flat ticks with |z| >= z_in; blocked by the m1 cost gate), E1 holds with basis past centre")
    for nm, _, _ in RULES:
        print(f"   {nm:8s} {res[nm][2]} overshoot_holds={res[nm][1]} -> {'UNREADABLE (<10 episodes)' if len(res[nm][0]) < 10 else 'readable'}")
    print("-- every trade (dollars)")
    for nm, _, _ in RULES:
        for x in res[nm][0]:
            print(f"   {nm:8s} {iso(x['t_in'])} -> {iso(x['t_out'])} {'long ' if x['side'] > 0 else 'short'} z {x['z']:+5.1f} dev {x['dev']:4.0f}bp {x['why']:9s} "
                  f"gross {x['gross']:+7.2f} spread {-x['spread']:+6.2f} fees {-x['fees']:+6.2f} fundE {-x['fund']:+6.2f} net {x['net']:+7.2f} | fundR {-x['rfund']:+6.2f} netR {x['rnet']:+7.2f}")

# ------------------------------------------------------------------ reconciliation
FILLS = S["fills"]
print("\n== RECONCILIATION with P3-02's ledger")
print("actual fills:")
for f in FILLS:
    r = tick_row(f["ts"])
    print(f"   {iso(f['ts'])} {f['side']:4s} {f['qty']:.2f} @ {f['px']} ({f['tag']}); tape at that tick bid {r[1]} ask {r[2]} ref {r[4]} basis {basis(r)*1e4:+.1f}bp")
print("engine funding recomputed by this script's function on the ACTUAL positions vs the ledger:")
closed = S["acct"]["perp_closed"]
for i in range(0, len(FILLS) - 1, 2):
    a, b = FILLS[i], FILLS[i + 1]
    q = a["qty"] * (1 if a["side"] == "buy" else -1)
    print(f"   trip {i//2+1}: script {engine_funding(q, a['ts'], b['ts']):+.2f}  ledger {closed[i//2][3]:+.2f}   real rule would be {real_funding(q, a['ts'], b['ts']):+.2f}; ledger net {closed[i//2][2]:+.2f}")


class Ctx:
    """Just enough of engine.sdk's context to run the seated strategy class unchanged (no NWS data: hdd tilt 0, size 1)."""

    def __init__(self, r, t, mem, pos):
        self.now, self.memory, self._pos, self.ext, self.orders = t, mem, pos, {}, []
        self.r, self.limits, self.free_cash = r, Obj(size_mult=1.0), 5000.0
        s = slot_of(r[0])
        o = openflag.get(s)
        self.q = Obj(bid=r[1], ask=r[2], ref=r[4], open=o, fr=None)
        cur = [s, (r[1] + r[2]) / 2, r[4], r[2] - r[1], o]
        self.h = PerpHistory({}, {K: [x for x in BARS if x[0] < s] + [cur]})

    def perp(self, t):
        return self.q

    def perp_hist(self, t, field="mid", res="tape", n=None):
        return self.h.series(t, field, res, n)

    def perp_pos(self, t):
        return self._pos

    def perp_cost_bps(self, t):
        return 2 * FEE * 1e4 + (self.q.ask - self.q.bid) / ((self.q.ask + self.q.bid) / 2) * 1e4

    def perp_order(self, t, qty, fair, limit=None, tag="", reduce_only=False):
        self.orders.append((qty, tag))

    def perp_close(self, t, tag="close"):
        self.orders.append((-self._pos, tag))


def replay_live(schedule):
    mem, pos, out = {}, 0.0, []
    for t in SLOW:
        r = tick_row(t)
        if r is None or openflag.get(slot_of(r[0])) != 1:
            continue
        ctx = Ctx(r, r[0], mem, pos)
        HHBasisMR(schedule(r[0])).on_tick(ctx)
        for qty, tag in ctx.orders:
            out.append((r[0], "buy" if qty > 0 else "sell", r[2] if qty > 0 else r[1], tag))
            pos = 0.0 if abs(pos + qty) < 1e-6 else pos + qty
    return out


def compare(sim, name):
    print(f"\n-- {name}: {len(sim)} simulated fills vs {len(FILLS)} real")
    used = set()
    for f in FILLS:
        cand = [(abs(s[0] - f["ts"]), i) for i, s in enumerate(sim) if i not in used and s[1] == f["side"] and abs(s[0] - f["ts"]) <= 2700]
        if cand:
            i = min(cand)[1]
            used.add(i)
            s = sim[i]
            print(f"   MATCH  real {iso(f['ts'])} {f['side']:4s} @{f['px']} [{f['tag']}]  sim {iso(s[0])} @{s[2]} [{s[3]}]  dt {(s[0]-f['ts'])/60:+.0f} min")
        else:
            print(f"   MISS   real {iso(f['ts'])} {f['side']:4s} @{f['px']} [{f['tag']}]: no simulated fill of that side within 45 min")
    for i, s in enumerate(sim):
        if i not in used:
            print(f"   EXTRA  sim  {iso(s[0])} {s[1]:4s} @{s[2]} [{s[3]}]")


T1 = FILLS[0]["ts"] + 1          # the trader's override (z_in 2.2, margin 20) was written after trip 1 was entered
compare(replay_live(lambda t: {"z_in": 1.5, "margin_bps": 8.0} if t < T1 else {"z_in": 2.2, "margin_bps": 20.0}),
        "A. seated strategy class unchanged, engine bars (incl. frozen weekend bars), params as they stood in time")
compare(replay_live(lambda t: {"z_in": 2.2, "margin_bps": 20.0}),
        "B. seated strategy class unchanged, live overrides z_in 2.2 / margin 20 for the whole sample")
v0 = []
for x in run("V0", "Z", 2.2)[0]:
    v0.append((x["t_in"], "buy" if x["side"] > 0 else "sell", tick_row(x["t_in"])[2 if x["side"] > 0 else 1], f"z={x['z']:.1f} dev={x['dev']:.0f}bp"))
    if x["why"] != "end":
        v0.append((x["t_out"], "sell" if x["side"] > 0 else "buy", tick_row(x["t_out"])[1 if x["side"] > 0 else 2], x["why"]))
compare(v0, "C. rule V0 of this study (open bars, m1 gate, 2.2/20)")

# ------------------------------------------------------------------ persistence
print("\n== PERSISTENCE: how much of a |z| >= 2.2 deviation at a 30-min bar close is left at the next close (2-min valid rows)")


def trail(r):
    w = [basis(x) for x in valid if r[0] - 3 * 3600 < x[0] <= r[0]]
    return (mean(w), stdev(w)) if len(w) >= 60 else None


pairs = []
for s in SLOTS:
    if s + 1800 not in slotlast:
        continue
    r0, r1 = slotlast[s], slotlast[s + 1800]
    a, b = trail(r0), trail(r1)
    if a and b and a[1] > 0:
        pairs.append((r0[0], basis(r0) - a[0], (basis(r0) - a[0]) / a[1], basis(r1) - a[0], basis(r1) - b[0]))


def persist(name, ev):
    if not ev:
        print(f"   {name}: no events")
        return
    den = sum(abs(e[1]) for e in ev)
    fixed = [math.copysign(1, e[1]) * e[3] / abs(e[1]) for e in ev]
    k, last = 0, -1e18
    for e in ev:
        if e[0] - last > 3600:
            k += 1
        last = e[0]
    print(f"   {name}: n {len(ev)} bar closes ({k} separate bursts > 1 h apart), mean |dev| {den/len(ev)*1e4:.1f}bp")
    print(f"      left vs the mean as of the entry close: {sum(math.copysign(1,e[1])*e[3] for e in ev)/den*100:.0f}% (ratio of sums), median {sorted(fixed)[len(fixed)//2]*100:.0f}%; "
          f"left vs the re-computed mean: {sum(math.copysign(1,e[1])*e[4] for e in ev)/den*100:.0f}%; same sign and still >= half: {sum(1 for v in fixed if v >= .5)}/{len(ev)}")


persist("z from trailing 3 h mean and sd, |z| >= 2.2", [p for p in pairs if abs(p[2]) >= 2.2])
persist("sensitivity |z| >= 1.5", [p for p in pairs if abs(p[2]) >= 1.5])
sxx = sum(p[1] ** 2 for p in pairs)
print(f"   all bar closes n {len(pairs)}: regression slope through 0 of next-bar deviation on this one: fixed mean {sum(p[1]*p[3] for p in pairs)/sxx:+.2f}, "
      f"re-computed mean {sum(p[1]*p[4] for p in pairs)/sxx:+.2f}; an 11-min half-life would predict {0.5**(30/11):.2f}")
bot = []
for a, b in zip(DEC, DEC[1:]):
    cs = centre_sd(a, "V0")
    if cs and b[0] - a[0] <= 2400:
        d0 = basis(a) - cs[0]
        cs1 = centre_sd(b, "V0")
        bot.append((a[0], d0, d0 / cs[1], basis(b) - cs[0], basis(b) - cs1[0]))
persist("the bot's own z (V0 96-bar centre), slow tick to next slow tick, |z| >= 2.2", [p for p in bot if abs(p[2]) >= 2.2])

# ------------------------------------------------------------------ added after the results: diagnostics only, no rule changed
print("\n== DIAGNOSTIC (added after first run): autocorrelation of (b - trailing 3 h mean), valid rows, slope through 0")
DEV = {}
for r in valid:
    a = trail(r)
    if a:
        DEV[r[0]] = basis(r) - a[0]
keys = sorted(DEV)
end303 = dt.datetime(2026, 12, 22, 3, 26, 30, tzinfo=UTC).timestamp()
for nm, lim in (("whole tape", 1e12), ("BASISMR-303 window (to 12-22 03:26Z)", end303)):
    for lag in (2, 10, 30, 60):
        num = den = 0.0
        n, j = 0, 0
        for t in keys:
            while j < len(keys) and keys[j] < t + lag * 60 - 45:
                j += 1
            if t <= lim and j < len(keys) and keys[j] <= t + lag * 60 + 45:
                num += DEV[t] * DEV[keys[j]]
                den += DEV[t] ** 2
                n += 1
        phi = num / den
        print(f"   {nm}: lag {lag:2d} min n {n:4d} slope {phi:+.3f}" + (f" -> AR(1) half-life {2*math.log(.5)/math.log(phi):.0f} min" if lag == 2 else ""))
print("\n== DIAGNOSTIC (added after first run): what rule V0 saw at P3-02's three real entry ticks")
for f in FILLS[::2]:
    r = tick_row(f["ts"])
    cs = centre_sd(r, "V0")
    b = basis(r)
    z = (b - cs[0]) / cs[1]
    side = -1 if z > 0 else 1
    fund = len(funding_instants(r[0], r[0] + MAX_HOLD_H * 3600, PC)) * max(0.0, side * funding_rate(quote(r), PC)) * 1e4
    need = 2 * FEE * 1e4 + spread_bps(r) + fund + MARGIN
    print(f"   {iso(r[0])} {f['side']:4s} centre {cs[0]*1e4:+.1f} sd {cs[1]*1e4:.1f} z {z:+.2f} dev {abs(b-cs[0])*1e4:.0f}bp; gate needs {need:.0f}bp (funding {fund:.0f}) -> "
          f"{'enter' if abs(z) >= 2.2 and abs(b-cs[0])*1e4 >= need else 'no entry'}")
