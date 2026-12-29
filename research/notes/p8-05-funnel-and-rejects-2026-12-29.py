"""P8-05 funnel replica (read-only). Replays strategies/p8_flow/p8_fastclock_flat_maker.py's filters on the ledger:
perp tape archive (every 2-min tick), recorded frames (30-min full + near-close fine), fills, episode prints.
Run from the repo root:  python3 research/notes/p8-05-funnel-and-rejects-2026-12-29.py
Nothing under data/ is written."""
import calendar, collections, glob, gzip, json, math, sys, time
from pathlib import Path
sys.path.insert(0, ".")
from engine import panel

D = Path("data")
P = dict(lots=10, rungs=2, min_spread_ticks=4, p_lo=0.05, p_hi=0.95, min_hours=12.0, ladder_cap=50.0, flat_rows=5,
         flat_q=0.667, min_tape=120, reopen_h=3.0, reopen_after=0.5, flat_hold=5, reopen_utc=23.0, max_orders=24)
SER = {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
       "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}
U = lambda y, m, d, h=0, mi=0: calendar.timegm((y, m, d, h, mi, 0))
T_WARM = U(2026, 12, 26, 12)
DAYS = {"12-27": (U(2026, 12, 27), U(2026, 12, 28)), "12-28": (U(2026, 12, 28), U(2026, 12, 29)),
        "12-29": (U(2026, 12, 29), U(2026, 12, 30))}
hh = lambda ts: time.strftime("%m-%d %H:%MZ", time.gmtime(ts))

# ---------------------------------------------------------------- tape archive (verbatim rows of the 24 h tape)
tape = collections.defaultdict(list)
arch_ts = set()
for p in sorted(glob.glob("data/meta/perp_tape_archive/2026-12-2*.jsonl*")):
    with (gzip.open if p.endswith(".gz") else open)(p, "rt") as f:
        for ln in f:
            ts, d = json.loads(ln)
            arch_ts.add(ts)
            for t, r in d.items():
                tape[t].append([ts] + r)          # [ts, bid, ask, last, ref]
for t in tape:
    tape[t].sort()
ticks = sorted(t for t in arch_ts if t >= T_WARM)

# ---------------------------------------------------------------- open flags: frames (exact) else 30-min bars (inference)
bars = json.load(open(D / "meta" / "perp_bars.json"))
barflag = {t: {r[0]: r[4] for r in bars.get(t, [])} for t in SER.values()}
fr_open, full = {}, []
for f, src in panel.frames(D, start=U(2026, 12, 26), fine=True, with_source=True):
    fr_open[round(f["ts"])] = {k[2:]: v.get("open") for k, v in (f.get("perps") or {}).items()}
    if src != "fine":
        full.append(f)

def is_open(t, ts):
    d = fr_open.get(ts)
    if d is not None and d.get(t) is not None:
        return bool(d[t]), "frame"
    return bool(barflag[t].get(int(ts // 1800) * 1800, 1)), "bars"

# ---------------------------------------------------------------- perp_state: verbatim arithmetic of the strategy
import bisect
def perp_state(t, ts, op):
    if not op:
        return "shut"
    rows = tape[t]
    lo = bisect.bisect_left([r[0] for r in rows], ts - 86400) if False else 0
    i1 = bisect.bisect_right(rows, [ts, 1e18])
    rr = [r for r in rows[:i1] if r[0] >= ts - 86400]
    h = [((r[1] + r[2]) / 2.0 if (r[1] and r[2]) else r[3]) for r in rr]
    h = [v for v in h if v and v > 0]
    n = P["flat_rows"]
    if len(h) < P["min_tape"]:
        return "unknown"
    mv = sorted(x for x in (abs(math.log(h[i] / h[i - n])) for i in range(n, len(h))) if x > 1e-9) or [1e-9]
    thr = mv[min(len(mv) - 1, int(P["flat_q"] * len(mv)))]
    last = abs(math.log(h[-1] / h[-n - 1]))
    return "flat" if last < max(thr, 1e-9) else "moving"

def reopen_window(ts):
    x = (ts % 86400.0) / 3600.0
    return P["reopen_utc"] - P["reopen_h"] <= x < P["reopen_utc"] + P["reopen_after"]

state = {}          # (ser, ts) -> dict(st, fl, gate, why, src)
fl = {t: 0 for t in SER.values()}
for ts in ticks:
    ro = reopen_window(ts)
    for ser, t in SER.items():
        op, src = is_open(t, ts)
        st = perp_state(t, ts, op)
        fl[t] = fl[t] + 1 if st == "flat" else 0
        why = None
        if st in ("moving", "unknown"): why = st
        elif ro: why = "pull"
        elif st == "flat" and fl[t] < P["flat_hold"]: why = "hold"
        state[(ser, ts)] = dict(st=st, fl=fl[t], gate=why is None, why=why, ro=ro, src=src)
last = ticks[-1]
print("== replica check at last tick", hh(last), "| ledger notes: GOL:mo,WTI:fl,BRE:fl,SIL:mo,COP:mo,NAT:mo ; mem fl "
      "GOLD 0 WTI 4 BRENT 3 SILVER 0 COPPER 0 NG 0")
print("   replica:", ",".join(f"{s[2:5] if False else SER[s][2:5]}:{state[(s,last)]['st'][:2]}" for s in SER),
      "; fl", {SER[s]: state[(s, last)]["fl"] for s in SER})
acct = json.load(open(D / "accounts" / "P8-05.json"))
print("   ledger mem fl", acct["mem"]["fl"], "| notes", acct["notes"], "| rej", acct["rej"], "|", acct["last_reject"],
      "| n_fills", acct["n_fills"], "| errs", acct["errs"], "| last_error", acct["last_error"])

# ---------------------------------------------------------------- fills -> held per series over time
fills = []
for p in sorted(glob.glob("data/fills/2026-12-2*.jsonl")):
    for ln in open(p):
        r = json.loads(ln)
        if r["bot"] == "P8-05":
            fills.append(r)
fills.sort(key=lambda r: r["ts"])
def ser_of(inst):
    return inst.split(":")[1].split("-")[0]
def held(ser, ts):
    h = collections.defaultdict(float)
    for r in fills:
        if r["ts"] > ts: break
        if ser_of(r["inst"]) != ser: continue
        h[r["inst"]] += r["qty"] if r["side"] == "buy" else -r["qty"]      # settle rows carry the position size
    return sum(abs(v) for v in h.values() if abs(v) > 1e-9)

# ---------------------------------------------------------------- book funnel at each full (30-min) frame
def book_funnel(f, ser, ts_held=None):
    now = f["ts"]
    rows = [m for m in f["markets"] if m.get("series") == ser]
    out = dict(rows=len(rows), quoted=0, window=0, spread=0, band=0, both=0, events=0, picked=0, room_ok=0, posts=0, wants={})
    ms = [m for m in rows if m.get("yb") is not None and m.get("ya") is not None and m.get("nb") is not None
          and m.get("close") and (m["close"] - now) > P["min_hours"] * 3600.0]
    out["quoted"] = sum(1 for m in rows if m.get("yb") is not None and m.get("ya") is not None and m.get("nb") is not None)
    out["window"] = len(ms)
    ev = collections.OrderedDict()
    for m in ms:
        tk = float(m.get("tick") or 0.01); mid = (m["yb"] + m["ya"]) / 2.0
        sp = round((m["ya"] - m["yb"]) / tk) >= P["min_spread_ticks"]
        bd = P["p_lo"] <= mid <= P["p_hi"]
        out["spread"] += sp; out["band"] += bd
        if sp and bd:
            out["both"] += 1; ev.setdefault(m["event"], []).append(m)
    out["events"] = len(ev)
    room = P["ladder_cap"] - (ts_held if ts_held is not None else 0.0)
    for e, lst in ev.items():
        lst.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5))
        for m in lst[:P["rungs"]]:
            out["picked"] += 1
            q = P["lots"]
            if 2 * q > room or len(out["wants"]) + 2 > P["max_orders"]:
                continue
            room -= 2 * q; out["room_ok"] += 1
            tk = float(m.get("tick") or 0.01); fair = (m["yb"] + m["ya"]) / 2.0
            for side, bid in (("Y", m["yb"]), ("N", m["nb"])):
                px = round(bid + tk, 4)
                oa = m["ya"] if side == "Y" else m.get("na")
                if oa is None or px > oa - tk + 1e-9: continue
                out["wants"][f"{m['id']}:{side}"] = (px, q, fair); out["posts"] += 1
    return out

fulls = [f for f in full if f["ts"] >= U(2026, 12, 26, 12)]
BF = {}
for f in fulls:
    ts = round(f["ts"])
    for ser in SER:
        BF[(ser, ts)] = book_funnel(f, ser, held(ser, f["ts"]))
        BF[(ser, ts)]["held"] = held(ser, f["ts"])
full_ts = sorted(round(f["ts"]) for f in fulls)

def day_of(ts):
    for k, (a, b) in DAYS.items():
        if a <= ts < b: return k

# ---------------------------------------------------------------- 1. tick-level blindness per day
print("\n== 1. TICK-LEVEL GATE (every 2-min tick; replica of perp_state/near_reopen/flat_hold; 'blocked' risk flag assumed False)")
for day, (a, b) in DAYS.items():
    tk = [t for t in ticks if a <= t < b]
    n = len(tk)
    print(f"-- {day}: {n} ticks ({hh(tk[0])}..{hh(tk[-1])}), pull window 20:00-23:30Z = {sum(state[('KXWTI',t)]['ro'] for t in tk)} ticks = {100*sum(state[('KXWTI',t)]['ro'] for t in tk)/n:.1f}% of ticks")
    print("   series    shut  flat  moving unk | pull  hold(fl<5) | gate-open (quotable) | open-flag source frame/bars")
    for ser in SER:
        c = collections.Counter(state[(ser, t)]["st"] for t in tk)
        w = collections.Counter(state[(ser, t)]["why"] for t in tk)
        g = sum(state[(ser, t)]["gate"] for t in tk)
        sr = collections.Counter(state[(ser, t)]["src"] for t in tk)
        print(f"   {ser:10s}{c['shut']:5d}{c['flat']:6d}{c['moving']:7d}{c['unknown']:4d} |{w['pull']:5d}{w['hold']:8d}   | {g:5d} = {100*g/n:5.1f}%        | {sr['frame']}/{sr['bars']}")
    print("   (pull/hold/moving columns of 'why' are exclusive, in code order: moving|unknown, then pull, then hold; shut perps are quotable outside the pull)")

# ---------------------------------------------------------------- 1b. ladder_cap (held contracts per series, from fills; settlement rows release them)
print("\n== 1b. LADDER_CAP (50 contracts |YES|+|NO| per series, over open positions; a rung needs 2x10 free): ticks with held > 30 (room < 20 => no quote at all)")
for day, (a, b) in DAYS.items():
    tk = [t for t in ticks if a <= t < b]
    row = []
    for ser in SER:
        hb = sum(1 for t in tk if held(ser, t) > P["ladder_cap"] - 2 * P["lots"] + 1e-9)
        gb = sum(1 for t in tk if state[(ser, t)]["gate"] and held(ser, t) > P["ladder_cap"] - 2 * P["lots"] + 1e-9)
        row.append(f"{ser} {hb}/{len(tk)} ({100*hb/len(tk):.0f}%; of which gate-open {gb})")
    print(f"   {day}: " + " | ".join(row))
print("   held timeline per series (hh:mm = ts of the fill/settlement that changed it):")
for ser in SER:
    pts = []; prev = None
    for r in fills:
        if ser_of(r["inst"]) != ser: continue
        h = held(ser, r["ts"])
        if h != prev: pts.append(f"{hh(r['ts'])[3:]}:{h:g}"); prev = h
    print(f"   {ser:10s} " + " ".join(pts))

# ---------------------------------------------------------------- 2. book funnel at the 30-min frames
print("\n== 2. BOOK FUNNEL at the 30-min full frames (exact book the bot saw at that slow tick). Row = sum over frames of rung counts.")
print("   caveat: frames drop un-traded rungs (vol24==0) that the bot did not watch, so rung counts are a LOWER bound on ctx.markets.")
print("   cols: fr=frames, rows=series rows in frame, quoted=yb,ya,nb present, win=close>12h (min_hours), spr=spread>=4 ticks (min_spread_ticks), band=mid in .05-.95 (p_lo/p_hi), both=spr&band,")
print("         ev=events with >=1, pick=top-2 per event (rungs), room=pass ladder_cap room(>=20 free), posts=orders wanted (bid+1 tick, never within 1 tick of other ask)")
print("   'G' = same, restricted to frames whose tick the perp gate was open for that series")
for day, (a, b) in DAYS.items():
    fts = [t for t in full_ts if a <= t < b]
    print(f"-- {day}: {len(fts)} full frames")
    print("   series      fr  rows quoted   win   spr  band  both  ev  pick room posts |  G: fr  win  both pick room posts | frames w/ posts all/G | mean held")
    for ser in SER:
        S = collections.Counter(); G = collections.Counter(); wp = wpg = 0; hs = 0
        for t in fts:
            o = BF[(ser, t)]; g = state.get((ser, t), {}).get("gate", False)
            for k in ("rows", "quoted", "window", "spread", "band", "both", "events", "picked", "room_ok", "posts"):
                S[k] += o[k]
                if g: G[k] += o[k]
            S["fr"] += 1; G["fr"] += g; wp += o["posts"] > 0; wpg += (o["posts"] > 0 and g); hs += o["held"]
        print(f"   {ser:10s}{S['fr']:4d}{S['rows']:6d}{S['quoted']:7d}{S['window']:6d}{S['spread']:6d}{S['band']:6d}{S['both']:6d}{S['events']:4d}{S['picked']:6d}{S['room_ok']:5d}{S['posts']:6d} | {G['fr']:6d}{G['window']:5d}{G['both']:6d}{G['picked']:5d}{G['room_ok']:5d}{G['posts']:6d} | {wp:3d}/{wpg:3d}             | {hs/len(fts):5.1f}")

# ---------------------------------------------------------------- 3. ladder timeline: events, listing, window
print("\n== 3. LADDERS (events) seen in frames: first/last frame, close, rungs recorded, eligibility window (close-12h)")
ev = {}
for f in fulls:
    for m in f["markets"]:
        if m.get("series") in SER:
            e = ev.setdefault((m["series"], m["event"]), dict(close=m["close"], first=f["ts"], last=f["ts"], n0=0, nmax=0, opn=m.get("open") or 1e18))
            e["last"] = f["ts"]; e["opn"] = min(e["opn"], m.get("open") or 1e18)
for f in fulls:
    cnt = collections.Counter(m["event"] for m in f["markets"] if m.get("series") in SER)
    for (s, e), v in ev.items():
        if cnt.get(e):
            if v["n0"] == 0: v["n0"] = cnt[e]
            v["nmax"] = max(v["nmax"], cnt[e])
for (s, e), v in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0][0])):
    if v["close"] >= U(2026, 12, 27, 0):
        print(f"   {s:10s} {e[2:]:24s} close {hh(v['close'])}  listed (market 'open') {hh(v['opn'])}  first frame {hh(v['first'])}  last {hh(v['last'])}  eligible until {hh(v['close']-12*3600)}  rungs recorded first/max {v['n0']}/{v['nmax']}")

uni = json.load(open(D / "cache" / "universe_ids.json"))
cnt = collections.Counter(i[:-0 or None].rsplit("-T", 1)[0] for i in uni["ids"] if i.split(":")[1].split("-")[0] in SER)
print(f"   rungs LISTED per event in data/cache/universe_ids.json (ts {hh(uni['ts'])}; all listed ids, not just recorded): " + ", ".join(f"{k[2:]}={v}" for k, v in sorted(cnt.items()) if k[2:].split('-')[1] >= "26DEC28"))

# ---------------------------------------------------------------- 4. carried-forward 2-min wants and no-ladder blindness
print("\n== 4. WANTS PER 2-MIN TICK (book = last full frame <= tick: INFERENCE between frames; perp gate exact)")
def last_full(ts):
    i = bisect.bisect_right(full_ts, ts) - 1
    return full_ts[i] if i >= 0 else None
print("   series    day   ticks gate-open  gate&room&book-offers-a-want  mean wants(orders)  | ticks with no rung passing spread+band (ignoring gate) | ticks with NO rung >12h to close (min_hours)")
for day, (a, b) in DAYS.items():
    tk = [t for t in ticks if a <= t < b]
    for ser in SER:
        go = gw = 0; wsum = 0; nobook = 0; nowin = 0
        for t in tk:
            lf = last_full(t); o = BF.get((ser, lf))
            if o is None: continue
            if o["both"] == 0: nobook += 1
            if o["window"] == 0: nowin += 1
            if state[(ser, t)]["gate"]:
                go += 1
                if o["posts"]: gw += 1; wsum += o["posts"]
        print(f"   {ser:10s}{day}{len(tk):6d}{go:8d}{gw:14d} ({100*gw/len(tk):4.1f}% of ticks){wsum/max(gw,1):12.1f}      | {nobook:4d} ({100*nobook/len(tk):4.1f}%) | {nowin:4d} ({100*nowin/len(tk):4.1f}%)")

# ---------------------------------------------------------------- 5. validate the replica against the buy fills
print("\n== 5. REPLICA vs ACTUAL BUY FILLS (replica window starts 12-26 12:00Z; earlier fills n/a)")
print("   gate = replica gate at the tick of posted_ts (when recorded) ; in-want = filled token in replica wants at the full frame before / after the post")
nb = ng = nin = nboth = nrep = 0
def tick_at(ts): return max((t for t in ticks if t <= ts), default=None)
def frame_wants(ts):
    i = bisect.bisect_right(full_ts, ts) - 1
    return [full_ts[k] for k in (i, i + 1) if 0 <= k < len(full_ts)]
for r in fills:
    if r["side"] != "buy": continue
    if r["ts"] < T_WARM + 3600:
        print(f"   {hh(r['ts'])} {r['inst'][2:]:34s} n/a (before replica start)"); continue
    pts = r.get("posted_ts") or r["ts"]
    ser = ser_of(r["inst"]); tk = tick_at(round(pts)); stt = state[(ser, tk)]
    fr2 = frame_wants(round(pts)); ins = [r["inst"] in BF[(ser, t)]["wants"] for t in fr2]
    nrep += 1; ng += stt["gate"]; nin += any(ins); nboth += stt["gate"] and any(ins)
    print(f"   {hh(r['ts'])} oid {r.get('oid')} {r['inst'][2:]:34s} {r['qty']:>3} @{r['px']:.2f} post {hh(pts)} gate={stt['gate']} st={stt['st']} fl={stt['fl']} in-want(frames {','.join(hh(t)[6:11] for t in fr2)})={ins}")
print(f"   buy fills in replica window {nrep}; gate open at post tick {ng}; token in replica wants at a neighbouring full frame {nin}; both {nboth}")

# ---------------------------------------------------------------- 6. orders posted (ledger) and resting order-ticks (replica), A vs B
print("\n== 6. ORDERS POSTED (ledger: acct['oid'] counts ACCEPTED orders incl. re-posts after a price change or expiry; fills carry oid+posted_ts) and RESTING order-ticks (replica)")
oidpts = sorted({(r["posted_ts"], r["oid"]) for r in fills if r["side"] == "buy" and r.get("oid") and r.get("posted_ts")})
tA0, oA0 = oidpts[0]
lastA = [r for r in fills if r["side"] == "buy" and r.get("oid") and r["ts"] < U(2026, 12, 28, 5)][-1]   # the 12-28 03:59:33 fill
tA1, oA1 = lastA["ts"], lastA["oid"]
tN, oN = ticks[-1], acct["oid"]
print(f"   oid {oA0} at {hh(tA0)}; oid {oA1} (post {hh(lastA['posted_ts'])}, last fill before the gap, filled {hh(tA1)}); oid {oidpts[-1][1]} at {hh(oidpts[-1][0])} (the one fill since); oid {oN} now ({hh(tN)})")
hA, hB = (tA1 - tA0) / 3600, (tN - tA1) / 3600
nfA = sum(1 for r in fills if r["side"] == "buy" and r.get("oid") and oA0 <= r["oid"] <= oA1)
nfB = sum(1 for r in fills if r["side"] == "buy" and r.get("oid") and r["oid"] > oA1)
print(f"   window A {hh(tA0)}..{hh(tA1)} = {hA:.1f} h: {oA1-oA0} orders accepted = {(oA1-oA0)/hA:.1f}/h ; buy-fill rows {nfA} (0.{int(1000*nfA/(oA1-oA0)):03d} per order)")
print(f"   window B {hh(tA1)}..{hh(tN)} = {hB:.1f} h: {oN-oA1} orders accepted = {(oN-oA1)/hB:.1f}/h ; buy-fill rows {nfB} (0.{int(1000*nfB/(oN-oA1)):03d} per order)")
print("   replica: perp gate exact; book = last full frame (30-min) carried forward (INFERENCE). 'order-ticks' = sum over gate-open 2-min ticks of orders the bot would hold resting.")
tot = {}
for name, (a, b) in {"A": (tA0, tA1), "B": (tA1, tN)}.items():
    tk = [t for t in ticks if a < t <= b]
    print(f"   -- window {name} ({len(tk)} ticks)")
    for ser in SER:
        go = gw = ot = 0
        for t in tk:
            lf = last_full(t); o = BF.get((ser, lf))
            if state[(ser, t)]["gate"]:
                go += 1
                if o and o["posts"]: gw += 1; ot += o["posts"]
        nf = sum(1 for r in fills if r["side"] == "buy" and ser_of(r["inst"]) == ser and r.get("oid") and ((oA0 <= r["oid"] <= oA1) if name == "A" else r["oid"] > oA1))
        tot[(name, ser)] = (go, gw, ot, nf, len(tk))
        print(f"      {ser:10s} gate-open ticks {go:4d} ({100*go/len(tk):4.1f}%)  ticks with a want {gw:4d}  order-ticks {ot:5d}  per tick {ot/len(tk):4.2f}   buy-fill rows {nf:2d}")
    print(f"      TOTAL order-ticks {sum(tot[(name,s)][2] for s in SER)}  per tick {sum(tot[(name,s)][2] for s in SER)/len(tk):.2f}  fills {sum(tot[(name,s)][3] for s in SER)}")
expB = sum(tot[("A", s)][3] * tot[("B", s)][2] / max(tot[("A", s)][2], 1) for s in SER)
print(f"   fills expected in B if each series kept its window-A fills per order-tick: {expB:.2f} (series-by-series scaling; INFERENCE, tiny counts); observed {nfB}")
pois = lambda k, mu: sum(math.exp(-mu) * mu ** i / math.factorial(i) for i in range(k + 1))
print(f"   Poisson P(<= {nfB} | mean {expB:.2f}) = {pois(nfB, expB):.2f}")
print(f"   if instead the fill rate per ACCEPTED order of window A held: expected {(oN-oA1)*nfA/(oA1-oA0):.1f} in B, P(<= {nfB}) = {pois(nfB,(oN-oA1)*nfA/(oA1-oA0)):.4f} (orders are not independent; shown only to bound)")

# ---------------------------------------------------------------- 7. prints that would hit bid+1 tick on a filter-passing rung
print("\n== 7. TAKER PRINTS reaching a bid+1tick quote (episodes: prints on the ~200 recorded markets; a print hits a buy of token X if the taker bought the other side at <= our limit)")
print("   candidate rung = at the last full frame <= print: close>12h at print time, spread>=4 ticks, mid .05-.95. cols: prints on series' ladders | hit a candidate rung's bid+1 | ... and top-2 of its event and ladder_cap room >= 20 | ... and perp gate open at that tick")
prints = collections.defaultdict(list)
for p in sorted(glob.glob("data/episodes/2026-12-2[6-9]/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for ln in f:
            sj = json.loads(ln)
            for tr in sj.get("trades", []):
                prints[tr["t"]].append((tr["ts"], tr["yp"], tr["n"], tr["side"]))
fr_by_ts = {round(f["ts"]): f for f in fulls}
def top2(f, ser, mid_id):
    ms = [m for m in f["markets"] if m.get("series") == ser and m.get("yb") is not None and m.get("ya") is not None and m.get("nb") is not None
          and m.get("close") and (m["close"] - f["ts"]) > P["min_hours"] * 3600.0]
    byev = collections.defaultdict(list)
    for m in ms:
        tk = float(m.get("tick") or 0.01); mid = (m["yb"] + m["ya"]) / 2.0
        if round((m["ya"] - m["yb"]) / tk) >= P["min_spread_ticks"] and P["p_lo"] <= mid <= P["p_hi"]:
            byev[m["event"]].append(m)
    out = set()
    for e, l in byev.items():
        l.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5)); out |= {m["id"] for m in l[:P["rungs"]]}
    return out
agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0, 0]); ex = []
for t, lst in prints.items():
    ser = t.split("-")[0]
    if ser not in SER: continue
    mid_id = "K:" + t
    for ts, yp, n, side in lst:
        w = "A" if tA0 <= ts <= tA1 else ("B" if tA1 < ts <= tN else None)
        if w is None: continue
        a = agg[(w, ser)]; a[0] += 1; a[1] += n
        lf = last_full(round(ts))
        if lf is None: continue
        f = fr_by_ts[lf]
        m = next((x for x in f["markets"] if x["id"] == mid_id), None)
        if not m or m.get("yb") is None or m.get("ya") is None or m.get("nb") is None: continue
        if (m["close"] - ts) <= P["min_hours"] * 3600.0: continue
        tk = float(m.get("tick") or 0.01); mid = (m["yb"] + m["ya"]) / 2.0
        if not (round((m["ya"] - m["yb"]) / tk) >= P["min_spread_ticks"] and P["p_lo"] <= mid <= P["p_hi"]): continue
        for bs in ("Y", "N"):
            L = round((m["yb"] if bs == "Y" else m["nb"]) + tk, 4)
            px = yp if bs == "Y" else round(1 - yp, 6)
            if side == ("no" if bs == "Y" else "yes") and px <= L + 1e-9:
                a[2] += 1; a[3] += n
                if mid_id in top2(f, ser, mid_id) and P["ladder_cap"] - held(ser, ts) >= 2 * P["lots"]:
                    a[4] += 1; a[5] += n
                    tkk = tick_at(round(ts))
                    if tkk and state[(ser, tkk)]["gate"]:
                        a[6] += 1; a[7] += n; ex.append((w, ts, f"{t}:{bs}", L, px, n))
print("   win series     prints  contracts | cand-hit prints  contracts | top-2 prints contracts | gate-open prints contracts")
for w in "AB":
    for ser in SER:
        a = agg[(w, ser)]
        print(f"   {w}   {ser:10s}{a[0]:7d}{a[1]:10.0f} |{a[2]:9d}{a[3]:11.0f} |{a[4]:9d}{a[5]:10.0f} |{a[6]:9d}{a[7]:10.0f}")
print("   gate-open top-2 hits (window, ts, token, our limit, print px in token, contracts):")
for x in sorted(ex): print("     ", x[0], hh(x[1]), x[2], f"L={x[3]:.2f} px={x[4]:.2f} n={x[5]}")
