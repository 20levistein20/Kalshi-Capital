"""P7 copper artefact check, (a)/(c) timing: when did each perp start moving, and did they move on the same ticks as copper?
Tape: engine.perptape.stitch (2-min ticks, [ts,bid,ask,last,ref]); prints: engine.panel.perp_prints. TTF has neither (not on the tape or print file)."""
import sys, math, datetime as dt, statistics as st, collections
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
tape = perptape.stitch(D, start=U('2026-12-30 23:00'), end=U('2026-12-31 23:59'))
tape = {k: v for k, v in tape.items()}
def at(rows, t): return [r for r in rows if r[0] <= t][-1]
print('== copper day path (tape ref at the hour)')
for h in range(0, 24):
    r = at(tape['KXCOPPERPERP'], U('2026-12-31 %02d:00' % h) + 20)
    print('%02d:00 ref %.4f (tick %s)' % (h, r[4], Z(r[0])))
print('last tape tick', Z(tape['KXCOPPERPERP'][-1][0]), tape['KXCOPPERPERP'][-1][4])
for a in ('21:50', '22:00'):
    r = at(tape['KXCOPPERPERP'], U('2026-12-31 ' + a)); print('ref at', a, r[4], Z(r[0]))

print('\n== per-perp: ref log return over 4 windows (pct)')
wins = [('02:29', '02:41'), ('02:41', '02:49'), ('02:49', '03:29'), ('02:29', '03:29'), ('03:29', '04:29')]
print('%-16s' % 'perp', ' '.join('%s-%s' % w for w in wins), '  | corr of 2-min ref returns with copper, 02:40-03:35')
cu = [r for r in tape['KXCOPPERPERP'] if U('2026-12-31 02:40') <= r[0] < U('2026-12-31 03:35')]
for k in sorted(tape):
    if k.startswith('_'): continue
    o = []
    for a, b in wins:
        x, y = at(tape[k], U('2026-12-31 ' + a)), at(tape[k], U('2026-12-31 ' + b))
        o.append(100 * math.log(y[4] / x[4]))
    # correlation of 2-min changes, matching on tick index (same tick ts +-5 s)
    rk = {int(r[0] // 10): r for r in tape[k]}
    pairs = []
    for a, b in zip(cu, cu[1:]):
        ra = next((rk[x] for x in (int(a[0] // 10) + d for d in (0, -1, 1)) if x in rk), None); rb = next((rk[x] for x in (int(b[0] // 10) + d for d in (0, -1, 1)) if x in rk), None)
        if ra and rb: pairs.append((math.log(b[4] / a[4]), math.log(rb[4] / ra[4])))
    if len(pairs) > 5 and k != 'KXCOPPERPERP':
        x, y = zip(*pairs); mx, my = st.mean(x), st.mean(y)
        c = sum((p - mx) * (q - my) for p, q in pairs) / math.sqrt(sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y))
    else: c = float('nan')
    print('%-16s' % k, ' '.join('%11.3f' % v for v in o), '  | %.2f (n=%d)' % (c, len(pairs)))

print('\n== prints: 1-minute VWAP path per perp, minute of the largest 1-minute |log change| and the first minute with a >=0.5% move vs the 02:00-02:30 VWAP, window 02:30-03:30Z')
pr = panel.perp_prints(D, U('2026-12-31 02:00'), U('2026-12-31 03:31'))
by = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0]))
for p in pr:
    m = int(p['ts'] // 60) * 60; x = by[p['t']][m]; x[0] += p['px'] * p['n']; x[1] += p['n']
for k in sorted(by):
    ser = {m: v[0] / v[1] for m, v in by[k].items() if v[1] > 0}
    base = [ser[m] for m in ser if m < U('2026-12-31 02:30')]
    if not base: print(k, 'no prints before 02:30'); continue
    b0 = st.mean(base)
    ms = sorted(m for m in ser if m >= U('2026-12-31 02:30'))
    steps = [(abs(math.log(ser[b] / ser[a])), a, b) for a, b in zip(ms, ms[1:]) if b - a == 60]
    big = max(steps) if steps else None
    first = next((m for m in ms if abs(math.log(ser[m] / b0)) >= 0.005), None)
    vol = sum(v[1] for m, v in by[k].items() if U('2026-12-31 02:30') <= m < U('2026-12-31 03:30'))
    vol0 = sum(v[1] for m, v in by[k].items() if U('2026-12-31 01:30') <= m < U('2026-12-31 02:30'))
    nm = sum(1 for m in ms if m < U('2026-12-31 03:30'))
    print('%-16s base VWAP 02:00-02:30 %.4f | first minute >=0.5%% away: %s | largest 1-min step %.3f%% at %s->%s | minutes with prints 02:30-03:30: %d | contracts 02:30-03:30: %.0f (previous hour %.0f)' % (
        k, b0, Z(first)[:5] if first else 'none', 100 * big[0] if big else float('nan'), Z(big[1])[:5] if big else '-', Z(big[2])[:5] if big else '-', nm, vol, vol0))
print('\n== copper: largest single print-to-print price steps 02:40-03:35 (prints are recorded every ~5 min, so adjacent prints may straddle recorder gaps)')
cp = [p for p in pr if p['t'] == 'KXCOPPERPERP' and U('2026-12-31 02:40') <= p['ts'] < U('2026-12-31 03:31')]
sp = sorted(((abs(math.log(b['px'] / a['px'])), Z(a['ts']), a['px'], Z(b['ts']), b['px'], b['n']) for a, b in zip(cp, cp[1:])), reverse=True)[:5]
for s in sp: print(s)
print('prints in window', len(cp), '; max abs 1-print step %.3f%%' % (100 * sp[0][0]))
