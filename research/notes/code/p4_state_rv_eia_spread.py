import statistics as st, math
tx="01/05 2.322, 01/12 2.349, 01/19 2.378, 01/26 2.443, 02/02 2.437, 02/09 2.470, 02/16 2.460, 02/23 2.534, 03/02 2.641, 03/09 3.133, 03/16 3.403, 03/23 3.604, 03/30 3.573, 04/06 3.779, 04/13 3.739, 04/20 3.587, 04/27 3.662, 05/04 3.877, 05/11 3.941, 05/18 3.888, 05/25 3.956, 06/01 3.752, 06/08 3.561, 06/15 3.432, 06/22 3.371, 06/29 3.230, 07/06 3.287, 07/13 3.371, 07/20 3.546, 07/27 3.644, 08/03 3.532, 08/10 3.513, 08/17 3.619, 08/24 3.581, 08/31 3.577, 09/07 3.618, 09/14 3.806, 09/21 3.929, 09/28 3.841, 10/05 3.874, 10/12 3.779"
us="01/05 2.796, 01/12 2.779, 01/19 2.806, 01/26 2.853, 02/02 2.867, 02/09 2.902, 02/16 2.924, 02/23 2.937, 03/02 3.015, 03/09 3.502, 03/16 3.720, 03/23 3.961, 03/30 3.990, 04/06 4.120, 04/13 4.123, 04/20 4.044, 04/27 4.123, 05/04 4.452, 05/11 4.500, 05/18 4.490, 05/25 4.475, 06/01 4.305, 06/08 4.146, 06/15 4.052, 06/22 3.914, 06/29 3.831, 07/06 3.777, 07/13 3.855, 07/20 4.001, 07/27 4.096, 08/03 4.079, 08/10 4.006, 08/17 4.049, 08/24 4.085, 08/31 4.071, 09/07 4.157, 09/14 4.319, 09/21 4.478, 09/28 4.465, 10/05 4.354, 10/12 4.331"
P=lambda s:[(a.split()[0],float(a.split()[1])) for a in s.split(', ')]
T=P(tx);U=P(us)
assert [d for d,_ in T]==[d for d,_ in U]
sp=[(t[1]-u[1])*100 for t,u in zip(T,U)]
print('n',len(sp),'mean %.1f sd %.1f min %.1f max %.1f'%(st.mean(sp),st.stdev(sp),min(sp),max(sp)))
d=[b-a for a,b in zip(sp,sp[1:])]
print('weekly dspread: mean %.2f sd %.2f  abs mean %.2f  max abs %.1f'%(st.mean(d),st.stdev(d),st.mean(abs(x) for x in d),max(abs(x) for x in d)))
dt=[ (T[i+1][1]-T[i][1])*100 for i in range(len(T)-1)]
du=[ (U[i+1][1]-U[i][1])*100 for i in range(len(T)-1)]
print('weekly dTX sd %.2f dUS sd %.2f'%(st.stdev(dt),st.stdev(du)))
cov=sum((a-st.mean(dt))*(b-st.mean(du)) for a,b in zip(dt,du))/(len(dt)-1)
beta=cov/st.variance(du); corr=cov/(st.stdev(dt)*st.stdev(du))
print('beta dTX on dUS %.2f corr %.2f ; resid sd %.2f'%(beta,corr,math.sqrt(st.variance(dt)*(1-corr**2))))
# AR1 of spread levels
x=sp[:-1];y=sp[1:]
mx,my=st.mean(x),st.mean(y)
phi=sum((a-mx)*(b-my) for a,b in zip(x,y))/sum((a-mx)**2 for a in x)
print('AR1 phi on spread level %.3f'%phi)
# autocorr of dspread
a=d[:-1];b=d[1:]
ma,mb=st.mean(a),st.mean(b)
print('autocorr dspread %.3f'%(sum((p-ma)*(q-mb) for p,q in zip(a,b))/math.sqrt(sum((p-ma)**2 for p in a)*sum((q-mb)**2 for q in b))))
# spread vs level of US
print('corr spread vs US level %.2f'%(sum((s-st.mean(sp))*(u[1]-st.mean(v[1] for v in U)) for s,u in zip(sp,U))/math.sqrt(sum((s-st.mean(sp))**2 for s in sp)*sum((u[1]-st.mean(v[1] for v in U))**2 for u in U))))
for (dd,_),s in zip(T,sp): print(dd,'%.1f'%s,end=' | ')
print()
# Nov-Dec
tx2=[3.408,3.216,3.033,3.007,2.948,2.886];us2=[3.995,3.805,3.642,3.505,3.464,3.393]
s2=[(a-b)*100 for a,b in zip(tx2,us2)];print([round(v,1) for v in s2],[round(b-a,1) for a,b in zip(s2,s2[1:])])
print('---- horizon / predictors')
full=sp+s2  # 41 weeks through 10/12, then a gap to 11/09 (not contiguous): keep separate
for lag in (1,2):
    dd=[sp[i+lag]-sp[i] for i in range(len(sp)-lag)]
    print('lag %d wk: sd of spread change %.2f c, mean abs %.2f, n %d'%(lag,st.stdev(dd),st.mean(abs(x) for x in dd),len(dd)))
# walk-forward: predict spread[t+1] with (a) last value, (b) expanding mean, (c) 0.74*dev+mean
import math
e_last=[];e_mean=[]
for t in range(10,len(sp)-1):
    e_last.append(sp[t+1]-sp[t]); e_mean.append(sp[t+1]-st.mean(sp[:t+1]))
rm=lambda l:math.sqrt(sum(x*x for x in l)/len(l))
print('walk-fwd 1wk RMSE: last-value %.2f  expanding-mean %.2f  (n=%d)'%(rm(e_last),rm(e_mean),len(e_last)))
# spread beta: regress dTX on dUS: spread change vs national change
ds=[-(b-a) for a,b in []]
dsp=d
print('corr(dspread, dUS) %.2f'%(sum((a-st.mean(dsp))*(b-st.mean(du)) for a,b in zip(dsp,du))/ (len(dsp)-1)/(st.stdev(dsp)*st.stdev(du))))
