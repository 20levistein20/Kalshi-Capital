"""RATIOMR-603 forward track, extension on the engine's 30-min bars (DESCRIPTIVE ONLY; not the pre-registered test,
which needs n >= 360 consecutive hourly steps after 2026-12-22 00:00 UTC, about 2027-01-12).
Same frozen fit as ratiomr603_forward_track.py (480 hourly candle closes before 12-22 00:00). Hours after the candle
cache ends come from data/meta/perp_bars.json (bar mid at the :00 mark). Bar mid and candle close are different series:
the script prints their ratio difference on the overlap so the reader can see how much of a z move that could be.
Run from the repo root: python3 -I research/notes/code/ratiomr603_forward_track_bars.py"""
import json, datetime as dt, numpy as np
F = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%a %m-%d %H:%M")
d = json.load(open('data/cache/perp_candles.json')); bars = json.load(open('data/meta/perp_bars.json'))
A = {int(r[0]): float(r[4]) for r in d['candles']['KXALUMINUMPERP'] if r[4]}
C = {int(r[0]): float(r[4]) for r in d['candles']['KXCOPPERPERP'] if r[4]}
g = np.array(sorted(set(A) & set(C))); x = np.log(np.array([A[t] / C[t] for t in g]))
cut = int(dt.datetime(2026, 12, 22, tzinfo=dt.UTC).timestamp())
xt = x[g < cut][-480:]; mu, sd = xt.mean(), xt.std()
print('candle cache written', F(d['ts']), '| frozen fit mu %.4f sd %.0f bps' % (mu, sd * 1e4))
bA = {int(r[0]): r for r in bars['KXALUMINUMPERP']}; bC = {int(r[0]): r for r in bars['KXCOPPERPERP']}
ov = [t for t in g if t >= cut and t in bA and t in bC]
dif = [(np.log(bA[t][1] / bC[t][1]) - np.log(A[t] / C[t])) * 1e4 for t in ov]
print('overlap hours %d: bar-mid minus candle-close log ratio, bps: mean %.1f sd %.1f (sd of 1 z unit = %.0f bps)' % (len(ov), np.mean(dif), np.std(dif), sd * 1e4))
for t in sorted(t for t in bA if t in bC and t > g[-1] and t % 3600 == 0):
    print(F(t), 'bar-mid z %.2f' % ((np.log(bA[t][1] / bC[t][1]) - mu) / sd))
t = max(bA); print('latest bar', F(t), 'z %.2f' % ((np.log(bA[t][1] / bC[max(bC)][1]) - mu) / sd))
