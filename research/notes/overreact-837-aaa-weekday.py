"""OVERREACT-837 step 1: is there a day-of-week pattern in the AAA national-average daily change?
Inputs: research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv (58 contiguous days 10-27..12-23, bracket midpoints).
Detrend: dev_t = change_t - mean(change_{t-3..t+3}) (7-day centred window contains every weekday once, so it removes
trend but also any weekday pattern's mean -> dev isolates the weekday deviation; windows truncated at the ends are dropped).
Test: F statistic of dev on weekday; null = 5000 random permutations of weekday labels AND the 7 cyclic shifts (keeps autocorr).
Run: python3 -I research/notes/overreact-837-aaa-weekday.py   (stdlib only, seed 837)"""
import csv,datetime,random,statistics as st,collections
random.seed(837)
def load(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    d=[(datetime.date.fromisoformat(x['date']),float(x['mid'])*100) for x in r]
    for i in range(1,len(d)): assert (d[i][0]-d[i-1][0]).days==1
    return [(d[i][0],d[i][1]-d[i-1][1]) for i in range(1,len(d))]
def F(devs):
    g=collections.defaultdict(list)
    for w,v in devs: g[w].append(v)
    allv=[v for _,v in devs]; m=sum(allv)/len(allv)
    ssb=sum(len(x)*(sum(x)/len(x)-m)**2 for x in g.values()); ssw=sum((v-sum(x)/len(x))**2 for x in g.values() for v in x)
    return (ssb/6)/(ssw/(len(allv)-7))
for name in ('gas','diesel'):
    ch=load(name); n=len(ch)
    devs=[]
    for i in range(3,n-3):
        devs.append((ch[i][0].weekday(), ch[i][1]-sum(c for _,c in ch[i-3:i+4])/7))
    print(f'== {name}: {n} changes, {len(devs)} detrended obs')
    g=collections.defaultdict(list)
    for w,v in devs: g[w].append(v)
    for w in range(7): print('  ',['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][w],'n',len(g[w]),'mean dev %.2fc'%st.mean(g[w]),'mean|dev| %.2f'%st.mean(abs(x) for x in g[w]))
    f0=F(devs)
    ws=[w for w,_ in devs]; vs=[v for _,v in devs]
    cnt=0
    for _ in range(5000):
        random.shuffle(ws)
        cnt+= F(list(zip(ws,vs)))>=f0
    wl=[w for w,_ in devs]; cs=0
    for k in range(1,7):
        cs+= F([((w+k)%7,v) for w,v in devs])>=f0
    print('  F=%.2f  random-label perm p=%.4f (ignores autocorrelation)'%(f0,cnt/5000))
    print('  [cyclic-shift count %d/6 is VACUOUS: shifting labels relabels the same partition, F is invariant; ignore]'%cs)
    # raw magnitude: mean |change| Mon+Sun vs rest
    a=[abs(c) for d,c in ch if d.weekday() in (6,0)]; b=[abs(c) for d,c in ch if d.weekday() not in (6,0)]
    print('  mean|change| Sun+Mon %.2f (n%d) vs Tue-Sat %.2f (n%d)'%(st.mean(a),len(a),st.mean(b),len(b)))
    # within-November only (one regime)
    nv=[(d,c) for d,c in ch if d<=datetime.date(2026,11,30)]
    a=[abs(c) for d,c in nv if d.weekday() in (6,0)]; b=[abs(c) for d,c in nv if d.weekday() not in (6,0)]
    print('  Nov only: Sun+Mon %.2f (n%d) vs Tue-Sat %.2f (n%d)'%(st.mean(a),len(a),st.mean(b),len(b)))
    hol=[(d,c) for d,c in ch if d in (datetime.date(2026,11,26),datetime.date(2026,11,27))]
    print('  Thanksgiving 11-26/27 changes:',hol)
