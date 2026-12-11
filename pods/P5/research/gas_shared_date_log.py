# MACRO-008 shadow log: AAA gas same-number duplicates on a SHARED settlement date (no orders), plus the P5-03
# "daily anchor" cross-check (MACRO-008 Risks item 3). Read-only on data/. Stdlib only (+ engine.fees, read).
#
# Usage, from the repo root:
#   python3 pods/P5/research/gas_shared_date_log.py --date 26DEC14 [--days 2026-12-13,2026-12-14] [--out FILE]
#   python3 pods/P5/research/gas_shared_date_log.py --pair-dates 26DEC10:26DEC14 [--days ...]   # MECHANICS TEST ONLY
#     --date X[,Y..]       shared date token(s); KXAAAGASD-X is paired with KXAAAGASW-X and KXAAAGASM-X (whichever exist).
#                          Several tokens aggregate the kill tests (MACRO-008 judges them over 4 shared dates).
#     --pair-dates D:W[,..] deliberately pairs DIFFERENT dates (daily token D vs weekly token W). NOT an identity.
#     --days               snapshot day dirs under data/snaps (default: every retained day).
#     --rows-all           also print pair rows outside the episode window (default: all rows are printed anyway;
#                          this flag only widens the P5-03 section to every paired snapshot, not just the final 18 h).
#
# DATA. data/snaps/<day>/HHMM.json.gz, written on slow ticks (~30 min) by engine/runner.py: top of book only
# (yb/ybs/ya/yas, nb/na, last, LIFETIME vol, vol24, close, strike{floor}). Missing None fields are omitted (compacted);
# nas/nbs are filled as in cpi_ladder_shape_replay.py (NO ask size = YES bid size). A market is recorded only if
# vol24 > 0 (runner.py: "history: traded or ours"); non-mandate series (KXAAAGASD is not in config universe.series_by_pod)
# must ALSO pass engine/adapters/kalshi.py _finish: vol24 >= universe.min_vol24 (25) and, if two-sided, spread <=
# universe.max_spread (25c). KXAAAGASW / KXAAAGASM are P5 mandate series (priority: kept if any quote). So absent strikes
# are NOT invented: a strike missing from a snapshot is simply not logged there.
#
# SELECTION. m['series'] == one of KXAAAGASD / KXAAAGASW / KXAAAGASM EXACTLY (never a prefix: KXAAAGASMIN/MAX/MINM/MAXM
# and KXAAAGASCD* are different numbers) and m['event'] == 'K:<series>-<token>'. Pairing by float(strike floor) rounded
# to 1e-4 (tickers differ: -3.4800 / -3.40 / -3.400). Rules check: data/meta/rules.json, the "on <Mon D, YYYY>" phrase.
#
# KILL TESTS (MACRO-008 "Kill condition", as written; resolutions of ambiguities are marked RES):
#   T1 episodes >= 4. Qualifying snapshot: |twin mid - daily mid| >= 2.0c (D/W) or >= 2.44c (D/M), daily spread <= 2c,
#      twin touch >= 2c off the daily mid, inside [daily listing, 01:59Z on the date] (= close - 3 h).
#      RES touch: the twin's NEAR touch (ask if the twin is below the daily, bid if above) must be >= 2c beyond the
#        daily mid in the gap's direction, i.e. the whole twin book sits off fair. The looser reading (mid gap only)
#        is reported as a sensitivity count.
#      RES episode: a maximal run of >= 2 CONSECUTIVE snapshots (adjacent files in time, gap <= 45 min) on the same
#        strike pair with the same gap sign; one run = one episode. Daily listing = the earliest market 'open' time
#        of the daily event seen in the snapshots.
#   T2 flow: among episode snapshots, the twin's dvol to the NEXT snapshot (~30 min) is zero in more than half -> FAIL.
#      RES cases = episode snapshots (each one is a moment a maker would be resting); per-episode count also shown.
#      A snapshot whose next snapshot lacks the twin is "unknown" and excluded from the denominator (reported).
#   T3 anchor: median 30-min |d daily mid| over near-money daily strikes (mid 10-90c, two-sided at both ends,
#      consecutive snapshots) in [listing, 01:59Z] >= median episode |gap| -> FAIL. No episodes -> FAIL (undefined).
#   Hard kill (settles differently) is not checkable from snapshots: check results with public get_market after 15:00Z.
#
# P5-03 SECTION (strategies/p5_macro/p5_gas_weekly_final.py, read, not edited). Window = final 18 h (window_h) and
# >= 10 min (min_left_min) before the close. level() copied verbatim in logic from lines 127-139 (anchor_spread 0.06,
# min_anchors 3, exactly one 50% crossing, decreasing). Ladder = series KXAAAGASW, close set, strike type
# greater/greater_or_equal, floor set (line 64), sorted by floor (line 76/92). Band: hist unknown here -> min band 3c
# (line 147 floor) and cold band 6c (line 145). Side/fair lines 106-111, ask/limits lines 112-117 (min_px 0.03,
# max_px 0.97, min_edge 0.02 with ctx.cost_per = px + fee on a 100-lot, engine/sdk.py:202).
# Daily-implied P(price > K): linear interpolation of the daily's two-sided YES mids (spread <= 6c) between adjacent
# strikes; K outside the anchors' range -> 'beyond-range' with the nearest anchor's mid.
# Edges are reported per contract at C=60 (engine/fees.py taker fee ceil(0.07*C*P*(1-P)) on the order, / 60).
# TWIN TAKER: weekly YES ask <= daily mid - (fee60 + 2c), or weekly NO ask <= (1 - daily mid) - (fee60 + 2c), on the
# identical strike with daily spread <= 2c; markout = next snapshot's twin mid vs the price paid (side-adjusted).
import argparse, glob, gzip, json, math, os, re, sys
from datetime import datetime, timezone

sys.path.insert(0, '.')
from engine.fees import fee as kfee  # noqa: E402

UTC = timezone.utc
SERIES = ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM')
GAP_MIN = {'KXAAAGASW': 0.02, 'KXAAAGASM': 0.0244}
DAILY_SPREAD_MAX = 0.02
TOUCH_OFF = 0.02
PULL_BEFORE_CLOSE = 3 * 3600          # 01:59Z = 04:59Z close - 3 h
MAX_STEP = 45 * 60                    # consecutive snapshots
NEAR = (0.10, 0.90)
DAILY_ANCHOR_SPREAD = 0.06
C = 60
P503 = dict(window_h=18, min_left_min=10, min_band=0.03, cold_band=0.06, eps=0.01, min_edge=0.02, min_px=0.03,
            max_px=0.97, anchor_spread=0.06, min_anchors=3)
EPS = 1e-9

iso = lambda t: datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
two = lambda m: m is not None and m.get('yb') is not None and m.get('ya') is not None
mid = lambda m: (m['yb'] + m['ya']) / 2.0
spr = lambda m: m['ya'] - m['yb']
c = lambda x: '-' if x is None else f'{100 * x:.1f}'          # dollars -> cents text
kf = lambda x: round(float(x), 4)


def fee60(m, px):
    return kfee({}, m, px, C) / C


def load(days):
    frames = []
    for day in days:
        for p in sorted(glob.glob(f'data/snaps/{day}/*.json.gz')):
            d = json.load(gzip.open(p))
            ms = {}
            for m in d.get('markets') or []:
                if m.get('series') not in SERIES:
                    continue
                if m.get('nas') is None:
                    m['nas'] = (m.get('ybs') or 0.0) if m.get('na') is not None else 0.0
                if m.get('nbs') is None:
                    m['nbs'] = (m.get('yas') or 0.0) if m.get('nb') is not None else 0.0
                ms[m['id']] = m
            frames.append((d['ts'], p, ms))
    frames.sort(key=lambda f: f[0])
    return frames


def ladder(ms, series, token):
    ev = f'K:{series}-{token}'
    out = {}
    for m in ms.values():
        s = m.get('strike') or {}
        if m['series'] == series and m['event'] == ev and s.get('floor') is not None:
            out[kf(s['floor'])] = m
    return out


RULE_DATE = re.compile(r'\bon ([A-Z][a-z]{2} \d{1,2}, \d{4})')


def rules_date(rules, mid_):
    t = rules.get(mid_)
    if not t:
        return None
    r = RULE_DATE.search(t)
    return r.group(1) if r else '?'


# ---------- P5-03 level(): strategies/p5_macro/p5_gas_weekly_final.py lines 127-139, same logic on snapshot dicts
def p503_level(lad):
    pts = [(m['strike']['floor'], 0.5 * (m['yb'] + m['ya'])) for m in lad
           if m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= P503['anchor_spread']]
    if len(pts) < P503['min_anchors']:
        return None
    cross = [(k0, p0, k1, p1) for (k0, p0), (k1, p1) in zip(pts, pts[1:]) if (p0 >= 0.5) != (p1 >= 0.5)]
    if len(cross) != 1:
        return None
    k0, p0, k1, p1 = cross[0]
    if p1 >= p0:
        return None
    return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)


def p503_ladder(ms, token):
    # line 64: series exact, close set, strike type greater/greater_or_equal, floor set; event = this weekly
    lad = [m for m in ms.values() if m['series'] == 'KXAAAGASW' and m['event'] == f'K:KXAAAGASW-{token}' and m.get('close')
           and (m.get('strike') or {}).get('type') in ('greater', 'greater_or_equal') and m['strike'].get('floor') is not None]
    return sorted(lad, key=lambda x: x['strike']['floor'])


def daily_implied(dlad, k):
    pts = sorted((kk, mid(m)) for kk, m in dlad.items() if two(m) and spr(m) <= DAILY_ANCHOR_SPREAD + EPS)
    if not pts:
        return None, 'no daily anchor'
    if k < pts[0][0] - EPS or k > pts[-1][0] + EPS:
        near = min(pts, key=lambda x: abs(x[0] - k))
        txt = f'beyond-range (nearest daily {near[0]:.3f} mid {c(near[1])}'
        # monotonicity bound from ANY displayed daily quote (P(>K) is decreasing in K)
        if k < pts[0][0]:
            bs = [(m['yb'], kk) for kk, m in dlad.items() if kk >= k - EPS and m.get('yb') is not None]
            if bs:
                b = max(bs)
                txt += f'; P >= {c(b[0])} from daily {b[1]:.3f} bid'
        else:
            bs = [(m['ya'], kk) for kk, m in dlad.items() if kk <= k + EPS and m.get('ya') is not None]
            if bs:
                b = min(bs)
                txt += f'; P <= {c(b[0])} from daily {b[1]:.3f} ask'
        return None, txt + ')'
    for (k0, p0), (k1, p1) in zip(pts, pts[1:] + [pts[-1]]):
        if abs(k - k0) < EPS:
            return p0, f'daily {k0:.3f}'
        if k0 < k < k1:
            return p0 + (k - k0) / (k1 - k0) * (p1 - p0), f'interp {k0:.3f}-{k1:.3f}'
    return pts[-1][1], f'daily {pts[-1][0]:.3f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date')
    ap.add_argument('--pair-dates')
    ap.add_argument('--days')
    ap.add_argument('--out')
    ap.add_argument('--rows-all', action='store_true')
    a = ap.parse_args()
    if not a.date and not a.pair_dates:
        ap.error('--date or --pair-dates is required')
    days = a.days.split(',') if a.days else sorted(os.path.basename(x) for x in glob.glob('data/snaps/*') if os.path.isdir(x))
    frames = load(days)
    try:
        rules = json.load(open('data/meta/rules.json'))
    except (OSError, ValueError):
        rules = {}
    mech = bool(a.pair_dates)
    if mech:
        jobs = [tuple(x.split(':')) for x in a.pair_dates.split(',')]       # (daily token, twin token)
        jobs = [(d, w, 'KXAAAGASW') for d, w in jobs]
    else:
        jobs = []
        for t in a.date.split(','):
            jobs += [(t, t, 'KXAAAGASW'), (t, t, 'KXAAAGASM')]

    L = []
    P = L.append
    P('# MACRO-008 shared-date shadow log (no orders, read-only)')
    P('')
    if mech:
        P('> **MECHANICS TEST ONLY -- NOT an identity.** `--pair-dates` pairs DIFFERENT settlement dates '
          f'({a.pair_dates}). Gaps below are a forecast spread between two dates, not a mispricing; the kill-test '
          'verdicts below are meaningless and are printed only to exercise the code.')
        P('')
    P(f'Snapshot days: {", ".join(days)} | snapshots loaded: {len(frames)}'
      + (f' ({iso(frames[0][0])} .. {iso(frames[-1][0])})' if frames else ''))
    if len(frames) > 1:
        st = sorted((b[0] - f[0]) / 60 for f, b in zip(frames, frames[1:]))
        P(f'Cadence: median {st[len(st) // 2]:.1f} min between snapshots (min {st[0]:.1f}, max {st[-1]:.1f}).')
    P('')

    # ---------- listings found
    P('## Listings found (exact series match)')
    P('')
    P('| event | snapshots present | first seen | last seen | earliest market open | strikes seen (min-max, n) | close |')
    P('|---|---|---|---|---|---|---|')
    toks = sorted({j[0] for j in jobs} | {j[1] for j in jobs})
    for s in SERIES:
        for t in toks:
            ev = f'K:{s}-{t}'
            seen = [(ts, ms) for ts, _, ms in frames if any(m['event'] == ev for m in ms.values())]
            if not seen:
                P(f'| {ev[2:]} | 0 | - | - | - | - | - |')
                continue
            ks = sorted({kf(m['strike']['floor']) for _, ms in seen for m in ms.values() if m['event'] == ev})
            op = min(m['open'] for _, ms in seen for m in ms.values() if m['event'] == ev and m.get('open'))
            cl = max(m['close'] for _, ms in seen for m in ms.values() if m['event'] == ev)
            P(f'| {ev[2:]} | {len(seen)} | {iso(seen[0][0])} | {iso(seen[-1][0])} | {iso(op)} | '
              f'{ks[0]:.3f}-{ks[-1]:.3f}, {len(ks)} | {iso(cl)} |')
    P('')

    allrows, ep_all, dmoves_all, p503_rows, twin_takers = [], [], [], [], []
    t3_done = set()
    for dtok, wtok, tser in jobs:
        pairs_seen = set()
        rchk = {}
        dclose = dopen = None
        for ts, _, ms in frames:
            dl = ladder(ms, 'KXAAAGASD', dtok)
            for m in dl.values():
                dclose = m['close'] if dclose is None else min(dclose, m['close'])
                if m.get('open'):
                    dopen = m['open'] if dopen is None else min(dopen, m['open'])
        if dclose is None:
            P(f'### KXAAAGASD-{dtok} vs {tser}-{wtok}: daily listing not in snapshots -> 0 pairs')
            P('')
        win_end = (dclose - PULL_BEFORE_CLOSE) if dclose is not None else -1
        # rows
        rows = []
        prev_ms = None
        for i, (ts, p, ms) in enumerate(frames):
            dl, tl = ladder(ms, 'KXAAAGASD', dtok), ladder(ms, tser, wtok)
            nxt = frames[i + 1] if i + 1 < len(frames) else None
            for k in sorted(set(dl) & set(tl)):
                dm, tm = dl[k], tl[k]
                pairs_seen.add(k)
                if k not in rchk:
                    rchk[k] = (rules_date(rules, dm['id']), rules_date(rules, tm['id']))
                if not (two(dm) and two(tm)):
                    continue

                def dv(m, other):
                    if other is None:
                        return None
                    o = other.get(m['id'])
                    return None if o is None else o['vol'] - m['vol']
                prev_ok = prev_ms is not None and ts - frames[i - 1][0] <= MAX_STEP
                next_ok = nxt is not None and nxt[0] - ts <= MAX_STEP
                r = dict(ts=ts, file=p, k=k, d=dm, t=tm, dmid=mid(dm), tmid=mid(tm), gap=mid(tm) - mid(dm),
                         left=(dclose - ts) / 60, i=i, tser=tser,
                         dv_d_prev=(0.0 - dv(dm, prev_ms) if prev_ok and dv(dm, prev_ms) is not None else None),
                         dv_t_prev=(0.0 - dv(tm, prev_ms) if prev_ok and dv(tm, prev_ms) is not None else None),
                         dv_d_next=dv(dm, nxt[2]) if next_ok else None, dv_t_next=dv(tm, nxt[2]) if next_ok else None,
                         in_win=(dopen is not None and dopen <= ts <= win_end))
                g = r['gap']
                near_touch = tm['ya'] if g < 0 else tm['yb']
                r['touch_off'] = (r['dmid'] - near_touch) if g < 0 else (near_touch - r['dmid'])
                r['q'] = (r['in_win'] and abs(g) >= GAP_MIN[tser] - EPS and spr(dm) <= DAILY_SPREAD_MAX + EPS
                          and r['touch_off'] >= TOUCH_OFF - EPS)
                r['q_loose'] = r['in_win'] and abs(g) >= GAP_MIN[tser] - EPS and spr(dm) <= DAILY_SPREAD_MAX + EPS
                rows.append(r)
            prev_ms = ms
        allrows += rows
        hdr = f'KXAAAGASD-{dtok} vs {tser}-{wtok}'
        if dclose is not None:
            P(f'## Pair log: {hdr}' + ('  (NOT an identity, mechanics test only)' if mech else ''))
            P('')
        if dclose is not None:
            P(f'Daily listing (earliest market open in snaps): {iso(dopen) if dopen else "?"} | close {iso(dclose)} | '
          f'episode window ends {iso(win_end)} (close - 3 h)')
            P(f'Identical strikes present together in >= 1 snapshot: {len(pairs_seen)} '
              f'({", ".join(f"{k:.3f}" for k in sorted(pairs_seen)) or "none"}); two-sided rows: {len(rows)}')
            if rchk:
                chk = []
                for k, (rd, rt) in sorted(rchk.items()):
                    if rd is None or rt is None:
                        chk.append(f'{k:.3f}: rules missing (daily {"ok" if rd else "absent"}, twin {"ok" if rt else "absent"})')
                    else:
                        chk.append(f'{k:.3f}: daily "on {rd}" / twin "on {rt}" -> {"SAME" if rd == rt else "DIFFERENT"}')
                P('Rules date check (data/meta/rules.json): ' + '; '.join(chk))
            P('')
            if rows:
                P('| snapshot | min to close | strike | daily mid | twin mid | gap (t-d) | d spread | t spread | '
                  'd yb/ya | t yb/ya | d dvol prev | t dvol prev | d dvol next | t dvol next | in window | qualifies |')
                P('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
                fv = lambda x: '-' if x is None else f'{x:,.0f}'
                for r in rows:
                    d, t = r['d'], r['t']
                    P(f"| {iso(r['ts'])} | {r['left']:.0f} | {r['k']:.3f} | {c(r['dmid'])} | {c(r['tmid'])} | {c(r['gap'])} | "
                      f"{c(spr(d))} | {c(spr(t))} | {c(d['yb'])}/{c(d['ya'])} | {c(t['yb'])}/{c(t['ya'])} | "
                      f"{fv(r['dv_d_prev'])} | {fv(r['dv_t_prev'])} | {fv(r['dv_d_next'])} | {fv(r['dv_t_next'])} | "
                      f"{'Y' if r['in_win'] else 'n'} | {'Y' if r['q'] else ('loose' if r['q_loose'] else '')} |")
                P('')
        # episodes
        by_k = {}
        for r in rows:
            by_k.setdefault(r['k'], []).append(r)
        for k, rs in by_k.items():
            run = []
            for r in rs + [None]:
                ok = r is not None and r['q']
                if ok and run and (r['i'] == run[-1]['i'] + 1 and r['ts'] - run[-1]['ts'] <= MAX_STEP
                                   and (r['gap'] > 0) == (run[-1]['gap'] > 0)):
                    run.append(r)
                    continue
                if len(run) >= 2:
                    ep_all.append((hdr, run))
                run = [r] if ok else []
        # daily anchor moves (T3), once per daily ladder
        dser = {}
        if dtok in t3_done:
            dopen_t3 = None
        else:
            t3_done.add(dtok)
            dopen_t3 = dopen
        for i, (ts, _, ms) in enumerate(frames):
            if dopen_t3 is None or not (dopen_t3 <= ts <= win_end):
                continue
            for k, m in ladder(ms, 'KXAAAGASD', dtok).items():
                dser.setdefault(k, []).append((i, ts, m))
        for k, xs in dser.items():
            for (i0, t0, m0), (i1, t1, m1) in zip(xs, xs[1:]):
                if i1 == i0 + 1 and t1 - t0 <= MAX_STEP and two(m0) and two(m1) and NEAR[0] <= mid(m0) <= NEAR[1]:
                    dmoves_all.append(abs(mid(m1) - mid(m0)))

        # ---------- P5-03 section (weekly twin only)
        for i, (ts, p, ms) in enumerate(frames if tser == 'KXAAAGASW' else []):
            wlad = p503_ladder(ms, wtok)
            if not wlad:
                continue
            ref_close = dclose if (mech and dclose is not None) else min(m['close'] for m in wlad)
            left_h = (ref_close - ts) / 3600
            if not a.rows_all and (left_h > P503['window_h'] or left_h * 60 < P503['min_left_min']):
                continue
            lvl = p503_level(wlad)
            dl = ladder(ms, 'KXAAAGASD', dtok)
            for band in (P503['min_band'], P503['cold_band']):
                if lvl is None:
                    p503_rows.append(dict(ts=ts, left=left_h, band=band, lvl=None, hdr=hdr))
                    continue
                for m in wlad:
                    k = m['strike']['floor']
                    if k < lvl - band:
                        side, fair = 'Y', 1.0 - P503['eps']
                    elif k > lvl + band:
                        side, fair = 'N', P503['eps']
                    else:
                        continue
                    px = m.get('ya') if side == 'Y' else m.get('na')
                    sz = m.get('yas') if side == 'Y' else m.get('nas')
                    pd, how = daily_implied(dl, kf(k)) if dl else (None, 'no daily listing in snapshot')
                    row = dict(ts=ts, left=left_h, band=band, lvl=lvl, hdr=hdr, k=k, side=side, px=px, sz=sz, how=how, pd=pd)
                    if px is not None:
                        f = fee60(m, px)
                        p_side = fair if side == 'Y' else 1.0 - fair
                        cost100 = px + kfee({}, m, px, 100) / 100.0
                        row.update(fee=f, e_ass=p_side - px - f,
                                   e_day=(None if pd is None else ((pd if side == 'Y' else 1 - pd) - px - f)),
                                   takes=bool(sz) and P503['min_px'] <= px <= P503['max_px'] and p_side - cost100 >= P503['min_edge'])
                    p503_rows.append(row)
        # twin takers over every paired snapshot
        for r in rows:
            d, t = r['d'], r['t']
            if spr(d) > DAILY_SPREAD_MAX + EPS:
                continue
            nxt = frames[r['i'] + 1] if r['i'] + 1 < len(frames) else None
            tn = nxt[2].get(t['id']) if nxt else None
            dn = nxt[2].get(d['id']) if nxt else None
            for side, px in (('Y', t['ya']), ('N', t.get('na'))):
                if px is None:
                    continue
                f = fee60(t, px)
                fair = r['dmid'] if side == 'Y' else 1 - r['dmid']
                if fair - px >= f + 0.02 - EPS:
                    mo = None
                    if two(tn):
                        mo = (mid(tn) - px) if side == 'Y' else ((1 - mid(tn)) - px)
                    twin_takers.append(dict(r=r, side=side, px=px, fee=f, edge=fair - px - f,
                                            tn=mid(tn) if two(tn) else None, dn=mid(dn) if two(dn) else None, mo=mo))

    # ---------- kill tests
    P('## Kill tests (MACRO-008, pre-declared)' + ('  -- MECHANICS TEST, verdicts meaningless' if mech else ''))
    P('')
    q_snaps = [r for r in allrows if r['q']]
    loose = [r for r in allrows if r['q_loose']]
    n_ep = len(ep_all)
    P(f'- Qualifying snapshots (strict touch): {len(q_snaps)}; loose (mid gap + daily spread only): {len(loose)}.')
    for hdr, run in ep_all:
        P(f'  - episode {hdr} K={run[0]["k"]:.3f}: {iso(run[0]["ts"])}..{iso(run[-1]["ts"])}, {len(run)} snaps, '
          f'gaps {", ".join(c(r["gap"]) for r in run)}c')
    P(f'- **T1 episodes >= 4: {"PASS" if n_ep >= 4 else "FAIL"}** ({n_ep} episodes; MACRO-008 counts over 4 shared '
      'dates Dec 14/21/28/31 -- a single date with < 4 is not yet a final FAIL).')
    ep_snaps = [r for _, run in ep_all for r in run]
    known = [r for r in ep_snaps if r['dv_t_next'] is not None]
    zero = [r for r in known if r['dv_t_next'] <= 0]
    ep_flow = sum(1 for _, run in ep_all if any((r['dv_t_next'] or 0) > 0 for r in run))
    if known:
        P(f'- **T2 flow: {"FAIL" if len(zero) > len(known) / 2 else "PASS"}** (twin dvol next 30 min zero in '
          f'{len(zero)}/{len(known)} episode snapshots; {len(ep_snaps) - len(known)} unknown; episodes with any twin '
          f'flow: {ep_flow}/{n_ep}).')
    else:
        P('- **T2 flow: N/A -> FAIL** (no episode snapshots with a known next-snapshot twin volume).')
    med = lambda xs: (sorted(xs)[len(xs) // 2] if len(xs) % 2 else sum(sorted(xs)[len(xs) // 2 - 1:len(xs) // 2 + 1]) / 2) if xs else None
    mm, mg = med(dmoves_all), med([abs(r['gap']) for r in ep_snaps])
    if mg is None:
        P(f'- **T3 anchor: FAIL (undefined)** -- no episodes; median 30-min |d daily mid| near-money in window = '
          f'{c(mm)}c (n={len(dmoves_all)}).')
    else:
        P(f'- **T3 anchor: {"FAIL" if mm is not None and mm >= mg - EPS else "PASS"}** (median 30-min |d daily mid| '
          f'near-money = {c(mm)}c, n={len(dmoves_all)}; median episode |gap| = {c(mg)}c, n={len(ep_snaps)}).')
    P('- Hard kill (pair settles differently): not in snapshots; check each pair\'s result with public get_market after settlement.')
    P('')

    # ---------- P5-03
    P('## P5-03 cross-check (weekly own level vs daily-implied)' + ('  (NOT an identity, mechanics test only)' if mech else ''))
    P('')
    P('Window: final 18 h and >= 10 min before ' + ('the DAILY close (mechanics mode)' if mech else 'the weekly close')
      + ('; --rows-all: every snapshot' if a.rows_all else '') + '. Fee and edges per contract at C=60; '
      '"P5-03 takes" uses its own filter (cost_per on a 100-lot, min_edge 2c, 3c<=px<=97c, size>0). '
      'Snapshot ladders hold only vol24>0 strikes, so the live bot may see more strikes (level can differ).')
    P('')
    if not p503_rows:
        P('No weekly snapshot inside the window.')
    else:
        P('| snapshot | h left | band | weekly level | strike | side | ask | size | fee60 | P5-03 fair | daily P(>K) | how | edge vs 0.99/0.01 | edge vs daily | P5-03 takes |')
        P('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for r in p503_rows:
            if r['lvl'] is None:
                P(f"| {iso(r['ts'])} | {r['left']:.1f} | {c(r['band'])} | none (level() returned None) | | | | | | | | | | | |")
                continue
            fair = 0.99 if r['side'] == 'Y' else 0.01
            P(f"| {iso(r['ts'])} | {r['left']:.1f} | {c(r['band'])} | {r['lvl']:.4f} | {r['k']:.3f} | {r['side']} | "
              f"{c(r['px'])} | {'-' if r['sz'] is None else format(r['sz'], ',.0f')} | {c(r.get('fee'))} | {c(fair)} | {c(r['pd'])} | {r['how']} | "
              f"{c(r.get('e_ass'))} | {c(r.get('e_day'))} | {'YES' if r.get('takes') else ''} |")
    P('')
    P('### Twin-taker opportunities (weekly ask through the identical daily mid by >= fee60 + 2c, daily spread <= 2c)')
    P('')
    if not twin_takers:
        P('None.')
    else:
        P('| snapshot | min to close | pair | strike | side | weekly ask | daily mid | fee60 | edge | next twin mid | next daily mid | markout vs paid |')
        P('|---|---|---|---|---|---|---|---|---|---|---|---|')
        for x in twin_takers:
            r = x['r']
            P(f"| {iso(r['ts'])} | {r['left']:.0f} | {r['tser']} | {r['k']:.3f} | {x['side']} | {c(x['px'])} | {c(r['dmid'])} | "
              f"{c(x['fee'])} | {c(x['edge'])} | {c(x['tn'])} | {c(x['dn'])} | {c(x['mo'])} |")
    P('')
    out = '\n'.join(L) + '\n'
    sys.stdout.write(out)
    if a.out:
        with open(a.out, 'w') as f:
            f.write(out)


if __name__ == '__main__':
    main()
