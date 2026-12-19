# Jobless-claims shadow log (pre-registered in 2026-12-11-claims-holiday-weeks.md §6). No orders. Read-only on data/.
# Stdlib only, plus read-only imports of engine.fees (the engine's own fee rule) and claims_holiday.py (the §1 ladder
# method and the holiday history), so the numbers are computed exactly as in the claims file.
#
# Usage, from the repo root:
#   python3 pods/P5/research/claims_shadow_log.py --event KXJOBLESSCLAIMS-26DEC17 --week 2 --fair "N(177.3,7.3)" \
#       --last-print 193 --t24 2026-12-16T13:30:00Z --t1 2026-12-17T12:30:00Z [--print 175] \
#       [--tally pods/P5/research/claims_shadow_tally.json] [--out FILE.md]
#   Later weeks (§6 generic rule "last print + mean, sd"):
#       --prior-mean 3.8 --prior-sd 11.6 --last-print <advance print of the week before> --week 3
#   Live preview (latest archived frame, NOT a T-24h/T-1h record): --mode preview [--crosscheck live.json]
#   Mechanics test on a past release: --mode mechanics
#
# FAIR A. Either --fair "N(mu,sd)" (thousands, on the unrounded value), or --prior-mean M --prior-sd S --last-print L:
#   mu = L + M, sd = S * sqrt(1 + 1/n) with n = --prior-n (default 9), i.e. §6's "history prior for Δ (mean, sd)"
#   column inflated exactly as the "prior fair" column. Or only --week k --last-print L: M, S, n from claims_holiday
#   history (ΔW+k over the 9 seasons). P(YES at strike K) = P(X >= K) = 1 - Φ((K - 0.5 - mu)/sd) (claims_holiday.p_ge).
# FAIR A% (§4, defined there for W+2 only): needs --week and --last-print. mu = L * (1 + mean pct ΔW+k),
#   sd = L * stdev(pct ΔW+k) * sqrt(1 + 1/n). For k != 2 it is the same formula, a generalisation, labelled as such.
#
# FRAMES. data/snaps/<day>/<HHMM>.json.gz (engine slow ticks, ~30 min). For a target T: the latest frame with
#   ts <= T; if that frame has no two-sided strike of the event, earlier frames are tried; a frame more than
#   --max-gap-min (60) minutes older than T is REFUSED and the record is not made. A target in the future is refused.
#   The engine records a market in a frame only if vol24 > 0 or a bot holds/watches it (engine/runner.py, "history:
#   traded or ours"), so a quiet strike can be MISSING from a frame. Missing strikes are listed, never invented; the
#   ladder statistics then interpolate across the gap (said in the output).
# LADDER (§1). Mid = (yb + ya)/2 of two-sided strikes = S(K) = P(X >= K), K mapped to K - 0.5k; median/p10/p90 by
#   linear interpolation of S; probit least squares on 0.03 < mid < 0.97 (claims_holiday.ladder_stats, unchanged).
# FEES. engine.fees.fee(cfg, market, px, 100) / 100, cfg = config/fund.json, market fee field from the frame
#   (['k', M, maker01]; KXJOBLESSCLAIMS is ['k', 1.0, 0]: taker ceil(0.07*C*P*(1-P)) to the cent, maker 0).
#   Edges per contract (§4): YES taker = fair - ask - fee(ask); NO taker = (1 - fair) - (1 - bid) - fee(1 - bid);
#   maker YES@bid = fair - bid - makerfee; maker NO@(1-ask) = (1 - fair) - (1 - ask) - makerfee.
# PRINT (--print, SA advance value, thousands). PIT = P(unrounded value < print): ladder = 1 - S(print) by the same
#   linear interpolation (bounded if the print is outside the strikes), probit = Φ((print - mu)/sd), Fair A = Φ(...).
#   Per-strike Brier on the strikes two-sided in the T-1h frame: ladder mid vs Fair A vs A%.
#   Kill 1 (W+2 directional, only when --week 2): KILLED if print >= T-1h ladder median.
#   Kill 2 (calendar fair): over the four releases, KILLED if summed Fair A Brier > summed ladder Brier. --tally FILE
#   keeps one entry per event (re-runs replace it); --mode mechanics/preview never write the tally.
import argparse, glob, gzip, json, math, os, re, shlex, statistics as st, sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(1, REPO)
import claims_holiday as ch  # noqa: E402  (read-only reuse of the §1 method and the history)
from engine.fees import fee as kfee  # noqa: E402

UTC = timezone.utc
SERIES = 'KXJOBLESSCLAIMS'
LOT = 100
KILL_RELEASES = 4
nan = float('nan')


def iso(t):
    return datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%d %H:%M:%SZ')


def parse_iso(s):
    s = s.strip().replace('Z', '+00:00')
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.timestamp()


def parse_fair(s):
    m = re.fullmatch(r'\s*N\(\s*([-+0-9.]+)\s*,\s*([0-9.]+)\s*\)\s*', s or '')
    if not m:
        raise ValueError(f'--fair must look like "N(177.3,7.3)", got {s!r}')
    return float(m.group(1)), float(m.group(2))


def f1(x, d=1):
    return '-' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{d}f}'


def cents(x):
    return '-' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.1f}c'


def strike_k(m):
    return int(round(float(m['strike']['floor']) / 1000))


# ---------------------------------------------------------------- frames
def load_frames(snaps_dir, event):
    """[(ts, path, {K: market})] sorted by ts, for every frame (also frames without the event)."""
    ev = 'K:' + event
    out = []
    for p in sorted(glob.glob(os.path.join(snaps_dir, '*', '*.json.gz'))):
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError, EOFError):
            continue
        lad = {}
        for m in d.get('markets') or []:
            if m.get('series') == SERIES and m.get('event') == ev and (m.get('strike') or {}).get('floor') is not None:
                lad[strike_k(m)] = m
        out.append((float(d['ts']), p, lad))
    out.sort(key=lambda x: x[0])
    return out


def two_sided(m):
    return m.get('yb') is not None and m.get('ya') is not None


def pick_frame(frames, target, max_gap_min, now):
    """Latest frame at or before target holding >= 1 two-sided strike of the event, within max_gap_min.
    Returns (frame or None, note)."""
    if target > now:
        return None, f'REFUSED: target {iso(target)} is in the future (now {iso(now)}).'
    before = [f for f in frames if f[0] <= target]
    if not before:
        return None, f'REFUSED: no archived frame at or before {iso(target)} (oldest frame retained: ' \
                     f'{iso(frames[0][0]) if frames else "none"}).'
    latest = before[-1]
    notes = []
    for f in reversed(before):
        gap = (target - f[0]) / 60
        if gap > max_gap_min + 1e-9:
            break
        if any(two_sided(m) for m in f[2].values()):
            if f is not latest:
                notes.append(f'latest frame {iso(latest[0])} has no two-sided strike of the event; used the next older.')
            return f, f'frame {iso(f[0])} ({os.path.relpath(f[1], REPO)}), gap {gap:.1f} min before target' + \
                ('' if not notes else '; ' + ' '.join(notes))
    gap = (target - latest[0]) / 60
    if gap > max_gap_min:
        return None, f'REFUSED: latest frame at or before {iso(target)} is {iso(latest[0])}, {gap:.1f} min older ' \
                     f'than the target (> {max_gap_min:.0f} min). The record cannot be reconstructed from the archive.'
    return None, f'REFUSED: no frame within {max_gap_min:.0f} min before {iso(target)} carries a two-sided ' \
                 f'strike of the event (latest frame {iso(latest[0])}).'


LIVE_AFTER_MIN = 15.0   # a live read may be up to 15 min AFTER its target (still >= 45 min before a 13:30Z print)


def live_lad(path):
    with open(path) as f:
        live = json.load(f)
    lad = {}
    for m in live['markets']:
        lad[int(round(float(m['floor']) / 1000))] = dict(m, fee=m.get('fee') or ['k', 1.0, 0])
    return live, lad


def pick_live(path, target, max_gap_min):
    """A live get_event_odds transcription as the record source, if fetched in [T - max_gap, T + 15 min]."""
    live, lad = live_lad(path)
    ts = parse_iso(live['fetched_at'])
    gap = (target - ts) / 60
    if gap > max_gap_min or -gap > LIVE_AFTER_MIN:
        return None, (f'live read {os.path.basename(path)} fetched_at {live["fetched_at"]} is {gap:+.1f} min from the '
                      f'target (allowed: up to {max_gap_min:.0f} min before or {LIVE_AFTER_MIN:.0f} min after): not used.')
    return (ts, path, lad), (f'LIVE get_event_odds read {os.path.relpath(os.path.abspath(path), REPO)}, fetched_at '
                             f'{live["fetched_at"]}, {abs(gap):.1f} min {"before" if gap >= 0 else "after"} the target')


# ---------------------------------------------------------------- ladder (§1 method, via claims_holiday)
def ladder(lad):
    rows = sorted((k, (m['yb'] + m['ya']) / 2) for k, m in lad.items() if two_sided(m))
    out = dict(median=nan, p10=nan, p90=nan, probit_mu=nan, probit_sd=nan, n_fit=0, n=len(rows), rows=rows)
    if len(rows) < 2:
        return out
    try:
        out.update(ch.ladder_stats(rows))
    except ZeroDivisionError:          # fewer than 2 strikes inside (0.03, 0.97): no probit fit; quantiles still valid
        out.update(quantiles(rows))
        out['n_fit'] = sum(1 for _, s in rows if 0.03 < s < 0.97)
    return out


def quantiles(rows):
    """Identical to claims_holiday.ladder_stats' inner q(); used only when the probit fit is undefined."""
    def q(target):
        for (k1, s1), (k2, s2) in zip(rows, rows[1:]):
            if s1 >= target >= s2 and s1 != s2:
                return k1 + (k2 - k1) * (s1 - target) / (s1 - s2) - 0.5
        return nan
    return dict(median=q(0.5), p10=q(0.9), p90=q(0.1))


def surv_at(rows, x):
    """S at the continuous threshold x (thousands) by linear interpolation over (K - 0.5, mid).
    Returns (S or None, text)."""
    pts = [(k - 0.5, s) for k, s in rows]
    if not pts:
        return None, 'no two-sided strikes'
    if x < pts[0][0]:
        return None, f'print below the lowest strike threshold {pts[0][0]:.1f}: S >= {pts[0][1]:.3f}, PIT <= {1 - pts[0][1]:.3f}'
    if x > pts[-1][0]:
        return None, f'print above the highest strike threshold {pts[-1][0]:.1f}: S <= {pts[-1][1]:.3f}, PIT >= {1 - pts[-1][1]:.3f}'
    for (t1, s1), (t2, s2) in zip(pts, pts[1:]):
        if t1 <= x <= t2:
            return s1 + (s2 - s1) * (x - t1) / (t2 - t1), f'interp {t1:.1f}-{t2:.1f}'
    return pts[-1][1], 'last'


def fee_pc(cfg, m, px, maker=False):
    return kfee(cfg, m, px, LOT, maker) / LOT


# ---------------------------------------------------------------- fairs
def history_prior(week):
    hc = ch.holiday_changes()
    xs = [hc[y][week] for y in sorted(hc) if week in hc[y]]
    pct = [(hc[y]['lvl'][week] - hc[y]['lvl'][week - 1]) / hc[y]['lvl'][week - 1] for y in sorted(hc)
           if hc[y]['lvl'].get(week) is not None and hc[y]['lvl'].get(week - 1) is not None]
    return dict(mean=st.mean(xs), sd=st.stdev(xs), n=len(xs), pct_mean=st.mean(pct), pct_sd=st.stdev(pct), n_pct=len(pct))


def build_fairs(a):
    """Returns (fairA (mu, sd, text), fairApct (mu, sd, text) or None)."""
    hp = history_prior(a.week) if a.week is not None else None
    if a.fair:
        mu, sd = parse_fair(a.fair)
        txt = f'N({mu:g}, {sd:g}) as given (--fair)'
    elif a.prior_mean is not None and a.prior_sd is not None:
        if a.last_print is None:
            raise SystemExit('--prior-mean/--prior-sd need --last-print')
        mu = a.last_print + a.prior_mean
        sd = a.prior_sd * math.sqrt(1 + 1 / a.prior_n)
        txt = (f'last print {a.last_print:g} + prior mean {a.prior_mean:+g} = {mu:.1f}; sd {a.prior_sd:g} x '
               f'sqrt(1+1/{a.prior_n}) = {sd:.2f} (§6 generic rule)')
    elif hp is not None and a.last_print is not None:
        mu = a.last_print + hp['mean']
        sd = hp['sd'] * math.sqrt(1 + 1 / hp['n'])
        txt = (f'last print {a.last_print:g} + history mean ΔW+{a.week} {hp["mean"]:+.2f} = {mu:.2f}; sd '
               f'{hp["sd"]:.2f} x sqrt(1+1/{hp["n"]}) = {sd:.2f} (claims_holiday history, n={hp["n"]})')
    else:
        raise SystemExit('give --fair, or --prior-mean/--prior-sd/--last-print, or --week/--last-print')
    apct = None
    if hp is not None and a.last_print is not None:
        mup = a.last_print * (1 + hp['pct_mean'])
        sdp = a.last_print * hp['pct_sd'] * math.sqrt(1 + 1 / hp['n_pct'])
        apct = (mup, sdp, f'last print {a.last_print:g} x (1 {hp["pct_mean"]:+.4f}) = {mup:.2f}; sd {sdp:.2f}'
                + ('' if a.week == 2 else f' (A% is defined in §4 for W+2 only; this is the same formula at W+{a.week})'))
    return (mu, sd, txt), apct


# ---------------------------------------------------------------- record
def record_section(P, label, frame, note, cfg, fairA, apct, all_strikes):
    P(f'### {label}')
    P('')
    P(f'- Frame selection: {note}')
    if frame is None:
        P('')
        return None
    ts, path, lad = frame
    muA, sdA, _ = fairA
    present = sorted(lad)
    missing = [k for k in all_strikes if k not in lad]
    one_sided = [k for k in present if not two_sided(lad[k])]
    P(f'- Strikes in frame: {", ".join(map(str, present)) or "none"}'
      + (f'; **missing from frame: {", ".join(map(str, missing))}** (not recorded by the engine: vol24 = 0 and not '
         f'held/watched; never invented)' if missing else '; none missing')
      + (f'; one-sided (excluded from the ladder fit): {", ".join(map(str, one_sided))}' if one_sided else ''))
    L = ladder(lad)
    sdq = (L['p90'] - L['p10']) / 2.563 if not (math.isnan(L['p90']) or math.isnan(L['p10'])) else nan
    P(f'- Ladder (§1, {L["n"]} two-sided strikes): median **{f1(L["median"])}k**, p10 {f1(L["p10"])}k, p90 {f1(L["p90"])}k'
      f' (implied sd {f1(sdq)}k), probit mu **{f1(L["probit_mu"])}k** sd **{f1(L["probit_sd"])}k** on {L["n_fit"]} strikes'
      + ('. NaN quantile = the target probability lies outside the strikes present.' if any(
          math.isnan(L[x]) for x in ('median', 'p10', 'p90')) else ''))
    P(f'- Fair A N({muA:.2f}, {sdA:.2f}): ladder median minus Fair A mu = {f1(L["median"] - muA)}k'
      + (f'; A% N({apct[0]:.2f}, {apct[1]:.2f})' if apct else ''))
    P('')
    P('| K | YES bid | YES ask | bid size | ask size | vol (life) | vol24 | OI | mid | Fair A | A% | fairA-mid | '
      'YES taker | NO taker | maker YES@bid | maker NO@1-ask |')
    P('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for k in all_strikes:
        m = lad.get(k)
        fa = ch.p_ge(k, muA, sdA)
        fp = ch.p_ge(k, apct[0], apct[1]) if apct else None
        if m is None:
            P(f'| {k} | missing | | | | | | | | {fa:.3f} | {f1(fp, 3)} | | | | | |')
            continue
        yb, ya = m.get('yb'), m.get('ya')
        mid = (yb + ya) / 2 if two_sided(m) else None
        ey = en = my = mn = None
        if ya is not None:
            ey = fa - ya - fee_pc(cfg, m, ya)
            mn = (1 - fa) - (1 - ya) - fee_pc(cfg, m, 1 - ya, maker=True)
        if yb is not None:
            en = (1 - fa) - (1 - yb) - fee_pc(cfg, m, 1 - yb)
            my = fa - yb - fee_pc(cfg, m, yb, maker=True)
        g = lambda x, d=2: '-' if x is None else f'{x:,.{d}f}'
        P(f'| {k} | {g(yb)} | {g(ya)} | {g(m.get("ybs"))} | {g(m.get("yas"))} | {g(m.get("vol"), 0)} | '
          f'{g(m.get("vol24"), 0)} | {g(m.get("oi"), 0)} | {g(mid, 3)} | {fa:.3f} | {f1(fp, 3)} | '
          f'{cents(None if mid is None else fa - mid)} | {cents(ey)} | {cents(en)} | {cents(my)} | {cents(mn)} |')
    fee_field = next(iter(lad.values())).get('fee')
    P('')
    P(f'Fee field in frame: {fee_field}; fees per contract on a {LOT}-lot via engine.fees.fee (taker '
      f'ceil(0.07*M*C*P*(1-P)) to the cent; maker 0 unless the field\'s maker flag is 1).')
    P('')
    return dict(ts=ts, lad=lad, L=L)


def evaluate(P, x, rec1, fairA, apct, a):
    muA, sdA, _ = fairA
    P(f'## After the print: SA advance {x:g}k')
    P('')
    pitA = ch.ncdf((x - muA) / sdA)
    P(f'- PIT under Fair A N({muA:.2f}, {sdA:.2f}): **{pitA:.3f}**'
      + (f'; under A% N({apct[0]:.2f}, {apct[1]:.2f}): {ch.ncdf((x - apct[0]) / apct[1]):.3f}' if apct else ''))
    out = dict(print=x, pit_A=round(pitA, 4))
    if rec1 is None:
        P('- T-1h record refused: no ladder PIT, no Brier comparison, no directional verdict (n=0 for this release).')
        P('')
        out.update(n_strikes=0)
        return out, None
    L = rec1['L']
    S, how = surv_at(L['rows'], x)
    pitL = None if S is None else 1 - S
    P(f'- PIT under the T-1h ladder (linear S, {how}): **{f1(pitL, 3)}**; under the T-1h probit fit '
      f'N({f1(L["probit_mu"])}, {f1(L["probit_sd"])}): '
      f'{f1(ch.ncdf((x - L["probit_mu"]) / L["probit_sd"]) if not math.isnan(L["probit_sd"]) else nan, 3)}')
    below = (not math.isnan(L['median'])) and x < L['median']
    P(f'- Print below the T-1h ladder median ({f1(L["median"])}k)? **{"YES" if below else ("NO" if not math.isnan(L["median"]) else "undefined (median NaN)")}**')
    P('')
    P('| K | outcome (print >= K) | ladder mid | Fair A | A% | Brier ladder | Brier Fair A | Brier A% |')
    P('|---|---|---|---|---|---|---|---|')
    bl = bA = bP = 0.0
    for k, s in L['rows']:
        o = 1.0 if x >= k else 0.0
        fa = ch.p_ge(k, muA, sdA)
        fp = ch.p_ge(k, apct[0], apct[1]) if apct else None
        bl += (s - o) ** 2
        bA += (fa - o) ** 2
        if fp is not None:
            bP += (fp - o) ** 2
        P(f'| {k} | {int(o)} | {s:.3f} | {fa:.3f} | {f1(fp, 3)} | {(s - o) ** 2:.4f} | {(fa - o) ** 2:.4f} | '
          f'{"-" if fp is None else f"{(fp - o) ** 2:.4f}"} |')
    n = len(L['rows'])
    P(f'| **sum ({n} strikes)** | | | | | **{bl:.4f}** | **{bA:.4f}** | {"-" if not apct else f"{bP:.4f}"} |')
    P('')
    P('Brier is summed over the strikes two-sided in the T-1h frame only (a missing strike is scored for nobody).')
    P('')
    out.update(pit_ladder=None if pitL is None else round(pitL, 4), t1_median=round(L['median'], 3),
               below_median=bool(below), n_strikes=n, brier_ladder=round(bl, 6), brier_A=round(bA, 6),
               brier_Apct=None if not apct else round(bP, 6), t1_frame=iso(rec1['ts']))
    return out, L


def kill_section(P, a, ev_out, L1):
    P('## Kill conditions (§6)' + ('  -- MECHANICS TEST: verdicts meaningless, printed only to exercise the code'
                                  if a.mode == 'mechanics' else ''))
    P('')
    if a.week == 2 and L1 is not None and not math.isnan(L1['median']):
        killed = ev_out['print'] >= L1['median']
        P(f'- **W+2 directional: {"KILLED" if killed else "SURVIVES"}** (print {ev_out["print"]:g}k '
          f'{">=" if killed else "<"} T-1h ladder median {L1["median"]:.1f}k).')
    elif a.week == 2:
        P('- **W+2 directional: NOT EVALUABLE** (no T-1h ladder median).')
    else:
        P(f'- W+2 directional: not applicable (this release is {"W+" + str(a.week) if a.week is not None else "of unstated week"}).'
          + (f' For the record: print {ev_out["print"]:g}k vs T-1h median {L1["median"]:.1f}k.' if L1 is not None and not math.isnan(L1['median']) else ''))
    tally = {}
    if a.tally and os.path.exists(a.tally):
        with open(a.tally) as f:
            tally = json.load(f)
    entry = dict(ev_out, week=a.week, mode=a.mode, logged_at=iso(a.now_ts))
    if ev_out.get('n_strikes'):
        tally[a.event] = entry
        if a.tally and a.mode == 'record':
            with open(a.tally, 'w') as f:
                json.dump(tally, f, indent=1, sort_keys=True)
                f.write('\n')
    if a.mode == 'record':
        real = {k: v for k, v in tally.items() if v.get('mode') == 'record' and v.get('n_strikes')}
    else:                              # a mechanics/preview run never mixes with the real tally
        real = {a.event: entry} if ev_out.get('n_strikes') else {}
    sl = sum(v['brier_ladder'] for v in real.values())
    sA = sum(v['brier_A'] for v in real.values())
    src = (f'tally file {a.tally}' + (' (updated)' if a.mode == 'record' and ev_out.get('n_strikes') else ' (not written: '
           + ('mode ' + a.mode if a.mode != 'record' else 'no scored strikes') + ')')) if a.tally else 'no --tally: this release only'
    P(f'- Calendar-fair running Brier ({src}):')
    P('')
    P('| release | week | print | strikes | Brier ladder | Brier Fair A | Brier A% |')
    P('|---|---|---|---|---|---|---|')
    for k in sorted(real, key=lambda e: real[e].get('t1_frame') or ''):
        v = real[k]
        P(f'| {k} | {v.get("week")} | {v["print"]:g} | {v["n_strikes"]} | {v["brier_ladder"]:.4f} | {v["brier_A"]:.4f} | '
          f'{"-" if v.get("brier_Apct") is None else format(v["brier_Apct"], ".4f")} |')
    P(f'| **total** | | | | **{sl:.4f}** | **{sA:.4f}** | |')
    P('')
    if not real:
        P('- **Calendar fair: no scored release yet (n=0).**')
    elif len(real) >= KILL_RELEASES:
        P(f'- **Calendar fair: {"KILLED" if sA > sl else "SURVIVES"}** over {len(real)} releases (Fair A {sA:.4f} '
          f'{">" if sA > sl else "<="} ladder {sl:.4f}).')
    else:
        P(f'- **Calendar fair: PENDING** ({len(real)}/{KILL_RELEASES} releases; so far Fair A {sA:.4f} vs ladder {sl:.4f}, '
          f'{"Fair A worse" if sA > sl else "Fair A not worse"}).')
    P('')


def crosscheck(P, path, frame, cfg):
    live, _ = live_lad(path)
    ts, fpath, lad = frame
    P(f'## Cross-check: archived frame {iso(ts)} vs live get_event_odds (fetched_at {live["fetched_at"]})')
    P('')
    P(f'Live data: `{os.path.relpath(path, REPO)}` (transcribed from the public connector). Fields compared: yb, ya, '
      'ybs, yas, vol, vol24, oi.')
    P('')
    P('| K | frame yb/ya | live yb/ya | frame sizes | live sizes | frame vol/vol24/OI | live vol/vol24/OI | match |')
    P('|---|---|---|---|---|---|---|---|')
    nm = 0
    lk = {int(round(float(m['floor']) / 1000)): m for m in live['markets']}
    for k in sorted(set(lk) | set(lad)):
        fm, lm = lad.get(k), lk.get(k)
        g = lambda m, key, d=2: '-' if m is None or m.get(key) is None else f'{m[key]:,.{d}f}'
        if fm is None or lm is None:
            nm += 1
            P(f'| {k} | {"missing" if fm is None else g(fm, "yb") + "/" + g(fm, "ya")} | '
              f'{"missing" if lm is None else g(lm, "yb") + "/" + g(lm, "ya")} | | | | | '
              f'**NO** ({"not in frame" if fm is None else "not live"}) |')
            continue
        diffs = [key for key in ('yb', 'ya', 'ybs', 'yas', 'vol', 'vol24', 'oi')
                 if (fm.get(key) is None) != (lm.get(key) is None)
                 or (fm.get(key) is not None and abs(fm[key] - lm[key]) > 1e-6)]
        nm += bool(diffs)
        P(f'| {k} | {g(fm, "yb")}/{g(fm, "ya")} | {g(lm, "yb")}/{g(lm, "ya")} | {g(fm, "ybs", 2)}/{g(fm, "yas", 2)} | '
          f'{g(lm, "ybs", 2)}/{g(lm, "yas", 2)} | {g(fm, "vol")}/{g(fm, "vol24")}/{g(fm, "oi")} | '
          f'{g(lm, "vol")}/{g(lm, "vol24")}/{g(lm, "oi")} | {"yes" if not diffs else "**NO**: " + ", ".join(diffs)} |')
    P('')
    P(f'{nm} strike(s) differ or are missing on one side. The frame is {((parse_iso(live["fetched_at"]) - ts) / 60):.1f} '
      'min older than the live read, so small size changes are expected; a missing strike is the vol24 filter.')
    P('')
    Llive = ladder({k: dict(yb=m['yb'], ya=m['ya']) for k, m in lk.items()})
    P(f'Live ladder (all {Llive["n"]} two-sided live strikes): median {f1(Llive["median"])}k, p10 {f1(Llive["p10"])}k, '
      f'p90 {f1(Llive["p90"])}k, probit mu {f1(Llive["probit_mu"])}k sd {f1(Llive["probit_sd"])}k on {Llive["n_fit"]}.')
    P('')
    return Llive


def main(argv=None):
    ap = argparse.ArgumentParser(description='Jobless-claims shadow log (§6). Paper only, read-only on data/.')
    ap.add_argument('--event', required=True)
    ap.add_argument('--week', type=int, help='Thanksgiving-aligned week k of this release (W+k); 2 = Dec 17, 2026')
    ap.add_argument('--fair')
    ap.add_argument('--prior-mean', type=float)
    ap.add_argument('--prior-sd', type=float)
    ap.add_argument('--prior-n', type=int, default=9)
    ap.add_argument('--last-print', type=float)
    ap.add_argument('--t24')
    ap.add_argument('--t1')
    ap.add_argument('--print', dest='print_', type=float)
    ap.add_argument('--mode', choices=('record', 'mechanics', 'preview'), default='record')
    ap.add_argument('--crosscheck')
    ap.add_argument('--t24-live', help='JSON transcription of a live get_event_odds read taken for T-24h (preferred '
                    'over the archive when given: it has the quiet strikes the archive drops)')
    ap.add_argument('--t1-live', help='same, for T-1h')
    ap.add_argument('--tally')
    ap.add_argument('--out')
    ap.add_argument('--snaps-dir', default=os.path.join(REPO, 'data', 'snaps'))
    ap.add_argument('--config', default=os.path.join(REPO, 'config', 'fund.json'))
    ap.add_argument('--rules', default=os.path.join(REPO, 'data', 'meta', 'rules.json'))
    ap.add_argument('--max-gap-min', type=float, default=60.0)
    ap.add_argument('--now', help='ISO UTC; default the wall clock (tests only)')
    a = ap.parse_args(argv)
    a.now_ts = parse_iso(a.now) if a.now else datetime.now(UTC).timestamp()
    if a.mode != 'preview' and not (a.t24 or a.t1):
        ap.error('--t24 and/or --t1 are required unless --mode preview')
    try:
        cfg = json.load(open(a.config))
    except (OSError, ValueError):
        cfg = {}
    fairA, apct = build_fairs(a)
    frames = load_frames(a.snaps_dir, a.event)
    try:
        rules = json.load(open(a.rules))
    except (OSError, ValueError):
        rules = {}
    pre = f'K:{a.event}-'
    rule_strikes = {int(round(int(k[len(pre):]) / 1000)) for k in rules if k.startswith(pre) and k[len(pre):].isdigit()}
    live_strikes = set()
    for lj in (a.t24_live, a.t1_live, a.crosscheck):
        if lj and os.path.exists(lj):
            live_strikes |= set(live_lad(lj)[1])
    all_strikes = sorted({k for _, _, lad in frames for k in lad} | rule_strikes | live_strikes)

    L = []
    P = L.append
    P(f'# Claims shadow log: {a.event}' + {'record': '', 'mechanics': ' -- MECHANICS TEST', 'preview': ' -- LIVE PREVIEW'}[a.mode])
    P('')
    if a.mode == 'mechanics':
        P('> **MECHANICS TEST, NOT EVIDENCE.** A past release, run only to exercise the code path. It is not a W+2 week; '
          'its kill verdicts are meaningless and it is never written to the tally.')
        P('')
    if a.mode == 'preview':
        P('> **LIVE PREVIEW, NOT THE T-24h OR T-1h RECORD.** Latest archived frame at run time; never written to the tally.')
        P('')
    P(f'Run {iso(a.now_ts)} (paper only, read-only on data/). Command: `python3 pods/P5/research/claims_shadow_log.py '
      + shlex.join(argv if argv is not None else sys.argv[1:]) + '`')
    P('')
    days = sorted(os.path.basename(d) for d in glob.glob(os.path.join(a.snaps_dir, '*')) if os.path.isdir(d))
    with_ev = [f for f in frames if f[2]]
    P(f'- Archive: {len(frames)} frames in {", ".join(days) or "none"}; {len(with_ev)} carry the event'
      + (f' ({iso(with_ev[0][0])} .. {iso(with_ev[-1][0])})' if with_ev else '') + '.')
    P(f'- Strikes known for the event (frames + rules.json + live reads): {", ".join(map(str, all_strikes)) or "none"}.')
    P(f'- Fair A: {fairA[2]}.')
    P(f'- Fair A%: {apct[2]}.' if apct else '- Fair A%: not computed (needs --week and --last-print).')
    P('')

    rec1 = None
    if a.mode == 'preview':
        cand = [f for f in frames if any(two_sided(m) for m in f[2].values())]
        fr = cand[-1] if cand else None
        note = (f'LATEST archived frame {iso(fr[0])} ({os.path.relpath(fr[1], REPO)}), {(a.now_ts - fr[0]) / 60:.1f} min '
                'before the run') if fr else 'no archived frame carries the event (n=0)'
        P('## Live preview')
        P('')
        recp = record_section(P, 'Latest frame', fr, note, cfg, fairA, apct, all_strikes)
        if a.crosscheck and recp:
            crosscheck(P, a.crosscheck, fr, cfg)
    else:
        P('## Records')
        P('')
        for label, t in (('T-24h', a.t24), ('T-1h', a.t1)):
            if not t:
                continue
            tt = parse_iso(t)
            lj = a.t24_live if label == 'T-24h' else a.t1_live
            if lj:
                fr, note = pick_live(lj, tt, a.max_gap_min)
                if fr is None:
                    fb, fnote = pick_frame(frames, tt, a.max_gap_min, a.now_ts)
                    fr, note = fb, note + ' Fell back to the archive: ' + fnote
            else:
                fr, note = pick_frame(frames, tt, a.max_gap_min, a.now_ts)
            r = record_section(P, f'{label} (target {iso(tt)})', fr, note, cfg, fairA, apct, all_strikes)
            if label == 'T-1h':
                rec1 = r
        if a.print_ is not None:
            if not a.t1:
                P('`--print` given without `--t1`: evaluation needs the T-1h record.')
            ev_out, L1 = evaluate(P, a.print_, rec1, fairA, apct, a)
            kill_section(P, a, ev_out, L1)
        else:
            P('## After the print')
            P('')
            P('No `--print` given: PIT, Brier and kill verdicts are not computed in this run.')
            P('')
    out = '\n'.join(L) + '\n'
    if a.out:
        with open(a.out, 'w') as f:
            f.write(out)
    else:
        sys.stdout.write(out)
    return out


if __name__ == '__main__':
    main()
