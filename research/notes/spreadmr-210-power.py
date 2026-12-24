"""SPREADMR-210 step 5: what sample could ever show the break-window convergence? Reads the step-4 trade list by re-running its
definitions (read-only). Run from the repo root: python3 -I research/notes/spreadmr-210-power.py"""
import statistics as st, math, io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(compile(open('research/notes/spreadmr-210-break-window.py').read(), 'bw', 'exec'))
gross = [t[4] for t in tr]; net = [t[5] for t in tr]
conv = [(t[2] - t[3]) * (1 if t[2] > 0 else -1) for t in tr]
cost = 24.0 + st.median((r[2]-r[1])/((r[1]+r[2])/2)*1e4 for k in nonhh for r in rows[k])
print(f'break-window trades n {len(tr)}: sd of gross@mid {st.stdev(gross):.1f} bp, sd of net {st.stdev(net):.1f} bp, sd of convergence part {st.stdev(conv):.1f} bp, mean convergence {st.mean(conv):.1f} bp, cost wall {cost:.1f} bp')
z90 = 1.645
for edge in (5.0, 10.0, 20.0):
    n_unh = (z90 * st.stdev(gross) / edge) ** 2
    n_hed = (z90 * st.stdev(conv) / edge) ** 2
    print(f'  to resolve a NET edge of {edge:>4.0f} bp (one-sided 90% lower bound > 0): unhedged trades needed {n_unh:7.0f}  | index-hedged (convergence part only) {n_hed:6.0f}')
per_night = len(tr) / 3.0
print(f'trades per evening in the design window: {per_night:.1f} (3 evenings)  -> unhedged 5 bp needs about {((z90*st.stdev(gross)/5)**2)/per_night:.0f} evenings')
