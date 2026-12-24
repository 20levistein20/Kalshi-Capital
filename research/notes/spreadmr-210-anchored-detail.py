"""SPREADMR-210 step 3: list every trade of the best-looking index-anchored cells so a reader can see what drives them
(imports the functions of the step-2 script by exec of its definitions; read-only). python3 -I research/notes/spreadmr-210-anchored-detail.py"""
import re, datetime, json, gzip
src = open('research/notes/spreadmr-210-basis-fade.py').read().split("nonhh = [k for k in tick")[0]
exec(compile(src, 'fade', 'exec'))
def tstr(ts): return datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%a %m-%d %H:%MZ')
nonhh = [k for k in tick if k != 'KXHHGASFUTURE']
for thr, h in ((25.0, 4), (10.0, 8), (10.0, 4)):
    print(f'--- index-anchored |gap| >= {thr:g} bp, h{h}')
    for k in nonhh:
        rows = S[k]; byi = {r[0]: r for r in rows}; skip = -1
        for (i, ts, b, a, ref) in rows:
            mid = (a + b) / 2; g = (mid - ref) / ref * 1e4
            if i <= skip or abs(g) < thr: continue
            ex = byi.get(i + h)
            if ex is None or not (h * DT - 600 <= ex[1] - ts <= h * DT + 900): continue
            gx = ((ex[2] + ex[3]) / 2 - ex[4]) / ex[4] * 1e4
            ref_moved = (ex[4] / ref - 1) * 1e4
            d = -1 if g > 0 else 1
            gross = d * (((ex[2] + ex[3]) / 2) / mid - 1) * 1e4
            print(f'{k:16s} {tstr(ts)}  gap {g:+6.1f} -> {gx:+6.1f} at exit; ref moved {ref_moved:+6.1f}; gross@mid {gross:+6.1f}')
            skip = i + h
