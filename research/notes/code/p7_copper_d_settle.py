"""P7 copper artefact check, part (d): Kalshi's own settlement prints (meta/settle_values.json) for every filed copper event,
against the perp ref at each close (tape archive where it exists, else 30-min frames), and the 12-31 rung results (meta/settled.json)
against the print. Rule text (meta/rules.json): resolution source is 'Pyth - Copper', 1-minute candle close at 5:00 PM EST."""
import sys, json, re, datetime as dt
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%m-%d %H:%M:%S')
sv = json.load(open(D / 'meta' / 'settle_values.json'))
ev = {k: v for k, v in sv.items() if 'COPPER' in k}
tape = perptape.stitch(D, start=U('2026-12-20 00:00'), end=U('2026-12-31 23:59'), tickers=['KXCOPPERPERP'])['KXCOPPERPERP']
frm = [(f['ts'], f['perps']['P:KXCOPPERPERP']) for f in panel.frames(D, start=U('2026-12-20 00:00'), end=U('2026-12-31 23:59')) if 'P:KXCOPPERPERP' in f.get('perps', {})]
print('tape from', Z(tape[0][0]), 'to', Z(tape[-1][0]), 'n', len(tape), '; frames n', len(frm), 'from', Z(frm[0][0]))
print('%-26s %-15s %6s %4s | tape ref before close (age s) / after (age s) | frame ref before close (age s) | print - ref_before(bp)' % ('event', 'close UTC', 'print', 'n'))
rows = []
for k in sorted(ev, key=lambda x: ev[x]['close']):
    v = ev[k]; c = v['close']
    b = [r for r in tape if r[0] <= c]; a = [r for r in tape if r[0] > c]
    fb = [x for x in frm if x[0] <= c]
    tb = b[-1] if b and c - b[-1][0] < 600 else None
    ta = a[0] if a and a[0][0] - c < 600 else None
    fbb = fb[-1] if fb and c - fb[-1][0] < 3600 else None
    ref_b = tb[4] if tb else (fbb[1]['ref'] if fbb else None)
    print('%-26s %-15s %6.2f %4d | %s / %s | %s | %s' % (
        k, Z(c)[:11], v['v'], v['n'],
        ('%.4f (%d)' % (tb[4], c - tb[0])) if tb else 'n/a', ('%.4f (%d)' % (ta[4], ta[0] - c)) if ta else 'n/a',
        ('%.4f (%d)' % (fbb[1]['ref'], c - fbb[0])) if fbb else 'n/a',
        ('%.1f' % (1e4 * (v['v'] / ref_b - 1))) if ref_b else 'n/a'))
    if ref_b: rows.append(1e4 * (v['v'] / ref_b - 1))
import statistics as st
print('\nprint vs ref-before-close, bp: n=%d mean %.1f sd %.1f maxabs %.1f' % (len(rows), st.mean(rows), st.pstdev(rows), max(map(abs, rows))))
print('print precision: all prints are on a 0.01 grid:', all(abs(v['v'] * 100 - round(v['v'] * 100)) < 1e-6 for v in ev.values()), '(so +-0.5c = +-%.0f bp at 5.5)' % (1e4 * 0.005 / 5.5))

print('\n== rung results for the 12-31 copper events (meta/settled.json: [yes payout, settle ts]); strikes vs the print 6.02')
st_ = json.load(open(D / 'meta' / 'settled.json'))
for series, evk in (('KXCOPPERD', 'K:KXCOPPERD-26DEC3117'), ('KXCOPPERW', 'K:KXCOPPERW-26DEC3117'), ('KXCOPPERMON', 'K:KXCOPPERMON-26DEC3117')):
    rs = sorted((float(k.rsplit('-T', 1)[1]), v[0]) for k, v in st_.items() if k.startswith(evk + '-T'))
    if not rs: print(series, 'no settled rungs'); continue
    p = ev[evk]['v']
    bad = [(s, r) for s, r in rs if (r == 1.0) != (p > s)]
    print('%s: rungs %d, strikes %.2f..%.2f, YES rungs %d, highest YES strike %s, lowest NO strike %s, rungs inconsistent with "above %.2f" : %s' % (
        series, len(rs), rs[0][0], rs[-1][0], sum(1 for s, r in rs if r == 1.0), max([s for s, r in rs if r == 1.0], default=None), min([s for s, r in rs if r == 0.0], default=None), p, bad))
print('\n== touch markets (Pyth 1-min closes after 5:20 PM ET Dec 9 .. 12 AM ET Jan 1): settled so far?')
for pre in ('KXCOPPERHIGHM-31DEC26', 'KXCOPPERLOWM-31DEC26'):
    rs = sorted((k, v) for k, v in st_.items() if k.startswith('K:' + pre))
    print(pre, 'settled rungs on file:', len(rs), rs[:20])
