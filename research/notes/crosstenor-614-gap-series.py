"""Mid-gap of weekly bucket vs daily-implied bucket (D(>lo-.01) - D(>hi)), WTI 12-24 print, per frame; and cost wall of the 3-leg lock.
gap = W_mid - (D_mid(k1) - D_mid(k2)); >0 means weekly bucket rich. Mids need both sides quoted on all three legs."""
import gzip, json, glob, math, statistics as st, datetime, collections
def fee(C,p): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100.0
rows = collections.defaultdict(list)
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']
    ev = {}
    for m in d['markets']: ev.setdefault(m['event'], []).append(m)
    if 'K:KXWTIW-26DEC2414' not in ev or 'K:KXWTI-26DEC2418' not in ev: continue
    D = {round(m['strike']['floor'],2): m for m in ev['K:KXWTI-26DEC2418'] if m.get('strike') and m['strike']['type']=='greater'}
    for b in ev['K:KXWTIW-26DEC2414']:
        s = b['strike']
        if s['type']!='between': continue
        lo,hi = round(s['floor'],2), round(s['cap'],2)
        k1,k2 = round(lo-.01,2),hi
        if k1 not in D or k2 not in D: continue
        ms = [b, D[k1], D[k2]]
        if any(m.get('yb') is None or m.get('ya') is None for m in ms): continue
        mid = lambda m: (m['yb']+m['ya'])/2
        gap = (mid(b) - (mid(D[k1]) - mid(D[k2])))*100
        # cost wall at C=10 for the cheaper direction: half-spreads (3 legs) + fees
        hs = sum((m['ya']-m['yb'])/2 for m in ms)*100
        fe = (fee(10,mid(b))+fee(10,mid(D[k1]))+fee(10,mid(D[k2])))/10*100
        rows[lo].append((ts,gap,hs,fe))
for lo,v in sorted(rows.items()):
    g=[x[1] for x in v]
    print('bucket %.0f n=%d gap mean %+.2fc sd %.2fc min %+.1f max %+.1f | mean half-spread sum %.2fc fees(C=10) %.2fc => wall %.2fc | |gap|>wall in %d frames' % (
        lo,len(v),st.mean(g),st.pstdev(g),min(g),max(g),st.mean(x[2] for x in v),st.mean(x[3] for x in v),st.mean(x[2]+x[3] for x in v),sum(1 for x in v if abs(x[1])>x[2]+x[3])))
print('--- bucket 81 series (UTC, gap c, wall c)')
for ts,g,hs,fe in rows.get(81.0,[]): print(datetime.datetime.fromtimestamp(ts,datetime.UTC).strftime('%H:%M'),'%+.1f'%g,'%.1f'%(hs+fe))
