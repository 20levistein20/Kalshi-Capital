"""KXWTIVSBRENT year-end head-to-head: P(WTI 2026 return > Brent 2026 return). Reference opens are public-news Jan-2-2026 settles (not the official opens)."""
import json, math, statistics as st
c = json.load(open('data/cache/perp_candles.json'))['candles']
def ser(t): return {r[0]: r[4] / 0.01 for r in c[t]}
b, w = ser('KXBRENTFUTURE'), ser('KXWTIFUTURE')
ts = sorted(set(b) & set(w)); s = [b[t] - w[t] for t in ts]
B, W = b[ts[-1]], w[ts[-1]]
print("last joint bar", ts[-1], "Brent %.2f WTI %.2f spread %.2f" % (B, W, B - W))
# WTI outperforms iff W_T/W0 > B_T/B0  <=> spread_T < (1 - W0/B0) * B_T
for name, W0, B0 in [("settle ref 57.32/60.75", 57.32, 60.75), ("dec31 ref 57.42/60.85", 57.42, 60.85),
                     ("wide low  57.0/61.2", 57.0, 61.2), ("wide high 58.0/60.5", 58.0, 60.5)]:
    thr = (1 - W0 / B0) * B
    print("%-24s WTI ret %+.1f%% Brent ret %+.1f%%  spread must be < %.2f (now %.2f, gap %.2f)" %
          (name, 100 * (W / W0 - 1), 100 * (B / B0 - 1), thr, B - W, B - W - thr))
# empirical: change in spread over h hourly steps (trading hours), horizon ~ 7 trading days (Dec 22-31 ex holidays)
for h in (72, 120, 168):
    d = [s[i + h] - s[i] for i in range(len(s) - h)]
    mn = min(d); sd = st.pstdev(d)
    print("h=%d steps n=%d sd %.2f min change %.2f  P(change<=-2.0)=%.3f P(<=-2.6)=%.3f  gauss z(-2.6)=%.2f" % (
        h, len(d), sd, mn, sum(x <= -2.0 for x in d) / len(d), sum(x <= -2.6 for x in d) / len(d), -2.6 / sd))
