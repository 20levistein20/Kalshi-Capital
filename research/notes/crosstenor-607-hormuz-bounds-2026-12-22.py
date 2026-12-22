"""CROSSTENOR-607 scan: model-free bounds across the KXHORMUZ* family (same IMF PortWatch series, different
windows / aggregations).  stdlib only, run: python3 -I research/notes/crosstenor-607-hormuz-bounds-2026-12-22.py
Reads data/snaps only.  Lock = two legs bought at the recorded asks whose payoff is >= $1 in every state if the
stated identity holds.  Fee = ceil(0.07*C*P*(1-P)) to the cent per leg (engine/fees.py).  Fill cap = 50% of displayed
size (engine/broker.py fill_fraction).  Prices are the recorded top of book (yb/ya, ybs/yas)."""
import glob, gzip, json, math, re, datetime, collections, sys

def fee(px, c, mult=1.0):
    if c <= 0: return 0.0
    raw = 0.07 * mult * c * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0

def load():
    out = []
    for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
        d = json.load(gzip.open(f, 'rt'))
        if not d.get('ok', True): continue
        ms = {m['id']: m for m in d['markets'] if m['series'].startswith('KXHORMUZ') or m['series'].startswith('KXMAXSHIPS')}
        out.append((d['ts'], f, ms))
    return out

def yes_ask(m):  # (price, size) to BUY yes
    return (m.get('ya'), m.get('yas'))
def yes_bid(m):
    return (m.get('yb'), m.get('ybs'))

def lock_net(buy_yes_leg, sell_yes_leg, cap=None):
    """buy YES at ask of A, and sell YES of B at bid (= buy NO at 1-bid).  Pays >=1 if identity: B true => A true.
    returns (gross_per_ct, n, net_total, net_per_ct) or None"""
    pa, sa = yes_ask(buy_yes_leg); pb, sb = yes_bid(sell_yes_leg)
    if pa is None or pb is None or not sa or not sb: return None
    gross = pb - pa            # cost = pa + (1-pb) ; payoff >= 1
    n = int(min(sa, sb) * 0.5)
    if cap: n = min(n, cap)
    if n < 1: n = 0
    nn = max(n, 1)
    fees = fee(pa, nn) + fee(1 - pb, nn)
    net_total = gross * nn - fees
    return gross, n, net_total, net_total / nn

def ser_of(i): return i.split('-')[0].replace('K:', '')

def main():
    fr = load()
    print('frames', len(fr), 'first', datetime.datetime.fromtimestamp(fr[0][0], datetime.UTC), 'last', datetime.datetime.fromtimestamp(fr[-1][0], datetime.UTC))
    cnt = collections.Counter(); best = {}; ex = collections.defaultdict(list)
    def rec(name, ts, a, b, res):
        cnt[name + ':tested'] += 1
        if res is None: return
        gross, n, nt, npc = res
        if gross > 0:
            cnt[name + ':gross>0'] += 1
            ex[name].append((ts, a, b, gross, n, nt, npc))
        if gross > 0 and nt > 0:
            cnt[name + ':net>0'] += 1
    NORM1 = 'K:KXHORMUZNORM-26MAR17-B270101'; AVG60 = 'K:KXHORMUZAVG-27JAN01-A60'
    for ts, f, ms in fr:
        # A: nested-window identity NORM(Jan1 2027, from Issuance) >= AVG A60 (from Jul 6) same end
        if NORM1 in ms and AVG60 in ms:
            rec('A_NORMJan1_ge_AVG60', ts, NORM1, AVG60, lock_net(ms[NORM1], ms[AVG60]))
        # A2: all NORM deadlines >= Jan 1 2027 vs AVG60
        for i, m in ms.items():
            if i.startswith('K:KXHORMUZNORM-26MAR17-B27') or i.startswith('K:KXHORMUZNORM-26MAR17-B28') or i.startswith('K:KXHORMUZNORM-26MAR17-B29'):
                if i != NORM1 and AVG60 in ms:
                    rec('A2_NORMlater_ge_AVG60', ts, i, AVG60, lock_net(m, ms[AVG60]))
        # B: AVG strike monotone (lower strike YES >= higher strike YES)
        avg = sorted([(m['strike']['floor'], i) for i, m in ms.items() if i.startswith('K:KXHORMUZAVG') and m.get('strike')])
        for a in range(len(avg)):
            for b in range(a + 1, len(avg)):
                rec('B_AVG_strike_mono', ts, avg[a][1], avg[b][1], lock_net(ms[avg[a][1]], ms[avg[b][1]]))
        # C: NORM deadline monotone
        nm = []
        for i, m in ms.items():
            mm = re.match(r'K:KXHORMUZNORM-26MAR17-B(\d{6})$', i)
            if mm: nm.append((mm.group(1), i))
        nm.sort()
        for a in range(len(nm)):
            for b in range(a + 1, len(nm)):
                rec('C_NORM_deadline_mono', ts, nm[b][1], nm[a][1], lock_net(ms[nm[b][1]], ms[nm[a][1]]))
        # D: same-week WEEKLY / PEAK bounds and within-series monotonicity
        ev = collections.defaultdict(lambda: {'WEEKLY': {}, 'PEAK': {}})
        for i, m in ms.items():
            mm = re.match(r'K:KXHORMUZ(WEEKLY|PEAK)-(\w+)-T(\d+)$', i)
            if mm: ev[mm.group(2)][mm.group(1)][int(mm.group(3))] = i
        for e, d in ev.items():
            for kind in ('WEEKLY', 'PEAK'):
                ks = sorted(d[kind])
                for a in range(len(ks)):
                    for b in range(a + 1, len(ks)):
                        rec('D_%s_strike_mono' % kind, ts, d[kind][ks[a]], d[kind][ks[b]], lock_net(ms[d[kind][ks[a]]], ms[d[kind][ks[b]]]))
            for K, iw in d['WEEKLY'].items():
                mq = math.ceil((K + 1) / 7) - 1       # total > K  =>  peak > mq
                if mq in d['PEAK']:
                    rec('E_peak_ge_total/7', ts, d['PEAK'][mq], iw, lock_net(ms[d['PEAK'][mq]], ms[iw]))
            for m_, ip in d['PEAK'].items():
                if m_ in d['WEEKLY']:   # peak > m  =>  total > m
                    rec('F_total_ge_peak', ts, d['WEEKLY'][m_], ip, lock_net(ms[d['WEEKLY'][m_]], ms[ip]))
    names = sorted(set(k.split(':')[0] for k in cnt))
    print('\n%-26s %9s %9s %9s' % ('test', 'compared', 'gross>0', 'net>0'))
    for n in names:
        print('%-26s %9d %9d %9d' % (n, cnt[n + ':tested'], cnt[n + ':gross>0'], cnt[n + ':net>0']))
    print()
    for n in names:
        rows = ex[n]
        if not rows: continue
        rows.sort(key=lambda r: -r[5])
        print('== %s: top rows by net_total (ts, buy-yes leg, sell-yes leg, gross/ct, lots@50%%, net_total$, net/ct)' % n)
        for r in rows[:6]:
            print('  ', datetime.datetime.fromtimestamp(r[0], datetime.UTC).strftime('%m-%d %H:%MZ'), r[1][2:], r[2][2:], round(r[3], 4), r[4], round(r[5], 2), round(r[6], 4))
    # A timeline
    print('\nA timeline: every frame, NORM Jan1 ask/size vs AVG60 bid/size')
    for ts, f, ms in fr:
        if NORM1 in ms and AVG60 in ms:
            a, b = ms[NORM1], ms[AVG60]
            r = lock_net(a, b)
            print(datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d %H:%MZ'), 'NORM ya', a.get('ya'), a.get('yas'), '| AVG60 yb', b.get('yb'), b.get('ybs'), '| ya', b.get('ya'), b.get('yas'), '| net', None if r is None else (round(r[0], 4), r[1], round(r[2], 2)))
        else:
            print(datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d %H:%MZ'), 'NORM' if NORM1 in ms else '-', 'AVG60' if AVG60 in ms else '-')
main()

# ---------- S: arithmetic and depth path for the one surviving lock (appended section) ----------
def arithmetic():
    print('\n== S1 lock arithmetic: buy NORM-B270101 YES @0.003 + buy AVG-A60 NO @0.99 (= sell YES @0.01)')
    for C in (1, 100, 503, 1848, 3418):
        f1, f2 = fee(0.003, C), fee(0.99, C)
        gross = C * (1 - 0.003 - 0.99)
        cost = C * 0.993
        print('C=%5d cost $%8.2f gross $%6.2f fees $%5.2f+%5.2f net $%6.2f (%.3fc/ct, %.3f%% of cost) worst-case loss if identity fails $%8.2f'
              % (C, cost, gross, f1, f2, gross - f1 - f2, 100 * (gross - f1 - f2) / C, 100 * (gross - f1 - f2) / cost, cost))
    print('mark-to-bid on entry (ledger marks longs at best bid): AVG NO bid = 1-0.02 = 0.98 vs paid 0.99; NORM YES bid 0.002 vs paid 0.003 -> %.2fc/ct before fees' % (100 * (0.01 + 0.001)))
def depth_path():
    print('\n== S2 depth path (frames where both quoted): NORM ask size and AVG60 bid size changes')
    prev = None
    for ts, f, ms in load():
        if NORM1 in ms and AVG60 in ms:
            cur = (ms[NORM1].get('yas'), ms[AVG60].get('ybs'), ms[NORM1].get('ya'), ms[AVG60].get('yb'))
            if prev and (cur[0] != prev[0] or cur[1] != prev[1]):
                print(datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d %H:%MZ'), 'NORM ask size %s -> %s | AVG60 bid size %s -> %s' % (prev[0], cur[0], prev[1], cur[1]))
            prev = cur
NORM1 = 'K:KXHORMUZNORM-26MAR17-B270101'; AVG60 = 'K:KXHORMUZAVG-27JAN01-A60'
arithmetic(); depth_path()
