import re,sys
src=open('research/notes/overreact-834-volume-reversal.py').read()
# patch: capture close and mid, tth
src=src.replace("ev[m['event']][st['floor']] = dict(","ev[m['event']][st['floor']] = dict(close=m.get('close'),")
src=src.replace("tth=None))","tth=(r1.get('close') or 0)/1 - t1, mid=r1['mid']))")
exec(compile(src,'x','exec'))
print('=== dig: R>0 & dV>=50 vs others by mid bucket and hours to close')
import collections
def bucket(r):
    h=r['tth']/3600
    return ('<2h' if h<2 else '2-6h' if h<6 else '6-12h' if h<12 else '12h+')
for nm,f in (('R>0,dV>=50',lambda r:r['R']>0 and r['dV']>=50),('R>0,dV<50',lambda r:r['R']>0 and r['dV']<50),('R<0,dV>=50',lambda r:r['R']<0 and r['dV']>=50)):
    for b in ('<2h','2-6h','6-12h','12h+'):
        rep(nm+' '+b,[r for r in rows if f(r) and bucket(r)==b])
    for lo,hi in ((0.05,0.25),(0.25,0.75),(0.75,0.95)):
        rep(nm+' mid %.2f-%.2f'%(lo,hi),[r for r in rows if f(r) and lo<=r['mid']<hi])
