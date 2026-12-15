# WEATHER-007 Gate 0 -- Kalshi-only PIT / modal-bracket calibration of the KXHIGH* daily-high ladder.
# P4 researcher, 2026-12-13. READ-ONLY on data/ (and on the data-branch history): it never writes there.
#
# Question (research/ideas/WEATHER-007.md, "Kill condition (pre-declared)", Gate 0): is the D-1 evening ladder
# overconfident, i.e. does the modal bracket win less often than its normalised mid says? Shelve if
#   (overall gap >= -2c AND top-tercile gap >= -3c [sigma_mkt tercile and |dmu_mkt| tercile]) OR mean z^2 <= 1.3.
# The full sample is 300 city-days or 2027-01-15, whichever is later; until then this prints an INTERIM read.
#
# Inputs
#   * Snapshot frames: data/snaps/<day>/<HHMM>.json.gz on disk, plus every snaps/ file ever added to the data branch
#     (older frames are pruned from disk), extracted once from <SP>/dh into <SP>/hist/ (git show, read-only).
#     <SP>/dh is a blob-less bare clone:
#       git clone --bare --filter=blob:none --single-branch -b data $(git remote get-url origin) <SP>/dh
#   * Outcomes, in this order: data/meta/settled.json ("K:<ticker>": [payout, ts], a 1.0 row names the winner);
#     WINS in pods/P4/research/settled_day.py (Kalshi-confirmed); MANUAL below (Kalshi `result` read with the public
#     connector tools, source per row); else the market-decided winner (a bracket with YES bid >= 0.97 in a frame
#     stamped after the LST day ended), flagged provisional. Events with none are listed under NEEDS_RESULT.
#   * City time zones (LST): KXHIGH<city> from strategies/p4_weather/p4_tail_no_maker_m1.CITY_FEED; KXHIGHT<city>
#     from the CLI station named in each market's rules (data/meta/rules.json), standard US zones, below in TZ_T.
#     A ticker/close mismatch (close not 20-36 h after 00:00 LST) excludes the event (day_start fails closed).
#
# Method (WEATHER-007 "How the columns were computed")
#   Ladder at an anchor frame: every market of the event present, one 'less' tail, one 'greater' tail and
#   contiguous 'between' brackets, each with a YES ask (complete ladder). mid = (YES bid + YES ask)/2 with a missing
#   bid = 0; normalised by the sum of mids. (mu, sigma) of a discretised normal with the +-0.5 continuity correction
#   by least squares on the normalised mids (grid 0.02F in mu, 0.01F in sigma, around a coarse optimum).
#   Primary anchor: the frame nearest 19:00 LST on D-1, accepted only if within +-90 min and before 00:00 LST of D0.
#   Secondary anchor: D0 08:00 LST, +-90 min. dmu = mu(anchor) - mu(first archived complete frame of the event),
#   n/a when that frame is more than 3 h after the market's `open` (the archive cannot see the open move then).
#   If the nearest frame's ladder is incomplete, the nearest complete one inside the same window is used.
#   Modal bracket = largest normalised mid (a tie goes to the lower bracket).
#
# No-look-ahead rule. A ladder read at anchor t uses only the one frame chosen for t (stamped <= t + 90 min, and for
# the D-1 anchor before the event's LST day starts) plus earlier frames for dmu. Outcomes are used only for scoring,
# never as inputs to mu, sigma, the modal bracket or the tercile cut-offs.
#
# Usage: python3 pods/P4/research/w7_gate0.py <SP>        (run from the repo root; ~1 min; prints everything)
import bisect, collections, datetime, glob, gzip, json, math, os, re, subprocess, sys
import numpy as np
from scipy.special import ndtr
sys.path.insert(0, '.')
from types import SimpleNamespace as NS
from strategies.p4_weather.p4_tail_no_maker_m1 import CITY_FEED, P4TailNoMaker, span

SP = sys.argv[1]
DH, HIST = SP + '/dh', SP + '/hist'
S = P4TailNoMaker.__new__(P4TailNoMaker)

# KXHIGHT* cities: CLI station from the rules text -> standard-time offset (hours from UTC).
TZ_T = {"ATL": -5, "BOS": -5, "DC": -5, "EWR": -5, "TTN": -5, "SDF": -5,          # CLIATL CLIBOS CLIDCA CLIEWR CLITTN CLISDF
        "DAL": -6, "HOU": -6, "OKC": -6, "SATX": -6, "NOLA": -6, "MIN": -6,     # CLIDFW CLIHOU CLIOKC CLISAT CLIMSY CLIMSP
        "PHX": -7, "LV": -8, "SEA": -8, "SFO": -8, "SAN": -8}                   # CLIPHX CLILAS CLISEA CLISFO CLISAN


def offset(series):
    if series in CITY_FEED:
        return CITY_FEED[series][1]
    if series.startswith('KXHIGHT'):
        return TZ_T.get(series[7:])
    return None


def city(series):
    return series[6:] if series in CITY_FEED else series[7:] if series.startswith('KXHIGHT') else None


# Kalshi `result` read with the public connector (get_market / get_event_odds), 2026-12-13. event -> (winner, source)
# Each row: get_market(<event>-<winner>) returned status "finalized", result "yes"; fetched 2026-12-13 20:33:34-45Z.
MANUAL = {
    "KXHIGHNY-26DEC02": ("B48.5", "Kalshi get_market result=yes"),
    "KXHIGHCHI-26DEC02": ("B55.5", "Kalshi get_market result=yes"),
    "KXHIGHDEN-26DEC02": ("B54.5", "Kalshi get_market result=yes"),
    "KXHIGHLAX-26DEC02": ("B69.5", "Kalshi get_market result=yes"),
    "KXHIGHMIA-26DEC02": ("B84.5", "Kalshi get_market result=yes"),
    "KXHIGHPHIL-26DEC02": ("B51.5", "Kalshi get_market result=yes"),
    "KXHIGHCHI-26DEC11": ("B43.5", "Kalshi get_market result=yes"),
    "KXHIGHMIA-26DEC11": ("B71.5", "Kalshi get_market result=yes"),
    "KXHIGHNY-26DEC11": ("B49.5", "Kalshi get_market result=yes"),
    "KXHIGHPHIL-26DEC11": ("B49.5", "Kalshi get_market result=yes"),
    # Added 2026-12-15: get_market(<event>-<winner>) returned status "finalized", result "yes"; fetched 2026-12-15
    # 01:51:45Z. (get_event_odds on these events returned no open outcomes, i.e. all closed.)
    "KXHIGHAUS-26DEC13": ("B62.5", "Kalshi get_market result=yes"),
    "KXHIGHCHI-26DEC13": ("T44", "Kalshi get_market result=yes"),
    "KXHIGHDEN-26DEC13": ("B36.5", "Kalshi get_market result=yes"),
    "KXHIGHLAX-26DEC13": ("B68.5", "Kalshi get_market result=yes"),
    "KXHIGHMIA-26DEC13": ("B81.5", "Kalshi get_market result=yes"),
    "KXHIGHNY-26DEC13": ("B55.5", "Kalshi get_market result=yes"),
    "KXHIGHPHIL-26DEC13": ("B54.5", "Kalshi get_market result=yes"),
}
# Checked and NOT settled at 20:33Z Dec 13: KXHIGHNY-26DEC13 (status active, result empty) -> Dec 13 rows stay pending.
# Checked and NOT settled at 01:51Z Dec 15 (status active, result empty): KXHIGHAUS-26DEC14-B54.5, KXHIGHNY-26DEC14-B65.5,
# every market of KXHIGHTMIN-26DEC14 and of KXHIGHCHI-26DEC15 -> Dec 14 and Dec 15 rows stay pending.

WINS = {}
for line in open('pods/P4/research/settled_day.py'):                 # reuse WINS without running that script
    if line.strip().startswith('"DEC'):
        k, v = line.split(':', 1); WINS[k.strip().strip('"')] = eval(v.strip().rstrip(','))


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%m-%dT%H:%MZ')


# ---------------- frames ----------------
def history_frames():
    """Extract every snaps/ file ever added on the data branch into HIST (once). Read-only on the clone."""
    if not os.path.isdir(DH):
        print(f'NOTE: no data-branch clone at {DH}; using on-disk frames only'); return
    out = subprocess.run(['git', '--git-dir', DH, 'log', '--diff-filter=A', '--name-only', '--format=C %H', '--', 'snaps/'],
                         capture_output=True, text=True).stdout
    sha = None
    for line in out.splitlines():
        if line.startswith('C '):
            sha = line[2:].strip()
        elif line.startswith('snaps/'):
            dst = os.path.join(HIST, line)
            if os.path.exists(dst) or os.path.exists(os.path.join('data', line)):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            blob = subprocess.run(['git', '--git-dir', DH, 'show', f'{sha}:{line}'], capture_output=True).stdout
            if blob:
                open(dst, 'wb').write(blob)


history_frames()
paths = {}
for f in glob.glob(HIST + '/snaps/*/*.json.gz') + glob.glob('data/snaps/*/*.json.gz'):
    paths[f.split('snaps/', 1)[1]] = f                             # on-disk copy wins on a duplicate path
frames = []                                                         # (ts, relpath, {event: [markets]})
for rel in sorted(paths):
    try:
        d = json.load(gzip.open(paths[rel]))
    except Exception as e:                                          # noqa: BLE001 -- a corrupt frame is skipped, logged
        print('SKIP frame', rel, e); continue
    g = collections.defaultdict(list)
    for m in d.get('markets') or []:
        s = m.get('series') or ''
        if s.startswith('KXHIGH') and offset(s) is not None and m.get('strike'):
            g[m['event']].append(m)
    frames.append((float(d['ts']), rel, dict(g)))
frames.sort()
FT = [f[0] for f in frames]


def ladder(ms):
    """Complete ladder -> list of (ticker suffix, lo, hi, yb, ya, mid) sorted low->high, else None."""
    rows = []
    for m in ms:
        r = span(NS(strike=m['strike']))
        if r is None or m.get('ya') is None:
            return None
        rows.append((m['id'].rsplit('-', 1)[-1], r[0], r[1], m.get('yb') or 0.0, m['ya']))
    rows.sort(key=lambda x: (-1e9 if x[1] is None else x[1]))
    if len(rows) < 3 or rows[0][1] is not None or rows[-1][2] is not None:
        return None
    if any(r[1] is None or r[2] is None for r in rows[1:-1]):
        return None
    for a, b in zip(rows, rows[1:]):                                # contiguous, no gaps or overlaps
        if a[2] is None or b[1] is None or b[1] != a[2] + 1:
            return None
    return [(t, lo, hi, yb, ya, (yb + ya) / 2.0) for t, lo, hi, yb, ya in rows]


def probs(rows, mu, sig):
    """Discretised-normal bracket probabilities; mu, sig arrays broadcast to (..., n)."""
    lo = np.array([-np.inf if r[1] is None else r[1] - 0.5 for r in rows])
    hi = np.array([np.inf if r[2] is None else r[2] + 0.5 for r in rows])
    mu = np.asarray(mu, float)[..., None]; sig = np.asarray(sig, float)[..., None]
    return ndtr((hi - mu) / sig) - ndtr((lo - mu) / sig)


def fit(rows, p):
    """Least squares (mu, sigma): coarse grid, then 0.02F x 0.01F grid around the coarse optimum."""
    edges = [r[1] for r in rows if r[1] is not None] + [r[2] for r in rows if r[2] is not None]
    a, b = min(edges) - 6, max(edges) + 6
    best = None
    for stage in (0, 1):
        if stage == 0:
            m0, m1, dm, s0, s1, ds = a, b, 0.1, 0.3, 8.0, 0.05
        else:
            mu_c, sg_c = best
            m0, m1, dm = mu_c - 0.2, mu_c + 0.2, 0.02
            s0, s1, ds = max(0.2, sg_c - 0.1), sg_c + 0.1, 0.01
        MU, SG = np.meshgrid(np.arange(m0, m1 + dm / 2, dm), np.arange(s0, s1 + ds / 2, ds), indexing='ij')
        err = ((probs(rows, MU, SG) - p) ** 2).sum(-1)
        i = np.unravel_index(np.argmin(err), err.shape)
        best = (float(MU[i]), float(SG[i]))
    q = probs(rows, best[0], best[1])
    return best[0], best[1], float(np.sqrt(((q - p) ** 2).mean()))


def centre(r):
    t, lo, hi = r[0], r[1], r[2]
    return (lo - 1.0) if hi is None else (hi + 1.0) if lo is None else (lo + hi) / 2.0


# ---------------- events, anchors, outcomes ----------------
settled = json.load(open('data/meta/settled.json'))
events = sorted({ev for _, _, g in frames for ev in g})
rows_out, excluded, needs = [], [], []
for ev in events:
    tk = ev[2:]; ser = tk.split('-')[0]; off = offset(ser)
    obs = [(t, rel, g[ev]) for t, rel, g in frames if ev in g]
    s0 = S.day_start(tk, obs[0][2][0].get('close'), off)
    if s0 is None:
        excluded.append((tk, 'ticker/close mismatch or bad date')); continue
    tag = tk.rsplit('-', 1)[-1]
    # outcome
    win, src = None, None
    pay = {k[2:].rsplit('-', 1)[-1]: v[0] for k, v in settled.items() if k.startswith(ev + '-')}
    ones = [b for b, v in pay.items() if v == 1.0]
    if len(ones) == 1:
        win, src = ones[0], 'settled.json'
    dk = 'DEC' + tag[5:] if tag[2:5] == 'DEC' and tag[:2] == '26' else None
    if dk in WINS and city(ser) in WINS[dk] and ser in CITY_FEED:
        w2 = WINS[dk][city(ser)]
        if win is not None and w2 != win:
            print(f'WARNING {tk}: settled.json {win} != settled_day.WINS {w2}')
        if win is None:
            win, src = w2, 'settled_day.WINS'
    if tk in MANUAL:
        w3, s3 = MANUAL[tk]
        if win is not None and w3 != win:
            print(f'WARNING {tk}: {src} {win} != Kalshi {w3}')
        if win is None:
            win, src = w3, s3
    prov = None
    for t, rel, ms in obs:                                       # market-decided winner, after the LST day ended
        if t >= s0 + 86400:
            lead = [m for m in ms if (m.get('yb') or 0) >= 0.97]
            if len(lead) == 1:
                prov = lead[0]['id'].rsplit('-', 1)[-1]
    if win is None and prov is not None:
        win, src = prov, 'PROVISIONAL market-decided'
    elif win is not None and prov is not None and prov != win:
        print(f'WARNING {tk}: market-decided {prov} != {src} {win}')
    # first archived complete ladder (for dmu)
    first = None
    for t, rel, ms in obs:
        L = ladder(ms)
        if L is not None and t < s0:
            first = (t, rel, L); break
    t_open = min((m.get('open') or 1e18) for m in obs[0][2])
    if first is not None and first[0] - t_open > 3 * 3600:      # archive starts too late to see the open: dmu n/a
        first = None
    for anc_name, anc_t, must_before in (('D-1 19:00', s0 - 5 * 3600, True), ('D0 08:00', s0 + 8 * 3600, False)):
        cand = [(abs(t - anc_t), t, rel, ms) for t, rel, ms in obs
                if abs(t - anc_t) <= 5400 and (not must_before or t < s0)]
        if not cand:
            excluded.append((tk, f'{anc_name}: no frame with this event within +-90 min')); continue
        _, t, rel, ms = min(cand, key=lambda x: (x[0], x[1]))
        L = ladder(ms)
        if L is None:
            # fall back to the nearest frame within the window that holds a complete ladder
            cc = sorted(cand, key=lambda x: (x[0], x[1]))
            pick = next(((c[1], c[2], ladder(c[3])) for c in cc if ladder(c[3]) is not None), None)
            if pick is None:
                excluded.append((tk, f'{anc_name}: ladder incomplete in every frame within +-90 min '
                                     f'(nearest {rel}: {len(ms)} mkts)')); continue
            t, rel, L = pick
        if win is None:
            needs.append(tk); excluded.append((tk, f'{anc_name}: no outcome yet')); continue
        if win not in [r[0] for r in L]:
            excluded.append((tk, f'{anc_name}: winner {win} not in anchor ladder')); continue
        p = np.array([r[5] for r in L]); s = p.sum(); p = p / s
        mu, sig, rmse = fit(L, p)
        mu0 = fit(first[2], (lambda q: q / q.sum())(np.array([r[5] for r in first[2]])))[0] if first else None
        im = int(np.argmax(p)); iw = [r[0] for r in L].index(win)
        rows_out.append(dict(anc=anc_name, date='2026-12-' + tag[5:] if tag[2:5] == 'DEC' else tag, city=city(ser),
                             ev=tk, frame=rel, lag=(t - anc_t) / 60.0, mu=mu, sig=sig, rmse=rmse, sum=s,
                             mod=L[im][0], pm=float(p[im]), hit=int(im == iw), win=win, pw=float(p[iw]),
                             z=(centre(L[iw]) - mu) / sig, src=src, L=L, p=p, iw=iw,
                             dmu=(mu - mu0) if mu0 is not None else None,
                             first=rel if not first else first[1], tlo=L[0][0], thi=L[-1][0]))

# ---------------- statistics ----------------
RNG = np.random.default_rng(7)


def gap(rs):
    return (np.mean([r['hit'] for r in rs]) - np.mean([r['pm'] for r in rs])) if rs else float('nan')


def boot(rs, f, B=10000):
    """90% CI of f by resampling DATES with replacement (city-days within a date move together)."""
    by = collections.defaultdict(list)
    for r in rs:
        by[r['date']].append(r)
    ds = sorted(by)
    if len(ds) < 2:
        return (float('nan'), float('nan'))
    v = []
    for _ in range(B):
        smp = [x for i in RNG.integers(0, len(ds), len(ds)) for x in by[ds[i]]]
        v.append(f(smp))
    return tuple(np.percentile(v, [5, 95]))


def top_tercile(rs, key):
    ok = [r for r in rs if r[key] is not None]
    k = math.ceil(len(ok) / 3)
    srt = sorted(ok, key=lambda r: -abs(r[key]))
    return srt[:k], (abs(srt[k - 1][key]) if k else float('nan'))


def c(x):
    return f'{100 * x:+.1f}c'


def report(rs, title):
    print(f'\n=== {title} ===')
    if not rs:
        print('n = 0'); return
    print(f"{'date':10s} {'city':5s} {'frame':22s} {'lag':>5s} {'mu':>6s} {'sig':>5s} {'rmse':>5s} {'modal':>6s} {'mid':>5s} "
          f"{'win':>6s} {'wmid':>5s} {'z':>6s} {'dmu':>6s}  source")
    for r in sorted(rs, key=lambda r: (r['date'], r['city'])):
        print(f"{r['date']:10s} {r['city']:5s} {r['frame']:22s} {r['lag']:+5.0f} {r['mu']:6.2f} {r['sig']:5.2f} {100*r['rmse']:5.2f} "
              f"{r['mod']:>6s} {r['pm']:5.3f} {r['win']:>6s} {r['pw']:5.3f} {r['z']:+6.2f} "
              f"{'n/a' if r['dmu'] is None else format(r['dmu'], '+.2f'):>6s}  {r['src']}")
    print('(lag = frame - anchor, minutes; rmse = fit RMSE in cents per bracket; dmu = mu(anchor) - mu(first archived '
          'complete ladder))')
    dates = sorted({r['date'] for r in rs})
    print(f'\nn = {len(rs)} city-days over {len(dates)} dates: ' +
          ', '.join(f"{d} ({sum(r['date'] == d for r in rs)})" for d in dates))
    # 1. modal gap
    print('\n[1] Modal bracket: realised hit rate - mean normalised modal mid (gap); 90% CI by date-cluster bootstrap')
    g_all = gap(rs); ci = boot(rs, gap)
    print(f"  ALL        n {len(rs):3d}  hits {sum(r['hit'] for r in rs):3d}  hit rate {np.mean([r['hit'] for r in rs]):.3f}  "
          f"mean modal mid {np.mean([r['pm'] for r in rs]):.3f}  gap {c(g_all)}  CI [{c(ci[0])}, {c(ci[1])}]")
    for d in dates:
        x = [r for r in rs if r['date'] == d]
        print(f"  {d} n {len(x):3d}  hits {sum(r['hit'] for r in x):3d}  hit rate {np.mean([r['hit'] for r in x]):.3f}  "
              f"mean modal mid {np.mean([r['pm'] for r in x]):.3f}  gap {c(gap(x))}")
    pre = [r for r in rs if r['date'] >= '2026-12-10']
    if pre:
        cp = boot(pre, gap)
        print(f"  from 2026-12-10 (Gate 0's declared window) n {len(pre)}  dates {len({r['date'] for r in pre})}  gap {c(gap(pre))}  CI [{c(cp[0])}, {c(cp[1])}]")
    print(f'  (each CI resamples whole dates; with {len(dates)} dates it is rough, and a 2-date subset CI is only the range '
          f'of its two date gaps)')
    tt = {}
    for key, nm in (('sig', 'sigma_mkt'), ('dmu', '|dmu_mkt|')):
        top, cut = top_tercile(rs, key)
        tt[key] = (top, gap(top))
        cit = boot(top, gap) if top else (float('nan'),) * 2
        if top:
            print(f"  top tercile {nm:9s} (>= {cut:.2f}F) n {len(top):3d}  hits {sum(r['hit'] for r in top):3d}  "
                  f"mean modal mid {np.mean([r['pm'] for r in top]):.3f}  gap {c(tt[key][1])}  CI [{c(cit[0])}, {c(cit[1])}]"
                  f"  dates {len({r['date'] for r in top})}")
    # 2. z^2
    z2 = np.mean([r['z'] ** 2 for r in rs]); ez = np.mean([1 + 0.25 / r['sig'] ** 2 for r in rs])
    ciz = boot(rs, lambda x: np.mean([r['z'] ** 2 for r in x]))
    print(f'\n[2] Winning-bracket centre z under N(mu, sigma) (tails 1F beyond their edge)\n'
          f'  mean z^2 {z2:.3f}  CI [{ciz[0]:.3f}, {ciz[1]:.3f}]   expected if calibrated mean(1 + 0.25/sigma^2) {ez:.3f}   '
          f'mean z {np.mean([r["z"] for r in rs]):+.3f}   |z|>2: {sum(abs(r["z"]) > 2 for r in rs)}')
    # 3. PIT
    print('\n[3] Randomised PIT, deciles (U uniform within the winning bracket; flat = calibrated, U-shape = too narrow)')
    for lab, cdf in (('ladder mids', lambda r: (r['p'][:r['iw']].sum(), r['p'][r['iw']])),
                     ('fitted normal', lambda r: (lambda q: (q[:r['iw']].sum(), q[r['iw']]))(probs(r['L'], r['mu'], r['sig'])))):
        pit = []
        for r in rs:
            a, w = cdf(r); pit.append(float(a + RNG.random() * w))
        h = np.histogram(pit, bins=10, range=(0, 1))[0]
        print(f"  {lab:13s} " + ' '.join(f'{x:3d}' for x in h) + f"   (expected {len(rs) / 10:.1f} per decile; "
              f"outer two deciles {h[0] + h[-1]} vs {len(rs) / 5:.1f})")
    # 4. Brier
    print('\n[4] Six-bracket Brier (sum over the ladder of (p - y)^2, mean over city-days; lower is better)')
    def brier(r, q):
        y = np.zeros(len(r['L'])); y[r['iw']] = 1; return float(((q - y) ** 2).sum())
    line = [('market (norm. mids)', lambda r: r['p'])] + [
        (f'normal sigma x {k:g}', (lambda k: lambda r: probs(r['L'], r['mu'], r['sig'] * k))(k)) for k in (1.0, 1.25, 1.5, 2.0)]
    for lab, f in line:
        b = [brier(r, f(r)) for r in rs]
        print(f'  {lab:20s} {np.mean(b):.3f}')
    # 5. tails (P4-08)
    print('\n[5] Tails / cheap brackets (P4-08 tail NO maker sells YES at about the YES ask)')
    grp = collections.defaultdict(lambda: [0, 0.0, 0.0, 0])
    for r in rs:
        for i, row in enumerate(r['L']):
            y = int(i == r['iw'])
            keys = []
            if i in (0, len(r['L']) - 1):
                keys.append('both tails')
            if r['p'][i] <= 0.12:
                keys.append('all brackets mid<=0.12')
            for k in keys:
                g = grp[k]; g[0] += 1; g[1] += r['p'][i]; g[2] += row[4]; g[3] += y
    for k in ('both tails', 'all brackets mid<=0.12'):
        n, sp, sa, yy = grp[k]
        if n:
            print(f'  {k:24s} n {n:3d}  YES won {yy:3d}  realised {yy / n:.3f}  mean norm. mid {sp / n:.3f}  '
                  f'mean YES ask {sa / n:.3f}')
    return g_all, tt, z2


print('WEATHER-007 Gate 0 (Kalshi-only PIT), interim read. Run', datetime.datetime.now(datetime.timezone.utc)
      .strftime('%Y-%m-%dT%H:%MZ'))
print(f'Frames: {len(frames)} ({iso(FT[0])} .. {iso(FT[-1])}); days: ' +
      ', '.join(f'{d}:{n}' for d, n in sorted(collections.Counter(r.split("/")[0] for _, r, _ in frames).items())))
prim = [r for r in rows_out if r['anc'] == 'D-1 19:00']
sec = [r for r in rows_out if r['anc'] == 'D0 08:00']
res = report(prim, 'PRIMARY anchor: D-1 19:00 LST (+-90 min)  -- the Gate 0 anchor')
report(sec, 'SECONDARY anchor: D0 08:00 LST (+-90 min)  -- reported separately, not part of the gate')

print('\n=== Gate 0 shelve rule, applied mechanically to the PRIMARY anchor ===')
if res:
    g_all, tt, z2 = res
    a = g_all >= -0.02; b = all(v[1] >= -0.03 for v in tt.values() if v[0]); cz = z2 <= 1.3
    print(f'  overall gap {c(g_all)} >= -2c: {a};  top-tercile gaps ' +
          ', '.join(f"{k} {c(v[1])}" for k, v in tt.items()) + f' all >= -3c: {b};  mean z^2 {z2:.3f} <= 1.3: {cz}')
    print(f'  SHELVE condition met: {(a and b) or cz}')
    n = len(prim); full = n >= 300 and datetime.date.today() >= datetime.date(2027, 1, 15)
    print(f'  sample {n}/300 city-days, today {datetime.date.today()} vs 2027-01-15: '
          + ('COMPLETE -- this is the Gate 0 decision' if full else 'INTERIM -- NOT the decision'))
print('\n=== Excluded (reason -> events), per anchor ===')
grp = collections.defaultdict(list)
for tk, why in sorted(set(excluded)):
    grp[re.sub(r' \(nearest .*\)$', '', why)].append(tk)
for why in sorted(grp):
    print(f'  {why}  [{len(grp[why])}]')
    tks = grp[why]
    for i in range(0, len(tks), 5):
        print('      ' + ' '.join(f'{t:22s}' for t in tks[i:i + 5]))
print('\nNEEDS_RESULT (no settled.json / WINS / MANUAL / market-decided winner):', ' '.join(sorted(set(needs))) or 'none')
