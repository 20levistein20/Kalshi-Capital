"""SPREADMR-211 FROZEN FORWARD SCORER (desk P4, paper only, read-only, stdlib). Run from the repo root:
    python3 -I -W ignore research/notes/p4-fwd-211-2026-12-25.py                # forward test: KXAAAGASD / KXDIESELD events dated 2026-12-25 or later
    python3 -I -W ignore research/notes/p4-fwd-211-2026-12-25.py --in-sample    # events 2026-12-21..23 + reproduction check vs spreadmr-211-rule-replay.py
Writes nothing. Reads: data/snaps/*/*.json.gz, data/meta/settle_values.json, data/meta/settled.json, the frozen scripts,
research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv.

THE RULE IS NOT RE-WRITTEN HERE. `fit`, `evdate`, `N`, `MON`, `SER` are exec'd from the frozen
research/notes/spreadmr-211-listing-convergence.py (text before its `fs=sorted(glob.glob` line) and `fee` from the line
`def fee(` of research/notes/spreadmr-211-rule-replay.py; the md5 of both frozen files is printed in the header.
Frozen rule (research/ideas/SPREADMR-211.md): first frame of a daily event with lead >= 12 h (close - frame ts) that has a daily
fit (>=3 two-sided rungs, spread <= 0.04, mid in (0.04, 0.96)) AND a fit of the nearest next weekly (date > event date, close > ts);
frames before 09:30Z of the day before the event are never used;  S0 = last print dated before the event date;  n = days from S0's date
to the weekly's date;  Wint = S0 + (cW - S0)/n;  gap = Wint - cD (cents);  fire iff |gap| >= 0.30c;  rung = two-sided rung (yb, ya both
present, strike floor present) whose mid is nearest 0.5 (first in snapshot order on ties);  gap > 0: buy YES at ya; gap < 0: buy NO at 1 - yb;
C = 25, taker fee ceil(0.07*C*p*(1-p)) rounded up to the cent on the lot, hold to settlement.  Placebo: same rung and fee, side from
sign(S0 - cD) (a zero goes to NO, as in the frozen replay).

CHANGES IN THIS COPY (only these):
 (a) the frozen listing-convergence rows loop drops every frame of an event whose OWN print is already in the CSV (`d in P and prev in P`), which
     would make every forward event invisible; here the decision frame is found WITHOUT needing the event's print, by an online scan
     (frames in time order; an event is decided at its first qualifying frame and later frames are not looked at for the decision);
 (b) prints dated after 12-23 come from the ledger: bracket (lo, hi] from data/meta/settled.json rung results exactly as build_series.py does
     (lo = largest strike with YES, hi = smallest strike with NO), binned mid used for S0 (as the frozen CSV mid); the exact print v of
     data/meta/settle_values.json decides the outcome (v > strike) and is cross-checked against the binned mid and the settled rung;
 (c) the frozen scripts' event-date parsing already handles year ends and January (evdate parses yy MON dd); nothing hard-coded to December was
     found in the rule itself; only the CSV path (history to 12-23) and the e[-5:] event label are replaced by ledger lookups / full event ids."""
import sys, os, re, gzip, glob, json, math, hashlib, csv, datetime, io, contextlib, collections, statistics

IN_SAMPLE = '--in-sample' in sys.argv
FROZEN_C = 'research/notes/spreadmr-211-listing-convergence.py'
FROZEN_R = 'research/notes/spreadmr-211-rule-replay.py'
FWD_START = datetime.date(2026, 12, 25)
INS_START, INS_END = datetime.date(2026, 12, 21), datetime.date(2026, 12, 23)
THR = 0.30; LEAD_MIN = 12.0; C = 25

def md5(p): return hashlib.md5(open(p, 'rb').read()).hexdigest()

# ---- import the frozen rule ----------------------------------------------------------------------------------------------------------
src_c = open(FROZEN_C).read()
MARK = 'fs=sorted(glob.glob'
assert MARK in src_c, 'frozen listing-convergence.py changed shape'
ns = {}; exec(compile(src_c.split(MARK)[0], 'frozen-conv-prefix', 'exec'), ns)          # defines load, PR, SER, fit, MON, evdate, N
fit, evdate, SER = ns['fit'], ns['evdate'], ns['SER']
src_r = open(FROZEN_R).read()
fee_line = [l for l in src_r.splitlines() if l.startswith('def fee(')]
assert len(fee_line) == 1, 'frozen fee line not found'
ns2 = {'math': math}; exec(fee_line[0], ns2); fee = ns2['fee']
SERIES = {'gas': 'KXAAAGASD', 'diesel': 'KXDIESELD'}
def utc(ts): return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
def iso(ts): return utc(ts).strftime('%Y-%m-%dT%H:%M:%SZ')

# ---- ledger --------------------------------------------------------------------------------------------------------------------------
SV = json.load(open('data/meta/settle_values.json'))
ST = json.load(open('data/meta/settled.json'))
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt')); frames.append((d['ts'], f, d))
frames.sort(key=lambda t: t[0])
LAST_TS = frames[-1][0]

# ---- prints (cents): frozen CSV where it exists, else the ledger bracket ---------------------------------------------------------------
def ledger_bracket(fu, date):
    """(lo, hi) dollars from settled.json rung results, or None."""
    pre = evkey(fu, date)
    ys, ns_ = [], []
    for k, v in ST.items():
        if not k.startswith(pre + '-'): continue
        s = k[len(pre) + 1:].lstrip('T')
        try: x = float(s)
        except ValueError: continue
        (ys if v[0] >= 0.5 else ns_).append(x)
    if not ys or not ns_: return None
    lo, hi = max(ys), min(ns_)
    return (lo, hi) if lo < hi else None
def evkey(fu, date): return 'K:%s-%s%s%s' % (SERIES[fu], date.strftime('%y'), date.strftime('%b').upper(), date.strftime('%d'))
def vbin(v):
    hi = math.ceil(round(v * 200, 6)) / 200.0; return hi - 0.005, hi
def print_cents(fu, date):
    """(binned mid in cents, source) or (None, why). CSV (frozen) first, then ledger bracket, then bin of the exact v."""
    P = ns['PR'][fu]
    if date in P: return P[date], 'frozen-csv'
    br = ledger_bracket(fu, date); v = SV.get(evkey(fu, date), {}).get('v')
    if br and abs((br[1] - br[0]) - 0.005) < 1e-6: return (br[0] + br[1]) / 2 * 100, 'settled.json bracket'
    if v is not None: lo, hi = vbin(v); return (lo + hi) / 2 * 100, 'bin of v (settled.json bracket %s)' % ('missing' if br is None else 'not 0.5c wide')
    return None, 'no print in the ledger'
def v_cents(fu, date):
    r = SV.get(evkey(fu, date)); return None if r is None else r['v'] * 100

# ---- the online scan (no look-ahead): decision uses the frame itself + prints dated before the event date ---------------------------------
def events_of(d):
    by = {}
    for m in d['markets']:
        for fu, (sd, sw) in SER.items():
            if m['series'] in (sd, sw) and m.get('strike') and m['strike'].get('floor') is not None:
                k = (fu, m['series'], m['event'])
                if k not in by: by[k] = [[], m['close']]
                by[k][0].append((m['strike']['floor'], m.get('yb'), m.get('ya')))
    return by
def in_scope(date):
    return (INS_START <= date <= INS_END) if IN_SAMPLE else (date >= FWD_START)

decided = {}      # (fu, event) -> decision dict
seen = collections.OrderedDict()   # (fu, event) -> dict(first_ts, close, frames_ge12 list of diagnostics)
for ts, f, d in frames:
    by = events_of(d)
    mk = None
    for (fu, ser, e), (rg, close) in by.items():
        if ser != SERIES[fu]: continue
        date = evdate(e)
        if not in_scope(date): continue
        key = (fu, e)
        info = seen.setdefault(key, dict(first_ts=ts, close=close, diag=[], date=date))
        prev = date - datetime.timedelta(1)
        if utc(ts) < datetime.datetime.combine(prev, datetime.time(9, 30), datetime.timezone.utc): continue   # frozen: d-1 print not yet public
        lead = (close - ts) / 3600
        if lead < LEAD_MIN or key in decided: continue
        r = fit(rg)
        best = None
        for (f3, s3, e3), (rg3, c3) in by.items():
            if f3 == fu and s3 == SER[fu][1] and evdate(e3) > date and c3 > ts:
                if best is None or evdate(e3) < evdate(best[0]): best = (e3, rg3)
        wr = fit(best[1]) if best else None
        nd = sum(1 for k, b, a in rg if b is not None and a is not None and a - b <= 0.04 and 0.04 < (b + a) / 2 < 0.96)
        nw = sum(1 for k, b, a in best[1] if b is not None and a is not None and a - b <= 0.04 and 0.04 < (b + a) / 2 < 0.96) if best else 0
        info['diag'].append((ts, lead, nd, nw, best[0] if best else None))
        if not r or not wr: continue
        decided[key] = dict(fu=fu, e=e, date=date, ts=ts, lead=lead, cD=r[0], cW=wr[0], wev=best[0], wdate=evdate(best[0]),
                            frame_idx=f, markets=[m for m in d['markets'] if m['series'] == SERIES[fu] and m['event'] == e])

# ---- build decisions -----------------------------------------------------------------------------------------------------------------
def rung_of(dec):
    rg = [m for m in dec['markets'] if m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None]
    return min(rg, key=lambda m: abs((m['yb'] + m['ya']) / 2 - 0.5)) if rg else None
def resolve(dec):
    """Fill S0, Wint, gap, fire, rung, side, price. S0 may be missing (PENDING_S0)."""
    date = dec['date']; prev = date - datetime.timedelta(1)
    s0, s0src = print_cents(dec['fu'], prev)
    dec['S0'] = s0; dec['S0src'] = s0src
    sv = SV.get(evkey(dec['fu'], prev)); dec['S0_ledger_ts'] = sv['ts'] if sv else None
    dec['n'] = (dec['wdate'] - prev).days
    if s0 is None: dec['gap'] = None; dec['fire'] = None; return dec
    dec['Wint'] = s0 + (dec['cW'] - s0) / dec['n']; dec['gap'] = dec['Wint'] - dec['cD']
    dec['fire'] = abs(dec['gap']) >= THR
    m = rung_of(dec); dec['rung'] = m
    if m is None: dec['fire'] = None; return dec
    dec['k'] = m['strike']['floor'] * 100
    if dec['gap'] > 0: dec['side'] = 'YES'; dec['px'] = m['ya']; dec['size'] = m['yas']
    else: dec['side'] = 'NO'; dec['px'] = 1 - m['yb']; dec['size'] = m['ybs']
    # diagnostic only (NOT the frozen rule): same gap with S0 replaced by the d-2 print
    s2, _ = print_cents(dec['fu'], prev - datetime.timedelta(1))
    if s2 is not None:
        w2 = s2 + (dec['cW'] - s2) / (dec['n'] + 1); dec['gap_d2'] = w2 - dec['cD']
    else: dec['gap_d2'] = None
    return dec
def settle(dec):
    """Outcome fields if the event's print is in settle_values.json, else dec['settled']=False."""
    sv = SV.get(evkey(dec['fu'], dec['date']))
    if sv is None: dec['settled'] = False; return
    dec['settled'] = True; dec['v'] = sv['v']; dec['settle_ts'] = sv['ts']
    out = 1.0 if round(sv['v'] * 1e4) > round(dec['k'] * 100) else 0.0     # YES iff print > strike
    pr_bin, _ = print_cents(dec['fu'], dec['date'])
    dec['out_chk'] = (1.0 if pr_bin > dec['k'] else 0.0) if pr_bin is not None else None
    sid = '%s-%s' % (dec['e'], ('%.4f' % (dec['k'] / 100)) if dec['fu'] == 'gas' else 'T%.3f' % (dec['k'] / 100))
    rr = ST.get(sid); dec['out_settled_json'] = None if rr is None else rr[0]
    dec['out'] = out
    if dec['side'] == 'YES': dec['pnl'] = out - dec['px'] - fee(dec['px'])
    else: dec['pnl'] = (1 - out) - dec['px'] - fee(dec['px'])
    plac = 'YES' if (dec['S0'] - dec['cD']) > 0 else 'NO'
    dec['plac_side'] = plac
    if plac == 'YES': dec['pnl_plac'] = out - dec['rung']['ya'] - fee(dec['rung']['ya'])
    else: dec['pnl_plac'] = (1 - out) - (1 - dec['rung']['yb']) - fee(1 - dec['rung']['yb'])
    dec['hit'] = (dec['side'] == 'YES') == (out == 1.0)
    dec['plac_hit'] = (plac == 'YES') == (out == 1.0)
    dec['sign_hit'] = ((dec['gap'] > 0) == (round(sv['v'] * 1e4) > round(dec['cD'] * 100)))   # secondary: print on the Wint side of cD

# ---- report --------------------------------------------------------------------------------------------------------------------------
print('SPREADMR-211 FROZEN FORWARD SCORER  mode=%s  (paper only; measurement; NOT an edge claim)' % ('IN-SAMPLE verification (12-21..12-23, does NOT count toward the forward test)' if IN_SAMPLE else 'FORWARD (events dated 2026-12-25 or later)'))
print('frozen files md5: %s %s | %s %s' % (FROZEN_C, md5(FROZEN_C), FROZEN_R, md5(FROZEN_R)))
print('rule constants: lead>=%.0fh  |gap|>=%.2fc  C=%d  taker fee ceil(0.07*C*p*(1-p)) on the lot' % (LEAD_MIN, THR, C))
print('ledger: %d frames, first %s, last %s;  settle_values.json holds %d events' % (len(frames), iso(frames[0][0]), iso(LAST_TS), len(SV)))
# fee self-check against the closed form (engine/fees.py formula, restated)
for p in (0.46, 0.5, 0.61, 0.62):
    assert abs(fee(p) * C - math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100) < 1e-12
print('fee check: frozen fee(0.50) = %.4f $/contract (lot of %d = $%.2f)' % (fee(0.5), C, fee(0.5) * C))

keys = sorted(seen, key=lambda k: (seen[k]['date'], k[0]))
decs = []
print('\n== PRE-PRINT DECISIONS (each uses only the decision frame and prints dated before the event date) ==')
for key in keys:
    fu, e = key; info = seen[key]; date = info['date']
    label = '%-6s %s' % (fu, e[2:])
    if key in decided:
        dec = resolve(decided[key]); decs.append(dec)
        s0age = ''
        if dec['S0_ledger_ts'] is not None:
            late = dec['S0_ledger_ts'] - dec['ts']
            s0age = ' | S0 ledger-known at %s (%s the frame by %.1f h; AAA publication time unverified)' % (iso(dec['S0_ledger_ts']), 'AFTER' if late > 0 else 'before', abs(late) / 3600)
        if dec['S0'] is None:
            print('%s frame %s lead %.2fh cD %.2f cW %.2f (%s, n=%d d) -> DECISION PENDING_S0: print dated %s not in the ledger yet (%s); the decision frame does not depend on S0'
                  % (label, iso(dec['ts']), dec['lead'], dec['cD'], dec['cW'], dec['wev'][2:], dec['n'], (date - datetime.timedelta(1)).isoformat(), dec['S0src']))
            continue
        m = dec['rung']
        if m is None: print('%s frame %s: no two-sided rung' % (label, iso(dec['ts']))); continue
        base = '%s frame %s lead %.2fh S0 %.2f cD %.2f cW %.2f (%s) n=%d Wint %.2f gap %+.2fc' % (label, iso(dec['ts']), dec['lead'], dec['S0'], dec['cD'], dec['cW'], dec['wev'][2:], dec['n'], dec['Wint'], dec['gap'])
        if dec['fire']:
            print(base + ' -> FIRED rung %.4f bid/ask %.2f/%.2f side %s price %.2f touch size %d%s' % (dec['k'] / 100, m['yb'], m['ya'], dec['side'], dec['px'], dec['size'], s0age))
        else:
            print(base + ' -> NOT FIRED (|gap| < 0.30c); nearest-mid rung would be %.4f bid/ask %.2f/%.2f%s' % (dec['k'] / 100, m['yb'], m['ya'], s0age))
        if dec.get('gap_d2') is not None:
            print('        diagnostic (not the rule): with S0 = d-2 print gap %+.2fc (%s; same side as the rule: %s)' % (dec['gap_d2'], 'would fire' if abs(dec['gap_d2']) >= THR else 'would not fire', 'yes' if (dec['gap_d2'] > 0) == (dec['gap'] > 0) else 'NO'))
    else:
        dg = info['diag']
        window_end = info['close'] - LEAD_MIN * 3600
        if not dg:
            if LAST_TS < window_end:
                print('%s listed (first ledger frame %s), NO DECISION YET: no frame with lead >= 12 h at or after 09:30Z of d-1 exists in the ledger; the lead>=12 window closes at %s (ledger last frame %s)' % (label, iso(info['first_ts']), iso(window_end), iso(LAST_TS)))
            else:
                print('%s NO DECISION, window closed (%s) with no frame at lead >= 12 h in the ledger' % (label, iso(window_end)))
            continue
        mx = max(max(a, b) for _, _, a, b, _ in dg); mxd = max(a for _, _, a, b, _ in dg); mxw = max(b for _, _, a, b, _ in dg)
        if LAST_TS < window_end:
            print('%s NO DECISION YET: %d frame(s) with lead >= 12 h so far (%s..%s), none with a daily fit (>=3 tight two-sided rungs) AND a next-weekly fit; max rungs daily %d weekly %d; window stays open until %s (ledger last frame %s)'
                  % (label, len(dg), iso(dg[0][0]), iso(dg[-1][0]), mxd, mxw, iso(window_end), iso(LAST_TS)))
        else:
            print('%s NO QUALIFYING FRAME (coverage miss, counts as not fired): %d frames with lead >= 12 h (%s..%s, lead %.1f..%.1f h), none with daily fit AND weekly fit; max rungs daily %d weekly %d'
                  % (label, len(dg), iso(dg[0][0]), iso(dg[-1][0]), dg[0][1], dg[-1][1], mxd, mxw))
        print('        per-frame (ts lead daily-rungs weekly-rungs weekly): ' + '; '.join('%s %.1fh %d/%d %s' % (iso(t)[11:16], l, a, b, (w or '-')[2:]) for t, l, a, b, w in dg))

print('\n== OUTCOMES (settled events only; net = cents per contract after the frozen fee, at the touch) ==')
fired = [d for d in decs if d.get('fire')]
for dec in fired:
    settle(dec)
    label = '%-6s %s' % (dec['fu'], dec['e'][2:])
    if not dec['settled']:
        print('%s PENDING (print not in settle_values.json at ledger frame %s)' % (label, iso(LAST_TS))); continue
    chk = []
    if dec['out_chk'] is not None and dec['out_chk'] != dec['out']: chk.append('OUTCOME CHECK MISMATCH vs binned print')
    if dec['out_settled_json'] is not None and dec['out_settled_json'] != dec['out']: chk.append('OUTCOME CHECK MISMATCH vs settled.json rung')
    print('%s print v=%.4f (settled %s) rung %.4f outcome(print>k)=%d side %s px %.2f -> net %+.1fc | placebo(S0-cD) side %s net %+.1fc%s'
          % (label, dec['v'], iso(dec['settle_ts']), dec['k'] / 100, dec['out'], dec['side'], dec['px'], 100 * dec['pnl'], dec['plac_side'], 100 * dec['pnl_plac'], ('  ' + '; '.join(chk)) if chk else ''))
for dec in decs:
    if dec.get('fire') is False:
        sv = SV.get(evkey(dec['fu'], dec['date']))
        print('%-6s %s not fired (gap %+.2fc): %s' % (dec['fu'], dec['e'][2:], dec['gap'], 'print %.4f' % sv['v'] if sv else 'PENDING (no print yet; nothing to score)'))
for dec in decs:
    if dec.get('fire') is None: print('%-6s %s PENDING_S0 (no decision computable yet)' % (dec['fu'], dec['e'][2:]))
for key in keys:
    if key in decided: continue
    fu, e = key; date = seen[key]['date']; sv = SV.get(evkey(fu, date)); s0v = SV.get(evkey(fu, date - datetime.timedelta(1)))
    print('%-6s %s no decision frame, nothing to score: event print %s | S0 print dated %s %s' % (fu, e[2:], ('v=%.4f (settled %s)' % (sv['v'], iso(sv['ts']))) if sv else 'PENDING (not in settle_values.json)',
          (date - datetime.timedelta(1)).isoformat(), ('in ledger (v=%.4f)' % s0v['v']) if s0v else 'NOT in the ledger yet (a decision for this event cannot be computed until it is)'))

# ---- running ledger line ------------------------------------------------------------------------------------------------------------
sett = [d for d in fired if d['settled']]; pend = [d for d in fired if not d['settled']]
n_ev = len(keys)
print('\n== RUNNING LEDGER vs the pre-declared kill condition (%s) ==' % ('IN-SAMPLE, not forward' if IN_SAMPLE else 'forward'))
print('events seen %d | decision frame found %d (fired %d, not fired %d, pending S0 %d) | no qualifying frame / not yet %d'
      % (n_ev, len(decs), len(fired), sum(1 for d in decs if d.get('fire') is False), sum(1 for d in decs if d.get('fire') is None), n_ev - len(decs)))
if sett:
    hits = sum(d['hit'] for d in sett); mn = 100 * sum(d['pnl'] for d in sett) / len(sett); ph = sum(d['plac_hit'] for d in sett)
    pm = 100 * sum(d['pnl_plac'] for d in sett) / len(sett); sh = sum(d['sign_hit'] for d in sett)
    clusters = len({d['date'] for d in sett})
    print('LEDGER fired trades %d (settled %d, pending %d) | rung-side hits %d/%d | mean net %+.1fc/contract | placebo hits %d/%d (mean %+.1fc) | rule minus placebo hits %+d | print-vs-cD sign hits %d/%d | day-clusters %d'
          % (len(fired), len(sett), len(pend), hits, len(sett), mn, ph, len(sett), pm, hits - ph, sh, len(sett), clusters))
else:
    print('LEDGER fired trades %d (settled 0, pending %d) | rung-side hits 0/0 | mean net n/a | placebo hits 0/0 | day-clusters 0' % (len(fired), len(pend)))
print('kill condition: evaluate at the 20th fired trade or 2027-01-31; KILL if hits <= 12/20, or mean net < +3c, or rule - placebo < 2 hits; closed for coverage if < 12 fired by 2027-01-31. n = %d of 20: NO VERDICT, and n < 20 proves nothing.' % len(fired))

# ---- in-sample: reproduction check against the frozen replay ----------------------------------------------------------------------------
if IN_SAMPLE:
    print('\n== REPRODUCTION of spreadmr-211-rule-replay.py ==')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): exec(compile(src_r, 'frozen-replay', 'exec'), {'__name__': 'frozen'})
    ref = {}
    for ln in buf.getvalue().splitlines():
        mm = re.match(r'(gas|diesel) (DEC\d\d) touch size (\d+) contracts; lead ([\d.]+)h gap ([+-][\d.]+)c rung ([\d.]+) bid/ask ([\d.]+)/([\d.]+) side (YES|NO) px ([\d.]+) outcome\(print>k\)=(\d)\s+net ([+-][\d.]+)c/contract', ln)
        if mm: ref[(mm[1], mm[2])] = dict(size=int(mm[3]), lead=float(mm[4]), gap=float(mm[5]), rung=float(mm[6]), side=mm[9], px=float(mm[10]), out=int(mm[11]), net=float(mm[12]))
        mn_ = re.match(r'(gas|diesel) (DEC\d\d) gap ([+-][\d.]+) c: rule does not fire', ln)
        if mn_: ref[(mn_[1], mn_[2])] = dict(nofire=True, gap=float(mn_[3]))
    mine = {}
    for d in decs:
        k = (d['fu'], d['e'][-5:])
        if d.get('fire'): mine[k] = dict(size=int(d['size']), lead=round(d['lead'], 1), gap=round(d['gap'], 2), rung=round(d['k'] / 100, 3), side=d['side'], px=round(d['px'], 2), out=int(d['out']) if 'out' in d else None, net=round(100 * d['pnl'], 1) if 'pnl' in d else None)
        elif d.get('fire') is False: mine[k] = dict(nofire=True, gap=round(d['gap'], 2))
    ok = True
    for k in sorted(set(ref) | set(mine)):
        a, b = ref.get(k), mine.get(k)
        same = a is not None and b is not None and all((abs(a[f] - b[f]) < 0.051 if isinstance(a[f], float) and b[f] is not None else a[f] == b[f]) for f in a if f in b) and set(a) == set(b)
        ok &= same
        print('  %-7s %-6s frozen: %s | this scorer: %s | %s' % (k[0], k[1], a, b, 'MATCH' if same else 'DIFFERENT'))
    print('  frozen replay trades %d | this scorer fired %d | verdict: %s' % (sum(1 for v in ref.values() if 'nofire' not in v), len(fired), 'REPRODUCED (same events, sides, rungs, prices, sizes and net)' if ok else 'DIFFERENCES FOUND (see lines above)'))
    for fn, nm in (('weekly term-structure sign (the rule)', lambda d: d['hit']), ('last-print sign (S0 - cD)', lambda d: d['plac_hit'])):
        print('  %-40s hits %d/%d' % (fn, sum(nm(d) for d in sett), len(sett)))
    print('  frozen placebo lines for comparison:')
    for ln in buf.getvalue().splitlines():
        if 'hits' in ln or 'trades' in ln: print('   | ' + ln)
