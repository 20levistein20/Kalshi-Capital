"""P2 audit, 2026-12-25 (quant, bell F). Does P2-04's home-made 'open book' filter (bar spread <= max_bar_sp_bps of mid,
strategies/p2_spreads/p2_crack_ou_m1.py open_()) select the same bars as the engine's own flags (open == 1 and not stale,
ctx.perp_hist(..., open_only=True), added by Engineering 2026-12-25)?  Reads only data/meta/perp_bars.json
(rows [ts, mid, ref, spread, open]); no network, no look-ahead (a pure bar-by-bar comparison).  python3 -I this_file"""
import json, datetime as dt, statistics as st
WCS = 0.01                                    # KXWTIFUTURE contract size (mid 0.8055 = $80.55/bbl); products are 1.0
LIM = 50e-4                                   # P2-04 default max_bar_sp_bps = 50
UTC = dt.timezone.utc
def F(t): return dt.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
b = json.load(open('data/meta/perp_bars.json'))
LEGS = ('KXDIESELFUTURE', 'KXRBOBFUTURE', 'KXWTIFUTURE')
bot, eng, engm, mid = {}, {}, {}, {}
for tk in LEGS:
    prev = None; prevm = None; bot[tk] = set(); eng[tk] = set(); engm[tk] = set(); mid[tk] = {}
    for t, m, ref, sp, op in b[tk]:
        key = (m, ref, sp)
        stale = prev is not None and key == prev            # engine/perptape.py bar_flags: open bar whose (mid, ref, spread) equals the previous bar's
        stale_mid = prevm is not None and m == prevm        # mid-only variant (my first, wrong, label of 'engine')
        if m and sp is not None and sp <= LIM * m: bot[tk].add(t)
        if op == 1 and not stale: eng[tk].add(t)
        if op == 1 and not stale_mid: engm[tk].add(t)
        mid[tk][t] = m; prev = key; prevm = m
    print(f"{tk}: bars {len(b[tk])}, bot keeps {len(bot[tk])}, engine open&fresh {len(eng[tk])}, "
          f"bot-only {len(bot[tk]-eng[tk])}, engine-only {len(eng[tk]-bot[tk])}")
def fit(s):
    x = s[:-1]; y = [s[i+1]-s[i] for i in range(len(s)-1)]; m = len(x)
    mx, my = sum(x)/m, sum(y)/m; sxx = sum((v-mx)**2 for v in x)
    bb = sum((x[i]-mx)*(y[i]-my) for i in range(m))/sxx; a = my-bb*mx
    sse = sum((y[i]-a-bb*x[i])**2 for i in range(m)); rv = sse/max(1, m-2)
    import math
    return dict(n=len(s), b=round(bb,4), t=round(bb/math.sqrt(rv/sxx),2), hl_bars=round(math.log(.5)/math.log(1+bb),1) if -1 < bb < 0 else None,
                mean=round(a/-bb,3) if bb < 0 else None, sd=round(math.sqrt(rv/(1-(1+bb)**2)),3) if -2 < bb < 0 else None)
for prod in ('KXDIESELFUTURE', 'KXRBOBFUTURE'):
    both = {k: bot[k] & eng[k] for k in LEGS}
    for name, sel in (('bot spread<=50bp filter', bot), ('engine open_only (open, tuple-not-stale)', eng), ('open, mid-only-not-stale', engm), ('both bot+engine', both)):
        ts = sorted(sel[prod] & sel['KXWTIFUTURE'])
        s = [42*mid[prod][t] - mid['KXWTIFUTURE'][t]/WCS for t in ts]   # und=True: WTI contract size 0.01 -> $/bbl
        try: r = fit(s)
        except Exception as e: r = repr(e)
        print(f"crack {prod[2:-6]} [{name}]: pairs {len(ts)}  fit {r}")
    d = sorted((bot[prod] & bot['KXWTIFUTURE']) ^ (eng[prod] & eng['KXWTIFUTURE']))
    print(f"  crack pairs that differ between the two filters: {len(d)}  {[F(t) for t in d][:12]}")
# halt window and today's closed block
for tk in LEGS:
    h = [(F(t), round(sp/m*1e4, 1)) for t, m, ref, sp, op in b[tk] if F(t).startswith('12-24 08') or F(t).startswith('12-24 09')]
    print(tk, 'Thu 12-24 08:00-09:30Z bar spread bps (bot limit 50):', sorted(set(x[1] for x in h)))
