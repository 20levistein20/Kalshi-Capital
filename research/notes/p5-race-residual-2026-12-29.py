"""P5 quant 2026-12-29: gold and silver HIT races. Residual = market YES mid - log-martingale fair from the SAME frame's perp ref.
Does the residual close by the perp moving toward the market (market leads) or by the quote moving to the perp (quote lags)?
Perp clock: before 12-29 the frame's perp ref is NEWER than the quotes (see _COMMON), so the residual at frame k pairs the
quote with ref of frame k-1 (the honest pairing) and the 'next' move is frame k's ref. Read-only; python3 -I from the repo root."""
import sys, math, time
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
RACES = {'K:KXGOLDHIT-30DEC272359-3500V3850-YES': ('P:KXGOLDPERP', 3500., 3850.),
         'K:KXSILVERHIT-30DEC272359-40V45-YES': ('P:KXSILVERPERP', 40., 45.)}
fr = list(panel.frames(Path('data')))
def fair(S, a, b): return math.log(b / S) / math.log(b / a)   # P(a first), a<b, log martingale, no deadline
for mid, (pk, a, b) in RACES.items():
    rows = []
    prevS = None
    for f in fr:
        p = (f.get('perps') or {}).get(pk)
        S = (p['ref'] / (p.get('cs') or 1.0)) if p and p.get('ref') else None
        m = next((x for x in f['markets'] if x['id'] == mid), None)
        if m and prevS and m.get('yb') and m.get('ya') and a < prevS < b:
            rows.append((f['ts'], 0.5 * (m['yb'] + m['ya']), fair(prevS, a, b), S, prevS, m['ya'] - m['yb']))
        if S: prevS = S
    print('\n', mid, 'frames paired:', len(rows))
    if len(rows) < 30: continue
    # residual r_k = mid_k - fair(prev ref); next perp-implied fair change d_k = fair(S_k) - fair(prev ref) (the perp move AFTER the quote)
    res = [r[1] - r[2] for r in rows]
    dperp = [fair(r[3], a, b) - r[2] for r in rows if a < r[3] < b]
    res2 = [r[1] - r[2] for r in rows if a < r[3] < b]
    n = len(res2); mx = sum(res2) / n; md = sum(dperp) / n
    cov = sum((x - mx) * (y - md) for x, y in zip(res2, dperp)) / n
    vx = sum((x - mx) ** 2 for x in res2) / n
    beta = cov / vx
    # SE of beta via residual variance (iid approx; frames overlap in time so this is optimistic)
    resid = [(y - md) - beta * (x - mx) for x, y in zip(res2, dperp)]
    se = math.sqrt(sum(e * e for e in resid) / (n - 2) / (n * vx))
    print('  n %d  mean residual %.4f  sd %.4f  mean spread %.3f' % (n, mx, math.sqrt(vx), sum(r[5] for r in rows) / len(rows)))
    print('  next-frame perp-implied move on residual: beta %.3f (se %.3f, iid, optimistic)  [beta<0: perp moves TOWARD the quote]' % (beta, se))
    big = [(x, y) for x, y in zip(res2, dperp) if abs(x) >= 0.04]
    if big:
        print('  |residual| >= 4c: %d frames, mean residual %+.3f, mean next perp move %+.3f (toward quote if opposite signs)' % (len(big), sum(x for x, _ in big) / len(big), sum(y for _, y in big) / len(big)))
    for lab, lo, hi in (('first half', 0, n // 2), ('second half', n // 2, n)):
        xs, ys = res2[lo:hi], dperp[lo:hi]
        mx_, my_ = sum(xs) / len(xs), sum(ys) / len(ys)
        v_ = sum((x - mx_) ** 2 for x in xs) / len(xs)
        print('   %s beta %.3f' % (lab, (sum((x - mx_) * (y - my_) for x, y in zip(xs, ys)) / len(xs)) / v_ if v_ else float('nan')))
    # the 12-24 entry frame
    for r in rows:
        if abs(r[0] - 1798094027) < 1800:
            print('  entry frame %s: mid %.3f fair(prev ref %.1f) %.3f resid %+.3f; ref now %.1f' % (time.strftime('%m-%d %H:%MZ', time.gmtime(r[0])), r[1], r[4], r[2], r[1] - r[2], r[3]))
