"""P6 pre-registered one-shot re-test of the 15-minute platinum/palladium perp-ref taker model on POST-FIX frames only.
Rule frozen in research/notes/p6-15m-postfix-prereg-2026-12-29.txt BEFORE any P&L was computed. Run from the repo root:
    python3 research/notes/code/p6_15m_fresh_retest.py [--end TS]
Paper money; reads data/ only through engine.panel; writes nothing. Outcomes are read only in score()."""
import sys, math, collections, statistics as st, datetime as dt
sys.path.insert(0, '.')
from engine import panel

DATA = 'data'
CUT_TS = 1798555564.2                  # fresh sample: strictly after the last frame (14:46:04Z 12-29) of the spent first run; honest-order frames only
END_FIXED = 1798646581.1307788         # last frame on the ledger when the prereg was written (2026-12-30 ~16:03Z)
YEAR_S = 365 * 24 * 3600.0
YEAR_MIN = 365 * 24 * 60.0
PERP = {'KXPLATINUM15M': 'P:KXPLATINUMPERP', 'KXPALLADIUM15M': 'P:KXPALLADIUMPERP'}
VOL_WIN_S, VOL_MIN_INC, VOL_FLOOR, MAX_REF_AGE, MAX_PREV_GAP = 3600.0, 15, 0.20, 10.0, 200.0
SETS = {'A': (5.0, 14.0, 0.05), 'B': (5.0, 14.0, 0.10), 'C': (3.0, 6.0, 0.05)}   # LO, HI (minutes left), THR
END = END_FIXED
if '--end' in sys.argv:
    END = float(sys.argv[sys.argv.index('--end') + 1])

Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
fee_raw = lambda p: 0.07 * p * (1 - p)
fee_ceil = lambda p: math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100.0
utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%m-%d %H:%M:%SZ')


def load():
    frames = [f for f in panel.frames(DATA, fine=True, start=CUT_TS) if f['ts'] >= CUT_TS and (END is None or f['ts'] <= END)]
    frames.sort(key=lambda f: f['ts'])
    worst = -1e9
    for f in frames:
        for q in (f.get('perps') or {}).values():
            if isinstance(q, dict) and q.get('open') and q.get('ref_ts'):
                worst = max(worst, q['ref_ts'] - f['ts'])
    assert worst <= 5.0, 'a frame after the cut has a perp ref_ts more than 5 s newer than ts: %.2f' % worst   # prereg AMENDMENT 1: was <= 0
    return frames, worst


def vol_hat(hist, upto_ts):
    """hist: list of (frame ts, ref_ts, ref) in frame order for one perp. Uses frames with ts <= upto_ts only."""
    u = []
    for ts, rts, ref in hist:
        if ts > upto_ts:
            break
        if not u or rts > u[-1][1]:
            u.append((ts, rts, ref))
    if len(u) < 2:
        return None
    w = [r for r in u if r[1] > u[-1][1] - VOL_WIN_S]
    inc = [(math.log(b[2] / a[2]), b[1] - a[1]) for a, b in zip(w, w[1:]) if b[1] > a[1]]
    if len(inc) < VOL_MIN_INC:
        return None
    return math.sqrt(sum(r * r for r, _ in inc) / (sum(d for _, d in inc) / YEAR_S))


def build_rows(frames):
    """One row per (frame, 15M market) with the same-frame perp and the previous frame's perp (lag 1)."""
    hist = collections.defaultdict(list)       # perp id -> [(ts, ref_ts, ref)]
    rows, prev = [], None
    for f in frames:
        ps = f.get('perps') or {}
        for pid in set(PERP.values()):
            q = ps.get(pid)
            if q and q.get('open') and q.get('ref') and q.get('ref_ts'):
                hist[pid].append((f['ts'], q['ref_ts'], q['ref']))
        for m in f.get('markets') or []:
            if m.get('series') not in PERP:
                continue
            pid = PERP[m['series']]
            floor = (m.get('strike') or {}).get('floor')
            r = dict(ts=f['ts'], ev=m['event'], id=m['id'], series=m['series'], close=m['close'], floor=floor,
                     yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs'), yas=m.get('yas'))
            for lag in (0, 1):
                src = f if lag == 0 else prev
                ok = src is not None and (lag == 0 or 0 < f['ts'] - src['ts'] <= MAX_PREV_GAP)
                q = ((src.get('perps') or {}).get(pid)) if ok else None
                if not (q and q.get('open') and q.get('ref') and q.get('ref_ts') and src['ts'] - q['ref_ts'] <= MAX_REF_AGE):
                    r[lag] = None
                    continue
                sg = vol_hat(hist[pid], src['ts'])
                r[lag] = None if sg is None else dict(ref=q['ref'], age=src['ts'] - q['ref_ts'], sigma=max(sg, VOL_FLOOR), sig_hat=sg)
            rows.append(r)
        prev = f
    return rows


def pmodel(r, lag):
    x = r[lag]
    left = (r['close'] - r['ts']) / 60.0
    d = math.log(x['ref'] * 1000.0 / r['floor'])
    return min(0.999, max(0.001, Phi(d / (x['sigma'] * math.sqrt(left / YEAR_MIN))))), left


def valid(r, lag):
    return r['floor'] and r['yb'] is not None and r['ya'] is not None and r[lag] is not None and r['close'] > r['ts']


def decide(rows, lag, lo, hi, thr):
    """First qualifying frame per event, from the frames alone (no outcome is read here)."""
    byev = collections.defaultdict(list)
    for r in rows:
        byev[r['ev']].append(r)
    picks = {}
    for ev, v in byev.items():
        for r in sorted(v, key=lambda r: r['ts']):
            if not valid(r, lag):
                continue
            p, left = pmodel(r, lag)
            if not (lo <= left < hi):
                continue
            ey, en = p - r['ya'] - fee_raw(r['ya']), (1 - p) - (1 - r['yb']) - fee_raw(1 - r['yb'])
            if max(ey, en) > thr:
                if ey >= en:
                    side, px, size = 'Y', r['ya'], r['yas']
                else:
                    side, px, size = 'N', 1 - r['yb'], r['ybs']
                picks[ev] = dict(r=r, side=side, px=px, size=size, p=p, left=left, edge=max(ey, en))
                break
    return picks


def tstat(xs):
    if len(xs) < 3:
        return float('nan')
    sd = st.stdev(xs)
    return float('nan') if sd == 0 else st.mean(xs) / (sd / math.sqrt(len(xs)))


def score(picks, res, span_days, label):
    tr = []
    for ev, k in picks.items():
        y = res[k['r']['id']][0]
        win = y if k['side'] == 'Y' else 1 - y
        tr.append(dict(ev=ev, close=k['r']['close'], series=k['r']['series'], side=k['side'], px=k['px'], size=k['size'], won=win,
                       net=win - k['px'] - fee_raw(k['px']), netc=win - k['px'] - fee_ceil(k['px']), left=k['left'], edge=k['edge']))
    if not tr:
        print(f'{label}: no trades')
        return None
    byt = collections.defaultdict(list)
    for t in tr:
        byt[t['close']].append(t)
    ct = [st.mean(t['net'] for t in v) for v in byt.values()]
    ctc = [st.mean(t['netc'] for t in v) for v in byt.values()]
    n = len(ct)
    out = dict(n_ev=len(tr), n_ct=n, mean_ev=100 * st.mean(t['net'] for t in tr), t_ev=tstat([t['net'] for t in tr]),
               mean_ct=100 * st.mean(ct), t_ct=tstat(ct), mean_ct_ceil=100 * st.mean(ctc), t_ct_ceil=tstat(ctc),
               wins=int(round(sum(t['won'] for t in tr))), mean_px=100 * st.mean(t['px'] for t in tr), mean_edge=100 * st.mean(t['edge'] for t in tr))
    print(f"{label}: {out['n_ev']} events traded ({out['wins']} won, mean price {out['mean_px']:.1f}c, mean model edge {out['mean_edge']:+.1f}c), "
          f"{n} close times | net/contract after raw fee: per close time {out['mean_ct']:+.2f}c t {out['t_ct']:+.2f}; per event {out['mean_ev']:+.2f}c t {out['t_ev']:+.2f}"
          f" | one-contract ceil fee: per close time {out['mean_ct_ceil']:+.2f}c t {out['t_ct_ceil']:+.2f}")
    sz = sorted(t['size'] or 0 for t in tr)
    q50 = sz[len(sz) // 2]
    cap50 = [min(int(50 / t['px']), int(t['size'] or 0)) / max(1, int(50 / t['px'])) for t in tr]
    print(f"    fills vs displayed: 1 contract each; displayed at the ask taken: min {sz[0]:.0f}, median {q50:.0f}, max {sz[-1]:.0f}; "
          f"events with displayed < 1: {sum(1 for s in sz if s < 1)}; a $50 order would get {100 * st.mean(cap50):.0f}% of its size on average "
          f"(displayed sizes are the quote's, no queue); sides {collections.Counter(t['side'] for t in tr)}; series {collections.Counter(t['series'] for t in tr)}")
    if n >= 3 and st.stdev(ct) > 0:
        d = st.mean(ct) / st.stdev(ct)
        if d > 0:
            need = (2 / d) ** 2
            perday = n / span_days
            out['need'] = need
            out['days'] = need / perday
            print(f"    days for t=2 at the observed effect: d = {d:.3f} per close time, n needed {need:.0f} close times, "
                  f"{perday:.1f} traded close times a day of frames -> {need / perday:.1f} days of frames (have {span_days:.2f})")
        else:
            print('    days for t=2: effect is not positive, no number of days gives t=+2 at it')
    if label.startswith('set A'):       # listing only (added after the first run, which printed the same numbers without it)
        for t in sorted(tr, key=lambda t: t['close']):
            print(f"      {utc(t['close'])} {t['series'][2:-3]:9s} {t['side']} at {100 * t['px']:.0f}c left {t['left']:.1f}m edge {100 * t['edge']:+.1f}c displayed {t['size'] or 0:.0f} won {t['won']:.0f} net {100 * t['net']:+.1f}c")
    out['tr'] = tr
    return out


def brier(rows, picks, res, lag, lo, hi, evs_all):
    """(a) first valid frame per event in [lo,hi) (one frame per event); (b) all valid frames; on traded events too."""
    first, allf = {}, []
    byev = collections.defaultdict(list)
    for r in rows:
        byev[r['ev']].append(r)
    for ev, v in byev.items():
        if ev not in evs_all:
            continue
        for r in sorted(v, key=lambda r: r['ts']):
            if not valid(r, lag):
                continue
            p, left = pmodel(r, lag)
            if not (lo <= left < hi):
                continue
            y = res[r['id']][0]
            q = (r['yb'] + r['ya']) / 2
            rec = (ev, (p - y) ** 2, (q - y) ** 2)
            allf.append(rec)
            first.setdefault(ev, rec)
    f = list(first.values())
    tr = [x for x in f if x[0] in picks]
    fmt = lambda L: (f'n {len(L)}: model {st.mean(x[1] for x in L):.4f} market {st.mean(x[2] for x in L):.4f}' if L else 'n 0')
    print(f'    Brier one frame per event (all events with a valid frame in the window) {fmt(f)}')
    if len(f) > 2:       # paired difference model - market (added after the first run; reporting only)
        dl = [x[1] - x[2] for x in f]
        print(f'    Brier paired difference model - market (one frame per event): mean {st.mean(dl):+.4f}, t {tstat(dl):+.2f} (negative = model better)')
    print(f'    Brier same, traded events only {fmt(tr)}')
    print(f'    Brier all valid frames in the window {fmt(allf)}')
    return (st.mean(x[1] for x in f), st.mean(x[2] for x in f), len(f)) if f else None


def main():
    frames, worst = load()
    t_lo, t_hi = frames[0]['ts'], frames[-1]['ts']
    span_days = (t_hi - t_lo) / 86400.0
    print(f'FRESH RE-TEST (prereg p6-15m-fresh-prereg-2026-12-30.txt). CUT_TS {CUT_TS} = {utc(CUT_TS)}')
    print(f'frames used {len(frames)}: {utc(t_lo)} to {utc(t_hi)} ({span_days:.3f} days); max(ref_ts - ts) over every open perp in them = {worst:+.2f} s (honest order: <= 5 s, the perps are fetched in the first ~1.2 s, event quotes at about +10 s)')
    rows = build_rows(frames)
    evs = collections.defaultdict(list)
    for r in rows:
        evs[r['ev']].append(r)
    print(f'15M market-frames {len(rows)}, events seen {len(evs)}, with a frame in the window of A and a valid model: '
          f"{sum(1 for v in evs.values() if any(valid(r, 0) and 5 <= (r['close'] - r['ts']) / 60 < 14 for r in v))}")
    out = panel.outcomes(DATA)
    now = frames[-1]['ts']
    in_sample, not_closed, not_settled = set(), 0, 0
    for ev, v in evs.items():
        close = v[0]['close']
        if close > now:
            not_closed += 1
        elif any(out.get(r['id']) is None for r in v[:1]):
            not_settled += 1
        else:
            in_sample.add(ev)
    print(f'events in sample (closed and settled): {len(in_sample)}; dropped as not yet closed {not_closed}, closed but not settled {not_settled} '
          f'(time conditions, not outcome conditions)')
    res = {r['id']: out[r['id']] for r in rows if out.get(r['id']) is not None}
    rows_s = [r for r in rows if r['ev'] in in_sample]
    ct_all = len({v[0]['close'] for ev, v in evs.items() if ev in in_sample})
    print(f'sample: {len(in_sample)} events at {ct_all} distinct close times (platinum and palladium closing together are one close time)')
    print()
    summary = {}
    for lag in (0, 1):
        print('=' * 110)
        print('SAME-FRAME PERP REF (honest order: ref about 1 s after the tick started, quote 10-20 s later)' if lag == 0 else
              'ROBUSTNESS: PREVIOUS FRAME\'S REF AND VOL (about 120 s older than the quote)')
        for name, (lo, hi, thr) in SETS.items():
            picks = decide(rows_s, lag, lo, hi, thr)
            lab = f"set {name}{' (PRIMARY)' if name == 'A' else ''} lag{lag} window [{lo:g},{hi:g}) min left, thr {thr:.2f}"
            summary[(name, lag)] = score(picks, res, span_days, lab)
            summary[(name, lag, 'brier')] = brier(rows_s, picks, res, lag, lo, hi, in_sample)
            print()
    # verdict (prereg section 7)
    A, A1, Ab = summary[('A', 0)], summary[('A', 1)], summary[('A', 0, 'brier')]
    print('=' * 110)
    print('VERDICT (prereg section 7)')
    if A is None:
        print('INCONCLUSIVE: set A made no trades')
        return
    brier_ok = Ab is not None and Ab[0] < Ab[1]
    lag_ok = A1 is not None and A1['mean_ct'] > 0
    if A['mean_ct'] > 0 and A['t_ct'] >= 2.0 and A['n_ct'] >= 20 and brier_ok and lag_ok:
        v = 'EDGE LEAD, NOT A SEAT'
    elif A['mean_ct'] <= 0 or A['t_ct'] < 1 or not brier_ok:
        v = 'NO EDGE'
    else:
        v = 'INCONCLUSIVE'
    print(f"{v}: A mean {A['mean_ct']:+.2f}c per close time, t {A['t_ct']:+.2f}, n {A['n_ct']} close times ({A['n_ev']} events); "
          f"Brier model {Ab[0]:.4f} vs market {Ab[1]:.4f} on {Ab[2]} events (model better: {brier_ok}); lag-1 line mean "
          f"{'n/a' if A1 is None else format(A1['mean_ct'], '+.2f') + 'c'} (positive: {lag_ok}). n is SMALL: {A['n_ct']} close times from "
          f"{span_days:.2f} days of frames.")
    # prereg guards 1-3 (written in the fresh prereg before the run)
    tr = A['tr']
    byt = collections.defaultdict(list)
    for t in tr:
        byt[t['close']].append(t['net'])
    cts = sorted(byt.items())
    mid = 1798588800.0                      # 2026-12-30 00:00:00Z
    for lab, sel in (('12-29 (14:46Z on)', [st.mean(v) for c, v in cts if c < mid]), ('12-30', [st.mean(v) for c, v in cts if c >= mid])):
        print(f"  guard 1 half {lab}: {len(sel)} close times, mean {100 * st.mean(sel):+.2f}c" if sel else f'  guard 1 half {lab}: none')
    vals = sorted((st.mean(v) for c, v in cts), reverse=True)
    rest = vals[3:]
    print(f"  guard 2 leave-out three largest close-time wins: {len(rest)} close times, mean {100 * st.mean(rest):+.2f}c" if rest else '  guard 2: too few')
    pnl20 = sum(t['net'] * min(20, int(t['size'] or 0)) for t in tr)
    got20 = sum(min(20, int(t['size'] or 0)) for t in tr)
    print(f"  guard 3 size: 20-contract order capped at displayed: {got20} of {20 * len(tr)} contracts, ${pnl20:+.2f} total, {100 * pnl20 / max(1, got20):+.2f}c a contract filled")
    for nm in ('B', 'C'):
        s = summary[(nm, 0)]
        if s:
            print(f"  secondary {nm}: mean {s['mean_ct']:+.2f}c, t {s['t_ct']:+.2f}, n {s['n_ct']} close times; counts only at |t| >= 2.4: {abs(s['t_ct']) >= 2.4}")


if __name__ == '__main__':
    main()
