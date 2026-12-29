"""P5 quant 2026-12-29 (bell A), answers to the 12-29 08:10Z trader requests 1 and 2. Read-only on data/ (engine.panel).
Run from the repo root: python3 -I research/notes/p5-silver-ref-and-race-stop-2026-12-29.py
Part 1: silver perp `ref_ts` age at every recorded frame since 12-24 (the stale_ref window, from data).
Part 2: replay P5-02's EXIT rule (p5_touch_race.on_tick, held branch) over its one round trip, on the recorded frames,
        using the strategy's own model() with a stub context. Vol0 = realized_vol of the trailing 336 frame refs
        (30-minute frames, the bot's n_bars; the live bot reads engine bars, so this is an approximation, stated).
n = 1 round trip: a plumbing check of the exit rule, NOT evidence of edge."""
import sys, time, math, types
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
from engine.sdk import realized_vol
import importlib.util
spec = importlib.util.spec_from_file_location('race', 'strategies/p5_path/p5_touch_race.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
T0 = 1798094027.0          # P5-02 buy fill, 12-24 06:33:47Z
T1 = 1798471748.9          # P5-02 sell fill, 12-28 15:29:08Z
MID = 'K:KXGOLDHIT-30DEC272359-3500V3850-YES'
iso = lambda t: time.strftime('%m-%d %H:%MZ', time.gmtime(t))
fr = list(panel.frames(Path('data'), start=T0 - 8 * 86400))
print('frames', len(fr), iso(fr[0]['ts']), '->', iso(fr[-1]['ts']))

# ---- Part 1: silver ref age
print('\n== PART 1: silver perp reference age (ts - ref_ts), frames from 12-24 00:00Z ==')
cut = 1798070400.0
st, run = [], None
for f in fr:
    if f['ts'] < cut: continue
    p = (f.get('perps') or {}).get('P:KXSILVERPERP')
    if not p or not p.get('ref_ts'): continue
    age = f['ts'] - p['ref_ts']
    stale = age > 3 * 3600
    if stale and run is None: run = [f['ts'], f['ts'], age, age]
    elif stale: run[1] = f['ts']; run[3] = age
    elif run is not None: st.append(run + [f['ts']]); run = None
if run: st.append(run + [None])
n = sum(1 for f in fr if f['ts'] >= cut and (f.get('perps') or {}).get('P:KXSILVERPERP'))
print('frames with a silver perp row:', n)
for a, b, a0, a1, e in st:
    print('  stale (>3h) from', iso(a), 'age', round(a0 / 3600, 1), 'h  to', iso(b), 'age', round(a1 / 3600, 1), 'h; first clean frame', iso(e) if e else 'none yet')
if not st: print('  no stale run')

# ---- Part 2: exit-rule replay
print('\n== PART 2: P5-02 exit rule replay on the one round trip ==')
class P: pass
bot = object.__new__(mod.TouchRace)
bot.p = types.SimpleNamespace(**mod.TouchRace.PARAMS)
def run(min_edge_label, p_over=None):
    pp = dict(mod.TouchRace.PARAMS)
    if p_over: pp.update(p_over)
    bot.p = types.SimpleNamespace(**pp)
    refs = []        # (ts, S) trailing
    out = []
    for f in fr:
        g = (f.get('perps') or {}).get('P:KXGOLDPERP')
        if not g: continue
        cs = g.get('cs') or 1.0
        S = (g.get('ref') or 0) / cs
        if S > 0: refs.append((f['ts'], S))
        if f['ts'] < T0 - 1 or f['ts'] > T1 + 3600: continue
        bars = refs[-336:]
        vol = realized_vol(bars) if len(bars) >= pp['min_bars'] else None
        m = next((x for x in f['markets'] if x['id'] == MID), None)
        if m is None or vol is None: continue
        mk = types.SimpleNamespace(series=m['series'], id=m['id'], event=m.get('event'), close=m['close'])
        ctx = types.SimpleNamespace(now=f['ts'])
        r = bot.model(ctx, mk, S, vol)
        nb = m.get('nb'); na = m.get('na')
        if r is None:
            out.append((f['ts'], S, vol, None, nb, na, False)); continue
        pyes = 0.5 * (r[0] + r[1]); fair = 1 - pyes
        fire = bool(nb) and (fair < nb - pp['take_gap'] or fair < 0.38 - pp['stop_gap'])
        out.append((f['ts'], S, vol, fair, nb, na, fire))
    return out
for lab, ov in (('default params (min_edge 0.06; the exit does not read min_edge)', None), ('min_edge 0.075', {'min_edge': 0.075})):
    o = run(lab, ov)
    fires = [x for x in o if x[6]]
    print('\n', lab, '| frames evaluated', len(o), '| model None on', sum(1 for x in o if x[3] is None))
    print('  first exit firing:', iso(fires[0][0]) if fires else 'never', '| firing frames:', len(fires))
    print('  ts            gold    vol   fairNO  nb    na  fire')
    for x in o[::6]:
        print('  %s %7.1f %.3f %6s %5s %5s %s' % (iso(x[0]), x[1], x[2], '%.3f' % x[3] if x[3] is not None else 'None', x[4], x[5], x[6]))
    near = [x for x in o if abs(x[0] - T1) < 5400]
    print('  frames within 90 min of the real exit (15:29:08Z):')
    for x in near:
        print('   %s gold %.1f fairNO %s nb %s fire %s' % (iso(x[0]), x[1], '%.3f' % x[3] if x[3] is not None else 'None', x[4], x[6]))
