"""rows json (from replay_rows.py) -> CSV: every priced GOLDHIT / SILVERHIT row, parent vs mutant P(YES) and best net edge."""
import json, sys, csv, datetime
d = json.load(open(sys.argv[1])); out = csv.writer(open(sys.argv[2], 'w', newline=''))
out.writerow("frame_utc,market,S,vol,T_years,p_yes_parent,p_yes_mutant,delta_p_yes,yes_bid,yes_ask,no_bid,no_ask,usable_quote,best_net_edge_parent,best_net_edge_mutant".split(','))
def edge(r, w):
    lo, hi = r[w]
    ey = lo - r['cy'] if r['ya'] and 0.03 <= r['ya'] <= 0.97 else -1
    en = (1 - hi) - r['cn'] if r['na'] and 0.03 <= r['na'] <= 0.97 and r['yb'] <= 0.7 else -1
    return max(ey, en)
for r in sorted(d['rows'], key=lambda r: (r['series'], r['ts'])):
    pp, pm = sum(r['par']) / 2, sum(r['mut']) / 2
    out.writerow([datetime.datetime.fromtimestamp(r['ts'], datetime.UTC).strftime('%Y-%m-%dT%H:%M:%SZ'), r['id'][2:], '%.2f' % r['S'], '%.4f' % r['vol'], '%.4f' % r['T'],
                  '%.4f' % pp, '%.4f' % pm, '%+.4f' % (pm - pp), r['yb'], r['ya'], r['nb'], r['na'], int(r['quoted_ok']), '%.4f' % edge(r, 'par'), '%.4f' % edge(r, 'mut')])
