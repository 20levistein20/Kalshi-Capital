"""PASSTHROUGH family 2026-12-25: is there a day-of-week pattern in the AAA daily change (a calendar quirk in how the print is built), and could it be traded?
Run: python3 -I -W ignore research/notes/passthrough-20261225-monday.py (repo root). Read only: p4-aaa-history-2026-12-24-d24/{gas,diesel}_prints.csv (58-59 contiguous daily prints built from connector `result` fields by the P4 quant).
Post-hoc look (the pattern was seen in passthrough-20261225-due-checks.out.txt first): ONE contrast declared up front here, Monday change minus the mean change of the other six days of the SAME ISO week (removes the trend regime).
Then: exact sign-flip/permutation test over weeks, per fuel; then what the ladder pays for it."""
import csv, datetime as dt, statistics as st, random, math, collections
R = '/home/claude/kalshi-capital/'
random.seed(7)
SD = {}
def prints(nm):
    return {r['date']: float(r['mid']) * 100 for r in csv.DictReader(open(R + 'research/notes/p4-aaa-history-2026-12-24-d24/%s_prints.csv' % nm))}
for nm in ('gas', 'diesel'):
    p = prints(nm); ds = sorted(p)
    ch = {}
    for i in range(1, len(ds)):
        a, b = dt.date.fromisoformat(ds[i - 1]), dt.date.fromisoformat(ds[i])
        if (b - a).days == 1: ch[b] = p[ds[i]] - p[ds[i - 1]]
    wk = collections.defaultdict(dict)
    for d, c in ch.items():
        iso = d.isocalendar(); wk[(iso[0], iso[1])][d.isoweekday()] = c
    diffs = []; print('\n%s: ISO weeks with Monday and the other six days all present' % nm)
    for k, v in sorted(wk.items()):
        if len(v) == 7:
            others = st.mean(v[i] for i in range(2, 8)); diffs.append(v[1] - others)
            print('  week %s Mon %+.2f  others mean %+.2f  Mon - others %+.2f' % (k, v[1], others, v[1] - others))
    SD[nm] = st.stdev(diffs)
    n = len(diffs); m = st.mean(diffs); se = st.stdev(diffs) / math.sqrt(n)
    # exact sign-flip test on the paired weekly differences (null: Monday exchangeable with the rest of its week -> sign of diff symmetric)
    cnt = 0
    for mask in range(2 ** n):
        s = sum(d if (mask >> i) & 1 else -d for i, d in enumerate(diffs)) / n
        if abs(s) >= abs(m) - 1e-12: cnt += 1
    print('%s: n weeks %d, mean Mon - rest-of-week %+.2fc, se %.2fc, positive weeks %d of %d, exact two-sided sign-flip p = %.4f' % (nm, n, m, se, sum(d > 0 for d in diffs), n, cnt / 2 ** n))
    mons = [c for d, c in ch.items() if d.isoweekday() == 1]
    print('%s: Monday changes %s' % (nm, ['%+.2f' % x for x in mons]))
print('\nWhat it is worth. A Monday D print that is 1.1c less negative than an ordinary day is a CENTRE shift of ~1c on the Monday D ladder only if the ladder prices an ordinary day; the D ladder at the close is sharp to 0.1-0.4c (CRACK-208, OVERREACT-837),')
print('so the ladder already prices it by the close (12-21 is the one Monday inside the ledger frames: change +0.01c vs 12-20 in the CSV, the ladder was sharp that close). The only place it could matter is the listing window of the Monday D event (Sunday ~13:05Z, lead 15.8h, gas centre error 0.98c, SPREADMR-211) and the')
print('weekly (W) Monday ladders 4-7 days out; both are the clusters of SPREADMR-211 / PASSTHROUGH-407 and arrive one per week: 11 Mondays by 2027-03-08.')
sd = SD['gas']
print('Power: weekly paired-difference sd %.2fc (gas); to see a 1.0c / 0.5c ladder-centre bias at 2 se: %d / %d weekly clusters (and a 0.1c break-even bias, PASSTHROUGH-407: %d)' % (sd, math.ceil((2 * sd / 1.0) ** 2), math.ceil((2 * sd / .5) ** 2), math.ceil((2 * sd / .1) ** 2)))
print('Weeks 45-48 carry the gas effect (+1.92 +1.58 +1.83 +1.50, mean +1.71); weeks 49-52 average +0.22 (+-0.5 .. +0.9): the pattern fades as the fall slows, diesel shows ~none. One regime, 7 weeks, post-hoc.')
