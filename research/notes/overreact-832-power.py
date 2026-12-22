#!/usr/bin/env python3 -I
"""OVERREACT-832: what can any ladder-fade kill test in this family detect?  Inputs are printed numbers from files opened this shift:
 (a) the 7 marked trades of OVERREACT-806's frozen rule, net per contract (research/notes/p8-806-trigger-census-2026-12-22.out.txt / .md table);
 (b) the 4 settled P8-02/P8-03 clusters from overreact-832-p8-audit.out.txt;
 (c) arrival: 8 entries in 113 frames (12-19 23:36Z to 12-22 09:02Z = 2.37 days).
MDE (one-sided 5% test, 80% power) = (1.645+0.842)*sd/sqrt(n); n for a +1c edge = ((1.645+0.842)*sd/1c)^2."""
import statistics as st, math
a=[12.76,-10.48,-7.52,5.92,-5.24,3.64,-17.32]
b=[51.3,-59.0,-7.5,-27.1]
z=1.645+0.842
for name,x in(('806 frozen-rule next-frame net (c)',a),('P8 settled clusters net (c)',b)):
    sd=st.stdev(x); print(name,'n',len(x),'mean',round(st.mean(x),2),'sd',round(sd,2))
    for n in(8,24,40,80):
        print('   n',n,'MDE',round(z*sd/math.sqrt(n),2),'c')
    for d in(1.0,2.0):
        nn=(z*sd/d)**2; print('   n for +%.0fc: %.0f clusters'%(d,nn))
rate=8/2.37
sd=st.stdev(a); nn=(z*sd/1.0)**2
print('arrival %.2f entries/day -> days to n(+1c) %.0f'%(rate,nn/rate))
