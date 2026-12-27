"""P4-07 (PASSTHROUGH-420) sequential power: how long until its own Wrong-if can tell +EV from zero edge?
Inputs are the audit's numbers (p4-shoulder-audit-2026-12-26.md): 56 close days, 67 events, 3 YES hits (4.5%),
break-even YES hit rate 14.1%, NO cost+fee ~0.85 per contract (band mid 10-25c).
Model: each event is a Bernoulli YES-hit with prob p; NO bet pays +(1-c)-fee if no hit, loses c+fee if hit.
Two pre-declared scenarios besides the measured one; seed fixed; no tuning."""
import random, statistics as st
random.seed(420)
C=0.85; FEE=0.0   # NO price 0.85 incl. fee drag so break-even YES-hit = 14.0% (audit: 14.1%)
win=(1-C)-FEE; loss=-(C+FEE)       # per contract
BE=win/(win-loss)               # break-even YES-hit prob (p*loss+(1-p)*win=0)
EV_PER_DAY=67/56                  # events per close day
def sim(p,n_ev=200,paths=20000):
    fired10=fired20net=0; first_fire=[]; tstat_at={50:[],100:[],200:[]}
    for _ in range(paths):
        res=[]; fire=None
        for i in range(n_ev):
            hit = random.random()<p
            res.append(loss if hit else win)
            w=res[-10:]
            if fire is None and len(w)==10 and sum(1 for r in w if r<0)>=3: fire=i+1
            if i+1==20 and sum(res)<=0: fired20net+=1
            if i+1 in tstat_at:
                m=st.mean(res); s=st.pstdev(res) or 1e-9
                tstat_at[i+1].append(m/(s/(i+1)**0.5))
        if fire: fired10+=1; first_fire.append(fire)
    return dict(p=p,P_3in10_by_200=fired10/paths,median_event_of_fire=(st.median(first_fire) if first_fire else None),
        P_net_le0_at20=fired20net/paths,
        P_t_gt_2={k:sum(1 for t in v if t>2)/len(v) for k,v in tstat_at.items()})
print(f"win {win:.3f} loss {loss:.3f} breakeven YES-hit {BE:.3f}; events/close-day {EV_PER_DAY:.2f}")
for label,p in [("measured 3/67",3/67),("Oct-Dec-like +4.8c (hit ~9%)",0.09),("zero edge (break-even)",BE),("negative (hit 20%)",0.20)]:
    r=sim(p); print(label,{k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()})
