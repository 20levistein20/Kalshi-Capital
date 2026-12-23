"""Synthetic check that scan_locks finds planted locks of every class (and not unplanted ones)."""
import gzip, json, os, tempfile, sys
sys.path.insert(0, os.path.dirname(__file__))
import scan_locks

def mk(id_, ev, ser, yb, ya, ybs=100, yas=100):
    return dict(id=id_, event=ev, series=ser, yb=yb, ya=ya, ybs=ybs, yas=yas, fee=['k', 1.0, 0], vol24=1, close=0)

def frame(ms):
    d = tempfile.mkdtemp(); p = os.path.join(d, '2026-12-20'); os.makedirs(p); f = os.path.join(p, '0000.json.gz')
    json.dump(dict(ts=0, ok=True, markets=ms, perps={}), gzip.open(f, 'wt')); return f

# identical strike across D and W (same date): D bid .60 > W ask .50  -> lock buy W yes @.50 + D no @(1-.60)=.40
ms = [mk('K:KXAAAGASD-26DEC21-3.3400', 'K:KXAAAGASD-26DEC21', 'KXAAAGASD', .60, .65),
      mk('K:KXAAAGASW-26DEC21-3.3400', 'K:KXAAAGASW-26DEC21', 'KXAAAGASW', .45, .50)]
h, *_ = scan_locks.run([frame(ms)], out='_t.json')
assert len(h) == 1 and h[0]['cls'] == 'same_print_identical' and abs(h[0]['r_gross'] - .10) < 1e-9, h
# bracket: W strike 3.3600 bid .40 > D strike 3.3400 ask .30  -> P(>3.34) must be >= P(>3.36)
ms = [mk('K:KXAAAGASD-26DEC21-3.3400', 'K:KXAAAGASD-26DEC21', 'KXAAAGASD', .25, .30),
      mk('K:KXAAAGASW-26DEC21-3.3600', 'K:KXAAAGASW-26DEC21', 'KXAAAGASW', .40, .45)]
h, *_ = scan_locks.run([frame(ms)], out='_t.json')
assert len(h) == 1 and h[0]['cls'] == 'same_print_bracket', h
# within event, wrong way (higher strike ask below lower strike bid is the violation)
ms = [mk('K:KXAAAGASD-26DEC21-3.3400', 'K:KXAAAGASD-26DEC21', 'KXAAAGASD', .30, .35),
      mk('K:KXAAAGASD-26DEC21-3.3450', 'K:KXAAAGASD-26DEC21', 'KXAAAGASD', .38, .42)]
h, *_ = scan_locks.run([frame(ms)], out='_t.json')
assert len(h) == 1 and h[0]['cls'] == 'within_event', h
# path dominance: terminal M (Dec31) bid .70 > MAXM ask .60
ms = [mk('K:KXAAAGASM-26DEC31-3.50', 'K:KXAAAGASM-26DEC31', 'KXAAAGASM', .70, .75),
      mk('K:KXAAAGASMAXM-26DEC31-3.50', 'K:KXAAAGASMAXM-26DEC31', 'KXAAAGASMAXM', .55, .60)]
h, *_ = scan_locks.run([frame(ms)], out='_t.json')
assert len(h) == 1 and h[0]['cls'] == 'path_dominance', h
# no lock when properly ordered
ms = [mk('K:KXAAAGASD-26DEC21-3.3400', 'K:KXAAAGASD-26DEC21', 'KXAAAGASD', .60, .65),
      mk('K:KXAAAGASW-26DEC21-3.3400', 'K:KXAAAGASW-26DEC21', 'KXAAAGASW', .58, .62)]
h, *_ = scan_locks.run([frame(ms)], out='_t.json')
assert h == [], h
os.remove(os.path.join(os.path.dirname(__file__), '_t.json')); print('selftest OK')
