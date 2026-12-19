# CRO post-mortem replay for P4-03 / P4-05 (2026-12-15 bell B).
# Runs pods/P4/research/zerofill_replay.py (actual logic) or, via this wrapper, the same replay with each
# event's LST day taken from its ticker (YYMONDD) instead of `close` - the counterfactual "no Dec 11 outage".
# Setup (scratch dir SP): git init --bare $SP/dh; git -C $SP/dh fetch --depth 2000 <origin> data:data;
#   git -C $SP/dh log --format="%H %s" data --since=2026-12-08T22:00Z > $SP/commits.txt
# Usage (repo root): python3 reports/postmortems/p4_0305_tickerday_replay.py $SP <03|05> ['{"buffer_f": 0}']
import sys, runpy, calendar
sys.path.insert(0, '.')
from datetime import datetime, timezone
import strategies.p4_weather.p4_low_floor as L, strategies.p4_weather.p4_obs_floor as O
MON = {m.upper(): i for i, m in enumerate(calendar.month_abbr) if m}
CUR = {}
def tday(ev, off):
    tag = ev.split('-')[-1]; y, mo, d = 2000 + int(tag[:2]), MON[tag[2:5]], int(tag[5:7])
    s = datetime(y, mo, d, tzinfo=timezone.utc).timestamp() - off * 3600.0
    return s, s + 86400.0
# both helpers are called with (close, off); map close -> event via a lookup filled from the snapshots
import glob, gzip, json
C2E = {}
for f in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    for m in json.load(gzip.open(f))['markets']:
        if m.get('series') in L.LOWS or m.get('series') in O.CITIES:
            C2E[(m['series'][:5], m['close'])] = m['event']
origL, origO = L.climate_day, O.lst_window
def make(prefix, orig):
    def f(close, off):
        ev = C2E.get((prefix, close))
        if ev is None:
            return orig(close, off)
        return tday(ev, off)
    return f
L.climate_day = make('KXLOW', origL)
O.lst_window = make('KXHIG', origO)
sys.argv = ['zerofill_replay.py', sys.argv[1], sys.argv[2]] + sys.argv[3:]
runpy.run_path('pods/P4/research/zerofill_replay.py', run_name='__main__')
