"""Part B: how often would the seated bots' own entry rule have fired on the 30 days of hourly candles the engine holds?
Proxy = the real fit_ code of P2-03 (m2) / P2-04 (crack m1) on hourly joint closes with the 30-min parameters rescaled to the same
wall-clock span (n 336->168, min_bars 96->48, hl_min 4->2, hl_max 240->120). Bars only exist while the book is open (no weekend candles).
Costs: 2 x 12 bps fees x 2 legs + the measured median open leg spreads. Read-only. python3 -B -I <file> from repo root."""
import sys, os, json, math, datetime as dt
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
import strategies.p2_spreads.p2_brent_wti_ou_m2 as M2, strategies.p2_spreads.p2_crack_ou_m1 as C1, strategies.p2_spreads.p2_brent_wti_ou_m1 as M1
U = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, U).strftime('%m-%d %H:%MZ')
cls = lambda m: [v for v in vars(m).values() if isinstance(v, type) and hasattr(v, 'fit_') and v.__module__ == m.__name__][0]
c = json.load(open('data/cache/perp_candles.json'))['candles']
CS = {'KXBRENTFUTURE': .01, 'KXWTIFUTURE': .01, 'KXDIESELFUTURE': 1.0, 'KXRBOBFUTURE': 1.0}
px = {k: {r[0]: r[4] / CS[k] for r in c[k] if r[4] is not None} for k in CS}
SPB = {'BW': 56.0, 'DW': 57.3, 'RW': 56.6}      # round-trip cost bps from spreadmr_2026_12_22_engine_bars.out.txt (48 + median open spreads)
PAIRS = {'BW': ('KXBRENTFUTURE', 1.0), 'DW': ('KXDIESELFUTURE', 42.0), 'RW': ('KXRBOBFUTURE', 42.0)}
SC = {"n": 168, "min_bars": 48, "hl_min": 2.0, "hl_max": 120.0}
def run(name, fitter, z_in, label, drop_ts=()):
    a, g = PAIRS[name]
    ts = sorted(t for t in set(px[a]) & set(px['KXWTIFUTURE']) if t not in drop_ts)
    s = [g * px[a][t] - px['KXWTIFUTURE'][t] for t in ts]
    lev = [0.5 * (g * px[a][t] + px['KXWTIFUTURE'][t]) for t in ts]
    f = fitter; f.p.n, f.p.min_bars, f.p.hl_min, f.p.hl_max = SC['n'], SC['min_bars'], SC['hl_min'], SC['hl_max']
    F = dict(bars=len(ts), fit=0, z_ok=0, hl_ok=0, cost_ok=0); fires = []; maxz = 0.0
    for i in range(len(ts)):
        w = s[:i + 1][-SC['n']:]
        fit = f.fit_(w + [s[i]])
        if fit is None: continue
        F['fit'] += 1
        z = (s[i] - fit['mu']) / fit['sd']; maxz = max(maxz, abs(z))
        if not (z_in <= abs(z) < 4.0): continue
        F['z_ok'] += 1
        if not (SC['hl_min'] <= fit['hl'] <= SC['hl_max']): continue
        F['hl_ok'] += 1
        gain = (1 - 0.3 / abs(z)) * abs(s[i] - fit['mu']) / lev[i] * 1e4
        if gain < 1.1 * SPB[name]: continue
        F['cost_ok'] += 1; fires.append((ts[i], z, fit['hl'], fit['sd']))
    # episodes: fire ticks closer than 24 h apart count as one
    ep = []
    for t, z, hl, sd in fires:
        if not ep or t - ep[-1][0] > 86400: ep.append((t, z, hl, sd))
    first, last = (ts[SC['min_bars']], ts[-1])
    days = (last - first) / 86400
    print("%-3s %-34s z_in %.1f | %s | max|z| %.2f | fire ticks %d, episodes %d over %.1f days with a fit window (%s -> %s)%s" % (
        name, label, z_in, F, maxz, len(fires), len(ep), days, T(first), T(last),
        "  episodes: " + "; ".join("%s z%+.2f hl%.1fh sd%.2f" % (T(t), z, hl, sd) for t, z, hl, sd in ep) if ep else ""))
    return len(ep), days
# the 11-24/25 bad Brent print: drop its hours for the jump-blind m2 fit (what the bot would see if the print were in its window) vs keep
bad = {t for t in px['KXBRENTFUTURE'] if dt.datetime.fromtimestamp(t, U).strftime('%m-%d %H') in ('11-24 22',)}
m2, ck, m1 = cls(M2)(), cls(C1)(), cls(M1)()
tot = {}
for z_in in (2.0, 2.3):
    print("\n--- z_in %.1f ---" % z_in)
    run('BW', m2, z_in, 'm2 (P2-03), print left in')
    run('BW', m2, z_in, 'm2 (P2-03), print hour removed', bad)
    run('BW', m1, z_in, 'm1 jump-robust fit, print in')
    run('DW', ck, z_in, 'crack m1 (P2-04) diesel')
    run('RW', ck, z_in, 'crack m1 (P2-04) RBOB')
