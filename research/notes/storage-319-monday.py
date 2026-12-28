"""STORAGE-319 step 1: the ladder's fitted centre c and sd s at fixed leads before the close, per KXNATGASD event, with the print.
Groups: Monday closes (the print is 3 calendar days after the previous trading print, a weekend between) vs Tue/Wed/Thu closes.
Read-only. python3 -I research/notes/storage-319-monday.py (from repo root)."""
import sys, math, datetime as dt, statistics as st, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'research/notes')
import importlib.util
spec = importlib.util.spec_from_file_location('s319', 'research/notes/storage-319-fit.py'); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
ev = S.load()
LEADS = [36, 30, 24, 18, 12, 6, 3]
def near(frames, close, lead, tol=1.0):
    """frame whose lead is closest to `lead` hours (within tol), fit must pass."""
    best = None
    for ts in frames:
        l = (close - ts) / 3600
        if abs(l - lead) <= tol and (best is None or abs(l - lead) < abs(best[0] - lead)):
            fr = S.fit(frames[ts])
            if fr: best = (l, fr)
    return best
rows = []
for e, d in sorted(ev.items(), key=lambda kv: kv[1].get('close', 0)):
    if d['series'] != 'KXNATGASD' or d.get('print') is None: continue
    day = dt.datetime.fromtimestamp(d['close'], S.ET).date()
    rec = dict(e=e, day=day, wd=day.weekday(), print=d['print'])
    for L in LEADS:
        rec[L] = near(d['frames'], d['close'], L)
    rows.append(rec)
print('daily events with a print and history frames:', len(rows))
for L in LEADS:
    n = {w: sum(1 for r in rows if r['wd'] == w and r[L]) for w in range(5)}
    print('lead %2dh fitted events by weekday Mon..Fri' % L, n)
# z by lead and group
def zs(rows, L):
    out = []
    for r in rows:
        if r[L]:
            c, s, n = r[L][1]
            out.append((r['day'], (r['print'] - c) / s, s / c, c, r['print']))
    return out
print()
print('lead | group | n | mean z | rms z | mean s/c %% | mean (print-c)/c %%')
for L in LEADS:
    for name, sel in (('Mon', lambda r: r['wd'] == 0), ('Tue-Thu', lambda r: r['wd'] in (1, 2, 3))):
        z = zs([r for r in rows if sel(r)], L)
        if len(z) < 2: print(L, name, len(z)); continue
        print('%3dh %-8s %2d  %+.2f  %.2f  %.2f%%  %+.2f%%' % (L, name, len(z), st.mean(a[1] for a in z), math.sqrt(sum(a[1] ** 2 for a in z) / len(z)), 100 * st.mean(a[2] for a in z), 100 * st.mean((a[4] - a[3]) / a[3] for a in z)))

print()
print('=== by weekday: mean z (print - centre)/s at each lead; n; and mean (print-c)/c in %')
for L in LEADS:
    line = []
    for w, nm in ((0, 'Mon'), (1, 'Tue'), (2, 'Wed'), (3, 'Thu')):
        z = zs([r for r in rows if r['wd'] == w], L)
        if z: line.append('%s n%2d z%+.2f (%+.2f%%)' % (nm, len(z), st.mean(a[1] for a in z), 100 * st.mean((a[4] - a[3]) / a[3] for a in z)))
    print('%3dh  ' % L + ' | '.join(line))
