"""PASSTHROUGH-410 script 1 (bell E, 2026-12-25): hold-to-settlement economics of cheap tokens (<=10c) and rich tokens (>=90c)
on the settled AAA/diesel D and W ladders (candidate c).  Run: python3 -I -W ignore research/notes/passthrough-20261225-e-tail-hold.py
Read only: data/snaps, data/meta/settled.json, engine/fees.py (imported read-only, bytecode off).
PRE-DECLARED (written before the first number printed):
  Claim T: a taker who buys the CHEAP token (displayed ask <= 0.10, size >= 25) at 3-24 h before close and holds to settlement earns more than 0
  net of the paper taker fee at C=25, i.e. the displayed ask is below the realised YES frequency (a longshot UNDERpricing), OR the rich token
  (ask >= 0.90) earns > 0 (a favourite underpricing).  Unit of independence = settled EVENT (not rung, not frame).
  Outcome of every rung of a settled event is the DETERMINISTIC consequence of the event's settled rungs: print > K is YES for K <= highest settled-YES strike and NO
  for K >= lowest settled-NO strike (monotone ladder); rungs strictly between two settled rungs of different outcome are skipped.
  Reported: n token-frames, n distinct (event,rung), n events, mean ask, realised frequency, mean net P&L per contract, exact binomial power at the sample.
"""
import sys, json, gzip, glob, math, collections, statistics as st
sys.dont_write_bytecode = True
R = '/home/claude/kalshi-capital/'
sys.path.insert(0, R)
from engine.fees import kalshi_fee
SER = ('KXAAAGASD', 'KXAAAGASW', 'KXDIESELD', 'KXDIESELW')
C = 25
settled = json.load(open(R + 'data/meta/settled.json'))

def parse_event(i):               # 'K:KXAAAGASD-26DEC22-3.3400' -> ('K:KXAAAGASD-26DEC22', 3.34)
    ev, _, k = i.rpartition('-')
    return ev, float(k.lstrip('T'))
evs = collections.defaultdict(dict)
for i, (res, ts) in settled.items():
    ev, k = parse_event(i)
    if ev.split('-')[0][2:] in SER: evs[ev][k] = int(res)
AFTER = None   # forward mode: python3 -I -W ignore this.py 2026-12-26  -> only D events whose ticker date >= that date (registered metric, section F)
if len(sys.argv) > 1:
    import datetime as _dt
    AFTER = _dt.date.fromisoformat(sys.argv[1])
    def _d(ev): return _dt.datetime.strptime(ev.rpartition('-')[0] and ev.split('-')[1], '%y%b%d').date()
    evs = {e: v for e, v in evs.items() if _d(e) >= AFTER and e.split('-')[0].endswith('D')}
bounds = {}
for ev, d in evs.items():
    yes = [k for k, r in d.items() if r == 1]; no = [k for k, r in d.items() if r == 0]
    bounds[ev] = (max(yes) if yes else None, min(no) if no else None)
print('settled events with a monotone bracket:', len(bounds))
for ev, (hy, ln) in sorted(bounds.items()): print('  %-28s highest YES strike %s  lowest NO strike %s  (rungs settled %d)' % (ev, hy, ln, len(evs[ev])))
def outcome(ev, k):
    hy, ln = bounds[ev]
    if hy is not None and k <= hy + 1e-9: return 1
    if ln is not None and k >= ln - 1e-9: return 0
    return None
bucket = lambda h: '03-06h' if h <= 6 else '06-12h' if h <= 12 else '12-24h' if h <= 24 else None
rows = []   # (event, rung, bucket, token, price, outcome_for_token, size)
nframes = 0
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    for m in d['markets']:
        if m['series'] not in SER or m['event'] not in bounds: continue
        fl = (m.get('strike') or {}).get('floor')
        if fl is None: continue
        o = outcome(m['event'], fl)
        if o is None: continue
        h = (m['close'] - d['ts']) / 3600.0
        b = bucket(h)
        if h < 3 or b is None: continue
        nframes += 1
        if m.get('ya') is not None and m.get('yas', 0) >= C: rows.append((m['event'], m['id'], b, 'Y', m['ya'], o, m['yas'], m['series']))
        if m.get('na') is not None and m.get('nas', m.get('ybs', 0)) >= C: rows.append((m['event'], m['id'], b, 'N', m['na'], 1 - o, m.get('nas', m.get('ybs', 0)), m['series']))
print('rung-frames with an implied outcome, 3-24 h before close:', nframes, '; token-quotes:', len(rows))
def pnl(price, win, c=C):
    fee = kalshi_fee(price, c)
    return (win - price) - fee / c
def summarise(label, sel):
    if not sel:
        print('%-34s n=0' % label); return
    evset = {r[0] for r in sel}; rungs = {(r[0], r[1], r[3]) for r in sel}
    # cluster 1: mean per (event, rung, token) over its frames, then mean over events
    byr = collections.defaultdict(list)
    for r in sel: byr[(r[0], r[1], r[3])].append(pnl(r[4], r[5]))
    rung_means = {k: st.mean(v) for k, v in byr.items()}
    byev = collections.defaultdict(list)
    for (ev, _, _), v in rung_means.items(): byev[ev].append(v)
    ev_means = [st.mean(v) for v in byev.values()]
    freq = st.mean(1.0 if r[5] else 0.0 for r in sel); ask = st.mean(r[4] for r in sel)
    # distinct (event,rung,token) level realised frequency (de-duplicates frames)
    wins = {}
    for r in sel: wins[(r[0], r[1], r[3])] = r[5]
    fr_u = st.mean(wins.values())
    ask_u = st.mean(st.mean(r[4] for r in sel if (r[0], r[1], r[3]) == k) for k in wins)
    fee_c = st.mean(kalshi_fee(r[4], C) / C for r in sel) * 100
    print('%-34s frames %5d  rungs %3d  events %2d | mean ask %.3f  YES-freq(frames) %.3f | unique rungs: freq %.3f vs mean ask %.3f | fee %.2fc | net P&L/ct: frame-mean %+.2fc, rung-mean %+.2fc, event-mean %+.2fc (events n=%d, sd %.2fc)' % (
        label, len(sel), len(rungs), len(evset), ask, freq, fr_u, ask_u, fee_c, 100 * st.mean(pnl(r[4], r[5]) for r in sel), 100 * st.mean(rung_means.values()), 100 * st.mean(ev_means), len(ev_means), 100 * (st.pstdev(ev_means) if len(ev_means) > 1 else 0)))
print('\n== A. cheap token (ask <= 0.10, size >= %d), by hours to close ==' % C)
for b in ('12-24h', '06-12h', '03-06h'):
    summarise('cheap <=0.10 %s' % b, [r for r in rows if r[4] <= .10 and r[2] == b])
summarise('cheap <=0.10 all 3-24h', [r for r in rows if r[4] <= .10])
print('   cheap 0.03-0.10 only (excludes the 1-2c tick-floor dust):')
for b in ('12-24h', '06-12h', '03-06h'):
    summarise('  cheap 0.03-0.10 %s' % b, [r for r in rows if .03 <= r[4] <= .10 and r[2] == b])
summarise('  cheap 0.03-0.10 all', [r for r in rows if .03 <= r[4] <= .10])
print('\n== B. rich token (ask >= 0.90), by hours to close ==')
for b in ('12-24h', '06-12h', '03-06h'):
    summarise('rich >=0.90 %s' % b, [r for r in rows if r[4] >= .90 and r[2] == b])
summarise('rich >=0.90 all', [r for r in rows if r[4] >= .90])
print('   rich 0.90-0.97 only (excludes the 98-99c dust):')
summarise('  rich 0.90-0.97 all', [r for r in rows if .90 <= r[4] <= .97])
print('\n== C. by series, cheap 0.03-0.10 ==')
for s in SER:
    summarise('  %s' % s, [r for r in rows if r[7] == s and .03 <= r[4] <= .10])
print('\n== D. power. Unit = unique (event, rung, token).  For a cheap token priced p, the realised frequency must exceed p + fee + margin for a profit.')
cheap = {}
for r in rows:
    if .03 <= r[4] <= .10: cheap.setdefault((r[0], r[1], r[3]), []).append(r)
n = len(cheap); k = sum(v[0][5] for v in cheap.values()); p = st.mean(st.mean(x[4] for x in v) for v in cheap.values()) if n else float('nan')
print('unique cheap(0.03-0.10) tokens n = %d, YES-side wins k = %d (%.3f), mean ask %.3f, events %d' % (n, k, k / n if n else float('nan'), p, len({kk[0] for kk in cheap})))
if n:
    # exact one-sided binomial P(X >= k | p) and Wilson interval
    from math import comb
    pv = sum(comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1))
    z = 1.96; ph = k / n; den = 1 + z * z / n; cen = (ph + z * z / (2 * n)) / den; hw = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    print('exact P(X>=k | p=mean ask) = %.3f ; Wilson 95%% for the frequency %.3f-%.3f' % (pv, cen - hw, cen + hw))
    fee = st.mean(kalshi_fee(p, C) / C for _ in [0])
    need = p + fee + 0.005
    print('to profit after the fee (%.2fc) and half a cent of spread the frequency must exceed %.3f; detectable edge at 2 se with n tokens is about +-%.3f' % (fee * 100, need, 2 * math.sqrt(p * (1 - p) / n)))
    # tokens needed to detect a 2c mispricing at p
    for edge in (0.01, 0.02, 0.03):
        print('   independent tokens needed to detect a %.0fc frequency gap at p=%.3f, 2 se: %d' % (edge * 100, p, math.ceil((2 * math.sqrt(p * (1 - p)) / edge) ** 2)))

print('\n== E. who wins: unique cheap(0.03-0.10) 12-24h tokens, by event and side (the 5 YES-side wins in D, if any, are the longshot payers) ==')
byk = collections.OrderedDict()
for r in sorted(rows, key=lambda r: (r[0], r[1], r[3])):
    if .03 <= r[4] <= .10 and r[2] == '12-24h': byk.setdefault((r[0], r[1], r[3]), []).append(r)
for (ev, rid, tk), v in byk.items():
    print('  %-24s rung %-34s token %s  asks %s  win=%d' % (ev.replace('K:', ''), rid.split('-')[-1], tk, ','.join('%.2f' % x[4] for x in v[:4]) + ('...' if len(v) > 4 else ''), v[0][5]))
print('\n   side split of ALL unique cheap(0.03-0.10) 3-24h tokens:')
for tk in ('Y', 'N'):
    u = {}
    for r in rows:
        if .03 <= r[4] <= .10 and r[3] == tk: u.setdefault((r[0], r[1]), []).append(r)
    if u: print('   token %s: unique rungs %d, wins %d, mean first-seen ask %.3f, events %d' % (tk, len(u), sum(v[0][5] for v in u.values()), st.mean(v[0][4] for v in u.values()), len({k[0] for k in u})))

print('\n== F. REGISTERED METRIC (PASSTHROUGH-410 kill): D events only, cheap token ask 0.03-0.10, size>=25, 06-24 h before close, hold to settlement, fee at C=25 ==')
reg = [r for r in rows if .03 <= r[4] <= .10 and r[2] in ('12-24h', '06-12h') and r[7].endswith('D')]
byr = collections.defaultdict(list)
for r in reg: byr[(r[0], r[1], r[3])].append(pnl(r[4], r[5]))
byev = collections.defaultdict(list)
for k, v in byr.items(): byev[k[0]].append(st.mean(v))
evm = [st.mean(v) for v in byev.values()]
if evm:
    import random
    random.seed(410); bs = sorted(st.mean(random.choice(evm) for _ in evm) for _ in range(4000))
    print('events %d, event-mean net P&L %.2fc per contract, event sd %.2fc, 90%% bootstrap %.2fc to %.2fc' % (len(evm), 100 * st.mean(evm), 100 * (st.pstdev(evm) if len(evm) > 1 else 0), 100 * bs[200], 100 * bs[3800]))
else:
    print('no events')
