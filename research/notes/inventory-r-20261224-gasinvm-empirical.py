"""inventory-r-20261224 part 2: empirical (non-normal) probabilities, walk-forward calibration and anchor sensitivity for the
end-Nov-2026 total-gasoline ladder. Reuses the CSVs. python3 -I <this> <dir>"""
import csv, sys, math, datetime as dt, statistics as st, random
D = sys.argv[1] if len(sys.argv) > 1 else "."
def rd(fn): return [r for r in csv.reader(l for l in open(f"{D}/{fn}") if not l.startswith("#"))]
W = {}
for fn in ("inventory-r-20261224-wgtstus1-weekly-2014-2018.csv", "inventory-r-20261224-wgtstus1-weekly-2019-2026.csv"):
    for r in rd(fn)[1:]: W[dt.date.fromisoformat(r[0])] = float(r[1])
wk = sorted(W)
M = {(int(r[0]), int(r[1])): float(r[2]) + float(r[3]) for r in rd("inventory-r-20261224-monthly-gasoline-inputs.csv")[1:] if r[0].isdigit()}
def eom(y, m): return dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
def interp(d):
    lo = max(x for x in wk if x <= d); hi = min((x for x in wk if x >= d), default=None)
    if hi is None: return None
    if lo == hi: return W[lo]
    return W[lo] + (d - lo).days / (hi - lo).days * (W[hi] - W[lo])
def lastfri(d): return W[max(x for x in wk if x <= d)]
rows = []
for (y, m) in sorted(M):
    d = eom(y, m)
    if d < wk[0] or interp(d) is None: continue
    rows.append((y, m, M[(y, m)], interp(d), lastfri(d)))
g = [r[2] - r[3] for r in rows]; g2 = [r[2] - r[4] for r in rows]
print("n", len(g))
print("anchor interp: gap mean %.0f sd %.0f | anchor last-Friday-on-or-before: mean %.0f sd %.0f" % (st.mean(g), st.stdev(g), st.mean(g2), st.stdev(g2)))
anc = 220712.0
for lab, sel in (("all", g), ("2019+", [r[2]-r[3] for r in rows if r[0] >= 2019]), ("2023+", [r[2]-r[3] for r in rows if r[0] >= 2023]), ("last36", g[-36:]), ("Novembers", [r[2]-r[3] for r in rows if r[1] == 11])):
    n = len(sel)
    p225 = sum(anc + x < 225000 for x in sel) / n; p220 = sum(anc + x < 220000 for x in sel) / n; p230 = sum(anc + x < 230000 for x in sel) / n
    print("%-10s n=%3d  empirical P(total<225)=%.3f  P(<220)=%.3f  P(<230)=%.3f  (count<220: %d)" % (lab, n, p225, p220, p230, sum(anc + x < 220000 for x in sel)))
# walk-forward calibration of the trailing-12 normal model (min 24 months): PIT-style coverage and tail hits
hits80 = hits50 = tail_lo = n = 0; zs = []
for i in range(24, len(g)):
    mu = st.mean(g[i-12:i]); sd = st.stdev(g[:i])
    z = (g[i] - mu) / sd; zs.append(z); n += 1
    hits80 += abs(z) <= 1.2816; hits50 += abs(z) <= 0.6745; tail_lo += (z < -1.645)
print("walk-forward trailing-12 normal: n=%d coverage50 %.2f coverage80 %.2f P(z<-1.645) %.3f ; z sd %.2f" % (n, hits50/n, hits80/n, tail_lo/n, st.stdev(zs)))
# Sep-26 low gap: what does a 'gap near zero' state do next month? months following gap<1000
nxt = [g[i+1] for i in range(len(g)-1) if g[i] < 1000]
print("gap next month after a month with gap<1000 kbbl: n=%d mean %.0f sd %.0f values %s" % (len(nxt), st.mean(nxt), st.stdev(nxt), [round(x) for x in nxt]))
# bootstrap by year-block: uncertainty of P(gap < -712) and P(gap<4288) using resampling of 12 monthly blocks per year
random.seed(7)
years = sorted(set(r[0] for r in rows)); by = {y: [r[2]-r[3] for r in rows if r[0] == y] for y in years}
def boot(thr, B=20000):
    out = []
    for _ in range(B):
        s = []
        for _ in years: s += by[random.choice(years)]
        out.append(sum(x < thr for x in s) / len(s))
    out.sort(); return out[int(.05*B)], st.mean(out), out[int(.95*B)]
print("year-block bootstrap 90%% interval of P(gap < -712) [P(total<220)]: %.3f %.3f %.3f" % boot(220000 - anc))
print("year-block bootstrap 90%% interval of P(gap < 4288) [P(total<225)]: %.3f %.3f %.3f" % boot(225000 - anc))
# fee-aware net P&L per contract of selling the <220 rung (buy NO at 0.92 ask = 1 - YES bid 0.08) under empirical probs
def fee_c(p): return math.ceil(0.07*100*p*(1-p)*100 - 1e-9)/100/100  # per contract, 100-lot fee rounded up to the cent
for pr in (0.0, 0.029, 0.05, 0.09, 0.12):
    print("buy NO on <220 at 0.92: if true P(YES)=%.3f net EV/contract = %+.4f (fee %.3f)" % (pr, (1-pr) - 0.92 - fee_c(0.92), fee_c(0.92)))
# is November special? permutation test of 'the largest calendar-month mean gap is as large as November's' (shuffle gaps across months, keep counts)
random.seed(11)
labels = [r[1] for r in rows]
def maxmean(lbl):
    return max(st.mean([x for x, l in zip(g, lbl) if l == m]) for m in range(1, 13))
obs = maxmean(labels); cnt = 0; B = 20000
for _ in range(B):
    l2 = labels[:]; random.shuffle(l2)
    cnt += maxmean(l2) >= obs
print("max calendar-month mean gap observed %.0f (Nov %.0f); permutation P(max >= obs) = %.3f" % (obs, st.mean([x for x, l in zip(g, labels) if l == 11]), cnt / B))
print("trailing months gap (kbbl): ", [(r[0], r[1], round(r[2]-r[3])) for r in rows[-9:]])
a = interp(dt.date(2026, 10, 31)); print("weekly interpolated to 2026-10-31: %.0f ; Oct-26 monthly total forecast = anchor + 2566 = %.0f, 80%% interval %.0f to %.0f" % (a, a+2566, a+2566-1.2816*1948, a+2566+1.2816*1948))
# lag-1 regression of gap_t on gap_{t-1}, lag-2 correlation, and the implied Nov fair given an Oct gap x (what the Dec-31 print would change)
def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(sum((x-ma)**2 for x in a) * sum((y-mb)**2 for y in b))
print("lag-1 corr %.2f (n=%d), lag-2 corr %.2f (n=%d)" % (corr(g[:-1], g[1:]), len(g)-1, corr(g[:-2], g[2:]), len(g)-2))
a_, b_ = g[:-1], g[1:]; ma, mb = st.mean(a_), st.mean(b_)
beta = sum((x-ma)*(y-mb) for x, y in zip(a_, b_)) / sum((x-ma)**2 for x in a_); alpha = mb - beta*ma
res = [y-alpha-beta*x for x, y in zip(a_, b_)]; rs = math.sqrt(sum(r*r for r in res)/(len(res)-2))
print("gap_t = %.0f + %.2f gap_{t-1}; resid sd %.0f" % (alpha, beta, rs))
def ncdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
for x in (-1000, 0, 1000, 2566, 4000, 6000):
    mu = alpha + beta*x
    print("  Oct gap %6d -> Nov gap mean %.0f, P(total<225) %.3f, P(total<220) %.3f" % (x, mu, ncdf((225000-anc-mu)/rs), ncdf((220000-anc-mu)/rs)))
# how often is a gap < 500 kbbl, and how often do two consecutive months both sit below 500?
lo = [x < 500 for x in g]
print("share gap<500: %d/%d = %.3f ; consecutive pairs both <500: %d of %d pairs (%.3f); both <500 given first <500: %d/%d" % (sum(lo), len(lo), sum(lo)/len(lo), sum(a and b for a, b in zip(lo[:-1], lo[1:])), len(lo)-1, sum(a and b for a, b in zip(lo[:-1], lo[1:]))/(len(lo)-1), sum(a and b for a, b in zip(lo[:-1], lo[1:])), sum(lo[:-1])))
