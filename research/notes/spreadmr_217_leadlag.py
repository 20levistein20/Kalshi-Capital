"""SPREADMR-217 step 3: does the head-to-head quote LAG the perp ratio?  Frozen rule, declared before running:
 signal at frame t (open-book perps both legs, <50 bps wide): d = ln ratio(t) - ln ratio(t-4 frames, ~2h) ;
   d >= +T -> buy YES-WTI at the synthetic ask ; d <= -T -> sell YES-WTI (buy YES-Brent = 1-ybid... modelled as selling at synthetic bid);
 exit at the synthetic quote H frames later (opposite side).  Primary cell T = 0.0025 (25 bps), H = 12 frames (~6 h).
 Sensitivity cells printed but none selected.  Fees: taker ceil(0.07*C*P*(1-P)) per fill, C = 1 (per-contract share shown as
 the unrounded 0.07*P*(1-P)) and ceil on 100 lots.  Events are clustered by UTC day.  Read-only on data/snaps.
Run: python3 -I -W ignore research/notes/spreadmr_217_leadlag.py
"""
import json, gzip, glob, math, statistics as st, datetime as dt
W, B = 'K:KXWTIVSBRENT-26DEC31-WTI', 'K:KXWTIVSBRENT-26DEC31-BRENT'
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    q = {m['id']: m for m in d['markets'] if m['series'] == 'KXWTIVSBRENT'}
    pw, pb = d['perps'].get('P:KXWTIFUTURE'), d['perps'].get('P:KXBRENTFUTURE')
    if W not in q or B not in q or not pw or not pb:
        continue
    bid = max(q[W]['yb'], 1 - q[B]['ya']); ask = min(q[W]['ya'], 1 - q[B]['yb'])
    ok = pw['open'] == 1 and pb['open'] == 1 and (pw['ask']-pw['bid'])/pw['bid'] < .005 and (pb['ask']-pb['bid'])/pb['bid'] < .005
    lr = math.log(((pw['bid']+pw['ask'])/2) / ((pb['bid']+pb['ask'])/2))
    rows.append(dict(ts=d['ts'], bid=bid, ask=ask, lr=lr if ok else None))
def fee(p, c=100):  # dollars per C contracts, ceil to cent
    return math.ceil(round(0.07*c*p*(1-p)*100, 9))/100   # dollars, rounded up to the cent
def run(T, H, L=4):
    ev = []; last_exit = -1
    for i in range(L, len(rows) - H):
        a, b = rows[i], rows[i-L]
        if a['lr'] is None or b['lr'] is None or i < last_exit: continue
        dlr = a['lr'] - b['lr']
        if abs(dlr) < T: continue
        j = i + H; x = rows[j]
        if dlr > 0:  gross = x['bid'] - a['ask']; px_in, px_out = a['ask'], x['bid']   # long YES-WTI
        else:        gross = a['bid'] - x['ask']; px_in, px_out = a['bid'], x['ask']   # short YES-WTI
        net = gross - (fee(px_in) + fee(px_out)) / 100 * 1.0                                  # per contract, 100-lot fee
        ev.append((dt.datetime.utcfromtimestamp(a['ts']).date().isoformat(), dlr, gross, net, rows[i]['ts']))
        last_exit = j
    return ev
for T, H in ((0.0025, 12), (0.0015, 12), (0.0040, 12), (0.0025, 4), (0.0025, 24)):
    ev = run(T, H)
    days = sorted({e[0] for e in ev})
    if not ev:
        print(f'T {T*1e4:.0f}bp H {H}: 0 events'); continue
    g = [e[2] for e in ev]; n = [e[3] for e in ev]
    byday = {d: st.mean(e[3] for e in ev if e[0] == d) for d in days}
    print(f'T {T*1e4:.0f}bp H {H}{" (PRIMARY)" if (T,H)==(0.0025,12) else ""}: events {len(ev)} on {len(days)} days; mean gross {st.mean(g)*100:+.2f}c, mean net {st.mean(n)*100:+.2f}c per contract; wins {sum(x>0 for x in n)}; day means {{{", ".join(f"{d[5:]}:{v*100:+.1f}c" for d,v in byday.items())}}}')
print('\nnote: n is tiny and the events are serially dependent; this is a description of 5 days, not a test.')
