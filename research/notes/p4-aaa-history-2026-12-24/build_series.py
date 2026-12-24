# Build the extended AAA gas / diesel daily series. Run from repo root:
#   python3 -I research/notes/p4-aaa-history-2026-12-24/build_series.py
# Inputs (read only): the 2026-12-22 CSVs/JSON and connector_results_2026-12-24.json (this run's get_market reads).
# New dates get their bracket (lo, hi] from rung results: lo = largest strike with YES, hi = smallest strike with NO
# (YES iff print > strike). Rung results for the same ticker from the 2026-12-22 run are merged in (flagged).
import csv, json, re, os
OLD = 'research/notes/p4-aaa-history-2026-12-22/'
NEW = 'research/notes/p4-aaa-history-2026-12-24/'
MON = {'OCT': 10, 'NOV': 11, 'DEC': 12}
obs = {'gas': {}, 'diesel': {}}   # date -> {strike: (yes?, origin)}
def add(kind, tk, yes, origin):
    m = re.match(r'KX(AAAGAS|DIESEL)D-26([A-Z]{3})(\d\d)-T?([\d.]+)$', tk)
    date = '2026-%02d-%s' % (MON[m.group(2)], m.group(3)); k = float(m.group(4))
    obs[kind].setdefault(date, {})[k] = (yes, origin)
cr = json.load(open(NEW + 'connector_results_2026-12-24.json'))['calls']
for c in cr:
    if c['outcome'] in ('yes', 'no'):
        add('gas' if 'AAAGAS' in c['ticker'] else 'diesel', c['ticker'], c['outcome'] == 'yes', '2026-12-24')
# carry 2026-12-22 run results for the same new dates (needed for the lower bound of gas 10-30)
g = json.load(open(OLD + 'gas_results.json'))['results']
for tk, v in g.items():
    if v in (0, 1) and re.search(r'26(OCT|DEC2[2-9])', tk): add('gas', tk, bool(v), '2026-12-22')
dz = json.load(open(OLD + 'diesel_results.json'))['results']
for tk, v in dz.items():
    if v in ('yes', 'no') and re.search(r'26(OCT|DEC2[2-9])', tk): add('diesel', tk, v == 'yes', '2026-12-22')
def bracket(kind, date):
    o = obs[kind][date]
    yes = [k for k, (y, _) in o.items() if y]; no = [k for k, (y, _) in o.items() if not y]
    lo = max(yes) if yes else None; hi = min(no) if no else None
    assert lo is None or hi is None or lo < hi, (kind, date, 'non-monotone')
    return lo, hi, o
rows = {'gas': [], 'diesel': []}
log = []
for kind in ('gas', 'diesel'):
    for date in sorted(obs[kind]):
        if date < '2026-10-27' or date > '2026-12-23' or ('2026-11-01' <= date <= '2026-12-21'): continue
        lo, hi, o = bracket(kind, date)
        carried = any(org == '2026-12-22' for _, (_, org) in o.items())
        log.append((kind, date, lo, hi, 'uses 12-22 run rung' if carried else ''))
        if lo is None or hi is None: continue
        rows[kind].append((date, lo, hi, 'connector-2026-12-24' + ('+prior12-22rung' if carried else '')))
# old rows
def old(kind):
    f = 'gas_prints.csv' if kind == 'gas' else 'diesel_prints.csv'
    out = []
    for r in csv.DictReader(open(OLD + f)):
        src = r.get('source') or 'connector'
        out.append((r['date'], float(r['lo']), float(r['hi']), 'prior-2026-12-22:' + src))
    return out
for kind in ('gas', 'diesel'):
    allr = sorted(old(kind) + rows[kind])
    # contiguity check
    import datetime as dt
    ds = [dt.date.fromisoformat(r[0]) for r in allr]
    assert all((ds[i+1]-ds[i]).days == 1 for i in range(len(ds)-1)), 'gap in %s' % kind
    with open(NEW + ('gas_prints.csv' if kind == 'gas' else 'diesel_prints.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['date', 'lo', 'hi', 'mid', 'width', 'source'])
        for d, lo, hi, s in allr:
            w.writerow([d, '%.4f' % lo, '%.4f' % hi, '%.5f' % ((lo+hi)/2), '%.4f' % (hi-lo), s])
    print(kind, len(allr), allr[0][0], allr[-1][0])
for l in log: print(l)
