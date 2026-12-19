# WEATHER-008 leak-free replay (P4 researcher, 2026-12-13; read-only on data/). KXLOWT evening-low hazard, with the NWS
# hourly forecast the engine actually held at each frame.
#
# What it does. For every KXLOWT event (the seven cities with an obs_/nws_ feed) and every snap frame
# data/snaps/<day>/<HHMM>.json.gz that falls inside the event's LST day (00:00 LST from the ticker date, as
# p4_tail_no_maker_m1.day_start; end = start + 24 h):
#   * L     = running LST-day minimum, whole degF, from ROUTINE METARs (the station's modal report minute, 0.1 degC ->
#             F, rounded half up, as w6_replay.py) from 00:00 LST to the frame. Also L_all = min over every QC-passed
#             report (5-min / special reports included; mostly whole-degC, so coarser). `cov` says whether the
#             QC-passed reports (any minute) cover the day so far (first <= 00:00 LST + 3 h, no gap > 3 h).
#   * R     = the bracket whose YES degrees hold L (p4_low_floor.yes_degrees); its YES bid/ask and sizes, and
#             NO ask = 1 - YES bid (size = YES bid size), NO bid = 1 - YES ask (size = YES ask size): kalshi-api skill.
#   * F_rem = min NWS hourly forecast temperature over periods starting at or after the frame's whole hour and
#             before 24:00 LST; requires the feed to reach the last hour of the LST day. age = frame - updateTime.
#   * dObs  = latest routine METAR (degF) minus the forecast for its nearest whole hour from the same feed.
#   * flag  = (local time >= 12:00 LST) and F_rem <= L - 2                                   [brief's definition]
#     flagF = flag and F_rem <= floor(R) - 1 and age <= 6 h                         [WEATHER-008 file's full flag]
#   Every in-window frame is logged, flagged or not (P1-06: replay every leg).
#   Outcome: data/meta/settled.json when it holds R's ticker; otherwise the realised LST-day minimum from ALL archived
#   obs (any commit; outcome only, never fed to a frame) when the reports cover the whole day (as `cov`, plus a report
#   in the last 1.5 h), else 'n/a'; plus the market-decided winner (leader YES bid >= 0.97 after the LST day ended).
#   An obs-derived break is not Kalshi's result (the CLI/TWC minimum can sit under the reports); tickers lacking a
#   settled.json row are printed under NEEDS_RESULT for the PM.
#
# No-look-ahead rule. A frame at time t uses ONLY data-branch commits whose commit time (epoch seconds, %ct) is <= t:
# the NWS forecast comes from the latest such commit's cache/ext.json (and its fetch ts must be <= t); the obs series
# is the union of the obs_<city> reports in all such commits, each report taken at the latest version committed
# <= t and stamped <= t. The routine-minute mode is computed from those visible reports only.
#
# Usage: python3 pods/P4/research/w8_replay.py <SP> [frames.csv] [--L=rt|a2]
#        --L=rt (default, the brief): L = routine-METAR minimum.  --L=a2 (the WEATHER-008 file / p4_low_floor): L = the
#        2nd-lowest QC-passed report of any minute. R, flag and flagF follow the chosen L; both Ls are logged.
#        <SP>/dh = blob-less bare clone of the data branch; slim per-commit extracts are cached in <SP>/w8ext/.
#        --results=<json> (added 2026-12-15): {ticker: 'yes'|'no'} read by hand from Kalshi's public get_market (status
#        finalized only). Outcome only, never fed to a frame; it ranks after settled.json and before market-decided/obs.
#
# 2026-12-15 changes (outcome/summary only; flags, thresholds and the no-look-ahead rule untouched):
#   * --results file (above). From Dec 11 KXLOWT closes at 23:59 LST, so no snap frame exists after the LST day ends
#     and the market-decided winner is always None for post-outage days; Kalshi's result has to come from outside.
#   * Incomplete city-days: a day whose LST window has not ended by the last snap frame read (e.g. Dec 14 when the run
#     is made at 02Z Dec 15) can still flag later and has no result. It was counted as a covered city-day; it is now
#     listed separately and left out of every summary rate.
import bisect, collections, csv, datetime, glob, gzip, json, math, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from types import SimpleNamespace as NS
from strategies.p4_weather.p4_low_floor import LOWS, QC_BAD
from strategies.p4_weather.p4_tail_no_maker_m1 import P4TailNoMaker

ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
LV = next((a[4:] for a in sys.argv[1:] if a.startswith('--L=')), 'rt')   # rt | a2
SP = ARGS[0]; OUT_CSV = ARGS[1] if len(ARGS) > 1 else None
RES_PATH = next((a[10:] for a in sys.argv[1:] if a.startswith('--results=')), None)
KRES = {k: v for k, v in json.load(open(RES_PATH)).items() if not k.startswith('_')} if RES_PATH else {}
DH = SP + '/dh'; CACHE = SP + '/w8ext'; os.makedirs(CACHE, exist_ok=True)
S = P4TailNoMaker.__new__(P4TailNoMaker)
CITIES = sorted({v[0] for v in LOWS.values()})


def ts(s):
    return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')


def lst(t, off):
    return datetime.datetime.fromtimestamp(t + off * 3600, datetime.timezone.utc).strftime('%H:%M')


def f_of(v, unit):
    return float(v) if 'degF' in str(unit or '') else float(v) * 1.8 + 32.0


# ---- data-branch commits with exact commit epochs; slim cached extracts of cache/ext.json ----
log = subprocess.run(['git', '-C', DH, 'log', '--format=%H %ct', 'HEAD'], capture_output=True, text=True).stdout.split()
commits = sorted((int(log[i + 1]), log[i]) for i in range(0, len(log), 2))
cts = [c[0] for c in commits]


def slim(sha):
    p = f'{CACHE}/{sha}.json'
    if os.path.exists(p):
        return json.load(open(p))
    raw = subprocess.run(['git', '-C', DH, 'show', sha + ':cache/ext.json'], capture_output=True, text=True).stdout
    ext = json.loads(raw or '{}'); out = {}
    for c in CITIES:
        n = ext.get('nws_' + c) or {}; pr = ((n.get('data') or {}).get('properties')) or {}
        per = []
        for q in pr.get('periods') or []:
            v = q.get('temperature')
            if isinstance(v, dict):
                v = None if v.get('value') is None else f_of(v['value'], v.get('unitCode'))
            if isinstance(v, (int, float)) and q.get('startTime'):
                per.append([ts(q['startTime']), float(v)])
        out['nws_' + c] = {'ts': n.get('ts'), 'upd': pr.get('updateTime'), 'gen': pr.get('generatedAt'), 'per': per}
        o = ext.get('obs_' + c) or {}; rows = []
        for fe in ((o.get('data') or {}).get('features')) or []:
            pp = fe.get('properties') or {}; tt = pp.get('temperature') or {}
            if pp.get('timestamp') and isinstance(tt.get('value'), (int, float)):
                rows.append([ts(pp['timestamp']), f_of(tt['value'], tt.get('unitCode')), str(tt.get('qualityControl') or '')])
        out['obs_' + c] = {'ts': o.get('ts'), 'rows': rows}
    json.dump(out, open(p, 'w'))
    return out


with ThreadPoolExecutor(8) as ex:
    EXT = dict(zip([c[1] for c in commits], ex.map(slim, [c[1] for c in commits])))

# obs versions: city -> report ts -> [(commit time, degF, qc)] in commit order
OBS = {c: collections.defaultdict(list) for c in CITIES}
for ct, sha in commits:
    for c in CITIES:
        for t, v, qc in EXT[sha]['obs_' + c]['rows']:
            OBS[c][t].append((ct, v, qc))


def visible(c, t):
    """{report ts: (degF, qc)} as the engine could know it at time t (commit <= t, report <= t)."""
    out = {}
    for rt, vers in OBS[c].items():
        if rt > t:
            continue
        ok = [x for x in vers if x[0] <= t]
        if ok:
            out[rt] = (ok[-1][1], ok[-1][2])
    return out


def routine(rows):
    """[(ts, whole degF)] at the modal report minute (routine METARs), QC-failed dropped."""
    good = [(rt, v) for rt, (v, qc) in rows.items() if qc not in QC_BAD]
    mins = collections.Counter(datetime.datetime.utcfromtimestamp(rt).minute for rt, _ in good)
    if not mins:
        return []
    mm = mins.most_common(1)[0][0]
    return sorted((rt, math.floor(v + 0.5)) for rt, v in good if datetime.datetime.utcfromtimestamp(rt).minute == mm)


def covered(rows, s0, upto, tail=None):
    """reports of any minute cover the day so far: first <= s0 + 3 h, no gap > 3 h; with tail, last >= upto - tail.
    (No tail test per frame: the latest METAR lands 20-60 min late, which delays L, it does not hide the morning.)"""
    xs = sorted(rt for rt, (v, qc) in rows.items() if s0 <= rt < upto and qc not in QC_BAD)
    if not xs or xs[0] > s0 + 10800 or (tail is not None and xs[-1] < upto - tail):
        return False
    return all(b - a <= 10800 for a, b in zip(xs, xs[1:]))


def yes_degrees(st):
    kind, f, c = st.get('type'), st.get('floor'), st.get('cap')
    if kind == 'between':
        return math.ceil(f - 1e-6), math.floor(c + 1e-6)
    if kind == 'greater':
        return math.floor(f + 1e-6) + 1, None
    if kind == 'less':
        return None, math.ceil(c - 1e-6) - 1
    return None


def holds(st, x):
    r = yes_degrees(st or {})
    return r is not None and (r[0] is None or x >= r[0]) and (r[1] is None or x <= r[1])


def fee(p):
    return math.ceil(0.07 * 100 * p * (1 - p)) / 100 if p is not None else None


settled = {k[2:]: v[0] for k, v in json.load(open('data/meta/settled.json')).items()}


def result_of(t):
    """1.0 / 0.0 from data/meta/settled.json, else from the --results file (Kalshi get_market, finalized); else None."""
    if t in settled:
        return settled[t]
    return {'yes': 1.0, 'no': 0.0}.get(KRES.get(t))


# ---- frame loop ----
rows_out = []; ladders = collections.defaultdict(dict)   # event -> {frame ts: {ticker: market}}
LAST = 0.0                                               # latest snap frame read (outcome bookkeeping only)
for path in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(path)); now = float(d['ts']); LAST = max(LAST, now)
    i = bisect.bisect_right(cts, now) - 1
    if i < 0:
        continue
    ct, sha = commits[i]; ext = EXT[sha]
    evs = collections.defaultdict(list)
    for m in d.get('markets') or []:
        if m.get('series') in LOWS and m.get('strike'):
            evs[m['event']].append(m)
    vis_cache = {}
    for ev, ms in evs.items():
        city, off, _ = LOWS[ms[0]['series']]
        s0 = S.day_start(ev, ms[0].get('close'), off)
        if s0 is None:
            continue
        ladders[ev][now] = {m['id'][2:]: m for m in ms}
        if not (s0 <= now < s0 + 86400):
            continue
        if city not in vis_cache:
            vis_cache[city] = visible(city, now)
        vis = vis_cache[city]
        rs = routine(vis)
        day_r = [(rt, v) for rt, v in rs if s0 <= rt <= now]
        L_rt = min(v for _, v in day_r) if day_r else None
        good_all = sorted(math.floor(v + 0.5) for rt, (v, qc) in vis.items() if s0 <= rt <= now and qc not in QC_BAD)
        L_all = good_all[0] if good_all else None
        L_a2 = good_all[1] if len(good_all) > 1 else None
        L = L_a2 if LV == 'a2' else L_rt
        cov = covered(vis, s0, now)
        n = ext['nws_' + city]; age = gage = F_rem = fh = dobs = None
        if n['per'] and n['ts'] is not None and n['ts'] <= now:
            age = (now - ts(n['upd'])) / 3600 if n['upd'] else None
            gage = (now - ts(n['gen'])) / 3600 if n['gen'] else None
            h0 = math.floor(now / 3600) * 3600
            rem = [(st, v) for st, v in n['per'] if h0 <= st < s0 + 86400]
            if rem and max(st for st, _ in n['per']) >= s0 + 86400 - 3600:
                F_rem = round(min(v for _, v in rem)); fh = lst(min(rem, key=lambda x: (x[1], x[0]))[0], off)
            if rs:
                lt, lv = rs[-1]; hr = round(lt / 3600) * 3600
                fc = [v for st, v in n['per'] if st == hr]
                if fc:
                    dobs = lv - fc[0]
        R = next((m for m in ms if L is not None and holds(m['strike'], L)), None)
        lo = yes_degrees(R['strike'])[0] if R else None
        hrs = (now - s0) / 3600
        flag = bool(hrs >= 12 and F_rem is not None and L is not None and F_rem <= L - 2)
        flagF = bool(flag and lo is not None and F_rem <= lo - 1 and age is not None and age <= 6)
        yb, ya = (R.get('yb'), R.get('ya')) if R else (None, None)
        rows_out.append(dict(
            event=ev[2:], city=city, frame=iso(now), lst=lst(now, off), hrs=round(hrs, 2), commit=sha[:8],
            commit_lag_min=round((now - ct) / 60, 1), L=L, L_rt=L_rt, L_all=L_all, L_a2=L_a2, cov=cov, R=R['id'][2:] if R else None,
            R_lo=lo, edge=(L == lo) if R and lo is not None else None, F_rem=F_rem, F_hour=fh,
            age_h=round(age, 2) if age is not None else None, gen_age_h=round(gage, 2) if gage is not None else None,
            dObs=round(dobs, 1) if dobs is not None else None, yb=yb, ybs=R.get('ybs') if R else None, ya=ya,
            yas=R.get('yas') if R else None, no_ask=round(1 - yb, 2) if yb else None, no_ask_sz=R.get('ybs') if R else None,
            no_bid=round(1 - ya, 2) if ya else None, no_bid_sz=R.get('yas') if R else None, flag=flag, flagF=flagF,
            s0=s0, off=off))

# ---- outcomes (never fed to a frame): settled.json; else realised LST-day minimum from ALL archived obs; plus the
# market-decided winner (leader YES bid >= 0.97 in a frame after the LST day ended) as a cross-check. Neither of the
# last two is Kalshi's result: the CLI/TWC minimum can sit 1-2 F under the reports (see the AUS/DEN Dec 9 rows).
ALL = {c: {rt: (vers[-1][1], vers[-1][2]) for rt, vers in OBS[c].items()} for c in CITIES}
RT = {c: routine(ALL[c]) for c in CITIES}


def realised(city, s0):
    """(routine-METAR min, all-report min) whole degF over the LST day, and the routine min's time; None if not covered."""
    if not covered(ALL[city], s0, s0 + 86400, tail=5400):
        return None, None
    rs = [(rt, v) for rt, v in RT[city] if s0 <= rt < s0 + 86400]
    a_min = min(math.floor(v + 0.5) for rt, (v, qc) in ALL[city].items() if s0 <= rt < s0 + 86400 and qc not in QC_BAD)
    r_min = min(v for _, v in rs) if rs else None
    return (r_min, a_min), (min(rt for rt, v in rs if v == r_min) if rs else None)


def market_decided(ev, s0):
    for t in sorted(ladders['K:' + ev]):
        if t >= s0 + 86400:
            lead = max(ladders['K:' + ev][t].items(), key=lambda kv: kv[1].get('yb') or 0)
            if (lead[1].get('yb') or 0) >= 0.97:
                return lead[0], iso(t), lead[1]['yb'], lead[1]['strike']
    return None


by_day = collections.defaultdict(list)
for r in rows_out:
    by_day[r['event']].append(r)
need = set(); summary = []
print('L variant', LV, '| frames logged', len(rows_out), '| commits', len(commits), '| events with frames', len(by_day))
for ev in sorted(by_day):
    rows = by_day[ev]; c = rows[0]['city']; s0 = rows[0]['s0']; off = rows[0]['off']
    ev_rows = [r for r in rows if r['hrs'] >= 12 and r['L'] is not None]   # frames before the first archived commit drop out
    if not ev_rows:
        continue
    rl, tmin = realised(c, s0); md = market_decided(ev, s0)
    fl = [r for r in ev_rows if r['flag']]; flF = [r for r in ev_rows if r['flagF']]
    ref = fl[0] if fl else ev_rows[0]
    lo = ref['R_lo']; res = result_of(ref['R']) if ref['R'] else None
    b_set = (res == 0.0) if res is not None else None   # R holds L >= final min, so R = NO means a break below R's floor
    b_obs = (rl[1] < lo) if rl is not None and lo is not None else None
    b_md = None
    if md is not None and lo is not None:
        w = yes_degrees(md[3]); b_md = w[1] is not None and w[1] < lo
    for r in ev_rows:
        if r['R'] and result_of(r['R']) is None:
            need.add(r['R'])
    rem = [v for rt, v in RT[c] if ts(ref['frame']) <= rt < s0 + 86400] if rl is not None else []
    rem_all = [math.floor(v + 0.5) for rt, (v, qc) in ALL[c].items()
               if ts(ref['frame']) < rt < s0 + 86400 and qc not in QC_BAD] if rl is not None else []
    summary.append(dict(ev=ev, city=c, n_ev=len(ev_rows), cov=all(r['cov'] for r in ev_rows), n_flag=len(fl),
                        done=LAST >= s0 + 86400, src='result' if b_set is not None else 'market' if b_md is not None else
                        'obs' if b_obs is not None else None,
                        n_flagF=len(flF), ref=ref, realised=rl, t_min=lst(tmin, off) if tmin else None,
                        rem_min=min(rem) if rem else None,
                        new_low=(min(rem_all) < min(ref['L'], ref['L_all'])) if rem_all and ref['L'] is not None else None, b_set=b_set, b_obs=b_obs, b_md=b_md, md=md,
                        brk=b_set if b_set is not None else b_md if b_md is not None else b_obs,
                        inband=any(r['yb'] and r['ya'] and 0.50 <= (r['yb'] + r['ya']) / 2 <= 0.95 for r in ev_rows),
                        path=[(r['lst'], r['L'], r['R'].rsplit('-', 1)[1] if r['R'] else None, r['no_ask'], r['no_ask_sz'],
                               r['F_rem'], r['flag']) for r in ev_rows]))

print('\nPER CITY-DAY (frames >= 12:00 LST of the event day). ref = first flagged frame, else first evening frame.')
print('event n_ev cov | flag flagF | ref: LST L L_all R(floor) F_rem@hr upd_age_h dObs | R YES bid/ask | NO ask(size) '
      'NO bid(size) | obs min (routine, all) @LST | rem-hours routine min | break<R floor: settled/obs/market | '
      'market-decided leader')
for s in summary:
    r = s['ref']
    print(f"{s['ev']:19s} {s['n_ev']:2d} {'Y' if s['cov'] else 'n'} | {s['n_flag']:2d} {s['n_flagF']:2d} | {r['lst']} "
          f"L{r['L']} La{r['L_all']} {r['R'].rsplit('-', 1)[1] if r['R'] else None}({r['R_lo']}) F{r['F_rem']}@{r['F_hour']} "
          f"a{r['age_h']} d{r['dObs']} | {r['yb']}/{r['ya']} | {r['no_ask']}({r['no_ask_sz']}) {r['no_bid']}({r['no_bid_sz']}) | "
          f"{s['realised']}@{s['t_min']} | {s['rem_min']} new<L:{s['new_low']} | {s['b_set']}/{s['b_obs']}/{s['b_md']} | "
          f"{(s['md'][0].rsplit('-', 1)[1], s['md'][1], s['md'][2]) if s['md'] else None}")
print('\nNO-ask path on R per evening frame  LST:L/R/NOask x size/F_rem (* = flag):')
for s in summary:
    print(' ', s['ev'], ' '.join(f"{p[0]}:{p[1]}/{p[2]}/{p[3]}x{p[4]:.0f}/F{p[5]}{'*' if p[6] else ''}" if p[4] is not None
                                  else f"{p[0]}:{p[1]}/{p[2]}/-/F{p[5]}{'*' if p[6] else ''}" for p in s['path']))


def group(lab, ss):
    xs = [s for s in ss if s['brk'] is not None]
    na = [s['ref']['no_ask'] for s in ss if s['ref']['no_ask'] is not None]
    print(f"{lab}: city-days {len(ss)} {[s['ev'][6:] for s in ss]}; outcome known {len(xs)}, broke below R floor "
          f"{sum(s['brk'] for s in xs)}; NO ask at ref available {len(na)}, mean {sum(na) / len(na) if na else float('nan'):.3f}")


ok = [s for s in summary if s['cov'] and s['done']]
print('\nSUMMARY over COMPLETE city-days whose obs cover 00:00 LST -> each evening frame (break: settled.json, else '
      '--results (Kalshi), else market-decided, else obs)')
print('break source over these city-days:', dict(collections.Counter(s['src'] for s in ok)))
group('flagged (brief: >=12 LST, F_rem <= L-2)', [s for s in ok if s['n_flag']])
group('flagged (full WEATHER-008: also F_rem <= floor(R)-1, upd age <= 6 h)', [s for s in ok if s['n_flagF']])
group('unflagged', [s for s in ok if not s['n_flag']])
group('unflagged with R in band (YES mid 0.50-0.95 at some evening frame)', [s for s in ok if not s['n_flag'] and s['inband']])
group('flagged, R live at first flag (R has a YES bid, so NO is buyable)', [s for s in ok if s['n_flag'] and s['ref']['no_ask'] is not None])
group('unflagged, R live at first evening frame', [s for s in ok if not s['n_flag'] and s['ref']['no_ask'] is not None])
print('excluded (obs do not cover the morning):', [s['ev'] for s in summary if not s['cov']])
print('excluded (LST day not over at the last snap frame ' + iso(LAST) + '):', [s['ev'] for s in summary if s['cov'] and not s['done']])
print('  of which flagged (brief / full):', [(s['ev'][6:], s['n_flag'], s['n_flagF'], s['ref']['lst'], s['ref']['no_ask'], s['ref']['no_ask_sz'])
                                         for s in summary if s['cov'] and not s['done'] and s['n_flag']])
dis = [s['ev'] for s in summary if s['b_obs'] is not None and s['b_md'] is not None and s['b_obs'] != s['b_md']]
print('obs-derived break disagrees with market-decided:', dis)
print('\nNWS on these days (ref frame): F_rem - realised routine-METAR min over the remaining hours; + = forecast warm')
for s in ok:
    r = s['ref']
    if r['F_rem'] is not None and s['rem_min'] is not None:
        print(f"  {s['ev']:19s} F_rem {r['F_rem']} rem-obs-min {s['rem_min']} diff {r['F_rem'] - s['rem_min']:+d}   "
              f"dObs (latest METAR - fc same hour) {r['dObs']}")
bs = [s['ref']['F_rem'] - s['rem_min'] for s in ok if s['ref']['F_rem'] is not None and s['rem_min'] is not None]
print(f"  n {len(bs)}: warm {sum(b > 0 for b in bs)}, cold {sum(b < 0 for b in bs)}, zero {sum(b == 0 for b in bs)}, "
      f"mean {sum(bs) / len(bs):+.2f} F" if bs else '  n 0')
evf = [r for s in ok for r in by_day[s['ev']] if r['hrs'] >= 12 and r['L'] is not None and r['age_h'] is not None]
print(f"  evening frames on covered city-days: {len(evf)}, NWS updateTime > 6 h old: {sum(r['age_h'] > 6 for r in evf)} "
      f"({sum(r['age_h'] > 6 for r in evf) / len(evf):.2f})" if evf else '')
nf = len([s for s in ok if s['n_flag']]); nl = len([s for s in ok if s['n_flag'] and s['ref']['no_ask'] is not None])
days = (datetime.date(2027, 1, 15) - datetime.date(2026, 12, 14)).days + 1
print(f"\nFLAG RATE: {nf} flagged / {len(ok)} covered city-days = {nf / len(ok):.3f}; with R live {nl} ({nl / len(ok):.3f}). "
      f"At these rates, 7 cities x {days} days (2026-12-14..2027-01-15) = {7 * days} city-days -> expected flagged "
      f"{7 * days * nf / len(ok):.1f}, with R live {7 * days * nl / len(ok):.1f} (needs >= 6).")
mid = [s for s in ok if s['ref']['no_ask'] is not None and 0.05 <= s['ref']['no_ask'] <= 0.95]
print('\nPRICE-BAND CHECK (covered city-days, NO ask on R at the ref frame in 0.05-0.95): ' + ', '.join(
      f"{s['ev'][6:]} {s['ref']['no_ask']:.2f}x{s['ref']['no_ask_sz']:.0f} flag={bool(s['n_flag'])} break={s['brk']}" for s in mid))
if mid:
    pnl = [(1.0 if s['brk'] else 0.0) - s['ref']['no_ask'] - fee(s['ref']['no_ask']) for s in mid if s['brk'] is not None]
    print(f"  n {len(mid)}, breaks {sum(bool(s['brk']) for s in mid)}, mean NO ask {sum(s['ref']['no_ask'] for s in mid) / len(mid):.3f}, "
          f"1-lot NO at ref net of taker fee: mean {sum(pnl) / len(pnl):+.3f}/contract (hindsight, outcome mostly market-decided)")
print('\nKILL TESTS (complete covered city-days; break = R at the ref frame settles below its floor):')
for lab, key in (('brief flag', 'n_flag'), ('full flag', 'n_flagF')):
    fs = [s for s in ok if s[key]]; kn = [s for s in fs if s['brk'] is not None]
    na = [s['ref']['no_ask'] for s in fs if s['ref']['no_ask'] is not None]
    sz = sorted((s['ref']['no_ask_sz'] or 0) if s['ref']['no_ask'] is not None else 0 for s in fs)
    br = sum(bool(s['brk']) for s in kn) / len(kn) if kn else float('nan'); mna = sum(na) / len(na) if na else float('nan')
    print(f"  {lab}: city-days {len(fs)}, outcome known {len(kn)}, broke {sum(bool(s['brk']) for s in kn)} ({br:.3f}); "
          f"NO ask at first flag on {len(na)}, mean {mna:.3f} -> test 1 (break share >= mean NO ask + 0.15): "
          f"{'n/a' if not na or not kn else 'PASS' if br >= mna + 0.15 else 'FAIL'}; size at first flag {sz}, "
          f"median {sz[len(sz) // 2] if len(sz) % 2 else (sz[len(sz) // 2 - 1] + sz[len(sz) // 2]) / 2 if sz else float('nan')}")
ib = [s for s in ok if not s['n_flag'] and s['inband'] and s['brk'] is not None]
print(f"  in-band unflagged comparator: {len(ib)} with outcome, broke {sum(bool(s['brk']) for s in ib)} "
      f"({sum(bool(s['brk']) for s in ib) / len(ib) if ib else float('nan'):.3f}): "
      + ', '.join(f"{s['ev'][6:]} {s['ref']['R'].rsplit('-', 1)[1]} NOask@ref {s['ref']['no_ask']} brk={s['brk']}" for s in ib))
print('\nESSENTIAL RESULTS for the PM (R at the ref frame of each covered city-day; R = no means it broke):')
for s in [s for s in summary if s['cov']]:
    print(f"  {s['ref']['R']:26s} result {KRES.get(s['ref']['R'], settled.get(s['ref']['R']))} "
          f"market-decided leader {s['md'][0] if s['md'] else None}{'' if s['done'] else '  (day not over)'}")
print('\nNEEDS_RESULT (R tickers seen at >= 12 LST frames, no data/meta/settled.json row and not in --results):')
for t in sorted(need):
    print(' ', t)
if OUT_CSV:
    keys = [k for k in rows_out[0] if k not in ('s0', 'off')]
    with open(OUT_CSV, 'w', newline='') as fh:
        w = csv.DictWriter(fh, keys, extrasaction='ignore'); w.writeheader(); w.writerows(rows_out)
    print('wrote', OUT_CSV)
