#!/usr/bin/env python3 -I
"""Compare my blind implementation (p8-m6-blind-2026-12-24.py) with the real m6 PerpLadderMaker on the same frames.
Run AFTER the blind output was written. Writes p8-m6-blind-compare-2026-12-24.out.txt."""
import importlib.util, os, sys, io, contextlib
ROOT = '/home/claude/kalshi-capital'
sys.path.insert(0, ROOT)
from engine.model import Market

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

mine = load('research/notes/p8-m6-blind-2026-12-24.py', 'mine')
real = load('strategies/p8_flow/p8_perp_ladder_maker_m6.py', 'm6')

class Ctx:
    def __init__(self, now, memory, markets, S):
        self.now, self.memory, self.markets, self._S = now, memory, markets, S
    def perp(self, t): return {'open': True, 'ref': self._S, 'cs': 1.0}
    def perp_hist(self, *a, **k): return []
    def perp_mid(self, *a, **k): return self._S

def mk(r, i):
    return Market({'id': 'K:%s-%d' % (r['event'], i), 'event': r['event'], 'series': 'KXWTI', 'close': r['close'],
                   'yb': r['yb'], 'ya': r['ya'], 'strike': {'type': r['type'], 'floor': r['floor'], 'cap': None}})

def compare(label, frames, out):
    botA, botB = real.PerpLadderMaker(), real.PerpLadderMaker()     # A: roll_shift only (coarse cap); B: fair_inputs (sigma cap)
    memA, memB = {}, {}
    sh = mine.Shifter()
    out.append('== %s' % label)
    out.append('# frame time | mine_raw real_roll_shift diff | mine_shift real_fair_shift diff | mine_n real_n')
    mxr = mxs = 0.0; nd = 0
    for i, fr in enumerate(frames):
        r = sh.step(fr['now'], fr['S'], fr['rungs'])
        mkts = [mk(x, j) for j, x in enumerate(fr['rungs'])]
        a = botA.roll_shift(Ctx(fr['now'], memA, mkts, fr['S']), 'KXWTI', fr['S'])
        fi = botB.fair_inputs(Ctx(fr['now'], memB, mkts, fr['S']), 'KXWTI', 'KXWTIFUTURE')
        b = (fi[0] - fr['S']) if fi else float('nan')
        nreal = memB.get('roll', {}).get('KXWTI', {}).get('n', 0)
        dr, ds = r['raw'] - a, r['shift'] - b
        mxr, mxs = max(mxr, abs(dr)), max(mxs, abs(ds))
        flag = ''
        if abs(dr) > 1e-9 or abs(ds) > 1e-9 or r['n'] != nreal:
            nd += 1; flag = '  <-- DIFF'
        out.append('%02d %s | %.9f %.9f %+.2e | %.9f %.9f %+.2e | %d %d%s' % (
            i, mine.utc(fr['now']), r['raw'], a, dr, r['shift'], b, ds, r['n'], nreal, flag))
    out.append('frames=%d max|raw diff|=%.3e max|final shift diff|=%.3e frames_flagged(>1e-9 or n differs)=%d' % (len(frames), mxr, mxs, nd))
    return len(frames), mxr, mxs, nd

if __name__ == '__main__':
    out = []; tot = {}
    tot['main'] = compare('SYNTHETIC main', mine.synth_frames(None), out)
    tot['dup'] = compare('SYNTHETIC variant (frames 14,15,30 carry a 2nd event at c0)', mine.synth_frames({14, 15, 30}), out)
    # recorded history, bonus
    frames, _ = mine.load_frames(); hf = []
    for d in frames:
        p = d['perps'].get('P:KXWTIFUTURE')
        if p and p.get('open') and p.get('ref') and p.get('cs'):
            hf.append(dict(now=d['ts'], S=p['ref'] / p['cs'], rungs=mine.real_rungs(d)))
    tot['hist'] = compare('RECORDED HISTORY', hf, out)
    # note: for history, Market ids are synthetic; only fit fields matter
    out.append('SUMMARY ' + repr(tot))
    open(ROOT + '/research/notes/p8-m6-blind-compare-2026-12-24.out.txt', 'w').write('\n'.join(out) + '\n')
    print('\n'.join(l for l in out if l.startswith(('==', 'frames=', 'SUMMARY'))))
    print('\n'.join(l for l in out if 'DIFF' in l))
