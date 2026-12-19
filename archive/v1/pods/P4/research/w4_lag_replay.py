# WEATHER-004 leak-free archive test (P4 researcher, 2026-12-13; read-only on data/): does the KXHIGH ladder re-price
# with a lag after the NWS hourly forecast for the settlement-day max changes?
#
# What it does.
#   1. Resolution. Prints the `data` commit cadence, the cadence of fresh `nws_<city>` fetches (the `ts` of each feed in
#      cache/ext.json), how often `updateTime` changes and how long after `updateTime` the engine first held the content,
#      the snap-frame cadence (data/snaps/<day>/<HHMM>.json.gz, the only archived ladder quotes) and how far the recorded
#      trade prints (data/episodes/<day>/steps.jsonl.gz) reach back inside each 30-min step.
#   2. Versions. Per city, the sequence of fetches; the "current" content is the newest updateTime seen so far (MIA/AUS
#      sometimes serve an older updateTime again; such a regression is ignored). A new version becomes VISIBLE at t_v =
#      the fetch ts of the first fetch that carries it (the engine held it from that tick); t_prev = the fetch before it.
#   3. Events. For each KXHIGH event (7 cities with an nws_ feed; LST day from the ticker, p4_tail_no_maker_m1.day_start)
#      and each pair (previous version, new version) with t_v - t_prev <= 45 min (no gap) and t_v before 12:00 LST of the
#      settlement day: d = max(new hourly temps) - max(old hourly temps), both over the hours present in BOTH versions inside
#      the LST day, which must include 12-17 LST. |d| >= 2 F = primary set; |d| >= 1 F = secondary; all pairs = power check.
#   4. Ladder centre per frame: YES mid (yb missing -> 0, ya missing -> 1), normalised over the ladder; mean of bracket
#      centres (tails 1 F past the strike, as nws_vs_market_cal.py) and the piecewise-uniform median. Frames: F_prev = the
#      frame of the last old-content tick (in [t_v - 45 min, t_v - 60 s)); F_v = the first frame at/after the visibility tick
#      (in [t_v - 60 s, t_v + 15 min]; snaps and NWS fetches share the slow tick); F_v+h = nearest frame to t_v + h
#      (+-12 min), h = 30..180 min; plus the frame nearest t_u - 60 min (t_u = updateTime) and the last frame of the LST day.
#      share1 = (c(F_v) - c(F_prev)) / (c(F_v+60) - c(F_prev)). beta = sum(move * d) / sum(d^2), move = c(F_v+60) - c(F_prev)
#      (post) or c(F_v+60) - c(t_u - 60 min) (total); 90% interval from a city-day cluster bootstrap. Control: |centre move|
#      over 80-100 min frame pairs of the same ladders (same window rules) with no |d| >= 1 F version visible inside.
#   5. Tradability at F_v: fit N(mu, sigma) to the F_prev mids (least squares on bracket probabilities), shift mu by
#      beta * d (beta = 0.7, the idea file's pre-declared example; 0 = unshifted control) and flag any bracket whose YES ask
#      (or NO ask = 1 - YES bid) sits >= fee + 3c under the shifted fair, fee = ceil_to_cent(0.07 C P (1-P)) / C with
#      C = min(touch size, floor($50 / P)). Outcome: Kalshi result from data/meta/settled.json or settled_day.WINS only.
#
# No-look-ahead rule. A version is used only from its own fetch ts on (t_v); every decision quantity at F_v (the fitted
#   mu/sigma, d, the quotes) comes from frames and fetches stamped <= F_v (same tick). Frames after F_v, the end-of-day
#   centre and Kalshi results are OUTCOMES, used only to measure the move and to score; never fed back into a decision.
#   beta for the tradability test is fixed in advance (0.7), not fitted here.
#
# Usage (from the repo root): python3 pods/P4/research/w4_lag_replay.py <SP>
#   <SP>/dh = blob-less bare clone of the `data` branch with the cache/ext.json blobs fetched, e.g.
#     git clone --bare --filter=blob:none --single-branch --branch data <origin url> <SP>/dh
#     git -C <SP>/dh rev-list --objects --missing=print HEAD -- cache/ext.json | grep '^?' | cut -c2- \
#       | git -C <SP>/dh fetch origin --stdin
#   A slim per-commit extract is cached at <SP>/w4ext.json.
import bisect, collections, datetime, glob, gzip, json, math, os, random, statistics, subprocess, sys
sys.path.insert(0, '.')
from strategies.p4_weather.p4_tail_no_maker_m1 import CITY_FEED, P4TailNoMaker
from engine.sdk import norm_cdf

SP = sys.argv[1]; DH = SP + '/dh'; CACHE = SP + '/w4ext.json'
S = P4TailNoMaker.__new__(P4TailNoMaker)
CITIES = sorted({v[0] for v in CITY_FEED.values()})
SAME_TICK = 60; MIN = 60; BETA_TRADE = 0.7; EDGE = 0.03


def ts(s):
    return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%m-%dT%H:%MZ')


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))] if xs else float('nan')


# ---------- 1. data commits and per-commit nws_ extracts ----------
log = subprocess.run(['git', '-C', DH, 'log', '--format=%H %ct', 'HEAD'], capture_output=True, text=True).stdout.split()
commits = sorted((int(log[i + 1]), log[i]) for i in range(0, len(log), 2))
EXT = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
missing = [sha for _, sha in commits if sha not in EXT]
if missing:
    cat = subprocess.Popen(['git', '-C', DH, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in missing:
        cat.stdin.write((sha + ':cache/ext.json\n').encode()); cat.stdin.flush()
        hdr = cat.stdout.readline().split()
        if hdr[-1] == b'missing':
            EXT[sha] = {}; continue
        raw = cat.stdout.read(int(hdr[2])); cat.stdout.read(1)
        ext = json.loads(raw); out = {}
        for c in CITIES:
            n = ext.get(c) or {}; pr = ((n.get('data') or {}).get('properties')) or {}; per = []
            for p in pr.get('periods') or []:
                v = p.get('temperature')
                if isinstance(v, dict):
                    v = None if v.get('value') is None else (v['value'] * 1.8 + 32 if 'degC' in str(v.get('unitCode')) else v['value'])
                if isinstance(v, (int, float)) and p.get('startTime'):
                    per.append([ts(p['startTime']), float(v)])
            out[c] = {'ts': n.get('ts'), 'upd': pr.get('updateTime'), 'per': per}
        EXT[sha] = out
    cat.stdin.close(); json.dump(EXT, open(CACHE, 'w'))

cts = [c for c, _ in commits]; gaps = [b - a for a, b in zip(cts, cts[1:])]
print(f'RESOLUTION\n data commits {len(commits)} ({iso(cts[0])} .. {iso(cts[-1])}); gap median {statistics.median(gaps) / MIN:.1f} min, '
      f'p10 {q(gaps, .1) / MIN:.1f}, p90 {q(gaps, .9) / MIN:.1f}; gaps > 2 h: {sum(g > 7200 for g in gaps)}')

# per city: fetch sequence [(fetch ts, first commit ct carrying it, updateTime, periods)]
FETCH = {}
for c in CITIES:
    seq = []
    for ct, sha in commits:
        e = (EXT[sha] or {}).get(c) or {}
        if e.get('ts') and e.get('per') and (not seq or e['ts'] != seq[-1][0]):
            seq.append((e['ts'], ct, e['upd'], e['per']))
    FETCH[c] = sorted(seq)

fg = []; vis_lag = []; n_upd = {}; regress = {}
for c in CITIES:
    f = FETCH[c]; fg += [b[0] - a[0] for a, b in zip(f, f[1:]) if b[0] - a[0] < 3600]
    seen = set(); newest = ''; regress[c] = 0
    for t, ct, u, _ in f:
        if u and u < newest:
            regress[c] += 1
        if u and u > newest:
            vis_lag.append((t - ts(u)) / MIN); newest = u
        seen.add(u)
    n_upd[c] = len(seen)
print(f' nws_ fresh fetches per city {len(FETCH[CITIES[0]])}; fetch gap (excl. outages) median {statistics.median(fg) / MIN:.1f} min, '
      f'p10 {q(fg, .1) / MIN:.1f}, p90 {q(fg, .9) / MIN:.1f}')
print(f' distinct updateTime per city {n_upd}; updateTime regressions (older content served again) {regress}')
print(f' new updateTime -> first engine fetch carrying it (min): n {len(vis_lag)}, median {statistics.median(vis_lag):.0f}, '
      f'p10 {q(vis_lag, .1):.0f}, p90 {q(vis_lag, .9):.0f} (includes versions first seen after an outage)')
lag_ct = [ct - t for c in CITIES for t, ct, _, _ in FETCH[c]]
print(f' fetch ts -> first data commit carrying it (min): median {statistics.median(lag_ct) / MIN:.1f}, max {max(lag_ct) / MIN:.1f}')

# ---------- frames: ladders per event ----------
SER = {s: v for s, v in CITY_FEED.items()}
LAD = collections.defaultdict(dict)        # event -> {frame ts: [markets]}
frames = []
for path in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(path)); now = float(d['ts']); frames.append(now)
    for m in d.get('markets') or []:
        if m.get('series') in SER and m.get('strike'):
            LAD[m['event']].setdefault(now, []).append(m)
frames.sort(); fgap = [b - a for a, b in zip(frames, frames[1:])]
print(f' snap frames {len(frames)} ({iso(frames[0])} .. {iso(frames[-1])}); gap median {statistics.median(fgap) / MIN:.1f} min, '
      f'p90 {q(fgap, .9) / MIN:.1f}, gaps > 2 h {sum(g > 7200 for g in fgap)}; no other per-commit ladder quotes exist in `data`')
co = []
for t in frames:
    near = min((abs(f[0] - t) for f in FETCH[CITIES[0]]), default=1e9); co.append(near)
print(f' frames whose tick also fetched nws_ (|fetch ts - frame ts| <= 60 s): {sum(x <= 60 for x in co)} of {len(frames)}')
reach = []
for path in sorted(glob.glob('data/episodes/2026-12-*/steps.jsonl.gz')):
    prev = None
    for line in gzip.open(path).read().decode().splitlines():
        r = json.loads(line); tr = [x['ts'] for x in r.get('trades') or [] if x['t'].startswith('KXHIGH')]
        if tr and prev:
            reach.append(min(1.0, (r['ts'] - min(tr)) / (r['ts'] - prev)))
        prev = r['ts']
print(f' recorded KXHIGH prints reach back a median {statistics.median(reach):.2f} of each step (p10 {q(reach, .1):.2f}, '
      f'p90 {q(reach, .9):.2f}; n {len(reach)}): a capped rolling sample, not a full tape -> not used for timing')


# ---------- ladder geometry ----------
def deg(st):
    k, f, c = st.get('type'), st.get('floor'), st.get('cap')
    if k == 'between':
        return math.ceil(f - 1e-6), math.floor(c + 1e-6)
    if k == 'greater':
        return math.floor(f + 1e-6) + 1, None
    if k == 'less':
        return None, math.ceil(c - 1e-6) - 1
    return None


def brackets(ms):
    out = []
    for m in ms:
        r = deg(m['strike'])
        if r is None or (m.get('ya') is None and m.get('yb') is None):
            continue
        lo, hi = r; yb = m.get('yb') or 0.0; ya = m.get('ya') if m.get('ya') is not None else 1.0
        cen = (lo + hi) / 2 if lo is not None and hi is not None else (lo if hi is None else hi)
        a = (lo - 0.5) if lo is not None else cen - 0.5; b = (hi + 0.5) if hi is not None else cen + 0.5
        out.append(dict(m=m, lo=lo, hi=hi, cen=cen, a=a, b=b, mid=(yb + ya) / 2))
    out.sort(key=lambda x: x['cen'])
    return out


def centre(ms):
    bs = brackets(ms); z = sum(b['mid'] for b in bs)
    if len(bs) < 4 or z <= 0:
        return None, None
    mean = sum(b['mid'] * b['cen'] for b in bs) / z
    acc = 0.0; med = None
    for b in bs:
        p = b['mid'] / z
        if acc + p >= 0.5:
            med = b['a'] + (b['b'] - b['a']) * (0.5 - acc) / p; break
        acc += p
    return mean, med


def pb(lo, hi, mu, sg):
    a = 0.0 if lo is None else norm_cdf((lo - 0.5 - mu) / sg)
    b = 1.0 if hi is None else norm_cdf((hi + 0.5 - mu) / sg)
    return max(b - a, 0.0)


def fit(ms):
    bs = brackets(ms); z = sum(b['mid'] for b in bs); m0, _ = centre(ms); best = None
    for i in range(-40, 41):
        mu = m0 + i * 0.1
        for j in range(8, 121):
            sg = j * 0.05
            e = sum((pb(b['lo'], b['hi'], mu, sg) - b['mid'] / z) ** 2 for b in bs)
            if best is None or e < best[0]:
                best = (e, mu, sg)
    return best[1], best[2], math.sqrt(best[0] / len(bs))


def fee(p, c):
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100 / c


# ---------- versions and events ----------
def versions(c):
    """[(t_v, t_prev, updateTime, periods)] for each new (newest-so-far) updateTime."""
    out = []; newest = ''; prev_t = None
    for t, ct, u, per in FETCH[c]:
        if u and u > newest:
            if newest:
                out.append((t, prev_t, u, per, ct))
            newest = u; cur = per
        prev_t = t
    return out


def cur_at(c, t):
    """periods of the newest content fetched at or before t."""
    best = None; newest = ''
    for ft, ct, u, per in FETCH[c]:
        if ft > t:
            break
        if u and u > newest:
            newest = u; best = per
    return best


def frame_near(fr, t, tol):
    ks = sorted(fr); i = bisect.bisect_left(ks, t); cand = [k for k in ks[max(0, i - 1):i + 1] if abs(k - t) <= tol]
    return min(cand, key=lambda k: abs(k - t)) if cand else None


settled = {k[2:]: v[0] for k, v in json.load(open('data/meta/settled.json')).items()}
WINS = {}
for line in open('pods/P4/research/settled_day.py'):
    if line.strip().startswith('"DEC'):
        k, v = line.split(':', 1); WINS[k.strip().strip('"')] = eval(v.strip().rstrip(','))


def result(tk):
    """Kalshi result of a KXHIGH ticker (1/0) from settled.json, or from the event's known winner; else None."""
    if tk in settled:
        return settled[tk]
    ev = tk.rsplit('-', 1)[0]; ser, day = ev.split('-')[0], ev.split('-')[1][2:]
    w = WINS.get(day, {}).get(ser[6:])
    if w is None:
        w = next((k.rsplit('-', 1)[1] for k, v in settled.items() if k.startswith(ev + '-') and v == 1.0), None)
    return None if w is None else float(tk.endswith('-' + w))


EVS = []; CTRL = []
for ev, fr in sorted(LAD.items()):
    ser = ev[2:].split('-')[0]; key, off = SER[ser]
    any_m = next(iter(fr.values()))[0]; s0 = S.day_start(ev, any_m.get('close'), off)
    if s0 is None:
        continue
    pk = set(range(int(s0 + 12 * 3600), int(s0 + 18 * 3600), 3600))
    vs = versions(key); shifts = []
    for t_v, t_prev, u, per, ct in vs:
        if t_prev is None or t_v - t_prev > 45 * MIN or t_v >= s0 + 12 * 3600:
            continue
        old = cur_at(key, t_prev)
        if old is None:
            continue
        on = {int(a): v for a, v in old if s0 <= a < s0 + 86400}; nn = {int(a): v for a, v in per if s0 <= a < s0 + 86400}
        com = set(on) & set(nn)
        if not pk <= com:
            continue
        mo, mx = max(on[h] for h in com), max(nn[h] for h in com); dlt = mx - mo
        fp = [k for k in fr if t_v - 45 * MIN <= k < t_v - SAME_TICK]; fv = [k for k in fr if t_v - SAME_TICK <= k <= t_v + 15 * MIN]
        shifts.append((t_v, dlt))
        if not fp or not fv:
            continue
        Fp, Fv = max(fp), min(fv); tu = ts(u)
        if centre(fr[Fp])[0] is None or centre(fr[Fv])[0] is None:   # ladder not fully listed yet (< 4 quoted brackets)
            continue
        row = dict(ev=ev[2:], city=key[4:], cd=ev, d=dlt, mo=mo, mx=mx, tu=tu, tv=t_v, tprev=t_prev, ct=ct, Fp=Fp, Fv=Fv,
                                         s0=s0, c={}, cm={})
        for lab, t in [('pre60u', frame_near(fr, tu - 60 * MIN, 12 * MIN)), ('Fp', Fp), ('Fv', Fv)] + \
                [(f'+{h}', frame_near(fr, t_v + h * MIN, 12 * MIN)) for h in (30, 60, 90, 120, 180)] + \
                [('close', max([k for k in fr if k < s0 + 86400], default=None))]:
            if t is not None:
                mn, md = centre(fr[t]); row['c'][lab] = mn; row['cm'][lab] = md
        # tradability at F_v: mu/sigma from F_prev mids only
        mu, sg, rms = fit(fr[Fp]); row['fit'] = (mu, sg, rms); trades = {}
        for beta in (BETA_TRADE, 1.0, 0.0):
            tl = []
            for m in fr[Fv]:
                r = deg(m['strike'])
                if r is None:
                    continue
                fy = pb(r[0], r[1], mu + beta * dlt, sg)
                for side, px, sz, fair in (('Y', m.get('ya'), m.get('yas'), fy),
                                           ('N', (1 - m['yb']) if m.get('yb') else None, m.get('ybs'), 1 - fy)):
                    if px is None or not (0 < px < 1) or not sz or sz < 1:
                        continue
                    c = max(1, min(int(sz), int(50 / px))); f = fee(px, c)
                    if fair - px >= f + EDGE:
                        res = result(m['id'][2:]); win = None if res is None else (res == 1.0) == (side == 'Y')
                        tl.append(dict(tk=m['id'][2:], side=side, px=round(px, 2), sz=sz, fair=round(fair, 3), edge=round(fair - px - f, 3),
                                       fee=f, win=win))
            trades[beta] = tl
        row['tr'] = trades
        EVS.append(row)
    # control windows: frame pairs 80-100 min apart, before 12 LST of the day, no |d| >= 1 version visible in between
    ks = sorted(fr)
    for i, a in enumerate(ks):
        if a >= s0 + 12 * 3600:
            break
        for b in ks[i + 1:]:
            if 80 * MIN <= b - a <= 100 * MIN:
                if any(a - 30 * MIN < tv <= b and abs(dd) >= 1 for tv, dd in shifts):
                    break
                ca, cb = centre(fr[a])[0], centre(fr[b])[0]
                if ca is not None and cb is not None:
                    CTRL.append(abs(cb - ca))
                break

# ---------- report ----------
def mv(r, lab, base='Fp', med=False):
    c = r['cm'] if med else r['c']
    return None if c.get(lab) is None or c.get(base) is None else c[lab] - c[base]


print(f'\nPAIRS (consecutive versions, no gap, before 12 LST of the settlement day, 12-17 LST in both, ladder framed): {len(EVS)}; '
      f'|d| >= 1: {sum(abs(r["d"]) >= 1 for r in EVS)}; |d| >= 2: {sum(abs(r["d"]) >= 2 for r in EVS)}')
print(' d distribution', sorted(collections.Counter(r['d'] for r in EVS).items()))
print(' t_v - updateTime on these pairs (min): median', round(statistics.median([(r['tv'] - r['tu']) / MIN for r in EVS])),
      'p10', round(q([(r['tv'] - r['tu']) / MIN for r in EVS], .1)), 'p90', round(q([(r['tv'] - r['tu']) / MIN for r in EVS], .9)),
      '| updateTime before the previous (old-content) fetch on', sum(r['tu'] <= r['tprev'] for r in EVS), 'of', len(EVS))

H = ['pre60u', 'Fp', 'Fv', '+30', '+60', '+90', '+120', '+180', 'close']
print('\nEVENTS |d| >= 1 F (centre = YES-mid mean, degF; moves relative to F_prev; * = |d| >= 2)')
print(' event               old>new d   updateTime  t_prev  t_v(LST h) | pre60u    Fp  | Fv   +30   +60   +90  +120  +180  close | '
      'share1 | fit mu/sig/rms | tradable (beta 0.7): side px x size fair -> win')
for r in sorted([r for r in EVS if abs(r['d']) >= 1], key=lambda r: r['tv']):
    s = lambda lab: f"{mv(r, lab):+5.2f}" if mv(r, lab) is not None else '   - '
    e60 = mv(r, '+60'); f1 = mv(r, 'Fv'); sh = f1 / e60 if e60 and f1 is not None and abs(e60) > 1e-9 else None
    lsth = (r['tv'] - r['s0']) / 3600
    tl = r['tr'][BETA_TRADE]
    print(f" {r['ev']:19s} {r['mo']:3.0f}>{r['mx']:3.0f} {r['d']:+3.0f}{'*' if abs(r['d']) >= 2 else ' '} {iso(r['tu'])[3:]} {iso(r['tprev'])[6:]} {iso(r['tv'])[6:]}({lsth:+5.1f}) | "
          f"{s('pre60u')} {r['c']['Fp']:5.1f} | {s('Fv')} {s('+30')} {s('+60')} {s('+90')} {s('+120')} {s('+180')} {s('close')} | "
          f"{(f'{sh:+5.2f}' if sh is not None else '  -  ')} | {r['fit'][0]:.1f}/{r['fit'][1]:.2f}/{r['fit'][2]:.3f} | "
          + ('; '.join(f"{x['tk'].rsplit('-', 1)[1]} {x['side']} {x['px']}x{x['sz']:.0f} f{x['fair']} -> {x['win']}" for x in tl) or 'none'))


def summarise(lab, rs):
    print(f'\n{lab}: n {len(rs)} on {len({r["cd"] for r in rs})} city-days')
    if not rs:
        return
    for med in (False, True):
        tag = 'median-centre' if med else 'mean-centre  '
        sg = lambda r, h: (mv(r, h, med=med) * (1 if r['d'] > 0 else -1)) if mv(r, h, med=med) is not None else None
        row = []
        for h in ('Fv', '+30', '+60', '+90', '+120', '+180', 'close'):
            xs = [sg(r, h) for r in rs if sg(r, h) is not None]
            row.append(f"{h} {statistics.median(xs):+.2f} (n{len(xs)}, {sum(x > 0 for x in xs)} with d)" if xs else f'{h} -')
        pre = [(r['c' if not med else 'cm']['Fp'] - r['c' if not med else 'cm']['pre60u']) * (1 if r['d'] > 0 else -1)
               for r in rs if r['c'].get('pre60u') is not None]
        print(f'  {tag} median signed move (in the direction of d, F) vs F_prev: ' + ' | '.join(row))
        print(f'  {tag} pre-move (updateTime-60 min -> F_prev, signed): median {statistics.median(pre) if pre else float("nan"):+.2f}, '
              f'n {len(pre)}, with d {sum(x > 0 for x in pre)}, against {sum(x < 0 for x in pre)}, zero {sum(x == 0 for x in pre)}')
    shares = []; sh_dir = []
    for r in rs:
        e, f = mv(r, '+60'), mv(r, 'Fv')
        if e is not None and f is not None and abs(e) > 1e-9:
            shares.append(f / e)
            if e * r['d'] > 0:
                sh_dir.append(f / e)
    print(f"  share1 = move(F_v)/move(F_v+60): all n {len(shares)} median {statistics.median(shares) if shares else float('nan'):.2f}; "
          f"where the 60-min move is in d's direction n {len(sh_dir)} median {statistics.median(sh_dir) if sh_dir else float('nan'):.2f}, "
          f">= 0.70: {sum(x >= 0.7 for x in sh_dir)}")
    g0 = [r['mo'] - r['c']['Fp'] for r in rs]; g1 = [r['mx'] - r['c']['Fp'] for r in rs]
    tow = sum(abs(y) < abs(x) for x, y in zip(g0, g1)); awy = sum(abs(y) > abs(x) for x, y in zip(g0, g1))
    print(f"  NWS max minus the F_prev ladder centre (F): before the update median {statistics.median(g0):+.2f}, after "
          f"{statistics.median(g1):+.2f}; the update moved NWS TOWARD the ladder on {tow}, away on {awy}, equal {len(rs) - tow - awy} "
          f"(the hourly max reads ~1.4 F under the CLI max per 2026-12-11-nws-vs-market.md, so raw gaps lean negative)")
    big = [r for r in rs if mv(r, '+60') is not None and abs(mv(r, '+60')) > q(CTRL, .9)]
    print(f"  60-min move larger than the control p90 ({q(CTRL, .9):.2f} F): {len(big)} of {len(rs)}"
          + (f", of which in d's direction {sum(mv(r, '+60') * r['d'] > 0 for r in big)}" if big else ''))
    for lab2, base, hz in (('post (F_prev -> F_v+60)', 'Fp', '+60'), ('total (updateTime-60 -> F_v+60)', 'pre60u', '+60'),
                           ('post, F_prev -> F_v+30', 'Fp', '+30'), ('post, F_prev -> F_v+180', 'Fp', '+180'),
                           ('to the last frame of the LST day (outcome-laden: obs arrive)', 'Fp', 'close')):
        pts = [(r['d'], mv(r, hz, base), r['cd']) for r in rs if mv(r, hz, base) is not None]
        if len(pts) < 2:
            print(f'  beta {lab2}: n {len(pts)}'); continue
        b = sum(x * y for x, y, _ in pts) / sum(x * x for x, y, _ in pts)
        cl = collections.defaultdict(list)
        for p in pts:
            cl[p[2]].append(p)
        keys = sorted(cl); rnd = random.Random(4); bs = []; bse = []
        for _ in range(10000):
            smp = [p for k in (rnd.choice(keys) for _ in keys) for p in cl[k]]
            den = sum(x * x for x, y, _ in smp)
            if den:
                bs.append(sum(x * y for x, y, _ in smp) / den)
            smp = [rnd.choice(pts) for _ in pts]; den = sum(x * x for x, y, _ in smp)
            if den:
                bse.append(sum(x * y for x, y, _ in smp) / den)
        print(f'  beta {lab2}: {b:+.3f} (n {len(pts)}, {len(keys)} city-days); 90% cluster-bootstrap [{q(bs, .05):+.3f}, {q(bs, .95):+.3f}]; '
              f'event-bootstrap [{q(bse, .05):+.3f}, {q(bse, .95):+.3f}]')
    for beta in (BETA_TRADE, 1.0, 0.0):
        tl = [x for r in rs for x in r['tr'][beta]]
        ev = sum(bool(r['tr'][beta]) for r in rs); known = [x for x in tl if x['win'] is not None]
        pl = [float(x['win']) - x['px'] - x['fee'] for x in known]
        best = [max(r['tr'][beta], key=lambda x: x['edge']) for r in rs if r['tr'][beta]]
        bk = [x for x in best if x['win'] is not None]; bpl = [float(x['win']) - x['px'] - x['fee'] for x in bk]
        print(f'  tradable at F_v, beta {beta}: {len(tl)} bracket-sides on {ev} events; median touch size '
              f"{statistics.median([x['sz'] for x in tl]) if tl else 0:.0f}; settled {len(known)}, won {sum(x['win'] for x in known)}"
              + (f"; mean px {statistics.mean(x['px'] for x in known):.3f}, mean fair {statistics.mean(x['fair'] for x in known):.3f}, "
                 f"1-lot P&L net of fee {statistics.mean(pl):+.3f}/contract" if known else '')
              + (f" | best-edge leg per event: {len(best)}, settled {len(bk)}, won {sum(x['win'] for x in bk)}, mean px "
                 f"{statistics.mean(x['px'] for x in bk):.3f}, P&L {statistics.mean(bpl):+.3f}/contract, by city-day "
                 f"{sorted(collections.Counter(r['ev'] for r in rs if r['tr'][beta]).values(), reverse=True)}" if bk else ''))
    new = [x for r in rs for x in r['tr'][BETA_TRADE] if (x['tk'], x['side']) not in {(y['tk'], y['side']) for y in r['tr'][0.0]}]
    print(f'  tradable at beta 0.7 but NOT at beta 0 (update-driven): {len(new)}; settled '
          f"{sum(x['win'] is not None for x in new)}, won {sum(bool(x['win']) for x in new)}")


summarise('PRIMARY |d| >= 2 F', [r for r in EVS if abs(r['d']) >= 2])
summarise('SECONDARY |d| >= 1 F', [r for r in EVS if abs(r['d']) >= 1])
summarise('ALL PAIRS (incl. d = 0; power check for beta)', EVS)
ev1 = [abs(mv(r, '+60')) for r in EVS if abs(r['d']) >= 1 and mv(r, '+60') is not None]
ev0 = [abs(mv(r, '+60')) for r in EVS if r['d'] == 0 and mv(r, '+60') is not None]
print(f'\nNOISE: |centre move| F_prev -> F_v+60: |d| >= 1 median {statistics.median(ev1) if ev1 else float("nan"):.2f} (n {len(ev1)}); '
      f'd = 0 median {statistics.median(ev0) if ev0 else float("nan"):.2f} (n {len(ev0)}); control 80-100 min frame pairs with no '
      f'|d| >= 1 version inside: median {statistics.median(CTRL):.2f}, p90 {q(CTRL, .9):.2f} (n {len(CTRL)})')
