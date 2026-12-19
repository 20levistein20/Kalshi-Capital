#!/usr/bin/env python3
"""P1-07 long-code capacity replay (CRO P6-04 post-mortem, corollary 2). Read-only on data/.

Question: P1-07 (p1_dog_ml_no_m1) drops every NCAA basketball game whose code fails
_CODE = ^\\d{2}[A-Z]{3}\\d{2}(?:\\d{4})?[A-Z]{4,8}$ (fail closed: game_code -> None -> skipped).
How many quotable games does that cost?

Method: every data/snaps/<day>/<HHMM>.json.gz -> engine.runner.build_view -> the bot's REAL on_tick through
engine.sdk.Context (fresh account, no memory/positions/resting, P1-07 roster params), run twice:
  ORIG  the module as live;
  WIDE  the module with _CODE widened to [A-Z0-9]{4,12} for the team part (the census regex the CRO tested).
Candidate games are read back from ctx._watch (ranked[:20]) and orders from ctx.orders. The diff WIDE - ORIG is
the capacity the long-code drop costs. Also prints every NCAAMB/NCAAWB event the original regex rejects.

Usage (repo root): python3 pods/P1/audits/p1_07_longcode.py
"""
import collections, glob, gzip, json, os, re, sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine.model import new_account                           # noqa: E402
from engine.runner import build_view                           # noqa: E402
from engine.sdk import Context, History                        # noqa: E402
from engine.store import Store                                 # noqa: E402
from fund import risk as R                                     # noqa: E402
import strategies.p1_tail.p1_dog_ml_no_m1 as MOD               # noqa: E402

ORIG_RE = MOD._CODE
WIDE_RE = re.compile(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?[A-Z0-9]{4,12}$")
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
cfg = Store(ROOT, os.path.join(ROOT, 'data')).config()
roster = json.load(open(os.path.join(ROOT, 'fund', 'roster.json')))
B = next(b for b in roster['bots'] if b['id'] == 'P1-07')
S = MOD.DogMoneylineNo(B.get('params'))
SERIES = set(S.p.series)


def run(view, now):
    acct = new_account('P1-07', 'P1', 5000.0, now)
    cap = 100000.0
    limits = {'market_loss': R.MAX_MARKET_LOSS_FRAC * cap,
              'subject_loss': min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * 2500.0),
              'fund_subject_loss': R.FUND_SUBJECT_LOSS_FRAC * 1e6, 'room': 2500.0, 'size_mult': 1.0,
              'state': 'green', 'blocked': False}
    ctx = Context(now=now, tick=0, bot='P1-07', pod='P1', cfg=cfg, acct=acct, equity=5000.0, view=view,
                  history=History([(now, {m['id']: m for m in view['markets']})]), limits=limits)
    S.on_tick(ctx)
    return list(ctx._watch), list(ctx.orders)


def ev_code(m):
    ev = str(m.event or '')
    ev = ev[2:] if ev.startswith('K:') else ev
    parts = ev.split('-')
    return parts[1] if len(parts) >= 2 else ''


frames = sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz')))
rejected = collections.defaultdict(set)          # code -> frames where present (in P1-07 series)
all_games = set()
gained = collections.defaultdict(list)           # code -> [(frame, dog ya, order qty)]
n_frames = 0
for f in frames:
    d = json.load(gzip.open(f))
    if not d.get('ok', True):
        continue
    now = float(d['ts'])
    n_frames += 1
    view = build_view(d, {})
    for mid in view['by_id']:
        m = view['by_id'][mid]
        if m.series in SERIES and m.close:
            c = ev_code(m)
            all_games.add(c)
            if not ORIG_RE.match(c):
                rejected[c].add(iso(now))
    MOD._CODE = ORIG_RE
    wo, oo = run(view, now)
    MOD._CODE = WIDE_RE
    ww, ow = run(view, now)
    MOD._CODE = ORIG_RE
    go = {MOD.game_code(view['by_id'][i]) or '?' for i in wo}
    MOD._CODE = WIDE_RE
    gw = {MOD.game_code(view['by_id'][i]): view['by_id'][i] for i in ww}
    MOD._CODE = ORIG_RE
    for g, m in gw.items():
        if g not in go:
            q = sum(o.get('qty', 0) if isinstance(o, dict) else getattr(o, 'qty', 0) for o in ow
                    if (o.get('inst') if isinstance(o, dict) else getattr(o, 'inst', ''))[:-2] == m.id)
            gained[g].append((iso(now), m.ya, q))
    lost_orig = go - set(gw)
    if lost_orig:
        print('WARNING: widening REMOVED candidates', iso(now), sorted(lost_orig))

print('frames replayed: %d (%s .. %s)' % (n_frames, frames[0].split('snaps/')[1], frames[-1].split('snaps/')[1]))
print('distinct NCAAMB/NCAAWB game codes seen: %d; rejected by the live regex: %d' % (len(all_games), len(rejected)))
for c in sorted(rejected):
    fr = sorted(rejected[c])
    print('  %-24s in %3d frames (%s .. %s)' % (c, len(fr), fr[0], fr[-1]))
print('\nGames the WIDE regex would have quoted that the live bot could not (candidate in >=1 frame): %d' % len(gained))
for g in sorted(gained):
    xs = gained[g]
    print('  %-24s %d frames, dog YES ask %s, order qty on first frame %s' % (
        g, len(xs), sorted({x[1] for x in xs}), xs[0][2]))
print('\nshare of distinct games lost: %d / %d' % (len(gained), len(all_games)))
