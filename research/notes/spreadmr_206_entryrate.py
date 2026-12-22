"""SPREADMR-206 step 4: eligible days, entry rate and the live z, same rule as step 2 (trailing 120 clean hourly obs, entry 04-16Z Mon-Thu).
python3 -I research/notes/spreadmr_206_entryrate.py"""
import json, os, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
C = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
H = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
B = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXBRENTFUTURE"] if r[5] > 0}
W = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXWTIFUTURE"] if r[5] > 0}
ts = [t for t in sorted(set(B) & set(W)) if not (H(t).month == 11 and H(t).day == 24 and H(t).hour == 23)]
S = {t: B[t] - W[t] for t in ts}
print("clean joint hourly obs %d (rule needs 120): satisfied since obs #120 = %s" % (len(ts), H(ts[119]).strftime("%m-%d %H:%M")))
elig, sig = set(), {1.0: set(), 1.5: set(), 2.0: set()}
for i, T in enumerate(ts):
    d = H(T)
    if i < 120 or d.weekday() > 3 or not (4 <= d.hour <= 16): continue
    tr = [S[u] for u in ts[i - 120:i]]; z = (S[T] - np.mean(tr)) / np.std(tr, ddof=1)
    elig.add(d.date())
    for k in sig:
        if abs(z) >= k: sig[k].add(d.date())
print("eligible Mon-Thu days after warm-up: %d (%s .. %s)" % (len(elig), min(elig), max(elig)))
for k, v in sig.items(): print("  z_in %.1f: days with >=1 signal %d of %d -> %.2f entries/week at 4 eligible days/week" % (k, len(v), len(elig), len(v) / len(elig) * 4))
i = len(ts) - 1; tr = [S[u] for u in ts[i - 120:i]]
print("latest obs %s spread %.2f, trailing mean %.2f sd %.2f, z %+.2f" % (H(ts[i]).strftime("%m-%d %H:%M"), S[ts[i]], np.mean(tr), np.std(tr, ddof=1), (S[ts[i]] - np.mean(tr)) / np.std(tr, ddof=1)))
