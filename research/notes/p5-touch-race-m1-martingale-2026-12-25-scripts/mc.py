"""Independent Monte Carlo: GBM with ZERO PRICE DRIFT (log drift -vol^2/2), exact log-steps + Brownian-bridge barrier
crossing correction per step, N paths, fixed seed. Outcome: lower barrier hit first AND before the deadline T."""
import os, sys, json, math, importlib
import numpy as np
sys.path.insert(0, os.environ.get('P5M1_REPO', '/home/claude/kalshi-capital'))
P = importlib.import_module('strategies.p5_path.p5_touch_race')
M = importlib.import_module('strategies.p5_path.p5_touch_race_m1')
par, mut = P.TouchRace(), M.TouchRaceM1()
import os
SP = os.environ.get('P5M1_OUT', '.')

def mc_lower_first(S, L, U, T, vol, n=400_000, seed=20261225, ratio=40, chunk=50_000):
    rng = np.random.default_rng(seed)
    w = math.log(U / L)
    dt = min((w / ratio / vol) ** 2, T)            # sigma*sqrt(dt) = w/ratio
    nsteps = int(math.ceil(T / dt)); dt = T / nsteps
    sd = vol * math.sqrt(dt); mu = -0.5 * vol * vol * dt
    lo, hi = math.log(L / S), math.log(U / S)       # barriers relative to start (0)
    res = np.zeros(3, dtype=np.int64)               # lower first, upper first, neither by T
    done = 0
    while done < n:
        m = min(chunk, n - done); done += m
        x = np.zeros(m); alive = np.ones(m, bool); outcome = np.zeros(m, np.int8)   # 0 none, 1 lower, 2 upper
        for k in range(nsteps):
            idx = np.nonzero(alive)[0]
            if idx.size == 0: break
            a = x[idx]; b = a + mu + sd * rng.standard_normal(idx.size)
            u1 = rng.random(idx.size); u2 = rng.random(idx.size)
            hit_lo = (b <= lo) | (u1 < np.exp(-2.0 * (a - lo) * (b - lo) / (sd * sd)))
            hit_hi = (b >= hi) | (u2 < np.exp(-2.0 * (hi - a) * (hi - b) / (sd * sd)))
            both = hit_lo & hit_hi                  # essentially never; broken by a fair coin
            coin = rng.random(idx.size) < 0.5
            lo_win = (hit_lo & ~hit_hi) | (both & coin); hi_win = (hit_hi & ~hit_lo) | (both & ~coin)
            outcome[idx[lo_win]] = 1; outcome[idx[hi_win]] = 2
            alive[idx[lo_win | hi_win]] = False
            x[idx] = b
        res += np.bincount(outcome, minlength=3)
    p = res[1] / n
    return p, math.sqrt(p * (1 - p) / n), res / n, nsteps

if __name__ == '__main__':
    d = json.load(open(SP + '/rows_default.json')); rows = d['rows']
    gold = [r for r in rows if r['series'] == 'KXGOLDHIT']; sil = [r for r in rows if r['series'] == 'KXSILVERHIT']
    pick = {}
    pick['R1 gold 12-24 06:33Z (the live fill)'] = next(r for r in gold if abs(r['ts'] - 1798092800) < 4000 and abs(r['S'] - 3656.5) < 0.01)
    sm = sorted(sil, key=lambda r: r['S'])[len(sil) // 2]
    pick['R2 silver median-S frame'] = sm
    gm = max(gold, key=lambda r: r['S'])
    pick['R3 gold max-S frame (nearest the upper barrier)'] = gm
    cases = []
    for name, r in pick.items():
        L, U = (3500.0, 3850.0) if r['series'] == 'KXGOLDHIT' else (40.0, 45.0)
        cases.append((name, r['S'], L, U, r['T'], r['vol']))
    # short-deadline rows: same gold band, deadline matters (these are model checks, not recorded rows)
    cases.append(('S1 gold band, T=30d, vol 0.20 (deadline matters)', 3656.5, 3500.0, 3850.0, 30 / 365.25, 0.20))
    cases.append(('S2 gold band, T=10d, vol 0.20 (deadline dominates)', 3656.5, 3500.0, 3850.0, 10 / 365.25, 0.20))
    cases.append(('S3 silver band, T=21d, vol 0.40', 42.5, 40.0, 45.0, 21 / 365.25, 0.40))
    out = []
    print("%-52s %7s %7s | %8s %8s %8s | %9s %6s %6s" % ('case', 'T(yr)', 'vol', 'parent', 'mutant', 'closed', 'MC', 'SE', 'z_mut'))
    for name, S, L, U, T, vol in cases:
        pm = mut.race(S, L, U, T, vol); pp = par.race(S, L, U, T, vol); closed = (U - S) / (U - L)
        p, se, split, ns = mc_lower_first(S, L, U, T, vol)
        z = (pm - p) / se; zp = (pp - p) / se
        print("%-52s %7.4f %7.4f | %8.5f %8.5f %8.5f | %9.5f %6.5f %6.2f   parent z %.1f  steps %d  P(none by T)=%.4f" % (name, T, vol, pp, pm, closed, p, se, z, zp, ns, split[0]))
        out.append(dict(name=name, S=S, L=L, U=U, T=T, vol=vol, parent=pp, mutant=pm, closed=closed, mc=p, se=se, z_mut=z, z_par=zp, steps=ns, mc_split=split.tolist()))
    json.dump(out, open(SP + '/mc_out.json', 'w'), indent=1)
