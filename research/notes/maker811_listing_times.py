# MAKER-811 listing-time census: first recorded 30-min frame (UTC) in data/snaps that holds each daily event. Run: python3 -I research/notes/maker811_listing_times.py (repo root)
import gzip,glob,json,re,sys
first={}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=f.split('/')[-2]; t=f.split('/')[-1][:4]
    s=gzip.open(f,'rt').read()
    for ev in set(re.findall(r'(KX(?:GOLD|WTI|SILVER|BRENTD|COPPER|NATGAS)D?-26DEC\d{2}\d{0,2})-',s)):
        first.setdefault(ev,(d,t))
for k,v in sorted(first.items(), key=lambda kv: kv[1]): print(k,v)
