import os
import json,sys
p=sys.argv[1]
o=json.load(open(f'results/out_{p}.json'))
def r(v):
    return round(v,4) if isinstance(v,float) else ([r(x) for x in v] if isinstance(v,list) else v)
for k in ['integrity','n_retail_obs','n_fit_origins','n_test_origins','fit_range','test_range','fit_lag','fit_ema','fit_rw_rmse7','fit_uncapped','fit_uncapped_full','boot_fit','symmetric_fit_window','fit_full','boot_full','margin_fit_vs_test','margin_roll26_range','margin_weekly_change_sd','margin_overall','margin_vs_wholesale_level','diag_by_h']:
    if k in o: print(k, json.dumps(r(o[k])))
print('xcorr', [(a,round(b,3)) for a,b in o['xcorr_fit']])
print('lagprof capped', [(a,round(b,4),round(c,3),round(d,3),round(e,3)) for a,b,c,d,e in o['lag_profile']])
print('lagprof uncapped fit', [(a,round(b,4),round(c,3),round(d,3),round(e,3)) for a,b,c,d,e in o['lag_profile_uncapped']])
print('lagprof uncapped full', [(a,round(b,4),round(c,3),round(d,3),round(e,3)) for a,b,c,d,e in o['lag_profile_uncapped_full']])
if 'ema_profile' in o: print('ema', [(a,round(b,4),round(c,3),round(d,3),round(e,3)) for a,b,c,d,e in o['ema_profile']])
print('by year margin'); 
for y,v in o['margin_by_year'].items(): print(y, r(v))
print('season', json.dumps(r(o['margin_by_season'])))
print('per-year fit'); 
for y,v in o['per_year_fit'].items(): print(y, r(v))
print('margin last12', r(o['margin_last12']))
for lab in o['oos']:
    print("==",lab)
    for name,t in o['oos'][lab].items():
        print(name, ' | '.join(f"h{h}: {r(x['rmse']*100)}c ratio {r(x['ratio'])} t={r(x.get('dm_t'))} ci={r(x.get('ratio_ci'))}" for h,x in t.items()))
print('subperiods h7 (model rmse, rw rmse) cents')
for nm,v in o['subperiods_h7'].items():
    print(nm, v['n'], {k:[round(100*a,2),round(100*b,2)] for k,(a,b) in ((k,x) for k,x in v.items() if k!='n')})
w=o['walk_forward']
print('WF params', json.dumps(r(w['params'])))
print('WF rmse', json.dumps({k:{h:round(100*x,2) for h,x in v.items()} for k,v in w['rmse'].items()}))
print('WF ratio', json.dumps({k:{h:round(x,3) for h,x in v.items()} for k,v in w['ratio'].items()}))
print('WF dm', r(w['dm_t_adaptive']))
