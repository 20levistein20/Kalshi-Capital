"""CRACK basis test (2026-12-22): is crack(mid) - crack(ref) a tradable, index-anchored deviation?
Reads data/meta/perp_tape.json (24 h of 2-min ticks [ts,bid,ask,last,ref]) READ-ONLY. No look-ahead: signal at tick i uses row i only;
outcome is the change in crack(mid) h ticks later. Costs: 12 bps/fill (paper broker taker), 2 fills per leg, + one full quoted spread per leg."""
import json, math, statistics as st, datetime as dt
t = json.load(open('data/meta/perp_tape.json'))
CS = {'KXWTIFUTURE': 0.01, 'KXDIESELFUTURE': 1/42, 'KXRBOBFUTURE': 1/42}   # price / cs = $/bbl
def rows(k):
    return {r[0]: r for r in t[k]}
W = rows('KXWTIFUTURE')
out = {}
for prod in ('KXDIESELFUTURE', 'KXRBOBFUTURE'):
    P = rows(prod)
    ts = sorted(set(P) & set(W))
    S = []
    for x in ts:
        p, w = P[x], W[x]
        if not all([p[1], p[2], p[4], w[1], w[2], w[4]]): continue
        sp_p, sp_w = (p[2]-p[1])/((p[1]+p[2])/2), (w[2]-w[1])/((w[1]+w[2])/2)
        if sp_w > 0.003 or sp_p > 0.003: continue            # open-book filter (as the bots)
        mid_c = (p[1]+p[2])/2/CS[prod] - (w[1]+w[2])/2/CS['KXWTIFUTURE']
        ref_c = p[4]/CS[prod] - w[4]/CS['KXWTIFUTURE']
        pv = (p[1]+p[2])/2/CS[prod]; wv = (w[1]+w[2])/2/CS['KXWTIFUTURE']
        cost = 2*12e-4*(pv+wv) + (sp_p*pv + sp_w*wv)   # each leg: 2 fills (open+close) x 12 bps; plus one full quoted spread per leg (half crossed in, half out)
        S.append((x, mid_c, ref_c, mid_c-ref_c, cost))
    dev = [s[3] for s in S]
    res = {'n': len(S), 'dev_mean': st.mean(dev), 'dev_sd': st.pstdev(dev), 'cost_median_$bbl': st.median([s[4] for s in S]),
           'dev_p1': sorted(dev)[int(.01*len(dev))], 'dev_p99': sorted(dev)[int(.99*len(dev))]}
    # lag-1 autocorr of dev
    m = st.mean(dev); num = sum((dev[i]-m)*(dev[i-1]-m) for i in range(1, len(dev))); den = sum((d-m)**2 for d in dev)
    res['ac1'] = num/den
    # signal: |dev - mean| above k*sd -> bet on reversion of dev (change in mid-crack over h ticks, in direction of -dev)
    for h in (5, 15, 30):
        for k in (1.0, 2.0, 3.0):
            pnl = []
            for i in range(0, len(S)-h):
                if S[i+h][0]-S[i][0] > (h+3)*120: continue
                z = (S[i][3]-m)/res['dev_sd']
                if abs(z) >= k:
                    d_mid = S[i+h][1]-S[i][1]
                    pnl.append(-math.copysign(1, z)*d_mid)
            res[f'h{h}_k{k}'] = (len(pnl), round(st.mean(pnl), 4) if pnl else None)
    out[prod] = res
for k, v in out.items():
    print(k)
    for a, b in v.items(): print('  ', a, b if not isinstance(b, float) else round(b, 4))
