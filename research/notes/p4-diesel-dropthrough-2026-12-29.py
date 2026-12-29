#!/usr/bin/env python3
"""P4: does the AAA retail print follow a >= 2% perp move in 24 h?  KILL-ONLY MEASUREMENT: no bot, no edge claimed.

Reproduce (about 2 s; read-only on data/ through engine.panel, no network, no account tools):
    python3 -I research/notes/p4-diesel-dropthrough-2026-12-29.py > research/notes/p4-diesel-dropthrough-2026-12-29.out.txt
(-I drops the script directory from sys.path; the repo root is added below.)

PRE-REGISTRATION (the same text is in the .md, written before any drop was counted or any print change computed):
  * DROP: hourly perp candle close c(t) <= 0.98 * c(t-24h); the candle ending exactly t-24h must exist (no stale
    reference across the weekend / daily gaps).  Mirror RISE: c(t) >= 1.02 * c(t-24h).  Candle label ts_end = END of the
    hour; trigger time T = ts_end of the first such candle.
  * INDEPENDENT EPISODE: triggers whose consecutive gaps are <= 72 h are one episode (chained, the literal reading);
    episode time = its first trigger.  A greedy count (next episode = first trigger >= 72 h after the previous
    episode's START) is printed as a second figure, information only.
  * PRINT CLOCK: AAA's national average for date D is assumed posted about 08:00Z on D (3 am ET; quoted from
    PASSTHROUGH-430/432, NOT re-verified here; the ledger records a print only about 14-16Z, that is ts in panel.prints).
    Baseline print B = latest date with pub(B)=08:00Z(B) < T.  Targets = prints dated B+1, B+2, B+3 (calendar days).
    The last candle known before print D is the one ending at or before D 08:00Z; a candle ending after a print's
    posting time is never used for it.  Asserted for every episode: pub(B) < T <= pub(B+1).
  * CHANGE = 100 * (P(B+k) - P(B)) in cents.  Benchmarks: (a) zero drift; (b) k * mean of the five daily print changes
    ending at B (known at T).  t = mean / (sd / sqrt(n)) over episodes, one observation per episode, n-1 d.f.
  * KILL RULE: fewer than 5 independent episodes detected = branch STOPS, only the count is printed.  A horizon with fewer
    than 5 episodes that have the outcome print = that horizon NOT RUN.  Sensitivity (if run): drop episodes with T in
    08:00-15:00Z (posting-time ambiguity).
  * Section A = DIESELFUTURE perp vs KXDIESELD prints; section B (separate) = RBOBFUTURE perp vs KXAAAGASD prints.
No tuning after the first number: thresholds, 72 h, 08:00Z and the horizons are fixed above.  Cuts looked at = printed cuts.
"""
import calendar
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
THR = 0.02
H24 = 86400
LINK = 72 * 3600
PUB_H = 8          # posting hour, Z
AMB = (8, 15)      # ambiguity window for T, hours Z
HORIZONS = (1, 2, 3)
MIN_EP = 5

def hms(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))

def day0(ts):
    return calendar.timegm(time.gmtime(ts)[:3] + (0, 0, 0))

def pub(d):                      # d = day-start epoch of the print date
    return d + PUB_H * 3600

def triggers(candles, sign):
    c = {int(r[0]): r[4] for r in candles}
    out = []
    for t in sorted(c):
        ref = c.get(t - H24)
        if ref is None:
            continue
        r = c[t] / ref - 1.0
        if (sign < 0 and r <= -THR) or (sign > 0 and r >= THR):
            out.append((t, r))
    return out, c

def episodes(trg):
    eps, cur = [], []
    for t, r in trg:
        if cur and t - cur[-1][0] > LINK:
            eps.append(cur); cur = []
        cur.append((t, r))
    if cur:
        eps.append(cur)
    greedy, last = [], None
    for t, r in trg:
        if last is None or t - last >= LINK:
            greedy.append(t); last = t
    return eps, greedy

def series_prints(series):
    pr = panel.prints(DATA)
    out = {}
    for k, v in pr.items():
        if v.get("series") == series:
            out[day0(v["close"])] = v["v"]          # close 04:59Z of print date D -> day D
    return out

def tstat(xs):
    n = len(xs)
    if n < 2:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(n)) if sd > 0 else float("nan")

def run(label, perp, series):
    print(f"\n{'=' * 100}\n{label}: perp {perp} vs {series} prints\n{'=' * 100}")
    cand = panel.perp_candles(DATA)[perp]
    P = series_prints(series)
    days = sorted(P)
    print(f"candles {len(cand)}, {hms(cand[0][0])} .. {hms(cand[-1][0])}; prints {len(P)} dates "
          f"{time.strftime('%m-%d', time.gmtime(days[0]))} .. {time.strftime('%m-%d', time.gmtime(days[-1]))}"
          f"; contiguous dates in the last 40: {all((days[i+1]-days[i])==86400 for i in range(len(days)-41, len(days)-1))}")
    for name, sign in (("DROP >= 2% in 24 h", -1), ("RISE >= 2% in 24 h (mirror)", +1)):
        print(f"\n--- {name} ---")
        trg, c = triggers(cand, sign)
        eps, greedy = episodes(trg)
        print(f"hourly triggers {len(trg)}; independent episodes (chain <= 72 h) {len(eps)}; greedy count {len(greedy)}")
        for e in eps:
            print(f"  episode {hms(e[0][0])} .. {hms(e[-1][0])}  triggers {len(e)}  first move {100 * e[0][1]:+.2f}%  "
                  f"extreme {100 * (min if sign < 0 else max)(r for _, r in e):+.2f}%")
        if len(eps) < MIN_EP:
            print(f"KILL RULE: {len(eps)} < {MIN_EP} independent episodes: THE TEST CANNOT BE RUN.  Branch stops; "
                  f"no print change is computed for it.")
            continue
        rows = []
        for e in eps:
            T = e[0][0]
            d = day0(T)
            B = d if pub(d) < T else d - 86400          # latest date with pub < T
            assert pub(B) < T <= pub(B + 86400), (hms(T), B)
            hist = [B - j * 86400 for j in range(0, 6)]
            if any(h not in P for h in hist):
                drift = None
            else:
                drift = statistics.mean(100 * (P[hist[j]] - P[hist[j + 1]]) for j in range(5))
            ch = {}
            for k in HORIZONS:
                tk = B + k * 86400
                if B in P and tk in P:
                    assert pub(tk) >= T                        # target print posted after the decision candle
                    ch[k] = 100 * (P[tk] - P[B])
            amb = AMB[0] <= time.gmtime(T).tm_hour < AMB[1]
            rows.append((T, B, drift, ch, amb))
            print(f"  T {hms(T)} baseline print {time.strftime('%m-%d', time.gmtime(B))} "
                  f"(last candle known before it ends {hms(max(t for t in c if t <= pub(B)))}), trailing-5 drift "
                  + (f"{drift:+.2f} c/day" if drift is not None else "n/a")
                  + "  changes c: " + ", ".join(f"+{k}d {v:+.2f}" for k, v in ch.items()) + ("  [08-15Z ambiguous]" if amb else ""))
        for sens in (False, True):
            rr = [r for r in rows if not (sens and r[4])]
            print(f"\n  {'SENSITIVITY: without T in 08-15Z' if sens else 'PRIMARY'} (episodes {len(rr)})")
            for k in HORIZONS:
                xs = [r[3][k] for r in rr if k in r[3]]
                xd = [r[3][k] - k * r[2] for r in rr if k in r[3] and r[2] is not None]
                if len(xs) < MIN_EP:
                    print(f"   +{k}d: {len(xs)} episodes with the outcome < {MIN_EP}: NOT RUN")
                    continue
                m, s = statistics.mean(xs), statistics.stdev(xs)
                line = f"   +{k}d n={len(xs)}: mean {m:+.2f}c sd {s:.2f}  vs zero drift t {tstat(xs):+.2f}"
                if len(xd) >= MIN_EP:
                    line += f" | excess over trailing-5 drift n={len(xd)}: mean {statistics.mean(xd):+.2f}c t {tstat(xd):+.2f}"
                else:
                    line += f" | trailing-5 benchmark n={len(xd)} < {MIN_EP}: not run"
                neg = sum(1 for x in xs if x < 0)
                print(line + f" | print fell in {neg} of {len(xs)}")
        # context only, not a benchmark
        for k in HORIZONS:
            u = [100 * (P[d + k * 86400] - P[d]) for d in days if d + k * 86400 in P and d >= day0(cand[0][0])]
            print(f"  context (all days since the perp starts, overlapping, not a test): mean {k}d change {statistics.mean(u):+.2f}c over {len(u)} days")

def main():
    print("P4 perp drop -> AAA print.  Pre-registration is in the docstring and the .md; nothing below was tuned.")
    out = panel.outcomes(DATA)
    print(f"panel.outcomes: {len(out)} results held (prints are the settlement values of events already finalized)")
    run("A. DIESEL", "KXDIESELFUTURE", "KXDIESELD")
    run("B. RBOB (separate section)", "KXRBOBFUTURE", "KXAAAGASD")
    print("\nCuts looked at: 2 sections x 2 directions x 3 horizons x (primary + sensitivity) x 2 benchmarks; all printed.")

def pace():
    print(f"\n{'=' * 100}\nPACE AND MINIMUM SAMPLE (arithmetic on the counts above; nothing else is assumed)\n{'=' * 100}")
    cands = panel.perp_candles(DATA)
    N_RUN, N_VERDICT, LAG_D = MIN_EP, 20, max(HORIZONS)
    for lab, perp, series in (("diesel", "KXDIESELFUTURE", "KXDIESELD"), ("RBOB", "KXRBOBFUTURE", "KXAAAGASD")):
        cand = cands[perp]
        t0, t1 = cand[0][0] + H24, cand[-1][0]          # first candle that can have a 24 h reference .. last candle
        span = (t1 - t0) / 86400
        n = {}
        for nm, sg in (("drop", -1), ("rise", +1)):
            n[nm] = len(episodes(triggers(cand, sg)[0])[0])
        last = cand[-1][0]
        r24 = cand[-1][4] / {int(r[0]): r[4] for r in cand}.get(last - H24, float("nan")) - 1
        P = series_prints(series)
        days = sorted(P)
        ch3 = [100 * (P[d + 3 * 86400] - P[d]) for d in days if d + 3 * 86400 in P]
        sd3 = statistics.stdev(ch3)
        print(f"{lab}: observed span {span:.1f} d ({hms(t0)} .. {hms(t1)}); episodes: drops {n['drop']}, rises {n['rise']}; "
              f"last candle {hms(last)} 24 h move {100 * r24:+.2f}% (the desk's 12-28/29 move is NOT in the candle file: it ends at that candle)")
        print(f"   sd of the unconditional 3-day print change, all {len(ch3)} overlapping 3-day windows since {time.strftime('%m-%d', time.gmtime(days[0]))}: {sd3:.2f}c "
              f"-> minimum detectable mean at 80% power, alpha 0.05 (2.8 sd/sqrt(n)): n=20: {2.8 * sd3 / math.sqrt(20):.2f}c, n=5: {2.8 * sd3 / math.sqrt(5):.2f}c")
        for nm, k in (("drops only", n["drop"]), ("drops + rises, sign-flipped (a pooling NOT pre-registered for the run above; propose it for the forward count)", n["drop"] + n["rise"])):
            rate = k / span
            for tag, N in (("run (5 episodes)", N_RUN), (f"verdict ({N_VERDICT} episodes)", N_VERDICT)):
                need = max(0, N - k)
                eta = t1 + (need / rate) * 86400 + LAG_D * 86400
                print(f"   {nm}: rate {rate:.3f} episodes/day; {tag}: {need} more, expected {time.strftime('%Y-%m-%d', time.gmtime(eta))} "
                      f"(includes the {LAG_D}-day wait for the +{LAG_D}d print; episodes arrive in clusters, so +-weeks)")

main()
pace()
