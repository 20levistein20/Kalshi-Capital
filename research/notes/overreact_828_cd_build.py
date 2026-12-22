# OVERREACT-828: build the state daily-change (KXAAAGASCD*) panel from data/snaps (read only). Output: JSON panel + summary.
import gzip,json,glob,collections,datetime,sys
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
B=['LD','SD','MC','SI','LI']
panel=collections.defaultdict(lambda:collections.defaultdict(dict))  # (st,evdate) -> frame_ts -> bucket -> row
frames=[]
for f in fs:
    d=json.load(gzip.open(f)); ts=d['ts']; frames.append(ts)
    for m in d['markets']:
        s=m['series']
        if s.startswith('KXAAAGASCD'):
            st=s[10:]; ev=m['event'].split('-')[-1]; b=m['id'].split('-')[-1]
            panel[(st,ev)][ts][b]={k:m.get(k) for k in ['yb','ya','ybs','yas','last','vol24','oi','close','status','fee']}
out={}
for (st,ev),fr in panel.items():
    out[f'{st}|{ev}']={str(int(ts)):b for ts,b in fr.items()}
json.dump(out,open('research/notes/overreact_828_cd_panel.json','w'))
# summary: last frame per event and decided buckets by last trade
for ev in ['26DEC20','26DEC21','26DEC22']:
    keys=[k for k in out if k.endswith('|'+ev)]
    lastts=collections.Counter(max(out[k],key=int) for k in keys)
    print(ev,len(keys),'states; final-frame ts distribution:',[(datetime.datetime.fromtimestamp(int(t),datetime.UTC).strftime('%m-%d %H:%M'),n) for t,n in sorted(lastts.items())])
fm=set(m for v in panel.values() for m in v)
print(len(fm),'frames with CD data')
