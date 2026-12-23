"""Table: every model centre for the gas 12-28 (W) and 12-31 (M) prints, pre-registered vs re-originated on the 12-23 print, against the ladder crossing now.
Pre-registered numbers are the stored ones in the idea files (copied below, verified reproduced by models_now.py part A); re-originated numbers come from models_now.json.
Also: two-day mean absolute errors of the stored 12-22/12-23 forecasts (from score_prints.json).
Run from the repo root (after models_now.py and score_prints.py):  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/now_table.py
"""
import json, os, statistics as st
H = os.path.dirname(os.path.abspath(__file__)) + '/'
NOW = json.load(open(H + 'models_now.json'))['now']
LAD = {'12-28': 3.3338, '12-31': 3.3350}   # ladder 0.5 crossings in the 16:14Z frame (implied_margin_newest.py / ladder_zones.py output)
PRE = {  # name: (12-28, 12-31), stored values
 'R random walk (405: 3.3424 / 406: 3.3403)': (3.3424, 3.3424), '405 E m0.75': (3.3237, 3.3179), '405 E m0.93': (3.3579, 3.3658), '405 E m1.014': (3.3833, 3.3995),
 '405 S slew 1.15c/day': (3.4229, 3.4574), '406 EB': (3.2929, 3.2773), '406 P4 prior': (3.3176, 3.3102), '406 EA': (3.3878, 3.3976), '406 SA': (3.4079, 3.4079),
 'P persistence (momentum note)': (3.295, None), 'L W-ladder crossing >= 6 d before (405/406)': (3.3633, 3.3693)}
NEWMAP = {'R random walk (405: 3.3424 / 406: 3.3403)': 'R random walk', '405 E m0.75': '405 E m0.75', '405 E m0.93': '405 E m0.93', '405 E m1.014': '405 E m1.014', '405 S slew 1.15c/day': '405 S slew 1.15',
          '406 EB': 'EB L0 .15/.05 m.90', '406 P4 prior': 'P4 prior L6 .05/.022 m.92', '406 EA': 'EA L5 .20/.08 origin margin', '406 SA': 'SA L5 slew 6.0/1.5c origin margin', 'P persistence (momentum note)': 'P persistence 0.65 x trailing 7d'}
print('| model | 12-28 pre-registered | 12-28 re-originated on 12-23 print (live ref / 12-22 22Z) | vs ladder %.4f (c) | 12-31 pre-reg | 12-31 re-originated | vs ladder %.4f (c) |' % (LAD['12-28'], LAD['12-31']))
print('|---|---|---|---|---|---|---|')
for k, (a, b) in PRE.items():
    nk = NEWMAP.get(k)
    def cell(day):
        if nk is None: return None, 'n/a'
        if nk in NOW: v = NOW[nk][day]; return v, '%.4f' % v
        v1, v2 = NOW[nk + ' | live'][day], NOW[nk + ' | r22'][day]
        return v1, '%.4f / %.4f' % (v1, v2)
    v28, s28 = cell('12-28'); v31, s31 = cell('12-31')
    print('| %s | %.4f | %s | %s | %s | %s | %s |' % (k, a, s28, 'n/a' if v28 is None else '%+.1f' % ((v28 - LAD['12-28']) * 100), 'n/a' if b is None else '%.4f' % b, s31 if b is not None else 'n/a', 'n/a' if v31 is None or b is None else '%+.1f' % ((v31 - LAD['12-31']) * 100)))
print('| ladder crossing | 3.3633 (12-22 05:58Z) | %.4f | 0 | 3.3693 (12-22 05:58Z) | %.4f | 0 |' % (LAD['12-28'], LAD['12-31']))
R = json.load(open(H + 'score_prints.json'))
print('\nTwo-day mean |error| (c), stored 405 set + ladder + mechanical 1-day rules (only forecasts that exist for both gas days):')
byname = {}
for r in R:
    if r['fuel'] == 'gas': byname.setdefault(r['forecast'][:22], {})[r['day']] = r['err_c']
for k, v in byname.items():
    if len(v) == 2: print('  %-24s 12-22 %+.2f  12-23 %+.2f  mean|err| %.2f' % (k, v['12-22'], v['12-23'], st.mean(abs(x) for x in v.values())))
