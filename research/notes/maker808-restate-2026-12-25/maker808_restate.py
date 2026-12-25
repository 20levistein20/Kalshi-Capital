"""MAKER-808 restated at the delivered perp-maker fee (5.0 bps tier 0; taker 12 bps). Read-only.
Run from repo root:  python3 -I research/notes/maker808-restate-2026-12-25/maker808_restate.py
Inputs
  data/meta/perp_tape.json            live 24 h tape, 2026-12-24 09:26Z .. 12-25 09:25Z      rows [ts,bid,ask,last,ref]
  research/notes/basismr_305_tape_merged.json.gz   12-19 23:36Z .. 12-23 14:46Z (built by basismr_305_merge_tape.py from
                                       meta/perp_tape.json at 43 commits of the data branch; I checked it agrees row for row
                                       with spreadmr-206 and overreact-817 tapes on every overlapping ts, and below with the live tape)
  data/meta/perp_bars.json            30-min bars, [slot, mid, ref, spread, open]; the open flag is used, 12-19 23:30Z .. 12-25 09:00Z
  config/fund.json                    fees
GAP: no tape exists for 2026-12-23 14:46Z .. 12-24 09:26Z (the data branch is one squashed commit; the 12-23..24 24 h window
     was never saved). Intervals never span it (gap rule below).
Protocol (fixed before looking at any cell; MAKER-808's, extended)
  rows thinned to >= 110 s spacing (the tape has bursts 34-40 s apart); quote row i, row i+1 = next kept row, interval must be <= 300 s.
  Quote: post-only bid at bid_i / offer at ask_i, decided on row i only. Quote row and next row must be flagged open in bars.
  THROUGH fill (certain whatever the queue; the engine's rule): bid: ask_{i+1} <= px or last_{i+1} < px; offer: mirror.
  gross markout (bps, long from px, mid-to-mid, side-signed) at horizon h: mid of the kept row nearest ts_i + h (|diff| <= 90 s,
     must be open) minus px, over px.  Two clocks: A = h after the quote row i (MAKER-808's; h = 2 min is the detection row),
     B = h after the detection row i+1 (the fill is certain by then, so B is drift after the fill with no fill-selection move).
  net one-way = gross - 5.  Round trips (primary reading): maker exit at the touch at the horizon, assumed to fill at mid
     (zero spread capture, zero adverse selection: an upper bound) = gross - 10;  taker exit = gross - 5 - 12 - half spread at
     the exit row.
  session: 'liquid' = quote row 13:00-20:59Z (08:00-15:59 ET, US energy/metals session), 'thin' = every other OPEN hour. Fixed a priori
     (no definition of "thin" exists in the repo). Closed rows are dropped.
  spread bucket (quote-time quoted spread, bps of mid): <3, 3-6, 6-10, >10 (MAKER-808's).
  independence: cluster = (perp, UTC date). A perp-day counts in a cell only with >= 5 filled quotes that have a valid markout.
     cell estimate used for the break-even test = mean of perp-day means (equal weight), SE = sd of perp-day means / sqrt(days).
"""
import json, gzip, os, math, statistics as st, datetime as dt, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../../..")
cfg = json.load(open("config/fund.json"))["perps"]["fees"]
TK, MK = cfg["taker_bps"], cfg["maker_bps"]
print(f"fees from config/fund.json: taker {TK} bps, maker {MK} bps")
assert MK == 5.0 and TK == 12.0
live = json.load(open("data/meta/perp_tape.json")); live = {k: v for k, v in live.items() if not k.startswith("_")}
old = json.load(gzip.open("research/notes/basismr_305_tape_merged.json.gz", "rt"))
bars = json.load(open("data/meta/perp_bars.json"))
OPEN = {t: {int(b[0]): int(b[4]) for b in v} for t, v in bars.items()}
UTC = dt.timezone.utc
def day(ts): return dt.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d")
def hour(ts): return dt.datetime.fromtimestamp(ts, UTC).hour

tape = {}
for t in sorted(live):
    m = {r[0]: r for r in old[t]}
    ov = [r for r in live[t] if r[0] in m]
    assert all(m[r[0]] == r for r in ov), "live/merged disagree"
    for r in live[t]: m[r[0]] = r
    rows = [m[k] for k in sorted(m)]
    kept = []
    for r in rows:
        if r[1] is None or r[2] is None or r[2] <= r[1]: continue   # one-sided / crossed rows cannot be quoted against
        if kept and r[0] - kept[-1][0] < 110: continue
        kept.append(r)
    tape[t] = kept
print("tape per perp (kept rows): " + ", ".join(f"{t[2:-4] if t.endswith('PERP') else t[2:-6]} {len(v)}" for t, v in tape.items()))
k0 = next(iter(tape)); print("coverage", day(tape[k0][0][0]), "->", dt.datetime.fromtimestamp(tape[k0][-1][0], UTC).strftime("%Y-%m-%d %H:%MZ"))

def is_open(t, ts): return OPEN[t].get(int(ts // 1800) * 1800, None) == 1
def mid(r): return (r[1] + r[2]) / 2
HZ = [2, 4, 6, 10, 16, 30, 60]       # minutes
HZ_REP = [2, 6, 16, 30, 60]
BK = ["<3", "3-6", "6-10", ">10"]
def bucket(sp): return "<3" if sp < 3 else "3-6" if sp < 6 else "6-10" if sp < 10 else ">10"

# ---------- build the observation table (one row per through-filled quote) ----------
obs = []     # dict(perp, day, sess, bk, side, hs_q, g{clock:{h:(gross, exit_half_spread)}})
nq = {}      # quotes per perp (both sides), per (perp) and per day for fill rates
fillwin = {}  # static-quote fill probability within N rows
for t, r in tape.items():
    ts_list = [x[0] for x in r]
    import bisect
    def nearest(target):
        j = bisect.bisect_left(ts_list, target)
        best = None
        for jj in (j - 1, j):
            if 0 <= jj < len(r) and abs(ts_list[jj] - target) <= 90 and is_open(t, ts_list[jj]):
                if best is None or abs(ts_list[jj] - target) < abs(ts_list[best] - target): best = jj
        return best
    for i in range(len(r) - 1):
        a, n = r[i], r[i + 1]
        if n[0] - a[0] > 300: continue
        if not (is_open(t, a[0]) and is_open(t, n[0])): continue
        sp = (a[2] - a[1]) / mid(a) * 1e4
        sess = "liquid" if 13 <= hour(a[0]) < 21 else "thin"
        for side in (1, -1):
            px = a[1] if side == 1 else a[2]
            nq[(t, day(a[0]))] = nq.get((t, day(a[0])), 0) + 1
            thr = (n[2] <= px or (n[3] is not None and n[3] < px)) if side == 1 else (n[1] >= px or (n[3] is not None and n[3] > px))
            if not thr: continue
            rec = dict(perp=t, day=day(a[0]), sess=sess, bk=bucket(sp), side=side, hs=sp / 2, g={"A": {}, "B": {}})
            for clock, base in (("A", a[0]), ("B", n[0])):
                for h in HZ:
                    if clock == "B" and h == 2 and False: pass
                    j = nearest(base + h * 60)
                    if j is None: continue
                    x = r[j]
                    gross = side * (mid(x) - px) / px * 1e4
                    rec["g"][clock][h] = (gross, (x[2] - x[1]) / mid(x) * 1e4 / 2)
            obs.append(rec)
print(f"quote-intervals {sum(nq.values())} (both sides), through-fills {len(obs)}")

def fee_net(g, hsx, mode):
    if mode == "gross": return g
    if mode == "net1": return g - MK                       # one-way maker fee only
    if mode == "rt_mm": return g - 2 * MK                  # maker exit at mid (upper bound)
    if mode == "rt_mt": return g - MK - TK - hsx           # maker exit... taker exit: crosses half spread + 12 bps
def cellstats(sel, clock, h, mode="gross", minfills=5):
    """returns dict n fills, pooled mean, perp-days, distinct dates, day-weighted mean, se, t"""
    byday = {}
    for o in sel:
        v = o["g"][clock].get(h)
        if v is None: continue
        byday.setdefault((o["perp"], o["day"]), []).append(fee_net(v[0], v[1], mode))
    allv = [x for v in byday.values() for x in v]
    days = {k: v for k, v in byday.items() if len(v) >= minfills}
    dm = [sum(v) / len(v) for v in days.values()]
    nd = len(dm)
    mean_d = sum(dm) / nd if nd else float("nan")
    se = (st.stdev(dm) / math.sqrt(nd)) if nd >= 2 else float("nan")
    return dict(n=len(allv), pooled=(sum(allv) / len(allv)) if allv else float("nan"), pdays=nd,
                dates=len({k[1] for k in days}), dmean=mean_d, se=se, t=(mean_d / se if nd >= 2 and se > 0 else float("nan")),
                all_pdays=len(byday))
def f(x, w=7, d=2): return f"{x:{w}.{d}f}" if x == x else " " * (w - 3) + "nan"

PERPS = sorted(tape)
short = lambda t: t.replace("KX", "").replace("PERP", "").replace("FUTURE", "")

print("\n== 0. coverage: through-fill share and independent perp-days (fill rate; one quote per 2-min interval per side) ==")
print(f"{'perp':10}{'quotes':>8}{'thru':>7}{'thru%':>7}{'perp-days(>=5 fills)':>22}{'open-rows':>10}")
for t in PERPS:
    q = sum(v for (p, d), v in nq.items() if p == t); th = [o for o in obs if o["perp"] == t]
    pdays = len({o["day"] for o in th if sum(1 for x in th if x["day"] == o["day"]) >= 5})
    print(f"{short(t):10}{q:8}{len(th):7}{100*len(th)/q:7.1f}{pdays:22}{sum(1 for x in tape[t] if is_open(t, x[0])):10}")

print("\n== 1. POOLED over all 11 perps: gross markout and net (bps), by horizon, clock A (after quote row) and B (after detection row) ==")
print("   net1 = gross - 5 (one-way maker); rt_mm = gross - 10 (maker exit at mid, upper bound); rt_mt = gross - 5 - 12 - half spread at exit (taker exit)")
for clock in ("A", "B"):
    print(f" clock {clock}")
    print(f"  {'h(min)':>6}{'n':>7}{'pdays':>6}{'dates':>6}{'gross':>8}{'dayw':>8}{'se':>6}{'net1':>8}{'rt_mm':>8}{'rt_mt':>8}")
    for h in HZ:
        c = cellstats(obs, clock, h, "gross"); m1 = cellstats(obs, clock, h, "net1"); m2 = cellstats(obs, clock, h, "rt_mm"); m3 = cellstats(obs, clock, h, "rt_mt")
        print(f"  {h:6}{c['n']:7}{c['pdays']:6}{c['dates']:6}{f(c['pooled'],8)}{f(c['dmean'],8)}{f(c['se'],6)}{f(m1['pooled'],8)}{f(m2['pooled'],8)}{f(m3['pooled'],8)}")

CELLS = []   # for the break-even scan
def table(title, keyfun, keys, extra=None):
    print(f"\n== {title} ==")
    print("   per row, horizons 2/6/16/30/60 min after the quote row (clock A): pooled gross | perp-days. Net one-way = gross - 5.")
    hdr = f"  {'cell':16}{'fills':>6}{'hs_bps':>7}" + "".join(f"{('g'+str(h)):>8}{'d':>3}" for h in HZ_REP) + f"{'net1@30':>9}{'rtmm@30':>9}{'rtmt@30':>9}{'dates':>6}"
    print(hdr)
    for k in keys:
        sel = [o for o in obs if keyfun(o) == k]
        if not sel: continue
        line = f"  {str(k):16}{len(sel):6}{f(sum(o['hs'] for o in sel)/len(sel),7)}"
        for h in HZ_REP:
            c = cellstats(sel, "A", h)
            line += f"{f(c['pooled'],8)}{c['pdays']:3}"
        c30 = cellstats(sel, "A", 30)
        line += f"{f(cellstats(sel,'A',30,'net1')['pooled'],9)}{f(cellstats(sel,'A',30,'rt_mm')['pooled'],9)}{f(cellstats(sel,'A',30,'rt_mt')['pooled'],9)}{c30['dates']:6}"
        print(line)
table("2a. BY PERP", lambda o: short(o["perp"]), [short(t) for t in PERPS])
table("2b. BY SESSION (liquid 13-21Z vs thin = other open hours)", lambda o: o["sess"], ["liquid", "thin"])
table("2c. BY QUOTED-SPREAD BUCKET (bps of mid)", lambda o: o["bk"], BK)
table("2d. PERP x SESSION", lambda o: (short(o["perp"]), o["sess"]), [(short(t), s) for t in PERPS for s in ("liquid", "thin")])

# ---------- break-even scan: every perp x session x bucket cell, every horizon, both clocks ----------
print("\n== 3. BREAK-EVEN: one-way maker quote clears the 5 bps fee only if gross markout (mid-to-mid, from the quote price) >= 5 bps ==")
print("   round trip with maker exit at mid needs >= 10; with a taker exit needs >= 5 + 12 + exit half spread (about 17.5-20 bps).")
hits, tested, hits3 = [], 0, []
for t in PERPS:
    for s in ("liquid", "thin", None):
        for b in BK + [None]:
            sel = [o for o in obs if o["perp"] == t and (s is None or o["sess"] == s) and (b is None or o["bk"] == b)]
            if not sel: continue
            for clock in ("A", "B"):
                for h in HZ:
                    c = cellstats(sel, clock, h)
                    if c["n"] == 0: continue
                    tested += 1
                    if c["pooled"] >= MK or c["dmean"] >= MK:
                        hits.append((short(t), s or "all", b or "all", clock, h, c))
                        if c["pdays"] >= 3: hits3.append(hits[-1])
print(f"cells x horizons x clocks examined (perp x session x bucket, each also pooled over session / bucket): {tested}")
print(f"cells with pooled gross >= 5 or perp-day-weighted gross >= 5: {len(hits)};  of those with >= 3 independent perp-days (>=5 fills each): {len(hits3)}")
for h_ in hits3:
    p, s, b, clock, h, c = h_
    print(f"   {p:9}{s:7}{b:5} clock {clock} h {h:2}m  fills {c['n']:4}  perp-days {c['pdays']} dates {c['dates']}  pooled {c['pooled']:6.2f}  day-weighted {c['dmean']:6.2f}  se {c['se']:5.2f}  t {c['t']:5.2f}")
print("   (listed with fills >= 5 per perp-day; hits with < 3 perp-days are excluded from that list.)")
print("   hits with fewer than 3 perp-days:")
for h_ in hits:
    if h_ in hits3: continue
    p, s, b, clock, h, c = h_
    print(f"   {p:9}{s:7}{b:5} clock {clock} h {h:2}m  fills {c['n']:4}  perp-days {c['pdays']} (any fills: {c['all_pdays']})  pooled {c['pooled']:6.2f}")
# best cells overall at >=3 perp-days
best = []
for t in PERPS + [None]:
    for s in ("liquid", "thin", None):
        for b in BK + [None]:
            sel = [o for o in obs if (t is None or o["perp"] == t) and (s is None or o["sess"] == s) and (b is None or o["bk"] == b)]
            for clock in ("A", "B"):
                for h in HZ:
                    c = cellstats(sel, clock, h)
                    if c["pdays"] >= 3: best.append((c["dmean"], short(t) if t else "ALL", s or "all", b or "all", clock, h, c))
best.sort(key=lambda x: -x[0])
print("   ten highest perp-day-weighted gross cells with >= 3 perp-days (the multiplicity is the whole table, see n above):")
for dm, p, s, b, clock, h, c in best[:10]:
    print(f"   {p:9}{s:7}{b:5} clock {clock} h {h:2}m  fills {c['n']:5}  perp-days {c['pdays']:3} dates {c['dates']}  day-weighted {dm:6.2f} se {c['se']:5.2f} t {c['t']:5.2f} pooled {c['pooled']:6.2f}")

print("\n== 4. ROUND-TRIP COST per perp, bps of notional, measured against the mid at decision time (median OPEN-row quoted spread S, full tape) ==")
print(f"   taker RT = 2 x {TK:g} + S (buy at the ask, sell at the bid);  maker RT fees only = 2 x {MK:g} (both legs filled at mid: no spread paid, none captured);")
print(f"   maker-in / taker-out = {MK:g} + {TK:g} = {MK+TK:g} (entry at the bid gains S/2, the taker exit gives S/2 back: cancels at equal spreads);")
print(f"   entry-leg saving of a passive fill at the touch vs a taker entry = {TK-MK:g} + S (taker pays ask + {TK:g}, maker pays bid + {MK:g}), BEFORE adverse selection and non-fills.")
print(f"   measured: mean gross markout +30 min (clock A, through-filled quotes, from the fill price, incl. the spread captured) g30; effective one-way maker entry cost = {MK:g} - g30;")
print(f"   taker entry cost = {TK:g} + S/2 (unconditional drift taken as 0). Filled quotes only: a missed fill is not in g30 (see section 5).")
print(f"  {'perp':10}{'rows':>6}{'S_med':>7}{'S_p90':>7}{'takerRT':>9}{'makerRT':>9}{'mk-in/tk-out':>13}{'save_entry':>11}{'g30':>7}{'mkr_entry':>10}{'tkr_entry':>10}{'diff':>7}")
RT = {}
for t in PERPS:
    sp = sorted((x[2] - x[1]) / mid(x) * 1e4 for x in tape[t] if is_open(t, x[0]))
    med = st.median(sp); p90 = sp[int(.9 * len(sp))]
    g30 = cellstats([o for o in obs if o["perp"] == t], "A", 30)["pooled"]
    RT[t] = (len(sp), med, p90, 2 * TK + med, 2 * MK, MK + TK, TK - MK + med, g30, MK - g30, TK + med / 2)
    r_ = RT[t]
    print(f"  {short(t):10}{r_[0]:6}{r_[1]:7.2f}{r_[2]:7.1f}{r_[3]:9.1f}{r_[4]:9.1f}{r_[5]:13.1f}{r_[6]:11.1f}{r_[7]:7.2f}{r_[8]:10.1f}{r_[9]:10.1f}{r_[9]-r_[8]:7.1f}")

print("\n== 5. fill probability of a static post-only quote left at the quote-row touch (through-fill rule, no re-pegging; open rows only) ==")
print("   share of quotes (both sides) through-filled within the first interval / within 3 intervals (about 6 min) / within 15 intervals (about 30 min)")
fw = {}
for t, r in tape.items():
    for i in range(len(r) - 1):
        a = r[i]
        if not is_open(t, a[0]): continue
        for side in (1, -1):
            px = a[1] if side == 1 else a[2]
            res = []
            for N in (1, 3, 15):
                filled = False; ok = True
                for j in range(i + 1, i + 1 + N):
                    if j >= len(r) or r[j][0] - r[j - 1][0] > 300 or not is_open(t, r[j][0]): ok = False; break
                    n = r[j]
                    thr = (n[2] <= px or (n[3] is not None and n[3] < px)) if side == 1 else (n[1] >= px or (n[3] is not None and n[3] > px))
                    if thr: filled = True; break
                res.append(None if (not ok and not filled) else int(filled))
            for N, v in zip((1, 3, 15), res):
                if v is not None: fw.setdefault((t, N), []).append(v)
print(f"  {'perp':10}" + "".join(f"{('<=' + str(2*N) + 'min'):>10}" for N in (1, 3, 15)))
for t in PERPS:
    print(f"  {short(t):10}" + "".join(f"{100*sum(fw[(t,N)])/len(fw[(t,N)]):10.1f}" for N in (1, 3, 15)))
json.dump({"n_obs": len(obs), "fees": {"taker": TK, "maker": MK}, "rt": {short(k): v for k, v in RT.items()}}, open("research/notes/maker808-restate-2026-12-25/summary.json", "w"), indent=1)

# ---------- 6. multiplicity bookkeeping and the one candidate cell ----------
print("\n== 6. bookkeeping for the break-even scan ==")
seen3 = set(); tot3 = 0; cells3 = set(); hitcells = set()
for t in PERPS + [None]:
    for s in ("liquid", "thin", None):
        for b in BK + [None]:
            sel = [o for o in obs if (t is None or o["perp"] == t) and (s is None or o["sess"] == s) and (b is None or o["bk"] == b)]
            for clock in ("A", "B"):
                for h in HZ:
                    c = cellstats(sel, clock, h)
                    if c["pdays"] >= 3:
                        tot3 += 1; cells3.add((t, s, b))
                        if c["dmean"] >= MK or c["pooled"] >= MK: hitcells.add((short(t) if t else "ALL", s or "all", b or "all"))
print(f"cell x horizon x clock combinations with >= 3 perp-days (all-perp pooled rows included): {tot3} over {len(cells3)} distinct cells")
print(f"distinct cells with a >= 5 bps hit (pooled or day-weighted) at any horizon/clock: {len(hitcells)}: {sorted(hitcells)}")
mx = max(((cellstats([o for o in obs if (t is None or o['perp']==t) and (s is None or o['sess']==s) and (b is None or o['bk']==b)], cl, h)['dmean'], t, s, b, cl, h)
          for t in PERPS + [None] for s in ("liquid", "thin", None) for b in BK + [None] for cl in ("A", "B") for h in HZ
          if cellstats([o for o in obs if (t is None or o['perp']==t) and (s is None or o['sess']==s) and (b is None or o['bk']==b)], cl, h)['pdays'] >= 3), key=lambda x: x[0])
print(f"largest day-weighted gross over all those combinations: {mx[0]:.2f} bps ({short(mx[1]) if mx[1] else 'ALL'} {mx[2] or 'all'} {mx[3] or 'all'} clock {mx[4]} h {mx[5]}): a maker-exit-at-mid round trip needs 10, a taker exit about 17-20")

print("\n== 7. the one cell with pooled gross >= 5 and >= 3 perp-days: DIESEL, thin hours, quoted spread > 10 bps ==")
sel = [o for o in obs if o["perp"] == "KXDIESELFUTURE" and o["sess"] == "thin" and o["bk"] == ">10"]
print(f"  fills {len(sel)}; by day, clock A, gross at 2/6/30/60 min (fills with valid markout):")
for d_ in sorted({o["day"] for o in sel}):
    s2 = [o for o in sel if o["day"] == d_]
    line = f"   {d_}  fills {len(s2):3} half-spread {sum(o['hs'] for o in s2)/len(s2):5.1f}"
    for h in (2, 6, 30, 60):
        v = [o["g"]["A"][h][0] for o in s2 if h in o["g"]["A"]]
        line += f"   g{h} {(sum(v)/len(v) if v else float('nan')):7.2f} (n {len(v)})"
    print(line)
import collections

print("\n== 8. all-perp pooled gross at 30 min (clock A) by UTC date: is the sign stable across days? ==")
for d_ in sorted({o["day"] for o in obs}):
    s2 = [o for o in obs if o["day"] == d_]; v = [o["g"]["A"][30][0] for o in s2 if 30 in o["g"]["A"]]
    nperp = len({o["perp"] for o in s2})
    print(f"   {d_}  fills {len(s2):5}  valid {len(v):5}  perps {nperp:2}  mean gross@30m {sum(v)/len(v):6.2f}")
print("\n== 9. composition of the > 10 bps bucket (fills by perp) ==")
cn = collections.Counter(short(o["perp"]) for o in obs if o["bk"] == ">10")
print("   " + ", ".join(f"{k} {v}" for k, v in cn.most_common()))
