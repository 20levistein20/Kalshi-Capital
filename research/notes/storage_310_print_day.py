"""STORAGE-310 step 3: (A) does the EIA release day move NYH gasoline spot more than other days in 2026?  (B) the 2026 gasoline/distillate
surprise sample (Reuters poll vs EIA) and a print-day regression;  (C) the best-case economics of trading the AAA W ladders on a print.
Inputs are typed below from pages opened with WebFetch on 2026-12-22 (sources in the idea file).  No look-ahead: a release-day return uses the
print of the release day and the previous available print only.  Run from the repo root:  python3 -I research/notes/storage_310_print_day.py .
"""
import sys, json, math, random, statistics as st, datetime as dt
root = sys.argv[1] if len(sys.argv) > 1 else '.'
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
fx = json.load(open(root + '/research/notes/passthrough-406-fixture-2026-12-22.json'))
nyh = {}
for mon, vals in fx['nyh_conventional_daily']['rows']:
    m0 = dt.date.fromisoformat(mon)
    for i, v in enumerate(vals):
        if v is not None: nyh[m0 + dt.timedelta(i)] = v
days = sorted(nyh)
ret = {days[i]: 100 * math.log(nyh[days[i]] / nyh[days[i - 1]]) for i in range(1, len(days)) if (days[i] - days[i - 1]).days <= 4}
# EIA release dates: Wednesday, except Thursday after a Monday federal holiday (and Veterans Day Wed Nov 11 -> Thu Nov 12).
# 12 of these were opened as boereport articles (marked V); the rest follow the rule.
hol_mon = [dt.date(2026, 1, 19), dt.date(2026, 2, 16), dt.date(2026, 5, 25), dt.date(2026, 9, 7), dt.date(2026, 10, 12)]
def release(d):  # d a Wednesday
    if any(0 < (d - h).days <= 3 for h in hol_mon): return d + dt.timedelta(1)
    if d == dt.date(2026, 11, 11): return d + dt.timedelta(1)
    return d
rel = sorted({release(d) for d in days if d.weekday() == 2})
print('NYH daily prints %d (%s .. %s); returns %d; release days in sample %d' % (len(days), days[0], days[-1], len(ret), sum(1 for r in rel if r in ret)))
R = [ret[r] for r in rel if r in ret]
O = [v for d, v in ret.items() if d not in rel]
rms = lambda x: math.sqrt(sum(v * v for v in x) / len(x))
print('(A) rms daily %% change: release days %.2f (n=%d)  other days %.2f (n=%d)  ratio %.2f ; mean |chg| %.2f vs %.2f' % (rms(R), len(R), rms(O), len(O), rms(R) / rms(O), st.mean(abs(v) for v in R), st.mean(abs(v) for v in O)))
random.seed(310)
bs = []
for _ in range(4000):
    a = [random.choice(R) for _ in R]; b = [random.choice(O) for _ in O]
    bs.append(rms(a) / rms(b))
bs.sort()
print('    bootstrap 90%% interval of the rms ratio: [%.2f, %.2f];  P(ratio<=1) = %.2f' % (bs[200], bs[3800], sum(1 for v in bs if v <= 1) / len(bs)))
# also Wednesday-before-release-as-control: same weekday (calendar Wednesdays that are not release days)
W = [ret[d] for d in days if d.weekday() == 2 and d not in rel and d in ret]
print('    calendar Wednesdays that were not release days: n=%d rms %.2f' % (len(W), rms(W) if W else float('nan')))
# excess variance -> implied print-day sd
ex = rms(R) ** 2 - rms(O) ** 2
print('    excess variance on release days: %.2f (%%)^2  -> implied print-induced sd %.2f%% (if positive); a 1.0%% print move is %.0f%% of the release-day variance' % (ex, math.sqrt(ex) if ex > 0 else float('nan'), 100 * 1.0 / rms(R) ** 2))

# (B) 12 weeks: (release date, week ended, gasoline actual, gasoline expected, gasoline level after, distillate actual, expected, level after) in Mbbl
S = [
 ('2026-08-26', '08-21', -2.5, -0.7, 206.8, -2.2, -1.6, 103.4),
 ('2026-10-07', '10-02', +0.4, -1.7, 204.7, 0.0, -2.1, 105.1),
 ('2026-10-15', '10-09', +3.5, -0.5, 208.3, -2.5, -1.6, 102.6),
 ('2026-10-21', '10-16', -2.95, -0.443, 205.3, +1.68, -1.16, 104.3),
 ('2026-10-28', '10-23', +3.9, -0.9, 209.2, -1.5, -0.9, 102.8),
 ('2026-11-04', '10-30', -0.222, +0.153, 209.0, -3.6, -0.1, 99.3),
 ('2026-11-12', '11-06', +1.8, -0.084, 210.8, +4.1, -1.0, 103.3),
 ('2026-11-18', '11-13', +5.2, +1.6, 215.9, +1.6, +1.3, 104.9),
 ('2026-11-25', '11-20', +1.7, +1.7, 217.7, +0.715, +1.3, 105.6),
 ('2026-12-02', '11-27', +1.1, +2.2, 218.8, +1.2, +1.6, 106.8),
 ('2026-12-09', '12-04', +4.4, +1.7, 223.2, +5.9, +1.9, 112.7),
 ('2026-12-16', '12-11', +3.1, +2.1, 226.3, +0.6, +1.7, 113.3),
]
gE = [a - e for _, _, a, e, _, _, _, _ in S]; dE = [a - e for _, _, _, _, _, a, e, _ in S]
gP = [100 * (a - e) / (L - a) for _, _, a, e, L, _, _, _ in S]  # surprise as % of the prior level
dP = [100 * (a - e) / (L - a) for _, _, _, _, _, a, e, L in S]
print('\n(B) 12 prints, Reuters poll vs EIA (Mbbl): gasoline error mean %+.2f sd %.2f rms %.2f | %% of level: mean %+.2f rms %.2f  (Halova 2003-12 sd 1.03%%)' % (st.mean(gE), st.stdev(gE), rms(gE), st.mean(gP), rms(gP)))
print('    distillate error mean %+.2f sd %.2f rms %.2f | %% of level: mean %+.2f rms %.2f  (Halova sd 1.19%%)' % (st.mean(dE), st.stdev(dE), rms(dE), st.mean(dP), rms(dP)))
print('    gasoline error positive (build bigger than expected) in %d of 12; distillate in %d of 12' % (sum(v > 0 for v in gE), sum(v > 0 for v in dE)))
xs, ys = [], []
for (rd, we, *_), g in zip(S, gP):
    d = dt.date.fromisoformat(rd)
    if d in ret: xs.append(g); ys.append(ret[d])
n = len(xs); mx, my = st.mean(xs), st.mean(ys)
sxx = sum((x - mx) ** 2 for x in xs); b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
res = [y - my - b * (x - mx) for x, y in zip(xs, ys)]; se = math.sqrt(sum(r * r for r in res) / (n - 2) / sxx)
corr = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * sum((y - my) ** 2 for y in ys))
print('    print-day NYH gasoline %% change on gasoline surprise (%% of level), n=%d: slope %+.2f (se %.2f), corr %+.2f   [Halova OLS -0.66, ITC -1.25; sign agrees in %d of %d]' % (n, b, se, corr, sum(1 for x, y in zip(xs, ys) if x * y < 0), n))
print('    release-day returns used: ' + ', '.join('%s %+.2f' % (rd[5:], ret[dt.date.fromisoformat(rd)]) for rd, *_ in S if dt.date.fromisoformat(rd) in ret))

# (C) economics of trading the AAA W ladders on a print
print('\n(C) economics per contract on a W-28-type ladder.  Inputs: storage_310_ladder_facts.out.txt (dP/dcentre, spread), storage_310_response_robust.out.txt (same-frame share b0)')
def fee_c(p, C=100):  # engine/fees.py: round_up_to_cent(0.07*C*P*(1-P)) dollars, per contract in cents
    return math.ceil(0.07 * C * p * (1 - p) * 100.0 - 1e-9) / 100.0 / C * 100
ref = {'gas': 2.4801, 'diesel': 3.3708}                      # perp ref in the 09:02Z frame, $/gal
lad = {'gas': dict(dp=11.2, sd=3.56, ask=0.58, b0c=0.15, b0b=0.115), 'diesel': dict(dp=9.5, sd=4.20, ask=0.61, b0c=0.09, b0b=0.063)}
# elasticities (Halova, Kurov, Kucher: own-commodity % price change per 1% unexpected stock change): gasoline OLS .66 ITC 1.25; heating oil OLS .35 ITC .72
el = {'gas': (0.66, 1.25, 1.03, rms(gP)), 'diesel': (0.35, 0.72, 1.19, rms(dP))}   # last two: Halova surprise sd, 2026 12-print rms (% of level)
H = 4.5   # days from the Wed 15:30Z print to the Mon 12-28 15:00Z AAA print the W-28 rungs settle on
def phi(kup, kdn, lag, up):
    h = max(0.0, H - lag); k = kup if up else kdn
    return 1 - (1 - k) ** h
sets = {'P4 prior (k .05/.022, lag 6)': (0.05, 0.022, 6), 'P4 speeds, lag 0': (0.05, 0.022, 0), '406 EB (k .15/.05, lag 0)': (0.15, 0.05, 0)}
for prod in ('gas', 'diesel'):
    L = lad[prod]; e_ols, e_itc, sd_h, sd_26 = el[prod]; bp = ref[prod] * 100
    cost = fee_c(L['ask']) + 0.5
    print('  %s: cost = fee %.2fc at ask %.2f + half-spread 0.5c = %.2fc ; break-even retail-target shift u* = %.2fc ; same-frame ladder share b0 = %.3f central / %.3f lowest ; wholesale %.1fc/gal' % (prod, fee_c(L['ask']), L['ask'], cost, cost / L['dp'], L['b0c'], L['b0b'], bp))
    print('     1-sd print move in wholesale (c/gal): Halova sd %.2f%% of level: OLS %.1f ITC %.1f | 2026 rms %.2f%%: OLS %.1f ITC %.1f' % (sd_h, e_ols * sd_h / 100 * bp, e_itc * sd_h / 100 * bp, sd_26, e_ols * sd_26 / 100 * bp, e_itc * sd_26 / 100 * bp))
    for lab, (kup, kdn, lag) in sets.items():
        for dirn, up in (('wholesale UP  (stock draw) ', True), ('wholesale DOWN (stock build)', False)):
            ph = phi(kup, kdn, lag, up); gap = ph - L['b0b']
            if gap <= 0.02:
                print('     %-28s %s phi(4.5d)=%.2f minus b0 %.3f = %+.2f -> no unpriced share worth a trade' % (lab, dirn, ph, L['b0b'], gap)); continue
            out = []
            for en, e_, sd_ in (('OLS/Halova-sd', e_ols, sd_h), ('ITC/2026-sd', e_itc, sd_26)):
                one = e_ * sd_ / 100 * bp
                zreq = cost / L['dp'] / gap / one
                out.append('%s: 1sd=%.1fc z*=%.2f P(z>=z*, this direction)=%.2f net@1sd %+.1fc net@2sd %+.1fc' % (en, one, zreq, 1 - Phi(zreq), L['dp'] * gap * one - cost, L['dp'] * gap * one * 2 - cost))
            print('     %-28s %s phi(4.5d)=%.2f gap=%+.2f | %s' % (lab, dirn, ph, gap, ' | '.join(out)))
# annual upper bound: EB speeds (the only set with a gap), lowest b0, per product; expected net per week averaged over the normal surprise
print('\n  annual best-case bound: EB speeds lag 0 (fails 406 s second cut-off), ITC elasticity, b0 lowest, 1,000 contracts per print, 50 prints/yr, taker at the ask, hold to settlement')
tot = 0.0
for prod in ('gas', 'diesel'):
    L = lad[prod]; e_ols, e_itc, sd_h, sd_26 = el[prod]; bp = ref[prod] * 100; cost = fee_c(L['ask']) + 0.5
    for sdname, sd_ in (('Halova sd', sd_h), ('2026 rms', sd_26)):
        one = e_itc * sd_ / 100 * bp; acc = 0.0
        for up in (True, False):
            gap = max(0.0, phi(0.15, 0.05, 0, up) - L['b0b'])
            for i in range(1, 500):
                z = i / 100.0; w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 0.01
                net = L['dp'] * gap * z * one - cost
                if net > 0: acc += w * net
        print('    %-6s %-10s expected net per week %.2fc per contract -> $%.0f per year on 1,000 contracts' % (prod, sdname, acc, acc / 100 * 1000 * 50))
        if sdname == '2026 rms': tot += acc / 100 * 1000 * 50
print('    both products, 2026-rms column: $%.0f per year = %.1f%% of a $100,000 desk, before the model-error haircut LESSONS asks for' % (tot, tot / 1000))
# power for a realised-outcome test of the unpriced slope
for prod in ('gas', 'diesel'):
    L = lad[prod]; e_ols, e_itc, sd_h, sd_26 = el[prod]; one = e_itc * sd_26 / 100 * ref[prod] * 100
    for theta in (0.10, 0.20, 0.30):
        n = (2 * L['sd'] / (one * theta)) ** 2
        print('  power %s: realised-outcome slope theta=%.2f with a 1-sd move of %.1fc and outcome sd %.2fc needs n = %.0f prints for 2 s.e.' % (prod, theta, one, L['sd'], n))
for prod, sdc in (('gas', 0.27), ('diesel', 0.26)):
    L = lad[prod]; e_ols, e_itc, sd_h, sd_26 = el[prod]
    for lab, e_, sd_ in (('OLS/Halova sd', e_ols, sd_h), ('ITC/2026 rms', e_itc, sd_26)):
        one = e_ * sd_ / 100 * ref[prod] * 100
        print('  power of the ladder-response measurement b (centre move per wholesale move) %s %s: se = %.2fc/(%.1fc*sqrt(n)) = %.3f at n=8, %.3f at n=16' % (prod, lab, sdc, one, sdc / (one * math.sqrt(8)), sdc / (one * math.sqrt(16))))
