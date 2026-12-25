"""P4 PM book check, 2026-12-25 (read-only; stdlib only).  Run:  python3 -I research/notes/p4-pm-book-2026-12-25.py
Inputs (all under data/, after `bash scripts/sync_data.sh`): data/snaps/*/*.json.gz (slow frames), data/episodes/<day>/steps.jsonl.gz
(order-book depth at the same slow ticks), data/fills/*.jsonl, data/accounts/P4-0{5,6}.json, data/equity/*.csv, data/site/data.json
(what scripts/status.py prints), data/meta/perp_bars.json.  "Newest frame" = the file with the largest ts, so a later sync reruns on newer data.
Method choices are stated where they are made.  No look-ahead: nothing here uses a value later than the frame it is attached to.
"""
import csv, datetime, glob, gzip, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "data"
UTC = datetime.timezone.utc
Z = lambda ts: datetime.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%M:%SZ")
W28, D25 = "K:KXAAAGASW-26DEC28", "K:KXAAAGASD-26DEC25"
DW28, DD25 = "K:KXDIESELW-26DEC28", "K:KXDIESELD-26DEC25"


def hdr(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


# ---------------------------------------------------------------- helpers (same conventions as strategies/p4_fuel/p4_gas_ladder_drift.py)
def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def nppf(p):                                   # exact inverse by bisection
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ncdf(mid) < p else (lo, mid)
    return (lo + hi) / 2


probit = lambda p: nppf(min(0.99, max(0.01, p)))   # the bot clips to [0.01, 0.99]


def rung_value(m):
    """YES value of a rung = mid when two-sided; the bid when only a bid >= 0.5 is posted; else unusable (bot's rule)."""
    yb, ya = m.get("yb"), m.get("ya")
    if yb is not None and ya is not None:
        return 0.5 * (yb + ya)
    if yb is not None and yb >= 0.5:
        return yb
    return None


def rows_of(frame, event):
    r = [(float(m["strike"]["floor"]), rung_value(m), m) for m in frame["markets"]
         if m["event"] == event and m["strike"].get("floor") is not None and m["strike"].get("type") in ("greater", "greater_or_equal")]
    return sorted(r, key=lambda t: t[0])


def crossing_probit(rows):
    """Bot convention: first rung with value < 0.5 and its lower neighbour (value >= 0.5); probit-linear interpolation to 0.5."""
    for i, (kb, vb, _) in enumerate(rows):
        if vb is None or vb >= 0.5:
            continue
        ka, va, _ = rows[i - 1] if i else (None, None, None)
        if va is None or va < 0.5:
            return None
        za, zb = probit(va), probit(vb)
        return ka + (kb - ka) * za / (za - zb)
    return None


def crossing_linear(rows):
    """Same two rungs, plain linear interpolation of the mids to 0.5 (sensitivity)."""
    for i, (kb, vb, _) in enumerate(rows):
        if vb is None or vb >= 0.5:
            continue
        ka, va, _ = rows[i - 1] if i else (None, None, None)
        if va is None or va < 0.5:
            return None
        return ka + (kb - ka) * (va - 0.5) / (va - vb)
    return None


def fit_normal(rows, lo=0.03, hi=0.97):
    """OLS of probit(mid) on strike over two-sided rungs with lo<=mid<=hi: P(>K)=Phi((mu-K)/sd). Returns (mu, sd, n)."""
    pts = [(k, nppf(v)) for k, v, m in rows if v is not None and lo <= v <= hi and m.get("yb") is not None and m.get("ya") is not None]
    if len(pts) < 2:
        return None
    n = len(pts); mk = sum(k for k, _ in pts) / n; mz = sum(z for _, z in pts) / n
    b = sum((k - mk) * (z - mz) for k, z in pts) / sum((k - mk) ** 2 for k, _ in pts)
    a = mz - b * mk
    return -a / b, -1 / b, n


def fee(px, qty, mult=1.0):
    """engine/fees.py: taker fee = ceil_to_cent(0.07 * mult * qty * px * (1-px)); every P4 series has multiplier 1.0 (market 'fee': ['k', 1.0, 0])."""
    raw = 0.07 * mult * qty * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


def frames():
    out = []
    for f in sorted(glob.glob(str(D / "snaps" / "*" / "*.json.gz"))):
        d = json.load(gzip.open(f))
        d["_f"] = "/".join(f.split("/")[-2:])
        out.append(d)
    return sorted(out, key=lambda d: d["ts"])


FR = frames()
NEW = FR[-1]
by = lambda fr, mid: next((m for m in fr["markets"] if m["id"] == mid), None)

# ================================================================= 1. ladders, crossings, perps
hdr(f"1. NEWEST FRAME {NEW['_f']}  ts {Z(NEW['ts'])}  ({len(NEW['markets'])} markets)")
for name, ev in (("gas W-28", W28), ("gas D-25", D25), ("diesel W-28", DW28), ("diesel D-25", DD25)):
    rows = rows_of(NEW, ev)
    print(f"\n{name} ({ev})  rung: yes bid / yes ask  (size bid/ask)  value used")
    for k, v, m in rows:
        if v is not None and 0.0 < v < 1.0 or m.get("ya") is not None and m["ya"] <= 0.1:
            print(f"   >{k:<7}: {m.get('yb')}/{m.get('ya')}  ({m.get('ybs')}/{m.get('yas')})  value {None if v is None else round(v, 4)}")
    cp, cl, ft = crossing_probit(rows), crossing_linear(rows), fit_normal(rows)
    print(f"   0.5-crossing  probit-linear between the 2 rungs straddling 0.5 (bot's convention) = {cp if cp is None else round(cp, 4)}"
          f"   | plain-linear on mids = {cl if cl is None else round(cl, 4)}"
          f"   | OLS normal fit mu = {None if ft is None else round(ft[0], 4)} sd {None if ft is None else round(100 * ft[1], 2)}c (n={None if ft is None else ft[2]})")

# method validation: does my crossing reproduce numbers the desk / the bot logged?
hdr("1b. METHOD CHECK: the same crossing on older frames vs figures logged elsewhere (desk note 12-24: 17:47Z W-28 3.3312, D-25 ~3.3465; bot mem anchor 3.3485)")
for fr in FR:
    if fr["ts"] < datetime.datetime(2026, 12, 24, 12, 0, tzinfo=UTC).timestamp():
        continue
    w = crossing_probit(rows_of(fr, W28)); d = crossing_probit(rows_of(fr, D25)); dw = crossing_probit(rows_of(fr, DW28))
    if True:
        m34 = by(fr, W28 + "-3.3400"); m36 = by(fr, W28 + "-3.3600"); m492 = by(fr, DW28 + "-T4.92")
        r = fr["perps"]["P:KXRBOBFUTURE"]; g = fr["perps"]["P:KXDIESELFUTURE"]
        q = lambda m: f"{m.get('yb')}/{m.get('ya')}" if m else "-"
        print(f"{Z(fr['ts'])}  W28 {None if w is None else round(w, 4)}  D25 {None if d is None else round(d, 4)}  dslW28 {None if dw is None else round(dw, 4)} | >3.34 {q(m34)}  >3.36 {q(m36)}  dsl>4.92 {q(m492)} | RBOB open={r['open']} ref {r['ref']}  DSL open={g['open']} ref {g['ref']}")

hdr("1c. PERPS in the newest frame, and when they closed (frames + 30-min bars)")
bars = json.load(open(D / "meta" / "perp_bars.json"))
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    p = NEW["perps"]["P:" + t]
    lastopen = max((f for f in FR if f["perps"]["P:" + t]["open"] == 1), key=lambda f: f["ts"])
    firstclosed = min((f for f in FR if f["ts"] > lastopen["ts"] and f["perps"]["P:" + t]["open"] == 0), key=lambda f: f["ts"])
    allclosed = all(f["perps"]["P:" + t]["open"] == 0 for f in FR if f["ts"] >= firstclosed["ts"])
    b = bars[t]; bo = [x for x in b if len(x) > 4 and x[4]]
    print(f"{t}: frame open={p['open']} ref {p['ref']} mark {p['mark']} last {p['last']} bid/ask {p.get('bid')}/{p.get('ask')} (mid {(p['bid'] + p['ask']) / 2:.4f})")
    print(f"   last OPEN frame {Z(lastopen['ts'])} ref {lastopen['perps']['P:' + t]['ref']}; first CLOSED frame {Z(firstclosed['ts'])} ref {firstclosed['perps']['P:' + t]['ref']}; closed in every frame since: {allclosed}")
    print(f"   30-min bars: last open bar {Z(bo[-1][0])} (ref {bo[-1][2]}); newest bar {Z(b[-1][0])} open={b[-1][4]} ref {b[-1][2]}; ref has not changed since the first closed frame: "
          f"{len({f['perps']['P:' + t]['ref'] for f in FR if f['ts'] >= firstclosed['ts']}) == 1}")
print("   Exact close instant (18:44:59.8Z) and reopen (next_open_ts 1798412400 = %s) are NOT in the ledger frames; they come from the connector read in the note." % Z(1798412400))

# ================================================================= 2. wrong-ifs
hdr("2. PRE-DECLARED WRONG-IFS (desk/2026-12-24.md, shift 18:20Z)")
w_now = crossing_probit(rows_of(NEW, W28)); d_now = crossing_probit(rows_of(NEW, D25))
T1820 = datetime.datetime(2026, 12, 24, 18, 18, tzinfo=UTC).timestamp()      # the desk shift that declared the wrong-if
f1820 = min(FR, key=lambda f: abs(f["ts"] - T1820))
rb0 = f1820["perps"]["P:KXRBOBFUTURE"]["ref"]; rb1 = NEW["perps"]["P:KXRBOBFUTURE"]["ref"]
print(f"P4-06 flatten trigger = (RBOB ref falls another 5c AND W-28 crossing < 3.325) OR D-25 print <= 3.340")
print(f"   RBOB ref baseline {rb0} at {Z(f1820['ts'])} (desk quoted 2.4184 at 18:20Z); now {rb1}: change {100 * (rb1 - rb0):+.2f}c  -> 'drops another 5c' fired? {rb1 - rb0 <= -0.05}")
print(f"   W-28 crossing now {w_now:.4f}  < 3.325? {w_now < 3.325}   (desk baseline 3.3312)")
print(f"   leg 1 (RBOB -5c AND crossing<3.325) fired: {(rb1 - rb0 <= -0.05) and w_now < 3.325}")
m = {k: v for k, v, _ in rows_of(NEW, D25)}
mm = {k: x for k, v, x in rows_of(NEW, D25)}
print(f"   D-25: print NOT yet in the ledger (market status {mm[3.34]['status']}, close {Z(mm[3.34]['close'])}; settled.json has no DEC25 ids). Ladder P(print > 3.340) rung 3.34: bid {mm[3.34].get('yb')} ask {mm[3.34].get('ya')} -> P(print <= 3.340) <= {1 - mm[3.34]['yb']:.2f}; D-25 crossing {d_now:.4f}")
print("   leg 2 (D-25 print <= 3.340): NOT TESTABLE yet (no print); the ladder prices it at <= 1%.")
print("P4-05 un-pause trigger = '12-28 print > 4.92 AND model forecast within 1c': NOT TESTABLE until the 12-28 print (and there is no model forecast to compare in the ledger).")

# ================================================================= 3. marks, scenarios, EV
hdr("3. HELD LEGS: marks, scenarios at the 12-28 print, HOLD vs SELL NOW")
acc = {b: json.load(open(D / "accounts" / f"{b}.json")) for b in ("P4-05", "P4-06")}
epd = max(glob.glob(str(D / "episodes" / "*" / "steps.jsonl.gz")))
ep = [json.loads(l) for l in gzip.open(epd, "rt")]
book = next(s for s in ep if abs(s["ts"] - NEW["ts"]) < 1)["books"]       # order-book depth recorded at the same slow tick
legs = [("P4-06", "K:KXAAAGASW-26DEC28-3.3400:Y"), ("P4-06", "K:KXAAAGASW-26DEC28-3.3600:Y"), ("P4-05", "K:KXDIESELW-26DEC28-T4.92:Y")]
print("leg                      qty  avg    | snapshot yb/ya (size)      | depth-book best bid (size)  YES ask | account mark / mk_ref | snapshot last")
for bot, tok in legs:
    p = acc[bot]["pos"][tok]; mid = tok[:-2]; m = by(NEW, mid); bk = book.get(mid[2:], {})
    bb = bk.get("yes", [[None, None]])[0] if bk.get("yes") else (None, None)
    na = bk["no"][0][0] if bk.get("no") else None
    print(f"{tok[2:]:34} {p['q']:5.0f} {p['avg']:.2f} | {m.get('yb')}/{m.get('ya')} ({m.get('ybs')}/{m.get('yas')}) | {bb[0]} ({bb[1]})  {None if na is None else round(1 - na, 2)} | {p['mk']:.4f} / {p['mk_ref']} | {m.get('last')}")

p34, p36d = by(NEW, W28 + "-3.3400"), by(NEW, W28 + "-3.3600")
P34 = 0.5 * (p34["yb"] + p34["ya"])                  # ladder P(print > 3.34) = rung mid
P36 = 0.5 * (0 + p36d["ya"])                         # >3.36 has no bid: mid with the bid at 0 = ask/2 (bounds 0..ask); last trade 0.01
Q34, A34, Q36, A36 = 118, 0.56, 14, 0.19
FEE_OPEN = 2.04 + 0.16                               # entry fees already paid on the two open legs (from fills, checked in section 4)
REAL_OTHER = acc["P4-06"]["real"] + FEE_OPEN         # realised P&L of the two closed NO round trips, net of their fees = 116.26
print(f"\nP4-06 ladder probabilities (rung mids): P(>3.34) = ({p34['yb']}+{p34['ya']})/2 = {P34:.4f}; P(>3.36) = (0+{p36d['ya']})/2 = {P36:.4f} (bid missing; bounds 0..{p36d['ya']})")
print("   brackets: P(<=3.34) = 1-P34 = %.4f ; P(3.341-3.36) = P34-P36 = %.4f ; P(>3.36) = P36 = %.4f" % (1 - P34, P34 - P36, P36))
scen = [("<=3.34", 0, 0), ("3.341-3.36", 1, 0), (">3.36", 1, 1)]
probs = [1 - P34, P34 - P36, P36]
print(f"\nP4-06 at the 12-28 print (YES pays $1 if print > strike; no settlement fee, engine/broker.py settle)")
print("scenario      | legs gross vs avg | legs net of $2.20 entry fees | bot life P&L (realised 116.26 closed trips + legs - 2.20) | prob (ladder)")
EVhold = 0
for (nm, a, b), pr in zip(scen, probs):
    g = Q34 * (a - A34) + Q36 * (b - A36)
    net = g - FEE_OPEN
    life = REAL_OTHER + g - FEE_OPEN
    EVhold += pr * g
    print(f"{nm:13} | {g:+9.2f}         | {net:+9.2f}                    | {life:+9.2f}                                              | {pr:.4f}")
print(f"   check: bot life P&L today at account marks = equity {acc['P4-06']['cash'] + sum(p['q'] * p['mk'] for p in acc['P4-06']['pos'].values()) - 1250:+.2f} (status.py prints +87.93)")
print(f"   HOLD expected value of the two legs vs avg price (gross, entry fees sunk) = sum p_i * gross_i = {EVhold:+.2f}")

# SELL NOW at the bid: 118 lots of >3.34 only (>3.36 has no bid)
for lab, bid in (("snapshot bid", p34["yb"]), ("depth-book / connector bid", book[W28[2:] + "-3.3400"]["yes"][0][0])):
    f = fee(bid, Q34)
    proceeds = Q34 * bid - f
    sizeb = p34["ybs"] if lab == "snapshot bid" else book[W28[2:] + "-3.3400"]["yes"][0][1]
    midv = P34 if lab == "snapshot bid" else 0.5 * (bid + round(1 - book[W28[2:] + "-3.3400"]["no"][0][0], 2))
    ev_hold_118 = Q34 * midv
    print(f"\nSELL 118 YES >3.34 now at {lab} {bid}: proceeds {Q34 * bid:.2f} - taker fee {f:.2f} (0.07*118*{bid}*{1 - bid:.2f}={0.07 * Q34 * bid * (1 - bid):.4f}, rounded up) = {proceeds:.2f}; bid size {sizeb:.0f} vs engine fill cap 50% x size = {0.5 * sizeb:.0f} >= 118: fills in one tick")
    print(f"   HOLD value of those 118 at the ladder mid {midv:.4f} = {ev_hold_118:.2f};  HOLD - SELL = {ev_hold_118 - proceeds:+.2f}   (break-even P(>3.34) = bid - fee/lot = {bid - f / Q34:.4f})")
    print(f"   P&L of the 118 vs avg if sold: {proceeds - Q34 * A34:+.2f} (gross of sunk entry fee 2.04); the 14 YES >3.36 cannot be sold (no bid) and ride either way")
    print(f"   whole-position EV (legs gross vs avg, ladder probs): HOLD {EVhold:+.2f}  vs SELL-118-NOW {proceeds - Q34 * A34 + Q36 * (P36 - A36):+.2f}  (difference {EVhold - (proceeds - Q34 * A34 + Q36 * (P36 - A36)):+.2f})")
print("\nSensitivity of HOLD EV to P(>3.36) in {0, 0.01, 0.02} (rung has only an ask 0.02; last 0.01):")
for q36 in (0.0, 0.01, 0.02):
    ev = (1 - P34) * (-Q34 * A34 - Q36 * A36) + (P34 - q36) * (Q34 * (1 - A34) - Q36 * A36) + q36 * (Q34 * (1 - A34) + Q36 * (1 - A36))
    print(f"   P36={q36:.2f}: HOLD EV {ev:+.2f}")
print("Scenario grid if the 118 are SOLD now at the snapshot bid (14 kept), bot life P&L at the print:")
f = fee(p34["yb"], Q34); sale = Q34 * p34["yb"] - f
for (nm, a, b) in scen:
    life = REAL_OTHER - FEE_OPEN + (sale - Q34 * A34) + Q36 * (b - A36)
    print(f"   {nm:13} {life:+9.2f}")

# P4-05
p5 = acc["P4-05"]["pos"]["K:KXDIESELW-26DEC28-T4.92:Y"]; m5 = by(NEW, DW28 + "-T4.92")
Q5, A5, F5 = 13, 0.44, 0.23
P5 = 0.5 * (m5["yb"] + m5["ya"])
print(f"\nP4-05: 13 YES >4.92 @0.44, entry fee {F5}. Ladder P(>4.92) = ({m5['yb']}+{m5['ya']})/2 = {P5:.4f}")
for nm, pay in ((">4.92", 1), ("<=4.92", 0)):
    print(f"   print {nm:7}: legs gross {Q5 * (pay - A5):+.2f}; net of fee {Q5 * (pay - A5) - F5:+.2f}; bot life P&L {acc['P4-05']['cash'] + Q5 * pay - 5000:+.2f}")
print(f"   HOLD EV net of fee = {P5 * Q5 * (1 - A5) + (1 - P5) * Q5 * (0 - A5) - F5:+.2f}")
bk = book[DW28[2:] + "-T4.92"]["yes"]
rem, got, lots = Q5, 0.0, []
for px, sz in bk:
    t = min(rem, 0.5 * sz)          # engine takes at most 50% of a displayed level per tick (config/fund.json execution.fill_fraction)
    lots.append((px, t)); got += t * px; rem -= t
    if rem <= 1e-9:
        break
print(f"   SELL 13 now by walking the depth book (<=50% of each level): {[(px, round(t, 2)) for px, t in lots]} unfilled {max(rem, 0):.2f}")
fw = sum(fee(px, t) for px, t in lots)
print(f"   gross {got:.2f}, fee (sum of per-level formula, approximate) {fw:.2f}, net {got - fw:.2f}; avg px {got / Q5:.4f}.  Compare: account mark value 13 x {p5['mk']} = {13 * p5['mk']:.2f}; hold value at ladder mid {13 * P5:.2f}; best bid only (size {bk[0][1]:.0f} lots, cannot fill 13) {13 * bk[0][0]:.2f}")
print(f"   -> marking at the best bid overstates liquidation value of P4-05 by about {13 * p5['mk'] - (got - fw):.2f}; P4-05 is paused and holds to the print anyway.")

# ================================================================= 4. reconciliation
hdr("4. RECONCILIATION: fills -> cash/equity -> equity csv -> site/data.json (status.py)")
fills = []
for fn in sorted(glob.glob(str(D / "fills" / "*.jsonl"))):
    fills += [json.loads(l) for l in open(fn) if l.strip()]
tot = {}
for bot in ("P4-05", "P4-06"):
    cash = acc[bot]["start"]; feesum = 0.0; pos = {}; real_closed = 0.0
    print(f"\n{bot}: start {cash}")
    for x in sorted((f for f in fills if f["bot"] == bot), key=lambda f: f["ts"]):
        mid = x["inst"].rsplit(":", 1)[0]
        chk = fee(x["px"], x["qty"])
        amt = x["qty"] * x["px"]
        cash += (-amt - x["fee"]) if x["side"] == "buy" else (amt - x["fee"])
        feesum += x["fee"]
        q0, a0 = pos.get(x["inst"], (0, 0))
        if x["side"] == "buy":
            pos[x["inst"]] = (q0 + x["qty"], (q0 * a0 + amt) / (q0 + x["qty"]))
        else:
            real_closed += x["qty"] * (x["px"] - a0)
            pos[x["inst"]] = (q0 - x["qty"], a0)
        print(f"   {Z(x['ts'])} {x['side']:4} {x['qty']:4.0f} {x['inst'][2:]:36} @ {x['px']:.2f} fee {x['fee']:.2f} (formula {chk:.2f} {'OK' if abs(chk - x['fee']) < 1e-9 else 'MISMATCH'})  cash {cash:.2f}")
    a = acc[bot]
    print(f"   replayed cash {cash:.2f} vs account cash {a['cash']:.2f} -> diff {cash - a['cash']:+.4f}; fees {feesum:.2f} vs account {a['fees']:.2f}")
    openpos = {k: v for k, v in pos.items() if v[0] > 1e-9}
    print(f"   replayed open positions {openpos}; account {[(k, v['q'], v['avg']) for k, v in a['pos'].items()]}")
    realised = real_closed - feesum + 0.0
    print(f"   realised P&L = closed-trip P&L {real_closed:.2f} - all fees {feesum:.2f} = {realised:.2f} ; account 'real' {a['real']:.2f} (=116.26 trips - 2.20 open-leg fees for P4-06)")
    eq = cash + sum(p["q"] * p["mk"] for p in a["pos"].values())
    print(f"   equity = cash + sum(q*mk) = {cash:.2f} + {' + '.join(f'{p['q']:.0f}x{p['mk']:.4f}' for p in a['pos'].values())} = {eq:.4f}  ->  {eq:.2f}; life P&L {eq - a['start']:+.2f}")
    tot[bot] = eq
rows = [r for fn in sorted(glob.glob(str(D / "equity" / "*.csv"))) for r in csv.reader(open(fn))]
last = {}
for r in rows:
    if r[1] in ("P4-05", "P4-06", "POD:P4"):
        last.setdefault(r[1], []).append((float(r[0]), float(r[2])))
site = json.load(open(D / "site" / "data.json"))
sb = {b["id"]: b for b in site["bots"]}; sp = next(p for p in site["pods"] if p["id"] == "P4")
print("\nequity csv newest rows (ts, equity) vs site/data.json (what status.py prints):")
for k in ("P4-05", "P4-06", "POD:P4"):
    t, v = last[k][-1]; t2, v2 = last[k][-2]
    s = sp["equity"] if k == "POD:P4" else sb[k]["equity"]
    print(f"   {k:7} csv {Z(t)} {v:.2f} (previous row {Z(t2)} {v2:.2f}) | status.py/site {s:.2f} | csv-site {v - s:+.2f}")
print(f"   pod P4 = 100000 + P4-05 pnl + P4-06 pnl = {100000 + tot['P4-05'] - 5000 + tot['P4-06'] - 1250:.2f}  (csv {last['POD:P4'][-1][1]:.2f}); site curve last point {sp['curve'][-1]} ")
print(f"   status.py figures: P4-05 pnl {sb['P4-05']['pnl']:+.2f}, P4-06 pnl {sb['P4-06']['pnl']:+.2f}, pod life {sp['pnl']:+.2f}; site file lags the newest csv row by one fast tick (10 min): P4-05 mark 0.63 -> 0.65 = 13 x 0.02 = +0.26.")

hdr("4b. ANOMALIES: marks vs quotes")
for bot, tok in legs:
    p = acc[bot]["pos"][tok]; mid = tok[:-2]; m = by(NEW, mid); bk = book.get(mid[2:], {})
    bb = bk["yes"][0][0] if bk.get("yes") else None
    if m.get("yb") is None:
        print(f"{tok[2:]:34} account mark {p['mk']:.4f} | snapshot bid None | depth-book bid {bb} | NO BID: mark = 0.9 x last ({m.get('last')}) = {0.9 * m['last']:.4f} (mk_ref {p['mk_ref']})")
        print(f"      SUB-CENT MARK: tick is 0.01. Equity effect of the mark: 14 x {p['mk']:.4f} = {p['q'] * p['mk']:.3f}; a literal 'mark at the bid' would be 0.00 (equity {p['q'] * p['mk']:.3f} lower); at the 0.01 last it would be {p['q'] * (0.01 - p['mk']):+.3f}")
    else:
        print(f"{tok[2:]:34} account mark {p['mk']:.4f} | snapshot bid {m['yb']} | depth-book bid {bb} | mark - snapshot bid {p['mk'] - m['yb']:+.4f} -> x qty {p['q'] * (p['mk'] - m['yb']):+.2f}")
print("snapshot yb/ya and depth-book best bid/ask at the SAME timestamp differ by 1c on moving rungs (>3.34: 0.35/0.36 vs 0.36/0.37; >3.33: 0.80/0.84 vs 0.81/0.85; D-25 >3.35 ask 0.19 vs 0.24; dsl >4.92 bid 0.63 vs 0.64).")
# crossing using the depth book instead of the snapshot top of book (sensitivity)
rowsb = []
for k, v, m in rows_of(NEW, W28):
    bk = book.get(m["id"][2:])
    if bk and bk.get("yes") and bk.get("no"):
        rowsb.append((k, 0.5 * (bk["yes"][0][0] + 1 - bk["no"][0][0]), m))
    else:
        rowsb.append((k, v, m))
print(f"W-28 crossing from depth-book mids (probit-linear) = {crossing_probit(rowsb):.4f} vs snapshot mids {crossing_probit(rows_of(NEW, W28)):.4f}")
