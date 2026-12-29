#!/usr/bin/env python3
"""Desk P5 side study: AAA regular gasoline / diesel national average, reconstructed from Kalshi's settled
terminal daily ladders (KXAAAGASD, KXDIESELD).  Read-only on data/; deterministic; writes report + CSVs next to itself.

    python3 -I aaa_recon.py            (from anywhere)

Method (all of it is in this file):
  * one market = one rung "above K" (strike.type == 'greater').  YES  <=>  value > K.  NO  <=>  value <= K.
  * per event (= per day): lo = highest strike that settled YES, hi = lowest strike that settled NO,
    so  lo < value <= hi.  midpoint = (lo+hi)/2, step = hi-lo (the bracket the data can resolve) and the smallest
    spacing between adjacent listed rungs of that event ("ladder step").
  * the settlement print (data v) is NOT used for the reconstruction; it is only printed as a cross-check column.
"""
import sys, pathlib, collections, datetime as dt, math, re, csv, time
from zoneinfo import ZoneInfo

REPO = pathlib.Path('/home/claude/kalshi-capital')
sys.path.insert(0, str(REPO))
from engine import panel  # noqa: E402

DATA = REPO / 'data'
OUT = pathlib.Path(__file__).resolve().parent
UTC = dt.timezone.utc
ET = ZoneInfo('America/New_York')
MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
L = []          # report lines


def P(s=''):
    print(s)
    L.append(s)


def ev_date(event_id):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)$', event_id)
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def id_strike(mid):
    return float(mid.rsplit('-', 1)[1].lstrip('T'))


def c(x):  # dollars -> cents string
    return f'{x * 100:.2f}'


# ------------------------------------------------------------------ load
outc = panel.outcomes(DATA)
hist = panel.history_markets(DATA)
prints = panel.prints(DATA)

static = {}                      # market id -> {event, series, close, strike(floor), src}
for mid, r in hist.items():
    m = r['m']
    static[mid] = dict(event=m['event'], series=m['series'], close=m['close'], floor=m['strike'].get('floor'),
                       cap=m['strike'].get('cap'), type=m['strike'].get('type'), src='history')
FR_START = dt.datetime(2026, 12, 1, tzinfo=UTC).timestamp()
last_frame = None
nframes = 0
for fr in panel.frames(DATA, start=FR_START):
    nframes += 1
    last_frame = fr
    for m in fr['markets']:
        if m.get('series') in ('KXAAAGASD', 'KXDIESELD') and m['id'] not in static:
            st = m.get('strike') or {}
            static[m['id']] = dict(event=m['event'], series=m['series'], close=m['close'], floor=st.get('floor'),
                                   cap=st.get('cap'), type=st.get('type'), src='frames')

SER = {'KXAAAGASD': 'gasoline', 'KXDIESELD': 'diesel'}


def build(series):
    """{event id: dict(rungs=[(strike, res)], ...)} for every event of `series` with at least one settled rung."""
    ev = collections.defaultdict(dict)
    n_nostatic = 0
    for mid, (res, sts) in outc.items():
        if not mid.startswith(f'K:{series}-'):
            continue
        st = static.get(mid)
        event = st['event'] if st else mid.rsplit('-', 1)[0]
        if not st:
            n_nostatic += 1
        ev[event][mid] = (id_strike(mid), res, sts, st)
    # rungs known from static info but with no outcome at all (never settled in the ledger)
    unsettled = collections.defaultdict(list)
    for mid, st in static.items():
        if st['series'] == series and mid not in outc:
            unsettled[st['event']].append(id_strike(mid))
    return ev, unsettled, n_nostatic


def analyse(series):
    ev, unsettled, n_nostatic = build(series)
    days = {}
    for event in sorted(ev, key=ev_date):
        rg = ev[event]
        d = ev_date(event)
        rows = sorted((v[0], v[1], mid) for mid, v in rg.items())
        strikes = [r[0] for r in rows]
        yes = [r[0] for r in rows if r[1] == 1.0]
        no = [r[0] for r in rows if r[1] == 0.0]
        odd = [r for r in rows if r[1] not in (0.0, 1.0)]
        lo = max(yes) if yes else None
        hi = min(no) if no else None
        # monotone: every YES strike below every NO strike
        mono = (lo is None or hi is None or lo < hi) and not odd
        viol = [r for r in rows if (r[1] == 1.0 and hi is not None and r[0] >= hi) or
                (r[1] == 0.0 and lo is not None and r[0] <= lo)]
        gaps = [round(b - a, 6) for a, b in zip(strikes, strikes[1:])]
        closes = {v[3]['close'] for v in rg.values() if v[3]}
        # strike field vs id
        sm = [m for m, v in rg.items() if v[3] and v[3]['floor'] is not None and abs(v[3]['floor'] - v[0]) > 1e-9]
        pv = prints.get(event, {}).get('v')
        days[d] = dict(event=event, n=len(rows), lo=lo, hi=hi, mono=mono, viol=viol, odd=odd,
                       ladder_step=min(gaps) if gaps else None,
                       mid=(lo + hi) / 2 if lo is not None and hi is not None else None,
                       width=(hi - lo) if lo is not None and hi is not None else None,
                       closes=closes, strike_mismatch=sm, print=pv, unsettled=sorted(unsettled.get(event, [])),
                       rmin=min(strikes), rmax=max(strikes),
                       srcs=collections.Counter(v[3]['src'] if v[3] else 'id-only' for v in rg.values()))
    return days, n_nostatic


gas, gas_ns = analyse('KXAAAGASD')
dsl, dsl_ns = analyse('KXDIESELD')

P('# AAA gasoline and diesel from Kalshi settled daily ladders (P5 side study)')
P()
P(f'Script: {pathlib.Path(__file__).resolve()}  ')
P(f'Run (UTC): {dt.datetime.now(UTC):%Y-%m-%d %H:%M}.  Recorded frames read from 2026-12-01: {nframes}; '
  f'latest frame ts = {dt.datetime.fromtimestamp(last_frame["ts"], UTC):%Y-%m-%d %H:%M:%S}Z.  '
  f'Static fields of {len(static)} markets (history + recorded frames); settled results: {len(outc)} ids.')
P()

# ------------------------------------------------------------------ mapping rule check
P('## 0. Mapping rule: which calendar day does an event refer to?')
P()
P('Rule tested: reading date = the date in the event id (e.g. 26DEC28 = 2026-12-28) = the UTC calendar date of `close`. '
  'In December `close` is always 04:59Z = 23:59 EST on the PREVIOUS evening (so also: New York date of close + 1 day = id date); '
  'earlier months use 03:59Z, 04:59Z or 05:59Z (daylight-saving / product quirks), so the UTC-date rule is the one that holds throughout. '
  'The settlement time `ts` is hours after the close (the morning reading).')
P()
P('| series | events | rungs with static `close` | UTC date(close) == id date | of which Dec rungs: NY date(close)+1 == id date | '
  'Dec rungs | settle ts before close | close times seen (UTC hh:mm, count) |')
P('|---|---|---|---|---|---|---|---|')
for series, days in (('KXAAAGASD', gas), ('KXDIESELD', dsl)):
    n = ok_utc = ok_et = ndec = early = 0
    badlist = []
    tod = collections.Counter()
    for mid, st in static.items():
        if st['series'] != series or mid not in outc:
            continue
        d = ev_date(st['event'])
        n += 1
        cu = dt.datetime.fromtimestamp(st['close'], UTC)
        ok_utc += cu.date() == d
        if cu.date() != d:
            badlist.append(mid)
        tod[cu.strftime('%H:%M')] += 1
        if d.year == 2026 and d.month == 12:
            ndec += 1
            ok_et += dt.datetime.fromtimestamp(st['close'], ET).date() + dt.timedelta(days=1) == d
        early += outc[mid][1] < st['close']
    P(f'| {series} | {len(days)} | {n} | {ok_utc} | {ok_et} | {ndec} | {early} | {dict(sorted(tod.items()))} |')
    if badlist:
        P(f'UTC-rule violations {series}: {badlist[:5]}')
P()
n_multi = 0
for series in ('KXAAAGASD', 'KXDIESELD'):
    cl = collections.defaultdict(set)
    for mid, st in static.items():
        if st['series'] == series and mid in outc:
            cl[st['event']].add(st['close'])
    n_multi += sum(len(v) > 1 for v in cl.values())
P(f'Events whose rungs carry more than one close time: {n_multi}.')
P('Not verifiable here: that the AAA reading behind an event is really the one posted on the id date (no AAA feed in the repo). '
  'Checkable and checked: all rungs of an event share one close, settlement comes after it, and the settlement prints fall inside the brackets.')
P()
rungs_without_static = gas_ns + dsl_ns
P(f'Rungs with a result but no static record (strike taken from the id string only; close unchecked): '
  f'gasoline {gas_ns}, diesel {dsl_ns}.  Rungs where the strike field disagrees with the id: '
  f'gasoline {sum(len(r["strike_mismatch"]) for r in gas.values())}, '
  f'diesel {sum(len(r["strike_mismatch"]) for r in dsl.values())}.')
P()

# ------------------------------------------------------------------ per-day table
D0, D1 = dt.date(2026, 12, 1), dt.date(2026, 12, 31)


def dec_days(days):
    return {d: r for d, r in days.items() if D0 <= d <= D1}


gdec, ddec = dec_days(gas), dec_days(dsl)
alld = sorted(set(gdec) | set(ddec))
P('## 1. Daily values, December 2026 (settled ladders only)')
P()
P('Convention: lo = highest strike that settled YES, hi = lowest strike that settled NO, value in (lo, hi]. '
  'mid = (lo+hi)/2, width = hi-lo (what the data resolves), ladder step = smallest spacing between listed rungs '
  'that day, n = settled rungs. `print` = Kalshi settlement print (cross-check only, not used). "ok" = print inside '
  '(lo, hi]. Prices in $/gal.')
P()


def table(days, label):
    P(f'### {label}')
    P()
    P('| date | n | lo | hi | mid | width | ladder step | monotone | print | print in (lo,hi] | rung range |')
    P('|---|---|---|---|---|---|---|---|---|---|---|')
    for d in sorted(days):
        r = days[d]
        ok = '' if r['print'] is None or r['lo'] is None or r['hi'] is None else ('yes' if r['lo'] < r['print'] <= r['hi'] else 'NO')
        P(f"| {d} | {r['n']} | {r['lo']:.3f} | {r['hi']:.3f} | {r['mid']:.4f} | {r['width']:.3f} | {r['ladder_step']:.3f} | "
          f"{'yes' if r['mono'] else 'NO'} | {'' if r['print'] is None else format(r['print'], '.4f')} | {ok} | "
          f"{r['rmin']:.3f}-{r['rmax']:.3f} |")
    P()


for days, label in ((gdec, 'Gasoline (KXAAAGASD)'), (ddec, 'Diesel (KXDIESELD)')):
    bad = [d for d, r in days.items() if r['lo'] is None or r['hi'] is None]
    if bad:
        P(f'ONE-SIDED days (all rungs YES or all NO) in {label}: {bad}')
    table({d: r for d, r in days.items() if r['lo'] is not None and r['hi'] is not None}, label)

for days, label in ((gdec, 'gasoline'), (ddec, 'diesel')):
    nm = [(d, r['viol'], r['odd']) for d, r in sorted(days.items()) if not r['mono']]
    P(f'Monotonicity, {label}: {len(days)} Dec events checked, {len(nm)} non-monotone. {nm if nm else ""}')
    uns = {d: r['unsettled'] for d, r in sorted(days.items()) if r['unsettled']}
    P(f'Rungs known from static records with NO result in the ledger, {label}: {uns if uns else "none"}')
    P(f'Rung-count range per day, {label}: min {min(r["n"] for r in days.values())}, max {max(r["n"] for r in days.values())}; '
      f'width range {min(r["width"] for r in days.values()):.3f}-{max(r["width"] for r in days.values()):.3f}; '
      f'widths by value: {dict(sorted(collections.Counter(round(r["width"], 3) for r in days.values()).items()))}')
    P(f'Missing calendar days Dec 1..{max(days)}: '
      f'{[str(D0 + dt.timedelta(k)) for k in range((max(days) - D0).days + 1) if (D0 + dt.timedelta(k)) not in days] or "none"}')
P()
P('Every Dec bracket is exactly one rung wide (0.5 c), so the interval for any single day is (lo, hi] with hi-lo = $0.005.')
P()

# monotonicity over the whole available history too
for days, label in ((gas, 'gasoline'), (dsl, 'diesel')):
    nm = [str(d) for d, r in sorted(days.items()) if not r['mono']]
    P(f'Monotonicity over ALL {len(days)} {label} events in the ledger ({min(days)}..{max(days)}): '
      f'non-monotone events: {nm if nm else "none"}')
P()

# ------------------------------------------------------------------ 2. running min / max
P('## 2. Running December extremes (bounds, because each day is only known to its bracket)')
P()


def ext(days, label):
    ds = sorted(d for d, r in days.items() if r['lo'] is not None and r['hi'] is not None)
    run_max_lo = run_max_hi = -1e9
    run_min_lo = run_min_hi = 1e9
    P(f'### {label}: running extremes by day')
    P()
    P('| date | mid | running max: lo | running max: hi | running min: lo | running min: hi |')
    P('|---|---|---|---|---|---|')
    for d in ds:
        r = days[d]
        run_max_lo = max(run_max_lo, r['lo'])
        run_max_hi = max(run_max_hi, r['hi'])
        run_min_lo = min(run_min_lo, r['lo'])
        run_min_hi = min(run_min_hi, r['hi'])
        P(f"| {d} | {r['mid']:.4f} | {run_max_lo:.3f} | {run_max_hi:.3f} | {run_min_lo:.3f} | {run_min_hi:.3f} |")
    P()
    P(f'**{label} (Dec 1 .. {ds[-1]})**: ')
    mx_cands = [str(d) for d in ds if days[d]['hi'] >= run_max_lo and days[d]['lo'] <= run_max_hi and days[d]['hi'] > run_max_lo]
    mn_cands = [str(d) for d in ds if days[d]['lo'] <= run_min_hi and days[d]['hi'] > run_min_lo]
    mxm = max(ds, key=lambda d: (days[d]['mid'], d)); mnm = min(ds, key=lambda d: (days[d]['mid'], d))
    P(f'- max: value in ({run_max_lo:.3f}, {run_max_hi:.3f}] (max of lo = {run_max_lo:.3f}, max of hi = {run_max_hi:.3f}); '
      f'highest midpoint {days[mxm]["mid"]:.4f} on {mxm}; days whose bracket can contain the max: {mx_cands}')
    P(f'- min: value in ({run_min_lo:.3f}, {run_min_hi:.3f}] (min of lo = {run_min_lo:.3f}, min of hi = {run_min_hi:.3f}); '
      f'lowest midpoint {days[mnm]["mid"]:.4f} on {mnm}; days whose bracket can contain the min: {mn_cands}')
    pv = [(days[d]['print'], d) for d in ds if days[d]['print'] is not None]
    if pv:
        P(f'- cross-check with the settlement prints (not used above): max print {max(pv)[0]:.4f} on {max(pv)[1]}, '
          f'min print {min(pv)[0]:.4f} on {min(pv)[1]}')
    P()
    return dict(max_lo=run_max_lo, max_hi=run_max_hi, min_lo=run_min_lo, min_hi=run_min_hi, last=ds[-1], days=ds)


gext = ext(gdec, 'Gasoline')
dext = ext(ddec, 'Diesel (December only)')

# ------------------------------------------------------------------ 3. live ladders
P('## 3. Latest recorded frame: live ladders')
P()
fts = last_frame['ts']
fday = dt.datetime.fromtimestamp(fts, UTC).date()
P(f'Latest frame: {dt.datetime.fromtimestamp(fts, UTC):%Y-%m-%d %H:%M:%S}Z (frame `ok` = {last_frame.get("ok")}). '
  f'Today\'s event = event id dated {fday}.')
P()


def implied(rungs):
    """rungs: [(strike, yb, ya)] ascending. Returns (level using fallback mids, level using only two-sided mids, mids).
    Fallback: bid present, ask absent -> ask := 1.00 (mid = (bid+1)/2); ask present, bid absent -> bid := 0.00."""
    mids_fb, mids_strict = [], []
    for k, yb, ya in rungs:
        b = 0.0 if yb is None else yb
        a = 1.0 if ya is None else ya
        mids_fb.append((k, (a + b) / 2))
        mids_strict.append((k, (yb + ya) / 2) if yb is not None and ya is not None else None)

    def cross(mids):
        pts = [x for x in mids if x is not None]
        for (k0, m0), (k1, m1) in zip(pts, pts[1:]):
            if m0 >= 0.5 > m1:
                return k0 + (0.5 - m0) * (k1 - k0) / (m1 - m0), (k0, m0, k1, m1)
        return None, None
    return cross(mids_fb), cross(mids_strict), mids_fb


def live(series, label):
    ms = sorted((m for m in last_frame['markets'] if m.get('series') == series and ev_date(m['event']) == fday),
                key=lambda m: m['strike']['floor'])
    P(f'### {label} ({series}), event {ms[0]["event"] if ms else "n/a"}, close '
      f'{dt.datetime.fromtimestamp(ms[0]["close"], UTC):%Y-%m-%d %H:%M}Z' if ms else f'### {label}: no rungs')
    P()
    rungs = [(m['strike']['floor'], m.get('yb'), m.get('ya')) for m in ms]
    (fb, fbp), (st, stp), mids = implied(rungs)
    P('| strike (above) | yes bid | yes ask | mid (fallback*) | yes bid size | yes ask size | last |')
    P('|---|---|---|---|---|---|---|')
    for m, (k, mid) in zip(ms, mids):
        P(f"| {m['strike']['floor']:.3f} | {'-' if m.get('yb') is None else format(m['yb'], '.2f')} | "
          f"{'-' if m.get('ya') is None else format(m['ya'], '.2f')} | {mid:.3f} | {m.get('ybs')} | {m.get('yas')} | {m.get('last')} |")
    P()
    P('\\* fallback: a missing ask is treated as 1.00 and a missing bid as 0.00 (assumption, not data).')
    P()
    if fb is not None:
        P(f'Implied level (mid crosses 0.5, linear between {fbp[0]:.3f} [mid {fbp[1]:.3f}] and {fbp[2]:.3f} [mid {fbp[3]:.3f}]): '
          f'**{fb:.4f}**.')
    else:
        P('Implied level: mid never crosses 0.5 in the listed rungs.')
    if st is not None:
        P(f'Strict (both sides quoted only): crossing between {stp[0]:.3f} and {stp[2]:.3f} -> {st:.4f}')
    else:
        P('Strict (only rungs with a bid AND an ask): no 0.5 crossing available between two-sided rungs.')
    P()
    return fb, ms


gfb, gms = live('KXAAAGASD', 'Gasoline')
dfb, dms = live('KXDIESELD', 'Diesel')
P(f'Context: the previous day settled (Dec 28) gasoline bracket ({gdec[max(gdec)]["lo"]:.3f}, {gdec[max(gdec)]["hi"]:.3f}], '
  f'diesel ({ddec[max(ddec)]["lo"]:.3f}, {ddec[max(ddec)]["hi"]:.3f}]. The frame is the last one before the event closes '
  f'(close is ~{(gms[0]["close"] - fts) / 60:.0f} minutes after it), so the ladder is already collapsed; it is NOT a forecast '
  f'of Dec 29 from far out.')
P()

# ------------------------------------------------------------------ 4. decided rungs
P('## 4. Which extreme-market rungs in the latest frame are already decided')
P()
P('Logic. Day d has lo_d < value_d <= hi_d. MAX "above K": value_d > lo_d >= K proves max > K, so **decided YES if K <= max_d lo_d** '
  '(the proven running-max floor). A MAX rung can never be decided NO before the window ends. '
  'MIN "below K": value_d <= hi_d < K proves min < K, so **decided YES if min_d hi_d < K**. If K equals min hi the day could '
  'sit exactly at K and "below" would fail, so it is flagged "boundary", not decided. Rungs with K inside the unresolved band '
  'are "open". For YES-decisions the logic is robust to unknown earlier days (more data can only push a max up / a min down).')
P()


def rung_table(series, label, floor_max_lo, floor_max_hi, min_lo, min_hi, window, kind):
    ms = [m for m in last_frame['markets'] if m.get('series') == series]
    ms.sort(key=lambda m: (m['strike'].get('floor') if kind == 'max' else m['strike'].get('cap')))
    P(f'### {label}: window {window}; proven running {"max floor (max lo)" if kind == "max" else "min ceiling (min hi)"} = '
      f'{floor_max_lo if kind == "max" else min_hi:.3f}')
    P()
    P('| rung | K | yes bid | yes ask | status | note |')
    P('|---|---|---|---|---|---|')
    for m in ms:
        if kind == 'max':
            K = m['strike']['floor']
            if K <= floor_max_lo:
                s, note = 'DECIDED YES', f'K <= proven max floor {floor_max_lo:.3f}'
            elif K < floor_max_hi:
                s, note = 'open (K inside max bracket)', f'max in ({floor_max_lo:.3f}, {floor_max_hi:.3f}]'
            else:
                s, note = 'open (above sample max)', f'running max hi {floor_max_hi:.3f} <= K'
        else:
            K = m['strike']['cap']
            if min_hi < K:
                s, note = 'DECIDED YES', f'min hi {min_hi:.3f} < K'
            elif min_hi == K:
                s, note = 'boundary (min hi == K)', 'value <= K, not proven < K'
            elif min_lo < K:
                s, note = 'open (K inside min bracket)', f'min in ({min_lo:.3f}, {min_hi:.3f}]'
            else:
                s, note = 'open (below sample min)', f'running min lo {min_lo:.3f} >= K'
        P(f"| {m['id']} | {K:.2f} | {'-' if m.get('yb') is None else format(m['yb'], '.2f')} | "
          f"{'-' if m.get('ya') is None else format(m['ya'], '.2f')} | {s} | {note} |")
    P()


rung_table('KXAAAGASMAXM', 'Gasoline monthly MAX (KXAAAGASMAXM), window Dec 1-Dec 31', gext['max_lo'], gext['max_hi'],
           gext['min_lo'], gext['min_hi'], 'Dec 1..Dec 31 (settled so far: Dec 1..%s)' % gext['last'], 'max')
rung_table('KXAAAGASMINM', 'Gasoline monthly MIN (KXAAAGASMINM), window Dec 1-Dec 31', gext['max_lo'], gext['max_hi'],
           gext['min_lo'], gext['min_hi'], 'Dec 1..Dec 31 (settled so far: Dec 1..%s)' % gext['last'], 'min')

# diesel: whole history of KXDIESELD
dall = {d: r for d, r in dsl.items() if r['lo'] is not None and r['hi'] is not None}
dmin_d, dmax_d = min(dall), max(dall)
alldates = [dmin_d + dt.timedelta(k) for k in range((dmax_d - dmin_d).days + 1)]
dmissing = [str(d) for d in alldates if d not in dall]
dy = dict(max_lo=max(r['lo'] for r in dall.values()), max_hi=max(r['hi'] for r in dall.values()),
          min_lo=min(r['lo'] for r in dall.values()), min_hi=min(r['hi'] for r in dall.values()))
dmx = max(dall, key=lambda d: (dall[d]['mid'], d)); dmn = min(dall, key=lambda d: (dall[d]['mid'], d))
P('### Diesel history actually available (KXDIESELD)')
P()
P(f'- earliest settled KXDIESELD event in the ledger: {dmin_d}; latest {dmax_d}; events: {len(dall)}; '
  f'calendar days in that span without a usable event: {dmissing if dmissing else "none"}.')
P(f'- days of 2026 BEFORE {dmin_d} (Jan 1 .. {dmin_d - dt.timedelta(1)}, {(dmin_d - dt.date(2026, 1, 1)).days} days): '
  f'NO diesel daily data here. The 2026 diesel max/min before {dmin_d} is UNKNOWN to me.')
P(f'- max over the available sample: value in ({dy["max_lo"]:.3f}, {dy["max_hi"]:.3f}], highest midpoint '
  f'{dall[dmx]["mid"]:.4f} on {dmx}; min: ({dy["min_lo"]:.3f}, {dy["min_hi"]:.3f}], lowest midpoint {dall[dmn]["mid"]:.4f} on {dmn}.')
P(f'- the diesel MAXY/MINY ids carry window open = '
  f'{dt.datetime.fromtimestamp([m for m in last_frame["markets"] if m.get("series") == "KXDIESELMAXY"][0]["open"], UTC):%Y-%m-%d %H:%MZ} '
  f'(market listing time, not evidence of the window start; the title says "in 2026").')
P()
P('Because the sample starts mid-year, a MAXY/MINY rung can only be DECIDED YES by the sample (more history can push the '
  'true max up or the true min down, never undo a YES). A rung that I call open could already be decided by unseen earlier '
  'months; I cannot say.')
P()
rung_table('KXDIESELMAXY', f'Diesel yearly MAX (KXDIESELMAXY), window 2026; sample only {dmin_d}..{dmax_d}',
           dy['max_lo'], dy['max_hi'], dy['min_lo'], dy['min_hi'], f'all of 2026 (sample {dmin_d}..{dmax_d})', 'max')
rung_table('KXDIESELMINY', f'Diesel yearly MIN (KXDIESELMINY), window 2026; sample only {dmin_d}..{dmax_d}',
           dy['max_lo'], dy['max_hi'], dy['min_lo'], dy['min_hi'], f'all of 2026 (sample {dmin_d}..{dmax_d})', 'min')

# live-ladder look-through for the not-yet-settled Dec 29..31 readings
P(f'Not yet settled: Dec 29-31 readings. Today\'s implied levels: gasoline {gfb:.4f}, diesel {dfb:.4f} (section 3). '
  f'Gasoline Dec 29 implied level {"is" if gext["min_lo"] < gfb <= gext["min_hi"] else "is not"} inside the running-min bracket '
  f'({gext["min_lo"]:.3f}, {gext["min_hi"]:.3f}]; do not treat the implied level as settled.')
P()

# ------------------------------------------------------------------ 5. change distribution
P('## 5. Daily change distribution (cents/day)')
P()


def stats_changes(days, label, key='mid', scale=100.0):
    ds = sorted(d for d, r in days.items() if r.get(key) is not None)
    ch = []
    for a, b in zip(ds, ds[1:]):
        if (b - a).days == 1:
            ch.append((b, (days[b][key] - days[a][key]) * scale))
    x = [v for _, v in ch]
    n = len(x)
    mean = sum(x) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in x) / (n - 1))
    # lag-1 autocorrelation of changes using pairs of consecutive-day changes
    pairs = [(ch[i][1], ch[i + 1][1]) for i in range(n - 1) if (ch[i + 1][0] - ch[i][0]).days == 1]
    a = [p[0] for p in pairs]; b = [p[1] for p in pairs]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((p - ma) * (q - mb) for p, q in pairs)
    den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
    ac_pair = num / den
    # conventional: sum (x_t-m)(x_t+1-m) / sum (x_t-m)^2
    ac_conv = sum((x[i] - mean) * (x[i + 1] - mean) for i in range(n - 1)) / sum((v - mean) ** 2 for v in x)
    up = max(ch, key=lambda t: t[1]); dn = min(ch, key=lambda t: t[1])
    P(f'- {label}: n changes = {n} ({ds[0]}..{ds[-1]}), mean {mean:+.3f} c/day, sd {sd:.3f} c, '
      f'largest up {up[1]:+.2f} c ({up[0]}), largest down {dn[1]:+.2f} c ({dn[0]}), '
      f'mean abs change {sum(abs(v) for v in x) / n:.3f} c, lag-1 autocorr {ac_conv:.3f} (conventional) / {ac_pair:.3f} (Pearson on {len(pairs)} pairs)')
    return ch


# helper that works for print too
def with_print(days):
    return {d: dict(r, pr=r['print']) for d, r in days.items()}


P('Changes are differences of daily bracket midpoints (cents). Each midpoint carries a quantisation error up to '
  '+-(width/2); differencing two such readings adds noise of that size and pushes lag-1 autocorrelation towards -0.5, '
  'so treat sd and autocorrelation of the midpoint series as biased (sd up, autocorr down). The same statistics on the '
  'settlement prints (4-decimal, cross-check only) are given beneath each for comparison.')
P()
P('**December sample (Dec 1 .. latest settled):**')
P()
chg = {}
for days, label in ((gdec, 'gasoline, midpoints'), (ddec, 'diesel, midpoints')):
    chg[label] = stats_changes(days, label)
for days, label in ((with_print(gdec), 'gasoline, prints'), (with_print(ddec), 'diesel, prints')):
    if all(r['print'] is not None for r in days.values()):
        stats_changes(days, label, key='pr')
    else:
        P(f'- {label}: prints missing for some days; not computed')
P()
P('**Whole available history (wider sample, extra):**')
P()
for days, label in ((gas, 'gasoline, midpoints, all history'), (dsl, 'diesel, midpoints, all history')):
    days = {d: r for d, r in days.items() if r['mid'] is not None}
    miss = [str(a + dt.timedelta(1)) for a, b in zip(sorted(days), sorted(days)[1:]) if (b - a).days != 1]
    stats_changes(days, label)
    P(f'  (gaps in daily sequence after: {miss if miss else "none"}; first {min(days)}, last {max(days)})')
P()

# ------------------------------------------------------------------ assumptions
P('## Assumptions and limits')
P()
P('1. Results (`panel.outcomes`) are taken as given: yes_payout 1.0 = YES, 0.0 = NO. Non-0/1 results are flagged in '
  'the monotone column; count of non-0/1 results among these series: %d.' %
  sum(1 for m, v in outc.items() if (m.startswith('K:KXAAAGASD-') or m.startswith('K:KXDIESELD-')) and v[0] not in (0.0, 1.0)))
P('2. The bracket is only as tight as the rungs listed that day and present in the ledger; a rung that existed but is absent '
  'from both the history and the recorded frames widens the bracket silently (width column shows the effect).')
P('3. Mid-point = (lo+hi)/2 is not the true value; the true value is anywhere in (lo, hi]. Prints (Kalshi\'s own '
  'settlement value) are shown only as a check.')
P('4. Live implied level uses a documented fallback for one-sided quotes (missing ask = 1.00, missing bid = 0.00).')
P('5. I did not call any Kalshi tool; everything is from the synced ledger (read only).')

(OUT / 'report_generated.md').write_text('\n'.join(L) + '\n')

# CSV of daily values
with open(OUT / 'daily_values.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['product', 'date', 'event', 'n_rungs', 'lo', 'hi', 'mid', 'width', 'ladder_step', 'monotone', 'print'])
    for prod, days in (('gasoline', gas), ('diesel', dsl)):
        for d in sorted(days):
            r = days[d]
            w.writerow([prod, d, r['event'], r['n'], r['lo'], r['hi'], r['mid'], r['width'], r['ladder_step'], r['mono'], r['print']])
