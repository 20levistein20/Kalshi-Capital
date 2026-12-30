"""P7 KXSPRLVL history study, parts (2) ladder-implied centre vs persistence and (3) hypothetical taker trade.
Deterministic, stdlib, read-only. Usage: python3 p7_spr_hist_ladder.py [csv|bracket]
Pre-registration: research/notes/p7-spr-history-2026-12-30.md. History frames are HOURLY CLOSING quotes, sizes 0."""
import statistics as st
import sys
from collections import defaultdict
import p7_spr_hist_lib as lib

fill = sys.argv[1] if len(sys.argv) > 1 else "csv"
print(f"== P7 SPR history, ladder vs persistence and taker test, print fill = {fill} ==")
lib.check_prereg()
S = lib.Study(fill=fill)
Qidx = {e: S.idx[S.we_of[e]] for e in S.events_q}
print("first quoted close day used:", lib.utc(min(S.close[e] for e in S.events_q)), "| weeks", len(S.events_q))

# ---------------------------------------------------------------- per (week, horizon) snapshot
snap = {}
for h in lib.HORIZONS:
    for e in S.events_q:
        fr = S.frame_at(e, h)
        if fr is None:
            continue
        ts, src, rungs = fr
        i = Qidx[e]
        m = S.last_known(i, ts)
        k = i - m
        rq = S.rung_quotes(rungs)
        two = sorted((fl, v["q"]) for fl, v in rq.items() if v["kind"] == "two")
        anyask = sorted((fl, v["ya"]) for fl, v in rq.items() if v["ya"] is not None)
        c_mid = lib.crossing(two)
        c_ask = lib.crossing(anyask)
        c_env = lib.crossing(lib.envelope(anyask))
        kb, ka, c_brk = lib.bound_bracket(rq)
        mid_rng = [(fl, q) for fl, q in two if 0.10 <= q <= 0.90]
        fit = lib.fit_normal(two) if len(mid_rng) >= 2 else None
        snap[(e, h)] = dict(ts=ts, src=src, i=i, m=m, k=k, rq=rq, two=two, anyask=anyask, c_mid=c_mid, c_ask=c_ask,
                            c_env=c_env, fit=fit, kb=kb, ka=ka, c_brk=c_brk, nr=len(rq), n2=len(two),
                            nask=sum(v["kind"] == "ask" for v in rq.values()),
                            nbid=sum(v["kind"] == "bid" for v in rq.values()))

print("\n-- availability (weeks with a frame <=3 h before the horizon; rungs quoted per frame) ------------------")
print("  h   weeks  rungs/frame  two-sided/frame  ask-only  bid-only | C_mid  C_ask(prereg)  C_ask_env(added)  fit(sd ident.)  C_brk(added) | recorded(size) frames")
for h in lib.HORIZONS:
    sn = [v for (e, hh), v in snap.items() if hh == h]
    if not sn:
        print(f"  {h:3d}  0")
        continue
    print(f"  {h:3d}  {len(sn):4d}   {st.mean(v['nr'] for v in sn):6.2f}      {st.mean(v['n2'] for v in sn):6.2f}"
          f"        {st.mean(v['nask'] for v in sn):6.2f}   {st.mean(v['nbid'] for v in sn):6.2f}   |"
          f" {sum(v['c_mid'] is not None for v in sn):3d}   {sum(v['c_ask'] is not None for v in sn):3d}"
          f"            {sum(v['c_env'] is not None for v in sn):3d}              {sum(v['fit'] is not None for v in sn):3d}"
          f"          {sum(v['c_brk'] is not None for v in sn):3d}   | {sum(v['src']=='rec' for v in sn)}")

print("\n-- bound bracket (Kb < median <= Ka) coverage: weeks with a lower bound Kb, with an upper bound Ka, both, and the print inside (Kb, Ka] ------")
for h in lib.HORIZONS:
    sn = [(e, v) for (e, hh), v in snap.items() if hh == h]
    lo = [x for x in sn if x[1]["kb"] is not None]
    up = [x for x in sn if x[1]["ka"] is not None]
    both = [x for x in sn if x[1]["kb"] is not None and x[1]["ka"] is not None and x[1]["ka"] > x[1]["kb"]]
    incons = [x for x in sn if x[1]["kb"] is not None and x[1]["ka"] is not None and x[1]["ka"] <= x[1]["kb"]]
    ins = [x for x in both if x[1]["kb"] < S.L[x[1]["i"]] <= x[1]["ka"]]
    pl = [x for x in lo if S.L[x[1]["i"]] > x[1]["kb"]]
    pu = [x for x in up if S.L[x[1]["i"]] <= x[1]["ka"]]
    print(f"  h={h:3d}: weeks {len(sn):2d}; Kb exists {len(lo):2d} (print above Kb in {len(pl):2d}); Ka exists {len(up):2d} (print <= Ka in {len(pu):2d}); "
          f"both {len(both):2d} (print inside in {len(ins):2d}); inconsistent (Ka<=Kb) {len(incons)}")
print("\n-- ladder centre vs the print, weeks where the centre exists (error = print - centre) -----------------")
print("  h  week    k  print   L_hat(R1)  C_mid   C_ask  C_ask_env  C_brk(Kb,Ka)       fit(mu,sd)      rung quotes (K:yb/ya)")
for h in lib.HORIZONS:
    for e in S.events_q:
        v = snap.get((e, h))
        if not v or (v["c_mid"] is None and v["c_ask"] is None and v["c_env"] is None and v["c_brk"] is None):
            continue
        L = S.L[v["i"]]
        f = S.fc("R1", v["m"], v["k"])
        fx = lambda x: "   -  " if x is None else f"{x:6.2f}"
        fitx = "-" if v["fit"] is None else f"({v['fit'][0]:.2f},{v['fit'][1]:.2f})"
        rs = " ".join(f"{int(fl)}:{(r['yb'] if r['yb'] is not None else 0):.2f}/{(r['ya'] if r['ya'] is not None else 0):.2f}"
                      for fl, r in v["rq"].items())
        print(f"  {h:3d} {e[-7:]} {v['k']} {L:7.2f} {f:8.2f} {fx(v['c_mid'])} {fx(v['c_ask'])} {fx(v['c_env'])}  {fx(v['c_brk'])}({v['kb']},{v['ka']})  {fitx:11s}  {rs}")

print("\n-- PAIRED comparison: persistence rules vs ladder centre on the same weeks and print ---------------")
for cname in ("c_mid", "c_ask", "c_env", "c_brk"):
    print(f" centre = {cname}:")
    for h in lib.HORIZONS:
        wk = [(e, v) for (e, hh), v in snap.items() if hh == h and v[cname] is not None]
        wk.sort(key=lambda x: lib.event_date(x[0]))
        if not wk:
            print(f"  h={h:3d}: n=0 paired weeks (not measurable)")
            continue
        el = [S.L[v["i"]] - v[cname] for e, v in wk]
        print(f"  h={h:3d} ladder  : {lib.sstat(el)}")
        for r in lib.RULES:
            er = [S.err(r, v["i"], v["k"]) for e, v in wk]
            print(f"        {r}     : {lib.sstat([x for x in er if x is not None])}")
print(" implied sd where identified (>=2 two-sided rungs in [0.10,0.90]); rule error sd at the same weeks:")
nfit = 0
for (e, h), v in sorted(snap.items(), key=lambda kv: (kv[0][1], lib.event_date(kv[0][0]))):
    if v["fit"] is not None:
        nfit += 1
        print(f"  h={h} {e[-7:]}: fit mu {v['fit'][0]:.2f} sd {v['fit'][1]:.2f} rmse {v['fit'][2]:.3f}; print {S.L[v['i']]:.2f}; "
              f"R1 L_hat {S.fc('R1', v['m'], v['k']):.2f}")
if nfit == 0:
    print("  none identified: the ladder's implied sd is NOT measurable on this data")

# ---------------------------------------------------------------- Brier on two-sided rungs
print("\n-- rung-level Brier, two-sided rungs only (mid is a probability there); model R1/R2/R3 with walk-forward s ---")
print("  h   n_rungs weeks | Brier mid   R1      R2      R3    | mid-only rungs where mid in (0.05,0.95): n, Brier mid / R1")
for h in lib.HORIZONS:
    rows = []
    for e in S.events_q:
        v = snap.get((e, h))
        if not v:
            continue
        for fl, q in v["two"]:
            if fl in S.res[e]:
                rows.append((e, fl, q, S.res[e][fl], v))
    if not rows:
        print(f"  {h:3d}  0")
        continue
    def mp(rule, v, fl):
        f = S.fc(rule, v["m"], v["k"])
        s = S.sd_known(rule, v["m"], v["k"])
        return 1.0 - lib.phi((fl - f) / s)
    bm = sum((q - y) ** 2 for _, _, q, y, _ in rows) / len(rows)
    br = [sum((mp(r, v, fl) - y) ** 2 for _, fl, q, y, v in rows) / len(rows) for r in lib.RULES]
    mid_sub = [(e, fl, q, y, v) for e, fl, q, y, v in rows if 0.05 < q < 0.95]
    sub = ""
    if mid_sub:
        sub = (f"{len(mid_sub)}, {sum((q-y)**2 for _,_,q,y,_ in mid_sub)/len(mid_sub):.4f} / "
               f"{sum((mp('R1',v,fl)-y)**2 for _,fl,q,y,v in mid_sub)/len(mid_sub):.4f}")
    print(f"  {h:3d}  {len(rows):5d}  {len({r[0] for r in rows}):3d}  | {bm:.4f}   {br[0]:.4f}  {br[1]:.4f}  {br[2]:.4f}  | {sub}")

# ---------------------------------------------------------------- trading test
def trade_candidates(e, v, rule):
    f = S.fc(rule, v["m"], v["k"])
    s = S.sd_known(rule, v["m"], v["k"])
    out = []
    for fl, r in v["rq"].items():
        if fl not in S.res[e]:
            continue
        p_yes = 1.0 - lib.phi((fl - f) / s)
        y = S.res[e][fl]
        if r["ya"] is not None:
            px = r["ya"]
            edge = p_yes - px - lib.fee(px)
            out.append(dict(edge=edge, side="yes", K=fl, px=px, p=p_yes, win=y, size=r["yas"]))
        if r["yb"] is not None:
            px = 1.0 - r["yb"]
            edge = (1.0 - p_yes) - px - lib.fee(px)
            out.append(dict(edge=edge, side="no", K=fl, px=px, p=1.0 - p_yes, win=1 - y, size=r["ybs"]))
    return out


def band(px):
    return "01-10" if px < 0.10 else "10-50" if px < 0.50 else "50-90" if px < 0.90 else "90-99"


bets = {}
trig_counts = {}
for rule in lib.RULES:
    for h in lib.HORIZONS:
        lst = []
        ntrig = 0
        for e in S.events_q:
            v = snap.get((e, h))
            if not v or S.fc(rule, v["m"], v["k"]) is None:
                continue
            c = trade_candidates(e, v, rule)
            trig = [x for x in c if x["edge"] > lib.EDGE_MIN]
            ntrig += len(trig)
            if trig:
                b = sorted(trig, key=lambda x: (-x["edge"], x["K"], x["side"] != "yes"))[0]
                b = dict(b, e=e, net=b["win"] - b["px"] - lib.fee(b["px"]), nrung=len(trig), src=v["src"])
                lst.append(b)
        bets[(rule, h)] = lst
        trig_counts[(rule, h)] = (sum(1 for e in S.events_q if (e, h) in snap), ntrig)


def summarize(xs):
    n = len(xs)
    if n == 0:
        return None
    mean = sum(xs) / n
    sd = st.stdev(xs) if n > 1 else float("nan")
    t = mean / (sd / n ** 0.5) if n > 1 and sd > 0 else float("nan")
    return n, mean, sd, t


def verdict(lst):
    n = len(lst)
    xs = [b["net"] for b in lst]
    if n < 8:
        return f"unproven (n={n} weeks < 8)"
    mean = sum(xs) / n
    if n < 20:
        return f"unproven (n={n} weeks < 20, mean {mean*100:+.2f}c)" if mean > 0 else f"null (negative, n={n} weeks)"
    sd = st.stdev(xs)
    t = mean / (sd / n ** 0.5) if sd > 0 else float("inf")
    h1, h2 = xs[: n // 2], xs[n // 2:]
    ok = mean > 0 and t >= 2.0 and sum(h1) > 0 and sum(h2) > 0
    return f"HOLDS (n={n}, t={t:.2f})" if ok else f"null (n={n}, mean {mean*100:+.2f}c, t {t:.2f})"


print("\n-- hypothetical taker trade: one bet per week = trigger with the largest edge (edge > 2c after fee) -------")
print("  rule  h   weeks-with-frame  trigger rung-sides | bet-weeks  mean net(c)  sd(c)   t   wins/loss  | half1 / half2 (c)  | verdict")
for rule in lib.RULES:
    for h in lib.HORIZONS:
        lst = bets[(rule, h)]
        wf, nt = trig_counts[(rule, h)]
        if not lst:
            print(f"  {rule}  {h:3d}    {wf:3d}              {nt:4d}         |   0         -            -     -     -        |  -                 | unproven (n=0 weeks < 8)")
            continue
        xs = [b["net"] for b in lst]
        n, mean, sd, t = summarize(xs)
        w = sum(b["win"] for b in lst)
        h1 = xs[: n // 2]
        h2 = xs[n // 2:]
        m1 = f"{sum(h1)/len(h1)*100:+.1f}" if h1 else "  -"
        m2 = f"{sum(h2)/len(h2)*100:+.1f}" if h2 else "  -"
        print(f"  {rule}  {h:3d}    {wf:3d}              {nt:4d}         |  {n:3d}     {mean*100:+8.2f}   {sd*100:7.2f} {t:6.2f}  {w:3d}/{n-w:<3d}   | {m1:>6} / {m2:>6}      | {verdict(lst)}")

print("\n-- descriptive: the selected weekly bets by band x side (cents net per contract; small counts) -----------")
for rule in lib.RULES:
    for h in lib.HORIZONS:
        g = defaultdict(list)
        for b in bets[(rule, h)]:
            g[(band(b["px"]), b["side"])].append(b["net"])
        if g:
            print(f"  {rule} h={h:3d}: " + "; ".join(f"{k[0]} {k[1]} n={len(v)} mean {sum(v)/len(v)*100:+.1f}c"
                                                         for k, v in sorted(g.items())))

print("\n-- every selected bet (R1 and R2 at 72 h and 24 h; others in the table above), for audit ------------------")
for rule in ("R1", "R2"):
    for h in (168, 72, 24, 6):
        for b in bets[(rule, h)]:
            print(f"  {rule} h={h:3d} {b['e'][-7:]} K{int(b['K'])} {b['side']:3s} px {b['px']:.2f} P_model {b['p']:.3f} edge {b['edge']*100:+.1f}c "
                  f"win {b['win']} net {b['net']*100:+.1f}c nested triggers {b['nrung']} src {b['src']} size {b['size']}")
