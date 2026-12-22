"""Part A: what the engine's own 30-min bars (data/meta/perp_bars.json) hold today for P2-03 (m2) and P2-04 (crack m1):
joint open-bar counts, the first possible fit, the native fit trajectory with min_bars relaxed (counterfactual, labelled),
and the cost-gate floor. Read-only. python3 -B -I <file> from the repo root."""
import sys, os, json, math, datetime as dt
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
import strategies.p2_spreads.p2_brent_wti_ou_m2 as M2, strategies.p2_spreads.p2_crack_ou_m1 as C1
U = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, U).strftime('%a %m-%d %H:%MZ')
cls = lambda m: [v for v in vars(m).values() if isinstance(v, type) and hasattr(v, 'fit_') and v.__module__ == m.__name__][0]
bw, ck = cls(M2)(), cls(C1)()
bars = json.load(open('data/meta/perp_bars.json'))
CS = {'KXBRENTFUTURE': .01, 'KXWTIFUTURE': .01, 'KXDIESELFUTURE': 1.0, 'KXRBOBFUTURE': 1.0}
LIM = 50e-4
def legs(tk):
    out = {}
    for r in bars[tk]:
        ts, mid, ref, sp, op = (r + [None] * 5)[:5]
        if mid and sp is not None and sp <= LIM * mid:
            out[ts] = (mid / CS[tk], sp / mid * 1e4)
    return out
L = {k: legs(k) for k in CS}
last = max(r[0] for r in bars['KXWTIFUTURE'])
print("bars: first %s last %s (n=%d); data synced to the 10:14Z tick" % (T(bars['KXWTIFUTURE'][0][0]), T(last), len(bars['KXWTIFUTURE'])))
PAIRS = {'BW': ('KXBRENTFUTURE', 1.0), 'DW': ('KXDIESELFUTURE', 42.0), 'RW': ('KXRBOBFUTURE', 42.0)}
S = {}
for name, (a, g) in PAIRS.items():
    ts = sorted(set(L[a]) & set(L['KXWTIFUTURE']))
    S[name] = (ts, [g * L[a][t][0] - L['KXWTIFUTURE'][t][0] for t in ts],
               [L[a][t][1] + L['KXWTIFUTURE'][t][1] for t in ts], [0.5 * (g * L[a][t][0] + L['KXWTIFUTURE'][t][0]) for t in ts])
    print(name, "joint open bars:", len(ts), "first", T(ts[0]), "last", T(ts[-1]), "| 96 needed (series) -> missing", max(0, 96 - len(ts)),
          "| median leg-spread sum %.1f bps" % sorted(S[name][2])[len(ts) // 2])
# open slots per UTC day / hour pattern
print("\njoint open (BW) slots per UTC date:")
day = {}
for t in S['BW'][0]:
    d = dt.datetime.fromtimestamp(t, U); day.setdefault(d.strftime('%a %m-%d'), []).append(d.hour + d.minute / 60)
for d, h in day.items(): print(" ", d, len(h), "slots, hours %.1f-%.1f" % (min(h), max(h)), "gaps:", [x for x in [a for a in [i / 2 for i in range(48)]] if min(h) <= x <= max(h) and x not in h])

def gate(name, fitter, ts, s, spsum, lev, i, min_bars, z_in=2.0, hl_min=4.0):
    """Entry rule of the bots at bar i: fit on joint bars up to and including i, s_now = bar i."""
    w = s[:i + 1][-336:]
    fitter.p.min_bars = min_bars
    f = fitter.fit_(w + [s[i]])
    if f is None: return {'fit': False}
    z = (s[i] - f['mu']) / f['sd']
    dev = abs(s[i] - f['mu'])
    gain = (1 - 0.3 / abs(z)) * dev / lev[i] * 1e4 if z else 0
    cost = 48.0 + spsum[i]
    return {'fit': True, 'z': z, 'hl': f['hl'], 'sd': f['sd'], 'mu': f['mu'], 't': f['t'], 'gain': gain, 'need': 1.1 * cost,
            'z_ok': z_in <= abs(z) < 4.0, 'hl_ok': hl_min <= f['hl'] <= 240.0, 'cost_ok': gain >= 1.1 * cost}
print("\n== STRICT replay of the entry rule on the bars the engine holds (min_bars 96): fits possible =",
      {n: max(0, len(S[n][0]) - 96 + 1) for n in S}, "-> the rule has fired 0 times and could not have")
for mb in (24, 48):
    print("\n== COUNTERFACTUAL min_bars=%d on the same bars (warm-up cut, in-sample, NOT what the bot does)" % mb)
    for n in S:
        ts, s, sp, lev = S[n]
        fitter = bw if n == 'BW' else ck
        rows = [(i, gate(n, fitter, ts, s, sp, lev, i, mb)) for i in range(len(ts))]
        fits = [(i, r) for i, r in rows if r['fit']]
        zs = [abs(r['z']) for i, r in fits]
        print(n, "fit usable on %d of %d bars" % (len(fits), len(rows)),
              "| max|z| %.2f" % (max(zs) if zs else float('nan')),
              "| |z|>=2: %d | and hl in [4,240]: %d | and cost gate: %d" % (sum(r['z_ok'] for i, r in fits), sum(r['z_ok'] and r['hl_ok'] for i, r in fits),
                                                                       sum(r['z_ok'] and r['hl_ok'] and r['cost_ok'] for i, r in fits)),
              "| hl range %s bars" % str((round(min(r['hl'] for i, r in fits), 1), round(max(r['hl'] for i, r in fits), 1)) if fits else None),
              "| sd range %s" % str((round(min(r['sd'] for i, r in fits), 3), round(max(r['sd'] for i, r in fits), 3)) if fits else None))
        if n == 'BW' and mb == 48:
            print("   BW fit trajectory every 4th usable bar (idx, time, z, hl bars, sd, mu):")
            for i, r in fits[::4]: print("   ", i, T(ts[i]), "z %.2f hl %.1f sd %.3f mu %.2f t %.2f" % (r['z'], r['hl'], r['sd'], r['mu'], r['t']))

# cost gate floor: sd needed for entry at |z| (gain = (z-0.3)*sd/leg*1e4 >= 1.1*cost)
print("\n== cost-gate floor: minimum fitted sd ($/bbl) for an entry at |z|, from median costs and levels in the bars")
for n in S:
    ts, s, sp, lev = S[n]
    cost = 48.0 + sorted(sp)[len(sp) // 2]; L0 = sorted(lev)[len(lev) // 2]
    row = {z: round(1.1 * cost * L0 / 1e4 / (z - 0.3), 3) for z in (2.0, 2.3, 3.0, 3.99)}
    print(n, "median round-trip cost %.1f bps (48 fees + spreads), leg value $%.1f/bbl" % (cost, L0), "min sd at |z| =", row)

# ---- projection of the first possible fit (joint open slots follow the Monday 12-21 pattern: 45 of 48 slots, 21:30/22:00/22:30 closed)
print("\n== earliest tick at which a fit (and so an entry) is possible: 96th joint open bar")
mon = {t for t in S['BW'][0] if dt.datetime.fromtimestamp(t, U).strftime('%m-%d') == '12-21'}
pattern = sorted({((t % 86400) / 1800) for t in mon})            # slot-of-day indices open on Monday
n = len(S['BW'][0]); t = S['BW'][0][-1]
while n < 96:
    t += 1800
    if ((t % 86400) / 1800) in pattern: n += 1
print("96th joint open bar projected at slot", T(t), "(slow tick runs inside that 30-min slot)  [needs Wed pattern = Mon pattern]")
# bars each later day; ticks before the idle retire (Sun 12-27 00:0xZ), no holiday effect assumed, then with Thu 12-24 products closed from 18:45Z / Fri 12-25 closed
def count(t0, t1, closed=lambda t: False):
    k = 0; t = t0
    while t < t1:
        if ((t % 86400) / 1800) in pattern and not closed(t): k += 1
        t += 1800
    return k
idle = dt.datetime(2026, 12, 27, 0, 0, tzinfo=U).timestamp()
def wk(t): return (int(t // 86400) + 3) % 7
def friclose(t): return (wk(t) == 4 and (t % 86400) / 3600 >= 22 - 2) or wk(t) in (5,) or (wk(t) == 6 and (t % 86400) / 3600 < 23)
print("30-min ticks with a usable fit between first fit and the idle retire (Sun 12-27 00:00Z):",
      "pattern-only (no weekend/holiday effect) =", count(t, idle),
      "| with the Friday-close rule (flat/no entry from Fri 20:00Z, weekend closed) =", count(t, idle, friclose),
      "| and with Fri 12-25 wholly out (Christmas) =", count(t, idle, lambda x: friclose(x) or wk(x) == 4))
