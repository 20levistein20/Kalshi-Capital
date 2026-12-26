"""storage-20261225-preprint-ladder: does the KXNATGASD (and KXWTI) ladder, read at the last hourly frame at or before 10:00 ET
(30 min before the 10:30 ET release), already carry a wider sd on release days, and is its realised z = (print - mu)/sd larger?
Run from repo root: python3 -I research/notes/storage-20261225-preprint-ladder.py
DECLARED BEFORE FIRST RUN: frame = last candle frame with ts <= 10:00 ET of the event's close date (history candles: yb/ya are the
hour's CLOSING best bid/ask, sizes unknown, so mids only). Keep rungs ('greater' strikes) with both sides quoted, spread <= 0.10,
mid in [0.03,0.97]; need >= 8. Fit P(YES)=1-Phi((K-mu)/sd) to mids by grid least squares. z=(print-mu)/sd with the settlement print.
Release/control labels exactly as in storage-20261225-releaseday-var.py. Reported: sd/mu (ladder width relative, 'V' = sd/mu*sqrt(365/(T/24)) )
for release vs control (Mann-Whitney-free: medians and permutation p), mean z^2 per group, n per group.
"""
import sys, math, random, datetime as dt, statistics as st
from zoneinfo import ZoneInfo
sys.path.insert(0, '.')
from engine import panel
ET = ZoneInfo('America/New_York')
P = panel.prints('data')
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
GAS_REL = {dt.date(2026,11,25), dt.date(2026,12,23)}
def label(series, d):
    wd = d.weekday()
    if series == 'KXNATGASD':
        if d in GAS_REL: return 'R'
        if d in (dt.date(2026,11,26), dt.date(2026,12,24)): return None
        return 'R' if wd == 3 else ('C' if wd in (1, 2) else None)
    return 'R' if wd == 2 else ('C' if wd in (1, 3) else None)

def frames_for(series, start, end):
    byev = {}
    for f in panel.history_frames('data', start=start, end=end):
        for m in f['markets']:
            if m.get('series') == series:
                byev.setdefault(m['event'], {}).setdefault(f['ts'], []).append(m)
    for f in panel.frames('data', start=start, end=end):
        for m in f.get('markets', []):
            if m.get('series') == series and f.get('ok', True):
                byev.setdefault(m['event'], {}).setdefault(f['ts'], []).append(m)
    return byev

def fit(rungs):
    ks = [k for k, _ in rungs]; mids = [p for _, p in rungs]
    lo, hi = min(ks), max(ks); best = None
    for i in range(0, 401):
        mu = lo + (hi - lo) * i / 400
        for j in range(1, 121):
            sd = (hi - lo) * j / 120 * 0.8 + 1e-6
            e = sum((1 - Phi((k - mu) / sd) - p) ** 2 for k, p in rungs)
            if best is None or e < best[0]: best = (e, mu, sd)
    return best[1], best[2], math.sqrt(best[0] / len(rungs))

def run(series, tag):
    t0 = dt.datetime(2026, 10, 20, tzinfo=dt.UTC).timestamp(); t1 = dt.datetime(2026, 12, 25, 23, tzinfo=dt.UTC).timestamp()
    byev = frames_for(series, t0, t1)
    rows = []
    for ev, fr in byev.items():
        pr = P.get(ev)
        if not pr: continue
        cl = dt.datetime.fromtimestamp(pr['close'], dt.UTC).astimezone(ET)
        lab = label(series, cl.date())
        if lab is None: continue
        cut = cl.replace(hour=10, minute=0, second=0, microsecond=0).timestamp()
        ts = [t for t in fr if t <= cut and t > cut - 3 * 3600]
        if not ts: continue
        t = max(ts); seen = {}
        for m in fr[t]:
            s = m.get('strike') or {}
            if s.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None: continue
            if m['ya'] - m['yb'] > 0.10: continue
            mid = (m['ya'] + m['yb']) / 2
            if 0.03 <= mid <= 0.97: seen[s['floor']] = mid
        rungs = sorted(seen.items())
        if len(rungs) < 8: continue
        mu, sd, rms = fit(rungs)
        hrs = (pr['close'] - t) / 3600
        z = (pr['v'] - mu) / sd
        rows.append((cl.date(), lab, len(rungs), mu, sd, rms, hrs, sd / mu * 100 / math.sqrt(hrs / 24), z, pr['v']))
    rows.sort()
    print(f"== {tag}: events with a usable pre-10:00ET frame (>=8 two-sided rungs): {len(rows)}")
    for r in rows:
        print(f"  {r[0]} {r[1]} rungs {r[2]:2d} mu {r[3]:.3f} sd {r[4]:.4f} rms {r[5]:.3f} T {r[6]:.1f}h  sd/mu per sqrt-day {r[7]:.2f}%  print {r[9]} z {r[8]:+.2f}")
    R = [r for r in rows if r[1] == 'R']; C = [r for r in rows if r[1] == 'C']
    if len(R) < 2 or len(C) < 2: return
    for nm, ix in (("width (sd/mu per sqrt-day %)", 7),):
        a = [r[ix] for r in R]; b = [r[ix] for r in C]
        rnd = random.Random(1); pool = a + b; obs = st.mean(a) - st.mean(b); c = 0
        for _ in range(20000):
            rnd.shuffle(pool); c += (st.mean(pool[:len(a)]) - st.mean(pool[len(a):])) >= obs
        print(f"  {nm}: release n={len(a)} mean {st.mean(a):.2f} median {st.median(a):.2f} | control n={len(b)} mean {st.mean(b):.2f} median {st.median(b):.2f} | ratio {st.mean(a)/st.mean(b):.3f} perm p(rel wider) {c/20000:.3f}")
    za = [r[8] ** 2 for r in R]; zb = [r[8] ** 2 for r in C]
    print(f"  mean z^2: release {st.mean(za):.2f} (n={len(za)})  control {st.mean(zb):.2f} (n={len(zb)});  all {st.mean(za+zb):.2f}  (calibrated = 1.00; sd of mean z^2 under normal = {math.sqrt(2/len(za)):.2f} / {math.sqrt(2/len(zb)):.2f})")
    print(f"  mean z release {st.mean([r[8] for r in R]):+.2f}  control {st.mean([r[8] for r in C]):+.2f}")
run('KXNATGASD', 'GAS')
run('KXWTI', 'WTI')
